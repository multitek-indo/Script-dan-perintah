#!/usr/bin/env bash
# Read-only export of verified legacy V3.4 portal; no service restart.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Gunakan sudo'; exit 1; }
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
[[ -f /opt/ncitms-hub/app.py && -f /var/lib/ncitms-hub/hub.sqlite3 ]]
[[ $(sha256sum /opt/ncitms-hub/ncitms_builder.py | cut -d' ' -f1) == $(sha256sum "$HERE/src/ncitms_builder.py" | cut -d' ' -f1) ]] || { echo 'STOP: hanya baseline modul V3.4 yang cocok; audit versi dulu.'; exit 1; }
install -d -m 0700 /var/backups/ncitms-portal
T=$(mktemp -d /var/backups/ncitms-portal/PORTABLE-LEGACY-XXXXXX)
/usr/bin/python3 - "$HERE/tools/backupdb.py" "$T" <<'PY'
import ast,sys,sqlite3,json,re
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).parent))
from backupdb import snapshot,sha
out=Path(sys.argv[2]);p=Path('/opt/ncitms-hub/app.py');db=Path('/var/lib/ncitms-hub/hub.sqlite3')
vals={}
for n in ast.parse(p.read_text()).body:
 if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str):
  for t in n.targets:
   if isinstance(t,ast.Name) and t.id in ('HOST','NC'):vals[t.id]=n.value.value
if set(vals)!= {'HOST','NC'}:raise SystemExit('STOP: host/domain legacy tidak ditemukan secara statis')
snapshot(db,out/'hub.sqlite3')
with sqlite3.connect(out/'hub.sqlite3') as c:
 cfg=json.loads(c.execute('SELECT published FROM builder_state WHERE id=1').fetchone()[0])
manifest={'format':1,'builder':'3.4','sha256':sha(out/'hub.sqlite3'),'config':{'NCITMS_NAME':cfg['name'],'NCITMS_HOST':vals['HOST'],'NCITMS_NEXTCLOUD':vals['NC']}}
(out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
PY
echo "[PASS] Export portal legacy V3.4: $T"
echo 'Transfer privat ke VPS tujuan. Tidak mencakup Nextcloud Forms/Tables atau sync.'
