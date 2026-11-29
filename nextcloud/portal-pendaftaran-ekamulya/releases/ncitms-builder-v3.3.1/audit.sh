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
    print('Aksi terakhir:',[x[0] for x in c.execute('SELECT action FROM builder_audit ORDER BY id DESC LIMIT 10')])
PY
for url in http://127.0.0.1:8095/ https://registration.example.com/; do echo "$url"; curl -sS --max-time 10 "$url" | grep -o 'NCITMS-BUILDER-3\.3\.1' | sort -u || true; done

echo '===== DIAGNOSTIK UPLOAD (tanpa nama file atau isi gambar) ====='
journalctl -u ncitms-hub.service --since '30 minutes ago' --no-pager -o cat | grep -E '^Builder (upload:|POST:)' | tail -n 30 || true
echo '===== NGINX ROUTE UPLOAD ====='
grep -A 18 'location = /admin/builder-upload' /etc/ncitms-portal/nginx.conf || true
