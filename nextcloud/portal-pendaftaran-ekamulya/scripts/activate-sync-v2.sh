#!/usr/bin/env bash
set -Eeuo pipefail

[ "$(hostname -s)" = "registration-host" ] || exit 1

export SYSTEMD_PAGER=cat
export TZ=Asia/Jakarta

STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP="/var/backups/ncitms-sync/v2-$STAMP"
DROPIN="/etc/systemd/system/ncitms-sync.service.d"
CONF="$DROPIN/20-dynamic-schema.conf"

echo "========================================"
echo " NCITMS SYNC ENGINE V2.0"
echo " DYNAMIC SCHEMA SYNCHRONIZATION"
echo "========================================"

test -f /opt/ncitms-sync/sync.py
test -f /opt/ncitms-sync/sync-v2.py

if [ -e "$CONF" ]; then
    echo "STOP: V2.0 sudah dikonfigurasi"
    exit 1
fi

echo
echo "===== 01. VALIDASI V2.0 ====="

python3 -m py_compile /opt/ncitms-sync/sync-v2.py

runuser -u ncitms-sync -- \
    python3 /opt/ncitms-sync/sync-v2.py --audit

echo
echo "===== 02. BACKUP KONFIGURASI ====="

install -d -m 0700 "$BACKUP"

cp -a /opt/ncitms-sync/sync.py "$BACKUP/"

cp -a /opt/ncitms-sync/sync-v2.py "$BACKUP/"

cp -a /etc/systemd/system/ncitms-sync.service \
    "$BACKUP/"

cp -a /etc/systemd/system/ncitms-sync.timer \
    "$BACKUP/"

echo "Backup: $BACKUP"

echo
echo "===== 03. HENTIKAN TIMER SEMENTARA ====="

systemctl disable --now ncitms-sync.timer

# Jangan memutus sinkronisasi yang sedang berjalan.

for N in $(seq 1 60); do

    STATUS="$(timeout 8s systemctl show \
        ncitms-sync.service \
        --no-pager -p ActiveState --value)"

    case "$STATUS" in
        inactive|failed)
            break
            ;;
    esac

    sleep 5

done

case "$STATUS" in
    inactive|failed)
        echo "[PASS] Service siap di-upgrade"
        ;;
    *)
        echo "STOP: Service masih berjalan"
        exit 1
        ;;
esac

echo
echo "===== 04. AUDIT ULANG ====="

runuser -u ncitms-sync -- \
    python3 /opt/ncitms-sync/sync-v2.py --audit

echo
echo "===== 05. KONFIGURASI SERVICE V2.0 ====="

install -d -m 0755 "$DROPIN"

cat > "$CONF" <<'SERVICE'
[Service]
ExecStart=
ExecStart=/usr/bin/python3 /opt/ncitms-sync/sync-v2.py --apply
SERVICE

chmod 0644 "$CONF"

systemctl daemon-reload

echo
echo "===== 06. SINKRONISASI PERTAMA V2.0 ====="

if ! systemctl start ncitms-sync.service; then

    echo "[FAIL] Sinkronisasi V2.0 gagal"

    journalctl -u ncitms-sync.service \
        -n 60 --no-pager -o cat

    echo "Timer belum diaktifkan kembali."
    echo "Jangan hapus file pending."
    echo "Backup: $BACKUP"

    exit 1

fi

echo
echo "===== 07. VERIFIKASI HASIL ====="

runuser -u ncitms-sync -- \
    python3 /opt/ncitms-sync/sync-v2.py --audit

echo
echo "===== 08. AKTIFKAN TIMER ====="

systemctl enable --now ncitms-sync.timer

echo
echo "===== 09. STATUS TIMER ====="

systemctl is-enabled ncitms-sync.timer
systemctl is-active ncitms-sync.timer

systemctl list-timers --all --no-pager \
    | grep ncitms

echo
echo "===== 10. LOG SINKRONISASI ====="

journalctl -u ncitms-sync.service \
    -n 50 --no-pager -o cat

echo
echo "========================================"
echo " NCITMS SYNC ENGINE V2.0 AKTIF"
echo "========================================"

echo "Backup: $BACKUP"
echo "Script V1.0 tetap dipertahankan."
echo "Tidak melakukan restart Nextcloud."

