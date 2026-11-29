#!/usr/bin/env python3
"""Static checks only. Does not deploy or contact GitHub."""
from pathlib import Path
import hashlib, subprocess, re
root=Path(__file__).resolve().parents[1]
files=[p for p in root.rglob('*') if p.is_file() and '.git' not in p.parts]
for p in files:
    if p.suffix=='.py': compile(p.read_bytes(),str(p),'exec')
    elif p.suffix=='.sh': subprocess.run(['bash','-n',str(p)],check=True)
    if p.suffix in {'.db','.sqlite','.sqlite3','.pem','.key','.csv','.xlsx'} or p.name=='auth': raise SystemExit('Unexpected sensitive file: '+str(p))
    if p.suffix in {'.py','.sh','.md','.txt','.css'}:
        body=p.read_text(errors='replace')
        if re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY',body):
            if p.resolve()!=Path(__file__).resolve(): raise SystemExit('Potential secret pattern: '+str(p))
old=root/'releases/ncitms-builder-v3.3.2/ncitms_builder.py'
expected=re.search(r"EXPECTED='([a-f0-9]{64})'",(root/'releases/ncitms-builder-v3.4/install.sh').read_text()).group(1)
assert hashlib.sha256(old.read_bytes()).hexdigest()==expected, 'Baseline hash mismatch'
print(f'[PASS] {len(files)} files inspected; Python/Bash syntax, baseline hash, limited secret patterns')
print('Not a full security scan, integration test, deployment or restore test.')
