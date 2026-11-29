#!/usr/bin/env bash
set -euo pipefail
for s in ncitms-hub.service ncitms-portal.service cloudflared.service ncitms-sync.timer; do printf '%s: ' "$s"; systemctl is-active "$s" || true; done
/usr/bin/python3 - <<'PY'
import sqlite3,json
with sqlite3.connect('file:/var/lib/ncitms-hub/hub.sqlite3?mode=ro',uri=True) as c:
    print('SQLite:',c.execute('PRAGMA quick_check').fetchone()[0]); d,p,r=c.execute('SELECT draft,published,rev FROM builder_state WHERE id=1').fetchone();d,p=json.loads(d),json.loads(p)
    print('Revisi:',r,'Draft sama dengan publikasi:',d==p)
    for k in ('address','phone','email','whatsapp','banners','favicon','og_image'):
        print(k,'draft:',bool(d.get(k)),'publik:',bool(p.get(k)))
    print('Jumlah banner draft:',len(d.get('banners',[])),'publik:',len(p.get('banners',[])));print('Autoplay publik:',p.get('slideshow_auto',True),'durasi:',p.get('slideshow_seconds',5),'detik')
    print('FAQ draft/publik:',len(d.get('faq',[])),len(p.get('faq',[])));print('Pengumuman draft/publik:',len(d.get('announcements',[])),len(p.get('announcements',[])));print('Menu khusus draft/publik:',len(d.get('nav',[])),len(p.get('nav',[])))
    print('Media tersimpan:',c.execute('SELECT COUNT(*) FROM builder_media').fetchone()[0]);print('Thumbnail publik:',sum(bool(v.get('image')) for v in p.get('forms',{}).values()))
    print('Super Admin:',c.execute('SELECT COUNT(*) FROM admins').fetchone()[0]);print('Operator aktif:',c.execute('SELECT COUNT(*) FROM builder_operators WHERE active=1').fetchone()[0]);print('Operator nonaktif:',c.execute('SELECT COUNT(*) FROM builder_operators WHERE active=0').fetchone()[0])
    print('Aksi terakhir:',[x[0] for x in c.execute('SELECT action FROM builder_audit ORDER BY id DESC LIMIT 10')])
PY
for url in http://127.0.0.1:8095/ https://registration.example.com/; do echo "$url"; curl -sS --max-time 10 "$url" | grep -o 'NCITMS-BUILDER-3\.4' | sort -u || true; done

echo '===== DIAGNOSTIK UPLOAD (tanpa nama file atau isi gambar) ====='
journalctl -u ncitms-hub.service --since '30 minutes ago' --no-pager -o cat | grep -E '^Builder (upload:|POST:)' | tail -n 30 || true
echo '===== NGINX ROUTE UPLOAD ====='
grep -A 18 'location = /admin/builder-upload' /etc/ncitms-portal/nginx.conf || true

echo '===== DIAGNOSTIK SLIDESHOW DAN CSP (read-only) ====='
/usr/bin/python3 - <<'PY'
import base64, hashlib, re, urllib.request
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for url in ('http://127.0.0.1:8095/','https://registration.example.com/'):
    print(url)
    try:
        req=urllib.request.Request(url,headers={'Cache-Control':'no-cache','User-Agent':'NCITMS-Health/3.4'})
        with opener.open(req,timeout=10) as r:
            headers=r.headers.get_all('Content-Security-Policy') or []
            body=r.read(4*1024*1024).decode('utf-8')
            print('HTTP:',r.status,'CSP header count:',len(headers))
        n=len(re.findall(r'<article class="builder-slide"',body));print('Banner HTML:',n,'CSS fallback:', 'builder-cycle-3' in body)
        scripts=re.findall(r'<script\b([^>]*)>(.*?)</script>',body,re.S|re.I)
        found=[(a,j) for a,j in scripts if 'root.dataset.ready' in j]
        if not found:
            print('Script slideshow tidak terdeteksi (normal jika tidak ada banner / maintenance); periksa versi HTML.')
            continue
        attr,js=found[0]; h="'sha256-"+base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()+"'"
        print('Cloudflare Rocket Loader opt-out:', 'data-cfasync="false"' in attr)
        for i,header in enumerate(headers,1):
            for part in header.split(','):
                directives={}
                for d in part.split(';'):
                    tokens=d.strip().split()
                    if tokens: directives.setdefault(tokens[0].lower(),tokens[1:])
                allowed=directives.get('script-src-elem',directives.get('script-src',directives.get('default-src')))
                print('CSP',i,'hash persis tersedia:',allowed is not None and h in allowed)
        if not headers:print('[WARN] CSP tidak tersedia pada respons ini.')
        search=[(a,j) for a,j in scripts if 'builder-search-empty' in j]
        print('Live search script:',bool(search),'Popup ringkas:', 'class="builder-popup-inline"' in body,'Admin footer:', 'class="staff-access"' in body)
        for _,j in search:
            shash="'sha256-"+base64.b64encode(hashlib.sha256(j.encode()).digest()).decode()+"'"
            print('Live search CSP hash:',bool(headers) and all(shash in h for h in headers))
        print('Catatan: hash header bukan bukti eksekusi JavaScript di browser.')
    except Exception as exc:print('[WARN] Audit HTTP:',type(exc).__name__,str(exc)[:160])
PY
