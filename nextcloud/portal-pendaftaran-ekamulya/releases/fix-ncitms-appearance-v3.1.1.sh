#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo 'Jalankan dengan sudo.'; exit 1; }
APP=/opt/ncitms-hub/app.py
MOD=/opt/ncitms-hub/ncitms_appearance.py
CONF=/etc/ncitms-portal/nginx.conf
HUB=ncitms-hub.service
PROXY=ncitms-portal.service
NGINX=/usr/sbin/nginx
exec 9>/run/lock/ncitms-appearance.lock
flock -n 9 || { echo 'STOP: proses upgrade lain berjalan.'; exit 1; }
for f in "$APP" "$MOD" "$CONF"; do [[ -f $f && ! -L $f ]] || { echo "STOP: file tidak sesuai: $f"; exit 1; }; done
systemctl is-active --quiet "$HUB"
systemctl is-active --quiet "$PROXY"
[[ $(systemctl show "$HUB" -p ExecStart --value) == *'/usr/bin/python3 /opt/ncitms-hub/app.py'* ]] || { echo 'STOP: service backend berbeda.'; exit 1; }
[[ $(systemctl show "$PROXY" -p ExecStart --value) == *'/etc/ncitms-portal/nginx.conf'* ]] || { echo 'STOP: service proxy berbeda.'; exit 1; }
work=$(mktemp -d /var/tmp/ncitms-hotfix.XXXXXXXX)
backup=''; changed=0
reload_proxy(){ systemctl reload "$PROXY" || { local p; p=$(systemctl show "$PROXY" -p MainPID --value); [[ $p =~ ^[0-9]+$ && $p -gt 1 ]] && kill -HUP "$p"; }; }
health(){ local p=$1; for i in {1..15}; do if curl --noproxy '*' -fsS --max-time 3 "http://127.0.0.1:$p/" | grep -F 'NCITMS-APPEARANCE-3.1' >/dev/null; then return 0; fi; sleep 1; done; return 1; }
cleanup(){ local rc=$?; trap - EXIT; set +e; if (( rc != 0 && changed )); then echo '[FAIL] Memulihkan source dan konfigurasi sebelum hotfix.'; if cp -a "$backup/app.py" "$APP" && cp -a "$backup/ncitms_appearance.py" "$MOD" && cp -a "$backup/nginx.conf" "$CONF" && systemctl restart "$HUB" && "$NGINX" -t -c "$CONF" && reload_proxy && health 8095; then echo '[OK] Rollback lokal berhasil.'; else echo '[WARN] Rollback belum terverifikasi. Periksa journal.'; fi; fi; rm -rf -- "$work"; [[ -z $backup ]] || echo "Backup: $backup"; exit "$rc"; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf '\n===== AUDIT SEBELUM HOTFIX =====\n'
# Print only diagnostic categories, not raw requests, credentials or user data.
if [[ -r /var/log/nginx/ncitms-portal-error.log ]]; then
  tail -n 300 /var/log/nginx/ncitms-portal-error.log | python3 -c 'import sys; from collections import Counter; c=Counter(); keys=("Permission denied","No such file or directory","No space left on device","client_body_temp","client intended to send too large body","upstream prematurely closed","upstream timed out","read-only file system"); lines=[s for s in sys.stdin if "/admin/appearance" in s]; print("Log terkait appearance:",len(lines)); c.update(k for s in lines for k in keys if k.lower() in s.lower()); print("Kategori:",dict(c))'
fi
journalctl -u "$HUB" --since '1 hour ago' --no-pager -o cat | grep -E '^POST: internal error|^GET: internal error|^Appearance: internal error' | sort | uniq -c || true
"$NGINX" -t -c "$CONF"
health 8095
python3 - "$APP" "$MOD" "$CONF" "$work" <<'PY'
import ast, re, sys
from pathlib import Path
app, mod, conf, out = map(Path, sys.argv[1:])
a,m,c = [p.read_text() for p in (app,mod,conf)]
def once(s, old, new):
    if s.count(old)!=1: raise SystemExit('STOP: source live tidak cocok dengan V3.1: '+old[:100])
    return s.replace(old,new,1)
if 'NCITMS-APPEARANCE-3.1' not in a or 'def normalized_logo(data):' not in m:
    raise SystemExit('STOP: upgrade V3.1 tidak terdeteksi.')
hosts=[n.value.value for n in ast.parse(a).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='HOST' for t in n.targets) and isinstance(n.value,ast.Constant)]
if hosts!=['registration.example.com']:
    raise SystemExit('STOP: HOST backend berbeda dari registration.example.com. Audit konfigurasi diperlukan.')
# Browser same-origin POST must not have Origin rewritten to null by no-referrer.
if "self.send_header('Referrer-Policy','same-origin')" not in a:
    a=once(a,"self.send_header('Referrer-Policy','no-referrer')","self.send_header('Referrer-Policy','same-origin')")
