"""Additive training administration, tenant-scoped records and public catalogue.
No privileged shell, no Nextcloud credentials, no cross-tenant access by default.
"""
import csv, io, datetime as dt, hmac, html, json, os, re, secrets, sqlite3, urllib.request, urllib.error
from urllib.parse import urlsplit, parse_qs, urlencode
from zoneinfo import ZoneInfo

BASE='/admin/training'
PERMS=('dashboard','programs','participants','verify','certificates','ai')
STATES={'pending':{'verified','rejected'},'verified':{'approved','rejected'},'approved':{'completed'},'completed':set(),'rejected':set()}
SCHEMA='''
CREATE TABLE IF NOT EXISTS training_org(id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS training_membership(org INTEGER NOT NULL REFERENCES training_org(id), username TEXT NOT NULL REFERENCES builder_operators(username), permissions TEXT NOT NULL, PRIMARY KEY(org,username));
CREATE TABLE IF NOT EXISTS training_program(id INTEGER PRIMARY KEY, org INTEGER NOT NULL REFERENCES training_org(id), title TEXT NOT NULL, description TEXT NOT NULL, starts TEXT NOT NULL, url TEXT NOT NULL, active INTEGER NOT NULL CHECK(active IN (0,1)), UNIQUE(id,org));
CREATE TABLE IF NOT EXISTS training_person(id INTEGER PRIMARY KEY, org INTEGER NOT NULL REFERENCES training_org(id), program INTEGER NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL, source TEXT NOT NULL, external_id TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('pending','verified','approved','rejected','completed')), reg TEXT UNIQUE, created TEXT NOT NULL, UNIQUE(org,program,source,external_id), UNIQUE(id,org), FOREIGN KEY(program,org) REFERENCES training_program(id,org));
CREATE TABLE IF NOT EXISTS training_counter(org INTEGER NOT NULL REFERENCES training_org(id), year INTEGER NOT NULL, seq INTEGER NOT NULL, PRIMARY KEY(org,year));
CREATE TABLE IF NOT EXISTS training_cert(id INTEGER PRIMARY KEY, org INTEGER NOT NULL REFERENCES training_org(id), person INTEGER NOT NULL UNIQUE, number TEXT NOT NULL UNIQUE, token TEXT NOT NULL UNIQUE, snapshot TEXT NOT NULL, issued TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0,1)), FOREIGN KEY(person,org) REFERENCES training_person(id,org));
CREATE TABLE IF NOT EXISTS training_event(id INTEGER PRIMARY KEY, org INTEGER REFERENCES training_org(id), actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, created TEXT NOT NULL);
'''

def esc(x):return html.escape(str(x),quote=True)
def now():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def clean(x,n=120,required=True):
    x=x.strip()
    if (required and not x) or len(x)>n or any(ord(i)<32 and i not in '\n\t' for i in x):raise ValueError('Isian tidak valid atau terlalu panjang.')
    return x

def positive(x):
    if not re.fullmatch(r'[1-9][0-9]{0,9}',str(x)):raise ValueError('ID tidak valid.')
    return int(x)

def owner(s):return bool(s and s['username'] and not (isinstance(s,dict) and s.get('role')=='operator'))
def permissions(c,s,org):
    if not s or not s['username']:return set()
    if owner(s):return set(PERMS)
    r=c.execute('SELECT m.permissions FROM training_membership m JOIN builder_operators o ON o.username=m.username WHERE m.org=? AND m.username=? AND o.active=1',(org,s['username'])).fetchone()
    return set(json.loads(r[0])) & set(PERMS) if r else set()
def event(c,s,org,action,target=''):
    c.execute('INSERT INTO training_event(org,actor,action,target,created) VALUES(?,?,?,?,?)',(org,s['username'],action,str(target),now()))
def row(c,table,org,rid):
    assert table in ('training_program','training_person','training_cert')
    r=c.execute(f'SELECT * FROM {table} WHERE id=? AND org=?',(rid,org)).fetchone()
    if not r:raise ValueError('Data tidak ditemukan dalam lembaga ini.')
    return r

