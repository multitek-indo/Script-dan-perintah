#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export SYSTEMD_PAGER=cat PAGER=cat SYSTEMD_COLORS=0
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
APP=/opt/ncitms-hub; DB=/var/lib/ncitms-hub/hub.sqlite3; CONF=/etc/ncitms-portal/nginx.conf
[[ $EUID == 0 ]] || { echo 'Gunakan sudo'; exit 1; }
(cd "$HERE"; sha256sum -c --quiet PACKAGE-SHA256SUMS)
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
for f in "$APP/app.py" "$DB" "$CONF"; do [[ -f $f && ! -L $f ]]; done
for f in "$APP/ncitms_training.py" "$APP/TRAINING_VERSION" "$APP/manage"; do [[ ! -e $f && ! -L $f ]] || { echo "STOP: path sudah ada: $f"; exit 1; }; done
for s in ncitms-hub.service ncitms-portal.service; do systemctl is-active --quiet "$s"; done
[[ $(systemctl show ncitms-hub.service -p User --value) == ncitms-hub ]]
[[ $(systemctl show ncitms-hub.service -p ExecStart --value) == *'/usr/bin/python3 /opt/ncitms-hub/app.py'* ]]
[[ $(systemctl show ncitms-portal.service -p ExecStart --value) == *'/etc/ncitms-portal/nginx.conf'* ]] || { echo 'STOP: unit portal berbeda'; exit 1; }
/usr/bin/python3 -c 'import reportlab,qrcode; from pathlib import Path; assert Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf").is_file() and Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf").is_file()'
install -d -m 0700 /var/backups/ncitms-portal
B=$(mktemp -d /var/backups/ncitms-portal/MIGRATION-RC2-XXXXXX)
mkdir "$B/prepared" "$B/database"
/usr/bin/python3 "$HERE/tools/prepare.py" "$APP" "$CONF" "$DB" "$B/prepared"
nginx -t -c "$B/prepared/nginx.conf"
body=$(curl --noproxy '*' -fsS --max-time 8 http://127.0.0.1:8095/)
[[ $body == *'NCITMS-BUILDER-3.4'* ]] || { echo 'STOP: portal baseline tidak sehat atau maintenance aktif'; exit 1; }
if [[ ${1:-} == --check ]]; then echo "[PASS] Preflight; belum mengubah aplikasi. Lokasi: $B"; exit 0; fi
[[ $# == 0 && -t 0 ]] || { echo 'Usage: sudo bash migrate.sh [--check]'; exit 1; }
read -rp 'Upgrade produksi, ada downtime singkat. Ketik MIGRATE: ' ack; [[ $ack == MIGRATE ]] || exit 1
/usr/bin/python3 "$HERE/tools/prepare.py" "$APP" "$CONF" "$DB" "$B/prepared"
nginx -t -c "$B/prepared/nginx.conf"
cp -a "$APP/app.py" "$B/app.py"; cp -a "$CONF" "$B/nginx.conf"
/usr/bin/python3 "$HERE/tools/backupdb.py" snapshot "$DB" "$B/database" "$B/prepared/portal.env"
(cd "$B"; sha256sum app.py nginx.conf database/hub.sqlite3 database/manifest.json > SHA256SUMS; sha256sum -c SHA256SUMS)
echo "Backup: $B"
# Restore only code/config on failure; additive training tables/data remain for review.
changed=0
finish(){ rc=$?; trap - EXIT; if ((rc && changed)); then
  set +e; echo '[ROLLBACK] Memulihkan source dan config, tidak menimpa DB.'
  systemctl stop ncitms-hub.service ncitms-portal.service
  if [[ $(systemctl show ncitms-hub.service -p ActiveState --value) == inactive ]] && [[ $(systemctl show ncitms-portal.service -p ActiveState --value) == inactive ]] && (cd "$B"; sha256sum -c SHA256SUMS) && cp -a "$B/app.py" "$APP/app.py" && cp -a "$B/nginx.conf" "$CONF"; then
    rm -f "$APP/ncitms_training.py" "$APP/TRAINING_VERSION"
    if [[ -d $APP/manage ]]; then mv "$APP/manage" "$B/failed-manage"; fi
    systemctl start ncitms-hub.service && systemctl start ncitms-portal.service || echo '[WARN] Start rollback gagal; periksa journal.'
  else echo '[WARN] Rollback otomatis belum selesai; gunakan arsip backup secara manual.'; fi
fi; echo "Arsip: $B"; exit "$rc"; }
trap finish EXIT; trap 'exit 130' INT; trap 'exit 143' TERM
changed=1
systemctl stop ncitms-hub.service ncitms-portal.service
[[ $(systemctl show ncitms-hub.service -p ActiveState --value) == inactive && $(systemctl show ncitms-portal.service -p ActiveState --value) == inactive ]]
# Existing snapshot is intentionally retained as the pre-upgrade point.
install -o root -g root -m 0644 "$B/prepared/app.py" "$APP/app.py.new"; mv -f "$APP/app.py.new" "$APP/app.py"
install -o root -g root -m 0644 "$HERE/src/ncitms_training.py" "$APP/ncitms_training.py"
install -d -m 0700 "$APP/manage"
install -m 0700 "$HERE/manage/"*.sh "$APP/manage/"
install -m 0600 "$HERE/tools/backupdb.py" "$B/prepared/portal.env" "$APP/manage/"
printf '3.5.0-rc2-production-candidate\n' > "$APP/TRAINING_VERSION"; chmod 0644 "$APP/TRAINING_VERSION"
cp -a "$CONF" "$CONF.nc-new"; cat "$B/prepared/nginx.conf" > "$CONF.nc-new"; mv -f "$CONF.nc-new" "$CONF"
# Nginx was validated before stop. systemd creates RuntimeDirectory before ExecStartPre/ExecStart.
systemctl start ncitms-hub.service
systemctl start ncitms-portal.service
for i in {1..20}; do if curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8095/programs >/dev/null 2>&1; then break; fi; sleep 1; done
"$APP/manage/audit.sh"
# Record deployed code for explicit rollback checks.
(cd /; sha256sum opt/ncitms-hub/app.py opt/ncitms-hub/ncitms_training.py etc/ncitms-portal/nginx.conf > "$B/DEPLOYED-SHA256SUMS")
changed=0
echo '[PASS] Training Center aktif lokal.'
echo '===== STATUS INTEGRASI LAMA ====='
for s in cloudflared.service ncitms-sync.timer; do printf '%s: ' "$s"; systemctl is-active "$s" || true; done
HOST=$(sed -n 's/^NCITMS_HOST=//p' "$B/prepared/portal.env")
if body=$(curl -fsS --max-time 15 -H 'Cache-Control: no-cache' "https://$HOST/programs" 2>/dev/null) && [[ $body == *'Katalog program pelatihan'* ]]; then echo '[PASS] Katalog HTTPS publik tersedia'; else echo '[WARN] HTTPS publik belum terverifikasi; periksa Cloudflare dan browser.'; fi
echo "Admin Training Center: https://$HOST/admin/training"
echo 'Uji login Super Admin dan operator, form lama, slideshow, pencarian serta sertifikat melalui browser.'
