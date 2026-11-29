#!/usr/bin/env bash
set -Eeuo pipefail
[[ $(id -u) == 0 ]] || { echo 'Jalankan dengan sudo'; exit 1; }
B=${1:?Usage: sudo bash rollback.sh /var/backups/ncitms-portal/appearance-v3.1-XXXXXXXX}
B=$(realpath "$B")
[[ $B == /var/backups/ncitms-portal/appearance-v3.1-* && -f $B/app.py && -f $B/nginx.conf ]] || { echo 'STOP: direktori backup tidak sesuai.'; exit 1; }
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
/usr/sbin/nginx -t -c "$B/nginx.conf"
cp -a "$B/app.py" /opt/ncitms-hub/app.py
cp -a "$B/nginx.conf" /etc/ncitms-portal/nginx.conf
rm -f /opt/ncitms-hub/ncitms_appearance.py
systemctl restart ncitms-hub.service
systemctl reload ncitms-portal.service 2>/dev/null || { pid=$(systemctl show ncitms-portal.service -p MainPID --value); [[ $pid =~ ^[0-9]+$ && $pid -gt 1 ]]; kill -HUP "$pid"; }
for i in {1..15}; do if body=$(curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8095/) && [[ $body == *NCITMS-HUB-3.0* && $body != *NCITMS-APPEARANCE-3.1* ]]; then echo '[PASS] Portal lama aktif. Database tidak dikembalikan agar data terbaru tidak hilang.'; exit 0; fi; sleep 1; done
echo '[WARN] Rollback belum terverifikasi.'; exit 1
