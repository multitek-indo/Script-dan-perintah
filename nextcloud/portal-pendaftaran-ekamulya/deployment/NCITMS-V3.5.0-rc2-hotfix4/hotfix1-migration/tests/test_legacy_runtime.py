#!/usr/bin/env python3
"""Self-contained isolated legacy runtime/rollback test; no live VPS files."""
import sys,tempfile,shutil,subprocess
from pathlib import Path
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'tools'));from prepare import patch_app
with tempfile.TemporaryDirectory(prefix='ncitms-migration-runtime-') as td:
 q=Path(td);(q/'src').mkdir();(q/'tools').mkdir();(q/'tests').mkdir()
 for f in ('ncitms_appearance.py','ncitms_builder.py'):shutil.copy2(P/'tests/fixtures'/f,q/'src'/f)
 shutil.copy2(P/'src/ncitms_training.py',q/'src/ncitms_training.py');shutil.copy2(P/'tools/backupdb.py',q/'tools/backupdb.py');shutil.copy2(P/'tests/fixtures/app_v34.py',q/'src/legacy.py')
 (q/'src/app.py').write_text(patch_app((q/'src/legacy.py').read_text()))
 for f in ('test_fresh_helpers.py','training_case.py'):shutil.copy2(P/'tests'/f,q/'tests'/f)
 shutil.copy2(P/'tests/render-legacy-nginx.py',q/'tools/render-nginx.py')
 subprocess.run([sys.executable,str(q/'tests/training_case.py')],check=True,env={**__import__('os').environ,'PYTHONPATH':str(P/'tools')})
