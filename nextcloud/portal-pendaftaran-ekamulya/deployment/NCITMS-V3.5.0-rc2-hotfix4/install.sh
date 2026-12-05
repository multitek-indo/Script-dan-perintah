#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ $EUID == 0 ]] || { echo 'Jalankan sebagai root.'; exit 1; }
[[ $# == 0 && -t 0 ]] || { echo 'Gunakan terminal interaktif: sudo bash install.sh'; exit 1; }
(cd "$HERE"; sha256sum -c --quiet RELEASE-SHA256SUMS)
echo 'Kandidat migrasi kumulatif; perlu Nextcloud Snap + NCITMS Builder V3.4 baseline yang kompatibel.'
echo 'Backup di luar VPS dahulu. Tiap tahap memerlukan konfirmasi. Jangan jalankan ulang pada Hotfix 4 yang sudah terpasang.'
[[ -x /snap/bin/nextcloud.occ && -x /snap/bin/nextcloud.mysql-client ]] || { echo 'STOP: Nextcloud Snap tidak tersedia'; exit 1; }
[[ ! -e /opt/ncitms-submission-stats ]] || { echo 'STOP: statistik sudah terpasang; gunakan panduan upgrade tahap tersisa.'; exit 1; }
if [[ ! -e /opt/ncitms-hub/ncitms_training.py ]]; then
  bash "$HERE/hotfix1-migration/migrate.sh" --check
  bash "$HERE/hotfix1-migration/migrate.sh"
else
  echo 'Training Center sudah ada. Pastikan sebelumnya berasal dari migrasi RC2 Hotfix 1.'
  read -rp 'Ketik HF1-OK jika baseline telah diperiksa: ' ack; [[ $ack == HF1-OK ]]
fi
bash "$HERE/hotfix2/install.sh" --check
bash "$HERE/hotfix2/install.sh"
echo 'Lewati konfigurasi API Hotfix 2. Selanjutnya periksa tujuan tautan Nextcloud.'
bash "$HERE/hotfix3/install.sh" --check
bash "$HERE/hotfix3/install.sh"
bash "$HERE/hotfix4/install.sh" --check
bash "$HERE/hotfix4/install.sh"
systemctl is-active ncitms-hub.service ncitms-submission-stats.timer
python3 /opt/ncitms-submission-stats/local_sync.py check
systemctl status ncitms-submission-stats.timer --no-pager
printf '\nTahapan installer selesai. Verifikasi nama/tautan, pageview, submit aktual dan Training Center di browser.\n'
