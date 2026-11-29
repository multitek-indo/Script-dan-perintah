#!/usr/bin/env python3
"""Runs isolated V3.0 -> V3.1 -> hotfix -> builder via real local nginx. No production DB."""
import random, hashlib, http.client, io, os, re, shutil, socket, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlencode
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]; FIX=ROOT/'tests/fixtures'
HOST='registration.example.com'; URL='https://office.example.test/index.php/apps/forms/s/test1234'; PW='test-only-password-1234'; checks=[]
def check(label,condition):
    assert condition,label;checks.append(label);print('[PASS]',label,flush=True)
def run(*args):subprocess.run(args,check=True,stdout=subprocess.DEVNULL)
def request(method,path,body=None,headers=None):
    c=http.client.HTTPConnection('127.0.0.1',8095,timeout=5);c.request(method,path,body,headers or {});r=c.getresponse();out=(r.status,dict(r.getheaders()),r.read());c.close();return out
def text(r):return r[2].decode()
def token(r,name):return re.search('name="'+name+'" value="([^"]+)"',text(r)).group(1)
def main():
    for port in (8095,8096):
        with socket.socket() as s:s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('127.0.0.1',port))
    with tempfile.TemporaryDirectory(prefix='builder-test-') as temp:
        t=Path(temp);t.chmod(0o755);(t/'body').mkdir();(t/'proxy').mkdir();(t/'body').chmod(0o777);(t/'proxy').chmod(0o777)
        config=f'''worker_processes 1; pid {t}/nginx.pid; error_log {t}/error.log; events {{worker_connections 128;}} http {{access_log off; client_body_temp_path {t}/body; proxy_temp_path {t}/proxy; server {{listen 127.0.0.1:8095; server_name {HOST};\n        add_header Referrer-Policy no-referrer always;\n'''
        for loc in ('= /','= /index.html','= /admin','^~ /admin/'):
            config+=f'''        location {loc} {{
            proxy_pass http://127.0.0.1:8096;
            proxy_http_version 1.1;
            proxy_set_header Host {HOST};
            proxy_set_header Connection "";
            proxy_cache off;
            client_max_body_size 16k;
        }}\n'''
        (t/'nginx-base.conf').write_text(config+'}}');a=t/'v31';b=t/'v311';o=t/'live';a.mkdir();b.mkdir();o.mkdir()
        run(sys.executable,str(FIX/'patch_v31.py'),str(FIX/'app_v30.py'),str(t/'nginx-base.conf'),str(a))
        run(sys.executable,str(FIX/'patch_v311.py'),str(a/'app.py'),str(FIX/'appearance_v31.py'),str(a/'nginx.conf'),str(b))
        run(sys.executable,str(ROOT/'patch.py'),str(b/'app.py'),str(b/'ncitms_appearance.py'),str(b/'nginx.conf'),str(o))
        shutil.copy(b/'ncitms_appearance.py',o);shutil.copy(ROOT/'ncitms_builder.py',o)
        db=t/'hub.sqlite3';salt='ab'*24;pw=hashlib.pbkdf2_hmac('sha256',PW.encode(),bytes.fromhex(salt),600000).hex();logo=io.BytesIO();Image.new('RGB',(80,60),'green').save(logo,'PNG')
        with sqlite3.connect(db) as c:
            c.executescript('CREATE TABLE admins(username TEXT PRIMARY KEY,salt TEXT,pw TEXT);CREATE TABLE forms(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT,description TEXT,url TEXT UNIQUE,position INTEGER,active INTEGER);CREATE TABLE sessions(token TEXT PRIMARY KEY,csrf TEXT,username TEXT,expires INTEGER);CREATE TABLE attempts(ts INTEGER);CREATE TABLE appearance_v31(id INTEGER PRIMARY KEY,theme TEXT,logo BLOB);')
            c.execute('INSERT INTO admins VALUES(?,?,?)',('admin',salt,pw));c.execute('INSERT INTO forms VALUES(1,?,?,?,?,1)',('Form Tes','Deskripsi',URL,10));c.execute('INSERT INTO appearance_v31 VALUES(1,?,?)',('navy',logo.getvalue()))
        nginx=shutil.which('nginx');assert nginx,'nginx diperlukan untuk integration test';run(nginx,'-t','-c',str(o/'nginx.conf'))
        log=open(t/'backend.log','w+');backend=subprocess.Popen([sys.executable,str(o/'app.py')],env={**os.environ,'NCITMS_DB':str(db)},stdout=log,stderr=log);proxy=subprocess.Popen([nginx,'-c',str(o/'nginx.conf'),'-g','daemon off;'],stdout=log,stderr=log)
        try:
            for _ in range(40):
                try:
                    r=request('GET','/');
                    if r[0]==200:break
                except OSError:pass
                time.sleep(.15)
            check('Public page + existing theme + logo',r[0]==200 and 'NCITMS-BUILDER-3.4' in text(r) and '#254d87' in text(r) and '/admin/brand-logo' in text(r) and 'Form Tes' in text(r))
            check('Anonymous builder POST rejected',request('POST','/admin/builder','action=publish')[0]==403)
            check('Anonymous preview redirects',request('GET','/admin/builder-preview')[0]==303)
            login=request('GET','/admin/');cookie=login[1]['Set-Cookie'].split(';')[0]
            auth=request('POST','/admin/login',urlencode({'csrf':token(login,'csrf'),'username':'admin','password':PW}),{'Content-Type':'application/x-www-form-urlencoded','Cookie':cookie,'Origin':'https://'+HOST});check('Existing admin login',auth[0]==303);cookie=auth[1]['Set-Cookie'].split(';')[0]
            h={'Cookie':cookie,'Origin':'https://'+HOST,'Sec-Fetch-Site':'same-origin'}
            def get(path):return request('GET',path,headers=h)
            def post(action,fields=None,section='profile',headers=None,csrf=None,rev=None):
                page=get('/admin/builder?section='+section);data={'action':action,'csrf':csrf if csrf is not None else token(page,'csrf'),'rev':rev if rev is not None else token(page,'rev'),**(fields or {})}
                return request('POST','/admin/builder',urlencode(data),{**h,'Content-Type':'application/x-www-form-urlencoded',**(headers or {})})
            check('Legacy dashboard and sidebar', 'Tambah formulir' in text(get('/admin/')) and 'PORTAL BUILDER' in text(get('/admin/')))
            for sec in ('profile','hero','style','forms','announcements','guide','nav','media','seo','analytics','backup','maintenance'):check('Admin section '+sec,get('/admin/builder?section='+sec)[0]==200)
            check('Wrong CSRF rejected',post('publish',csrf='wrong')[0]==403)
            check('Cross origin rejected',post('publish',headers={'Origin':'https://evil.example'})[0]==403)
            check('Stale revision rejected',post('publish',rev='-1')[0]==400)
            def upload(data,name='Banner',filename='image.png',mime='image/png'):
                page=get('/admin/builder?section=media');boundary='testBOUNDARY123456789';fields={'action':'upload','csrf':token(page,'csrf'),'rev':token(page,'rev'),'name':name};parts=[f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k,v in fields.items()];parts.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n'.encode(),data,f'\r\n--{boundary}--\r\n'.encode()]);return request('POST','/admin/builder-upload',b''.join(parts),{**h,'Content-Type':'multipart/form-data; boundary='+boundary})
            # 700k random RGB PNG verifies request body above ordinary Nginx 16k limit.
            im=Image.frombytes('RGB',(500,480),os.urandom(500*480*3));buf=io.BytesIO();im.save(buf,'PNG');check('Real nginx multipart image upload >16 KiB',upload(buf.getvalue())[0]==303)
            check('Invalid image refused',upload(b'<svg onload=alert(1)>')[0]==400)
            for dims in ((1200,1200),(1600,1200),(1600,900)):
                photo=Image.frombytes('RGB',dims,random.Random(123).randbytes(dims[0]*dims[1]*3)); jpeg=io.BytesIO();photo.save(jpeg,'JPEG',quality=65)
                check('High detail JPEG accepted '+str(dims),len(jpeg.getvalue())<=1048576 and upload(jpeg.getvalue(),'pelatihan mekanik','WhatsApp Image 2026-11-22 at 18.48.25.jpeg','image/jpeg')[0]==303)
            with sqlite3.connect(db) as c:
                check('All high detail JPEG persisted, output bounded',c.execute('SELECT COUNT(*) FROM builder_media').fetchone()[0]==4 and c.execute('SELECT MAX(length(data)) FROM builder_media').fetchone()[0]<=2097152)
            transparent=Image.new('RGBA',(1200,1200),(12,100,240,100)); png=io.BytesIO();transparent.save(png,'PNG')
            check('Transparent PNG accepted',upload(png.getvalue(),'Logo transparan')[0]==303)
            with sqlite3.connect(db) as c:
                blob=c.execute('SELECT data FROM builder_media WHERE name=?',('Logo transparan',)).fetchone()[0]
                check('Alpha preserved',Image.open(io.BytesIO(blob)).getpixel((0,0))[3]==100)
            too_large=upload(b'x'*1048577)
            check('Oversized image rejected with media error',too_large[0]==400 and 'Upload gagal' in text(too_large) and 'Media library' in text(too_large))

            with sqlite3.connect(db) as c:mid=c.execute('SELECT id FROM builder_media').fetchone()[0]
            check('Unpublished media private',request('GET','/admin/builder-media/'+mid)[0]==404 and get('/admin/builder-media/'+mid+'?preview=1')[0]==200)
            check('Media assignment UI', 'Penempatan' in text(get('/admin/builder?section=media')) and 'Belum digunakan' in text(get('/admin/builder?section=media')))
            check('Assign banner and publish in one request',post('assign_media',{'id':mid,'target':'banner','caption':'Banner langsung','publish_now':'1'},'media')[0]==303 and 'Banner langsung' in text(request('GET','/')) and request('GET','/admin/builder-media/'+mid)[0]==200)
            check('Assign thumbnail directly',post('assign_media',{'id':mid,'target':'form:1','publish_now':'1'},'media')[0]==303 and 'builder-thumb' in text(request('GET','/')))
            check('Profile save and publish in one request',post('profile',{'name':'LPK EKA MULYA','tagline':'Portal','address':'Alamat Uji 321','phone':'08123456789','whatsapp':'+62 812-3456-789','publish_now':'1'})[0]==303 and all(v in text(request('GET','/')) for v in ('Alamat Uji 321','08123456789','Kontak lembaga','wa.me/628123456789')))
            check('Profile draft only does not change live',post('profile',{'name':'LPK EKA MULYA','tagline':'Portal','address':'Alamat Draft 321','phone':'021999'})[0]==303 and 'Alamat Draft 321' not in text(request('GET','/')) and 'Alamat Draft 321' in text(get('/admin/builder-preview')))
            check('Save hero and slideshow',post('hero',{'headline':'Judul Baru','intro':'<script>alert(1)</script>','cta':'Daftar','banners':mid+' | Banner satu'},'hero')[0]==303)
            check('Draft isolated and preview escaped', 'Judul Baru' not in text(request('GET','/')) and 'Judul Baru' in text(get('/admin/builder-preview')) and '&lt;script&gt;' in text(get('/admin/builder-preview')))
            check('Save custom style and favicon',post('style',{'primary':'#123456','accent':'#abcdef','font':'classic','favicon':mid},'style')[0]==303)
            check('Reject injected color',post('style',{'primary':'red;}body{','font':'system'},'style')[0]==400)
            check('Save profile and WhatsApp',post('profile',{'name':'LPK EKA MULYA','tagline':'Portal','profile':'Profil','address':'Alamat','email':'test@example.test','phone':'123','hours':'08-17','whatsapp':'628123456789','instagram':'https://instagram.com/example','footer':'Footer Tes'})[0]==303)
            check('Save form schedule and category',post('formmeta',{'id':1,'category':'Pelatihan','image':mid,'start':'2099-01-01T00:00','end':''},'forms')[0]==303)
            check('Save announcement popup',post('announcements',{'announcements':'Info | Pemberitahuan | | | 1'},'announcements')[0]==303)
            check('Save FAQ and guide',post('guide',{'guide':'Panduan Tes','faq':'Pertanyaan | Jawaban'},'guide')[0]==303)
            check('Save navigation',post('nav',{'nav':'Panduan | #panduan'},'nav')[0]==303)
            check('Reject dangerous navigation',post('nav',{'nav':'X | javascript:alert(1)'},'nav')[0]==400)
            check('Save SEO',post('seo',{'seo_title':'SEO Tes','seo_desc':'Deskripsi SEO','og_image':mid},'seo')[0]==303)
            check('Publish',post('publish')[0]==303)
            r=request('GET','/');check('Published UI + metadata + assets',all(v in text(r) for v in ('Judul Baru','SEO Tes','builder-popup','Panduan Tes','wa.me/628123456789','#123456','Pelatihan','builder-thumb','og:image','Footer Tes')) and request('GET','/admin/builder-media/'+mid)[0]==200)
            with sqlite3.connect(db) as c:mid2=c.execute('SELECT id FROM builder_media WHERE id<>? LIMIT 1',(mid,)).fetchone()[0]
            check('Second banner stays draft until publication',post('assign_media',{'id':mid2,'target':'banner','caption':'Banner kedua'},'media')[0]==303 and 'Banner kedua' not in text(request('GET','/')))
            check('Two banners publish',post('publish')[0]==303)
            r=request('GET','/');import base64
            js=re.search(r'<script data-cfasync="false">(.*?)</script>',text(r),re.S).group(1);digest=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
            check('Static script exact CSP hash',"'sha256-"+digest+"'" in r[1]['Content-Security-Policy'] and 'unsafe-inline' not in r[1]['Content-Security-Policy'].split('script-src')[1])
            check('Admin page does not permit script', 'script-src' not in get('/admin/builder?section=hero')[1]['Content-Security-Policy'])
            check('Autoplay defaults + full image viewer without controls',all(v in text(r) for v in ('data-autoplay="1"','data-interval="5000"','object-fit:contain','class="builder-lightbox"','NCITMS-BUILDER-3.4')) and all(v not in text(r) for v in ('data-play','data-next','class="builder-controls"','href="#slide-2"')))
            check('Save autoplay settings',post('hero',{'headline':'Judul Baru','intro':'Deskripsi','cta':'Daftar','banners':mid+' | Banner satu\n'+mid2+' | Banner kedua','slideshow_auto':'1','slideshow_seconds':'3','publish_now':'1'},'hero')[0]==303 and 'data-interval="3000"' in text(request('GET','/')))
            check('Invalid interval refused',post('hero',{'headline':'Judul Baru','cta':'Daftar','banners':mid+' | Banner satu','slideshow_seconds':'999'},'hero')[0]==400)
            check('Disable autoplay',post('hero',{'headline':'Judul Baru','cta':'Daftar','banners':mid+' | Banner satu\n'+mid2+' | Banner kedua','slideshow_auto':'0','slideshow_seconds':'3','publish_now':'1'},'hero')[0]==303 and 'data-autoplay="0"' in text(request('GET','/')))
            check('Reenable autoplay',post('hero',{'headline':'Judul Baru','cta':'Daftar','banners':mid+' | Banner satu\n'+mid2+' | Banner kedua','slideshow_auto':'1','slideshow_seconds':'3','publish_now':'1'},'hero')[0]==303)
            # Submit the actual generated visual forms, including empty collapsed rows.
            from bs4 import BeautifulSoup
            def visual_form(section,action):
                resp=get('/admin/builder?section='+section);doc=BeautifulSoup(text(resp),'html.parser')
                form=next(x for x in doc.find_all('form') if x.find('input',attrs={'name':'action','value':action}))
                data={}
                for el in form.find_all(['input','textarea','select']):
                    name=el.get('name')
                    if not name or el.has_attr('disabled'):continue
                    if el.name=='select':opt=el.find('option',selected=True) or el.find('option');data[name]=opt.get('value','')
                    elif el.name=='textarea':data[name]=el.get_text()
                    elif el.get('type') not in ('checkbox','radio','file') or el.has_attr('checked'):data[name]=el.get('value','')
                return doc, data
            def visual_post(section,action,changes):
                doc,data=visual_form(section,action);data.update(changes)
                return request('POST','/admin/builder',urlencode(data),{**h,'Content-Type':'application/x-www-form-urlencoded'})
            doc, data=visual_form('hero','hero')
            check('Visual hero no ID input or visible identifier',data['editor']=='visual' and 'banners' not in data and mid not in doc.get_text() and mid2 not in doc.get_text() and len(doc.select('.builder-editor-photo'))==2)
            check('Full browser-shaped hero submission reorder and pipe caption',visual_post('hero','hero',{'banners_0_order':'2','banners_1_order':'1','banners_1_caption':'Kedua | lengkap','publish_now':'1'})[0]==303)
            with sqlite3.connect(db) as c:
                import json
                d,pub=map(json.loads,c.execute('SELECT draft,published FROM builder_state').fetchone());check('Reordered banner + caption persisted, autoplay preserved',pub['banners'][0]=={'image':mid2,'caption':'Kedua | lengkap'} and pub['banners'][1]['image']==mid and pub['slideshow_seconds']==3 and pub['slideshow_auto'])
            check('Visual missing media validation',visual_post('hero','hero',{'banners_0_image':'f'*24})[0]==400)
            check('Visual select remove banner without deleting media',visual_post('hero','hero',{'banners_1_remove':'1'})[0]==303)
            with sqlite3.connect(db) as c:
                d,pub=map(json.loads,c.execute('SELECT draft,published FROM builder_state').fetchone());check('Remove is draft only and media retained',len(d['banners'])==1 and len(pub['banners'])==2 and c.execute('SELECT COUNT(*) FROM builder_media').fetchone()[0]==5)
            check('Restore second banner using visual selection',visual_post('hero','hero',{'banners_1_image':mid,'banners_1_caption':'Kembali','publish_now':'1'})[0]==303)
            doc,data=visual_form('style','style');check('Native color pickers with readable font labels',len(doc.select('input[type=color]'))==2 and 'Georgia — klasik' in doc.get_text() and data['primary_mode']=='custom')
            check('Visual color choice persists and accent follows theme',visual_post('style','style',{'primary_mode':'custom','primary_picker':'#234567','accent_mode':'theme','publish_now':'1'})[0]==303 and '#234567' in text(request('GET','/')))
            with sqlite3.connect(db) as c:
                pub=json.loads(c.execute('SELECT published FROM builder_state').fetchone()[0]);check('Theme inheritance preserved',pub['accent']=='' and pub['primary']=='#234567')
            check('Visual invalid color rejected',visual_post('style','style',{'primary_picker':'red;body{'})[0]==400)
            doc,data=visual_form('guide','guide');check('FAQ fields replace technical list',data['editor']=='visual' and 'faq' not in data and 'faq_0_q' in data)
            check('Visual FAQ supports pipe and newline',visual_post('guide','guide',{'faq_0_q':'Apa | ini?','faq_0_a':'Baris satu\nBaris dua','publish_now':'1'})[0]==303 and 'Apa | ini?' in text(request('GET','/')) and 'Baris satu\nBaris dua' in text(request('GET','/')))
            doc,data=visual_form('nav','nav');check('Menu has friendly destination labels','Daftar formulir' in doc.get_text() and 'Website lain (HTTPS)' in doc.get_text() and 'nav' not in data)
            check('Visual internal and external navigation',visual_post('nav','nav',{'nav_0_label':'Kontak baru','nav_0_dest':'#kontak','nav_1_label':'Website resmi','nav_1_dest':'external','nav_1_url':'https://example.test/','publish_now':'1'})[0]==303 and 'Kontak baru' in text(request('GET','/')) and 'https://example.test/' in text(request('GET','/')))
            check('Visual external javascript rejected',visual_post('nav','nav',{'nav_1_url':'javascript:alert(1)'})[0]==400)
            doc,data=visual_form('announcements','announcements');check('Announcement dates and popup human controls',len(doc.select('input[type=datetime-local]'))==20 and 'Pengumuman dan popup' in doc.get_text() and 'announcements' not in data)
            check('Visual announcement with pipe and newline',visual_post('announcements','announcements',{'announcements_0_title':'Info | Baru','announcements_0_text':'Satu\nDua','announcements_0_popup':'1','publish_now':'1'})[0]==303 and 'Info | Baru' in text(request('GET','/')))
            check('Visual announcement invalid date range rejected',visual_post('announcements','announcements',{'announcements_0_start':'2099-01-02T10:00','announcements_0_end':'2099-01-01T10:00'})[0]==400)
            doc=BeautifulSoup(text(get('/admin/builder?section=media')),'html.parser');check('Media shows role and not visible raw IDs',mid not in doc.get_text() and mid2 not in doc.get_text() and 'Banner' in doc.get_text() and 'Thumbnail Form Tes' in doc.get_text() and 'Tidak dapat dihapus selama masih digunakan' in doc.get_text())
            check('Audit displays Indonesian action labels','Publikasikan draft' in text(get('/admin/builder?section=backup')) and 'Simpan pengumuman' in text(get('/admin/builder?section=backup')))
            check('Unused image deletion requires confirmation',post('delete_media',{'id':next(x for x in [r[0] for r in sqlite3.connect(db).execute('SELECT id FROM builder_media')] if x not in (mid,mid2))},'media')[0]==400)
            check('Visual form metadata preview and schedule help','Gambar tersimpan:' in text(get('/admin/builder?section=forms')) and 'Tanggal kosong' in text(get('/admin/builder?section=forms')))
            if os.environ.get('UI_FIXTURE_DIR'):
                target=Path(os.environ['UI_FIXTURE_DIR']);target.mkdir(exist_ok=True,parents=True)
                for sec in ('profile','hero','style','forms','announcements','guide','nav','media','seo','analytics','backup','maintenance'):
                    page_html=text(get('/admin/builder?section='+sec));(target/(sec+'.html')).write_text(page_html)
                # Capture exact HTTP HTML, CSP and image responses for browser test; no real domain access.
                # Capture a 3-banner public fixture like production, after admin fixture.
                with sqlite3.connect(db) as c: third=c.execute('SELECT id FROM builder_media WHERE id NOT IN (?,?) LIMIT 1',(mid,mid2)).fetchone()[0]
                check('Third banner assigned and published',post('assign_media',{'id':third,'target':'banner','caption':'Banner ketiga','publish_now':'1'},'media')[0]==303)
                public_response=request('GET','/');(target/'public.html').write_bytes(public_response[2]);(target/'public-csp.txt').write_text(public_response[1]['Content-Security-Policy'])
                doc=BeautifulSoup(text(public_response),'html.parser');check('Three actual public posters with CSS fallback offsets',len(doc.select('.builder-slide'))==3 and all('--cycle:9s' in el['style'] for el in doc.select('.builder-slide')))
                assets={}
                for img in doc.select('img[src]'):
                    path=img['src']
                    if not path.startswith('/admin/') or path in assets:continue
                    rr=request('GET',path)
                    if rr[0]==200:
                        filename='asset-'+str(len(assets))+'.bin';(target/filename).write_bytes(rr[2]);assets[path]=[filename,rr[1]['Content-Type']]
                (target/'assets.json').write_text(json.dumps(assets))
            if os.environ.get('RUN_BROWSER')=='1':
                from playwright.sync_api import sync_playwright
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
                    context=browser.new_context(viewport={'width':390,'height':844})
                    page=context.new_page();page.goto('http://127.0.0.1:8095/');page.wait_for_load_state('networkidle')
                    check('Chromium mobile public viewport has no horizontal overflow',page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    check('Chromium media loaded',page.locator('.builder-thumb').evaluate('(img) => img.complete && img.naturalWidth > 0'))
                    if os.environ.get('SCREENSHOT_DIR'):page.screenshot(path=os.environ['SCREENSHOT_DIR']+'/builder-mobile.png',full_page=True)
                    context.add_cookies([{'name':cookie.split('=',1)[0],'value':cookie.split('=',1)[1],'domain':'127.0.0.1','path':'/admin/','secure':True,'httpOnly':True,'sameSite':'Strict'}])
                    page.goto('http://127.0.0.1:8095/admin/builder?section=profile');page.wait_for_load_state('networkidle')
                    check('Chromium authenticated admin mobile layout',page.get_by_role('heading',name='Portal Builder').count()==1 and page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    page.set_viewport_size({'width':1366,'height':900});page.goto('http://127.0.0.1:8095/');page.wait_for_load_state('networkidle')
                    check('Chromium desktop public layout',page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
                    if os.environ.get('SCREENSHOT_DIR'):page.screenshot(path=os.environ['SCREENSHOT_DIR']+'/builder-desktop.png',full_page=True)
                    browser.close()
            check('Schedule blocks redirect',request('GET','/admin/builder-go?id=1')[0]==403)
            check('Search filter', BeautifulSoup(text(request('GET','/?q=notfound')),'html.parser').select_one('.form-card').has_attr('hidden') and not BeautifulSoup(text(request('GET','/?category=Pelatihan')),'html.parser').select_one('.form-card').has_attr('hidden'))
            check('Used media deletion rejected',post('delete_media',{'id':mid},'media')[0]==400)
            check('Snapshot',post('backup',section='backup')[0]==303)
            with sqlite3.connect(db) as c:snapshot=c.execute('SELECT MAX(id) FROM builder_backup').fetchone()[0]
            check('Open schedule',post('formmeta',{'id':1,'category':'Pelatihan','image':mid,'start':'','end':''},'forms')[0]==303 and post('publish')[0]==303)
            r=request('GET','/admin/builder-go?id=1');check('Original canonical form redirect',r[0]==303 and r[1]['Location']==URL)
            check('Analytics and audit populated','Pageview' in text(get('/admin/builder?section=analytics')) and 'publish' in text(get('/admin/builder?section=backup')))
            check('Maintenance draft not public',post('maintenance',{'maintenance':'1','maintenance_text':'Tes pemeliharaan'},'maintenance')[0]==303 and request('GET','/')[0]==200 and 'Tes pemeliharaan' in text(get('/admin/builder-preview')))
            check('Publish maintenance blocks portal and redirect',post('publish')[0]==303 and request('GET','/')[0]==503 and request('GET','/admin/builder-go?id=1')[0]==503 and get('/admin/builder')[0]==200)
            check('Restore to draft then publish',post('restore',{'id':snapshot},'backup')[0]==303 and request('GET','/')[0]==503 and post('publish')[0]==303 and request('GET','/')[0]==200)
            check('Legacy theme change works',request('POST','/admin/appearance',urlencode({'csrf':token(get('/admin/'),'csrf'),'action':'theme','theme':'forest'}),{**h,'Content-Type':'application/x-www-form-urlencoded'})[0]==303)
            with sqlite3.connect(db) as c:
                check('Existing account, form and logo unchanged',c.execute('SELECT pw FROM admins').fetchone()[0]==pw and c.execute('SELECT url FROM forms WHERE id=1').fetchone()[0]==URL and c.execute('SELECT logo FROM appearance_v31').fetchone()[0]==logo.getvalue());check('SQLite integrity',c.execute('PRAGMA quick_check').fetchone()[0]=='ok')
            # Verify legacy logo upload after proving the pre-existing logo is unchanged.
            boundary='legacyBOUNDARY123';data={'csrf':token(get('/admin/'),'csrf'),'action':'logo'}
            chunks=[f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k,v in data.items()]
            chunks.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="logo"; filename="logo.png"\r\nContent-Type: image/png\r\n\r\n'.encode(),buf.getvalue(),f'\r\n--{boundary}--\r\n'.encode()])
            r=request('POST','/admin/appearance',b''.join(chunks),{**h,'Content-Type':'multipart/form-data; boundary='+boundary});check('Legacy logo upload >16 KiB after builder',r[0]==303 and request('GET','/admin/brand-logo')[0]==200)
            r=request('GET','/');doc=BeautifulSoup(text(r),'html.parser')
            check('Admin link removed from header, footer access retained',not doc.select('header a[href="/admin/"]') and bool(doc.select('footer .staff-access[href="/admin/"]')))
            check('Compact announcement uses in-flow link',bool(doc.select('.builder-popup-inline a[href^="#pengumuman-"]')) and not doc.select('.builder-popup'))
            check('Search fallback fragment',doc.select_one('.builder-search')['action']=='/#formulir')
            check('Owner account management available',get('/admin/builder?section=users')[0]==200)
            op='operator-test'; opw='operator-test-long-password'; newpw='new-operator-test-password'
            fields={'username':op,'password':opw,'repeat':opw}
            check('Reject duplicate owner username',post('user_create',{**fields,'username':'ADMIN'},'users')[0]==400)
            check('Reject weak operator password',post('user_create',{'username':op,'password':'short','repeat':'short'},'users')[0]==400)
            check('Create operator',post('user_create',fields,'users')[0]==303)
            check('Reject duplicate operator',post('user_create',fields,'users')[0]==400)
            with sqlite3.connect(db) as c:
                check('Separate operator hash and owner table',c.execute('SELECT COUNT(*) FROM admins').fetchone()[0]==1 and c.execute('SELECT pw FROM builder_operators WHERE username=?',(op,)).fetchone()[0]!=opw)
            def sign_in(username,password):
                page=request('GET','/admin/');ck=page[1]['Set-Cookie'].split(';')[0]
                resp=request('POST','/admin/login',urlencode({'csrf':token(page,'csrf'),'username':username,'password':password}),{'Cookie':ck,'Origin':'https://'+HOST,'Content-Type':'application/x-www-form-urlencoded','Sec-Fetch-Site':'same-origin'})
                return resp,{'Cookie':resp[1].get('Set-Cookie','').split(';')[0],'Origin':'https://'+HOST,'Sec-Fetch-Site':'same-origin'}
            rr,oh=sign_in(op,opw);check('Operator login',rr[0]==303 and 'Secure' in rr[1]['Set-Cookie'] and 'HttpOnly' in rr[1]['Set-Cookie'])
            def opget(path):return request('GET',path,headers=oh)
            def oppost(action,fields=None):
                page=opget('/admin/builder?section=profile');data={'action':action,'csrf':token(page,'csrf'),'rev':token(page,'rev'),**(fields or {})}
                return request('POST','/admin/builder',urlencode(data),{**oh,'Content-Type':'application/x-www-form-urlencoded'})
            for sec in ('profile','hero','style','forms','announcements','guide','nav','media','analytics'):check('Operator allowed '+sec,opget('/admin/builder?section='+sec)[0]==200)
            for sec in ('seo','backup','maintenance','users'):check('Operator direct GET forbidden '+sec,opget('/admin/builder?section='+sec)[0]==403)
            for action in ('seo','backup','restore','maintenance','user_create','user_reset','user_toggle'):check('Operator forged POST denied '+action,oppost(action)[0]==403)
            check('Operator cannot assign SEO image',oppost('assign_media',{'id':mid,'target':'og_image'})[0]==403)
            legacy=opget('/admin/');check('Operator legacy forms/theme UI without owner password',legacy[0]==200 and 'Tambah formulir' in text(legacy) and 'Ubah password admin' not in text(legacy) and 'section=users' not in text(legacy))
            def legacy_post(path,fields):return request('POST',path,urlencode({'csrf':token(legacy,'csrf'),**fields}),{**oh,'Content-Type':'application/x-www-form-urlencoded'})
            check('Operator can manage form visibility',legacy_post('/admin/toggle',{'id':'1'})[0]==303 and legacy_post('/admin/toggle',{'id':'1'})[0]==303)
            check('Operator can change theme',legacy_post('/admin/appearance',{'action':'theme','theme':'navy'})[0]==303)
            check('Operator cannot use owner password route',legacy_post('/admin/password',{})[0]==403)
            check('Owner saves restricted maintenance draft',post('maintenance',{'maintenance':'1','maintenance_text':'Owner-only draft'},'maintenance')[0]==303)
            check('Owner saves restricted SEO draft',post('seo',{'seo_title':'Owner-only SEO'},'seo')[0]==303)
            check('Operator preview restricted','Owner-only' not in text(opget('/admin/builder-preview')))
            check('Operator publishes allowed content',oppost('announcements',{'announcements':'Operator | Berita staf | | | 1','publish_now':'1'})[0]==303 and request('GET','/')[0]==200 and 'Berita staf' in text(request('GET','/')) and 'Owner-only SEO' not in text(request('GET','/')))
            with sqlite3.connect(db) as c:
                d,pub=map(json.loads,c.execute('SELECT draft,published FROM builder_state').fetchone());check('Restricted draft preserved',d['maintenance'] and not pub['maintenance'] and d['seo_title']=='Owner-only SEO' and pub['seo_title']!='Owner-only SEO')
                check('Operator session not in native table',c.execute('SELECT COUNT(*) FROM sessions WHERE username=?',(op,)).fetchone()[0]==0 and c.execute('SELECT COUNT(*) FROM builder_operator_sessions WHERE username=?',(op,)).fetchone()[0]==1)
            check('Owner reset password revokes operator session',post('user_reset',{'username':op,'password':newpw,'repeat':newpw},'users')[0]==303 and opget('/admin/builder')[0]==303)
            check('Old password invalid',sign_in(op,opw)[0][0]==401)
            rr,oh=sign_in(op,newpw);check('New operator password valid',rr[0]==303)
            check('Deactivate revokes operator session',post('user_toggle',{'username':op,'active':'0'},'users')[0]==303 and opget('/admin/builder')[0]==303 and sign_in(op,newpw)[0][0]==401)
            check('Reactivate operator',post('user_toggle',{'username':op,'active':'1'},'users')[0]==303)
            rr,oh=sign_in(op,newpw);check('Reactivated login',rr[0]==303)
            page=opget('/admin/builder?section=profile')
            check('Operator logout',request('POST','/admin/logout',urlencode({'csrf':token(page,'csrf')}),{**oh,'Content-Type':'application/x-www-form-urlencoded'})[0]==303 and opget('/admin/builder')[0]==303 and get('/admin/builder?section=users')[0]==200)
            print(f'TOTAL {len(checks)} assertions passed')
        except Exception:
            log.flush();log.seek(0);print(log.read());print((t/'error.log').read_text() if (t/'error.log').exists() else '');raise
        finally:
            for p in (proxy,backend):p.terminate()
            for p in (proxy,backend):p.wait(timeout=10)
            log.close()
if __name__=='__main__':main()
