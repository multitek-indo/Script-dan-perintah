#!/usr/bin/env bash
set -Eeuo pipefail
export SYSTEMD_PAGER=cat PAGER=cat SYSTEMD_COLORS=0
for s in ncitms-hub.service ncitms-portal.service; do printf '%s: ' "$s"; systemctl is-active "$s"; done
printf 'Backup timer: '; systemctl is-active ncitms-backup.timer || true
body=$(curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8095/)
[[ $body == *'content="NCITMS-BUILDER-3.4"'* && $body == *'NCITMS-DEPLOYMENT-3.5.0-rc2'* && $body == *'href="/programs"'* ]] || { echo 'STOP: marker training/portal tidak sesuai (periksa maintenance)'; exit 1; }
for p in builder builder-upload training; do [[ $(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:8095/admin/$p" -d 'action=publish') == 403 ]]; done
catalogue=$(curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8095/programs)
[[ $catalogue == *'Katalog program pelatihan'* ]]
[[ $(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8095/verify-certificate?token=guess) == 404 ]]
[[ $(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8095/admin/training) == 303 ]]
[[ $(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8095/admin/) == 200 ]]
/usr/bin/python3 - <<'PY'
import sqlite3
with sqlite3.connect('file:/var/lib/ncitms-hub/hub.sqlite3?mode=ro',uri=True) as c:
 assert c.execute('PRAGMA quick_check').fetchone()==('ok',)
 assert not list(c.execute('PRAGMA foreign_key_check'))
 for t in ('admins','forms','builder_state','builder_media','builder_operators','training_org','training_program','training_person','training_cert','training_membership'):
  print(t+':',c.execute('SELECT count(*) FROM '+t).fetchone()[0])
PY
printf '\n===== STORAGE =====\n'
df -h /var/lib/ncitms-hub /opt/ncitms-hub
printf '\n===== BACKUP TERSEDIA =====\n'
if [[ -d /var/backups/ncitms-portal ]]; then find /var/backups/ncitms-portal -maxdepth 1 -type d -name 'PORTABLE-*' -printf '%TY-%Tm-%Td %TH:%TM %f\n' | sort -r | sed -n '1,10p'; fi
echo '[PASS] Health lokal, auth anonim, SQLite dan relasi pelatihan. HTTPS publik perlu diuji terpisah.'
