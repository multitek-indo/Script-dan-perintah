# NCITMS V3.5.0 RC2 — Hotfix 4 (Separate visitor statistics)

This additive patch requires the exact Portal Builder baseline installed by Hotfix 2 and retained by Hotfix 3. It changes only `/opt/ncitms-hub/ncitms_builder.py`. It does not modify the Nextcloud worker, systemd sync timer, submission snapshot, form mappings, database schema, or Training Center. A short Hub restart is required.

## Semantics
- A successful public home route (`/` or `/index.html`, not maintenance mode) increments `builder_stats` kind `view`, fid 0 using the existing aggregate counter. Refresh, bots and repeat visits can increment the total. Not unique visitors. No new IP or cookie analytics.
- The analytics page displays today's visits and visits across the latest 90 calendar days including today, and a table of recorded dates (WIB). Historical view rows still in the database are reused. Existing retention cleanup remains unchanged (rows older than today minus 90 days are cleaned on traffic). Traffic while counting was disabled cannot be recovered from this table. Historical views can include earlier counting semantics.
- Form redirect clicks are not counted. The separate submission section remains based on Hotfix 3's verified local snapshot. Counts represent stored responses, not unique people. Snapshot error or stale data continues to show unverified.
- IMPORTANT: Actual preflight from this deployment showed portal PKBM ID 1 linked to Nextcloud LPK registration ID 1 (6 submissions) and portal LPK ID 2 linked to Nextcloud LPK consent ID 2 (0 submissions). This patch does not silently change those links or labels. Correct them using `Kelola formulir & tema` or the appropriate existing form management page. Verify with `python3 /opt/ncitms-submission-stats/local_sync.py check`, then let timer refresh. If no PKBM form exists in this Nextcloud instance, create the correct form or deactivate/remove the incorrect portal entry after verifying its purpose. Do not overwrite a valid LPK consent form.

## Installation (root)
```
mkdir -p -m 700 /root/ncitms-hotfix4
unzip /home/office/NCITMS-V3.5.0-RC2-Hotfix4-Visitor-Statistics.zip -d /root/ncitms-hotfix4/
cd /root/ncitms-hotfix4/NCITMS-Stats-Hotfix4
sha256sum -c SHA256SUMS
bash install.sh --check
```
Only if all checks pass: `bash install.sh` and enter `PATCH4`. The installer saves the original Builder in a private `/var/backups/ncitms-stats-visits-*` directory. It restarts Hub and checks the Training catalogue route without incrementing the pageview count. It attempts to restore the original code if restart or health check fails. It does not restart Nextcloud.

## Production verification
```
systemctl is-active ncitms-hub.service ncitms-submission-stats.timer
systemctl list-timers ncitms-submission-stats.timer --no-pager
journalctl -u ncitms-submission-stats.service -n 20 --no-pager
```
In Portal Builder > Statistik record current visits and responses. Open public home then reload analytics: visits should increment. Click form without submitting and reload analytics: responses remain unchanged. Submit a real test response then wait for sync timer (normally about 60 seconds): only the matching form's response count increases. Verify both portal links before testing registration. Concurrent traffic can change counts independently.

## Rollback
Use the exact backup directory printed by installer, not an arbitrary prior backup. Replace `BACKUP_DIRECTORY` with that path:
```
B=BACKUP_DIRECTORY
install -o root -g root -m 0644 "$B/ncitms_builder.py" /opt/ncitms-hub/ncitms_builder.py.restore &&
mv -f /opt/ncitms-hub/ncitms_builder.py.restore /opt/ncitms-hub/ncitms_builder.py &&
systemctl restart ncitms-hub.service
```
Only Builder code is restored. Visits already recorded remain in SQLite. No change to Hotfix 3 worker/timer.

## Test scope
71 checks passed in a temporary local HTTP/Nginx regression harness using the Hotfix 2 baseline patched by Hotfix 4, including pageview, click isolation, maintenance, preview and Training Center checks. 14 existing Hotfix 2 tests passed for the unchanged submission renderer. Production systemd installation and Nextcloud sync were not executed in this environment. See TEST-REPORT.txt. Baseline mismatch stops the installer; do not override that safeguard.
