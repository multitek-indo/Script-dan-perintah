#!/usr/bin/env bash
set -Eeuo pipefail
for s in ncitms-hub.service ncitms-portal.service; do systemctl is-active "$s"; done
body=$(curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8095/)
[[ $body == *'content="NCITMS-BUILDER-3.4"'* ]] || { echo 'STOP: marker tidak sesuai'; exit 1; }
for p in builder builder-upload; do [[ $(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:8095/admin/$p" -d 'action=publish') == 403 ]]; done
/usr/bin/python3 - <<'PY'
import sqlite3
with sqlite3.connect('file:/var/lib/ncitms-hub/hub.sqlite3?mode=ro',uri=True) as c:
 assert c.execute('PRAGMA quick_check').fetchone()==('ok',)
 for t in ('admins','forms','builder_state','builder_media','builder_operators'):
  print(t+':',c.execute('SELECT count(*) FROM '+t).fetchone()[0])
PY
echo '[PASS] Health lokal, auth anonim, SQLite. HTTPS publik perlu diuji terpisah.'