def regno(c,org):
    year=dt.datetime.now(ZoneInfo("Asia/Jakarta")).year
    c.execute('INSERT INTO training_counter VALUES(?,?,1) ON CONFLICT(org,year) DO UPDATE SET seq=seq+1',(org,year))
    seq=c.execute('SELECT seq FROM training_counter WHERE org=? AND year=?',(org,year)).fetchone()[0]
    code=c.execute('SELECT code FROM training_org WHERE id=?',(org,)).fetchone()[0]
    return f'{code}/{year}/{seq:06d}'

def add_person(c,org,program,name,email,source,external):
    row(c,'training_program',org,program)
    name=clean(name);email=clean(email,254,False)
    if email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise ValueError('Email tidak valid.')
    external=clean(external,120)
    r=c.execute('SELECT id,name,email FROM training_person WHERE org=? AND program=? AND source=? AND external_id=?',(org,program,source,external)).fetchone()
    if r:
        if (r['name'],r['email'])!=(name,email):raise ValueError('ID sumber sudah ada dengan data berbeda; periksa sebelum impor ulang.')
        return False
    c.execute('INSERT INTO training_person(org,program,name,email,source,external_id,status,created) VALUES(?,?,?,?,?,?,?,?)',(org,program,name,email,source,external,'pending',now()))
    return True

def certificate_pdf(snapshot,verify):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4,landscape
    from reportlab.lib.utils import ImageReader
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import qrcode
    out=io.BytesIO(); w,h=landscape(A4); cv=canvas.Canvas(out,pagesize=(w,h));cv.setTitle('Sertifikat pelatihan')
    cv.setFillColor(HexColor('#f9faf7'));cv.rect(0,0,w,h,fill=1,stroke=0)
    cv.setStrokeColor(HexColor('#174c43'));cv.setLineWidth(5);cv.rect(24,24,w-48,h-48,fill=0)
    # Use system fonts, not redistributed font binaries. Fit long labels within reserved bands.
    for font,file in [('TrainingRegular','DejaVuSans.ttf'),('TrainingBold','DejaVuSans-Bold.ttf')]:
        if font not in pdfmetrics.getRegisteredFontNames():pdfmetrics.registerFont(TTFont(font,'/usr/share/fonts/truetype/dejavu/'+file))
    def fitted(text,font,size,top,bottom,width):
        # Split very long single words as well as normal names/titles.
        def lines_at(sz):
            out=[];line=''
            for ch in text:
                if pdfmetrics.stringWidth(line+ch,font,sz)>width and line:
                    pivot=line.rfind(' ')
                    if pivot>0:out.append(line[:pivot]);line=line[pivot+1:]+ch
                    else:out.append(line);line=ch
                else:line+=ch
            return out+[line]
        for sz in range(size,8,-1):
            lines=lines_at(sz);leading=sz*1.24
            if len(lines)*leading<=top-bottom:break
        else:raise ValueError('Teks sertifikat terlalu panjang untuk template.')
        cv.setFont(font,sz)
        for i,line in enumerate(lines):cv.drawCentredString(w/2,top-sz-i*leading,line)
    cv.setFillColor(HexColor('#174c43'));fitted(snapshot['org'],'TrainingBold',17,h-49,h-102,w-100)
    cv.setFont('TrainingBold',30);cv.drawCentredString(w/2,h-141,'SERTIFIKAT PELATIHAN')
    cv.setFont('TrainingRegular',14);cv.drawCentredString(w/2,h-178,'Diberikan kepada')
    fitted(snapshot['name'],'TrainingBold',28,h-194,h-290,w-105)
    cv.setFont('TrainingRegular',14);cv.drawCentredString(w/2,h-316,'Telah menyelesaikan program:')
    fitted(snapshot['program'],'TrainingBold',19,h-331,145,w-105)
    cv.setFont('TrainingRegular',10);cv.drawString(58,101,'Nomor: '+snapshot['number']);cv.drawString(58,84,'Registrasi: '+snapshot['reg']);cv.drawString(58,67,'Tanggal penerbitan: '+snapshot['date'][:10]);cv.drawString(58,50,'Dokumen internal lembaga; verifikasi melalui QR.')
    pic=io.BytesIO();qrcode.make(verify).save(pic,format='PNG');pic.seek(0);cv.drawImage(ImageReader(pic),w-145,45,93,93);cv.showPage();cv.save();return out.getvalue()

