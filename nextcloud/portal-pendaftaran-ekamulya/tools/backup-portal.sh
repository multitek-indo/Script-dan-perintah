#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $(id -u) == 0 ]] || { echo 'Gunakan sudo'; exit 1; }
DB=/var/lib/ncitms-hub/hub.sqlite3
[[ -f "$DB" && -d /opt/ncitms-hub && -d /etc/ncitms-portal ]]
exec 9>/run/lock/ncitms-appearance.lock
flock -n 9
install -d -m 0700 /var/backups/ncitms-portal
TARGET=$(mktemp -d "/var/backups/ncitms-portal/MANUAL-$(date +%Y%m%d-%H%M%S)-XXXXXX")
trap 'echo "[FAIL] Backup belum lengkap: $TARGET"' ERR
python3 - "$DB" "$TARGET/hub.sqlite3" <<'PY'
import sqlite3,sys
from pathlib import Path
from contextlib import closing
with closing(sqlite3.connect(Path(sys.argv[1]).as_uri()+'?mode=ro',uri=True,timeout=30)) as s, closing(sqlite3.connect(sys.argv[2])) as d:
    s.backup(d)
    if list(d.execute('PRAGMA integrity_check')) != [('ok',)]: raise SystemExit('Integrity check failed')
print('[PASS] SQLite backup')
PY
tar --exclude='*.sqlite3*' --exclude='__pycache__' -czf "$TARGET/application.tar.gz" -C /opt ncitms-hub
tar -czf "$TARGET/portal-config.tar.gz" -C /etc ncitms-portal
for s in ncitms-hub.service ncitms-portal.service; do systemctl cat "$s" > "$TARGET/$s.txt"; done
{ date -Is; stat -c '%n owner=%U group=%G mode=%a' "$DB" "$(dirname "$DB")" /opt/ncitms-hub /etc/ncitms-portal; } > "$TARGET/backup-info.txt"
tar -tzf "$TARGET/application.tar.gz" >/dev/null
tar -tzf "$TARGET/portal-config.tar.gz" >/dev/null
(cd "$TARGET"; sha256sum hub.sqlite3 application.tar.gz portal-config.tar.gz *.service.txt backup-info.txt > SHA256SUMS; sha256sum -c SHA256SUMS)
echo "[PASS] Backup portal: $TARGET"
