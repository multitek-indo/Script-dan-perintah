#!/usr/bin/env bash
set -Eeuo pipefail
[[ $(id -u) == 0 && $# == 1 ]]
exec 9>/run/lock/ncitms-appearance.lock; flock -n 9
B=$(realpath -- "$1"); [[ $B == /var/backups/ncitms-portal/builder-v3.2.1-* && -f $B/ncitms_builder.py ]]
MOD=/opt/ncitms-hub/ncitms_builder.py
cp -a "$MOD" "$B/before-rollback-$(date +%s).py"
cp -a "$B/ncitms_builder.py" "$MOD"
systemctl restart ncitms-hub.service
systemctl is-active ncitms-hub.service
echo 'Modul lama dipulihkan. Database tidak ditimpa; verifikasi portal.'
