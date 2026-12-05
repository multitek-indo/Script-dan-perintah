#!/usr/bin/env python3
"""Local Nextcloud Snap aggregate reader; never queries answers or user IDs."""
import datetime as dt
import grp
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
# Reuse the installed Hotfix 2 contract; no API functions are invoked.
import sync_stats as base

OCC='/snap/bin/nextcloud.occ'
MYSQL='/snap/bin/nextcloud.mysql-client'

def run(args, sql=None):
    p=subprocess.run(args,input=sql,text=True,encoding='utf-8',capture_output=True,timeout=35,check=False)
    if p.returncode: raise RuntimeError('local command failed: '+Path(args[0]).name)
    return p.stdout

def query(tokens):
    if not tokens: return []
    db=run([OCC,'config:system:get','dbname']).strip()
    prefix=run([OCC,'config:system:get','dbtableprefix']).strip()
    if not re.fullmatch(r'[A-Za-z0-9_]+',db) or not re.fullmatch(r'[A-Za-z0-9_]+',prefix):
        raise ValueError('invalid database configuration')
    # Hex strings are generated, not interpolated raw URLs; exact case-sensitive match.
    hs=','.join("'"+t.encode('ascii').hex().upper()+"'" for t in sorted(tokens))
    sql=f'''START TRANSACTION READ ONLY;
SELECT DISTINCT HEX(sh.share_with), f.id,
  (SELECT COUNT(*) FROM `{prefix}forms_v2_submissions` s WHERE s.form_id=f.id), HEX(f.title)
FROM `{prefix}forms_v2_shares` sh
JOIN `{prefix}forms_v2_forms` f ON f.id=sh.form_id
WHERE sh.share_type=3 AND HEX(sh.share_with) IN ({hs});
ROLLBACK;
'''
    out=run([MYSQL,'--batch','--raw','--skip-column-names',db],sql)
    result=[]
    for line in out.splitlines():
        th,fid,count,title=line.split('\t')
        t=bytes.fromhex(th).decode('ascii'); fid=int(fid); count=int(count)
        if t not in tokens or fid<=0 or count<0: raise ValueError('invalid query result')
        result.append((t,fid,count,bytes.fromhex(title).decode('utf-8')))
    return result

def collect(host,rows,fetch=query):
    output={}; tokens={}; matched=defaultdict(set); failed=False
    for row in rows:
        key=str(row['id']); output[key]={'url_sha256':base.fingerprint(row['url'])}
        try: tokens[key]=base.token(row['url'],host)
        except ValueError: pass
    try:
        for token,fid,count,title in fetch(set(tokens.values())):
            matched[token].add((fid,count,title))
    except Exception as e:
        print('Pembacaan lokal gagal: '+type(e).__name__,file=sys.stderr); failed=True
    for row in rows:
        key=str(row['id']); candidates=matched.get(tokens.get(key),set())
        label=repr(str(row['title']))
        if not failed and len(candidates)==1:
            fid,count,title=next(iter(candidates)); output[key].update(nextcloud_id=fid,count=count)
            print(f'Portal ID {key} {label} -> Nextcloud ID {fid} {title!r}: {count} respons')
        else: print(f'Portal ID {key} {label}: Belum terverifikasi (tautan tidak cocok/ambigu atau pembacaan gagal)')
    return {'checked_at':dt.datetime.now(dt.timezone.utc).isoformat(),'forms':output},failed

def main():
    if os.geteuid()!=0: raise SystemExit('Gunakan root')
    if sys.argv[1:] not in (['check'],['sync']): raise SystemExit('Usage: local_sync.py check|sync')
    snapshot,failed=collect(base.host(),base.forms())
    valid=sum('count' in r for r in snapshot['forms'].values())
    print(f'Terverifikasi: {valid}/{len(snapshot["forms"])} formulir portal')
    if sys.argv[1:]==['sync']:
        base.atomic(base.DEST,snapshot,0o640,grp.getgrnam('ncitms-hub').gr_gid)
    if failed or not valid: raise SystemExit(1)
if __name__=='__main__': main()