PROMPTS={'announcement':'Buat contoh pengumuman pembukaan pelatihan dalam bahasa Indonesia, dengan placeholder tanggal dan lokasi.','faq':'Buat contoh FAQ pendaftaran pelatihan dalam bahasa Indonesia. Jangan mengarang syarat resmi.','checklist':'Buat checklist administrasi verifikasi peserta pelatihan dalam bahasa Indonesia.'}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None

def ai_draft(topic):
    model=os.environ.get('NCITMS_OLLAMA_MODEL','')
    if topic not in PROMPTS:raise ValueError('Topik tidak valid.')
    if not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,100}',model):raise ValueError('AI lokal belum dikonfigurasi oleh teknisi.')
    data=json.dumps({'model':model,'prompt':PROMPTS[topic],'stream':False,'options':{'num_predict':256}}).encode()
    req=urllib.request.Request('http://127.0.0.1:11434/api/generate',data=data,headers={'Content-Type':'application/json'})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with opener.open(req,timeout=12) as r:
            raw=r.read(65537)
            if len(raw)>65536:raise ValueError('Respons AI terlalu besar.')
            result=json.loads(raw)['response']
            if not isinstance(result,str):raise ValueError('Respons AI tidak valid.')
            return result[:8000]
    except (OSError,ValueError,KeyError,TypeError) as exc:raise ValueError('AI lokal belum tersedia atau respons tidak valid.') from exc

