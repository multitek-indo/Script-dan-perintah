#!/bin/bash
set -Eeuo pipefail
umask 077
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
APP=/opt/ncitms-hub
F=$APP/ncitms_builder.py
S=ncitms-hub.service
[[ $EUID == 0 ]] || { echo 'Gunakan root'; exit 1; }
[[ $# == 0 || ( $# == 1 && $1 == --check ) ]] || { echo 'Usage: install.sh [--check]'; exit 1; }
(cd "$HERE"; sha256sum -c SHA256SUMS)
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
[[ -f $F && ! -L $F && -f $APP/ncitms_stats.py && ! -L $APP/ncitms_stats.py ]]
[[ $(systemctl show "$S" -p User --value) == ncitms-hub ]]
systemctl is-active --quiet "$S"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
python3 "$HERE/patch_builder.py" "$F" "$T/ncitms_builder.py"
python3 -m py_compile "$T/ncitms_builder.py"
if [[ ${1:-} == --check ]]; then echo 'PASS: baseline Hotfix 2/3 dan patch pageview kompatibel. Tidak ada perubahan.'; exit 0; fi
read -r -p 'Ketik PATCH4 untuk mengaktifkan kembali pageview: ' confirm
[[ $confirm == PATCH4 ]]
B=$(mktemp -d /var/backups/ncitms-stats-visits-XXXXXX)
cp -a "$F" "$B/ncitms_builder.py"
# Only replace the Builder; no changes to worker, timer, snapshot, configuration or database schema.
rollback(){
  rc=${1:-$?}; trap - ERR; set +e
  install -o root -g root -m 0644 "$B/ncitms_builder.py" "$F.restore" && mv -f "$F.restore" "$F"
  systemctl restart "$S"
  echo "STOP: rollback dicoba, backup $B; periksa status Hub."; exit "$rc"
}
trap rollback ERR
install -o root -g root -m 0644 "$T/ncitms_builder.py" "$F.new"
mv -f "$F.new" "$F"
systemctl restart "$S"
systemctl is-active --quiet "$S"
# Health check uses Training Center catalogue, not portal home (no artificial pageview).
code=000
for i in {1..15}; do
    code=$(curl --max-time 2 -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8096/programs 2>/dev/null) || true
    [[ $code == 200 ]] && break
    sleep 1
done
[[ $code == 200 ]] || rollback 1
trap - ERR
echo "PASS: pageview aktif, statistik respons tetap terpisah. Backup: $B"
