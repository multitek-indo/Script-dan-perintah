"""Additive portal builder for NCITMS V3.1; no external network calls."""
import datetime as dt
import base64, hashlib, hmac, html, io, json, re, sqlite3, time, warnings, secrets
from email import policy
from email.parser import BytesParser
from urllib.parse import urlsplit, parse_qs, urlencode
from PIL import Image, ImageOps
from zoneinfo import ZoneInfo

BASE='/admin/builder'
TZ=ZoneInfo('Asia/Jakarta')
MAX=1048576
FONT_NAMES={'system':'Sistem (mengikuti perangkat)','classic':'Georgia — klasik','modern':'Arial — modern','humanist':'Verdana — mudah dibaca'}
ANCHORS={'#formulir':'Daftar formulir','#panduan':'Panduan pendaftaran','#faq':'Pertanyaan umum (FAQ)','#kontak':'Kontak lembaga','/':'Beranda'}
AUDIT_NAMES={'profile':'Simpan profil','hero':'Simpan banner','style':'Simpan tampilan','guide':'Simpan FAQ dan panduan','nav':'Simpan navigasi','announcements':'Simpan pengumuman','maintenance':'Simpan mode pemeliharaan','formmeta':'Simpan pengaturan formulir','upload':'Upload gambar','assign_media':'Pasang gambar','delete_media':'Hapus gambar','publish':'Publikasikan draft','backup':'Buat snapshot','restore':'Pulihkan snapshot'}
FONTS={'system':'system-ui, sans-serif','classic':'Georgia, serif','modern':'Arial, sans-serif','humanist':'Verdana, sans-serif'}
DEFAULT={'name':'LPK EKA MULYA','tagline':'Registration Center','headline':'Raih kompetensi. Bangun masa depan.','intro':'Temukan program dan formulir pendaftaran yang sesuai dengan kebutuhan Anda.','cta':'Lihat formulir','profile':'Pusat informasi dan pendaftaran resmi.','address':'','email':'','phone':'','hours':'','whatsapp':'','instagram':'','footer':'LPK Eka Mulya · Pendaftaran Online','seo_title':'','seo_desc':'','og_image':'','favicon':'','primary':'','accent':'','font':'system','banners':[],'announcements':[],'faq':[],'nav':[],'guide':'Pilih formulir, lengkapi data, lalu kirim pendaftaran. Gunakan kontak aktif.','forms':{},'maintenance':False,'maintenance_text':'Portal sedang dalam pemeliharaan. Silakan kembali nanti.'}
FIELDS={'profile':[('name','Nama lembaga'),('tagline','Tagline'),('profile','Profil singkat'),('address','Alamat'),('email','Email'),('phone','Telepon'),('hours','Jam operasional'),('whatsapp','Nomor WhatsApp'),('instagram','URL Instagram'),('footer','Teks footer')], 'hero':[('headline','Judul utama'),('intro','Deskripsi'),('cta','Teks tombol')], 'style':[('primary','Warna utama'),('accent','Warna aksen'),('font','Font'),('favicon','Favicon')], 'seo':[('seo_title','Judul SEO'),('seo_desc','Deskripsi SEO'),('og_image','Gambar preview link')], 'guide':[('guide','Panduan pendaftaran')], 'maintenance':[('maintenance','Mode maintenance'),('maintenance_text','Pesan pemeliharaan')]}
LONG={'intro','profile','address','guide','maintenance_text','seo_desc'}
MEDIA={'favicon','og_image'}
CSS='''
.builder-editor-list{display:grid;gap:12px;margin:14px 0 22px}.builder-editor-row{border:1px solid var(--line);border-radius:12px;padding:14px;min-width:0;margin:0}.builder-editor-row legend{font-weight:700;padding:0 6px}.builder-editor-row summary{cursor:pointer;font-weight:650;color:var(--green)}.builder-editor-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}.builder-editor-grid>*{min-width:0}.builder-editor-photo{display:block;max-width:100%;width:100%;height:155px;object-fit:contain;background:#f3f5f7;border-radius:8px;margin-bottom:8px}.builder-panel input[type=color]{height:48px;padding:5px;cursor:pointer}.builder-help{font-size:13px;color:var(--muted);margin:0 0 14px;overflow-wrap:anywhere}.builder-editor-row textarea{min-height:76px}.builder-media img{height:180px!important}.builder-panel .danger{color:#a32323;background:white;border-color:#efcccc}.builder-panel :is(input,select,textarea){max-width:100%;box-sizing:border-box}.builder-sidebar a[aria-current]{font-weight:700}.builder-panel #faq p{white-space:pre-wrap}#faq details p{white-space:pre-wrap}.builder-status-note{margin:8px 0 16px}.builder-editor-row .check input{width:18px}.builder-editor-row label{overflow-wrap:anywhere}@media(max-width:850px){.builder-sidebar{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.builder-sidebar strong{grid-column:1/-1}.builder-sidebar a{min-width:0}.builder-editor-grid{grid-template-columns:1fr}}

.builder-contact{margin-bottom:24px}.builder-contact-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:16px}.builder-contact-grid p{white-space:pre-wrap;overflow-wrap:anywhere;margin:4px 0}.builder-panel form button{margin:4px 6px 4px 0}.builder-media{grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr))!important}.builder-media .panel{min-width:0}

.builder-shell{display:grid;grid-template-columns:245px minmax(0,1fr);gap:24px;max-width:1600px;margin:auto;padding:24px clamp(12px,3vw,40px)}.builder-shell>main{padding:0;min-width:0;width:100%}.builder-sidebar{background:var(--deep);color:#fff;border-radius:18px;padding:18px;height:max-content;position:sticky;top:12px}.builder-sidebar a{color:white;display:block;padding:10px 12px;text-decoration:none;border-radius:8px;overflow-wrap:anywhere}.builder-sidebar a:hover,.builder-sidebar a[aria-current]{background:#ffffff23}.builder-sidebar strong{display:block;color:var(--gold);padding:8px 12px}.builder-toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:0 0 18px}.builder-toolbar form{margin:0}.builder-panel{margin:0 0 18px}.builder-panel input:not([type=checkbox]),.builder-panel select,.builder-panel textarea{width:100%;padding:10px;border:1px solid var(--line);border-radius:8px;font:inherit;color:var(--ink);background:white}.builder-panel textarea{min-height:100px}.builder-panel label{display:block;margin:0 0 12px}.builder-panel label.check{display:flex;align-items:center;gap:8px}.builder-panel h2{margin:0 0 10px}.builder-media{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}.builder-media img{width:100%;height:100px;object-fit:contain;background:#f5f5f5}.builder-media code{font-size:12px;overflow-wrap:anywhere}.builder-public{max-width:1500px;margin:auto}.builder-links{display:flex;flex-wrap:wrap;gap:12px}.builder-links a{color:white;text-decoration:none;font-size:14px}.builder-hero{padding-block:clamp(35px,6vw,90px)}.builder-slides{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:12px;padding-bottom:10px}.builder-slide{flex:0 0 100%;scroll-snap-align:start;background:#fff;border-radius:18px;overflow:hidden;color:var(--ink)}.builder-slide img{width:100%;height:clamp(240px,34vw,490px);object-fit:contain;display:block;background:#fff}.builder-slide p{padding:12px;margin:0;color:var(--ink)}.builder-dots{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}.builder-dots a{color:#fff;border:1px solid #ffffff80;border-radius:6px;padding:3px 10px;text-decoration:none}.builder-thumb{width:100%;height:160px;object-fit:cover;border-radius:10px}.builder-search{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}.builder-search input,.builder-search select{padding:10px;font:inherit;border:1px solid var(--line);border-radius:8px;min-width:0;max-width:100%}.builder-search input{flex:1 1 180px}.builder-notice{border-left:4px solid var(--gold);margin:14px 0;padding:15px;background:white;border-radius:8px;white-space:pre-wrap;overflow-wrap:anywhere}.builder-footer{background:var(--deep);color:white;padding:26px 0}.builder-footer a{color:white}.builder-footer p{white-space:pre-wrap;overflow-wrap:anywhere}.builder-wa{position:fixed;bottom:20px;right:20px;background:#146b39;color:white;padding:13px 18px;border-radius:40px;box-shadow:0 4px 16px #0003;text-decoration:none;font-weight:700;z-index:3}.builder-popup{position:fixed;bottom:82px;right:20px;max-width:min(400px,calc(100vw - 40px));background:white;border:1px solid var(--line);padding:18px;border-radius:16px;box-shadow:0 8px 32px #0003;z-index:4;overflow-wrap:anywhere}.builder-popup summary{cursor:pointer;color:var(--green);font-weight:700}.builder-preview{padding:12px;text-align:center;background:#fff1c6;color:#382b00}.builder-table{overflow:auto}.builder-table table{border-collapse:collapse;width:100%}.builder-table td,.builder-table th{padding:8px;border-bottom:1px solid var(--line);text-align:left}.builder-panel pre{white-space:pre-wrap;overflow-wrap:anywhere}.builder-bar{display:inline-block;background:var(--green);height:10px;border-radius:3px}.builder-footer .wrap{padding-bottom:35px} @media(max-width:850px){.builder-shell{grid-template-columns:1fr}.builder-sidebar{position:static;display:flex;flex-wrap:wrap;gap:3px}.builder-sidebar strong{width:100%}.builder-sidebar a{font-size:13px;padding:8px}.builder-links{width:100%;padding-bottom:12px}.builder-nav{flex-wrap:wrap}.builder-wa{bottom:12px;right:12px}.builder-popup{bottom:68px;right:12px}} @media(prefers-reduced-motion:no-preference){.builder-slides{scroll-behavior:smooth}}
.builder-carousel{min-width:0;width:100%}.builder-slides{scroll-behavior:auto;overscroll-behavior-x:contain}.builder-controls{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:8px}.builder-controls[hidden],.builder-dots[hidden]{display:none!important}.builder-controls button{padding:5px 12px;min-height:36px;border:1px solid #ffffff80;background:transparent;color:white;border-radius:8px;font:inherit;cursor:pointer}.builder-controls button[aria-current=true]{background:var(--gold);color:var(--deep);font-weight:700}.builder-controls button:focus-visible{outline:3px solid var(--gold)}.builder-slide p{overflow-wrap:anywhere}@media(max-width:600px){.builder-slide img{height:clamp(230px,90vw,460px)}}
@media(max-width:850px){.builder-sidebar{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.builder-sidebar strong{grid-column:1/-1}}
/* Clean slideshow and full-size image viewer */
.builder-carousel .builder-slides{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;overflow:visible;scroll-snap-type:none;padding:0;min-width:0}.builder-carousel .builder-slide{min-width:0;width:100%;margin:0}.builder-carousel .builder-slide[hidden]{display:none!important}.builder-carousel .builder-slide a{display:block;cursor:zoom-in}.builder-carousel .builder-slide a:focus-visible{outline-offset:-4px}.builder-carousel .builder-slide img{max-width:100%;object-fit:contain}.builder-lightbox{box-sizing:border-box;border:0;border-radius:14px;background:#10151c;color:white;width:max-content;max-width:calc(100vw - 24px);max-height:calc(100dvh - 24px);padding:10px;overflow:auto;margin:auto}.builder-lightbox::backdrop{background:rgba(0,0,0,.88)}.builder-lightbox-top{display:flex;justify-content:flex-end;margin:0 0 8px}.builder-lightbox-close{min-width:44px;min-height:44px;border:1px solid #ffffff66;border-radius:9px;background:#262d38;color:white;font:inherit;font-weight:700;cursor:pointer;padding:6px 14px}.builder-lightbox img{display:block;width:auto;height:auto;max-width:calc(100vw - 44px);max-height:calc(100dvh - 108px);object-fit:contain;margin:auto}.builder-lightbox[open]{overscroll-behavior:contain}.builder-lightbox-close:focus-visible{outline:3px solid #f2cb80}


/* V3.3.2: stable hero + CSS-only failover. Discrete swaps (no motion). */
.hero .builder-hero{max-width:1600px;margin-inline:auto;gap:clamp(24px,5vw,76px);padding-block:clamp(28px,4vw,62px)}
@media(min-width:901px){.hero .builder-hero{grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);align-items:center}.hero .builder-hero h1{font-size:clamp(38px,4.2vw,68px)}}
.builder-carousel{width:100%;max-width:590px;justify-self:center;min-width:0}
.builder-carousel .builder-slides{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto;gap:0;overflow:hidden;border-radius:18px;padding:0;isolation:isolate;background:#ffffff0d}
.builder-carousel .builder-slide,.builder-carousel .builder-slide[hidden]{grid-area:1/1;display:block!important;min-width:0;width:100%;margin:0;visibility:hidden;pointer-events:none;border-radius:18px;overflow:hidden;align-self:start;background:transparent}
.builder-carousel:not([data-ready]) .builder-slide:first-child,.builder-carousel[data-ready] .builder-slide:not([hidden]){visibility:visible;pointer-events:auto}
.builder-carousel .builder-slide a{display:block;background:#fff;border-radius:16px;overflow:hidden}
.builder-carousel .builder-slide img{width:100%;height:clamp(280px,32vw,480px);object-fit:contain;display:block;background:#fff}
.builder-carousel .builder-slide p{margin:0;padding:9px 12px;color:#fff;font-size:14px;line-height:1.4;overflow-wrap:anywhere;background:#0003}
.builder-carousel .builder-caption-hint{margin:10px 0 0;color:#fff;font-size:12px;text-align:center;opacity:.82}
@media(max-width:900px){.hero .builder-hero{grid-template-columns:minmax(0,1fr)}.builder-carousel{max-width:480px}.builder-carousel .builder-slide img{height:clamp(245px,83vw,440px)}}
.builder-carousel:not([data-ready])[data-autoplay="1"] .builder-slide{animation-duration:var(--cycle);animation-delay:var(--offset);animation-timing-function:steps(1,end);animation-iteration-count:infinite;animation-name:var(--animation)}
.builder-carousel:not([data-ready]):focus-within .builder-slide{animation-play-state:paused}
@keyframes builder-cycle-2{0%{visibility:visible;pointer-events:auto}50.000000000%{visibility:hidden;pointer-events:none}100%{visibility:hidden;pointer-events:none}}
@keyframes builder-cycle-3{0%{visibility:visible;pointer-events:auto}33.333333333%{visibility:hidden;pointer-events:none}100%{visibility:hidden;pointer-events:none}}
@keyframes builder-cycle-4{0%{visibility:visible;pointer-events:auto}25.000000000%{visibility:hidden;pointer-events:none}100%{visibility:hidden;pointer-events:none}}
@keyframes builder-cycle-5{0%{visibility:visible;pointer-events:auto}20.000000000%{visibility:hidden;pointer-events:none}100%{visibility:hidden;pointer-events:none}}
@keyframes builder-cycle-6{0%{visibility:visible;pointer-events:auto}16.666666667%{visibility:hidden;pointer-events:none}100%{visibility:hidden;pointer-events:none}}
@keyframes builder-cycle-7{0%{visibility:visible;pointer-events:auto}14.285714286%{visibility:hidden;pointer-events:none}100%{visibility:hidden;pointer-events:none}}
@keyframes builder-cycle-8{0%{visibility:visible;pointer-events:auto}12.500000000%{visibility:hidden;pointer-events:none}100%{visibility:hidden;pointer-events:none}}

'''
CSS+='\n/* V3.4: compact nonblocking announcement and live form search */\n.builder-popup-inline{max-width:1500px;margin-inline:auto;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 14px;border:1px solid var(--line);border-left:4px solid var(--gold);border-radius:10px;background:#fff;margin:8px auto;color:var(--ink)}\n.builder-popup-inline strong{font-size:14px;overflow-wrap:anywhere}.builder-popup-inline a{flex:none;font-size:13px;font-weight:700}.builder-popup-inline small{display:block;color:var(--muted)}\n.builder-public .builder-notice{scroll-margin-top:18px}.builder-search [hidden],#formulir [hidden]{display:none!important}.builder-search .outline{min-height:42px}.builder-search input{min-height:44px}#formulir{scroll-margin-top:12px}.builder-footer .staff-access{display:inline-block;font-size:12px;opacity:.82;margin-top:10px;text-decoration:underline}.builder-account{display:grid;gap:8px;border-top:1px solid var(--line);padding:14px 0}.builder-account form{margin:0}.builder-account input{min-width:0}.builder-userbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:0 0 12px}.builder-userbar form{margin:0}\n@media(max-width:520px){.builder-popup-inline{align-items:flex-start;padding:10px 12px}.builder-search input{flex-basis:100%}.builder-search select{flex:1 1 120px}.builder-search button{padding:8px 12px}}\n'
SLIDES_JS="(() => {\n  'use strict';\n  for (const root of document.querySelectorAll('.builder-carousel')) {\n    const slides = Array.from(root.querySelectorAll('.builder-slide'));\n    const dialog = root.querySelector('.builder-lightbox');\n    const photo = dialog.querySelector('img');\n    const close = dialog.querySelector('button');\n    const interval = Math.min(15000, Math.max(3000, Number(root.dataset.interval) || 5000));\n    let index = 0, timer = null, opener = null;\n    const rotating = () => slides.length > 1 && root.dataset.autoplay === '1';\n    function show() {\n      const focused = slides.find(s => s.contains(document.activeElement));\n      slides.forEach((s,i) => { s.hidden = i !== index; });\n      if (focused && focused.hidden) slides[index].querySelector('a').focus({preventScroll:true});\n    }\n    function schedule() {\n      clearTimeout(timer);\n      if (rotating() && !dialog.open && !document.hidden) {\n        timer = setTimeout(() => { index = (index + 1) % slides.length; show(); schedule(); }, interval);\n      }\n    }\n    slides.forEach((slide,i) => {\n      const link = slide.querySelector('a');\n      link.addEventListener('click', e => {\n        if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || typeof dialog.showModal !== 'function') return;\n        e.preventDefault(); clearTimeout(timer);\n        opener = link; index = i;\n        photo.src = link.href; photo.alt = link.querySelector('img').alt;\n        dialog.showModal(); close.focus({preventScroll:true});\n      });\n    });\n    close.addEventListener('click', () => dialog.close());\n    dialog.addEventListener('click', e => { if (e.target === dialog) { const r = dialog.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.close(); } });\n    dialog.addEventListener('close', () => { photo.removeAttribute('src'); show(); if (opener && !opener.closest('.builder-slide').hidden) opener.focus({preventScroll:true}); schedule(); });\n    document.addEventListener('visibilitychange', schedule);\n    show(); root.dataset.ready = '1'; schedule();\n  }\n})();"
SLIDES_TAG='<script data-cfasync="false">'+SLIDES_JS+'</script>'
SLIDES_HASH=base64.b64encode(hashlib.sha256(SLIDES_JS.encode()).digest()).decode()
SEARCH_JS="(() => {\n  'use strict';\n  const form = document.querySelector('.builder-search');\n  if (!form) return;\n  const section = document.getElementById('formulir');\n  const q = form.elements.q, category = form.elements.category;\n  const cards = Array.from(section.querySelectorAll('.form-card'));\n  const empty = section.querySelector('.builder-search-empty');\n  const count = section.querySelector('.count');\n  const reset = form.querySelector('[data-reset]');\n  function apply() {\n    const term = q.value.trim().toLowerCase();\n    let n = 0;\n    for (const card of cards) {\n      const match = (!category.value || card.dataset.category === category.value) && (!term || card.dataset.search.toLowerCase().includes(term));\n      card.hidden = !match; if (match) n++;\n    }\n    count.textContent = n + ' formulir'; empty.hidden = n !== 0;\n    reset.hidden = !q.value && !category.value;\n  }\n  form.addEventListener('submit', event => {event.preventDefault(); apply();});\n  q.addEventListener('input', apply); category.addEventListener('change', apply);\n  reset.addEventListener('click', () => {q.value='';category.value='';apply();q.focus({preventScroll:true});});\n  apply();\n})();"
SEARCH_TAG='<script data-cfasync="false">'+SEARCH_JS+'</script>'
SEARCH_HASH=base64.b64encode(hashlib.sha256(SEARCH_JS.encode()).digest()).decode()

