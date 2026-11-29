#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo 'Jalankan sudo bash install.sh'; exit 1; }
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
APP=/opt/ncitms-hub/app.py; OLD=/opt/ncitms-hub/ncitms_appearance.py; MOD=/opt/ncitms-hub/ncitms_builder.py
CONF=/etc/ncitms-portal/nginx.conf; DB=/var/lib/ncitms-hub/hub.sqlite3
HUB=ncitms-hub.service; PROXY=ncitms-portal.service; NGINX=/usr/sbin/nginx
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9 || { echo 'Upgrade lain aktif.'; exit 1; }
for f in "$APP" "$OLD" "$CONF" "$DB"; do [[ -f $f && ! -L $f ]] || { echo "STOP: $f tidak sesuai"; exit 1; }; done
[[ ! -e $MOD ]] || { echo 'STOP: builder sudah ada.'; exit 1; }
systemctl is-active --quiet "$HUB"; systemctl is-active --quiet "$PROXY"
[[ $(systemctl show "$HUB" -p User --value) == ncitms-hub ]]
[[ $(systemctl show "$HUB" -p ExecStart --value) == *'/usr/bin/python3 /opt/ncitms-hub/app.py'* ]]
[[ $(systemctl show "$PROXY" -p ExecStart --value) == *'/etc/ncitms-portal/nginx.conf'* ]]
runuser -u ncitms-hub -- /usr/bin/python3 -c 'from PIL import Image; from zoneinfo import ZoneInfo; ZoneInfo("Asia/Jakarta"); assert hasattr(Image,"Resampling")'
WORK=$(mktemp -d /var/tmp/ncitms-builder.XXXXXXXX); BACKUP=''; changed=0
reload_proxy(){ local p; p=$(systemctl show "$PROXY" -p MainPID --value); [[ $p =~ ^[0-9]+$ && $p -gt 1 ]]; kill -HUP "$p"; }
health(){ local port=$1 marker=$2 path=${3:-/} body; for i in {1..20}; do if body=$(curl --noproxy '*' -sS --max-time 3 "http://127.0.0.1:$port$path" 2>/dev/null) && [[ $body == *"$marker"* ]]; then return 0; fi; sleep 1; done; return 1; }
cleanup(){ local rc=$?; trap - EXIT; set +e; if ((rc!=0 && changed)); then echo '[ROLLBACK] Memulihkan source dan Nginx (database tidak ditimpa).'; if cp -a "$BACKUP/app.py" "$APP" && cp -a "$BACKUP/nginx.conf" "$CONF" && rm -f "$MOD" && systemctl restart "$HUB" && "$NGINX" -t -c "$CONF" && reload_proxy && health 8095 NCITMS-APPEARANCE-3.1; then echo '[PASS] rollback lokal'; else echo '[WARN] rollback belum terverifikasi'; fi; fi; rm -rf "$WORK"; [[ -z $BACKUP ]] || echo "Backup: $BACKUP"; exit "$rc"; }
trap cleanup EXIT; trap 'exit 130' INT; trap 'exit 143' TERM
"$NGINX" -t -c "$CONF"
health 8095 NCITMS-APPEARANCE-3.1
python3 "$HERE/patch.py" "$APP" "$OLD" "$CONF" "$WORK"
python3 - "$HERE/ncitms_builder.py" <<'PY'
import sys
from pathlib import Path
compile(Path(sys.argv[1]).read_text(),sys.argv[1],'exec')
PY
"$NGINX" -t -c "$WORK/nginx.conf"
install -d -m 0700 /var/backups/ncitms-portal
BACKUP=$(mktemp -d /var/backups/ncitms-portal/builder-v3.2-XXXXXXXX)
cp -a "$APP" "$OLD" "$CONF" "$BACKUP/"
python3 - "$DB" "$BACKUP/hub.sqlite3" <<'PY'
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as src,sqlite3.connect(sys.argv[2]) as dst:
    src.backup(dst)
    assert dst.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    assert {'admins','forms','sessions','appearance_v31'} <= {r[0] for r in dst.execute("SELECT name FROM sqlite_master WHERE type='table'")}
print('[PASS] Backup SQLite konsisten')
PY
changed=1
install -m 0644 -o root -g root "$HERE/ncitms_builder.py" "$MOD"
python3 - "$WORK" "$APP" "$CONF" <<'PY'
import sys,os,stat,tempfile
from pathlib import Path
w,*dest=map(Path,sys.argv[1:])
for p in dest:
    st=p.stat();fd,tmp=tempfile.mkstemp(prefix='.builder-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write((w/p.name).read_bytes());f.flush();os.fsync(f.fileno())
        os.chown(tmp,st.st_uid,st.st_gid);os.chmod(tmp,stat.S_IMODE(st.st_mode));os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
PY
systemctl restart "$HUB"; health 8096 NCITMS-BUILDER-3.2
"$NGINX" -t -c "$CONF"; reload_proxy
health 8095 NCITMS-BUILDER-3.2; health 8095 'Admin Login' /admin/
for endpoint in builder builder-upload; do
    code=$(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:8095/admin/$endpoint" -d 'action=publish')
    [[ $code == 403 ]] || { echo "FAIL: POST anonim $endpoint $code"; exit 1; }
done
code=$(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8095/admin/builder-preview)
[[ $code == 303 ]]
changed=0
printf '\n[PASS] NCITMS BUILDER V3.2 AKTIF LOKAL\n'
for svc in "$HUB" "$PROXY" cloudflared.service ncitms-sync.timer; do printf '%s: ' "$svc"; systemctl is-active "$svc" || true; done
echo 'Uji login, simpan draft, upload, preview, publikasi melalui HTTPS publik. Jangan anggap tes anonim sebagai uji browser.'
