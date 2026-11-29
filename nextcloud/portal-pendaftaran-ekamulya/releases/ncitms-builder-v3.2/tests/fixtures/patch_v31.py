#!/usr/bin/env python3
"""Prepare patched copies only; never overwrite production files."""
import ast,re,sys
from pathlib import Path
app,conf,out=map(Path,sys.argv[1:]);out.mkdir(exist_ok=True)
s=app.read_text();c=conf.read_text()
if 'NCITMS-APPEARANCE-3.1' in s or 'ncitms_appearance' in s or 'location = /admin/appearance' in c:raise SystemExit('STOP: patch sudah ada atau instalasi parsial; jangan timpa.')
for anchor in ('<span class="logo" aria-hidden="true">EM</span>','<div class="stats">','default-src \'none\'; style-src','Server((\'127.0.0.1\',PORT),Handler).serve_forever()'):
    if s.count(anchor)!=1:raise SystemExit('STOP: source live berbeda pada anchor '+anchor)
tree=ast.parse(s)
funcs={n.name for n in tree.body if isinstance(n,ast.FunctionDef)}
if not {'db','page','dashboard','csrf'}<=funcs:raise SystemExit('STOP: struktur aplikasi berbeda')
h=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Handler']
if len(h)!=1 or not {'do_GET','post','send','session','redirect'}<={n.name for n in h[0].body if isinstance(n,ast.FunctionDef)}:raise SystemExit('STOP: struktur Handler berbeda')
main="if __name__=='__main__':"
if s.count(main)!=1:raise SystemExit('STOP: entry point berbeda')
s=s.replace("default-src 'none'; style-src","default-src 'none'; img-src 'self'; style-src",1)
s=s.replace(main,"# NCITMS-APPEARANCE-3.1\nfrom ncitms_appearance import install as install_appearance\nappearance_init = install_appearance(globals())\n\n"+main,1)
s=s.replace("Server(('127.0.0.1',PORT),Handler).serve_forever()","appearance_init()\n        Server(('127.0.0.1',PORT),Handler).serve_forever()",1)
compile(s,str(app),'exec')
# Clone the existing /admin/ proxy, only expanding the upload endpoint body limit.
matches=list(re.finditer(r'(?m)^(?P<indent>[ \t]*)location\s+\^~\s+/admin/\s*\{(?P<body>[^{}]*)\}',c))
if len(matches)!=1:raise SystemExit('STOP: proxy admin tidak unik atau memiliki struktur berbeda')
m=matches[0];block=m.group(0)
if not re.search(r'proxy_pass\s+http://127\.0\.0\.1:8096\s*;',block):raise SystemExit('STOP: proxy backend berbeda')
block=re.sub(r'location\s+\^~\s+/admin/','location = /admin/appearance',block,count=1)
block,n=re.subn(r'client_max_body_size\s+16k\s*;','client_max_body_size 1100k;',block)
if n!=1:raise SystemExit('STOP: batas body Nginx berbeda')
c=c[:m.start()]+block+'\n'+c[m.start():]
(out/'app.py').write_text(s);(out/'nginx.conf').write_text(c)
print('PASS: patch source dan proxy berhasil disiapkan; belum diterapkan.')
