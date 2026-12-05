"""NCITMS Appearance & Branding extension (Python standard library + Pillow)."""
import html, hmac, io, re, warnings, hashlib, sys
from email import policy
from email.parser import BytesParser
from urllib.parse import urlsplit, parse_qs
from PIL import Image, ImageOps, UnidentifiedImageError

THEMES = {
    'emerald': ('Emerald Gold','Elegan dan institusional','#103d38','#164d43','#e7c889','#f5f7f4','#213a33','#52665d','#dce6df','#e5efe9','#286c54'),
    'navy': ('Royal Navy','Formal dan profesional','#142746','#254d87','#f2cb80','#f1f5fa','#192c45','#46566d','#d9e2ef','#e3ebf6','#345d96'),
    'ocean': ('Modern Ocean','Modern dan dinamis','#103950','#096783','#9de5ef','#eef7fa','#193b49','#466575','#d2e5ed','#dff0f5','#16748b'),
    'burgundy': ('Burgundy Prestige','Premium dan berkarakter','#481d30','#822b49','#efd0ab','#faf4f5','#472738','#72545e','#ecdce2','#f5e5ec','#873d58'),
    'slate': ('Minimalist Slate','Bersih dan minimalis','#202b39','#46566b','#dce5ef','#f4f6f8','#26313e','#536171','#dde3e9','#e7ecf2','#53677e'),
    'forest': ('Forest Nature','Ramah dan natural','#263e29','#426536','#e0d99c','#f5f7ee','#293a29','#53644c','#dce5d3','#e7edde','#567446'),
}
MAX_FILE = 1024*1024
MAX_REQUEST = MAX_FILE + 16384
LOGO_PATH = '/admin/brand-logo'
APPEARANCE = '/admin/appearance'

def normalized_logo(data):
    if not 0 < len(data) <= MAX_FILE:
        raise ValueError('Ukuran logo maksimal 1 MB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=['PNG','JPEG','WEBP']) as src:
                w,h=src.size
                if not 1 <= w <= 4096 or not 1 <= h <= 4096 or w*h > 8_000_000:
                    raise ValueError('Dimensi logo maksimal 4096 piksel dan 8 megapiksel.')
                if getattr(src,'n_frames',1) != 1:
                    raise ValueError('Gunakan logo statis, bukan animasi.')
                src.load()
                image=ImageOps.exif_transpose(src).convert('RGBA')
                image.thumbnail((512,512),Image.Resampling.LANCZOS)
                # Reconstruct pixels only: no source metadata, scripts or trailing bytes.
                clean=Image.frombytes('RGBA',image.size,image.tobytes())
                out=io.BytesIO();clean.save(out,format='PNG',optimize=True)
                return out.getvalue()
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError,Image.DecompressionBombWarning,SyntaxError,OverflowError):
        raise ValueError('File bukan gambar PNG, JPEG atau WebP yang valid.') from None

def stylesheet(key):
    _,_,deep,main,accent,paper,ink,muted,line,soft,glow=THEMES[key]
    return f'''
:root{{--deep:{deep};--green:{main};--gold:{accent};--paper:{paper};--ink:{ink};--muted:{muted};--line:{line};--brand-soft:{soft};--brand-glow:{glow}}}
.hero{{background:radial-gradient(ellipse at 95% 0%,var(--brand-glow),transparent 65%),var(--deep)}}
.brand small,.hero p{{color:#f1f4f6}} .glyph,.step b,.status{{background:var(--brand-soft);color:var(--green)}}
.status.off{{background:#ecefed;color:#52665d}} .notice:not(.error){{background:var(--brand-soft);color:var(--deep)}}
.brand .logo.brand-image{{background:#fff;width:52px;height:52px;overflow:hidden;padding:4px;border-radius:12px}}
.brand-image img{{display:block;width:100%;height:100%;object-fit:contain}}
.appearance-panel{{margin:0 0 24px;scroll-margin-top:16px}} .appearance-head{{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}}
.appearance-head h2{{margin:0}} .appearance-grid{{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:24px;margin-top:18px}}
.appearance-grid>*{{min-width:0}} .theme-options{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,170px),1fr));gap:12px;margin:12px 0 18px}}
.theme-option{{display:block;position:relative;cursor:pointer;min-width:0}} .theme-option input{{position:absolute;top:10px;right:10px;accent-color:var(--green);width:18px;height:18px;margin:0}}
.theme-card{{display:block;border:2px solid var(--line);border-radius:13px;padding:12px;background:white;min-height:108px}}
.theme-option input:checked+.theme-card{{border-color:var(--green);box-shadow:0 0 0 2px var(--brand-soft)}}
.theme-option input:focus-visible+.theme-card{{outline:3px solid var(--green);outline-offset:2px}}
.theme-card strong{{display:block;padding-right:21px;font-size:14px}} .theme-card small{{display:block;font-size:12px;color:var(--muted);margin-top:3px}}
.swatches{{display:flex;gap:4px;margin-top:12px}} .swatches i{{height:24px;flex:1;border-radius:4px;border:1px solid #00000014}}
.brand-preview{{display:grid;place-items:center;width:120px;height:120px;border:1px solid var(--line);border-radius:16px;background:#fff;margin:12px 0}}
.brand-preview img{{width:100%;height:100%;object-fit:contain;padding:8px}} .brand-preview span{{font-size:30px;font-weight:900;color:var(--deep)}}
.appearance-grid input[type=file]{{width:100%;font:inherit;margin:10px 0 14px;font-size:14px}} .appearance-grid h3{{margin:0 0 8px}}
.appearance-nav{{margin:12px 0 20px;display:flex;flex-wrap:wrap;gap:8px}} .appearance-grid form{{margin:0 0 10px}}
@media(max-width:760px){{.appearance-grid{{grid-template-columns:1fr}}}} @media(max-width:520px){{.brand .logo.brand-image{{width:38px;height:38px}} .appearance-panel{{padding:16px}} .theme-options{{grid-template-columns:1fr 1fr}} .theme-card{{padding:8px}} .theme-card strong{{font-size:12px;overflow-wrap:anywhere}}}}
'''

