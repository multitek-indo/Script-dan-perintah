#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 && $# == 1 && -t 0 ]] || { echo 'Usage: sudo bash restore.sh /path/PORTABLE-backup'; exit 1; }
[[ -f /opt/ncitms-hub/DEPLOYMENT_VERSION && -f /etc/ncitms-portal/portal.env ]] || { echo 'STOP: khusus fresh deployment V3.5'; exit 1; }
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
HELPER="$HERE/backupdb.py"; [[ -f $HELPER ]] || HELPER="$HERE/tools/backupdb.py"
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
DB=/var/lib/ncitms-hub/hub.sqlite3
[[ -f $DB && ! -L $DB ]]
install -d -m 0700 /var/backups/ncitms-portal
T=$(mktemp -d /var/backups/ncitms-portal/.restore-XXXXXX)
/usr/bin/python3 "$HELPER" prepare "$1" "$T/incoming.sqlite3" /etc/ncitms-portal/portal.env
read -rp 'Restore menimpa akun, formulir, konten, media dan statistik. Ketik RESTORE: ' ACK
[[ $ACK == RESTORE ]] || { echo 'Batal'; rm -rf -- "$T"; exit 1; }
changed=0
stopped=0
finish(){ rc=$?; trap - EXIT; if ((rc)); then set +e; if ((changed)); then
    if systemctl stop ncitms-portal.service ncitms-hub.service && [[ $(systemctl show ncitms-hub.service -p ActiveState --value) == inactive ]]; then
        rm -f "$DB-wal" "$DB-shm" "$DB-journal"
        if install -o ncitms-hub -g ncitms-hub -m 0600 "$T/previous/hub.sqlite3" "$DB.rollback" && mv -f "$DB.rollback" "$DB"; then echo '[ROLLBACK] Database sebelum restore dikembalikan'; else echo '[WARN] Rollback database gagal; jangan start service sebelum diperiksa'; exit "$rc"; fi
    else echo '[WARN] Gagal menghentikan backend; rollback database tidak dilakukan'; exit "$rc"; fi
fi; if ((stopped)); then systemctl start ncitms-hub.service ncitms-portal.service; fi; echo "[FAIL] Periksa rollback dan arsip pemulihan: $T"; fi; exit "$rc"; }
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
stopped=1
systemctl stop ncitms-portal.service ncitms-hub.service
[[ $(systemctl show ncitms-hub.service -p ActiveState --value) == inactive ]]
mkdir "$T/previous"
/usr/bin/python3 "$HELPER" snapshot "$DB" "$T/previous" /etc/ncitms-portal/portal.env
install -d -m 0700 /var/backups/ncitms-portal
SAVED=$(mktemp -d /var/backups/ncitms-portal/PRE-RESTORE-XXXXXX)
cp -a "$T/previous/." "$SAVED/"
changed=1
rm -f "$DB-wal" "$DB-shm" "$DB-journal"
install -o ncitms-hub -g ncitms-hub -m 0600 "$T/incoming.sqlite3" "$DB.new"
mv -f "$DB.new" "$DB"
systemctl start ncitms-hub.service ncitms-portal.service
for i in {1..20}; do if body=$(curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8095/ 2>/dev/null) && [[ $body == *'content="NCITMS-BUILDER-3.4"'* ]]; then break; fi; sleep 1; done
"$HERE/audit.sh"
changed=0; stopped=0
rm -rf -- "$T"
echo "[PASS] Restore selesai; akun lama dipulihkan dan sesi dicabut. Backup sebelumnya: $SAVED"
