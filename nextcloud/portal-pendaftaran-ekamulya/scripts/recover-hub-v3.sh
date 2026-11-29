#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

export SYSTEMD_PAGER=cat
export SYSTEMD_COLORS=0

[ "$(hostname -s)" = "registration-host" ] || {
    echo "STOP: Server tidak sesuai"
    exit 1
}

APP="/opt/ncitms-hub"
STATE="/var/lib/ncitms-hub"
DB="$STATE/hub.sqlite3"
CONF="/etc/ncitms-portal/nginx.conf"
UNIT="/etc/systemd/system/ncitms-hub.service"
NGINX="/usr/sbin/nginx"

STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP="/var/backups/ncitms-portal/recovery-v301-$STAMP"

CHANGED=0
CREATED=0

echo "=========================================="
echo " NCITMS HUB V3.0.1 - RECOVERY INSTALLER"
echo "=========================================="

echo
echo "===== 01. VALIDASI INSTALASI PARSIAL ====="

[ -f "$APP/app.py" ]
[ -f "$DB" ]
[ -f "$CONF" ]

getent passwd ncitms-hub >/dev/null
getent group ncitms-hub >/dev/null

[ ! -e "$UNIT" ] || {
    echo "STOP: Service backend sudah tersedia"
    exit 1
}

[ -z "$(ss -H -ltn 'sport = :8096')" ] || {
    echo "STOP: Port 8096 sudah digunakan"
    exit 1
}

timeout 8s systemctl is-active \
    --quiet ncitms-portal.service

python3 - <<'PYTHON'
import ast
import sqlite3
from pathlib import Path

app = Path("/opt/ncitms-hub/app.py")
ast.parse(app.read_text())

db = Path("/var/lib/ncitms-hub/hub.sqlite3")

with sqlite3.connect(
    db.as_uri() + "?mode=ro",
    uri=True,
    timeout=5
) as c:

    assert c.execute(
        "PRAGMA quick_check"
    ).fetchone()[0] == "ok", "SQLite bermasalah"

    admins = c.execute(
        "SELECT COUNT(*) FROM admins"
    ).fetchone()[0]

    forms = c.execute(
        "SELECT COUNT(*) FROM forms"
    ).fetchone()[0]

    print("Jumlah admin:", admins)
    print("Jumlah formulir:", forms)

    if admins < 1:
        raise SystemExit(
            "STOP: Jalankan inisialisasi akun admin dahulu"
        )

    if forms < 1:
        raise SystemExit(
            "STOP: Katalog formulir masih kosong"
        )

print("[PASS] Backend dan database siap")

PYTHON

runuser -u ncitms-hub -- test -r "$DB"
runuser -u ncitms-hub -- test -w "$DB"
runuser -u ncitms-hub -- test -w "$STATE"

echo
echo "===== 02. BACKUP KONFIGURASI ====="

install -d -m 0700 "$BACKUP"

cp -a "$CONF" "$BACKUP/nginx.conf"
cp -a /var/www/ncitms-portal/index.html \
    "$BACKUP/index.html"

python3 - "$DB" "$BACKUP/hub.sqlite3" <<'PYTHON'
import sqlite3
import sys

src = sqlite3.connect(
    "file:" + sys.argv[1] + "?mode=ro",
    uri=True
)

dst = sqlite3.connect(sys.argv[2])

try:
    src.backup(dst)
finally:
    dst.close()
    src.close()

print("[PASS] Backup SQLite berhasil")

PYTHON

chmod 0600 "$BACKUP/hub.sqlite3"

reload_portal() {
    local PID

    PID="$(timeout 8s systemctl show \
        ncitms-portal.service \
        --no-pager \
        -p MainPID --value)"

    [[ "$PID" =~ ^[0-9]+$ ]]
    [ "$PID" -gt 1 ]

    kill -HUP "$PID"
}

wait_page() {
    local URL="$1"
    local MARKER="$2"
    local PAGE

    for N in {1..10}; do

        if PAGE="$(curl --noproxy '*' \
            -fsS --max-time 3 "$URL" 2>/dev/null)" \
            && [[ "$PAGE" == *"$MARKER"* ]]; then

            return 0
        fi

        sleep 1
    done

    return 1
}