def e(v): return html.escape(str(v),quote=True)
def now():return dt.datetime.now(TZ)
def dateval(v):
    if not v:return ''
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}',v):raise ValueError('Waktu harus YYYY-MM-DDTHH:MM (WIB).')
    dt.datetime.fromisoformat(v);return v

def window(start,end):
    start,end=dateval(start),dateval(end)
    if start and end and start>=end:raise ValueError('Akhir harus sesudah awal.')
    return start,end

def available(start,end):
    t=now().strftime('%Y-%m-%dT%H:%M');return (not start or start<=t) and (not end or t<end)

def safe_url(v):
    if not v:return ''
    if v in ('#formulir','#panduan','#faq','#kontak','/'):return v
    if any(ord(c)<33 or ord(c)==127 for c in v) or '\\' in v:raise ValueError('URL tidak valid.')
    p=urlsplit(v)
    if p.scheme!='https' or not p.hostname or p.username or p.password:raise ValueError('URL harus HTTPS atau anchor portal yang tersedia.')
    return v

def normalize(data):
    if not 0<len(data)<=MAX:raise ValueError('File maksimal 1 MiB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data),formats=['PNG','JPEG','WEBP']) as im:
                if im.width*im.height>8_000_000 or max(im.size)>4096 or getattr(im,'n_frames',1)!=1:raise ValueError('Gambar statis maksimal 4096 px dan 8 MP.')
                im.load();im=ImageOps.exif_transpose(im).convert('RGBA');im.thumbnail((1200,1200),Image.Resampling.LANCZOS)
                # Opaque photos do not need an alpha channel; keep transparent logos intact.
                if im.getchannel('A').getextrema()==(255,255):im=im.convert('RGB')
                im=Image.frombytes(im.mode,im.size,im.tobytes())
                # Preserve PNG storage/MIME contract, but adapt size to the output budget.
                for limit in (1200,1000,850,700,550,400):
                    im.thumbnail((limit,limit),Image.Resampling.LANCZOS)
                    out=io.BytesIO();im.save(out,'PNG',optimize=True)
                    if out.tell()<=2*MAX:return out.getvalue()
                raise ValueError('Gambar hasil optimasi terlalu besar.')
    except (OSError,SyntaxError,Image.DecompressionBombError,Image.DecompressionBombWarning,OverflowError):raise ValueError('Gambar tidak valid.') from None

def refs(cfg):
    return {x for x in [cfg['favicon'],cfg['og_image'],*[b['image'] for b in cfg['banners']],*[f['image'] for f in cfg['forms'].values()]] if x}
def mediaurl(mid,preview=False):return BASE+'-media/'+mid+('?preview=1' if preview else '')
def dump(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'))

def render_slides(cfg,preview=False):
    rows=cfg['banners']
    auto='1' if cfg.get('slideshow_auto',True) else '0'
    interval=cfg.get('slideshow_seconds',5)
    if type(interval) is not int or interval not in (3,5,7,10,15):interval=5
    n=len(rows)
    cycle=n*interval
    articles=''.join(f'<article class="builder-slide" id="slide-{i}" style="--cycle:{cycle}s;--offset:{-((n-i+1)%n)*interval}s;--animation:builder-cycle-{n}"><a href="{e(mediaurl(b["image"],preview))}" aria-label="Buka gambar ukuran besar: {e(b["caption"] or "Banner lembaga "+str(i))}"><img src="{e(mediaurl(b["image"],preview))}" alt="{e(b["caption"] or "Banner lembaga "+str(i))}"></a>'+ (f'<p>{e(b["caption"])}</p>' if b['caption'] else '')+'</article>' for i,b in enumerate(rows,1))
    return f'<div class="builder-carousel" data-autoplay="{auto}" data-interval="{interval*1000}" aria-label="Slideshow banner"><div class="builder-slides" aria-label="Banner lembaga">{articles}</div><p class="builder-caption-hint">Klik gambar untuk memperbesar</p><dialog class="builder-lightbox" aria-label="Gambar ukuran besar"><div class="builder-lightbox-top"><button type="button" class="builder-lightbox-close" aria-label="Tutup gambar">× Tutup</button></div><img alt=""></dialog></div>'

def install(g):
    db,H=g['db'],g['Handler'];oldget,oldpost=H.do_GET,H.post;oldpage,olddash=g['page'],g['dashboard']
    def init():
        with db() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS builder_state (id INTEGER PRIMARY KEY CHECK(id=1), draft TEXT NOT NULL, published TEXT NOT NULL, rev INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS builder_media (id TEXT PRIMARY KEY, name TEXT NOT NULL, data BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS builder_backup (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, cfg TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS builder_audit (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS builder_stats (day TEXT NOT NULL, kind TEXT NOT NULL, fid INTEGER NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(day,kind,fid));''')
            c.executescript('''CREATE TABLE IF NOT EXISTS builder_operators(username TEXT PRIMARY KEY,salt TEXT NOT NULL,pw TEXT NOT NULL,active INTEGER NOT NULL CHECK(active IN (0,1))); CREATE TABLE IF NOT EXISTS builder_operator_sessions(token TEXT PRIMARY KEY,csrf TEXT NOT NULL,username TEXT NOT NULL,expires INTEGER NOT NULL);''')
            c.execute('INSERT OR IGNORE INTO builder_state VALUES(1,?,?,0)',(dump(DEFAULT),dump(DEFAULT)))
    native_session=H.session
    def session(self):
        s=native_session(self)
        if s:
            if not s['username']:return s
            with db() as c:
                if c.execute('SELECT 1 FROM admins WHERE username=?',(s['username'],)).fetchone():return s
            return None
        token=self.token()
        if not token:return None
        with db() as c:
            row=c.execute('SELECT s.* FROM builder_operator_sessions s JOIN builder_operators o ON o.username=s.username WHERE s.token=? AND s.expires>? AND o.active=1',(g['digest'](token),int(time.time()))).fetchone()
        return dict(row,role='operator') if row else None
    H.session=session
    def operator(s):return bool(s and isinstance(s,dict) and s.get('role')=='operator')
    allowed_sections={'profile','hero','style','forms','announcements','guide','nav','media','analytics'}
    allowed_actions={'profile','hero','style','formmeta','announcements','guide','nav','upload','assign_media','delete_media','publish'}
    allowed_keys=set(k for section in ('profile','hero','style','guide') for k,_ in FIELDS[section])|{'banners','slideshow_auto','slideshow_seconds','forms','announcements','faq','nav'}
    def publish_config(d,p,s):
        if not operator(s):return d
        out=dict(p)
        for k in allowed_keys:
            if k in d:out[k]=d[k]
            else:out.pop(k,None)
        return out
    def state(c):
        r=c.execute('SELECT * FROM builder_state WHERE id=1').fetchone();return json.loads(r['draft']),json.loads(r['published']),r['rev']
    def read(preview=False):
        with db() as c:d,p,r=state(c);return d if preview else p
    def audit(c,s,action):
        c.execute('INSERT INTO builder_audit(ts,actor,action) VALUES(?,?,?)',(now().isoformat(timespec='seconds'),s['username'],action));c.execute('DELETE FROM builder_audit WHERE id NOT IN (SELECT id FROM builder_audit ORDER BY id DESC LIMIT 1000)')
    def count(kind,fid=0):
        try:
            with db() as c:
                c.execute('INSERT INTO builder_stats VALUES(?,?,?,1) ON CONFLICT(day,kind,fid) DO UPDATE SET count=count+1',(now().date().isoformat(),kind,fid));c.execute('DELETE FROM builder_stats WHERE day<?',((now().date()-dt.timedelta(days=90)).isoformat(),))
        except sqlite3.Error:pass # registration must remain available if analytics fails
    def page(title,content,admin=False,user=None):
        p=oldpage(title,content,admin,user)
        return p.replace('<meta name="referrer" content="no-referrer">','<meta name="referrer" content="same-origin">').replace('</style>',CSS+'</style>',1).replace('</head>','<meta name="builder-release" content="NCITMS-BUILDER-3.4"></head>',1)
    g['page']=page
    sections=[('profile','Profil & footer'),('hero','Hero banner'),('style','Warna, font & favicon'),('forms','Thumbnail & jadwal'),('announcements','Pengumuman & popup'),('guide','FAQ & panduan'),('nav','Navigasi'),('media','Media library'),('seo','SEO & preview link'),('analytics','Statistik'),('backup','Backup & audit'),('maintenance','Maintenance'),('users','Pengguna & akses')]
    def shell(content,section='',s=None):
        links=[('/admin/','Kelola formulir & tema','legacy')]+[(BASE+'?section='+k,v,k) for k,v in sections if not operator(s) or k in allowed_sections]
        nav=''.join(f'<a href="{u}"'+(' aria-current="page"' if k==section else '')+f'>{e(v)}</a>' for u,v,k in links)
        return '<div class="builder-shell"><aside class="builder-sidebar"><strong>PORTAL BUILDER · V3.4</strong>'+nav+'</aside>'+content+'</div>'
    def dash(s,*a,**kw):
        p=olddash(s,*a,**kw)
        if operator(s):p=re.sub(r'<details><summary>Ubah password admin</summary>.*?</details>','',p,count=1,flags=re.S)
        m=re.search(r'<main\b[^>]*>.*?</main>',p,re.S)
        return p[:m.start()]+shell(m.group(),'legacy',s)+p[m.end():] if m else p
    g['dashboard']=dash
    def form(s,action,rev,body,button='Simpan draft',upload=False):
        extra = '<button class="outline" type="submit" name="publish_now" value="1">'+('Simpan dan terbitkan konten' if operator(s) else 'Simpan dan terbitkan semua perubahan')+'</button>' if action in set(FIELDS)|{'formmeta','nav','announcements','assign_media'} else ''
        return f'<form method="post" action="{BASE+ ("-upload" if upload else "")}"'+(' enctype="multipart/form-data"' if upload else '')+'>'+g['csrf'](s)+f'<input type="hidden" name="action" value="{e(action)}"><input type="hidden" name="rev" value="{rev}">{body}<button type="submit">{e(button)}</button>{extra}</form>'
    def options(items,value):
        return ''.join(f'<option value="{e(k)}"'+(' selected' if str(k)==str(value) else '')+f'>{e(label)}</option>' for k,label in items)
    def select_media(k,v,media):
        items=[('', 'Tidak digunakan')]+[(r['id'],r['name']) for r in media]
        if v and v not in {x[0] for x in items}:items.append((v,'Gambar lama tidak tersedia — pilih pengganti'))
        # Duplicate names remain distinguishable without showing database identifiers.
        counts={label:sum(n==label for _,n in items) for _,label in items}
        seen={}; named=[]
        for key,label in items:
            seen[label]=seen.get(label,0)+1
            named.append((key,label+(f' ({seen[label]})' if counts[label]>1 else '')))
        return f'<select name="{e(k)}">{options(named,v)}</select>'
    def photo(mid,media):
        if not mid:return ''
        name=next((r['name'] for r in media if r['id']==mid),None)
        return f'<img class="builder-editor-photo" src="{mediaurl(mid,True)}" alt="{e(name)}" loading="lazy"><p class="builder-help">Gambar tersimpan: {e(name)}</p>' if name is not None else '<p class="notice error">Gambar tersimpan tidak tersedia.</p>'
    def inputbox(k,label,value,kind='text',limit=300):
        if kind=='textarea':control=f'<textarea name="{e(k)}" maxlength="{limit}">{e(value)}</textarea>'
        else:control=f'<input type="{kind}" name="{e(k)}" maxlength="{limit}" value="{e(value)}">'
        return f'<label>{e(label)}{control}</label>'
    def field(k,label,v,media,theme_colors):
        if k in MEDIA:control=photo(v,media)+select_media(k,v,media)+'<p class="builder-help">Pilih gambar berdasarkan nama. <a href="'+BASE+'?section=media">Upload gambar baru</a>.</p>'
        elif k=='font':control='<select name="font">'+options(FONT_NAMES.items(),v)+'</select>'
        elif k in ('primary','accent'):
            color=v or theme_colors[k]
            control=f'<label>Mode warna<select name="{k}_mode">'+options([('theme','Ikuti tema yang dipilih'),('custom','Gunakan warna pilihan sendiri')],'custom' if v else 'theme')+f'</select></label><input type="color" aria-label="Pilih {e(label.lower())}" name="{k}_picker" value="{e(color)}"><p class="builder-help">Pilih mode warna sendiri agar warna di bawah diterapkan ke portal.</p>'
        elif k=='maintenance':control='<select name="maintenance">'+options([('0','Portal dibuka untuk umum'),('1','Tutup sementara untuk pemeliharaan')],'1' if v else '0')+'</select>'
        elif k in LONG:control=f'<textarea name="{k}" maxlength="2000">{e(v)}</textarea>'
        else:
            kind={'email':'email','phone':'tel','whatsapp':'tel','instagram':'url'}.get(k,'text')
            control=f'<input type="{kind}" name="{k}" maxlength="300" value="{e(v)}">'
        return (f'<div class="builder-field-group"><strong>{e(label)}</strong>{control}</div>' if k in ('primary','accent') else f'<label>{e(label)}{control}</label>')
    def editor(kind,rows,media):
        limit={'banners':8,'faq':20,'nav':10,'announcements':10}[kind]
        singular={'banners':'Gambar banner','faq':'Pertanyaan','nav':'Menu','announcements':'Pengumuman'}[kind]
        hints={'banners':'Pilih gambar berdasarkan nama. Atur urutan tayang, isi keterangan bila perlu. Jika nomor sama, urutan kartu menjadi penentu. Pilih Tidak digunakan untuk melepas gambar dari slideshow.', 'faq':'Isi pertanyaan dan jawaban pada kolom berbeda. Centang Hapus dari daftar ini untuk menghapus pertanyaan.', 'nav':'Pilih tujuan internal atau alamat website HTTPS. Centang Hapus dari daftar ini atau pilih Tidak digunakan untuk menghapus. Jika semua menu dikosongkan, navigasi standar kembali tampil.', 'announcements':'Isi judul dan isi. Centang Hapus dari daftar ini untuk menghapus. Tanggal kosong berarti tidak dibatasi. Pilih cara menampilkan pengumuman.'}
        out=[f'<p class="builder-help">{e(hints[kind])} Maksimal {limit}.</p><input type="hidden" name="editor" value="visual"><div class="builder-editor-list">']
        for i in range(limit):
            v=rows[i] if i<len(rows) else {}; prefix=f'{kind}_{i}_'; label=f'{singular} {i+1}'
            if kind=='banners':
                content=photo(v.get('image',''),media)+f'<label>Pilih gambar{select_media(prefix+"image",v.get("image",""),media)}</label>'+inputbox(prefix+'caption','Keterangan gambar (opsional)',v.get('caption',''),limit=300)
                content+=f'<label>Urutan tayang<select name="{prefix}order">{options([(n,str(n)) for n in range(1,limit+1)],i+1)}</select></label>'
            elif kind=='faq':content=inputbox(prefix+'q','Pertanyaan',v.get('q',''),limit=1000)+inputbox(prefix+'a','Jawaban',v.get('a',''),'textarea',1000)
            elif kind=='nav':
                url=v.get('url','');dest=url if url in ANCHORS else ('external' if url else '')
                content=inputbox(prefix+'label','Nama menu',v.get('label',''),limit=1000)+f'<label>Tujuan menu<select name="{prefix}dest">{options([("","Tidak digunakan"),*ANCHORS.items(),("external","Website lain (HTTPS)")],dest)}</select></label>'+inputbox(prefix+'url','Alamat website (hanya jika memilih Website lain)',url if dest=='external' else '',kind='text',limit=1000)
            else:
                content=inputbox(prefix+'title','Judul pengumuman',v.get('title',''),limit=1000)+inputbox(prefix+'text','Isi pengumuman',v.get('text',''),'textarea',1000)+ '<div class="builder-editor-grid">'+inputbox(prefix+'start','Mulai (WIB, opsional)',v.get('start',''),'datetime-local')+inputbox(prefix+'end','Berakhir (WIB, opsional)',v.get('end',''),'datetime-local')+'</div>'+f'<label>Cara tampil<select name="{prefix}popup">{options([("0","Pengumuman biasa"),("1","Pengumuman dan popup")],v.get("popup","0"))}</select></label>'
            if v:
                removal='Lepas dari slideshow (file tetap tersimpan)' if kind=='banners' else 'Hapus dari daftar ini'
                content+=f'<label class="check"><input type="checkbox" name="{prefix}remove" value="1">{removal}</label>'
                out.append(f'<fieldset class="builder-editor-row"><legend>{label}</legend>{content}</fieldset>')
            else:out.append(f'<details class="builder-editor-row"><summary>+ {label}</summary>{content}</details>')
        return ''.join(out)+'</div>'
    def admin(s,section='profile',message=''):
        if section not in dict(sections):section='profile'
        if operator(s) and section not in allowed_sections:raise PermissionError('Akses dibatasi.')
        with db() as c:
            d,p,rev=state(c);media=c.execute('SELECT id,name FROM builder_media ORDER BY rowid DESC').fetchall();forms=c.execute('SELECT * FROM forms ORDER BY position,id').fetchall();backups=c.execute('SELECT id,ts,cfg FROM builder_backup ORDER BY id DESC').fetchall();logs=c.execute('SELECT ts,actor,action FROM builder_audit ORDER BY id DESC LIMIT 60').fetchall();stats=c.execute('SELECT * FROM builder_stats ORDER BY day DESC LIMIT 300').fetchall()
        toolbar='<div class="builder-toolbar"><span class="status">'+('Ada perubahan yang belum terbit' if d!=p else 'Semua perubahan sudah terbit')+'</span><a class="button outline" target="_blank" rel="noopener" href="'+BASE+'-preview">Pratinjau draft ↗</a>'+form(s,'publish',rev,'','Publikasikan draft tersimpan')+'</div>'
        body=''
        if section=='users':
            body=users_panel(s,rev)
        elif section in FIELDS:
            with db() as c: theme=c.execute('SELECT theme FROM appearance_v31 WHERE id=1').fetchone()
            from ncitms_appearance import THEMES
            palette=THEMES.get(theme[0] if theme else 'emerald',THEMES['emerald'])
            body=''.join(field(k,l,d[k],media,{'primary':palette[3],'accent':palette[4]}) for k,l in FIELDS[section])
            if section=='style':body='<input type="hidden" name="editor" value="visual">'+body
            if section=='profile':body+='<p class="builder-help">Kontak yang kosong tidak akan ditampilkan. Nomor WhatsApp boleh diawali 08 atau +62.</p>'
            if section=='hero':
                body+=editor('banners',d['banners'],media)
                body+='<label>Slideshow otomatis<select name="slideshow_auto">'+''.join(f'<option value="{v}"'+(' selected' if (v=='1')==d.get('slideshow_auto',True) else '')+f'>{label}</option>' for v,label in [('1','Aktif'),('0','Nonaktif')])+'</select></label>'
                body+='<label>Durasi per gambar<select name="slideshow_seconds">'+''.join(f'<option value="{v}"'+(' selected' if v==d.get('slideshow_seconds',5) else '')+f'>{v} detik</option>' for v in (3,5,7,10,15))+'</select></label><p>Autoplay membutuhkan minimal dua gambar terpublikasi. Klik gambar untuk membuka ukuran besar; slideshow berhenti selama gambar terbuka. Jika autoplay dinonaktifkan, hanya banner pertama ditampilkan.</p>' 
            if section=='guide':body+=editor('faq',d['faq'],media)
            if section=='maintenance':body+='<p class="muted">Maintenance memblokir portal dan redirect formulir, bukan link Nextcloud yang sudah tersebar. Admin tetap dapat masuk.</p>'
            body=form(s,section,rev,body)
        elif section=='nav':body=form(s,section,rev,editor('nav',d['nav'] or [{'label':label,'url':url} for url,label in zip(list(ANCHORS)[:4],('Formulir','Panduan','FAQ','Kontak'))],media))
        elif section=='announcements':body=form(s,section,rev,editor('announcements',d['announcements'],media))
        elif section=='forms':
            for r in forms:
                v=d['forms'].get(str(r['id']),{});b=f'<input type="hidden" name="id" value="{r["id"]}"><h3>{e(r["title"])}</h3><label>Kategori<input name="category" maxlength="80" value="{e(v.get("category",""))}"></label><label>Thumbnail{select_media("image",v.get("image",""),media)}</label>'
                for k,l in [('start','Buka WIB'),('end','Tutup WIB')]:b+=f'<label>{l}<input type="datetime-local" name="{k}" value="{e(v.get(k,""))}"></label>'
                b+='<p class="builder-help">Tanggal kosong = tanpa batas waktu pada sisi tersebut. Status jadwal saat ini: '+('Dibuka' if available(v.get('start',''),v.get('end','')) else 'Ditutup')+'.</p>'+photo(v.get('image',''),media)
                body+=form(s,'formmeta',rev,b)+'<hr>'
            body=body or '<p>Belum ada formulir.</p>'
        elif section=='media':
            body=form(s,'upload',rev,'<label>Nama gambar<input placeholder="Contoh: Pelatihan mekanik" name="name" maxlength="100" required></label><label>PNG/JPEG/WebP statis ≤ 1 MiB (otomatis dioptimasi)<input name="image" type="file" accept="image/png,image/jpeg,image/webp" required></label>','Upload',True)+'<p>Setelah upload, pilih penempatan di bawah. File baru belum tampil sebelum ditetapkan dan dipublikasikan. Media yang digunakan draft, publikasi atau backup tidak dapat dihapus.</p><div class="builder-media">'
            if not media:body+='<p>Belum ada media tersimpan. Pilih file, isi nama, lalu klik Upload.</p>'
            targets='<option value="banner">Tambahkan ke slideshow banner</option><option value="favicon">Favicon browser</option><option value="og_image">Gambar preview link</option>'+''.join(f'<option value="form:{r["id"]}">Thumbnail: {e(r["title"])}</option>' for r in forms)
            if operator(s):targets=targets.replace('<option value="og_image">Gambar preview link</option>','')
            for r in media:
                mid=r['id'];status='Draft & publik' if mid in refs(p) and mid in refs(d) else ('Publik' if mid in refs(p) else ('Draft' if mid in refs(d) else 'Belum digunakan'))
                assign=f'<input type="hidden" name="id" value="{mid}"><label>Penempatan<select name="target">{targets}</select></label><label>Keterangan banner (opsional)<input name="caption" maxlength="300"></label>'
                uses=[]
                for name,cfg in [('Draft',d),('Publik',p)]:
                    roles=[]
                    if any(b['image']==mid for b in cfg['banners']):roles.append('Banner')
                    if cfg['favicon']==mid:roles.append('Favicon')
                    if cfg['og_image']==mid:roles.append('Preview tautan')
                    roles.extend('Thumbnail '+fr['title'] for fr in forms if cfg['forms'].get(str(fr['id']),{}).get('image')==mid)
                    if roles:uses.append(name+': '+', '.join(roles))
                in_backup=any(mid in refs(json.loads(b['cfg'])) for b in backups)
                if in_backup:uses.append('Dirujuk snapshot')
                used=bool(uses)
                deletion='<p class="builder-help">Tidak dapat dihapus selama masih digunakan.</p>' if used else form(s,'delete_media',rev,f'<input type="hidden" name="id" value="{mid}"><label class="check"><input type="checkbox" name="confirm_delete" value="1" required>Hapus gambar ini secara permanen</label>','Hapus gambar')
                body+=f'<div class="panel"><img src="{mediaurl(mid,True)}" alt="{e(r["name"])}"><p><strong>{e(r["name"])}</strong> · {status}</p><p class="builder-help">{e(" · ".join(uses))}</p>'+form(s,'assign_media',rev,assign,'Terapkan ke draft')+deletion+'</div>' 
            body+='</div>'
        elif section=='backup':
            body=form(s,'backup',rev,'','Snapshot draft sekarang')+'<p>Snapshot berisi konfigurasi builder dan referensi media, bukan akun, Forms, atau database Nextcloud. Restore menjadi draft dahulu.</p>'
            for r in backups:body+=form(s,'restore',rev,f'<input type="hidden" name="id" value="{r["id"]}"><p>Snapshot · {e(r["ts"].replace("T"," "))}</p>','Pulihkan ke draft')
            body+='<h3>Audit perubahan builder</h3><div class="builder-table"><table><tr><th>Waktu</th><th>Admin</th><th>Aksi</th></tr>'+''.join(f'<tr><td>{e(r["ts"])}</td><td>{e(r["actor"])}</td><td>{e(" + ".join(AUDIT_NAMES.get(a,a) for a in r["action"].split(" + ")))}</td></tr>' for r in logs)+'</table></div>'
        elif section=='analytics':
            names={r['id']:r['title'] for r in forms};peak=max([r['count'] for r in stats]+[1]);body='<p>Pageview dan klik redirect portal; bukan jumlah peserta terdaftar atau pengunjung unik. Data agregat WIB, tanpa IP/cookie analytics, retensi 90 hari (pembersihan saat ada trafik).</p><div class="builder-table"><table><tr><th>Tanggal</th><th>Jenis</th><th>Jumlah</th></tr>'+''.join(f'<tr><td>{e(r["day"])}</td><td>{e("Pageview" if r["kind"]=="view" else names.get(r["fid"],"Formulir yang sudah dihapus"))}</td><td>{r["count"]} <span class="builder-bar" style="width:{round(80*r["count"]/peak)}px"></span></td></tr>' for r in stats)+'</table></div>'
        msg=f'<p role="status" class="notice">{e(message)}</p>' if message else ''
        if operator(s):toolbar=toolbar.replace('Publikasikan draft tersimpan','Publikasikan konten yang diizinkan')
        userbar=f'<div class="builder-userbar"><span class="status">{e(s["username"])} · {"Operator Portal" if operator(s) else "Super Admin"}</span><form method="post" action="/admin/logout">{g["csrf"](s)}<button class="outline">Keluar</button></form></div>'
        return page('Portal Builder',shell(f'<main>{userbar}<div class="admin-head"><h1>Portal Builder</h1></div>{toolbar}<p class="muted">Publikasi di atas hanya untuk draft tersimpan. Untuk isian baru, gunakan tombol simpan di bagian bawah. Pratinjau memperlihatkan draft yang sudah disimpan.</p>{msg}<section class="panel builder-panel"><h2>{e(dict(sections)[section])}</h2>{body}</section></main>',section,s),True)
    def public(cfg,preview=False,query=None):
        query=query or {};q=query.get('q',[''])[0][:120];cat=query.get('category',[''])[0][:80]
        with db() as c:rows=c.execute('SELECT * FROM forms WHERE active=1 ORDER BY position,id').fetchall()
        cats=sorted({v['category'] for r in rows if (v:=cfg['forms'].get(str(r['id']))) and v['category']})
        cards=[];matched=0
        for r in rows:
            v=cfg['forms'].get(str(r['id']),{});category=v.get('category','')
            searchable=r['title']+' '+r['description']+' '+category
            match=(not cat or cat==category) and (not q or q.casefold() in searchable.casefold())
            matched+=int(match)
            opened=available(v.get('start',''),v.get('end',''));img=v.get('image','');start=v.get('start','');end=v.get('end','')
            image=f'<img class="builder-thumb" loading="lazy" src="{mediaurl(img,preview)}" alt="">' if img else ''
            schedule=' · '.join([('Buka '+start.replace('T',' ')+' WIB') if start else '',('Tutup '+end.replace('T',' ')+' WIB') if end else '']).strip(' ·')
            href=r['url'] if preview else BASE+'-go?'+urlencode({'id':r['id']})
            button=f'<a class="button" href="{e(href)}" rel="noreferrer">Buka formulir →</a>' if opened else '<span class="status off">Pendaftaran belum/sudah ditutup</span>'
            cards.append(f'<article class="form-card" data-category="{e(category)}" data-search="{e(searchable)}"'+('' if match else ' hidden')+f'>{image}<div class="card-top"><span class="status">{e(category or "Pendaftaran")}</span><span class="status {"" if opened else "off"}">{"Dibuka" if opened else "Ditutup"}</span></div><h3>{e(r["title"])}</h3><p>{e(r["description"])}</p><small>{e(schedule)}</small>{button}</article>')
        banners=''
        if cfg['banners']:
            banners=render_slides(cfg,preview)
        else:banners='<aside class="hero-note"><div class="accent"></div><h2>Pendaftaran lebih mudah.</h2><p>Pilih layanan dan lengkapi data sesuai petunjuk.</p></aside>'
        notices=[];popup=''
        for a in cfg['announcements']:
            if not available(a['start'],a['end']):continue
            notice_id='pengumuman-'+str(len(notices)+1)
            notices.append(f'<aside id="{notice_id}" class="builder-notice"><strong>{e(a["title"])}</strong>\n{e(a["text"])}</aside>')
            if a['popup']=='1' and not popup:popup=f'<aside class="builder-popup-inline" aria-label="Informasi penting"><div><small>Informasi penting</small><strong>{e(a["title"])}</strong></div><a href="#{notice_id}">Lihat info →</a></aside>'
        faq=''.join(f'<details class="panel"><summary>{e(a["q"])}</summary><p>{e(a["a"])}</p></details>' for a in cfg['faq'])
        opts='<option value="">Semua kategori</option>'+''.join(f'<option value="{e(c)}"'+(' selected' if c==cat else '')+f'>{e(c)}</option>' for c in cats)
        action=BASE+'-preview' if preview else '/'
        search=f'<form class="builder-search" method="get" action="{action}#formulir"><input name="q" value="{e(q)}" maxlength="120" placeholder="Cari formulir" aria-label="Cari formulir"><select name="category" aria-label="Kategori">{opts}</select><button>Cari</button><button type="button" class="outline" data-reset hidden>Reset</button></form>'
        maint=cfg['maintenance']
        if maint:content=f'<main class="wrap"><section class="panel"><h1>Pemeliharaan portal</h1><p>{e(cfg["maintenance_text"])}</p></section></main>'
        else:content=f'{popup}<section class="hero"><div class="wrap hero-inner builder-hero"><div><div class="eyebrow">{e(cfg["name"])}</div><h1>{e(cfg["headline"])}</h1><p>{e(cfg["intro"])}</p><a class="button gold" href="#formulir">{e(cfg["cta"])}</a></div>{banners}</div></section><main class="wrap builder-public">{"".join(notices)}<section id="formulir"><div class="section-head"><div><h2>Layanan pendaftaran</h2><p>Pilih formulir sesuai kebutuhan Anda.</p></div><span class="count" role="status" aria-live="polite">{matched} formulir</span></div>{search}<div class="cards">{"".join(cards)}<p class="builder-search-empty" {"hidden" if matched else ""}>Belum ada formulir yang sesuai.</p></div></section><section id="panduan"><h2>Panduan pendaftaran</h2><div class="steps"><div class="step"><b>1</b>Pilih formulir</div><div class="step"><b>2</b>Lengkapi data</div><div class="step"><b>3</b>Kirim pendaftaran</div></div><p style="white-space:pre-wrap">{e(cfg["guide"])}</p></section><section id="faq"><h2>Pertanyaan umum</h2>{faq or "<p>Belum ada FAQ.</p>"}</section></main>'
        if not maint and any(cfg[k] for k in ('address','phone','email','hours')):
            contact=''.join(f'<div><strong>{label}</strong><p>{e(cfg[k])}</p></div>' for k,label in [('address','Alamat'),('phone','Telepon'),('email','Email'),('hours','Jam operasional')] if cfg[k])
            content=content.replace('<section id="formulir">','<section class="panel builder-contact" aria-label="Kontak lembaga"><h2>Kontak lembaga</h2><div class="builder-contact-grid">'+contact+'</div></section><section id="formulir">',1)
        if preview:content='<div class="builder-preview">PRATINJAU DRAFT · hanya admin · <a href="'+BASE+'">Kembali ke builder</a></div>'+content
        p=page(cfg['seo_title'] or 'Pusat pendaftaran',content)
        # Preserve existing V3.1 logo markup; customize brand text only.
        p=p.replace('<strong>LPK EKA MULYA</strong><small>Registration Center</small>',f'<strong>{e(cfg["name"])}</strong><small>{e(cfg["tagline"])}</small>',1)
        p=re.sub(r'<a\b[^>]*href="/admin/"[^>]*>Admin Login</a>','',p,count=1)
        nav=cfg['nav'] or [{'label':'Formulir','url':'#formulir'},{'label':'Panduan','url':'#panduan'},{'label':'FAQ','url':'#faq'},{'label':'Kontak','url':'#kontak'}]
        p=p.replace('<nav class="wrap nav">','<nav class="wrap nav builder-nav">',1).replace('</nav>','<div class="builder-links">'+''.join(f'<a href="{e(x["url"])}" rel="noopener noreferrer">{e(x["label"])}</a>' for x in nav)+'</div></nav>',1)
        wa='https://wa.me/'+cfg['whatsapp'] if cfg['whatsapp'] else ''
        footer=f'<footer class="builder-footer" id="kontak"><div class="wrap"><strong>{e(cfg["name"])}</strong><p>{e(cfg["profile"])}</p><p>{e(cfg["address"])}</p><p>{e(cfg["hours"])}</p><p>{e(cfg["phone"])}</p><p>{e(cfg["email"])}</p>'+(f'<a href="{e(cfg["instagram"])}" rel="noopener noreferrer">Instagram</a> · ' if cfg['instagram'] else '')+(f'<a href="{wa}" rel="noopener noreferrer">WhatsApp</a>' if wa else '')+f'<p>{e(cfg["footer"])}</p><a class="staff-access" href="/admin/">Akses petugas</a></div></footer>'
        p=re.sub(r'<footer\b[^>]*>.*?</footer>',lambda _:footer,p,count=1,flags=re.S)
        if wa:p=p.replace('</body>',f'<a class="builder-wa" href="{wa}" rel="noopener noreferrer">WhatsApp</a></body>')
        title=cfg['seo_title'] or cfg['name']+' · Pusat Pendaftaran';desc=cfg['seo_desc'] or cfg['intro'];host='https://'+g['HOST']
        p=re.sub(r'<title>.*?</title>',lambda _:f'<title>{e(title)}</title>',p,count=1,flags=re.S)
        meta=f'<meta name="description" content="{e(desc)}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{host}/">'
        if preview:meta+='<meta name="robots" content="noindex,nofollow">'
        else:meta+=f'<link rel="canonical" href="{host}/">'
        if cfg['og_image'] and not preview:meta+=f'<meta property="og:image" content="{host}{mediaurl(cfg["og_image"])}">'
        if cfg['favicon']:meta+=f'<link rel="icon" type="image/png" href="{mediaurl(cfg["favicon"],preview)}">'
        style='body{font-family:'+FONTS[cfg['font']]+'}'
        if cfg['primary']:
            color=cfg['primary'];style+=':root{--green:'+color+'} .button:not(.gold):not(.outline):not(.danger){color:'+contrast(color)+'}'
        if cfg['accent']:
            color=cfg['accent'];style+=':root{--gold:'+color+'} .gold,.logo{color:'+contrast(color)+'}'
        p=p.replace('</style>',style+'</style>',1).replace('</head>',meta+'</head>',1)
        if not cfg['maintenance']:
            p=p.replace('</body>',SEARCH_TAG+'</body>',1)
            if cfg['banners']:p=p.replace('</body>',SLIDES_TAG+'</body>',1)
        return p
    def contrast(color):
        def linear(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
        lum=sum(a*linear(int(color[i:i+2],16)/255) for a,i in [(0.2126,1),(0.7152,3),(0.0722,5)])
        return '#111111' if lum>.179 else '#ffffff'
    def auth(self):
        s=self.session();return s if s and s['username'] else None
    def users_panel(s,rev):
        with db() as c:
            owners=c.execute('SELECT username FROM admins ORDER BY username').fetchall();ops=c.execute('SELECT username,active FROM builder_operators ORDER BY username').fetchall()
        body='<p>Super Admin mengelola akun dan pengaturan sistem. Operator Portal mengelola konten, formulir, tema dan statistik saja.</p>'
        body+='<h3>Tambah operator baru</h3>'+form(s,'user_create',rev,'<label>Username<input name="username" required minlength="3" maxlength="40" autocomplete="off"></label><label>Password awal (minimal 14 karakter)<input type="password" name="password" required minlength="14" maxlength="256" autocomplete="new-password"></label><label>Ulangi password<input type="password" name="repeat" required minlength="14" maxlength="256" autocomplete="new-password"></label>','Buat akun operator')
        body+='<h3>Daftar pengguna</h3>'+''.join(f'<p><strong>{e(r["username"])}</strong> · Super Admin (akun utama)</p>' for r in owners)
        for r in ops:
            u=e(r['username']); hidden=f'<input type="hidden" name="username" value="{u}">'
            body+=f'<div class="builder-account"><strong>{u} · Operator Portal · {"Aktif" if r["active"] else "Nonaktif"}</strong>'+form(s,'user_toggle',rev,hidden+f'<input type="hidden" name="active" value="{0 if r["active"] else 1}">','Nonaktifkan akun' if r['active'] else 'Aktifkan akun')+'<details><summary>Reset password</summary>'+form(s,'user_reset',rev,hidden+'<label>Password baru<input type="password" name="password" required minlength="14" maxlength="256" autocomplete="new-password"></label><label>Ulangi password<input type="password" name="repeat" required minlength="14" maxlength="256" autocomplete="new-password"></label>','Reset password')+'</details></div>'
        return body
    def login(self):
        if (self.headers.get('Origin') not in (None,'https://'+g['HOST']) and not (self.headers.get('Origin')=='null' and self.headers.get('Sec-Fetch-Site')=='same-origin')) or self.headers.get('Sec-Fetch-Site') in ('cross-site','same-site'):return self.send('Origin tidak diizinkan.',403)
        try:f=parse(self,False)
        except (ValueError,UnicodeError):return self.send('Permintaan tidak valid.',400)
        s=self.session()
        if not s or not hmac.compare_digest(f.get('csrf','').encode(),s['csrf'].encode()):return self.send('Sesi atau token tidak valid.',403)
        if s['username']:return self.redirect('/admin/')
        ts=int(time.time())
        with db() as c:
            c.execute('BEGIN IMMEDIATE');c.execute('DELETE FROM attempts WHERE ts<=?',(ts-600,))
            if c.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]>=8:return self.send(g['login_page'](s,'Terlalu banyak percobaan. Coba lagi setelah 10 menit.'),429)
            c.execute('INSERT INTO attempts VALUES(?)',(ts,));a=c.execute('SELECT * FROM admins WHERE username=?',(f.get('username',''),)).fetchone();is_op=False
            if not a:a=c.execute('SELECT * FROM builder_operators WHERE username=? AND active=1',(f.get('username',''),)).fetchone();is_op=True
        pw=f.get('password','');valid=False
        if len(pw)<=256:
            computed=g['password_hash'](pw,a['salt'] if a else '00'*24);valid=bool(a and hmac.compare_digest(computed,a['pw']))
        if not valid:return self.send(g['login_page'](s,'Username atau password salah.'),401)
        self.drop(s)
        with db() as c:
            c.execute('DELETE FROM attempts')
            if is_op:
                # Recheck the account after hashing to prevent issuing a session for a changed password.
                c.execute('BEGIN IMMEDIATE') if not c.in_transaction else None
                if not c.execute('SELECT 1 FROM builder_operators WHERE username=? AND active=1 AND pw=?',(a['username'],a['pw'])).fetchone():return self.redirect('/admin/',self.expired_cookie())
                token=secrets.token_urlsafe(32);c.execute('DELETE FROM builder_operator_sessions WHERE expires<=?',(ts,));c.execute('INSERT INTO builder_operator_sessions VALUES(?,?,?,?)',(g['digest'](token),secrets.token_urlsafe(32),a['username'],ts+8*3600))
        if is_op:cookie=f'{g["COOKIE"]}={token}; Path=/admin/; Secure; HttpOnly; SameSite=Strict; Max-Age=28800'
        else:_,cookie=self.issue(a['username'])
        return self.redirect('/admin/',cookie)
    def send_public(self,body,status=200):
        # Permit only the exact static carousel script, only on pages that contain it.
        hashes=[digest for tag,digest in ((SLIDES_TAG,SLIDES_HASH),(SEARCH_TAG,SEARCH_HASH)) if tag in body]
        if not hashes:return self.send(body,status)
        original=self.send_header
        def header(key,value):
            if key.lower()=='content-security-policy':value+='; script-src '+ ' '.join("'sha256-"+x+"'" for x in hashes)
            return original(key,value)
        self.send_header=header
        try:return self.send(body,status)
        finally:self.send_header=original
    def get(self):
        path=urlsplit(self.path).path;query=parse_qs(urlsplit(self.path).query)
        try:
            if path in ('/','/index.html'):
                cfg=read();count('view');return send_public(self,public(cfg,query=query),503 if cfg['maintenance'] else 200)
            if path==BASE+'-go':
                cfg=read();rid=int(query.get('id',['0'])[0]);v=cfg['forms'].get(str(rid),{})
                if cfg['maintenance'] or not available(v.get('start',''),v.get('end','')):return self.send('Pendaftaran belum tersedia.',503 if cfg['maintenance'] else 403)
                with db() as c:r=c.execute('SELECT url FROM forms WHERE id=? AND active=1',(rid,)).fetchone()
                if not r:return self.send('Formulir tidak ditemukan.',404)
                url=g['canonical'](r['url']);count('click',rid);return self.redirect(url)
            if path.startswith(BASE+'-media/'):
                mid=path.rsplit('/',1)[-1];preview=query.get('preview')==['1']
                if not re.fullmatch(r'[0-9a-f]{24}',mid):return self.send('Tidak ditemukan',404)
                if preview:
                    if not auth(self):return self.send('Tidak ditemukan',404)
                elif mid not in refs(read()):return self.send('Tidak ditemukan',404)
                with db() as c:r=c.execute('SELECT data FROM builder_media WHERE id=?',(mid,)).fetchone()
                if not r:return self.send('Tidak ditemukan',404)
                data=r['data'];self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cross-Origin-Resource-Policy','same-origin');self.end_headers();self.wfile.write(data);return
            if path in (BASE,BASE+'-preview'):
                s=auth(self)
                if not s:return self.redirect('/admin/')
                if path==BASE+'-preview':return send_public(self,public(publish_config(read(True),read(),s),True,query))
                if operator(s) and query.get('section',['profile'])[0] not in allowed_sections:return self.send('Akses dibatasi.',403)
                return self.send(admin(s,query.get('section',['profile'])[0], {'1':'Draft tersimpan. Gunakan Pratinjau atau Publikasikan draft tersimpan.','published':'Perubahan telah dipublikasikan. Buka portal untuk memeriksa.','uploaded':'Media tersimpan. Pilih penempatan gambar di bawah, lalu publikasikan draft.'}.get(query.get('ok',[''])[0],'')))
            if path=='/admin/' and query.get('appearance')==['saved'] and (s:=auth(self)):return self.send(dash(s,'Pengaturan tampilan berhasil disimpan.'))
            return oldget(self)
        except (BrokenPipeError,ConnectionResetError):return
        except ValueError:return self.send('Permintaan tidak valid.',400)
        except Exception as exc:
            print('Builder GET: '+type(exc).__name__,flush=True);return self.send('Kesalahan internal',500)
    def parse(self,upload):
        if self.headers.get('Transfer-Encoding'):raise ValueError('Transfer encoding tidak didukung.')
        n=int(self.headers.get('Content-Length','0'));ct=self.headers.get('Content-Type','');kind=ct.split(';',1)[0].strip().lower()
        if not 0<n<=(MAX+16384 if upload else 16384):raise ValueError('Ukuran permintaan tidak valid.')
        if kind!=('multipart/form-data' if upload else 'application/x-www-form-urlencoded'):raise ValueError('Format permintaan tidak valid.')
        raw=self.rfile.read(n)
        if len(raw)!=n:raise ValueError('Permintaan tidak lengkap.')
        if not upload:
            vals=parse_qs(raw.decode('utf-8'),keep_blank_values=True,max_num_fields=100)
            if any(len(v)!=1 for v in vals.values()):raise ValueError('Field ganda.')
            return {k:v[0] for k,v in vals.items()}
        msg=BytesParser(policy=policy.default).parsebytes(('Content-Type: '+ct+'\r\nMIME-Version: 1.0\r\n\r\n').encode('ascii')+raw)
        if not msg.is_multipart() or msg.defects:raise ValueError('Upload tidak valid.')
        vals={}
        for part in msg.iter_parts():
            k=part.get_param('name',header='content-disposition');v=part.get_payload(decode=True)
            if k not in ('csrf','action','rev','name','image') or k in vals or part.is_multipart() or part.defects or part.get_content_disposition()!='form-data' or v is None:raise ValueError('Upload tidak valid.')
            vals[k]=v if k=='image' else v.decode('utf-8')
        return vals
    def split(v,keys,limit):
        if len(v)>7000:raise ValueError('Daftar terlalu panjang.')
        out=[]
        for row in v.splitlines():
            if not row.strip():continue
            parts=[x.strip() for x in row.split('|')]
            if len(parts)!=len(keys) or len(out)>=limit or any(len(x)>1000 for x in parts):raise ValueError('Format daftar atau jumlah baris tidak valid.')
            out.append(dict(zip(keys,parts)))
        return out
    def visual_rows(f,kind,keys,limit):
        if f.get('editor')!='visual':return split(f.get(kind,''),keys,limit)
        if not any(k.startswith(kind+'_') for k in f):raise ValueError('Isian editor tidak lengkap. Muat ulang halaman.')
        rows=[]; orders=[]
        for i in range(limit):
            prefix=f'{kind}_{i}_'; val=lambda k:f.get(prefix+k,'').strip()
            if val('remove')=='1':continue
            if kind=='banners':
                if not val('image'):continue
                row={'image':val('image'),'caption':val('caption')}
                if len(row['caption'])>300:raise ValueError('Keterangan banner maksimal 300 karakter.')
                if val('order') not in tuple(str(n) for n in range(1,limit+1)):raise ValueError('Urutan banner tidak valid.')
                orders.append(int(val('order')))
            elif kind=='nav':
                dest=val('dest')
                if not dest and not val('label') and not val('url'):continue
                if not dest:continue # selecting Tidak digunakan removes the slot
                if dest not in ANCHORS and dest!='external':raise ValueError('Tujuan menu tidak valid.')
                row={'label':val('label'),'url':val('url') if dest=='external' else dest}
            else:
                row={k:val(k) for k in keys}
                essential=('q','a') if kind=='faq' else ('title','text','start','end')
                if not any(row[k] for k in essential):continue
            if any(len(v)>1000 for v in row.values()):raise ValueError('Isi terlalu panjang (maksimal 1000 karakter per kolom).')
            rows.append(row)
        if kind=='banners':rows=[r for _,r in sorted(zip(orders,rows),key=lambda pair:pair[0])]
        return rows
    def snapshot(c,cfg):
        c.execute('INSERT INTO builder_backup(ts,cfg) VALUES(?,?)',(now().isoformat(timespec='seconds'),dump(cfg)));c.execute('DELETE FROM builder_backup WHERE id NOT IN (SELECT id FROM builder_backup ORDER BY id DESC LIMIT 20)')
    def post(self):
        path=urlsplit(self.path).path
        if path=='/admin/login':return login(self)
        if path not in (BASE,BASE+'-upload'):
            s=auth(self)
            if operator(s):
                if path=='/admin/logout':
                    if (self.headers.get('Origin') not in (None,'https://'+g['HOST']) and not (self.headers.get('Origin')=='null' and self.headers.get('Sec-Fetch-Site')=='same-origin')) or self.headers.get('Sec-Fetch-Site') in ('cross-site','same-site'):return self.send('Origin tidak diizinkan.',403)
                    try:f=parse(self,False)
                    except (ValueError,UnicodeError):return self.send('Permintaan tidak valid.',400)
                    if not hmac.compare_digest(f.get('csrf','').encode(),s['csrf'].encode()):return self.send('Token CSRF tidak valid.',403)
                    with db() as c:c.execute('DELETE FROM builder_operator_sessions WHERE token=?',(s['token'],))
                    return self.redirect('/admin/',self.expired_cookie())
                if path not in ('/admin/save','/admin/toggle','/admin/delete','/admin/appearance'):return self.send('Akses dibatasi.',403)
                if (self.headers.get('Origin') not in (None,'https://'+g['HOST']) and not (self.headers.get('Origin')=='null' and self.headers.get('Sec-Fetch-Site')=='same-origin')) or self.headers.get('Sec-Fetch-Site') in ('cross-site','same-site'):return self.send('Origin tidak diizinkan.',403)
            return oldpost(self)
        s=auth(self)
        if not s:
            if path.endswith('-upload'):print('Builder upload: rejected stage=auth',flush=True)
            return self.send('Silakan login.',403)
        origin=self.headers.get('Origin');site=self.headers.get('Sec-Fetch-Site')
        if site in ('cross-site','same-site') or (origin not in (None,'https://'+g['HOST']) and not (origin=='null' and site=='same-origin')):
            if path.endswith('-upload'):print('Builder upload: rejected stage=origin',flush=True)
            return self.send('Origin tidak diizinkan.',403)
        is_upload=path.endswith('-upload')
        section='media' if is_upload else 'profile'
        stage='parse'
        if is_upload:print('Builder upload: received',flush=True)
        try:
            f=parse(self,is_upload);get=lambda k:f.get(k,'').strip();action=get('action');section={'formmeta':'forms','upload':'media','delete_media':'media','assign_media':'media','publish':'profile','restore':'backup','backup':'backup','user_create':'users','user_reset':'users','user_toggle':'users'}.get(action,action)
            stage='csrf'
            if not hmac.compare_digest(get('csrf').encode(),s['csrf'].encode()):
                if is_upload:print('Builder upload: rejected stage=csrf',flush=True)
                return self.send('Token CSRF tidak valid.',403)
            stage='endpoint'
            if (path.endswith('-upload'))!=(action=='upload'):raise ValueError('Endpoint tidak sesuai.')
            if operator(s) and (action not in allowed_actions or (action=='assign_media' and get('target')=='og_image')):return self.send('Akses dibatasi.',403)
            stage='normalize'
            image=normalize(f.get('image',b'')) if action=='upload' else None
            if is_upload:print('Builder upload: normalized',flush=True)
            stage='database'
            if action in ('user_create','user_reset','user_toggle'):
                section='users';u=get('username')
                if not re.fullmatch(r'[A-Za-z0-9_.-]{3,40}',u):raise ValueError('Username harus 3–40 huruf/angka atau ._-')
                with db() as c:
                    c.execute('BEGIN IMMEDIATE')
                    if c.execute('SELECT 1 FROM admins WHERE lower(username)=lower(?)',(u,)).fetchone():raise ValueError('Akun Super Admin tidak dapat diubah di sini.')
                    row=c.execute('SELECT username FROM builder_operators WHERE lower(username)=lower(?)',(u,)).fetchone()
                    if action=='user_create' and row:raise ValueError('Username telah digunakan.')
                    if action!='user_create' and (not row or row['username']!=u):raise ValueError('Operator tidak ditemukan.')
                    if action=='user_toggle':
                        if get('active') not in ('0','1'):raise ValueError('Status tidak valid.')
                        c.execute('UPDATE builder_operators SET active=? WHERE username=?',(int(get('active')),u))
                    else:
                        pw=f.get('password','')
                        if not 14<=len(pw)<=256 or pw!=f.get('repeat',''):raise ValueError('Password minimal 14 karakter dan harus cocok.')
                        salt=secrets.token_hex(24);hashed=g['password_hash'](pw,salt)
                        if action=='user_create':c.execute('INSERT INTO builder_operators VALUES(?,?,?,1)',(u,salt,hashed))
                        else:c.execute('UPDATE builder_operators SET salt=?,pw=? WHERE username=?',(salt,hashed,u))
                    c.execute('DELETE FROM builder_operator_sessions WHERE username=?',(u,));audit(c,s,action+' '+u)
                return self.redirect(BASE+'?section=users&ok=1')
            with db() as c:
                c.execute('BEGIN IMMEDIATE');d,p,rev=state(c)
                if get('rev')!=str(rev):raise ValueError('Draft telah berubah. Muat ulang sebelum mengedit.')
                mids={r[0] for r in c.execute('SELECT id FROM builder_media')}
                def media(v,required=False):
                    if (v or required) and v not in mids:raise ValueError('Gambar yang dipilih tidak tersedia. Muat ulang halaman.')
                    return v
                if action in FIELDS:
                    for k,_ in FIELDS[action]:
                        v=get(k)
                        if action=='style' and k in ('primary','accent') and get('editor')=='visual':
                            mode=get(k+'_mode')
                            if mode not in ('theme','custom'):raise ValueError('Mode warna tidak valid.')
                            v=get(k+'_picker') if mode=='custom' else ''
                            if mode=='custom' and not v:raise ValueError('Pilih warna terlebih dahulu.')
                        if len(v)>(2000 if k in LONG else 300):raise ValueError('Teks terlalu panjang.')
                        if k in MEDIA:v=media(v)
                        if k in ('primary','accent') and v and not re.fullmatch('#[0-9a-fA-F]{6}',v):raise ValueError('Warna harus #RRGGBB.')
                        if k=='font' and v not in FONTS:raise ValueError('Font tidak valid.')
                        if k=='whatsapp' and v:
                            v=re.sub(r'[ +().-]','',v)
                            if v.startswith('0'):v='62'+v[1:]
                            if not re.fullmatch(r'62[0-9]{7,13}',v):raise ValueError('WhatsApp gunakan nomor Indonesia yang valid.')
                        if k=='instagram':v=safe_url(v)
                        if k=='maintenance':v=v=='1'
                        if k in ('name','headline','cta') and not v:raise ValueError('Nama/judul/tombol wajib diisi.')
                        d[k]=v
                    if action=='hero':
                        d['banners']=visual_rows(f,'banners',['image','caption'],8)
                        for b in d['banners']:media(b['image'],True)
                        if 'slideshow_auto' in f:
                            if get('slideshow_auto') not in ('0','1'):raise ValueError('Autoplay tidak valid.')
                            d['slideshow_auto']=get('slideshow_auto')=='1'
                        if 'slideshow_seconds' in f:
                            if get('slideshow_seconds') not in ('3','5','7','10','15'):raise ValueError('Durasi slideshow tidak valid.')
                            d['slideshow_seconds']=int(get('slideshow_seconds'))
                    if action=='guide':
                        d['faq']=visual_rows(f,'faq',['q','a'],20)
                        if any(not a['q'] or not a['a'] for a in d['faq']):raise ValueError('FAQ harus lengkap.')
                elif action=='nav':
                    d['nav']=visual_rows(f,'nav',['label','url'],10)
                    for x in d['nav']:
                        if not x['label'] or not safe_url(x['url']):raise ValueError('Menu tidak lengkap.')
                elif action=='announcements':
                    d['announcements']=visual_rows(f,'announcements',['title','text','start','end','popup'],10)
                    for a in d['announcements']:
                        if not a['title'] or not a['text'] or a['popup'] not in ('0','1'):raise ValueError('Pengumuman tidak lengkap.')
                        a['start'],a['end']=window(a['start'],a['end'])
                elif action=='formmeta':
                    rid=int(get('id'))
                    if not c.execute('SELECT 1 FROM forms WHERE id=?',(rid,)).fetchone():raise ValueError('Formulir tidak ditemukan.')
                    if len(get('category'))>80:raise ValueError('Kategori terlalu panjang.')
                    start,end=window(get('start'),get('end'));d['forms'][str(rid)]={'category':get('category'),'image':media(get('image')),'start':start,'end':end}
                    valid={str(r[0]) for r in c.execute('SELECT id FROM forms')};d['forms']={k:v for k,v in d['forms'].items() if k in valid}
                elif action=='upload':
                    name=get('name')
                    if not name or len(name)>100:raise ValueError('Nama media tidak valid.')
                    mid=hashlib.sha256(image).hexdigest()[:24]
                    if mid not in mids:
                        n,size=c.execute('SELECT COUNT(*),COALESCE(SUM(length(data)),0) FROM builder_media').fetchone()
                        if n>=100 or size+len(image)>64*MAX:raise ValueError('Batas media 100 file / 64 MiB tercapai.')
                        c.execute('INSERT INTO builder_media VALUES(?,?,?)',(mid,name,image))
                elif action=='assign_media':
                    mid=media(get('id'),True);target=get('target');caption=get('caption')
                    if len(caption)>300:raise ValueError('Keterangan banner maksimal 300 karakter.')
                    if target=='banner':
                        if len(d['banners'])>=8 and not any(b['image']==mid for b in d['banners']):raise ValueError('Slideshow maksimal 8 gambar.')
                        if not any(b['image']==mid for b in d['banners']):d['banners'].append({'image':mid,'caption':caption})
                        elif caption:
                            for b in d['banners']:
                                if b['image']==mid:b['caption']=caption
                    elif target in MEDIA:d[target]=mid
                    elif re.fullmatch(r'form:[0-9]+',target):
                        rid=target.split(':',1)[1]
                        if not c.execute('SELECT 1 FROM forms WHERE id=?',(int(rid),)).fetchone():raise ValueError('Formulir tidak ditemukan.')
                        v=d['forms'].setdefault(rid,{'category':'','image':'','start':'','end':''});v['image']=mid
                    else:raise ValueError('Penempatan media tidak valid.')
                elif action=='delete_media':
                    mid=media(get('id'),True);used=refs(d)|refs(p)
                    for r in c.execute('SELECT cfg FROM builder_backup'):used|=refs(json.loads(r[0]))
                    if mid in used:raise ValueError('Media masih digunakan oleh draft, publikasi atau snapshot.')
                    if get('confirm_delete')!='1':raise ValueError('Centang konfirmasi hapus gambar terlebih dahulu.')
                    c.execute('DELETE FROM builder_media WHERE id=?',(mid,))
                elif action=='publish':
                    candidate=publish_config(d,p,s)
                    if not refs(candidate)<=mids:raise ValueError('Media draft tidak lengkap.')
                    snapshot(c,p);p=candidate
                elif action=='backup':snapshot(c,d)
                elif action=='restore':
                    r=c.execute('SELECT cfg FROM builder_backup WHERE id=?',(int(get('id')),)).fetchone()
                    if not r:raise ValueError('Snapshot tidak ditemukan.')
                    d=json.loads(r[0]);snapshot(c,json.loads(c.execute('SELECT draft FROM builder_state WHERE id=1').fetchone()[0]))
                else:raise ValueError('Aksi tidak dikenal.')
                if get('publish_now')=='1':
                    if action not in set(FIELDS)|{'formmeta','nav','announcements','assign_media'}:raise ValueError('Aksi publikasi tidak valid.')
                    candidate=publish_config(d,p,s)
                    if not refs(candidate)<=mids:raise ValueError('Media draft tidak lengkap.')
                    snapshot(c,p);p=candidate;action+=' + publish'
                if len(dump(d).encode())>256*1024:raise ValueError('Konfigurasi terlalu besar.')
                c.execute('UPDATE builder_state SET draft=?,published=?,rev=? WHERE id=1',(dump(d),dump(p),rev+1));audit(c,s,action)
            if is_upload:print('Builder upload: committed',flush=True)
            return self.redirect(BASE+'?'+urlencode({'section':section,'ok':'published' if 'publish' in action else ('uploaded' if action=='upload' else '1')}))
        except (ValueError,UnicodeError) as exc:
            if is_upload:print('Builder upload: rejected stage='+stage+' type='+type(exc).__name__,flush=True)
            return self.send(admin(s,'media' if is_upload else section,('Upload gagal: ' if is_upload else '')+str(exc)),400)
        except Exception as exc:
            if is_upload:print('Builder upload: error stage='+stage+' type='+type(exc).__name__,flush=True)
            else:print('Builder POST: '+type(exc).__name__,flush=True)
            return self.send('Kesalahan internal; periksa journal backend.',500)
    H.do_GET=get;H.post=post
    return init
