# Troubleshooting Nextcloud Snap: Talk gagal mengirim foto/video akibat Notifications 8.0.1

> **Runbook & postmortem insiden** | v1.0 | 2 Desember 2026 (WIB)
>
> **Status kasus:** pemulihan operasional berhasil; mitigasi Activity masih berlaku; perbaikan upstream belum terpasang pada saat audit terakhir.
>
> **Target:** foto, video, dan push notification Talk tetap berfungsi tanpa restart berkala atau perubahan storage.

## Daftar isi

1. [Lingkungan dan ruang lingkup](#1-lingkungan-dan-ruang-lingkup)
2. [Gejala dan kronologi](#2-gejala-dan-kronologi)
3. [Audit awal](#3-audit-awal)
4. [Analisis akar masalah](#4-analisis-akar-masalah)
5. [Audit kompatibilitas Notifications](#5-audit-kompatibilitas-notifications)
6. [Pemulihan yang berhasil: Recovery V6](#6-pemulihan-yang-berhasil-recovery-v6)
7. [Validasi fungsional dan rollback](#7-validasi-fungsional-dan-rollback)
8. [Watchdog Stable Guard V7](#8-watchdog-stable-guard-v7)
9. [Monitoring timeout PHP](#9-monitoring-timeout-php)
10. [Audit akhir dan hasil](#10-audit-akhir-dan-hasil)
11. [Perbaikan permanen](#11-perbaikan-permanen)
12. [FAQ dan referensi](#12-faq-dan-referensi)

## 1. Lingkungan dan ruang lingkup

Dokumentasi ini berasal dari penanganan insiden Nextcloud Office pada 2 Desember 2026. Nama domain, alamat jaringan internal, nama pengguna, nama grup dan token percakapan disamarkan agar dokumen dapat dipublikasikan. Ganti `cloud.example.com` dengan domain Nextcloud yang benar sebelum menjalankan script yang menggunakan domain tersebut.

| Komponen | Konfigurasi saat insiden |
|---|---|
| Nextcloud Server | 35.0.3.2 (35.0.3) |
| Snap | 35.0.3snap3, revisi 54993, latest/stable |
| Nextcloud Talk (`spreed`) | 25.0.8 |
| Talk Android | 25.1.1 (dari log) |
| Notifications | 8.0.1 |
| Activity | 8.0.0 |
| Admin Audit | 2.0.0 |
| WebDAV | 2.0.1 |
| Files Sharing | 2.0.1 |
| Akses publik | Cloudflare Tunnel |
| Storage | NFS v4.2, read/write |
| Data directory | `/var/snap/nextcloud/common/nextcloud/data` |
| Marker data | `.ncdata` |
| Cache / locking | APCu / Redis (Unix socket) |
| Sistem service | systemd, tanpa Docker |

**Prasyarat:** administrator berwenang, akses SSH/sudo, Bash, Python 3, curl, util-linux, snapd, systemd. Jalankan pada host Nextcloud, bukan host NFS. Script audit mengumpulkan informasi lokal dan tidak sengaja mengubah konfigurasi aplikasi; perintah OCC dapat menimbulkan catatan audit. Simpan hasil audit secara privat; jangan unggah log mentah ke GitHub.

> [!WARNING]
> Jangan menjalankan semua blok sekaligus. Audit dahulu, cocokkan gejala dan versi, kemudian jalankan mitigasi yang relevan. Script dalam runbook ini merupakan penyusunan ulang dari langkah yang digunakan pada insiden, dengan pengaman dan penyamaran tambahan. Versi generik script diperiksa sintaks Bash, tetapi tidak dieksekusi terhadap server produksi. Perintah yang mengubah aplikasi diberi label tersendiri.

## 2. Gejala dan kronologi

- Pesan teks Talk dapat berfungsi, tetapi foto dan video gagal terkirim atau request attachment berhenti tanpa respons sukses.
- Status HTTP, DNS, Redis, Apache, PHP-FPM dan storage masih terlihat normal pada audit awal.
- Log menunjukkan beberapa file video berhasil diunggah dan disimpan, termasuk proses `MOVE` chunk dan pencatatan filecache. Hal ini tidak membuktikan pesan attachment berhasil diterima pengguna lain.
- Request `POST .../chat/<TOKEN>/attachment` kemudian mengalami timeout atau pembatalan koneksi.

| Tahap | Hasil aktual |
|---|---|
| Audit V2, sekitar 07.47 WIB | Storage dan service aktif; ditemukan signature PHP fatal timeout |
| Mitigasi V3, sekitar 07.56 WIB | Notifications 8.0.1 berhasil dinonaktifkan tanpa restart |
| Cek update dan pengaktifan ulang Notifications | Tidak ada update Snap; foto kembali gagal ketika Notifications aktif |
| Audit V5 | Notifications bawaan Snap pada SquashFS read-only; tidak ada update aplikasi terpisah |
| Recovery V6 | Notifications tetap aktif, Activity dinonaktifkan; operator mengonfirmasi foto, video dan notifikasi lancar |
| Stable Guard V7, 08.17 WIB | Instalasi dan pemeriksaan langsung berhasil |
| Audit akhir, 08.22 WIB | Lima timer aktif, semua status eksekusi yang dilaporkan sukses; belum ada update Snap |

Mitigasi V4/V6 menggunakan hipotesis yang sama, yaitu mengisolasi Activity. Hasil keberhasilan yang dikonfirmasi adalah V6. V2 Repair yang mengubah chunk tidak menjadi solusi kasus ini dan tidak perlu dijalankan.

## 3. Audit awal

### 3.1 Infrastruktur dan konfigurasi (read-only)

```bash
sudo bash <<'AUDIT'
export LC_ALL=C TZ=Asia/Jakarta SYSTEMD_PAGER=cat
DOMAIN='cloud.example.com' # GANTI dengan domain sebenarnya
occ() { timeout 25 nextcloud.occ "$@"; }

echo '=== IDENTITAS DAN VERSI ==='
date; hostname; uptime
snap list nextcloud
occ status
snap services nextcloud
systemctl is-active cloudflared
systemctl --failed --no-pager

echo '=== STORAGE ==='
DATA="$(occ config:system:get datadirectory)"
if [ -n "$DATA" ]; then
    findmnt -T "$DATA"
    timeout 10 df -hT "$DATA"
    timeout 10 df -i "$DATA"
    if timeout 8 test -f "$DATA/.ncdata"; then
        echo 'PASS: .ncdata'
    elif timeout 8 test -f "$DATA/.ocdata"; then
        echo 'PASS: .ocdata (marker lama)'
    else
        echo 'WARNING: marker tidak ditemukan atau storage tidak merespons'
    fi
fi
nfsstat -m 2>/dev/null || true
free -h
nproc
vmstat 1 3

echo '=== APLIKASI ==='
occ app:list
for KEY in memcache.local memcache.distributed memcache.locking filelocking.enabled files.chunked_upload.max_size; do
    echo "--- $KEY ---"
    occ config:system:get "$KEY"
done
occ config:system:get redis host
snap get nextcloud php

echo '=== HTTP DAN DNS ==='
for ENDPOINT in /status.php /remote.php/dav/ /ocs/v2.php/cloud/capabilities; do
    curl -sS --max-time 15 -o /dev/null \
        -w "$ENDPOINT HTTP=%{http_code} TIME=%{time_total}s\n" \
        "https://$DOMAIN$ENDPOINT"
done
curl -fsS --max-time 15 "https://$DOMAIN/status.php"; echo
getent ahostsv4 "$DOMAIN"

echo '=== WATCHDOG ==='
systemctl list-timers --all --no-pager | grep -Ei 'nextcloud|nc-|talk|watchdog|recovery'
for NAME in nc-boot-recovery nc-dns-watchdog nc-talk-watchdog nc-talk-bug-guard nc-office-stable-guard; do
    systemctl show "$NAME.service" -p Result -p ExecMainStatus -p ActiveState
    journalctl -u "$NAME.service" -n 15 --no-pager
 done

echo '=== PHP WORKERS ==='
ps -eo pid,ppid,stat,etime,time,pcpu,pmem,comm --sort=-pcpu | grep -E 'php-fpm|PID' | head -25

echo '=== KERNEL ==='
journalctl -k --since '24 hours ago' --no-pager | grep -Ei 'nfs|not responding|stale|oom|out of memory|I/O error' | tail -40
AUDIT
```

Interpretasi: HTTP 200 pada `status.php` hanya membuktikan endpoint status merespons. HTTP 401 pada DAV tanpa kredensial adalah lazim; HTTP 412 pada OCS tanpa header/konteks yang sesuai tidak membuktikan Sharing API rusak. Nilai konfigurasi OCC yang kosong bisa berarti default, bukan otomatis fitur nonaktif. `timeout` membantu membatasi pemeriksaan tetapi I/O NFS yang terblokir di kernel dapat tetap tertahan; jangan memaksa unmount saat pengguna bekerja.

### 3.2 Audit log upload dan attachment (lokal; berpotensi sensitif)

Jalankan segera setelah satu pengujian foto/video kecil dengan akun dan percakapan uji. Catat waktu, jangan mengirim ulang file yang sama berulang kali.

```bash
sudo bash <<'LOGS'
export TZ=Asia/Jakarta SYSTEMD_PAGER=cat
umask 077
DATA="$(timeout 20 nextcloud.occ config:system:get datadirectory)"
NCLOG="$(timeout 20 nextcloud.occ config:system:get logfile 2>/dev/null || true)"
if [ -z "$NCLOG" ] && [ -n "$DATA" ]; then NCLOG="$DATA/nextcloud.log"; fi
if [ -n "$NCLOG" ] && [ -f "$NCLOG" ]; then
    timeout 15 tail -n 10000 "$NCLOG" | grep -Ei 'attachment|chunk|upload|filecache|notifications|activity|locked|permission denied|storage unavailable|spreed' | tail -100
fi
for LOG in /var/snap/nextcloud/current/logs/php_errors.log \
           /var/snap/nextcloud/current/logs/php-fpm_errors.log \
           /var/snap/nextcloud/current/logs/apache_errors.log; do
    if [ -f "$LOG" ]; then echo "=== $LOG ==="; tail -n 40 "$LOG"; fi
done
journalctl -u cloudflared --since '15 minutes ago' --no-pager \
    | grep -Ei 'attachment|context canceled|timeout|502|504|413' | tail -40
LOGS
```

Jangan publikasikan output mentah: log dapat mengandung IP, nama pengguna, nama file, URL internal, ID file dan token percakapan. Korelasikan waktu UTC pada log dengan WIB (UTC+7). Audit filecache level 1 seperti `Cache entry removed` setelah penggabungan chunk bukan dengan sendirinya kesalahan.

### 3.3 Bukti yang ditemukan dalam kasus ini

Potongan disamarkan, bukan reproduksi lengkap log:

```text
PUT /remote.php/dav/uploads/<USER>/<UPLOAD-ID>/<CHUNK>
MOVE /remote.php/dav/uploads/<USER>/<UPLOAD-ID>/.file
File ... created/written: /<USER>/files/Talk/<CHAT>/Draft/<FILE>.mp4
POST /ocs/v2.php/apps/spreed/api/v1/chat/<TOKEN>/attachment
PHP Fatal error: Maximum execution time of 3600 seconds exceeded
in /snap/nextcloud/54993/htdocs/lib/public/Util.php on line 608
AH01075: Error dispatching request ... (polling)
Request failed ... context canceled ... /attachment
```

Signature yang sama muncul pada baris 608 dan 609. Contoh kejadian timeout tercatat pada 29 November, 1 Desember dan 2 Desember 2026. Audit awal menunjukkan NFS read/write, kapasitas tersedia sekitar 240 G, RAM tersedia sekitar 8,5 GiB, dan endpoint publik merespons sekitar 0,186 detik. Tidak ada bukti bahwa menaikkan limit PHP atau mengubah chunk akan memperbaiki infinite loop ini.

## 4. Analisis akar masalah

```mermaid
flowchart TD
    A[Upload media Talk] --> B[WebDAV dan penggabungan chunk]
    B --> C[File tersimpan pada NFS]
    C --> D[Finalisasi attachment]
    D --> E[Proses notifikasi]
    E --> F{Budget payload push negatif?}
    F -->|Ya, pada kode terdampak| G[PHP infinite loop / timeout]
    F -->|Tidak| H[Respons normal]
    G --> I[Klien dapat melaporkan gagal]
```

Diagram adalah model diagnosis, bukan trace lengkap setiap request. Berdasarkan [issue #3598](https://github.com/nextcloud/notifications/issues/3598), perhitungan sisa ruang payload push dapat menjadi negatif sebelum pemotongan subjek. Fungsi `OCP\\Util::shortenMultibyteString()` kemudian dapat berulang tanpa akhir. URL dan metadata lain dapat memicu kondisi ini.

Pada host ini, audit source menunjukkan langsung perhitungan `$maxDataLength` sebelum pemanggilan fungsi pemotong, tanpa guard untuk nilai nonpositif. Backport [PR #3607](https://github.com/nextcloud/notifications/pull/3607) menambahkan penanganan URL dan guard tersebut. PR digabung pada 16 November 2026 dengan milestone Nextcloud 35.0.4.

**Kesimpulan diagnosis:** bukti versi, signature timeout, source dan pengujian isolasi sangat mendukung bug Notifications sebagai penyebab. Activity merupakan pemicu yang berhasil diisolasi pada insiden ini, bukan bukti bahwa semua instalasi yang terdampak pasti dipicu Activity. Tidak tersedia stack trace lengkap yang menghubungkan setiap kegagalan dengan satu notifikasi tertentu. Aplikasi lain juga dapat menghasilkan payload terlalu panjang.

## 5. Audit kompatibilitas Notifications

```bash
sudo bash <<'COMPAT'
set -e
export TZ=Asia/Jakarta SYSTEMD_PAGER=cat
nextcloud.occ status
snap list nextcloud
nextcloud.occ config:app:get notifications installed_version
APP="$(nextcloud.occ app:getpath notifications)"
findmnt -T "$APP" -o TARGET,SOURCE,FSTYPE,OPTIONS
grep -E '<version>|<nextcloud' "$APP/appinfo/info.xml"
grep -n -B 10 -A 25 'maxDataLength =' "$APP/lib/Push.php" || true
if grep -Fq 'if ($maxDataLength <= 0)' "$APP/lib/Push.php" \
    && grep -Fq "unset(\$data['link']);" "$APP/lib/Push.php"; then
    echo 'Patch signature ditemukan; tetap verifikasi versi dan pengujian'
else
    echo 'Patch signature tidak ditemukan; cek diff upstream'
fi
timeout 90 nextcloud.occ app:update --showonly
snap refresh --list
COMPAT
```

Hasil pada 2 Desember 2026: app path `/snap/nextcloud/current/htdocs/apps/notifications`, SquashFS `ro`, kompatibilitas min/max 35, Notifications 8.0.1. Hanya update Calendar dan Deck yang ditampilkan, bukan Notifications. Snap stable juga tidak menawarkan update. Pemeriksaan signature adalah heuristik, bukan sertifikasi patch; implementasi berikutnya dapat menggunakan bentuk kode berbeda.

Jangan memaksa downgrade aplikasi inti, mengedit SquashFS, bind-mount source modifikasi, menggunakan channel edge/beta pada produksi, atau menghapus registrasi push pengguna demi mengatasi bug ini.

## 6. Pemulihan yang berhasil: Recovery V6

### 6.1 Mitigasi awal (opsional, bukan konfigurasi akhir)

Bila diperlukan untuk mengisolasi Notifications dalam jendela pengujian yang disetujui, administrator dapat menjalankan `sudo nextcloud.occ app:disable notifications`. Tindakan ini dapat mengganggu push, notifikasi web dan panggilan Talk. Jangan mempertahankannya sebagai konfigurasi akhir bila push diperlukan. Pengaktifan ulang pada versi terdampak saja tidak memperbaiki masalah. Pada kasus ini, operator sudah membuktikan bahwa gangguan muncul kembali setelah aplikasi tersebut diaktifkan.

### 6.2 Mitigasi terarah (mengubah status aplikasi)

> [!IMPORTANT]
> Menonaktifkan Activity dapat menghentikan pencatatan aktivitas baru pada riwayat Activity dan notifikasi yang berasal dari aplikasi tersebut. Admin Audit tetap aktif, tetapi bukan pengganti seluruh fitur Activity. Riwayat yang terlewat selama mitigasi tidak dijamin dapat direkonstruksi. Dapatkan persetujuan operasional sebelum menjalankan. Script tidak menghapus data, tidak mengubah NFS, dan tidak me-restart service.

Script generik berikut mempertahankan target V6, dengan validasi instance dan versi serta snapshot status aplikasi. Ini bukan backup database penuh. Ganti domain contoh.

```bash
sudo bash <<'REPAIR'
set -Eeuo pipefail
export TZ=Asia/Jakarta SYSTEMD_PAGER=cat
umask 077
DOMAIN='cloud.example.com' # GANTI
BACKUP="/var/backups/nc-notifications-v6/$(date +%Y%m%d-%H%M%S)"
occ() { timeout 30 nextcloud.occ "$@"; }
exec 9>/run/nc-talk-repair-v6.lock
flock -n 9 || { echo 'STOP: repair lain sedang berjalan'; exit 1; }
DOMAINS="$(occ config:system:get trusted_domains)"
grep -Fxq "$DOMAIN" <<< "$DOMAINS" || { echo 'STOP: instance salah'; exit 1; }
occ status --output=json | python3 -c 'import json,sys; s=json.load(sys.stdin); assert s.get("installed") and not s.get("maintenance") and not s.get("needsDbUpgrade"); print("PASS: ready")'
VERSION="$(occ config:app:get notifications installed_version)"
[ "$VERSION" = '8.0.1' ] || { echo 'STOP: versi berbeda; diagnosis ulang'; exit 1; }
mkdir -p "$BACKUP"
occ app:list --output=json > "$BACKUP/apps-before.json"
occ status > "$BACKUP/status-before.txt"
snap list nextcloud > "$BACKUP/snap-before.txt"
date -Is > "$BACKUP/test-start.txt"
# Isolasi pemicu sebelum mengaktifkan Notifications.
if python3 -c 'import json,sys; sys.exit(0 if "activity" in json.load(open(sys.argv[1]))["enabled"] else 1)' "$BACKUP/apps-before.json"; then
    occ app:disable activity
fi
occ app:enable notifications
occ app:list --output=json | python3 -c '
import json,sys
a=json.load(sys.stdin)["enabled"]
for app in ["notifications","spreed","dav","files_sharing","admin_audit"]:
    assert app in a, app+" not enabled"
    print("PASS:",app,"enabled")
assert "activity" not in a
print("PASS: Activity isolated")
'
curl -fsS --max-time 15 "https://$DOMAIN/status.php"; echo
echo "Status snapshot: $BACKUP"
echo 'MITIGATION APPLIED; TEST PHOTO, VIDEO AND PUSH NOW'
REPAIR
```

Jika script berhenti setelah perubahan aplikasi, baca snapshot dan periksa status aktual sebelum memutuskan rollback. Jangan menjalankan ulang tanpa memahami tahap yang gagal. Pada insiden asli, Notifications sudah aktif ketika Activity dinonaktifkan; urutan pada versi generik dibuat lebih aman agar Activity diisolasi terlebih dahulu.

## 7. Validasi fungsional dan rollback

Lakukan pengujian dari dua akun/perangkat yang berwenang, dengan percakapan uji dan penerima yang benar. Periksa file dan pesan attachment, bukan hanya upload progress. Uji push saat aplikasi penerima berada di background.

- [x] Foto berhasil dikirim (dikonfirmasi operator pada V6).
- [x] Video berhasil dikirim (dikonfirmasi operator pada V6).
- [x] Notifikasi berfungsi (dikonfirmasi operator pada V6).
- [ ] Uji foto JPG/PNG dari Android dan browser secara terpisah.
- [ ] Uji percakapan pribadi dan grup, penerima dapat membuka attachment.
- [ ] Uji video 5–10 MB dan 30–50 MB, lalu lebih besar bila dibutuhkan.
- [ ] Uji notifikasi panggilan serta notifikasi pesan di background secara terpisah.
- [ ] Periksa file duplikat dan log timeout baru; amati selama periode penggunaan normal.

Checklist yang belum dicentang adalah pengujian lanjutan; tidak ada bukti terpisah bahwa masing-masing telah lulus. Bila file sudah muncul di Files, periksa sebelum mengulang kirim untuk menghindari duplikasi. Hindari restart PHP-FPM apabila ada upload aktif; worker lama yang terjebak perlu ditangani pada jendela maintenance jika terbukti mengganggu layanan.

### Rollback status Activity

Jika isolasi gagal atau setelah patch resmi terverifikasi, kembalikan Activity (hanya jika sebelumnya memang aktif):

```bash
sudo nextcloud.occ app:enable activity
sudo nextcloud.occ app:list
```

**Risiko:** pada versi rentan, rollback ini dapat memicu kembali kegagalan. Jika terjadi, nonaktifkan Activity kembali, pertahankan Notifications, dan lakukan audit. Tidak ada jaminan bahwa pengaktifan Activity akan memulihkan riwayat yang tidak tercatat saat aplikasi nonaktif.

## 8. Watchdog Stable Guard V7

Watchdog memonitor baseline yang telah bekerja: Notifications dan Talk aktif, Activity nonaktif, source Notifications tidak berubah, service inti berjalan, storage sesuai baseline, dan status publik normal. Ia **tidak memperbaiki otomatis**, tidak memaksa perubahan status aplikasi, dan tidak membuktikan pengiriman media end-to-end.

Installer berikut merupakan adaptasi V7 untuk penggunaan ulang, dengan pengecekan tambahan revisi Snap dan sumber mount NFS serta perlindungan agar baseline lama tidak tertimpa. Pada host yang sudah memasang V7, jangan instal ulang hanya untuk mengikuti dokumentasi ini; gunakan perintah monitoring di bawah. Jika ingin mengganti versi watchdog, tinjau file lama dan backup terlebih dahulu.

```bash
sudo bash <<'INSTALL'
set -Eeuo pipefail
export LC_ALL=C TZ=Asia/Jakarta
umask 077
DOMAIN='cloud.example.com' # GANTI
STATE='/var/lib/nc-office-stable-guard'
DOMAINS="$(timeout 25 nextcloud.occ config:system:get trusted_domains)"
grep -Fxq "$DOMAIN" <<< "$DOMAINS" || { echo 'STOP: instance salah'; exit 1; }
for PATHNAME in "$STATE" /usr/local/sbin/nc-office-stable-guard \
    /etc/systemd/system/nc-office-stable-guard.service \
    /etc/systemd/system/nc-office-stable-guard.timer; do
    [ ! -e "$PATHNAME" ] || { echo "STOP: sudah ada $PATHNAME; jangan timpa baseline"; exit 1; }
done
APPS="$(timeout 25 nextcloud.occ app:list --output=json)"
printf '%s' "$APPS" | python3 -c '
import json,sys
a=json.load(sys.stdin)["enabled"]
assert "activity" not in a
assert a.get("notifications")=="8.0.1"
for app in ["spreed","dav","files_sharing","admin_audit"]: assert app in a, app
'
DATA="$(timeout 25 nextcloud.occ config:system:get datadirectory)"
[ -n "$DATA" ]
FSTYPE="$(findmnt -n -o FSTYPE -T "$DATA")"
case "$FSTYPE" in nfs|nfs4) ;; *) echo 'STOP: bukan NFS'; exit 1;; esac
SOURCE="$(findmnt -n -o SOURCE -T "$DATA")"
[ -n "$SOURCE" ]
timeout 8 test -f "$DATA/.ncdata"
APP="$(timeout 25 nextcloud.occ app:getpath notifications)"
[ -f "$APP/lib/Push.php" ]
mkdir -p "$STATE"
chmod 700 "$STATE"
printf '%s\n' "$DOMAIN" > "$STATE/domain"
printf '%s\n' "$SOURCE" > "$STATE/nfs-source"
printf '%s\n' "$APPS" > "$STATE/apps-baseline.json"
nextcloud.occ status > "$STATE/status-baseline.txt"
snap list nextcloud > "$STATE/snap-baseline.txt"
readlink -f /snap/nextcloud/current > "$STATE/snap-path"
sha256sum "$APP/lib/Push.php" | awk '{print $1}' > "$STATE/push-baseline.sha256"

cat > /usr/local/sbin/nc-office-stable-guard <<'GUARD'
#!/bin/bash
set -Eeuo pipefail
export LC_ALL=C TZ=Asia/Jakarta
STATE='/var/lib/nc-office-stable-guard'
exec 9>/run/nc-office-stable-guard.lock
flock -n 9 || { echo 'SKIP: guard already running'; exit 0; }
trap 'echo "ALERT: guard failed at line $LINENO" >&2' ERR
occ() { timeout 25 nextcloud.occ "$@"; }
DOMAIN="$(cat "$STATE/domain")"
echo "=== STABLE GUARD V7: $(date -Is) ==="
STATUS="$(occ status --output=json)"
printf '%s' "$STATUS" | python3 -c 'import json,sys; s=json.load(sys.stdin); assert s.get("installed") and not s.get("maintenance") and not s.get("needsDbUpgrade"); print("PASS: Nextcloud ready")'
DATA="$(occ config:system:get datadirectory)"
[ -n "$DATA" ]
SOURCE="$(findmnt -n -o SOURCE -T "$DATA")"
FSTYPE="$(findmnt -n -o FSTYPE -T "$DATA")"
case "$FSTYPE" in nfs|nfs4) ;; *) echo 'ALERT: not NFS'; exit 1;; esac
[ "$SOURCE" = "$(cat "$STATE/nfs-source")" ] || { echo 'ALERT: NFS source changed'; exit 1; }
timeout 8 test -f "$DATA/.ncdata"
echo 'PASS: NFS baseline'
APPS="$(occ app:list --output=json)"
printf '%s' "$APPS" | python3 -c '
import json,sys
a=json.load(sys.stdin)["enabled"]
for app in ["notifications","spreed","dav","files_sharing","admin_audit"]:
    assert app in a, app+" not enabled"
    print("PASS:",app,"enabled")
assert "activity" not in a, "Activity enabled: review mitigation"
print("PASS: Activity isolated")
'
[ "$(readlink -f /snap/nextcloud/current)" = "$(cat "$STATE/snap-path")" ] || { echo 'ALERT: Snap revision changed; review patch and baseline'; exit 1; }
APP="$(occ app:getpath notifications)"
CURRENT_HASH="$(sha256sum "$APP/lib/Push.php" | awk '{print $1}')"
[ "$CURRENT_HASH" = "$(cat "$STATE/push-baseline.sha256")" ] || { echo 'ALERT: Notifications source changed; review patch'; exit 1; }
echo 'PASS: Notifications source unchanged'
for SERVICE in apache php-fpm mysql redis-server; do
    systemctl is-active --quiet "snap.nextcloud.$SERVICE.service"
    echo "PASS: $SERVICE active"
done
curl -fsS --max-time 15 "https://$DOMAIN/status.php" | python3 -c 'import json,sys; s=json.load(sys.stdin); assert s.get("installed") and not s.get("maintenance") and not s.get("needsDbUpgrade"); print("PASS: Public endpoint healthy")'
date -Is > "$STATE/last-health-ok"
echo 'HEALTH OK: BASELINE CHECKS PASSED'
GUARD
chmod 750 /usr/local/sbin/nc-office-stable-guard

cat > /etc/systemd/system/nc-office-stable-guard.service <<'UNIT'
[Unit]
Description=Nextcloud Office Stable Configuration Guard

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/nc-office-stable-guard
TimeoutStartSec=120
Nice=10
IOSchedulingClass=idle
UNIT
cat > /etc/systemd/system/nc-office-stable-guard.timer <<'TIMER'
[Unit]
Description=Nextcloud Office Stable Guard Every 5 Minutes

[Timer]
OnBootSec=5min
OnUnitInactiveSec=5min
AccuracySec=15s

[Install]
WantedBy=timers.target
TIMER
bash -n /usr/local/sbin/nc-office-stable-guard
systemctl daemon-reload
# Start melalui systemd agar output masuk journal dan tidak bertabrakan dengan timer.
systemctl start nc-office-stable-guard.service
systemctl enable --now nc-office-stable-guard.timer
systemctl list-timers nc-office-stable-guard.timer --all --no-pager
INSTALL
```

### Monitoring dan interpretasi

```bash
sudo systemctl is-enabled nc-office-stable-guard.timer
sudo systemctl is-active nc-office-stable-guard.timer
sudo systemctl start nc-office-stable-guard.service
sudo journalctl -u nc-office-stable-guard.service -n 50 --no-pager
sudo cat /var/lib/nc-office-stable-guard/last-health-ok
```

`inactive` pada service oneshot setelah selesai adalah normal; timer seharusnya tetap `active`. `Result=success` saja belum membuktikan pemeriksaan penuh: eksekusi dapat dilewati karena lock atau kondisi unit. Periksa log `HEALTH OK` dan waktu `last-health-ok`. Untuk V7 awal, eksekusi manual dan timer sempat berjalan bersamaan; log journal pertama hanya menunjukkan service selesai, sementara output terminal membuktikan pemeriksaan langsung lulus. Jangan menyimpulkan bahwa setiap siklus otomatis telah diuji secara penuh.

Jika ada `ALERT`, periksa penyebab. Jangan mengaktifkan Activity atau melakukan restart otomatis berdasarkan alert semata. Jika revisi Snap berubah secara sah, tinjau release notes, patch dan baseline sebelum membuat baseline baru. Jangan menghapus baseline untuk menutupi kegagalan pemeriksaan.

### Menonaktifkan watchdog (tanpa menyentuh Nextcloud)

```bash
sudo systemctl disable --now nc-office-stable-guard.timer
```

Ini menghentikan penjadwalan berikutnya; tidak mengubah status Activity/Notifications dan tidak menghentikan service Nextcloud. Simpan file baseline untuk audit.

## 9. Monitoring timeout PHP

Bug Guard awal telah dipasang pada insiden dengan interval dua menit dan mencari signature `Util.php` baris 608/609. Ia hanya dapat mendeteksi fatal timeout **setelah tercatat**, bukan segera ketika worker mulai macet. Berikut reproduksi generik dengan pemeriksaan format waktu UTC dan log yang dapat dibaca. Jangan timpa watchdog yang sudah ada tanpa meninjau isinya.

```bash
sudo bash <<'INSTALL'
set -Eeuo pipefail
for P in /usr/local/sbin/nc-talk-bug-guard \
    /etc/systemd/system/nc-talk-bug-guard.service \
    /etc/systemd/system/nc-talk-bug-guard.timer; do
    [ ! -e "$P" ] || { echo "STOP: $P sudah ada"; exit 1; }
done
cat > /usr/local/sbin/nc-talk-bug-guard <<'GUARD'
#!/bin/bash
set -Eeuo pipefail
export LC_ALL=C TZ=Asia/Jakarta
LOG='/var/snap/nextcloud/current/logs/php_errors.log'
[ -r "$LOG" ] || { echo 'ALERT: PHP log unavailable'; exit 1; }
python3 - "$LOG" <<'PY'
import re, sys
from datetime import datetime, timezone
now=datetime.now(timezone.utc)
count=0
with open(sys.argv[1], 'rb') as f:
    f.seek(0, 2)
    f.seek(max(0, f.tell()-1048576))
    lines=f.read().decode(errors='replace').splitlines()
for line in lines:
    if 'Maximum execution time' not in line or not re.search(r'lib/public/Util\.php on line (608|609)\b',line):
        continue
    m=re.match(r'\[([^\]]+)\]',line)
    if not m: continue
    try:
        t=datetime.strptime(m.group(1),'%d-%b-%Y %H:%M:%S UTC').replace(tzinfo=timezone.utc)
    except ValueError:
        print('WARNING: unexpected timestamp format; inspect log manually')
        sys.exit(2)
    if 0 <= (now-t).total_seconds() <= 900: count+=1
print('Recent matching PHP timeouts:',count)
if count: print('ALERT: known timeout signature')
else: print('No matching timeout in scanned log window')
sys.exit(1 if count else 0)
PY
GUARD
chmod 750 /usr/local/sbin/nc-talk-bug-guard
cat > /etc/systemd/system/nc-talk-bug-guard.service <<'UNIT'
[Unit]
Description=Nextcloud Talk Infinite Loop Monitor

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/nc-talk-bug-guard
TimeoutStartSec=60
Nice=10
UNIT
cat > /etc/systemd/system/nc-talk-bug-guard.timer <<'TIMER'
[Unit]
Description=Nextcloud Talk Bug Detection Timer

[Timer]
OnBootSec=2min
OnUnitInactiveSec=2min
AccuracySec=10s

[Install]
WantedBy=timers.target
TIMER
bash -n /usr/local/sbin/nc-talk-bug-guard
systemctl daemon-reload
systemctl enable --now nc-talk-bug-guard.timer
systemctl list-timers nc-talk-bug-guard.timer --all --no-pager
INSTALL
```

```bash
sudo journalctl -u nc-talk-bug-guard.service --since '24 hours ago' --no-pager
```

Batasan: pemeriksaan hanya membaca maksimal 1 MiB terakhir dari log saat ini dan jendela waktu 15 menit. Rotasi log, format lain, perubahan nomor baris, atau log yang sangat padat dapat membuat deteksi terlewat. Nilai nol bukan jaminan tidak ada bug. Pantau worker PHP, request attachment dan laporan pengguna juga. Tidak ada pengiriman alert eksternal otomatis dalam script ini.

## 10. Audit akhir dan hasil

```bash
sudo bash <<'FINAL_AUDIT'
export TZ=Asia/Jakarta SYSTEMD_PAGER=cat
date; hostname; uptime
for NAME in nc-boot-recovery nc-dns-watchdog nc-talk-bug-guard nc-talk-watchdog nc-office-stable-guard; do
    echo "=== $NAME ==="
    systemctl is-enabled "$NAME.timer"
    systemctl is-active "$NAME.timer"
    systemctl show "$NAME.service" -p Result -p ExecMainStatus -p ActiveState
 done
systemctl list-timers --all --no-pager | grep -E 'nc-|nextcloud'
nextcloud.occ app:list | grep -E 'Enabled:|Disabled:|activity:|notifications:|spreed:|admin_audit:'
cat /var/lib/nc-office-stable-guard/last-health-ok
DATA="$(nextcloud.occ config:system:get datadirectory)"
if [ -n "$DATA" ]; then findmnt -T "$DATA"; timeout 10 df -h "$DATA"; fi
curl -fsS --max-time 15 https://cloud.example.com/status.php; echo # GANTI DOMAIN
snap refresh --list
FINAL_AUDIT
```

### Hasil aktual pada 2 Desember 2026, 08.22 WIB

| Pemeriksaan | Hasil |
|---|---|
| Boot Recovery | Timer enabled/active; Result=success, exit 0 (kondisi boot dapat menyebabkan skip yang normal) |
| DNS Watchdog | Timer enabled/active; Result=success, exit 0 |
| Talk Bug Guard | Timer enabled/active; Result=success, exit 0 |
| Talk Watchdog | Timer enabled/active; Result=success, exit 0 |
| Stable Guard V7 | Timer enabled/active; Result=success, exit 0; pemeriksaan langsung lulus |
| Last health success | 2026-12-02T08:17:38+07:00 |
| NFS | v4.2, rw, 314 G total, 59 G used, 240 G available, 20% use (angka `df -h`) |
| Uptime | 12 hari, 3 jam 59 menit |
| Load average | 1.14 / 3.41 / 3.98; tidak cukup untuk menilai kapasitas tanpa jumlah vCPU |
| Nextcloud status | installed=true, maintenance=false, needsDbUpgrade=false |
| Notifications | 8.0.1 aktif |
| Talk | 25.0.8 aktif |
| Admin Audit | 2.0.0 aktif |
| Activity | 8.0.0 nonaktif sementara |
| Foto, video, notifikasi | Berhasil menurut pengujian operator setelah V6 |
| Update Snap | All snaps up to date |

Boot Recovery, DNS Watchdog dan Talk Watchdog merupakan komponen yang telah ada sebelumnya. Dokumen ini tidak menyediakan installer ulang ketiganya karena isi implementasi lama tidak termasuk dalam audit yang tersedia. Jangan membuat watchdog ganda atau mengganti recovery yang sudah bekerja tanpa memeriksa unit lama.

**Keputusan:** pertahankan mitigasi. Tidak ada restart Nextcloud pada proses pemulihan V6 dan instalasi V7. Belum ada bukti patch permanen terpasang. Validasi fungsi dilakukan oleh operator, bukan oleh watchdog.

## 11. Perbaikan permanen

### 11.1 Periksa ketersediaan paket resmi

```bash
sudo snap refresh --list
snap info nextcloud
sudo nextcloud.occ app:update --showonly
```

Milestone upstream adalah Nextcloud 35.0.4. Pada audit 2 Desember 2026, paket Snap stable yang memuat perbaikan belum tersedia pada host. Jangan menganggap nomor versi saja membuktikan patch sudah masuk; cocokkan release notes dan source yang terpasang dengan [diff PR #3607](https://github.com/nextcloud/notifications/pull/3607/files). Tidak perlu menonaktifkan pembaruan keamanan Snap secara permanen.

### 11.2 Prosedur maintenance setelah paket tersedia

1. Verifikasi paket stable memuat fix terkait (atau pengganti resminya). Uji pada staging bila ada.
2. Jadwalkan maintenance dan pastikan tidak ada upload atau pekerjaan penting. Periksa recovery/timer yang dapat melakukan perubahan otomatis; koordinasikan dengan prosedur maintenance server.
3. Buat backup konsisten database, konfigurasi, aplikasi custom dan data NFS (termasuk snapshot di host storage); pastikan restore dapat dilakukan. Snapshot status aplikasi V6 bukan backup penuh. Dokumentasi ini tidak mengarang jalur snapshot atau metode backup khusus host yang belum diverifikasi.
4. Setelah disetujui, jalankan perintah update di bawah. Snap refresh dapat menghentikan/restart service; jangan jalankan ketika ada upload aktif.

```bash
sudo snap refresh nextcloud --channel=latest/stable
sudo nextcloud.occ status
sudo snap services nextcloud
```

5. Jalankan kembali audit kompatibilitas pada bagian 5. Jika fix belum terverifikasi, biarkan Activity nonaktif dan Notifications aktif.
6. Jika fix terverifikasi dan server normal, aktifkan kembali Activity, lalu uji seluruh fungsi pada bagian 7, termasuk Activity dan push.

```bash
sudo nextcloud.occ app:enable activity
sudo nextcloud.occ app:list
```

7. Jika gejala muncul lagi, isolasi Activity kembali, catat versi dan log, dan eskalasi. Jangan melakukan downgrade database atau `snap revert` sembarangan setelah migrasi skema; gunakan rencana pemulihan yang telah diuji.
8. Setelah validasi berhasil, evaluasi penggantian Stable Guard V7 karena baseline lamanya mengharuskan Activity nonaktif. Arsipkan baseline lama, sesuaikan guard dengan konfigurasi baru, lalu validasi timer. Jangan membiarkan alert baseline lama terus menerus tanpa tindak lanjut. Bug Guard berbasis nomor baris juga perlu dievaluasi setelah update.

### 11.3 Kriteria penutupan insiden

- Patch resmi atau perbaikan yang setara terverifikasi pada paket terpasang.
- Activity, Notifications, Talk, Files Sharing dan Admin Audit aktif sesuai kebutuhan.
- Foto, video, notifikasi pesan/panggilan dan akses media penerima teruji.
- Tidak ada pengulangan signature timeout pada periode observasi yang ditentukan administrator.
- Backup, rollback, konfigurasi watchdog dan hasil uji didokumentasikan.

Sebelum semua kriteria tersebut dipenuhi, status yang tepat adalah **operasional pulih dengan mitigasi**, bukan perbaikan permanen 100%.

## 12. FAQ dan referensi

**Apakah masalah ini disebabkan NFS?** Pada insiden ini tidak ditemukan gangguan mount atau kapasitas saat audit, dan log menunjukkan file dapat ditulis. NFS tetap dapat menjadi penyebab pada insiden lain.

**Mengapa notifikasi masih aktif setelah Activity dinonaktifkan?** Activity dan Notifications adalah aplikasi berbeda. Mengisolasi Activity menghentikan pemicu yang ditemukan dalam kasus ini, sambil mempertahankan layanan Notifications dan Talk. Notifikasi Activity sendiri dapat hilang.

**Apakah perlu mengubah chunk, menaikkan PHP timeout, atau reset Redis?** Tidak untuk signature bug ini. Jangan gunakan `FLUSHALL`, scan seluruh file, perubahan permission massal, atau restart berkala sebagai tindakan pertama.

**Apakah timer menjamin foto tidak gagal lagi?** Tidak. Timer mendeteksi indikator kesehatan dan penyimpangan, bukan pengujian attachment aktual atau pencegahan seluruh bug. Monitor log dan lakukan uji fungsional berkala.

### Referensi resmi

- [Nextcloud Notifications issue #3598 — penyebab infinite loop pada payload push](https://github.com/nextcloud/notifications/issues/3598).
- [PR #3603 — perbaikan upstream](https://github.com/nextcloud/notifications/pull/3603).
- [PR #3607 — backport stable35, milestone Nextcloud 35.0.4](https://github.com/nextcloud/notifications/pull/3607).
- [Diff perbaikan dan unit test](https://github.com/nextcloud/notifications/pull/3607/files).
- [Nextcloud Snap — repository resmi paket](https://github.com/nextcloud/nextcloud-snap).
- [Dokumentasi perintah OCC](https://docs.nextcloud.com/server/latest/admin_manual/occ_command.html).

Dasar kasus: hasil audit terminal V2/V5, eksekusi mitigasi V3/V6, pengujian media dan notifikasi oleh operator, instalasi V7, serta audit akhir tanggal 2 Desember 2026. Referensi issue dan PR utama diverifikasi saat penyusunan dokumentasi. Tidak ada kredensial, domain produksi, IP internal, identitas pengguna atau token percakapan yang sengaja dipublikasikan.

---

## Changelog

| Versi | Tanggal | Perubahan |
|---|---|---|
| 1.0 | 2026-12-02 | Dokumentasi insiden, audit, mitigasi V6, watchdog V7, rollback, dan rencana patch permanen |