def install(g):
    db, Handler = g['db'],g['Handler']
    original_page, original_dashboard = g['page'],g['dashboard']
    original_get, original_post = Handler.do_GET,Handler.post
    def init_schema():
        with db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS appearance_v31 (id INTEGER PRIMARY KEY CHECK(id=1), theme TEXT NOT NULL, logo BLOB)')
            c.execute("INSERT OR IGNORE INTO appearance_v31(id,theme,logo) VALUES(1,'emerald',NULL)")
    def state():
        with db() as c:
            row=c.execute('SELECT theme, logo FROM appearance_v31 WHERE id=1').fetchone()
        key=row['theme'] if row and row['theme'] in THEMES else 'emerald'
        logo=row['logo'] if row else None
        return key,logo
    def logo_url(logo):
        return LOGO_PATH+'?v='+hashlib.sha256(logo).hexdigest()[:16]
    def themed_page(*args,**kwargs):
        key,logo=state()
        page=original_page(*args,**kwargs)
        page=page.replace('</style>',stylesheet(key)+'</style>',1)
        if logo:
            page=page.replace('<span class="logo" aria-hidden="true">EM</span>',f'<span class="logo brand-image"><img src="{logo_url(logo)}" alt="Logo LPK Eka Mulya"></span>',1)
        return page.replace('</head>','<meta name="appearance-version" content="NCITMS-APPEARANCE-3.1"></head>',1)
    def panel(s):
        key,logo=state(); csrf=g['csrf'](s)
        options=[]
        for k,(name,description,deep,main,accent,paper,*_) in THEMES.items():
            swatches=''.join(f'<i style="background:{color}"></i>' for color in (deep,main,accent,paper))
            options.append(f'<label class="theme-option"><input type="radio" name="theme" value="{k}" {"checked" if k==key else ""}><span class="theme-card"><strong>{name}</strong><small>{description}</small><span class="swatches" aria-hidden="true">{swatches}</span></span></label>')
        preview=f'<img src="{logo_url(logo)}" alt="Logo aktif">' if logo else '<span>EM</span>'
        return f'''<nav class="appearance-nav" aria-label="Menu admin"><a class="button outline" href="#form-management">Kelola formulir</a><a class="button outline" href="#appearance">Tampilan &amp; branding</a><a class="button outline" href="/" target="_blank" rel="noopener">Pratinjau portal ↗</a></nav>
<section class="panel appearance-panel" id="appearance"><div class="appearance-head"><h2>Tampilan &amp; Branding</h2><span class="muted">Tema aktif: {THEMES[key][0]}</span></div><p class="muted">Personalisasi identitas portal tanpa mengubah data pendaftaran.</p><div class="appearance-grid"><div><h3>Tema website</h3><form method="post" action="{APPEARANCE}">{csrf}<input type="hidden" name="action" value="theme"><div class="theme-options" role="group" aria-label="Pilihan tema">{''.join(options)}</div><button>Simpan tema</button></form><form method="post" action="{APPEARANCE}">{csrf}<input type="hidden" name="action" value="reset_theme"><button class="outline">Reset tema standar</button></form></div><div><h3>Logo lembaga</h3><div class="brand-preview">{preview}</div><p class="muted">PNG, JPEG, WebP · maks. 1 MB. Logo diperkecil secara proporsional hingga 512 px.</p><form method="post" enctype="multipart/form-data" action="{APPEARANCE}">{csrf}<input type="hidden" name="action" value="logo"><label for="brand-file">Pilih gambar logo</label><input id="brand-file" name="logo" type="file" accept="image/png,image/jpeg,image/webp" required><button>Upload logo</button></form><form method="post" action="{APPEARANCE}">{csrf}<input type="hidden" name="action" value="remove_logo"><button class="danger" {"" if logo else "disabled"}>Hapus logo</button></form></div></div></section><div id="form-management"></div>'''
    def dashboard(s,message='',error=False):
        return original_dashboard(s,message,error).replace('<div class="stats">',panel(s)+'<div class="stats">',1)
    def get(self):
        p=urlsplit(self.path).path
        if p==LOGO_PATH:
            _,logo=state()
            if not logo:return self.send('Logo tidak tersedia',404)
            self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(logo)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cross-Origin-Resource-Policy','same-origin');self.end_headers();self.wfile.write(logo);return
        if p=='/admin/' and parse_qs(urlsplit(self.path).query).get('appearance')==['saved']:
            s=self.session()
            if s and s['username']:return self.send(dashboard(s,'Pengaturan tampilan berhasil disimpan.'))
        return original_get(self)
    def post(self):
        if urlsplit(self.path).path!=APPEARANCE:return original_post(self)
        try:
            return appearance_post(self)
        except (BrokenPipeError,ConnectionResetError):
            raise
        except Exception as exc:
            print('Appearance: internal error '+type(exc).__name__,file=sys.stderr,flush=True)
            raise
    def appearance_post(self):
        s=self.session()
        if not s or not s['username']:return self.send('Silakan login',403)
        # NCITMS-HOTFIX-3.1.1: support same-origin browser navigation from older cached pages.
        origin=self.headers.get('Origin')
        fetch_site=self.headers.get('Sec-Fetch-Site')
        if fetch_site in ('cross-site','same-site') or (origin not in (None,'https://'+g['HOST']) and not (origin=='null' and fetch_site=='same-origin')):
            return self.send('Origin tidak diizinkan. Buka ulang halaman admin.',403)
        if self.headers.get('Transfer-Encoding'):return self.send('Format tidak didukung',415)
        try:n=int(self.headers.get('Content-Length','0'))
        except ValueError:return self.send('Bad request',400)
        if not 0<n<=MAX_REQUEST:return self.send('Ukuran upload tidak valid',413)
        content_type=self.headers.get('Content-Type','')
        kind=content_type.split(';',1)[0].strip().lower()
        if kind not in ('application/x-www-form-urlencoded','multipart/form-data'):return self.send('Format tidak didukung',415)
        if kind=='application/x-www-form-urlencoded' and n>16384:return self.send('Ukuran data tidak valid',413)
        try:
            body=self.rfile.read(n)
            if len(body)!=n:raise ValueError('Data upload tidak lengkap.')
            data={};logo_data=None
            if kind=='multipart/form-data':
                if '\n' in content_type or '\r' in content_type:raise ValueError('Format upload tidak valid.')
                msg=BytesParser(policy=policy.default).parsebytes(('Content-Type: '+content_type+'\r\nMIME-Version: 1.0\r\n\r\n').encode('ascii')+body)
                if not msg.is_multipart() or msg.defects:raise ValueError('Format upload tidak valid.')
                for part in msg.iter_parts():
                    name=part.get_param('name',header='content-disposition')
                    if name not in ('csrf','action','logo') or name in data or part.is_multipart() or part.defects or part.get_content_disposition()!='form-data':raise ValueError('Format upload tidak valid.')
                    value=part.get_payload(decode=True)
                    if value is None:raise ValueError('Format upload tidak valid.')
                    if name=='logo':logo_data=value;data[name]='file'
                    else:data[name]=value.decode('utf-8')
            else:
                params=parse_qs(body.decode('utf-8'),keep_blank_values=True,max_num_fields=5)
                if any(len(v)!=1 for v in params.values()):raise ValueError('Data tidak valid.')
                data={k:v[0] for k,v in params.items()}
        except (ValueError,UnicodeError):return self.send('Format data tidak valid',400)
        if not hmac.compare_digest(data.get('csrf','').encode(),s['csrf'].encode()):return self.send('Sesi atau token tidak valid',403)
        try:
            action=data.get('action')
            if action=='theme' and data.get('theme') in THEMES and kind=='application/x-www-form-urlencoded':
                with db() as c:c.execute('UPDATE appearance_v31 SET theme=? WHERE id=1',(data['theme'],))
            elif action=='reset_theme' and kind=='application/x-www-form-urlencoded':
                with db() as c:c.execute("UPDATE appearance_v31 SET theme='emerald' WHERE id=1")
            elif action=='remove_logo' and kind=='application/x-www-form-urlencoded':
                with db() as c:c.execute('UPDATE appearance_v31 SET logo=NULL WHERE id=1')
            elif action=='logo' and kind=='multipart/form-data' and logo_data is not None:
                logo=normalized_logo(logo_data)
                with db() as c:c.execute('UPDATE appearance_v31 SET logo=? WHERE id=1',(logo,))
            else:raise ValueError('Pengaturan tampilan tidak valid.')
        except ValueError as e:return self.send(dashboard(s,str(e),True),400)
        return self.redirect('/admin/?appearance=saved#appearance')
    g['page']=themed_page;g['dashboard']=dashboard;Handler.do_GET=get;Handler.post=post
    return init_schema
