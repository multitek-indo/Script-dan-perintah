#!/usr/bin/env bash
set -u
CONF=/etc/ncitms-portal/nginx.conf
printf '\n===== NCITMS BUILDER V3.2 AUDIT =====\n'
for svc in ncitms-hub.service ncitms-portal.service cloudflared.service ncitms-sync.timer; do printf '%s: ' "$svc"; systemctl is-active "$svc" || true; done
/usr/sbin/nginx -t -c "$CONF"
for port in 8095 8096; do
    printf '\nPort %s\n' "$port"
    curl --noproxy '*' -sS -D - -o /dev/null --max-time 5 "http://127.0.0.1:$port/" | grep -Ei '^(HTTP/|Referrer-Policy:|Content-Security-Policy:)'
    curl --noproxy '*' -sS --max-time 5 "http://127.0.0.1:$port/" | grep -o 'NCITMS-BUILDER-3.2' | head -1
    for route in builder builder-upload; do printf '%s anonymous POST: ' "$route"; curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}\n' -X POST "http://127.0.0.1:$port/admin/$route" -d 'action=publish'; done
done
printf '\n===== DB READ ONLY =====\n'
/usr/bin/python3 - <<'PY'
import sqlite3
with sqlite3.connect('file:/var/lib/ncitms-hub/hub.sqlite3?mode=ro',uri=True) as c:
    print('quick_check:', c.execute('PRAGMA quick_check').fetchone()[0])
    tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ('admins','forms','appearance_v31','builder_state','builder_media','builder_backup','builder_audit','builder_stats'):
        print(t, c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] if t in tables else 'missing')
PY
printf '\n===== RECENT ERROR CATEGORIES (no request data) =====\n'
journalctl -u ncitms-hub.service --since '1 hour ago' -o cat --no-pager | grep -E '^(Builder GET: |Builder POST: |Appearance: internal error |GET: internal error$|POST: internal error$)' | sort | uniq -c || true
printf '\n===== PUBLIC HTTPS HEADERS =====\n'
curl -sS --max-time 15 -D - -o /dev/null https://registration.example.com/ | grep -Ei '^(HTTP/|Referrer-Policy:|Cache-Control:)'
