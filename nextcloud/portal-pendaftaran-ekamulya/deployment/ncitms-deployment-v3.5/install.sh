#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ $EUID == 0 && -t 0 ]] || { echo 'Jalankan sudo bash install.sh dari terminal interaktif.'; exit 1; }
[[ $(ps -p 1 -o comm=) == systemd ]] || { echo 'STOP: memerlukan VPS dengan systemd.'; exit 1; }
for c in /usr/bin/python3 /usr/sbin/nginx /usr/sbin/runuser; do [[ -x $c ]] || { echo "STOP: dependensi $c belum tersedia"; exit 1; }; done
for c in ss curl flock systemctl useradd; do command -v "$c" >/dev/null; done
/usr/bin/python3 -c 'from PIL import Image; from zoneinfo import ZoneInfo; ZoneInfo("Asia/Jakarta")'
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
for p in /opt/ncitms-hub /var/lib/ncitms-hub /etc/ncitms-portal /etc/systemd/system/ncitms-{hub,portal,backup}.service /etc/systemd/system/ncitms-backup.timer; do [[ ! -e $p && ! -L $p ]] || { echo "STOP: $p sudah ada; fresh install tidak menimpa sistem lama."; exit 1; }; done
for unit in ncitms-hub.service ncitms-portal.service ncitms-backup.service ncitms-backup.timer; do [[ $(systemctl show "$unit" -p LoadState --value) == not-found ]] || { echo "STOP: unit $unit sudah tersedia"; exit 1; }; done
! getent passwd ncitms-hub >/dev/null && ! getent group ncitms-hub >/dev/null || { echo 'STOP: user/group ncitms-hub sudah ada'; exit 1; }
for port in 8095 8096; do [[ -z $(ss -H -ltn "sport = :$port") ]] || { echo "STOP: port $port digunakan"; exit 1; }; done
read -rp 'Nama lembaga: ' NAME
read -rp 'Domain portal (tanpa https://): ' HOST
read -rp 'Domain Nextcloud HTTPS (tanpa https://): ' NC
/usr/bin/python3 - "$NAME" "$HOST" "$NC" <<'PY'
import re,sys
n,h,c=sys.argv[1:];pat=r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
if not 1<=len(n)<=100 or any(not (x.isalnum() or x in ' .,_()-&') for x in n) or not all(re.fullmatch(pat,x) for x in (h,c)) or h==c:sys.exit('STOP: nama/domain tidak valid (domain DNS huruf kecil, terpisah).')
PY
read -rp 'Aktifkan backup harian? [Y/n]: ' AUTO
read -rp 'Ketik INSTALL untuk membuat instance baru: ' ACK
[[ $ACK == INSTALL ]] || exit 1
created=0
finish(){ rc=$?; if ((rc && created)); then systemctl disable --now ncitms-backup.timer ncitms-portal.service ncitms-hub.service 2>/dev/null || true; echo '[FAIL] Instalasi parsial ditinggalkan untuk diagnosis, tidak dihapus otomatis.'; fi; }
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
created=1
useradd --system --user-group --no-create-home --shell /usr/sbin/nologin ncitms-hub
install -d -m 0755 /opt/ncitms-hub /opt/ncitms-hub/manage
install -d -m 0700 -o ncitms-hub -g ncitms-hub /var/lib/ncitms-hub
install -d -m 0750 -o root -g ncitms-hub /etc/ncitms-portal
install -m 0644 "$HERE"/src/*.py /opt/ncitms-hub/
install -m 0644 "$HERE/VERSION" /opt/ncitms-hub/DEPLOYMENT_VERSION
install -m 0755 "$HERE"/{backup,restore,audit}.sh /opt/ncitms-hub/manage/
install -m 0644 "$HERE/tools/backupdb.py" /opt/ncitms-hub/manage/
printf 'NCITMS_NAME="%s"\nNCITMS_HOST=%s\nNCITMS_NEXTCLOUD=%s\n' "$NAME" "$HOST" "$NC" > /etc/ncitms-portal/portal.env
chown root:ncitms-hub /etc/ncitms-portal/portal.env; chmod 0640 /etc/ncitms-portal/portal.env
/usr/bin/python3 "$HERE/tools/render-nginx.py" "$HOST" /run/ncitms-portal > /etc/ncitms-portal/nginx.conf
chown root:ncitms-hub /etc/ncitms-portal/nginx.conf; chmod 0640 /etc/ncitms-portal/nginx.conf
/usr/sbin/runuser --pty -u ncitms-hub -- env NCITMS_HOST="$HOST" NCITMS_NEXTCLOUD="$NC" NCITMS_NAME="$NAME" /usr/bin/python3 /opt/ncitms-hub/app.py init
install -m 0644 "$HERE"/systemd/* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now ncitms-hub.service ncitms-portal.service
for i in {1..20}; do if body=$(curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8095/ 2>/dev/null) && [[ $body == *'content="NCITMS-BUILDER-3.4"'* ]]; then break; fi; sleep 1; done
/opt/ncitms-hub/manage/audit.sh
if [[ ${AUTO,,} != n && ${AUTO,,} != no ]]; then systemctl enable --now ncitms-backup.timer; fi
created=0
printf '\n[PASS] Portal lokal siap. Atur HTTPS untuk %s ke http://127.0.0.1:8095. Login memerlukan HTTPS.\n' "$HOST"
echo 'Forms–Tables sync belum dikonfigurasi. Tambahkan link publik Forms melalui dashboard.'
