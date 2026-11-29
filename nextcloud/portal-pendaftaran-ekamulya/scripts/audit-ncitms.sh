#!/usr/bin/env bash
# Read-only application audit; does not print credentials or participant answers.
set -uo pipefail
export SYSTEMD_PAGER=cat SYSTEMD_COLORS=0 TZ=Asia/Jakarta
FID=${FORM_ID:-1}; TID=${TABLE_ID:-3}; SID_CID=${SUBMISSION_COLUMN_ID:-14}
PUBLIC=${PORTAL_URL:-https://registration.example.com/}
for v in "$FID" "$TID" "$SID_CID"; do [[ $v =~ ^[0-9]+$ ]] || exit 1; done
echo '=== VERSION / SERVICES ==='
timeout 20s nextcloud.occ status
timeout 20s nextcloud.occ app:list | grep -E 'forms:|tables:|theming_customcss:' || true
for s in ncitms-hub.service ncitms-portal.service ncitms-sync.service ncitms-sync.timer cloudflared.service snap.nextcloud.apache.service; do
 echo "--- $s"; timeout 8s systemctl show "$s" --no-pager -p LoadState -p ActiveState -p SubState -p UnitFileState -p Result -p ExecMainStatus || true
done
ss -lntp | grep -E ':(80|443|8095|8096)\b' || true
timeout 8s systemctl list-timers --all --no-pager | grep ncitms || true
for f in /opt/ncitms-hub/app.py /opt/ncitms-sync/sync.py /opt/ncitms-sync/sync-v2.py /var/lib/ncitms-hub/hub.sqlite3 /etc/ncitms-portal/nginx.conf; do
 if [[ -e "$f" ]]; then ls -ld "$f"; else echo "[MISSING] $f"; fi
done
python3 - <<'PY'
from pathlib import Path
import sqlite3
p=Path('/var/lib/ncitms-hub/hub.sqlite3')
if p.is_file():
 with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=5) as c:
  print('SQLite:',c.execute('PRAGMA quick_check').fetchone()[0])
  for t in ('admins','forms','sessions'):
   print(t,c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0])
PY
for url in http://127.0.0.1:8096/ http://127.0.0.1:8095/ "$PUBLIC"; do
 echo "=== HTTP $url ==="
 if page=$(curl -fsS --max-time 10 "$url"); then
  [[ $page == *NCITMS-HUB-3.0* ]] && echo 'Hub V3.0' || echo 'HTTP OK, marker berbeda'
 else echo 'HTTP gagal'; fi
done
for f in pending pending-column-v2; do
 if [[ -e /var/lib/ncitms-sync/$f ]]; then echo "[WARN] marker $f tersedia"; else echo "[OK] marker $f tidak ada"; fi
done
echo '=== METADATA NEXTCLOUD (READ ONLY) ==='
if DB=$(timeout 20s nextcloud.occ config:system:get dbname) && P=$(timeout 20s nextcloud.occ config:system:get dbtableprefix); then
 P=${P:-oc_}
 if [[ $DB =~ ^[A-Za-z0-9_]+$ && $P =~ ^[A-Za-z0-9_]+$ ]]; then
 timeout 30s nextcloud.mysql-client --batch "$DB" <<SQL
START TRANSACTION READ ONLY;
SELECT id,title FROM \`${P}forms_v2_forms\` ORDER BY id;
SELECT id,title,uuid FROM \`${P}tables_tables\` ORDER BY id;
SELECT id AS qid,\`order\`,type,text,is_required FROM \`${P}forms_v2_questions\` WHERE form_id=$FID AND \`order\`<>0 ORDER BY \`order\`;
SELECT o.question_id,o.id,o.text FROM \`${P}forms_v2_options\` o JOIN \`${P}forms_v2_questions\` q ON q.id=o.question_id WHERE q.form_id=$FID AND q.\`order\`<>0 ORDER BY q.id,o.id;
SELECT id AS cid,title,type,subtype,technical_name,selection_options FROM \`${P}tables_columns\` WHERE table_id=$TID ORDER BY id;
SELECT COUNT(*) AS forms_total FROM \`${P}forms_v2_submissions\` WHERE form_id=$FID;
SELECT COUNT(*) AS tables_total FROM \`${P}tables_row_sleeves\` WHERE table_id=$TID;
SELECT s.id AS missing_sid FROM \`${P}forms_v2_submissions\` s WHERE s.form_id=$FID AND NOT EXISTS (SELECT 1 FROM \`${P}tables_row_sleeves\` r JOIN \`${P}tables_row_cells_text\` c ON c.row_id=r.id WHERE r.table_id=$TID AND c.column_id=$SID_CID AND TRIM(c.value)=CAST(s.id AS CHAR));
SELECT COUNT(*) AS duplicate_sid_groups FROM (SELECT TRIM(c.value) FROM \`${P}tables_row_cells_text\` c JOIN \`${P}tables_row_sleeves\` r ON r.id=c.row_id WHERE r.table_id=$TID AND c.column_id=$SID_CID GROUP BY TRIM(c.value) HAVING COUNT(*)>1) d;
ROLLBACK;
SQL
 else echo '[WARN] DB/prefix tidak valid'; fi
else echo '[WARN] Konfigurasi DB gagal dibaca'; fi
echo '=== LOG SYNC ==='
timeout 10s journalctl -u ncitms-sync.service -n 80 --no-pager -o cat | grep -E 'SUMMARY|CREATE COLUMN|UPDATE COLUMN|ERROR|BLOCKED|PASS' || true
echo '=== AUDIT SELESAI ==='
