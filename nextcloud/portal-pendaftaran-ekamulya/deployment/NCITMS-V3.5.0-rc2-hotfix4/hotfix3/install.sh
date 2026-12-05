#!/bin/bash
set -Eeuo pipefail
umask 077
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
W=/opt/ncitms-submission-stats
S=ncitms-submission-stats
U=/etc/systemd/system/$S.service
V=/var/lib/$S/snapshot.json
[[ $EUID == 0 ]] || { echo 'Gunakan root'; exit 1; }
(cd "$HERE"; sha256sum -c SHA256SUMS)
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
[[ -f $W/sync_stats.py && -f $W/ncitms_stats.py && -f $U && -f /etc/systemd/system/$S.timer && ! -e $W/local_sync.py ]]
[[ -x /snap/bin/nextcloud.occ && -x /snap/bin/nextcloud.mysql-client ]]
[[ $(systemctl show ncitms-hub.service -p User --value) == ncitms-hub ]]
[[ $(stat -c '%u:%a' "$W") == 0:700 ]]
# Do not import files from writable working directory; installed Hotfix 2 is root-only.
PYTHONPATH="$W" PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 "$HERE/local_sync.py" check
if [[ ${1:-} == --check ]]; then echo 'PASS: pemeriksaan lokal (cek kecocokan judul sebelum instalasi)'; exit 0; fi
[[ $# == 0 ]]
read -r -p 'Pastikan judul yang cocok benar. Ketik PATCH3 untuk memasang: ' c; [[ $c == PATCH3 ]]
B=$(mktemp -d /var/backups/ncitms-stats-local-XXXXXX)
cp -a "$U" "$B/"
if [[ -f $V ]]; then cp -a "$V" "$B/snapshot.json"; fi
systemctl is-enabled --quiet "$S.timer" && touch "$B/timer-enabled" || true
systemctl is-active --quiet "$S.timer" && touch "$B/timer-active" || true
rollback(){
  rc=$?; trap - ERR; set +e
  systemctl disable --now "$S.timer"; systemctl stop "$S.service"
  cp -a "$B/$S.service" "$U"; rm -f "$W/local_sync.py"
  if [[ -f $B/snapshot.json ]]; then cp -a "$B/snapshot.json" "$V"; else rm -f "$V"; fi
  systemctl daemon-reload
  [[ ! -f $B/timer-enabled ]] || systemctl enable "$S.timer"
  [[ ! -f $B/timer-active ]] || systemctl start "$S.timer"
  echo "STOP: rollback dicoba; backup $B; periksa status"; exit "$rc"
}
trap rollback ERR
systemctl disable --now "$S.timer"
systemctl stop "$S.service"
install -o root -g root -m 0600 "$HERE/local_sync.py" "$W/local_sync.py"
install -o root -g root -m 0644 "$HERE/$S.service" "$U"
systemctl daemon-reload
systemctl start "$S.service"
systemctl enable --now "$S.timer"
systemctl is-active --quiet "$S.timer"
trap - ERR
echo "PASS: sinkronisasi lokal aktif. Backup: $B"
