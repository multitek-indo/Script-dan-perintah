import ast, re, sys
from pathlib import Path
app, mod, conf, out = map(Path, sys.argv[1:])
a,m,c = [p.read_text() for p in (app,mod,conf)]
def once(s, old, new):
    if s.count(old)!=1: raise SystemExit('STOP: source live tidak cocok dengan V3.1: '+old[:100])
    return s.replace(old,new,1)
if 'NCITMS-APPEARANCE-3.1' not in a or 'def normalized_logo(data):' not in m:
    raise SystemExit('STOP: upgrade V3.1 tidak terdeteksi.')
hosts=[n.value.value for n in ast.parse(a).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='HOST' for t in n.targets) and isinstance(n.value,ast.Constant)]
if hosts!=['registration.example.com']:
    raise SystemExit('STOP: HOST backend berbeda dari registration.example.com. Audit konfigurasi diperlukan.')
# Browser same-origin POST must not have Origin rewritten to null by no-referrer.
if "self.send_header('Referrer-Policy','same-origin')" not in a:
    a=once(a,"self.send_header('Referrer-Policy','no-referrer')","self.send_header('Referrer-Policy','same-origin')")
# Permit null only on browser same-origin requests (plus mandatory auth/CSRF below).
old="        if self.headers.get('Origin') not in (None,'https://'+g['HOST']):return self.send('Origin tidak diizinkan',403)"
new="""        # NCITMS-HOTFIX-3.1.1: support same-origin browser navigation from older cached pages.
        origin=self.headers.get('Origin')
        fetch_site=self.headers.get('Sec-Fetch-Site')
        if fetch_site in ('cross-site','same-site') or (origin not in (None,'https://'+g['HOST']) and not (origin=='null' and fetch_site=='same-origin')):
            return self.send('Origin tidak diizinkan. Buka ulang halaman admin.',403)"""
if '# NCITMS-HOTFIX-3.1.1:' not in m:
    m=once(m,old,new)
    # Preserve diagnostics without dumping user input or images.
    m=once(m,'import html, hmac, io, re, warnings, hashlib','import html, hmac, io, re, warnings, hashlib, sys')
    m=once(m,"    def post(self):\n        if urlsplit(self.path).path!=APPEARANCE:return original_post(self)","""    def post(self):
        if urlsplit(self.path).path!=APPEARANCE:return original_post(self)
        try:
            return appearance_post(self)
        except (BrokenPipeError,ConnectionResetError):
            raise
        except Exception as exc:
            print('Appearance: internal error '+type(exc).__name__,file=sys.stderr,flush=True)
            raise
    def appearance_post(self):""")
# Scope request-body buffer to just this route; avoids Nginx disk spill within the existing limit.
pattern=r'(?m)^[ \t]*location\s+=\s+/admin/appearance\s*\{[^{}]*\}'
matches=list(re.finditer(pattern,c))
if len(matches)!=1: raise SystemExit('STOP: exact location /admin/appearance tidak unik.')
b=matches[0].group()
if not re.search(r'proxy_pass\s+http://127\.0\.0\.1:8096\s*;',b) or not re.search(r'client_max_body_size\s+1100k\s*;',b):
    raise SystemExit('STOP: proxy atau limit upload berbeda dari V3.1.')
if re.search(r'\bclient_body_buffer_size\s+',b):
    if not re.search(r'\bclient_body_buffer_size\s+1100k\s*;',b):raise SystemExit('STOP: custom body buffer sudah ada; perlu audit.')
else:
    b=once(b,'client_max_body_size 1100k;','client_max_body_size 1100k;\n            client_body_buffer_size 1100k;')
if re.search(r'\bclient_body_in_file_only\s+',b):
    if not re.search(r'\bclient_body_in_file_only\s+off\s*;',b):raise SystemExit('STOP: custom body file setting; perlu audit.')
else:
    b=once(b,'client_body_buffer_size 1100k;','client_body_buffer_size 1100k;\n            client_body_in_file_only off;')
c=c[:matches[0].start()]+b+c[matches[0].end():]
compile(a,str(app),'exec');compile(m,str(mod),'exec')
for name,data in [('app.py',a),('ncitms_appearance.py',m),('nginx.conf',c)]: (out/name).write_text(data)
print('[PASS] Patch source disiapkan. HOST terverifikasi, autentikasi dan CSRF tetap aktif.')