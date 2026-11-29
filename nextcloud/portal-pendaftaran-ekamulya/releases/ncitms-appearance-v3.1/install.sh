#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo 'Jalankan dengan sudo.'; exit 1; }
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
APP=/opt/ncitms-hub/app.py
MOD=/opt/ncitms-hub/ncitms_appearance.py
CONF=/etc/ncitms-portal/nginx.conf
DB=/var/lib/ncitms-hub/hub.sqlite3
SERVICE=ncitms-hub.service
PROXY=ncitms-portal.service
NGINX=/usr/sbin/nginx
B=$(mktemp -d /var/tmp/ncitms-appearance.XXXXXXXX)
BACKUP=''
changed=0
reload_proxy(){ systemctl reload "$PROXY" 2>/dev/null || { local pid; pid=$(systemctl show "$PROXY" -p MainPID --value); [[ $pid =~ ^[0-9]+$ && $pid -gt 1 ]]; kill -HUP "$pid"; }; }
wait_page(){ local url=$1 marker=$2 body; for i in {1..15}; do if body=$(curl --noproxy '*' -fsS --max-time 3 "$url") && [[ $body == *"$marker"* ]]; then return 0; fi; sleep 1; done; return 1; }
cleanup(){ local rc=$?; trap - EXIT; set +e; if (( rc != 0 && changed == 1 )); then
  echo '[FAIL] Mengembalikan aplikasi dan Nginx lama. Database tidak ditimpa.'
  cp -a "$BACKUP/app.py" "$APP" && cp -a "$BACKUP/nginx.conf" "$CONF" && rm -f "$MOD" && systemctl restart "$SERVICE" && "$NGINX" -t -c "$CONF" && reload_proxy && wait_page http://127.0.0.1:8095/ 'NCITMS-HUB-3.0' && echo '[PASS] Rollback lokal berhasil.' || echo '[WARN] Rollback belum terverifikasi; periksa journal dan backup.'
fi; rm -rf -- "$B"; [[ -z "$BACKUP" ]] || echo "Backup: $BACKUP"; exit "$rc"; }
trap cleanup EXIT
exec 9>/run/lock/ncitms-appearance.lock
flock -n 9 || { echo 'STOP: installer lain sedang berjalan.'; exit 1; }
for f in "$APP" "$CONF" "$DB"; do [[ -f $f && ! -L $f ]] || { echo "STOP: file tidak sesuai: $f"; exit 1; }; done
[[ ! -e "$MOD" ]] || { echo 'STOP: modul sudah ada; tidak menimpa.'; exit 1; }
systemctl is-active --quiet "$SERVICE"; systemctl is-active --quiet "$PROXY"
[[ $(systemctl show "$SERVICE" -p User --value) == ncitms-hub ]] || { echo 'STOP: user service berbeda.'; exit 1; }
[[ $(systemctl show "$SERVICE" -p ExecStart --value) == *'/usr/bin/python3 /opt/ncitms-hub/app.py'* ]] || { echo 'STOP: ExecStart berbeda.'; exit 1; }
runuser -u ncitms-hub -- /usr/bin/python3 -c 'from PIL import Image,ImageOps; assert hasattr(Image,"Resampling")' || { echo 'STOP: Pillow belum tersedia. Jalankan sudo apt-get install --no-install-recommends python3-pil lalu ulangi.'; exit 1; }
"$NGINX" -t -c "$CONF"
wait_page http://127.0.0.1:8096/ 'NCITMS-HUB-3.0'; wait_page http://127.0.0.1:8095/admin/ 'Admin Login'
/usr/bin/python3 "$HERE/patch.py" "$APP" "$CONF" "$B"
/usr/bin/python3 - "$HERE/ncitms_appearance.py" <<'PY'
import sys
from pathlib import Path
compile(Path(sys.argv[1]).read_text(),sys.argv[1],'exec')
PY
# Check the candidate Nginx file before any changes.
"$NGINX" -t -c "$B/nginx.conf"
install -d -m 0700 /var/backups/ncitms-portal
BACKUP=$(mktemp -d /var/backups/ncitms-portal/appearance-v3.1-XXXXXXXX)
cp -a "$APP" "$BACKUP/app.py"; cp -a "$CONF" "$BACKUP/nginx.conf"
/usr/bin/python3 - "$DB" "$BACKUP/hub.sqlite3" <<'PY'
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as src, sqlite3.connect(sys.argv[2]) as dest:
    src.backup(dest)
    assert dest.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    assert {'admins','forms','sessions','attempts'} <= {r[0] for r in dest.execute("SELECT name FROM sqlite_master WHERE type='table'")}
print('[PASS] Snapshot SQLite konsisten.')
PY
changed=1
install -m 0644 -o root -g root "$HERE/ncitms_appearance.py" "$MOD"
# Preserve ownership and mode of live source/config; replace atomically.
/usr/bin/python3 - "$B" "$APP" "$CONF" <<'PY'
import sys,os,tempfile,stat
from pathlib import Path
b,app,conf=map(Path,sys.argv[1:])
for src,dst in [(b/'app.py',app),(b/'nginx.conf',conf)]:
    st=dst.stat();fd,tmp=tempfile.mkstemp(prefix='.appearance-',dir=dst.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
        os.chown(tmp,st.st_uid,st.st_gid);os.chmod(tmp,stat.S_IMODE(st.st_mode));os.replace(tmp,dst)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
PY
systemctl restart "$SERVICE"
wait_page http://127.0.0.1:8096/ 'NCITMS-APPEARANCE-3.1'
"$NGINX" -t -c "$CONF"; reload_proxy
wait_page http://127.0.0.1:8095/ 'NCITMS-APPEARANCE-3.1'; wait_page http://127.0.0.1:8095/admin/ 'Admin Login'
status=$(curl --noproxy '*' -sS -o /dev/null -w '%{http_code}' --max-time 5 -X POST http://127.0.0.1:8095/admin/appearance -d 'action=theme')
[[ $status == 403 ]] || { echo "STOP: endpoint anonim seharusnya 403, aktual $status"; exit 1; }
changed=0
printf '\n[PASS] Appearance Manager V3.1 aktif pada portal lokal.\n'
echo 'Buka https://registration.example.com/admin/ dan login untuk uji tema/logo.'
echo 'Tidak ada perubahan pada Nextcloud Forms, Tables, timer sinkronisasi, atau akun admin.'