def install(g):
    db,H=g['db'],g['Handler'];oldget,oldpost,oldsend=H.do_GET,H.post,H.send
    def init():
        with db() as c:
            c.executescript(SCHEMA)
            c.execute('INSERT OR IGNORE INTO training_org(id,code,name) VALUES(1,?,?)',('ORG',g['NAME']))
    def connect(c):c.execute('PRAGMA foreign_keys=ON')
    def session(self):
        s=self.session();return s if s and s['username'] else None
    def page(title,body,admin=True):
        # Scope own page styling; keep legacy templates and CSP unchanged.
        return '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(title)+'</title><style>'+g['CSS']+'''\nmain{max-width:1200px;margin:auto;padding:24px 16px} .tr-nav{display:flex;flex-wrap:wrap;gap:14px;margin:16px 0}.tr-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px}.tr-table{overflow-x:auto}table{border-collapse:collapse;width:100%}th,td{padding:10px;text-align:left;border-bottom:1px solid #dce6df;vertical-align:top}form label{display:block;margin:8px 0}input,select,textarea{max-width:100%;width:100%}input[type=checkbox]{width:auto}form button{margin:6px 0} .tr-small{font-size:13px;color:#52665d}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style></head><body><header><nav class="wrap nav"><a class="brand" href="/">NCITMS · Pelatihan</a>'''+('<a class="nav-link" href="/admin/">Admin portal</a>' if admin else '<a class="nav-link" href="/">Portal</a>')+'</nav></header><main><h1>'+esc(title)+'</h1>'+body+'</main></body></html>'
    def form(s,org,action,body,button):
        return f'<form method="post" action="{BASE}">{g["csrf"](s)}<input type="hidden" name="org" value="{org}"><input type="hidden" name="action" value="{action}">{body}<button type="submit">{esc(button)}</button></form>'
    def field(k,label,limit=120,typ='text',required=True):return f'<label>{esc(label)}<input name="{k}" type="{typ}" maxlength="{limit}" {"required" if required else ""}></label>'
    def select(k,items):return f'<select name="{k}">'+''.join(f'<option value="{esc(v)}">{esc(t)}</option>' for v,t in items)+'</select>'
    def nav(c,s,org,allowed):
        orgs=[r for r in c.execute('SELECT * FROM training_org ORDER BY name') if permissions(c,s,r['id'])]
        out='<div class="tr-nav">'+''.join(f'<a href="{BASE}?org={r["id"]}">{esc(r["name"])}</a>' for r in orgs)+'</div><div class="tr-nav">'
        for k,label in [('dashboard','Statistik'),('programs','Program'),('participants','Peserta'),('verify','Verifikasi'),('certificates','Sertifikat'),('ai','Asisten AI'),('system','Sistem'),('roles','Lembaga & akses')]:
            if k in allowed or (owner(s) and k in ('system','roles')):out+=f'<a href="{BASE}?org={org}&section={k}">{label}</a>'
        return out+'</div>'
    def admin(s,org,section,msg=''):
        with db() as c:
            orgrow=c.execute('SELECT * FROM training_org WHERE id=?',(org,)).fetchone();allowed=permissions(c,s,org)
            if not orgrow or not allowed:return None
            if section not in allowed and not (owner(s) and section in ('system','roles')):return None
            content=nav(c,s,org,allowed)+f'<h2>{esc(orgrow["name"])}</h2>'+ (f'<p role="status">{esc(msg)}</p>' if msg else '')
            if section=='dashboard':
                counts=dict(c.execute('SELECT status,count(*) FROM training_person WHERE org=? GROUP BY status',(org,)))
                content+='<p>Data aktual dari catatan peserta lokal dan impor. Bukan jumlah klik atau hitungan langsung API Nextcloud.</p><div class="tr-grid">'+''.join(f'<section class="panel"><h3>{esc(k)}</h3><h2>{n}</h2></section>' for k,n in [('Total',sum(counts.values())),*[(k,counts.get(k,0)) for k in STATES]])+'</div>'
                content+='<h3>Per program</h3>'+''.join(f'<p>{esc(r[0])}: {r[1]} peserta</p>' for r in c.execute('SELECT p.title,count(t.id) FROM training_program p LEFT JOIN training_person t ON t.program=p.id AND t.org=p.org WHERE p.org=? GROUP BY p.id',(org,)))
            elif section=='programs':
                body=field('title','Nama program')+'<label>Deskripsi<textarea name="description" maxlength="2000"></textarea></label>'+field('starts','Tanggal mulai',10,'date',False)+field('url','Link publik Nextcloud Forms (opsional)',500,'url',False)+'<label><input type="checkbox" name="active" value="1"> Publikasikan</label>'
                content+='<section class="panel"><h3>Tambah program</h3>'+form(s,org,'program_add',body,'Simpan')+'</section>'
                for r in c.execute('SELECT * FROM training_program WHERE org=? ORDER BY id DESC LIMIT 200',(org,)):
                    content+=f'<section class="panel"><h3>{esc(r["title"])}</h3><p>{esc(r["description"])}</p><p>{esc(r["starts"])} · {"Publik" if r["active"] else "Draft"}</p>'+form(s,org,'program_toggle',f'<input type="hidden" name="id" value="{r["id"]}">','Ubah status publikasi')+'</section>'
            elif section=='participants':
                opts=[(r[0],r[1]) for r in c.execute('SELECT id,title FROM training_program WHERE org=? ORDER BY title',(org,))]
                if opts:
                    body='<label>Program'+select('program',opts)+'</label>'
                    content+='<section class="panel"><h3>Tambah peserta</h3>'+form(s,org,'person_add',body+field('name','Nama lengkap')+field('email','Email (opsional)',254,'email',False),'Tambah')+'</section>'
                    content+='<section class="panel"><h3>Impor CSV (maksimum 50 baris per batch)</h3><p>Header wajib: external_id,name,email. Gunakan ID submission yang stabil. Jangan memasukkan data sensitif selain nama/email.</p>'+form(s,org,'person_import',body+'<textarea name="csv" maxlength="12000" rows="6" required placeholder="external_id,name,email"></textarea>','Impor')+'</section>'
                else:content+='<p>Buat program terlebih dahulu.</p>'
                content+='<div class="tr-table"><table><tr><th>Nama</th><th>Program</th><th>Status</th><th>Registrasi</th><th>Sumber</th></tr>'+''.join(f'<tr><td>{esc(r["name"])}</td><td>{esc(r["title"])}</td><td>{esc(r["status"])}</td><td>{esc(r["reg"] or "—")}</td><td>{esc(r["source"])}</td></tr>' for r in c.execute('SELECT t.*,p.title FROM training_person t JOIN training_program p ON p.id=t.program AND p.org=t.org WHERE t.org=? ORDER BY t.id DESC LIMIT 200',(org,)))+'</table></div><p>Menampilkan 200 catatan terbaru.</p>'
            elif section=='verify':
                content+='<p>Urutan: pending → verified → approved → completed. Penolakan hanya sebelum approval. Nomor registrasi dibuat saat approval.</p>'
                for r in c.execute("SELECT * FROM training_person WHERE org=? AND status IN ('pending','verified','approved') ORDER BY id DESC LIMIT 200",(org,)):
                    content+=f'<section class="panel"><b>{esc(r["name"])}</b> · {esc(r["status"])} · {esc(r["reg"] or "—")}'+form(s,org,'transition',f'<input type="hidden" name="id" value="{r["id"]}"><input type="hidden" name="expected" value="{r["status"]}">'+select('next',[(k,k) for k in sorted(STATES[r['status']])]),'Konfirmasi perubahan')+'</section>'
            elif section=='certificates':
                content+='<p>Terbitkan hanya setelah peserta selesai. QR publik menampilkan status, nomor, lembaga dan program tanpa nama/email.</p>'
                for r in c.execute("SELECT p.id,p.name FROM training_person p LEFT JOIN training_cert x ON x.person=p.id WHERE p.org=? AND p.status='completed' AND x.id IS NULL ORDER BY p.id DESC LIMIT 200",(org,)):
                    content+=f'<section class="panel">{esc(r["name"])}'+form(s,org,'cert_issue',f'<input type="hidden" name="id" value="{r["id"]}">','Terbitkan sertifikat')+'</section>'
                for r in c.execute('SELECT * FROM training_cert WHERE org=? ORDER BY id DESC LIMIT 200',(org,)):
                    content+=f'<section class="panel">{esc(r["number"])} · {"Dicabut" if r["revoked"] else "Valid"} '
                    if not r['revoked']:content+=f'<a href="{BASE}/pdf?org={org}&id={r["id"]}">PDF</a> · <a href="/verify-certificate?token={r["token"]}">Verifikasi</a>'+form(s,org,'cert_revoke',f'<input type="hidden" name="id" value="{r["id"]}"><label><input type="checkbox" name="confirm" value="1" required> Konfirmasi pencabutan</label>','Cabut')
                    content+='</section>'
            elif section=='roles':
                content+='<p>Hanya Super Admin. Izin berikut mengatur modul Pelatihan; peran Operator Portal V3.4 tetap berlaku pada menu portal bersama.</p><section class="panel"><h3>Tambah lembaga</h3>'+form(s,org,'org_add',field('code','Kode unik (A-Z/angka)',12)+field('name','Nama lembaga'),'Buat lembaga')+'</section>'
                ops=[(r[0],r[0]) for r in c.execute('SELECT username FROM builder_operators WHERE active=1 ORDER BY username')]
                if ops:
                    body=select('username',ops)+''.join(f'<label><input type="checkbox" name="perm_{k}" value="1"> {k}</label>' for k in PERMS)
                    content+='<section class="panel"><h3>Atur akses operator di lembaga ini</h3><p>Centang hak baru untuk mengganti hak lama. Tidak ada centang = cabut seluruh akses.</p>'+form(s,org,'grant',body,'Simpan izin')+'</section>'
                content+='<h3>Hak yang tersimpan</h3>'+''.join(f'<p>{esc(r["username"])}: {esc(", ".join(json.loads(r["permissions"])))}</p>' for r in c.execute('SELECT * FROM training_membership WHERE org=?',(org,)))
            elif section=='system':
                check=c.execute('PRAGMA quick_check').fetchone()[0]
                content+=f'<section class="panel"><h3>Self-diagnostic</h3><p>SQLite: {esc(check)}</p><p>Backend HTTP: aktif (halaman ini berhasil dimuat).</p><p>Versi: 3.5.0-rc2</p><p>Backup/restore/update/staging dijalankan teknisi melalui CLI root; tidak ada shell pada dashboard.</p><pre>sudo /opt/ncitms-hub/manage/audit.sh\nsudo /opt/ncitms-hub/manage/backup.sh\nsudo /opt/ncitms-hub/manage/restore.sh /path/backup\nsudo /opt/ncitms-hub/manage/update.sh check</pre></section><h3>Audit aktivitas lembaga</h3>'+''.join(f'<p>{esc(r["created"])} · {esc(r["actor"])} · {esc(r["action"])} · {esc(r["target"])}</p>' for r in c.execute('SELECT * FROM training_event WHERE org=? ORDER BY id DESC LIMIT 50',(org,)))
            elif section=='ai':
                content+='<p>Asisten lokal opsional melalui Ollama loopback. Hanya prompt template; tidak membaca data peserta. Hasil berupa draft, tidak dipublikasikan otomatis.</p>'+form(s,org,'ai',select('topic',[(k,k) for k in PROMPTS]),'Buat draft')
            return page('NCITMS Training Center',content)
    def public_available(c):
        r=c.execute('SELECT published FROM builder_state WHERE id=1').fetchone()
        return bool(r and not json.loads(r[0]).get('maintenance',False))
    def get(self):
        path=urlsplit(self.path).path
        if path not in (BASE,BASE+'/pdf','/programs','/verify-certificate'):return oldget(self)
        q=parse_qs(urlsplit(self.path).query);val=lambda k,d='':q.get(k,[d])[0]
        try:
            if path=='/programs':
                with db() as c:
                    if not public_available(c):return self.send('Portal sedang dipelihara.',503)
                    content='<div class="tr-grid">'+''.join(f'<section class="panel"><small>{esc(r["institution"])}</small><h2>{esc(r["title"])}</h2><p>{esc(r["description"])}</p><p>{esc(r["starts"])}</p>'+ (f'<a href="{esc(g["canonical"](r["url"]))}" rel="noopener noreferrer">Buka formulir pendaftaran</a>' if r['url'] else '')+'</section>' for r in c.execute('SELECT p.*,o.name institution FROM training_program p JOIN training_org o ON p.org=o.id WHERE p.active=1 ORDER BY o.name,p.starts,p.title LIMIT 200'))+'</div>'
                return self.send(page('Katalog program pelatihan',content,False))
            if path=='/verify-certificate':
                token=val('token')
                if not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):return self.send('Sertifikat tidak ditemukan.',404)
                with db() as c:r=c.execute('SELECT * FROM training_cert WHERE token=?',(token,)).fetchone()
                if not r:return self.send('Sertifikat tidak ditemukan.',404)
                snap=json.loads(r['snapshot']);return self.send(page('Verifikasi sertifikat',f'<h2>{"DICABUT" if r["revoked"] else "VALID"}</h2><p>Nomor: {esc(r["number"])}</p><p>Lembaga: {esc(snap["org"])}</p><p>Program: {esc(snap["program"])}</p><p>Nama pemegang tidak ditampilkan pada halaman publik.</p>',False))
            s=session(self)
            if not s:return self.redirect('/admin/')
            with db() as c:
                eligible=[r[0] for r in c.execute('SELECT id FROM training_org ORDER BY id') if permissions(c,s,r[0])]
            if not eligible:return self.send('Belum ada hak akses modul pelatihan.',403)
            org=positive(val('org',str(eligible[0])))
            if org not in eligible:return self.send('Akses lembaga ditolak.',403)
            if path==BASE+'/pdf':
                with db() as c:
                    if 'certificates' not in permissions(c,s,org):return self.send('Akses ditolak.',403)
                    r=row(c,'training_cert',org,positive(val('id')))
                if r['revoked']:return self.send('Sertifikat dicabut.',410)
                data=certificate_pdf(json.loads(r['snapshot']),'https://'+g['HOST']+'/verify-certificate?token='+r['token'])
                self.send_response(200);self.send_header('Content-Type','application/pdf');self.send_header('Content-Disposition','attachment; filename="sertifikat.pdf"');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store, private');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data);return
            with db() as c:allowed=permissions(c,s,org)
            default='dashboard' if 'dashboard' in allowed else next(k for k in PERMS if k in allowed)
            body=admin(s,org,val('section',default),'Perubahan disimpan.' if val('ok')=='1' else '')
            return self.send(body) if body else self.send('Akses ditolak.',403)
        except (ValueError,UnicodeError):return self.send('Permintaan tidak valid atau data tidak ditemukan.',400)
        except (BrokenPipeError,ConnectionResetError):return
        except Exception as exc:print('Training GET: '+type(exc).__name__,flush=True);return self.send('Kesalahan internal.',500)
    actions={'program_add':'programs','program_toggle':'programs','person_add':'participants','person_import':'participants','transition':'verify','cert_issue':'certificates','cert_revoke':'certificates','org_add':'roles','grant':'roles','ai':'ai'}
    def post(self):
        if urlsplit(self.path).path!=BASE:return oldpost(self)
        try:
            s=session(self)
            if not s:return self.send('Silakan login.',403)
            origin=self.headers.get('Origin');site=self.headers.get('Sec-Fetch-Site')
            if site in ('cross-site','same-site') or origin not in ('https://'+g['HOST'],None):return self.send('Origin ditolak.',403)
            if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Type','').split(';')[0]!='application/x-www-form-urlencoded':return self.send('Format tidak valid.',415)
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=16384:return self.send('Ukuran tidak valid.',413)
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError('Permintaan tidak lengkap.')
            f=parse_qs(raw.decode(),keep_blank_values=True,max_num_fields=30)
            if any(len(v)!=1 for v in f.values()):raise ValueError('Field ganda.')
            v=lambda k:f.get(k,[''])[0]
            if not hmac.compare_digest(v('csrf').encode(),s['csrf'].encode()):return self.send('CSRF ditolak.',403)
            org=positive(v('org'));action=v('action');section=actions.get(action)
            if not section:return self.send('Aksi tidak ditemukan.',400)
            with db() as c:
                connect(c);c.execute('BEGIN IMMEDIATE')
                # Recheck active account + permission within transaction; no privilege from client.
                if owner(s):
                    if not c.execute('SELECT 1 FROM sessions WHERE token=? AND username=? AND expires>strftime(\'%s\',\'now\')',(s['token'],s['username'])).fetchone():return self.send('Sesi berakhir.',403)
                else:
                    if not c.execute('SELECT 1 FROM builder_operator_sessions WHERE token=? AND username=? AND expires>strftime(\'%s\',\'now\')',(s['token'],s['username'])).fetchone():return self.send('Sesi berakhir.',403)
                allowed=permissions(c,s,org)
                if not c.execute('SELECT 1 FROM training_org WHERE id=?',(org,)).fetchone() or (section not in allowed and not (section=='roles' and owner(s))):return self.send('Akses ditolak.',403)
                target=''
                if action=='org_add':
                    code=v('code').strip().upper()
                    if not re.fullmatch(r'[A-Z0-9]{2,12}',code):raise ValueError('Kode lembaga tidak valid.')
                    target=c.execute('INSERT INTO training_org(code,name) VALUES(?,?)',(code,clean(v('name')))).lastrowid
                elif action=='grant':
                    u=v('username')
                    if not c.execute('SELECT 1 FROM builder_operators WHERE username=? AND active=1',(u,)).fetchone():raise ValueError('Operator tidak aktif atau tidak ditemukan.')
                    perms=[k for k in PERMS if v('perm_'+k)=='1'];c.execute('INSERT INTO training_membership VALUES(?,?,?) ON CONFLICT(org,username) DO UPDATE SET permissions=excluded.permissions',(org,u,json.dumps(perms)));target=u
                elif action=='program_add':
                    starts=v('starts');url=v('url').strip()
                    if starts:dt.date.fromisoformat(starts)
                    target=c.execute('INSERT INTO training_program(org,title,description,starts,url,active) VALUES(?,?,?,?,?,?)',(org,clean(v('title')),clean(v('description'),2000,False),starts,g['canonical'](url) if url else '',int(v('active')=='1'))).lastrowid
                elif action=='program_toggle':
                    target=positive(v('id'));row(c,'training_program',org,target);c.execute('UPDATE training_program SET active=1-active WHERE org=? AND id=?',(org,target))
                elif action=='person_add':
                    add_person(c,org,positive(v('program')),v('name'),v('email'),'manual',secrets.token_hex(12))
                elif action=='person_import':
                    rawcsv=v('csv');reader=csv.DictReader(io.StringIO(rawcsv));items=list(reader)
                    if reader.fieldnames!=['external_id','name','email'] or not 1<=len(items)<=50 or any(None in r or None in r.values() for r in items):raise ValueError('CSV tidak valid. Gunakan header dan maksimal 50 baris.')
                    program=positive(v('program'));n_added=sum(add_person(c,org,program,r['name'],r['email'],'csv',r['external_id']) for r in items);target=f'{n_added} baru / {len(items)} baris'
                elif action=='transition':
                    target=positive(v('id'));r=row(c,'training_person',org,target);nxt=v('next')
                    if r['status']!=v('expected') or nxt not in STATES[r['status']]:raise ValueError('Transisi tidak diizinkan atau data sudah berubah.')
                    reg=regno(c,org) if nxt=='approved' else r['reg'];c.execute('UPDATE training_person SET status=?,reg=? WHERE id=? AND org=?',(nxt,reg,target,org))
                elif action=='cert_issue':
                    target=positive(v('id'));r=row(c,'training_person',org,target)
                    if r['status']!='completed' or not r['reg']:raise ValueError('Peserta belum menyelesaikan program.')
                    p=row(c,'training_program',org,r['program']);o=c.execute('SELECT name FROM training_org WHERE id=?',(org,)).fetchone()[0];number='CERT/'+r['reg'];date=now();snap={'org':o,'name':r['name'],'program':p['title'],'reg':r['reg'],'number':number,'date':date}
                    c.execute('INSERT INTO training_cert(org,person,number,token,snapshot,issued) VALUES(?,?,?,?,?,?)',(org,target,number,secrets.token_urlsafe(32),json.dumps(snap,ensure_ascii=False),date))
                elif action=='cert_revoke':
                    target=positive(v('id'));row(c,'training_cert',org,target)
                    if v('confirm')!='1':raise ValueError('Konfirmasi diperlukan.')
                    c.execute('UPDATE training_cert SET revoked=1 WHERE id=? AND org=?',(target,org))
                elif action=='ai':
                    # Authorize before network call; no database transaction held while generating.
                    if v('topic') not in PROMPTS:raise ValueError('Topik tidak valid.')
                    target=v('topic')
                event(c,s,org,action,target)
            if action=='ai':
                result=ai_draft(v('topic'));return self.send(page('Draft AI','<p>Periksa isi sebelum digunakan. Tidak dipublikasikan otomatis.</p><pre>'+esc(result)+'</pre><a href="'+BASE+'?org='+str(org)+'&amp;section=ai">Kembali</a>'))
            return self.redirect(BASE+'?'+urlencode({'org':org,'section':section,'ok':1}))
        except sqlite3.IntegrityError:return self.send('Data sudah ada atau relasi tidak valid.',409)
        except (ValueError,UnicodeError) as exc:return self.send(esc(str(exc)),400)
        except (BrokenPipeError,ConnectionResetError):return
        except Exception as exc:print('Training POST: '+type(exc).__name__,flush=True);return self.send('Kesalahan internal.',500)
    def send(self,body='',status=200,location=None,cookie=None):
        path=urlsplit(self.path).path
        if status==200 and isinstance(body,str):
            if path in ('/','/index.html') and '</head>' in body:body=body.replace('</head>','<meta name="deployment-release" content="NCITMS-DEPLOYMENT-3.5.0-rc2"></head>',1)
            if path in ('/','/index.html') and '<section id="formulir">' in body:body=body.replace('<section id="formulir">','<p><a class="button" href="/programs">Katalog program pelatihan</a></p><section id="formulir">',1)
            elif path in ('/admin/','/admin/builder') and 'builder-sidebar' in body and '</aside>' in body:body=body.replace('</aside>',f'<a href="{BASE}">Training Center</a></aside>',1)
        return oldsend(self,body,status,location,cookie)
    H.do_GET=get;H.post=post;H.send=send
    return init
