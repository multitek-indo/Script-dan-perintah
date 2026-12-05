#!/usr/bin/env python3
"""Prepare additive patch only, no execution of legacy source."""
import ast, hashlib, json, re, sqlite3, sys
from pathlib import Path
from contextlib import closing
EXPECTED={'app.py':'59fb9f4d274cf7d4ff15870e96bd2102f4f39beedf41d942f239c3fa43322a05','ncitms_appearance.py':'479a9afdbcbecec569da1e31a88c9b1dae1edfa833672c0966d9b6896a1d3ac8','ncitms_builder.py':'39553c16cc9efcc2219acdc218bbc68057db796e7204d4dba307c79a64e4f834'}

def once(s,old,new):
 if s.count(old)!=1:raise ValueError('Anchor tidak unik: '+old)
 return s.replace(old,new,1)

def values(s):
 t=ast.parse(s);v={}
 for n in t.body:
  if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str):
   for target in n.targets:
    if isinstance(target,ast.Name) and target.id in ('HOST','NC'):v[target.id]=n.value.value
 if set(v)!={'HOST','NC'} or any(not re.fullmatch(r'(?=.{1,253}$)[a-z0-9]+(?:[a-z0-9.-]*[a-z0-9])?\.[a-z0-9]+',x) for x in v.values()):raise ValueError('HOST/NC tidak valid')
 return v

def patch_app(s):
 values(s)
 if 'ncitms_training' in s:raise ValueError('Training module sudah ada')
 s=once(s,'builder_init = install_builder(globals())','builder_init = install_builder(globals())\nfrom ncitms_training import install as install_training\ntraining_init = install_training(globals())')
 s=once(s,'        builder_init()\n','        builder_init()\n        # Retain published institution name; do not reset Builder defaults.\n        with db() as training_db:\n            import json\n            NAME = json.loads(training_db.execute("SELECT published FROM builder_state WHERE id=1").fetchone()[0])["name"]\n        training_init()\n')
 compile(s,'app.py','exec');return s

def patch_nginx(s):
 if re.search(r'(?m)^\s*location\s+[^\n{]*(?:/programs|/verify-certificate)',s):raise ValueError('Route baru sudah ada')
 roots=list(re.finditer(r'(?m)^[ \t]*location\s+=\s+/\s*\{[^{}]*\}',s))
 if len(roots)!=1:raise ValueError('Route root tidak unik')
 m=roots[0];block=m.group()
 if not re.search(r'proxy_pass\s+http://127\.0\.0\.1:8096\s*;',block):raise ValueError('Route root bukan Hub')
 admin=re.findall(r'(?m)^[ \t]*location\s+\^~\s+/admin/\s*\{[^{}]*\}',s)
 if len(admin)!=1 or not re.search(r'proxy_pass\s+http://127\.0\.0\.1:8096\s*;',admin[0]):raise ValueError('Route admin tidak cocok')
 clones=[re.sub(r'(location\s+=\s+)/(?=\s*\{)',r'\g<1>'+route,block,count=1) for route in ('/programs','/verify-certificate')]
 return s[:m.end()]+'\n'+'\n'.join(clones)+s[m.end():]

def main():
 app,conf,db,out=map(Path,sys.argv[1:]);out.mkdir(exist_ok=True)
 for f,h in EXPECTED.items():
  p=app/f
  if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise SystemExit('STOP: baseline berbeda: '+f)
 s=(app/'app.py').read_text();v=values(s)
 with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
  if c.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('SQLite tidak sehat')
  name=json.loads(c.execute('SELECT published FROM builder_state WHERE id=1').fetchone()[0])['name']
  if c.execute('SELECT 1 FROM sqlite_master WHERE type="table" AND name LIKE "training_%"').fetchone():raise ValueError('Training schema sudah ada; audit manual diperlukan')
 if not isinstance(name,str) or not name or any(x in name for x in '\r\n\x00"'):raise ValueError('Nama lembaga tidak cocok dengan format metadata')
 (out/'app.py').write_text(patch_app(s));(out/'nginx.conf').write_text(patch_nginx(conf.read_text()))
 (out/'portal.env').write_text(f'NCITMS_NAME="{name}"\nNCITMS_HOST={v["HOST"]}\nNCITMS_NEXTCLOUD={v["NC"]}\n')
 print('[PASS] Baseline, DB, patch aditif dan route disiapkan')
if __name__=='__main__':main()
