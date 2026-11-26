#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo 'Jalankan sebagai root'; exit 1; }
[[ $(hostname -s) == registration-host ]] || { echo 'STOP: server bukan registration-host'; exit 1; }
[[ -t 0 ]] || { echo 'Jalankan dari sesi SSH interaktif agar password dapat dimasukkan dengan aman.'; exit 1; }
CONF=/etc/ncitms-portal/nginx.conf
APP=/opt/ncitms-hub
STATE=/var/lib/ncitms-hub
UNIT=/etc/systemd/system/ncitms-hub.service
NGINX=/usr/sbin/nginx
OLD=/var/www/ncitms-portal/index.html
STAMP=$(date +%Y%m%d-%H%M%S)
BACKUP=/var/backups/ncitms-portal/hub-v3-$STAMP
changed=0
created_unit=0
reload_portal(){
    local pid
    pid=$(timeout 8s systemctl show ncitms-portal.service --no-pager -p MainPID --value)
    [[ $pid =~ ^[0-9]+$ && $pid -gt 1 ]] || return 1
    kill -HUP "$pid"
}
wait_marker(){
    local url=$1 marker=$2 page
    for attempt in {1..10}; do
        if page=$(curl --noproxy '*' -fsS --max-time 3 "$url") && [[ "$page" == *"$marker"* ]]; then return 0; fi
        sleep 1
    done
    return 1
}
wait_legacy(){
    local page expected
    expected=$(cat "$OLD") || return 1
    for attempt in {1..10}; do
        if page=$(curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8095/) && [[ "$page" == "$expected" ]]; then return 0; fi
        sleep 1
    done
    return 1
}
restore(){
    local rc=$?
    if [[ $rc -eq 0 ]]; then return; fi
    set +e
    echo "[FAIL] Instalasi berhenti (exit $rc)."
    if [[ $changed == 1 ]]; then
        echo 'Mengembalikan konfigurasi Nginx portal lama...'
        if cp -a "$BACKUP/nginx.conf" "$CONF" && "$NGINX" -t -c "$CONF" && reload_portal && wait_legacy; then
            echo '[OK] Konfigurasi lama dipulihkan.'
            [[ $created_unit == 1 ]] && systemctl disable --now ncitms-hub.service
        else
            echo '[WARN] Rollback perlu diperiksa. Backend baru dibiarkan hidup untuk mengurangi risiko downtime.'
        fi
    elif [[ $created_unit == 1 ]]; then
        systemctl disable --now ncitms-hub.service
    fi
    echo "Backup (jika sudah dibuat): $BACKUP"
    echo 'File instalasi parsial dan database tidak dihapus otomatis. Jangan menjalankan ulang installer sebelum diperiksa.'
}
trap restore EXIT
for cmd in python3 curl ss systemctl runuser useradd; do command -v "$cmd" >/dev/null; done
[[ -f "$CONF" && -f "$OLD" && -x "$NGINX" ]] || { echo 'STOP: konfigurasi portal tidak sesuai'; exit 1; }
for p in "$APP" "$STATE" "$UNIT"; do [[ ! -e "$p" ]] || { echo "STOP: $p sudah ada"; exit 1; }; done
if getent passwd ncitms-hub >/dev/null || getent group ncitms-hub >/dev/null; then echo 'STOP: akun/group ncitms-hub sudah ada'; exit 1; fi
[[ -z $(ss -H -ltn 'sport = :8096') ]] || { echo 'STOP: port 8096 sudah digunakan'; exit 1; }
timeout 8s systemctl is-active --quiet ncitms-portal.service
# Konfirmasi portal lama masih memakai form yang sama.
grep -Fq 'REPLACE_WITH_PUBLIC_FORM_TOKEN' "$OLD"
# Konfigurasi harus merupakan instance portal khusus, bukan nginx global.
python3 - "$CONF" <<'PY'
import re,sys
from pathlib import Path
s=Path(sys.argv[1]).read_text()
assert len(re.findall(r'(?m)^\s*server\s*\{',s))==1, 'STOP: server block tidak unik'
assert re.search(r'\blisten\s+127\.0\.0\.1:8095(?:\s|;)',s), 'STOP: listener portal berbeda'
assert 'NCITMS HUB V3' not in s, 'STOP: patch sudah ada'
PY
"$NGINX" -t -c "$CONF"
wait_marker http://127.0.0.1:8095/ 'LPK EKA MULYA'
echo '===== BACKUP PORTAL LAMA ====='
install -d -m 0700 "$BACKUP"
cp -a "$CONF" "$BACKUP/nginx.conf"
cp -a "$OLD" "$BACKUP/index.html"
echo "Backup: $BACKUP"
echo '===== INSTALASI BACKEND ====='
useradd --system --user-group --no-create-home --shell /usr/sbin/nologin ncitms-hub
install -d -m 0755 "$APP"
install -d -m 0700 -o ncitms-hub -g ncitms-hub "$STATE"
cat > "$APP/app.py" <<'NCITMS_PY'
#!/usr/bin/env python3
import os, sys, re, html, sqlite3, secrets, hashlib, hmac, time, getpass, contextlib
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie

