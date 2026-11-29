#!/usr/bin/env python3
import ast,re,sys
from pathlib import Path
app,mod,conf,out=map(Path,sys.argv[1:]);out.mkdir(exist_ok=True)
a,m,c=[p.read_text() for p in (app,mod,conf)]
def once(s,old,new):
    if s.count(old)!=1:raise SystemExit('STOP: anchor tidak unik: '+old[:90])
    return s.replace(old,new,1)
if 'NCITMS-APPEARANCE-3.1' not in a or 'NCITMS-BUILDER-3.2' in a or 'def normalized_logo(data):' not in m:raise SystemExit('STOP: perlu V3.1 dan belum ada builder.')
if 'NCITMS-HOTFIX-3.1.1' not in m:raise SystemExit('STOP: hotfix V3.1.1 belum terdeteksi.')
tree=ast.parse(a);hosts=[n.value.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='HOST' for t in n.targets) and isinstance(n.value,ast.Constant)]
if hosts!=['registration.example.com']:raise SystemExit('STOP: domain tidak sesuai.')
if 'img-src \'self\'' not in a:raise SystemExit('STOP: CSP gambar V3.1 belum tersedia.')
a=once(a,'appearance_init = install_appearance(globals())','appearance_init = install_appearance(globals())\n# NCITMS-BUILDER-3.2\nfrom ncitms_builder import install as install_builder\nbuilder_init = install_builder(globals())')
a=once(a,'        appearance_init()\n','        appearance_init()\n        builder_init()\n')
a=a.replace('<meta name="referrer" content="no-referrer">','<meta name="referrer" content="same-origin">').replace("self.send_header('Referrer-Policy','no-referrer')","self.send_header('Referrer-Policy','same-origin')")
# Clone exact upload route; all other new routes use existing /admin/ proxy.
if '/admin/builder-upload' in c:raise SystemExit('STOP: route builder sudah ada.')
matches=list(re.finditer(r'(?m)^[ \t]*location\s+=\s+/admin/appearance\s*\{[^{}]*\}',c))
if len(matches)!=1:raise SystemExit('STOP: lokasi appearance tidak unik.')
match=matches[0];b=match.group();admin=re.findall(r'(?m)^[ \t]*location\s+\^~\s+/admin/\s*\{[^{}]*\}',c)
if len(admin)!=1 or any('proxy_pass http://127.0.0.1:8096;' not in x for x in [b,admin[0]]):raise SystemExit('STOP: proxy backend berbeda.')
if not re.search(r'client_max_body_size\s+1100k\s*;',b) or not re.search(r'client_body_buffer_size\s+1100k\s*;',b):raise SystemExit('STOP: konfigurasi upload V3.1.1 tidak sesuai.')
b=b.replace('location = /admin/appearance','location = /admin/builder-upload',1)
c=c[:match.end()]+'\n'+b+c[match.end():]
# Normalize legacy policy in the dedicated portal config, without changing other headers.
c=re.sub(r'(?im)^([ \t]*add_header[ \t]+Referrer-Policy[ \t]+)(?:"no-referrer"|\'no-referrer\'|no-referrer)(?=[ \t;])',r'\g<1>"same-origin"',c)
compile(a,str(app),'exec');(out/'app.py').write_text(a);(out/'nginx.conf').write_text(c)
print('[PASS] Patch additive prepared; existing appearance module unchanged.')
