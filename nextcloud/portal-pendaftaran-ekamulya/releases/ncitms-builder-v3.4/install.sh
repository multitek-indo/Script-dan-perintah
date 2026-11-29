#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo 'Gunakan sudo'; exit 1; }
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
MOD=/opt/ncitms-hub/ncitms_builder.py
DB=/var/lib/ncitms-hub/hub.sqlite3
HUB=ncitms-hub.service
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
[[ -f $MOD && ! -L $MOD && -f $DB && ! -L $DB ]]
systemctl is-active --quiet "$HUB"; systemctl is-active --quiet ncitms-portal.service
[[ $(systemctl show "$HUB" -p ExecStart --value) == *'/usr/bin/python3 /opt/ncitms-hub/app.py'* ]]
EXPECTED='c16bf059054f1320dcbe09ecdec21454f3d31d5fa8464449244949ef243e74fa'
CURRENT=$(sha256sum "$MOD" | cut -d' ' -f1)
NEW=$(sha256sum "$HERE/ncitms_builder.py" | cut -d' ' -f1)
if [[ $CURRENT == "$NEW" ]]; then echo 'V3.4 sudah terpasang; jalankan audit.sh'; exit 0; fi
[[ $CURRENT == "$EXPECTED" ]] || { echo 'STOP: source VPS berbeda dari paket V3.3.2 asli; tidak ada perubahan.'; exit 1; }
/usr/bin/python3 - "$HERE/ncitms_builder.py" <<'PY'
from pathlib import Path
import sys
compile(Path(sys.argv[1]).read_text(),sys.argv[1],'exec')
PY
health(){ local marker=$1 body; for i in {1..20}; do if body=$(curl --noproxy '*' -sS --max-time 3 http://127.0.0.1:8095/ 2>/dev/null) && [[ $body == *"content=\"$marker\""* ]]; then return 0; fi; sleep 1; done; return 1; }
health NCITMS-BUILDER-3.3.2
install -d -m 0700 /var/backups/ncitms-portal
BACKUP=$(mktemp -d /var/backups/ncitms-portal/builder-v3.4-XXXXXXXX)
cp -a "$MOD" "$BACKUP/ncitms_builder.py"
/usr/bin/python3 - "$DB" "$BACKUP/hub.sqlite3" <<'PY'
import sqlite3,sys
with sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True) as src,sqlite3.connect(sys.argv[2]) as dst:
    src.backup(dst)
    assert dst.execute('PRAGMA quick_check').fetchone()[0]=='ok'
print('[PASS] Snapshot SQLite konsisten')
PY
changed=0
finish(){ local rc=$?; trap - EXIT; set +e; if ((rc!=0 && changed)); then echo '[ROLLBACK] Mengembalikan modul V3.3.2'; cp -a "$BACKUP/ncitms_builder.py" "$MOD" && systemctl restart "$HUB" && health NCITMS-BUILDER-3.3.2 || echo '[WARN] Rollback perlu diperiksa'; fi; echo "Backup: $BACKUP"; exit "$rc"; }
trap finish EXIT; trap 'exit 130' INT; trap 'exit 143' TERM
changed=1
install -m 0644 -o root -g root "$HERE/ncitms_builder.py" "$MOD.new"
mv -f "$MOD.new" "$MOD"
systemctl restart "$HUB"
health NCITMS-BUILDER-3.4
for path in builder builder-upload; do
    code=$(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:8095/admin/$path" -d 'action=publish')
    [[ $code == 403 ]]
done
changed=0
echo '[PASS] NCITMS BUILDER V3.4 AKTIF LOKAL'
echo 'Uji pencarian, pengumuman, login Super Admin dan Operator Portal melalui HTTPS.'
