#!/usr/bin/env python3
"""Isolated live HTTP/Nginx tests; never use production credentials or data."""
import os,sys,tempfile,subprocess,sqlite3,http.client,time,re,json
from pathlib import Path
from urllib.parse import urlencode
from test_fresh_helpers import ROOT,HOST,NC,NAME,PW,free,request,token,check,checks
BASE='/admin/training';OP='operator_test';OPPW='Operator-Test-Only-2026'

def binary(port,path,h):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=12);c.request('GET',path,headers=h);r=c.getresponse();out=(r.status,dict(r.getheaders()),r.read());c.close();return out

def run():
 with tempfile.TemporaryDirectory(prefix='ncitms-train-') as tmp:
  t=Path(tmp);t.chmod(0o755);db=t/'hub.sqlite3';front=free();back=free()
  while back==front:back=free()
  env={**os.environ,'NCITMS_HOST':HOST,'NCITMS_NEXTCLOUD':NC,'NCITMS_NAME':NAME,'NCITMS_DB':str(db),'NCITMS_PORT':str(back),'NCITMS_OLLAMA_MODEL':''}
  result=subprocess.run([sys.executable,str(ROOT/'src/legacy.py'),'init'],env=env,input=f'admin\n{PW}\n{PW}\n',text=True,capture_output=True);check('Legacy database initialized before migration',result.returncode==0)
  # Start historical V3.4, then keep its existing database and content.
  a0=subprocess.Popen([sys.executable,str(ROOT/'src/legacy.py')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  try:
   for _ in range(60):
    try:
     if request(back,'GET','/')[0]==200:break
    except OSError:pass
    time.sleep(.1)
   else:raise AssertionError('legacy backend did not start')
   with sqlite3.connect(db) as c:
    c.execute('INSERT INTO forms(title,description,url,position,active) VALUES(?,?,?,?,1)',('Existing legacy form','Existing legacy data',f'https://{NC}/index.php/apps/forms/s/legacy6789',20))
    draft,published=c.execute('SELECT draft,published FROM builder_state WHERE id=1').fetchone()
    for key in ('draft','published'):
     cfg=json.loads(draft if key=='draft' else published);cfg['name']='Existing Legacy Institution';cfg['headline']='Existing legacy headline';c.execute('UPDATE builder_state SET '+key+'=? WHERE id=1',(json.dumps(cfg),))
   with sqlite3.connect(db) as c:before={t:c.execute('SELECT * FROM '+t).fetchall() for t in ('admins','forms','appearance_v31','builder_state','builder_media','builder_operators')}
  finally:a0.terminate();a0.wait(timeout=10)
  for name in ('body','proxy'):(t/name).mkdir();(t/name).chmod(0o777)
  conf=t/'nginx.conf';conf.write_bytes(subprocess.check_output([sys.executable,str(ROOT/'tools/render-nginx.py'),HOST,str(t),'--front',str(front),'--back',str(back)]))
  with (t/'log').open('w+') as log:
   a=subprocess.Popen([sys.executable,str(ROOT/'src/app.py')],env=env,stdout=log,stderr=log);b=subprocess.Popen(['nginx','-c',str(conf),'-g','daemon off;'],stdout=log,stderr=log)
   try:
    for _ in range(60):
     try:
      r=request(front,'GET','/');
      if r[0]==200:break
     except OSError:pass
     time.sleep(.1)
    with sqlite3.connect(db) as c:
     check('Legacy rows preserved exactly after migration',all(c.execute('SELECT * FROM '+t).fetchall()==rows for t,rows in before.items()))
     check('Default institution comes from existing published profile',c.execute('SELECT name FROM training_org WHERE id=1').fetchone()==('Existing Legacy Institution',))
    check('Existing form and published headline visible','Existing legacy form' in r[2] and 'Existing legacy headline' in r[2])
    check('Legacy portal retains V3.4 marker and training link','NCITMS-BUILDER-3.4' in r[2] and 'href="/programs"' in r[2])
    check('Anonymous training GET redirects',request(front,'GET',BASE)[0]==303)
    check('Anonymous training POST denied',request(front,'POST',BASE,'action=org_add')[0]==403)
    check('Public empty catalogue',request(front,'GET','/programs')[0]==200)
    def login(user,pw):
      r=request(front,'GET','/admin/');h={'Cookie':r[1]['Set-Cookie'].split(';')[0],'Origin':'https://'+HOST,'Content-Type':'application/x-www-form-urlencoded','Sec-Fetch-Site':'same-origin'}
      r=request(front,'POST','/admin/login',urlencode({'csrf':token(r[2]),'username':user,'password':pw}),h)
      assert r[0]==303,(r[0],r[2][:200]);h['Cookie']=r[1]['Set-Cookie'].split(';')[0];r=request(front,'GET','/admin/',h=h);return h,token(r[2]),r[2]
    h,csrf,body=login('admin',PW);check('Legacy admin has Training Center link','href="/admin/training"' in body)
    def post(action,org=1,headers=h,csrfv=csrf,**fields):return request(front,'POST',BASE,urlencode({'action':action,'org':str(org),'csrf':csrfv,**fields}),headers)
    def get(org=1,section='dashboard',headers=h):return request(front,'GET',BASE+'?'+urlencode({'org':org,'section':section}),h=headers)
    def query(sql,args=()):
      with sqlite3.connect(db) as c:return c.execute(sql,args).fetchall()
    check('Owner can open new dashboard',get()[0]==200)
    check('Wrong CSRF denied',post('org_add',csrfv='wrong',code='BAD',name='Invalid')[0]==403)
    check('Cross-origin denied',post('org_add',headers={**h,'Origin':'https://evil.example.test'},code='BAD',name='Invalid')[0]==403)
    check('Create second institution',post('org_add',code='ORG2',name='Institution Two')[0]==303)
    org2=query('SELECT id FROM training_org WHERE code=?',('ORG2',))[0][0]
    check('Owner adds public program',post('program_add',title='Program A',description='Visible <script>alert(1)</script>',starts='2027-01-10',active='1',url=f'https://{NC}/apps/forms/s/abc123456')[0]==303)
    check('Owner adds draft program',post('program_add',org2,title='Secret Draft B',description='',starts='',url='')[0]==303)
    p1=query('SELECT id FROM training_program WHERE org=1')[0][0];p2=query('SELECT id FROM training_program WHERE org=?',(org2,))[0][0]
    pub=request(front,'GET','/programs')[2];check('Catalogue only published; text escaped','Program A' in pub and 'Secret Draft B' not in pub and '&lt;script&gt;' in pub and '<script>alert(1)' not in pub)
    check('Reject foreign registration form',post('program_add',title='Wrong host',url='https://other.example.test/apps/forms/s/abc123456')[0]==400)
    check('Reject cross-org program id on participant creation',post('person_add',org2,program=p1,name='Wrong person',email='')[0]==400)
    check('Add manual participant',post('person_add',program=p1,name='Peserta Uji A',email='a@example.test')[0]==303)
    person=query('SELECT id FROM training_person WHERE org=1')[0][0]
    csv='external_id,name,email\nsub-1,Peserta CSV Satu,one@example.test\nsub-2,Peserta CSV Dua,two@example.test\n'
    check('Import CSV actual records',post('person_import',program=p1,csv=csv)[0]==303 and query('SELECT count(*) FROM training_person WHERE org=1')[0][0]==3)
    check('Reimport stable IDs is idempotent',post('person_import',program=p1,csv=csv)[0]==303 and query('SELECT count(*) FROM training_person WHERE org=1')[0][0]==3)
    bad='external_id,name,email\nsub-3,Should Roll Back,\nsub-1,Changed Name,one@example.test\n'
    check('Conflicting external ID rolls back entire batch',post('person_import',program=p1,csv=bad)[0]==400 and query('SELECT count(*) FROM training_person WHERE org=1')[0][0]==3)
    check('Second tenant independent record',post('person_add',org2,program=p2,name='Tenant Two Private',email='private@example.test')[0]==303)
    dash=get()[2];check('Actual local dashboard counts three registrations','<h3>Total</h3><h2>3</h2>' in dash and 'Tenant Two Private' not in dash)
    check('Approval cannot skip verification',post('transition',id=person,expected='pending',next='approved')[0]==400)
    check('Cannot issue before completion',post('cert_issue',id=person)[0]==400)
    check('Pending to verified',post('transition',id=person,expected='pending',next='verified')[0]==303)
    check('Stale transition rejected',post('transition',id=person,expected='pending',next='verified')[0]==400)
    check('Verified to approved generates reg number',post('transition',id=person,expected='verified',next='approved')[0]==303 and re.fullmatch(r'ORG/\d{4}/000001',query('SELECT reg FROM training_person WHERE id=?',(person,))[0][0]))
    check('Approval replay rejected',post('transition',id=person,expected='verified',next='approved')[0]==400)
    check('Approved to completed',post('transition',id=person,expected='approved',next='completed')[0]==303)
    check('Issue completed certificate',post('cert_issue',id=person)[0]==303)
    check('Duplicate certificate rejected',post('cert_issue',id=person)[0]==409)
    cert,code=query('SELECT id,token FROM training_cert')[0];certpath=BASE+'/pdf?'+urlencode({'org':1,'id':cert});vpath='/verify-certificate?token='+code
    pdf=binary(front,certpath,h);check('Authenticated PDF generated',pdf[0]==200 and pdf[1]['Content-Type']=='application/pdf' and pdf[2].startswith(b'%PDF-'))
    # Persist only synthetic test PDF for visual checks, not in distribution.
    if os.environ.get('NCITMS_TEST_PDF'):Path(os.environ['NCITMS_TEST_PDF']).write_bytes(pdf[2])
    verification=request(front,'GET',vpath)[2];check('QR verification valid, does not expose personal info','>VALID<' in verification and 'Peserta Uji A' not in verification and 'a@example.test' not in verification)
    check('Public certificate token rejects invalid',request(front,'GET','/verify-certificate?token=guess')[0]==404)
    check('Anonymous PDF denied',binary(front,certpath,{})[0]==303)
    # Create operator using existing V3.4 user manager rather than writing credentials into DB.
    r=request(front,'POST','/admin/builder',urlencode({'csrf':csrf,'action':'user_create','username':OP,'password':OPPW,'repeat':OPPW,'rev':'0'}),h);check('Legacy operator creation still works',r[0]==303)
    oh,ocsrf,_=login(OP,OPPW);check('Operator with no training grant denied',request(front,'GET',BASE,h=oh)[0]==403)
    check('Owner grants scoped dashboard + participants',post('grant',username=OP,perm_dashboard='1',perm_participants='1')[0]==303)
    check('Operator sees scoped dashboard',get(headers=oh)[0]==200)
    check('Operator cannot read other tenant',get(org2,headers=oh)[0]==403)
    check('Operator cannot open verification section',get(section='verify',headers=oh)[0]==403)
    check('Operator direct POST approval forbidden',post('transition',headers=oh,csrfv=ocsrf,id=person,expected='completed',next='approved')[0]==403)
    check('Operator cannot grant own permissions',post('grant',headers=oh,csrfv=ocsrf,username=OP,perm_certificates='1')[0]==403)
    check('Operator cannot download certificate without permission',binary(front,certpath,oh)[0]==403)
    check('Operator cannot use cross-tenant program ID',post('person_add',headers=oh,csrfv=ocsrf,program=p2,name='Cross tenant',email='')[0]==400)
    check('Operator may add in own tenant',post('person_add',headers=oh,csrfv=ocsrf,program=p1,name='Authorized entry',email='')[0]==303)
    check('Owner permission revoke effective immediately',post('grant',username=OP)[0]==303 and get(headers=oh)[0]==403)
    check('Legacy portal operator still accesses legacy dashboard',request(front,'GET','/admin/',h=oh)[0]==200)
    check('AI disabled gives controlled response',post('ai',topic='faq')[0]==400)
    check('System health available owner only',get(section='system')[0]==200 and get(section='system',headers=oh)[0]==403)
    check('Certificate revoke requires confirmation',post('cert_revoke',id=cert)[0]==400)
    check('Certificate revoked',post('cert_revoke',id=cert,confirm='1')[0]==303)
    check('Revoked token displays status and PDF denied','>DICABUT<' in request(front,'GET',vpath)[2] and binary(front,certpath,h)[0]==410)
    check('Foreign keys clean and audit present',not query('PRAGMA foreign_key_check') and query('SELECT count(*) FROM training_event')[0][0]>=10)
    # Snapshot and restore into isolated database; all new entities and revocation survive.
    cfg=t/'portal.env';cfg.write_text(f'NCITMS_NAME="{NAME}"\nNCITMS_HOST={HOST}\nNCITMS_NEXTCLOUD={NC}\n');out=t/'backup';out.mkdir();helper=ROOT/'tools/backupdb.py'
    subprocess.run([sys.executable,str(helper),'snapshot',str(db),str(out),str(cfg)],check=True);check('Manifest records training schema',json.loads((out/'manifest.json').read_text())['training'] is True)
    restored=t/'restore.sqlite3';subprocess.run([sys.executable,str(helper),'prepare',str(out),str(restored),str(cfg)],check=True)
    with sqlite3.connect(restored) as c:check('Restore retains training and revocations; sessions removed',c.execute('SELECT count(*) FROM training_person').fetchone()[0]==5 and c.execute('SELECT revoked FROM training_cert').fetchone()[0]==1 and c.execute('SELECT count(*) FROM sessions').fetchone()[0]==0 and c.execute('SELECT count(*) FROM builder_operator_sessions').fetchone()[0]==0)
    a.terminate();a.wait(timeout=10)
    a=subprocess.Popen([sys.executable,str(ROOT/'src/legacy.py')],env=env,stdout=log,stderr=log)
    for _ in range(60):
     try:
      old=request(front,'GET','/');
      if old[0]==200:break
     except OSError:pass
     time.sleep(.1)
    check('Code-only rollback restores legacy public page','NCITMS-BUILDER-3.4' in old[2] and 'Existing legacy form' in old[2] and 'NCITMS-DEPLOYMENT-3.5.0-rc2' not in old[2])
    with sqlite3.connect(db) as c:check('Training rows retained after code rollback',c.execute('SELECT count(*) FROM training_person').fetchone()[0]==5)
    print(f'{len(checks)} checks passed')
   except Exception:
    log.flush();log.seek(0);print(log.read(),file=sys.stderr);raise
   finally:
    for p in (b,a):p.terminate()
    for p in (b,a):p.wait(timeout=10)
if __name__=='__main__':run()
