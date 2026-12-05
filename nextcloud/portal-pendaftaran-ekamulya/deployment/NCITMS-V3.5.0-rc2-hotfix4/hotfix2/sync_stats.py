#!/usr/bin/env python3
"""Read-only OCS v3 aggregate sync; never download submission answers."""
import ast, base64, datetime as dt, getpass, grp, json, os, re, sqlite3, sys, tempfile
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from contextlib import closing
from ncitms_stats import fingerprint
APP=Path('/opt/ncitms-hub/app.py'); DB=Path('/var/lib/ncitms-hub/hub.sqlite3')
CONFIG=Path('/etc/ncitms-submission-stats/config.json')
DEST=Path('/var/lib/ncitms-submission-stats/snapshot.json')
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def host():
    vals=[n.value.value for n in ast.parse(APP.read_text()).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='NC' for t in n.targets) and isinstance(n.value,ast.Constant)]
    if len(vals)!=1 or not isinstance(vals[0],str) or not re.fullmatch(r'[a-z0-9]+(?:[a-z0-9.-]*[a-z0-9]+)?\.[a-z0-9]+',vals[0]): raise ValueError('host invalid')
    return vals[0]
def forms():
    with closing(sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)) as c:
        c.row_factory=sqlite3.Row
        return [dict(r) for r in c.execute('SELECT id,title,url FROM forms ORDER BY position,id')]
def token(url,h):
    p=urlsplit(url.strip());m=re.fullmatch(r'/(?:index\.php/)?apps/forms/(?:s|embed)/([A-Za-z0-9_-]{6,128})/?',p.path)
    if p.scheme!='https' or p.netloc.lower() not in (h,h+':443') or not m or p.query or p.fragment: raise ValueError('url invalid')
    return m[1]
def api(h,username,password,fid):
    if type(fid) is not int or fid<=0: raise ValueError('id invalid')
    auth=base64.b64encode((username+':'+password).encode()).decode()
    req=Request(f'https://{h}/ocs/v2.php/apps/forms/api/v3/forms/{fid}?format=json',headers={'Authorization':'Basic '+auth,'OCS-APIRequest':'true','Accept':'application/json'})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=8) as r:
        raw=r.read(4*1024*1024+1)
    if len(raw)>4*1024*1024:raise ValueError('response too large')
    o=json.loads(raw)['ocs'];meta=o['meta']
    if meta.get('status')!='ok' or str(meta.get('statuscode')) not in ('100','200'):raise ValueError('OCS failed')
    return o['data']
def verified(data,fid,t):
    if data.get('id')!=fid or 'results' not in data.get('permissions',[]):raise ValueError('permission or id mismatch')
    if not any(s.get('shareType')==3 and s.get('shareWith')==t for s in data.get('shares',[])):raise ValueError('public share mismatch')
    n=data.get('submissionCount')
    if type(n) is not int or n<0:raise ValueError('missing or invalid count')
    return n

def collect(h,rows,config,fetch=api):
    result={};counts={}
    for f in rows:
        key=str(f['id']);r={'url_sha256':fingerprint(f['url'])};result[key]=r
        try:
            fid=config['mapping'][key];t=token(f['url'],h)
            if fid not in counts:counts[fid]=fetch(h,config['username'],config['password'],fid)
            r.update(count=verified(counts[fid],fid,t),nextcloud_id=fid)
        except Exception: # no PII, server payload or credentials in logs
            print('Belum terverifikasi: portal ID '+key,file=sys.stderr)
    return {'checked_at':dt.datetime.now(dt.timezone.utc).isoformat(),'forms':result}
def atomic(path,data,mode,gid=0):
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.stats-')
    try:
        with os.fdopen(fd,'w') as f:
            os.fchmod(f.fileno(),mode);os.fchown(f.fileno(),0,gid);json.dump(data,f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def main():
    if os.geteuid()!=0:raise SystemExit('Gunakan sudo')
    h=host();rows=forms()
    if sys.argv[1:]==['configure']:
        username=input('Username Nextcloud dengan izin hasil dan akses share: ').strip();password=getpass.getpass('App password Nextcloud: ')
        if not username or ':' in username or not password:raise SystemExit('Kredensial tidak valid')
        mapping={}
        for f in rows:
            v=input(f"Portal ID {f['id']} — {f['title']}: ID numerik Nextcloud (kosong untuk lewati): ").strip()
            if v: mapping[str(f['id'])]=int(v)
        cfg={'username':username,'password':password,'mapping':mapping}
        result=collect(h,rows,cfg)
        if any('count' not in result['forms'][k] for k in mapping):raise SystemExit('STOP: mapping/kredensial/API tidak valid. Konfigurasi lama tidak diubah.')
        if not mapping:raise SystemExit('STOP: tidak ada mapping')
        atomic(CONFIG,cfg,0o600);atomic(DEST,result,0o640,grp.getgrnam('ncitms-hub').gr_gid)
        print('Konfigurasi tersimpan. Sinkronisasi awal berhasil untuk formulir yang dipetakan.')
    elif sys.argv[1:]==['sync']:
        cfg=json.loads(CONFIG.read_text());result=collect(h,rows,cfg)
        atomic(DEST,result,0o640,grp.getgrnam('ncitms-hub').gr_gid)
        if any('count' not in r for r in result['forms'].values()):raise SystemExit('Sebagian/semua formulir belum terverifikasi')
    else:raise SystemExit('Usage: sync_stats.py configure|sync')
if __name__=='__main__':main()