rollback() {
    local RC=$?

    if [ "$RC" -eq 0 ]; then
        return
    fi

    set +e

    echo "[FAIL] Recovery berhenti: exit $RC"

    if [ "$CHANGED" -eq 1 ]; then

        echo "Memulihkan konfigurasi Nginx lama..."

        if cp -a "$BACKUP/nginx.conf" "$CONF" \
            && "$NGINX" -t -c "$CONF" \
            && reload_portal \
            && wait_page \
                http://127.0.0.1:8095/ NCITMS-2.1
        then

            echo "[PASS] Portal lama dipulihkan"

            if [ "$CREATED" -eq 1 ]; then
                systemctl disable --now \
                    ncitms-hub.service
            fi

        else
            echo "[WARN] Rollback belum terverifikasi"
            echo "Backend dibiarkan aktif"
        fi

    elif [ "$CREATED" -eq 1 ]; then

        systemctl disable --now ncitms-hub.service

    fi

    echo "Database katalog tidak dihapus."
    echo "Backup: $BACKUP"
}

trap rollback EXIT

echo
echo "===== 03. MEMBUAT SYSTEMD SERVICE ====="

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

CREATED=1

systemctl daemon-reload

systemctl start ncitms-hub.service

echo
echo "===== 04. VERIFIKASI BACKEND ====="

wait_page \
    http://127.0.0.1:8096/ \
    NCITMS-HUB-3.0

echo "[PASS] Backend katalog aktif"

wait_page \
    http://127.0.0.1:8096/admin/ \
    "Admin Login"

echo "[PASS] Backend admin aktif"

echo
echo "===== 05. KONFIGURASI REVERSE PROXY ====="

CHANGED=1

python3 - "$CONF" <<'PYTHON'
import os
import re
import sys
import tempfile
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text()
st = p.stat()

assert len(re.findall(
    r"(?m)^\s*server\s*\{", s
)) == 1, "Server block tidak unik"

assert re.search(
    r"\blisten\s+127\.0\.0\.1:8095(?:\s|;)", s
), "Port portal tidak sesuai"

assert "NCITMS HUB V3" not in s, \
    "Reverse proxy sudah tersedia"

locations = []

for match in (
    "= /",
    "= /index.html",
    "= /admin",
    "^~ /admin/"
):
    locations.append("""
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
    """ % match)

result, count = re.subn(
    r"(?m)^(\s*server\s*\{)",
    lambda m: m.group(1)
        + "\n        # NCITMS HUB V3\n"
        + "".join(locations),
    s,
    count=1
)

assert count == 1

fd, tmp = tempfile.mkstemp(
    prefix=".ncitms-recovery-",
    dir=p.parent
)

try:
    with os.fdopen(fd, "w") as f:
        f.write(result)
        f.flush()
        os.fsync(f.fileno())

    os.chown(tmp, st.st_uid, st.st_gid)
    os.chmod(tmp, st.st_mode & 0o777)

    os.replace(tmp, p)

finally:
    if os.path.exists(tmp):
        os.unlink(tmp)

print("[PASS] Reverse proxy dikonfigurasi")

PYTHON

echo
echo "===== 06. VALIDASI DAN RELOAD NGINX ====="

"$NGINX" -t -c "$CONF"

reload_portal

wait_page \
    http://127.0.0.1:8095/ \
    NCITMS-HUB-3.0

echo "[PASS] Portal lokal V3.0 aktif"

wait_page \
    http://127.0.0.1:8095/admin/ \
    "Admin Login"

echo "[PASS] Dashboard admin lokal aktif"

systemctl enable ncitms-hub.service

echo
echo "===== 07. VERIFIKASI PORTAL PUBLIK ====="

if PAGE="$(curl -fsS --max-time 15 \
    -H 'Cache-Control: no-cache' \
    "https://registration.example.com/?v=$STAMP")" \
    && [[ "$PAGE" == *"NCITMS-HUB-3.0"* ]]
then

    echo "[PASS] Portal publik V3.0 aktif"

else

    echo "[WARN] Portal publik belum terverifikasi"

fi

if PAGE="$(curl -fsS --max-time 15 \
    -H 'Cache-Control: no-cache' \
    "https://registration.example.com/admin/")" \
    && [[ "$PAGE" == *"Admin Login"* ]]
then

    echo "[PASS] Admin Login publik tersedia"

else

    echo "[WARN] Admin Login publik belum terverifikasi"

fi

echo
echo "===== 08. STATUS SERVICE ====="

for SVC in \
    ncitms-hub.service \
    ncitms-portal.service \
    cloudflared.service \
    ncitms-sync.timer
do

    printf "%-30s " "$SVC"

    timeout 8s systemctl is-active "$SVC" || true

done

echo
echo "===== 09. PORT LISTENING ====="

ss -lntp | grep -E ':(8095|8096)\b' || true

echo
echo "=========================================="
echo " RECOVERY NCITMS HUB SELESAI"
echo "=========================================="

echo "Portal: https://registration.example.com/"
echo "Admin : https://registration.example.com/admin/"
echo "Backup: $BACKUP"
echo "Database Nextcloud tidak diubah."
echo "NCITMS Sync Engine tidak diubah."

