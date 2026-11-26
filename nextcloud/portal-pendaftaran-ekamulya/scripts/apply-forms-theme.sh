#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
CSS=${1:?Usage: apply-forms-theme.sh path/to/theme.css}
APP=theming_customcss
[[ -f $CSS ]]
nextcloud.occ app:list | awk '/^Enabled:/{enabled=1;next}/^Disabled:/{enabled=0;next} enabled && /theming_customcss:/{found=1} END{exit !found}' || { echo 'STOP: Aktifkan app Custom CSS dahulu'; exit 1; }
B=/var/backups/ncitms-forms-theme/$(date +%Y%m%d-%H%M%S)
install -d -m 0700 "$B"
nextcloud.occ config:app:get "$APP" customcss --default-value='' > "$B/customcss-original.css"
python3 - "$B" "$CSS" <<'PY'
import re,sys
from pathlib import Path
b=Path(sys.argv[1]); theme=Path(sys.argv[2]).read_text(); original=(b/'customcss-original.css').read_text()
for block in ('NCITMS FORMS THEME','NCITMS MOBILE FOOTER FIX V1.1'):
 start=f'/* BEGIN {block} */'; end=f'/* END {block} */'
 if theme.count(start)!=1 or theme.count(end)!=1: raise SystemExit('Tema tidak lengkap')
 if original.count(start)!=original.count(end): raise SystemExit('Blok CSS lama tidak lengkap')
 original=re.sub(re.escape(start)+r'.*?'+re.escape(end),'',original,flags=re.S)
(b/'customcss-combined.css').write_text(original.rstrip()+'\n\n'+theme)
PY
nextcloud.occ config:app:set "$APP" customcss --value="$(cat "$B/customcss-combined.css")"
nextcloud.occ config:app:set "$APP" cachebuster --value="$(date +%s)"
nextcloud.occ config:app:get "$APP" customcss > "$B/customcss-installed.css"
grep -qF 'END NCITMS MOBILE FOOTER FIX V1.1' "$B/customcss-installed.css"
echo "[PASS] Tema tersimpan. Uji HP/desktop. Backup: $B"
