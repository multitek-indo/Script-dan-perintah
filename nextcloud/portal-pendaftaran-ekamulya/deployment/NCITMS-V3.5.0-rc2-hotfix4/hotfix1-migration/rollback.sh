#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export SYSTEMD_PAGER=cat PAGER=cat
[[ $EUID == 0 && $# == 1 && -t 0 ]] || { echo 'Usage: sudo bash rollback.sh /var/backups/ncitms-portal/MIGRATION-RC2-...'; exit 1; }
B=$(realpath "$1"); [[ $B == /var/backups/ncitms-portal/MIGRATION-RC2-* && -d $B ]]
APP=/opt/ncitms-hub; CONF=/etc/ncitms-portal/nginx.conf
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
(cd "$B"; sha256sum -c SHA256SUMS)
(cd /; sha256sum -c "$B/DEPLOYED-SHA256SUMS") || { echo 'STOP: source/config berubah sejak migrasi'; exit 1; }
[[ $(cat "$APP/TRAINING_VERSION") == 3.5.0-rc2-production-candidate ]]
[[ -d $APP/manage && ! -L $APP/manage && ! -e $B/rolled-back-manage ]]
nginx -t -c "$B/nginx.conf"
read -rp 'Rollback kode ke V3.4; data pelatihan tetap di DB tetapi menu tidak tersedia. Ketik ROLLBACK: ' ack; [[ $ack == ROLLBACK ]]
systemctl stop ncitms-hub.service ncitms-portal.service
[[ $(systemctl show ncitms-hub.service -p ActiveState --value) == inactive && $(systemctl show ncitms-portal.service -p ActiveState --value) == inactive ]]
cp -a "$B/app.py" "$APP/app.py"
cp -a "$B/nginx.conf" "$CONF"
rm -f "$APP/ncitms_training.py" "$APP/TRAINING_VERSION"
mv "$APP/manage" "$B/rolled-back-manage"
# Nginx was validated before stop. systemd creates RuntimeDirectory before ExecStartPre/ExecStart.
systemctl start ncitms-hub.service
systemctl start ncitms-portal.service
for i in {1..20}; do if body=$(curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8095/ 2>/dev/null) && [[ $body == *NCITMS-BUILDER-3.4* && $body != *NCITMS-DEPLOYMENT-3.5.0-rc2* ]]; then echo '[PASS] V3.4 aktif kembali. Database tidak ditimpa.'; exit 0; fi; sleep 1; done
echo 'WARN: periksa status service dan journal'; exit 1
