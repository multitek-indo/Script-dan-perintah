#!/usr/bin/env python3
import sqlite3,sys,hashlib,json,re,os
from pathlib import Path
from contextlib import closing
TABLES={'admins','forms','sessions','attempts','appearance_v31','builder_state','builder_media','builder_backup','builder_audit','builder_stats','builder_operators','builder_operator_sessions'}
TRAINING={'training_org','training_membership','training_program','training_person','training_counter','training_cert','training_event'}
def has_training(p):
 with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as c:
  return TRAINING <= {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
def validate(p):
 with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as c:
  if list(c.execute('PRAGMA integrity_check'))!=[('ok',)]:raise ValueError('SQLite rusak')
  if not TABLES <= {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}:raise ValueError('Skema backup bukan Builder V3.4')
  if not c.execute('SELECT count(*) FROM admins').fetchone()[0]:raise ValueError('Tidak ada super admin')
  tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
  if TRAINING & tables and not TRAINING <= tables:raise ValueError('Skema pelatihan tidak lengkap')
  if TRAINING <= tables and list(c.execute('PRAGMA foreign_key_check')):raise ValueError('Relasi database pelatihan rusak')
def snapshot(source,dest):
 with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True,timeout=30)) as a,closing(sqlite3.connect(dest)) as b:
  a.backup(b)
 validate(dest)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def config(p):
 d={}
 for line in p.read_text().splitlines():
  if '=' not in line:continue
  k,v=line.split('=',1);d[k]=v.strip('"')
 return {k:d[k] for k in ('NCITMS_NAME','NCITMS_HOST','NCITMS_NEXTCLOUD')}
def prepare(src,dest,conf):
 if not src.is_dir():raise ValueError('Backup tidak ada')
 m=json.loads((src/'manifest.json').read_text());db=src/'hub.sqlite3'
 if m['format']!=1 or sha(db)!=m['sha256']:raise ValueError('Checksum gagal')
 if m['config']['NCITMS_NEXTCLOUD']!=config(conf)['NCITMS_NEXTCLOUD']:raise ValueError('Domain Nextcloud berbeda; migrasi URL belum didukung')
 validate(db)
 if m.get('training') and not has_training(db):raise ValueError('Backup kehilangan skema pelatihan')
 snapshot(db,dest)
 with sqlite3.connect(dest) as c:
  for t in ('sessions','attempts','builder_operator_sessions'):c.execute('DELETE FROM '+t)
 validate(dest)
if __name__=='__main__':
 mode,*args=sys.argv[1:];p=list(map(Path,args))
 if mode=='snapshot':
  db,out,conf=p;snapshot(db,out/'hub.sqlite3');(out/'manifest.json').write_text(json.dumps({'format':1,'sha256':sha(out/'hub.sqlite3'),'config':config(conf),'builder':'3.4','training':has_training(out/'hub.sqlite3')},ensure_ascii=False,indent=2)+'\n')
 elif mode=='prepare':prepare(*p)
 else:raise SystemExit('Unknown mode')