DB = Path(os.environ.get('NCITMS_DB', '/var/lib/ncitms-hub/hub.sqlite3'))
PORT = int(os.environ.get('NCITMS_PORT', '8096'))
HOST = 'registration.example.com'
NC = 'nextcloud.example.com'
SEED = f'https://{NC}/index.php/apps/forms/s/REPLACE_WITH_PUBLIC_FORM_TOKEN'
COOKIE = '__Secure-ncitms_session'
ITER = 600_000

@contextlib.contextmanager
def db():
    c = sqlite3.connect(DB, timeout=8)
    c.row_factory = sqlite3.Row
    try:
        with c: yield c
    finally: c.close()

def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def password_hash(p, salt): return hashlib.pbkdf2_hmac('sha256', p.encode(), bytes.fromhex(salt), ITER).hex()
def esc(s): return html.escape(str(s), quote=True)
def canonical(u):
    try:
        p = urlsplit(u.strip())
        m = re.fullmatch(r'/(?:index\.php/)?apps/forms/(?:s|embed)/([A-Za-z0-9_-]{6,128})/?', p.path)
        if p.scheme != 'https' or p.netloc.lower() not in (NC, NC+':443') or not m or p.query or p.fragment: raise ValueError
        return f'https://{NC}/index.php/apps/forms/s/{m[1]}'
    except ValueError: raise ValueError('Gunakan link publik Nextcloud Forms dari nextcloud.example.com (bukan link edit).') from None

