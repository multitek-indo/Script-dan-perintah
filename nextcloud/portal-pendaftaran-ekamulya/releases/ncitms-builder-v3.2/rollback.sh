#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 && $# == 1 ]] || { echo 'sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.2-XXXXXXXX'; exit 1; }
B=$(realpath "$1"); [[ $B == /var/backups/ncitms-portal/builder-v3.2-* && -f $B/app.py && -f $B/nginx.conf ]]
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
APP=/opt/ncitms-hub/app.py; CONF=/etc/ncitms-portal/nginx.conf
[[ -f $APP && -f $CONF && ! -L $APP && ! -L $CONF ]]; grep -q NCITMS-BUILDER-3.2 "$APP"
/usr/sbin/nginx -t -c "$B/nginx.conf"
# Keep current source and all DB rows; do not restore old database over live data.
R=$(mktemp -d /var/backups/ncitms-portal/pre-rollback-XXXXXXXX); cp -a "$APP" "$CONF" /opt/ncitms-hub/ncitms_builder.py "$R/"
cp -a "$B/app.py" "$APP"; cp -a "$B/nginx.conf" "$CONF"
systemctl restart ncitms-hub.service
p=$(systemctl show ncitms-portal.service -p MainPID --value); [[ $p =~ ^[0-9]+$ && $p -gt 1 ]]; kill -HUP "$p"
for i in {1..20}; do if curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8095/ 2>/dev/null | grep -q NCITMS-APPEARANCE-3.1; then rm -f /opt/ncitms-hub/ncitms_builder.py; echo "[PASS] rollback V3.1; data builder tetap dalam DB. Backup source V3.2: $R"; exit 0; fi; sleep 1; done
echo "[WARN] rollback belum terverifikasi; periksa journal. Source V3.2: $R"; exit 1