# Permit null only on browser same-origin requests (plus mandatory auth/CSRF below).
old="        if self.headers.get('Origin') not in (None,'https://'+g['HOST']):return self.send('Origin tidak diizinkan',403)"
new="""        # NCITMS-HOTFIX-3.1.1: support same-origin browser navigation from older cached pages.
        origin=self.headers.get('Origin')
        fetch_site=self.headers.get('Sec-Fetch-Site')
        if fetch_site in ('cross-site','same-site') or (origin not in (None,'https://'+g['HOST']) and not (origin=='null' and fetch_site=='same-origin')):
            return self.send('Origin tidak diizinkan. Buka ulang halaman admin.',403)"""
if '# NCITMS-HOTFIX-3.1.1:' not in m:
    m=once(m,old,new)
    # Preserve diagnostics without dumping user input or images.
    m=once(m,'import html, hmac, io, re, warnings, hashlib','import html, hmac, io, re, warnings, hashlib, sys')
    m=once(m,"    def post(self):\n        if urlsplit(self.path).path!=APPEARANCE:return original_post(self)","""    def post(self):
        if urlsplit(self.path).path!=APPEARANCE:return original_post(self)
        try:
            return appearance_post(self)
        except (BrokenPipeError,ConnectionResetError):
            raise
        except Exception as exc:
            print('Appearance: internal error '+type(exc).__name__,file=sys.stderr,flush=True)
            raise
    def appearance_post(self):""")
# Scope request-body buffer to just this route; avoids Nginx disk spill within the existing limit.
pattern=r'(?m)^[ \t]*location\s+=\s+/admin/appearance\s*\{[^{}]*\}'
matches=list(re.finditer(pattern,c))
if len(matches)!=1: raise SystemExit('STOP: exact location /admin/appearance tidak unik.')
b=matches[0].group()
if not re.search(r'proxy_pass\s+http://127\.0\.0\.1:8096\s*;',b) or not re.search(r'client_max_body_size\s+1100k\s*;',b):
    raise SystemExit('STOP: proxy atau limit upload berbeda dari V3.1.')
if re.search(r'\bclient_body_buffer_size\s+',b):
    if not re.search(r'\bclient_body_buffer_size\s+1100k\s*;',b):raise SystemExit('STOP: custom body buffer sudah ada; perlu audit.')
else:
    b=once(b,'client_max_body_size 1100k;','client_max_body_size 1100k;\n            client_body_buffer_size 1100k;')
if re.search(r'\bclient_body_in_file_only\s+',b):
    if not re.search(r'\bclient_body_in_file_only\s+off\s*;',b):raise SystemExit('STOP: custom body file setting; perlu audit.')
else:
    b=once(b,'client_body_buffer_size 1100k;','client_body_buffer_size 1100k;\n            client_body_in_file_only off;')
c=c[:matches[0].start()]+b+c[matches[0].end():]
compile(a,str(app),'exec');compile(m,str(mod),'exec')
for name,data in [('app.py',a),('ncitms_appearance.py',m),('nginx.conf',c)]: (out/name).write_text(data)
print('[PASS] Patch source disiapkan. HOST terverifikasi, autentikasi dan CSRF tetap aktif.')
PY
"$NGINX" -t -c "$work/nginx.conf"
install -d -m 0700 /var/backups/ncitms-portal
backup=$(mktemp -d /var/backups/ncitms-portal/appearance-v3.1.1-XXXXXXXX)
cp -a "$APP" "$MOD" "$CONF" "$backup/"
changed=1
python3 - "$work" "$APP" "$MOD" "$CONF" <<'PY'
import os,stat,sys,tempfile
from pathlib import Path
w,*dest=map(Path,sys.argv[1:])
for p in dest:
    st=p.stat(); fd,tmp=tempfile.mkstemp(prefix='.ncitms-hotfix-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write((w/p.name).read_bytes());f.flush();os.fsync(f.fileno())
        os.chown(tmp,st.st_uid,st.st_gid);os.chmod(tmp,stat.S_IMODE(st.st_mode));os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
PY
systemctl restart "$HUB"
health 8096
"$NGINX" -t -c "$CONF"
reload_proxy
health 8095
headers=$(curl --noproxy '*' -fsS --max-time 5 -D - -o /dev/null http://127.0.0.1:8095/admin/)
grep -Eiq '^Referrer-Policy: same-origin[[:space:]]*$' <<< "$headers"
# No credentials used; this does not prove authenticated uploads succeed.
status=$(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' -X POST http://127.0.0.1:8095/admin/appearance -d 'action=theme')
[[ $status == 403 ]] || { echo "STOP: POST anonim seharusnya 403, aktual $status"; exit 1; }
changed=0
printf '\n[PASS] HOTFIX V3.1.1 aktif; portal lokal, header dan penolakan POST anonim terverifikasi.\n'
echo 'Login ulang lewat HTTPS publik, simpan tema dan uji logo PNG/JPEG/WebP <= 1 MiB.'
echo 'Database, form, akun admin dan layanan Nextcloud tidak diubah.'