def init():
    os.umask(0o077)
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS admins (username TEXT PRIMARY KEY, salt TEXT NOT NULL, pw TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS forms (id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,description TEXT NOT NULL,url TEXT UNIQUE NOT NULL,position INTEGER NOT NULL,active INTEGER NOT NULL CHECK(active IN (0,1)));
        CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY,csrf TEXT NOT NULL,username TEXT,expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts (ts INTEGER NOT NULL);''')
        if c.execute('SELECT 1 FROM admins LIMIT 1').fetchone(): raise SystemExit('STOP: admin sudah ada; database tidak diinisialisasi ulang.')
    username = input('Username admin portal [admin]: ').strip() or 'admin'
    if not re.fullmatch(r'[A-Za-z0-9_.-]{3,40}',username): raise SystemExit('Username tidak valid')
    p = getpass.getpass('Password admin portal baru (minimal 14 karakter): ')
    if len(p)<14 or len(p)>256 or p != getpass.getpass('Ulangi password: '): raise SystemExit('Password tidak sesuai syarat / tidak cocok')
    salt=secrets.token_hex(24)
    with db() as c:
        c.execute('INSERT INTO admins VALUES(?,?,?)',(username,salt,password_hash(p,salt)))
        c.execute('INSERT OR IGNORE INTO forms(title,description,url,position,active) VALUES(?,?,?,?,1)',('Pendaftaran Peserta Pelatihan LPK Eka Mulya','Formulir umum pendaftaran peserta pelatihan. Lengkapi data dan gunakan kontak yang aktif.',SEED,10))
    print('Database dan akun admin portal berhasil dibuat.')

CSS='''
:root{color-scheme:light;--green:#164d43;--deep:#103d38;--gold:#e7c889;--paper:#f5f7f4;--ink:#213a33;--muted:#52665d;--line:#dce6df}*{box-sizing:border-box}html{scroll-behavior:auto;-webkit-text-size-adjust:100%}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;min-width:0}a{color:var(--green)}a:focus-visible,button:focus-visible,input:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid #a46d10;outline-offset:3px}.wrap{width:100%;padding-inline:clamp(16px,4vw,90px)}header{background:var(--deep);color:#fff}.nav{display:flex;gap:16px;align-items:center;justify-content:space-between;min-height:76px}.brand{display:flex;align-items:center;gap:12px;color:white;text-decoration:none;min-width:0}.logo{width:44px;height:44px;flex:none;display:grid;place-items:center;border-radius:12px;background:var(--gold);color:var(--deep);font-weight:900}.brand strong{display:block;letter-spacing:.04em}.brand small{display:block;color:#c8ddd5;font-size:12px}.nav-actions{display:flex;gap:10px;align-items:center}.nav-link{color:#fff;font-weight:650;text-decoration:none;border:1px solid #ffffff60;padding:10px 15px;border-radius:10px;font-size:14px;white-space:nowrap}.hero{background:radial-gradient(ellipse at 95% 0%,#286c54,transparent 65%),var(--deep);color:white;border-top:1px solid #ffffff18}.hero-inner{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,.7fr);align-items:center;gap:clamp(22px,5vw,90px);padding-block:clamp(32px,5vw,85px)}.eyebrow{color:var(--gold);font-size:12px;text-transform:uppercase;letter-spacing:.15em;font-weight:800}h1{font-size:clamp(34px,4.8vw,76px);line-height:1.08;letter-spacing:-.045em;margin:14px 0 18px}h1 span{color:var(--gold)}.hero p{color:#d6e7df;max-width:760px;margin:0 0 24px}.hero-note{border:1px solid #ffffff38;background:#ffffff0b;border-radius:22px;padding:clamp(22px,3vw,38px)}.hero-note h2{margin:0 0 12px;font-size:24px}.hero-note p{margin:0}.accent{height:4px;width:46px;background:var(--gold);border-radius:5px;margin-bottom:18px}.button,button{display:inline-flex;justify-content:center;align-items:center;min-height:46px;padding:12px 18px;border:1px solid transparent;border-radius:10px;background:var(--green);color:#fff;text-decoration:none;font:inherit;font-weight:700;cursor:pointer;text-align:center}.gold{background:var(--gold);color:var(--deep)}.outline{background:#fff;color:var(--green);border-color:var(--line)}.danger{background:white;color:#a32323;border-color:#efcccc}.button:hover,button:hover{filter:brightness(.94)}main{padding-block:30px 50px}.section-head{display:flex;justify-content:space-between;align-items:end;gap:15px;margin-bottom:20px}.section-head h2{font-size:clamp(25px,3vw,38px);letter-spacing:-.03em;margin:0}.section-head p{margin:5px 0;color:var(--muted)}.count{font-size:14px;color:var(--muted);white-space:nowrap}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,285px),1fr));gap:20px}.form-card,.panel{background:white;border:1px solid var(--line);border-radius:18px;box-shadow:0 6px 22px #103d3808;min-width:0;padding:24px}.form-card{display:flex;flex-direction:column;align-items:flex-start;gap:14px}.form-card h3{font-size:22px;line-height:1.25;letter-spacing:-.025em;margin:0;overflow-wrap:anywhere}.form-card p{color:var(--muted);margin:0 0 8px;white-space:pre-wrap;overflow-wrap:anywhere}.form-card .button{margin-top:auto;width:100%}.card-top{display:flex;width:100%;justify-content:space-between;align-items:center}.glyph{display:grid;place-items:center;width:46px;height:46px;border-radius:13px;background:#e5efe9;color:var(--green);font-size:23px;font-weight:800}.status{font-size:12px;background:#e5efe9;color:#24533f;border-radius:30px;padding:5px 10px;font-weight:650}.status.off{background:#ecefed;color:#52665d}.steps,.stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-block:24px}.step,.stat{background:#fff;border:1px solid var(--line);border-radius:14px;padding:18px;display:flex;gap:12px;align-items:center}.step b{display:grid;place-items:center;width:36px;height:36px;border-radius:50%;background:#e5efe9;flex:none;color:var(--green)}.step strong,.step small{display:block}.step small{color:var(--muted)}footer{border-top:1px solid var(--line);color:var(--muted);padding-block:22px;font-size:13px}.foot{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}.admin-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.admin-head h1{font-size:clamp(30px,4vw,48px);color:var(--deep);margin:0}.stat{display:block}.stat strong{font-size:30px;color:var(--green);display:block}.stat span{font-size:13px;color:var(--muted)}.admin-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.35fr);gap:20px;align-items:start}.panel h2{font-size:23px;margin:0 0 16px}.field{display:grid;gap:6px;margin:0 0 14px}.field label{font-size:14px;font-weight:650}.field input,.field textarea{width:100%;border:1px solid #aebfb5;border-radius:9px;background:#fff;padding:12px;font:inherit;color:var(--ink);min-width:0}.field textarea{min-height:88px;resize:vertical}.check{display:flex;gap:8px;align-items:center;margin:12px 0}.check input{width:18px;height:18px}.actions{display:flex;flex-wrap:wrap;gap:9px;align-items:center}.actions form{margin:0}.actions button,.actions .button{min-height:40px;font-size:14px;padding:8px 12px}.item{border-top:1px solid var(--line);padding:18px 0}.item:first-of-type{border-top:0}.item h3{margin:0 0 6px;overflow-wrap:anywhere}.item p{margin:6px 0;color:var(--muted);white-space:pre-wrap;overflow-wrap:anywhere}.item .url{font-size:12px;overflow-wrap:anywhere}.item details{margin:12px 0}.item summary{cursor:pointer;color:var(--green);font-weight:650}.item details form{margin-top:14px}.notice{padding:14px 16px;margin:0 0 18px;border-radius:10px;background:#e4f1e8;color:#164d43}.notice.error{background:#fbe8e8;color:#8d2020}.login{max-width:480px;margin:clamp(20px,6vw,80px) auto}.login .button{width:100%}.muted{color:var(--muted);font-size:14px}.empty{padding:30px;text-align:center;color:var(--muted);background:white;border:1px dashed var(--line);border-radius:14px}.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}@media(min-width:901px){.cards{grid-template-columns:repeat(auto-fill,minmax(min(100%,290px),1fr))}}@media(max-width:900px){.hero-inner,.admin-grid{grid-template-columns:1fr}.hero-note{display:none}.section-head{align-items:start}.nav{min-height:68px}.step{padding:13px;gap:6px;flex-direction:column;text-align:center}.step small{display:none}}@media(max-width:520px){.cards{grid-template-columns:1fr}.brand strong{font-size:14px}.brand small{font-size:10px}.logo{width:38px;height:38px}.nav-link{font-size:12px;padding:9px}.section-head{flex-direction:column;gap:4px}.steps,.stats{gap:6px}.step,.stat{padding:11px 6px;text-align:center}.step strong{font-size:12px}.stat strong{font-size:25px}.stat span{font-size:11px}.hero .button{width:100%}.panel,.form-card{padding:18px}.foot{display:block}.admin-head .button{width:100%}}
'''

def page(title, content, admin=False, user=None):
    nav = '<a class="nav-link" href="/">Lihat portal</a>' if admin else '<a class="nav-link" href="/admin/">Admin Login</a>'
    return f'''<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta name="portal-version" content="NCITMS-HUB-3.0"><title>{esc(title)} | LPK Eka Mulya</title><style>{CSS}</style></head><body><header><nav class="wrap nav"><a class="brand" href="/"><span class="logo" aria-hidden="true">EM</span><span><strong>LPK EKA MULYA</strong><small>Registration Center</small></span></a>{nav}</nav></header>{content}<footer><div class="wrap foot"><span>LPK Eka Mulya · Pendaftaran Online</span><span>NCITMS Registration Hub V3.0</span></div></footer></body></html>'''

def csrf(s): return f'<input type="hidden" name="csrf" value="{esc(s["csrf"])}">'
def form_fields(row=None):
    v = dict(row) if row else dict(title='',description='',url='',position=10,active=1)
    return f'''<div class="field"><label>Judul formulir<input name="title" required maxlength="120" value="{esc(v['title'])}"></label></div><div class="field"><label>Deskripsi<textarea name="description" maxlength="1000">{esc(v['description'])}</textarea></label></div><div class="field"><label>Link publik Nextcloud Forms<input type="url" name="url" required maxlength="500" placeholder="https://nextcloud.example.com/…" value="{esc(v['url'])}"></label></div><div class="field"><label>Urutan tampil (angka kecil lebih dahulu)<input type="number" name="position" min="0" max="99999" required value="{esc(v['position'])}"></label></div><label class="check"><input type="checkbox" name="active" value="1" {'checked' if v['active'] else ''}>Publikasikan di portal</label>'''

def public_page():
    with db() as c: rows=c.execute('SELECT * FROM forms WHERE active=1 ORDER BY position,id').fetchall()
    cards=''.join(f'''<article class="form-card"><div class="card-top"><span class="glyph" aria-hidden="true">≡</span><span class="status">Tersedia</span></div><h3>{esc(r['title'])}</h3><p>{esc(r['description'])}</p><a class="button" href="{esc(r['url'])}" rel="noreferrer">Buka formulir →</a></article>''' for r in rows)
    return page('Pusat pendaftaran',f'''<section class="hero"><div class="wrap hero-inner"><div><div class="eyebrow">Pusat pendaftaran online</div><h1>Raih kompetensi.<br><span>Bangun masa depan.</span></h1><p>Temukan program dan formulir pendaftaran yang sesuai dengan kebutuhan Anda bersama LPK Eka Mulya.</p><a class="button gold" href="#formulir">Lihat formulir ↓</a></div><aside class="hero-note"><div class="accent"></div><h2>Pendaftaran lebih mudah.</h2><p>Pilih formulir yang tersedia dan lengkapi data dalam halaman penuh. Petugas akan memproses verifikasi pendaftaran Anda.</p></aside></div></section><main class="wrap" id="formulir"><div class="section-head"><div><h2>Pendaftaran tersedia</h2><p>Pilih formulir yang ingin Anda isi.</p></div><span class="count">{len(rows)} formulir</span></div>{'<div class="cards">'+cards+'</div>' if cards else '<div class="empty">Belum ada formulir yang dipublikasikan.</div>'}<section class="steps" aria-label="Alur pendaftaran"><div class="step"><b>01</b><div><strong>Pendaftaran</strong><small>Lengkapi formulir</small></div></div><div class="step"><b>02</b><div><strong>Verifikasi</strong><small>Pemeriksaan data</small></div></div><div class="step"><b>03</b><div><strong>Konfirmasi</strong><small>Informasi dari petugas</small></div></div></section><p class="muted">Gunakan kontak aktif dan isi hanya data yang diminta. Pengiriman formulir bukan konfirmasi penerimaan peserta.</p></main>''')

def login_page(s, error=''):
    return page('Login admin',f'''<main class="wrap"><section class="panel login"><h2>Admin Login</h2><p class="muted">Masuk dengan akun khusus portal.</p>{f'<p class="notice error">{esc(error)}</p>' if error else ''}<form action="/admin/login" method="post">{csrf(s)}<div class="field"><label>Username<input name="username" autocomplete="username" maxlength="40" required></label></div><div class="field"><label>Password<input name="password" type="password" autocomplete="current-password" maxlength="256" required></label></div><button class="button" type="submit">Masuk</button></form></section></main>''',True)

def dashboard(s, message='', error=False):
    with db() as c: rows=c.execute('SELECT * FROM forms ORDER BY position,id').fetchall()
    active=sum(r['active'] for r in rows)
    items=[]
    for r in rows:
        idf=f'<input type="hidden" name="id" value="{r["id"]}">'; state='Dipublikasikan' if r['active'] else 'Disembunyikan'
        items.append(f'''<article class="item"><div class="actions"><span class="status {'off' if not r['active'] else ''}">{state}</span><span class="muted">Urutan {r['position']}</span></div><h3>{esc(r['title'])}</h3><p>{esc(r['description'])}</p><p class="url">{esc(r['url'])}</p><div class="actions"><a class="button outline" href="{esc(r['url'])}" target="_blank" rel="noopener noreferrer">Uji link ↗</a><form method="post" action="/admin/toggle">{csrf(s)}{idf}<button class="outline">{'Sembunyikan' if r['active'] else 'Publikasikan'}</button></form></div><details><summary>Edit formulir</summary><form method="post" action="/admin/save">{csrf(s)}{idf}{form_fields(r)}<button>Simpan perubahan</button></form></details><details><summary>Hapus dari katalog</summary><form action="/admin/delete" method="post">{csrf(s)}{idf}<p class="muted">Hanya tautan di portal yang dihapus. Forms dan jawaban asli tidak dihapus.</p><label class="check"><input type="checkbox" name="confirm" value="1" required>Saya yakin ingin menghapus tautan ini.</label><button class="danger">Hapus tautan</button></form></details></article>''')
    return page('Dashboard admin',f'''<main class="wrap"><div class="admin-head"><div><h1>Kelola formulir</h1><p class="muted">Login sebagai {esc(s['username'])}</p></div><form method="post" action="/admin/logout">{csrf(s)}<button class="outline">Logout</button></form></div>{f'<p class="notice {"error" if error else ""}">{esc(message)}</p>' if message else ''}<div class="stats"><div class="stat"><strong>{len(rows)}</strong><span>Total formulir</span></div><div class="stat"><strong>{active}</strong><span>Dipublikasikan</span></div><div class="stat"><strong>{len(rows)-active}</strong><span>Disembunyikan</span></div></div><div class="admin-grid"><section class="panel"><h2>Tambah formulir</h2><p class="muted">Buat Forms di Nextcloud, aktifkan berbagi publik, lalu salin link ke sini.</p><form action="/admin/save" method="post">{csrf(s)}{form_fields()}<button>Tambah formulir</button></form><hr><details><summary>Ubah password admin</summary><form method="post" action="/admin/password">{csrf(s)}<div class="field"><label>Password saat ini<input type="password" name="current" autocomplete="current-password" maxlength="256" required></label></div><div class="field"><label>Password baru (minimal 14 karakter)<input type="password" name="new" autocomplete="new-password" minlength="14" maxlength="256" required></label></div><div class="field"><label>Ulangi password baru<input type="password" name="repeat" autocomplete="new-password" minlength="14" maxlength="256" required></label></div><button>Simpan password</button></form></details></section><section class="panel"><h2>Daftar formulir</h2>{''.join(items) or '<p class="muted">Belum ada formulir.</p>'}</section></div><p class="muted">Publikasi link tidak otomatis membuat tabel atau sinkronisasi baru. Integrasi NCITMS lama tetap berjalan terpisah.</p></main>''',True)

class Handler(BaseHTTPRequestHandler):
    server_version='NCITMS-Hub'; sys_version=''
    def log_message(self,*args): pass
    def send(self, body='',status=200,location=None,cookie=None):
        data=body.encode();self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store, private, max-age=0')
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if location:self.send_header('Location',location)
        if cookie:self.send_header('Set-Cookie',cookie)
        self.end_headers();self.wfile.write(data)
    def redirect(self,url,cookie=None): self.send('',303,url,cookie)
    def token(self):
        try:
            c=SimpleCookie(self.headers.get('Cookie',''));t=c[COOKIE].value
            return t if re.fullmatch(r'[A-Za-z0-9_-]{43}',t) else None
        except Exception:return None
    def session(self):
        t=self.token()
        if not t:return None
        with db() as c:return c.execute('SELECT * FROM sessions WHERE token=? AND expires>?',(digest(t),int(time.time()))).fetchone()
    def issue(self,username=None):
        now=int(time.time());t=secrets.token_urlsafe(32);age=8*3600 if username else 900
        with db() as c:
            c.execute('DELETE FROM sessions WHERE expires<=?',(now,));c.execute('INSERT INTO sessions VALUES(?,?,?,?)',(digest(t),secrets.token_urlsafe(32),username,now+age));s=c.execute('SELECT * FROM sessions WHERE token=?',(digest(t),)).fetchone()
        return s,f'{COOKIE}={t}; Path=/admin/; Secure; HttpOnly; SameSite=Strict; Max-Age={age}'
    def drop(self,s):
        with db() as c:c.execute('DELETE FROM sessions WHERE token=?',(s['token'],))
    def expired_cookie(self):return f'{COOKIE}=; Path=/admin/; Secure; HttpOnly; SameSite=Strict; Max-Age=0'
    def do_GET(self):
        try:
            p=urlsplit(self.path).path
            if p in ('/','/index.html'):return self.send(public_page())
            if p=='/admin':return self.redirect('/admin/')
            if p not in ('/admin/','/admin/login'):return self.send('Tidak ditemukan',404)
            s=self.session()
            if s and s['username']:
                msg={'saved':'Formulir disimpan.','deleted':'Tautan dihapus dari katalog.','toggled':'Status publikasi diperbarui.'}.get(parse_qs(urlsplit(self.path).query).get('ok',[''])[0],'')
                return self.send(dashboard(s,msg))
            if s:return self.send(login_page(s))
            s,cookie=self.issue();return self.send(login_page(s),cookie=cookie)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            print('GET: internal error',flush=True);self.send('Kesalahan internal',500)
    def do_POST(self):
        try:self.post()
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            print('POST: internal error',flush=True);self.send('Kesalahan internal',500)
    def post(self):
        p=urlsplit(self.path).path
        if p not in ('/admin/login','/admin/save','/admin/toggle','/admin/delete','/admin/logout','/admin/password'):return self.send('Tidak ditemukan',404)
        origin=self.headers.get('Origin')
        if origin not in (None,'null','https://'+HOST):return self.send('Origin tidak diizinkan',403)
        if self.headers.get('Content-Type','').split(';')[0]!='application/x-www-form-urlencoded':return self.send('Format tidak didukung',415)
        try:n=int(self.headers.get('Content-Length','0'))
        except ValueError:return self.send('Bad request',400)
        if not 0<n<=16384:return self.send('Ukuran data tidak valid',413)
        try:params=parse_qs(self.rfile.read(n).decode('utf-8'),keep_blank_values=True,max_num_fields=20)
        except (ValueError,UnicodeError):return self.send('Bad request',400)
        def f(k):return params.get(k,[''])[0]
        s=self.session()
        if not s or not hmac.compare_digest(f('csrf'),s['csrf']):return self.send('Sesi atau token tidak valid. Buka ulang halaman admin.',403)
        if p=='/admin/login':
            if s['username']:return self.redirect('/admin/')
            now=int(time.time())
            with db() as c:
                c.execute('DELETE FROM attempts WHERE ts<=?',(now-600,))
                if c.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]>=8:return self.send(login_page(s,'Terlalu banyak percobaan. Coba lagi setelah 10 menit.'),429)
                c.execute('INSERT INTO attempts VALUES(?)',(now,));a=c.execute('SELECT * FROM admins WHERE username=?',(f('username'),)).fetchone()
            pw=f('password');valid=False
            if len(pw)<=256:
                computed=password_hash(pw,a['salt'] if a else '00'*24)
                valid=bool(a and hmac.compare_digest(computed,a['pw']))
            if not valid:return self.send(login_page(s,'Username atau password salah.'),401)
            self.drop(s)
            with db() as c:c.execute('DELETE FROM attempts')
            _,cookie=self.issue(a['username']);return self.redirect('/admin/',cookie)
        if not s['username']:return self.send('Silakan login',403)
        if p=='/admin/logout':self.drop(s);return self.redirect('/admin/',self.expired_cookie())
        if p=='/admin/password':
            new=f('new');cur=f('current')
            if not 14<=len(new)<=256 or new!=f('repeat') or len(cur)>256:return self.send(dashboard(s,'Password baru tidak valid atau tidak cocok.',True),400)
            with db() as c:
                a=c.execute('SELECT * FROM admins WHERE username=?',(s['username'],)).fetchone()
                if not a or not hmac.compare_digest(password_hash(cur,a['salt']),a['pw']):return self.send(dashboard(s,'Password saat ini salah.',True),400)
                salt=secrets.token_hex(24);c.execute('UPDATE admins SET salt=?,pw=? WHERE username=?',(salt,password_hash(new,salt),s['username']));c.execute('DELETE FROM sessions WHERE username=?',(s['username'],))
            return self.redirect('/admin/',self.expired_cookie())
        try:
            rid=int(f('id')) if f('id') else None
            if rid is not None and rid<=0:raise ValueError('ID tidak valid.')
            if p=='/admin/save':
                title=f('title').strip();description=f('description').strip();url=canonical(f('url'));position=int(f('position'));active=int(f('active')=='1')
                if not title or len(title)>120 or len(description)>1000 or not 0<=position<=99999:raise ValueError('Judul, deskripsi atau urutan tidak valid.')
                with db() as c:
                    if rid:
                        if c.execute('UPDATE forms SET title=?,description=?,url=?,position=?,active=? WHERE id=?',(title,description,url,position,active,rid)).rowcount!=1:raise ValueError('Formulir tidak ditemukan.')
                    else:c.execute('INSERT INTO forms(title,description,url,position,active) VALUES(?,?,?,?,?)',(title,description,url,position,active))
                return self.redirect('/admin/?ok=saved')
            if not rid:raise ValueError('ID formulir tidak valid.')
            with db() as c:
                if p=='/admin/delete':
                    if f('confirm')!='1':raise ValueError('Konfirmasi penghapusan diperlukan.')
                    result=c.execute('DELETE FROM forms WHERE id=?',(rid,));ok='deleted'
                else:result=c.execute('UPDATE forms SET active=1-active WHERE id=?',(rid,));ok='toggled'
                if result.rowcount!=1:raise ValueError('Formulir tidak ditemukan.')
            return self.redirect('/admin/?ok='+ok)
        except sqlite3.IntegrityError:return self.send(dashboard(s,'Link tersebut sudah terdaftar.',True),409)
        except ValueError as e:
            msg=str(e) if str(e) in ('ID tidak valid.','Formulir tidak ditemukan.','Judul, deskripsi atau urutan tidak valid.','ID formulir tidak valid.','Konfirmasi penghapusan diperlukan.','Gunakan link publik Nextcloud Forms dari nextcloud.example.com (bukan link edit).') else 'Data yang dimasukkan tidak valid.'
            return self.send(dashboard(s,msg,True),400)

class Server(ThreadingHTTPServer):
    daemon_threads=True
    def get_request(self):
        sock, addr=super().get_request();sock.settimeout(15);return sock,addr

if __name__=='__main__':
    if sys.argv[1:]==['init']:init()
    elif not sys.argv[1:]:
        if not DB.is_file():raise SystemExit('Database belum tersedia')
        print(f'NCITMS Hub V3.0 listening on 127.0.0.1:{PORT}',flush=True)
        Server(('127.0.0.1',PORT),Handler).serve_forever()
    else:raise SystemExit('Usage: app.py [init]')
NCITMS_PY
chmod 0644 "$APP/app.py"
python3 -m py_compile "$APP/app.py"
runuser --pty -u ncitms-hub -- /usr/bin/python3 "$APP/app.py" init
cat > "$UNIT" <<'SERVICE'
[Unit]
Description=NCITMS Registration Hub V3.0
After=network.target

[Service]
Type=simple
User=ncitms-hub
Group=ncitms-hub
ExecStart=/usr/bin/python3 /opt/ncitms-hub/app.py
Restart=on-failure
RestartSec=3
UMask=0077
Environment=PYTHONUNBUFFERED=1
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/ncitms-hub
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
TasksMax=80
TimeoutStopSec=15

[Install]
WantedBy=multi-user.target
SERVICE
chmod 0644 "$UNIT"
created_unit=1
systemctl daemon-reload
systemctl enable --now ncitms-hub.service
wait_marker http://127.0.0.1:8096/ 'NCITMS-HUB-3.0'
wait_marker http://127.0.0.1:8096/admin/ 'Admin Login'
echo '===== PASANG REVERSE PROXY KHUSUS HUB ====='
# Lokasi exact mengutamakan backend baru, lokasi lama lainnya tetap utuh.
changed=1
python3 - "$CONF" <<'PY'
import os,re,sys,tempfile
from pathlib import Path
p=Path(sys.argv[1]);s=p.read_text();st=p.stat()
locations=[]
for match in ('= /','= /index.html','= /admin','^~ /admin/'):
    locations.append('''
        location %s {
            proxy_pass http://127.0.0.1:8096;
            proxy_http_version 1.1;
            proxy_set_header Host registration.example.com;
            proxy_set_header Connection "";
            proxy_connect_timeout 5s;
            proxy_read_timeout 30s;
            proxy_send_timeout 30s;
            proxy_cache off;
            client_max_body_size 16k;
        }
'''%match)
result,n=re.subn(r'(?m)^(\s*server\s*\{)',lambda m:m.group(1)+'\n        # NCITMS HUB V3\n'+''.join(locations),s,count=1)
assert n==1
fd,tmp=tempfile.mkstemp(prefix='.ncitms-',dir=p.parent)
try:
    with os.fdopen(fd,'w') as f:f.write(result);f.flush();os.fsync(f.fileno())
    os.chown(tmp,st.st_uid,st.st_gid);os.chmod(tmp,st.st_mode & 0o777);os.replace(tmp,p)
finally:
    if os.path.exists(tmp):os.unlink(tmp)
PY
"$NGINX" -t -c "$CONF"
reload_portal
wait_marker http://127.0.0.1:8095/ 'NCITMS-HUB-3.0'
wait_marker http://127.0.0.1:8095/admin/ 'Admin Login'
echo '[PASS] Nginx portal lokal dan dashboard aktif.'
echo '===== VERIFIKASI PUBLIK ====='
if public=$(curl -fsS --max-time 15 -H 'Cache-Control: no-cache' "https://registration.example.com/?v=$STAMP") && [[ $public == *NCITMS-HUB-3.0* ]]; then
    echo '[PASS] Portal publik menampilkan V3.0'
else
    echo '[WARN] Portal publik belum terverifikasi. Periksa koneksi/Cloudflare cache.'
fi
if admin=$(curl -fsS --max-time 15 -H 'Cache-Control: no-cache' 'https://registration.example.com/admin/') && [[ $admin == *'Admin Login'* ]]; then
    echo '[PASS] Admin Login publik tersedia'
else
    echo '[WARN] Admin Login publik belum terverifikasi'
fi
for svc in ncitms-hub.service ncitms-portal.service cloudflared.service ncitms-sync.timer; do printf '%s: ' "$svc"; timeout 8s systemctl is-active "$svc" || true; done
echo '===== SELESAI ====='
echo 'Portal: https://registration.example.com/'
echo 'Admin:  https://registration.example.com/admin/'
echo "Backup Nginx dan HTML: $BACKUP"
echo 'Database katalog: /var/lib/ncitms-hub/hub.sqlite3'
echo 'Integrasi Forms -> Tables lama tidak diubah.'
