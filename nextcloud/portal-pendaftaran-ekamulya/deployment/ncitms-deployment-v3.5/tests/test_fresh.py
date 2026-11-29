#!/usr/bin/env python3
import os,sys,tempfile,subprocess,sqlite3,http.client,time,socket,re,json,hashlib
from pathlib import Path
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parents[1]; HOST='admissions.example.test';NC='cloud.example.test';NAME='Institut Uji & Belajar';PW='Test-only-Long-Pass-2026';checks=[]
def check(name,ok):
 if not ok:raise AssertionError(name)
 checks.append(name);print('[PASS]',name,flush=True)
def free():
 with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def request(port,method,path,data=None,h=None):
 c=http.client.HTTPConnection('127.0.0.1',port,timeout=5);c.request(method,path,data,h or {});r=c.getresponse();out=(r.status,dict(r.getheaders()),r.read().decode());c.close();return out
def token(body,name='csrf'):return re.search('name="'+name+'" value="([^"]+)"',body).group(1)
def main():
 with tempfile.TemporaryDirectory(prefix='ncitms35-') as tmp:
  t=Path(tmp);t.chmod(0o755);db=t/'hub.sqlite3';front=free();back=free()
  while back==front:back=free()
  env={**os.environ,'NCITMS_HOST':HOST,'NCITMS_NEXTCLOUD':NC,'NCITMS_NAME':NAME,'NCITMS_DB':str(db),'NCITMS_PORT':str(back)}
  init=subprocess.run([sys.executable,str(ROOT/'src/app.py'),'init'],env=env,input=f'admin\n{PW}\n{PW}\n',text=True,capture_output=True)
  check('Actual fresh init without preexisting database',init.returncode==0)
  with sqlite3.connect(db) as c:check('No placeholder form seeded',c.execute('SELECT count(*) FROM forms').fetchone()[0]==0)
  for name in ('body','proxy'):(t/name).mkdir();(t/name).chmod(0o777)
  conf=t/'nginx.conf';conf.write_bytes(subprocess.check_output([sys.executable,str(ROOT/'tools/render-nginx.py'),HOST,str(t),'--front',str(front),'--back',str(back)]))
  subprocess.run(['nginx','-t','-c',str(conf)],check=True);check('Generated Nginx config syntax',True)
  with (t/'log').open('w+') as log:
   a=subprocess.Popen([sys.executable,str(ROOT/'src/app.py')],env=env,stdout=log,stderr=log);b=subprocess.Popen(['nginx','-c',str(conf),'-g','daemon off;'],stdout=log,stderr=log)
   try:
    for _ in range(60):
     try:
      r=request(front,'GET','/');
      if r[0]==200:break
     except OSError:pass
     time.sleep(.1)
    check('Fresh portal via real Nginx',r[0]==200 and 'NCITMS-BUILDER-3.4' in r[2]);check('Custom institution escaped', 'Institut Uji &amp; Belajar' in r[2]);check('Canonical custom hostname',f'https://{HOST}/' in r[2]);check('Single CSP header with script hash','sha256-' in r[1].get('Content-Security-Policy',''))
    check('Anonymous mutation rejected',request(front,'POST','/admin/builder','action=publish')[0]==403)
    login=request(front,'GET','/admin/');check('Admin login page available',login[0]==200)
    cookie=login[1]['Set-Cookie'].split(';')[0];h={'Cookie':cookie,'Origin':'https://'+HOST,'Content-Type':'application/x-www-form-urlencoded','Sec-Fetch-Site':'same-origin'}
    r=request(front,'POST','/admin/login',urlencode({'csrf':token(login[2]),'username':'admin','password':PW}),h);check('Login using dynamic HTTPS origin',r[0]==303 and 'Secure' in r[1]['Set-Cookie']);h['Cookie']=r[1]['Set-Cookie'].split(';')[0]
    r=request(front,'GET','/admin/',h=h);check('Admin dashboard',r[0]==200 and 'Tambah formulir' in r[2]);
    fields={'csrf':token(r[2]),'title':'Form Uji','description':'Test','position':'10','active':'1','url':f'https://{NC}/index.php/apps/forms/s/test1234'}
    bad={**fields,'url':'https://other.example.test/apps/forms/s/test1234'};check('Reject foreign Nextcloud URL',request(front,'POST','/admin/save',urlencode(bad),h)[0]==400)
    check('Accept custom Nextcloud URL',request(front,'POST','/admin/save',urlencode(fields),h)[0]==303)
    check('Public form listed','Form Uji' in request(front,'GET','/')[2]);check('Users menu available', 'Pengguna' in request(front,'GET','/admin/builder?section=users',h=h)[2]);
    cfg=t/'portal.env';cfg.write_text(f'NCITMS_NAME="{NAME}"\nNCITMS_HOST={HOST}\nNCITMS_NEXTCLOUD={NC}\n');out=t/'backup';out.mkdir();helper=ROOT/'tools/backupdb.py'
    subprocess.run([sys.executable,str(helper),'snapshot',str(db),str(out),str(cfg)],check=True);check('Online snapshot integrity', (out/'manifest.json').is_file())
    restored=t/'restored.sqlite3';subprocess.run([sys.executable,str(helper),'prepare',str(out),str(restored),str(cfg)],check=True)
    with sqlite3.connect(restored) as c:check('Restore preserves form and revokes sessions',c.execute('SELECT count(*) FROM forms').fetchone()[0]==1 and c.execute('SELECT count(*) FROM sessions').fetchone()[0]==0)
    cfg.write_text(f'NCITMS_NAME="{NAME}"\nNCITMS_HOST={HOST}\nNCITMS_NEXTCLOUD=other.example.test\n');r=subprocess.run([sys.executable,str(helper),'prepare',str(out),str(t/'reject.sqlite3'),str(cfg)],capture_output=True);check('Reject different Nextcloud mapping',r.returncode!=0 and not (t/'reject.sqlite3').exists())
    cfg.write_text(f'NCITMS_NAME="{NAME}"\nNCITMS_HOST=portal-new.example.test\nNCITMS_NEXTCLOUD={NC}\n');r=subprocess.run([sys.executable,str(helper),'prepare',str(out),str(t/'migrated.sqlite3'),str(cfg)],capture_output=True);check('Different portal host, same Nextcloud accepted',r.returncode==0)
    manifest=out/'manifest.json';m=json.loads(manifest.read_text());m['sha256']='0'*64;manifest.write_text(json.dumps(m));r=subprocess.run([sys.executable,str(helper),'prepare',str(out),str(t/'corrupt.sqlite3'),str(cfg)],capture_output=True);check('Reject invalid checksum before DB creation',r.returncode!=0 and not (t/'corrupt.sqlite3').exists())
    print(f'{len(checks)} checks passed')
   except Exception:
    log.flush();log.seek(0);print(log.read(),file=sys.stderr);raise
   finally:
    for p in (b,a):p.terminate()
    for p in (b,a):p.wait(timeout=10)
if __name__=='__main__':main()
