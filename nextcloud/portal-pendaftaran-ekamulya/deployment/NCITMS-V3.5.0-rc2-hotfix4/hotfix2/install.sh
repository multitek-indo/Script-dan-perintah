#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
APP=/opt/ncitms-hub; WORK=/opt/ncitms-submission-stats; S=ncitms-submission-stats
[[ $EUID == 0 ]] || { echo 'Gunakan sudo'; exit 1; }
(cd "$HERE"; sha256sum -c --quiet SHA256SUMS)
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
[[ -f $APP/ncitms_builder.py && ! -L $APP/ncitms_builder.py ]]
[[ $(systemctl show ncitms-hub.service -p User --value) == ncitms-hub ]]
systemctl is-active --quiet ncitms-hub.service
for p in "$WORK" "$APP/ncitms_stats.py" /etc/$S /var/lib/$S /etc/systemd/system/$S.service /etc/systemd/system/$S.timer; do [[ ! -e $p && ! -L $p ]] || { echo "STOP: path sudah ada: $p"; exit 1; }; done
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
python3 "$HERE/patch_builder.py" "$APP/ncitms_builder.py" "$T/ncitms_builder.py"
python3 -m py_compile "$HERE/ncitms_stats.py" "$HERE/sync_stats.py"
if [[ ${1:-} == --check ]]; then echo 'PASS: baseline dan preflight'; exit 0; fi
read -r -p 'Ketik PATCH untuk menerapkan hotfix statistik: ' confirm; [[ $confirm == PATCH ]]
B=$(mktemp -d /var/backups/ncitms-stats-XXXXXX); cp -a "$APP/ncitms_builder.py" "$B/"
rollback_on_error(){ rc=${1:-$?}; trap - ERR; set +e; systemctl disable --now "$S.timer"; systemctl stop "$S.service"; install -o root -g root -m 0644 "$B/ncitms_builder.py" "$APP/ncitms_builder.py.restore"; mv -f "$APP/ncitms_builder.py.restore" "$APP/ncitms_builder.py"; systemctl restart ncitms-hub.service; echo "STOP: restore kode dicoba; backup $B; cek status service dan sisa path sebelum ulang"; exit "$rc"; }
trap rollback_on_error ERR
install -d -m 0700 "$WORK" /etc/$S
install -d -o root -g ncitms-hub -m 0750 /var/lib/$S
install -m 0600 "$HERE/sync_stats.py" "$HERE/ncitms_stats.py" "$WORK/"
install -o root -g root -m 0644 "$HERE/ncitms_stats.py" "$APP/ncitms_stats.py"
install -o root -g root -m 0644 "$T/ncitms_builder.py" "$APP/ncitms_builder.py.new"; mv -f "$APP/ncitms_builder.py.new" "$APP/ncitms_builder.py"
install -m 0644 "$HERE/$S.service" "$HERE/$S.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl restart ncitms-hub.service
systemctl is-active --quiet ncitms-hub.service
# Public path should return 200 or maintenance 503; no public network needed.
code=000
for i in {1..15}; do
  code=$(curl --max-time 2 -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8096/ 2>/dev/null) || true
  [[ $code == 200 || $code == 503 ]] && break
  sleep 1
done
[[ $code == 200 || $code == 503 ]] || rollback_on_error 1
trap - ERR
echo "PASS: patch kode; backup $B. Konfigurasikan API sebelum mengaktifkan timer."
