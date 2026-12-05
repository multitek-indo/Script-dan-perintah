#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]]
if [[ ${1:-} == list ]]; then
    find /var/backups/ncitms-portal -maxdepth 1 -type d -name 'PORTABLE-*' -printf '%TY-%Tm-%Td %TH:%TM %f\n' | sort -r
    exit 0
fi
[[ $# == 0 ]] || { echo 'Usage: backup.sh [list]'; exit 1; }
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
HELPER="$HERE/backupdb.py"; [[ -f $HELPER ]] || HELPER="$HERE/tools/backupdb.py"
install -d -m 0700 /var/backups/ncitms-portal
T=$(mktemp -d /var/backups/ncitms-portal/PORTABLE-$(date +%Y%m%d-%H%M%S)-XXXXXX)
/usr/bin/python3 "$HELPER" snapshot /var/lib/ncitms-hub/hub.sqlite3 "$T" /opt/ncitms-hub/manage/portal.env
chmod 0600 "$T"/*
echo "[PASS] Backup data portal: $T (simpan di lokasi privat)"
