# Optimalisasi dan Audit Nextcloud

> Runbook administrasi, troubleshooting, dan pemulihan Nextcloud Snap pada Proxmox, Cloudflare Tunnel, serta penyimpanan lokal/NFS.
>
> **Edisi 1.0 — 26 November 2026** | Studi kasus: Multitek Office dan Eka Mulya | Nextcloud 35.0.3 (internal 35.0.3.2), Snap 35.0.3snap2 rev. 54905.

Dokumen ini mengubah rangkaian percakapan dan log terminal menjadi tutorial operasional yang dapat dibaca berurutan atau digunakan sebagai referensi ketika terjadi masalah. Ini bukan transkrip mentah: perintah yang gagal dicatat sebagai pelajaran, dan prosedur berulang diringkas menjadi langkah yang lebih aman. Hasil yang hanya terkonfigurasi dibedakan dari hasil yang benar-benar diuji pengguna.

**Ruang lingkup:** audit Excel/Office lambat, pemeriksaan guest dan Proxmox, cache, penyimpanan, pengelolaan grup/Photos, Auto Sharing, Admin Audit, Monitoring Anggota, penyamaan fitur, diagnosis pemutaran video, FFmpeg dan thumbnail, patch PSI, backup konfigurasi, rollback, serta audit akhir kedua server.

**Keamanan publikasi:** alamat IP privat, alamat Tailscale, domain produksi, nama akun individu, token WOPI, cookie, dan log mentah tidak disertakan. Nama server dan label organisasi dipertahankan agar studi kasus mudah diikuti. Lampiran skrip asli, jika digunakan, harus tetap privat karena mengandung guard identitas infrastruktur. Jangan unggah backup konfigurasi, database, file state, atau log pengguna ke GitHub.

## Daftar isi

- [1. Arsitektur dan profil server](#1-arsitektur-dan-profil-server)
- [2. Aturan keselamatan dan persiapan](#2-aturan-keselamatan-dan-persiapan)
- [3. Audit dasar Nextcloud Snap](#3-audit-dasar-nextcloud-snap)
- [4. Memahami CPU RAM dan tekanan IO](#4-memahami-cpu-ram-dan-tekanan-io)
- [5. Audit Proxmox dan penyimpanan fisik](#5-audit-proxmox-dan-penyimpanan-fisik)
- [6. Troubleshooting Excel dan Nextcloud Office](#6-troubleshooting-excel-dan-nextcloud-office)
- [7. Optimalisasi cache dan reverse proxy](#7-optimalisasi-cache-dan-reverse-proxy)
- [8. Grup pengguna aplikasi dan kebijakan akses](#8-grup-pengguna-aplikasi-dan-kebijakan-akses)
- [9. Photos dan Auto Sharing Manager](#9-photos-dan-auto-sharing-manager)
- [10. Admin Audit dan Monitoring Anggota](#10-admin-audit-dan-monitoring-anggota)
- [11. Audit Multitek dan penyimpanan NFS](#11-audit-multitek-dan-penyimpanan-nfs)
- [12. Penyamaan fitur Multitek](#12-penyamaan-fitur-multitek)
- [13. Perbaikan PSI Auto Sharing v1.2](#13-perbaikan-psi-auto-sharing-v12)
- [14. Troubleshooting pemutaran video](#14-troubleshooting-pemutaran-video)
- [15. Instalasi FFmpeg dan uji thumbnail Snap](#15-instalasi-ffmpeg-dan-uji-thumbnail-snap)
- [16. Aktivasi thumbnail dan pembatasan resource](#16-aktivasi-thumbnail-dan-pembatasan-resource)
- [17. Troubleshooting installer Eka Mulya](#17-troubleshooting-installer-eka-mulya)
- [18. Verifikasi akhir dan hasil pengukuran](#18-verifikasi-akhir-dan-hasil-pengukuran)
- [19. Backup rollback dan pemulihan](#19-backup-rollback-dan-pemulihan)
- [20. Checklist pengujian dan pemeliharaan](#20-checklist-pengujian-dan-pemeliharaan)
- [21. Katalog skrip dan kronologi perubahan](#21-katalog-skrip-dan-kronologi-perubahan)
- [22. Referensi teknis](#22-referensi-teknis)

## 1. Arsitektur dan profil server

Kedua instalasi menggunakan Snap, bukan container Docker. Cloudflare Tunnel menyediakan akses publik tanpa IP publik pada VM; Tailscale digunakan untuk akses administrasi. Docker yang sudah ada untuk layanan lain bukan bagian dari optimalisasi dan tidak boleh dihentikan untuk mengatasi masalah Nextcloud tanpa kajian terpisah.

```mermaid
flowchart LR
    U[Browser / HP] --> CF[Cloudflare Tunnel]
    CF --> E[Nextcloud Eka Mulya]
    CF --> M[Nextcloud Multitek]
    A[Administrator via Tailscale] --> E
    A --> M
    E --> L[Disk virtual / storage lokal]
    M --> N[NFS v4.2 pada server penyimpanan terpisah]
    E --> S1[MySQL / Redis / PHP-FPM]
    M --> S2[MySQL / Redis / PHP-FPM]
```

| Parameter | Eka Mulya | Multitek Office |
|---|---|---|
| Hostname VM | `ekamulyaoffice` | `multitekoffice` |
| Domain publik | `https://nextcloud-eka.example.com` (contoh) | `https://nextcloud-multitek.example.com` (contoh) |
| Nextcloud | 35.0.3 | 35.0.3 |
| CPU guest saat audit akhir | 12 vCPU | 4 vCPU |
| RAM terlihat oleh Linux | 7,2 GiB | 11 GiB |
| Swap | 3,8 GiB; sekitar 1 GiB terpakai pada audit akhir | Tidak ada swap pada audit |
| Penyimpanan data | Filesystem lokal, volume virtual | NFS 4.2, bind mount ke data directory |
| Kapasitas root guest saat audit | 1,5 TiB, 638 GiB digunakan, 795 GiB tersedia | 313 GiB, 61 GiB digunakan, 240 GiB tersedia (bukan kapasitas NFS) |
| Office | richdocuments 12.0.2 + CODE 26.4.603 | richdocuments 12.0.2 + CODE 26.4.602 saat audit |
| Catatan | Tekanan I/O intermiten pada HDD host | Storage NFS aktif; server NFS belum diaudit secara langsung |

Data directory pada kedua VM:

```text
/var/snap/nextcloud/common/nextcloud/data
```

Lokasi itu sama, tetapi backend berbeda. Jangan menganggap NFS Multitek merupakan disk Eka Mulya hanya karena nama domain pernah digunakan pada infrastruktur lain.

## 2. Aturan keselamatan dan persiapan

> [!IMPORTANT]
> **Agent2 (VM 300 pada Proxmox Eka Mulya) tidak boleh diubah, direstart, dihentikan, dimigrasikan, atau diberi limit CPU/RAM/IOPS.** Tidak ada perintah perubahan Agent2 dalam runbook ini. Audit host bersifat baca saja; perubahan Nextcloud dilakukan hanya di VM yang dituju.

Sebelum operasi mutasi:

1. Pastikan hostname, domain, versi Snap, data directory, dan filesystem sesuai.
2. Pastikan `installed: true`, `maintenance: false`, `needsDbUpgrade: false`.
3. Periksa disk bebas, RAM tersedia, dan PSI. Hindari jam sibuk.
4. Backup parameter yang diubah dengan tipe JSON asli, termasuk apakah parameter sebelumnya tidak ada. Salin `config.php` sebagai referensi tambahan, bukan alasan untuk menimpanya nanti secara buta.
5. Untuk sharing, jalankan simulasi sebelum `enable`. Pastikan kebijakan privasi disetujui dan tidak membagikan file di luar ruang lingkup.
6. Uji perubahan secara bertahap; satu atau dua video, satu akun anggota pengujian, dan satu dokumen Office non-sensitif.
7. Jika gagal, hentikan tahap berikutnya; rollback hanya komponen yang berubah.

Contoh masuk via SSH (alamat contoh harus diganti secara lokal):

```powershell
ssh root@<IP-TAILSCALE-VM>
scp "C:\path\script.sh" root@<IP-TAILSCALE-VM>:/tmp/
```

Contoh guard untuk perintah khusus Eka Mulya:

```bash
(
set -Eeuo pipefail
[ "$(id -u)" = 0 ] || exit 1
[ "$(hostname -s)" = ekamulyaoffice ] || exit 1
nextcloud.occ status
)
```

Untuk Multitek ganti hostname menjadi `multitekoffice`. Jangan hilangkan guard demi memaksa skrip berjalan. Gunakan subshell `( ... )` agar `exit` tidak menutup sesi SSH utama. Perintah dengan placeholder tidak boleh disalin sebelum diisi.

**Backup belum lengkap:** pada studi kasus ini tersedia backup konfigurasi dan rollback skrip. Backup independen yang mencakup seluruh database serta data pengguna belum terbukti berhasil. Penerapan pada instalasi lain sebaiknya ditunda sampai backup dan uji restore tersedia.

## 3. Audit dasar Nextcloud Snap

Jalankan di masing-masing VM, bukan pada host Proxmox. Perintah berikut bersifat read-only.

```bash
hostname
uname -r
nproc
free -h
swapon --show
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
DF=$(nextcloud.occ config:system:get datadirectory)
findmnt -T "$DF"
df -hT / "$DF" /tmp /var/tmp
snap list nextcloud
snap services nextcloud
nextcloud.occ status
nextcloud.occ app:list
systemctl --failed --no-pager
systemctl is-active cloudflared tailscaled
```

Audit konfigurasi dengan allowlist (jangan gunakan `config:list --private` untuk keluaran yang akan dibagikan):

```bash
for KEY in memcache.local memcache.distributed memcache.locking \
  filelocking.enabled preview_max_x preview_max_y \
  preview_concurrency_new preview_concurrency_all \
  enabledPreviewProviders preview_ffmpeg_path preview_ffprobe_path \
  trashbin_retention_obligation versions_retention_obligation
 do
    printf '\n--- %s ---\n' "$KEY"
    nextcloud.occ config:system:get "$KEY" || true
 done
```

`config:system:get` yang kosong dapat berarti parameter tidak disetel secara eksplisit; jangan mengartikannya sebagai fitur mati. `config:list system` dapat meredaksi parameter sensitif, termasuk beberapa path; untuk data directory gunakan getter khusus. Kesalahan ini pernah menyebabkan audit Multitek v1.0 menyatakan konfigurasi tidak cocok secara keliru; v1.1 memperbaikinya.

Audit service:

```bash
systemctl show snap.nextcloud.php-fpm.service \
  snap.nextcloud.mysql.service snap.nextcloud.apache.service \
  snap.nextcloud.nextcloud-cron.service \
  -p Id -p ActiveState -p MemoryCurrent -p MainPID
```

Gunakan `snap services nextcloud` untuk memastikan nama service jika versi berbeda. Jika suatu service inactive, periksa apakah memang dirancang sebagai oneshot atau timer sebelum menyalakannya.

### Audit HTTP tanpa autentikasi

```bash
PUBLIC='https://nextcloud.example.com' # Ganti domain lokal
curl -sS --max-time 15 -o /dev/null \
  -w 'HTTP=%{http_code} DNS=%{time_namelookup} TTFB=%{time_starttransfer} total=%{time_total}\n' \
  "$PUBLIC/status.php"
```

Bandingkan dengan origin lokal sesuai port/protokol yang benar. `HTTP 200` pada `status.php` hanya membuktikan endpoint tersebut dapat diakses, bukan bahwa Office, WebDAV, Talk, atau izin file berfungsi.

## 4. Memahami CPU RAM dan tekanan IO

Linux Pressure Stall Information (PSI) mengukur waktu tugas mengalami hambatan resource. Gunakan nilai `full avg10` untuk kebijakan Auto Sharing dalam studi kasus ini. `avg60` dan `avg300` membantu memahami apakah lonjakan singkat atau berlangsung lebih lama.

```bash
free -h
for P in cpu memory io; do
    echo "--- PSI $P ---"
    cat "/proc/pressure/$P"
done
vmstat 1 5
if command -v iostat >/dev/null; then iostat -xz -y 2 5; fi
if command -v pidstat >/dev/null; then pidstat -d 2 5; fi
```

| Metrik | Interpretasi |
|---|---|
| `MemAvailable` | Perkiraan memori yang tersedia, lebih informatif daripada kolom `free` saja |
| `si`, `so` pada vmstat | Aktivitas swap masuk/keluar; swap terpakai sendiri belum menunjukkan thrashing |
| `wa` | CPU menunggu I/O; dapat rendah meski sebagian task terhambat |
| `st` | Waktu CPU guest yang tidak mendapat jatah dari hypervisor |
| `r_await`, `w_await` | Rata-rata latensi request baca/tulis dalam ms, termasuk antrean |
| `aqu-sz` | Rata-rata panjang antrean I/O |
| `%util` | Waktu device aktif; jangan mengartikannya sebagai kapasitas mutlak pada RAID/SSD paralel |
| `PSI some` | Ada task yang tertahan resource |
| `PSI full` | Seluruh task non-idle dalam ruang pengukuran tertahan secara bersamaan |

`iostat` tanpa `-y` menampilkan sampel pertama sejak boot. Jangan mencampurnya dengan sampel dua detik berikutnya. `pidstat` menunjukkan aktivitas selama interval pengukuran saja; proses yang sangat singkat dapat tidak terlihat.

Ambang operasional lokal (bukan standar universal Linux):

| Batas Auto Sharing | Eka Mulya | Multitek |
|---|---:|---:|
| PSI I/O Full avg10 untuk menunda sharing baru | >= 5% | >= 10% |
| Minimum RAM tersedia | 1,5 GiB | 1 GiB |
| Snapshot resource maksimal | 30 detik | 30 detik |

Ambang ini tidak membatasi semua proses FFmpeg secara dinamis. Untuk thumbnail gunakan concurrency dan pengujian bertahap.

## 5. Audit Proxmox dan penyimpanan fisik

Dilakukan pada host Proxmox Eka Mulya secara read-only. Jangan menjalankan `qm set`, `qm stop`, `qm reset`, `qm migrate`, atau perubahan storage pada Agent2.

```bash
hostname
pveversion
qm list
pvesm status
lsblk -o NAME,SIZE,TYPE,ROTA,MODEL,FSTYPE,MOUNTPOINTS
lvs -o vg_name,lv_name,lv_size,data_percent,metadata_percent
free -h
swapon --show
cat /proc/pressure/io
vmstat 1 5
iostat -xz -y 2 5
lspci | grep -Ei 'raid|sas|scsi'
# VM Nextcloud Eka Mulya dalam studi kasus; cek ID sebelum memakai.
qm config 100
```

SMART pada controller RAID mungkin memerlukan device selector, misalnya `smartctl -a -d megaraid,N /dev/sda` dengan indeks `N` hasil inventarisasi controller, bukan angka tebakan. Gunakan mode informasi dari CLI controller bila tersedia; jangan menjalankan operasi initialize, clear, atau perubahan cache RAID.

### Temuan historis Eka Mulya

- Host: Xeon Silver 4208, 8 core/16 thread, RAM nominal 16 GB; penyimpanan melewati Dell PERC H330.
- Terdeteksi HDD SAS Toshiba 2 TB 7200 RPM; kondisi SMART yang diperiksa tidak menunjukkan masalah utama. Jumlah disk/redundansi RAID belum terkonfirmasi lengkap.
- Host dan VM berbagi storage. Saat Office lambat, disk host mendekati 87–95% utilisasi, latensi tulis mencapai sekitar 1,75 detik; guest juga pernah mencapai sekitar 1,66 detik.
- Host menggunakan swap beberapa GiB, tetapi kebutuhan RAM tidak dapat dinilai dari angka swap saja.
- Dalam rangkaian audit, VM 103 yang bukan Agent2 kemudian berstatus berhenti dan onboot dinonaktifkan. Percobaan shutdown melalui guest agent awalnya timeout; mekanisme akhir penghentiannya tidak tercatat lengkap. **Ini catatan historis, bukan perintah yang harus diulang.** VM 300 tetap berjalan dan tidak diubah.
- Mengurangi beban VM lain tidak otomatis memperbaiki seluruh latensi. Pada audit berikutnya lonjakan I/O tetap terjadi.

### Rekomendasi hardware jangka panjang

Pertimbangkan storage SSD enterprise yang sesuai controller, verifikasi RAID/redundansi, ruang backup terpisah, dan peningkatan RAM host ke 32 GB setelah kajian kebutuhan. Migrasi storage, perubahan alokasi VM, serta penggantian hardware merupakan pekerjaan terpisah dengan maintenance window dan backup teruji; belum dilaksanakan dalam sesi ini.

## 6. Troubleshooting Excel dan Nextcloud Office

Masalah awal adalah Excel dan dokumen Office lambat atau sesekali tidak terbuka. Office menggunakan `richdocuments` sebagai integrasi WOPI dan `richdocumentscode` sebagai built-in Collabora CODE pada instalasi ini.

```bash
nextcloud.occ app:list | grep -E 'richdocuments:|richdocumentscode:'
nextcloud.occ config:app:get richdocuments wopi_url
nextcloud.occ config:app:get richdocuments public_wopi_url
nextcloud.occ config:app:get richdocuments wopi_callback_url || true
nextcloud.occ list | grep richdocuments
```

Output URL perlu diperiksa secara lokal dan tidak dipublikasikan jika memuat token. Endpoint discovery built-in CODE yang digunakan dalam studi kasus:

```bash
PUBLIC='https://nextcloud.example.com' # Ganti dengan domain produksi yang benar
curl -sS --max-time 20 -o /dev/null \
  -w 'HTTP=%{http_code} total=%{time_total}\n' \
  "$PUBLIC/extra-apps/richdocumentscode/proxy.php?req=/hosting/discovery"
```

Bandingkan discovery melalui origin lokal dengan domain publik. Gunakan HTTP/HTTPS dan Host header sesuai instalasi. Periksa juga `/hosting/capabilities` melalui proxy yang sama.

### Diagnosis berlapis

| Gejala | Pemeriksaan |
|---|---|
| Discovery 502/504 | CODE, PHP-FPM, tunnel, I/O dan log waktu kejadian |
| Discovery 200 tetapi dokumen gagal | WOPI CheckFileInfo/GetFile, callback, WebSocket, izin pengguna |
| Excel lambat pada jam tertentu | PSI dan `iostat` pada guest dan host pada waktu yang sama |
| PHP-FPM worker SIGKILL | Journal, kernel OOM, cgroup memory events, bukan asumsi RAM habis |
| Local berhasil, publik gagal | Reverse proxy, routing, WOPI origin, tunnel |

Contoh membaca ringkasan log lokal tanpa menyalin URL/token:

```bash
journalctl -u snap.nextcloud.php-fpm.service --since '-15 min' --no-pager | \
  grep -Ei 'child.*(signal|exited)|oom|killed|max_children' || true
systemctl show snap.nextcloud.php-fpm.service -p ControlGroup -p MemoryCurrent -p MemoryPeak
CG=$(systemctl show snap.nextcloud.php-fpm.service -p ControlGroup --value)
[ ! -r "/sys/fs/cgroup$CG/memory.events" ] || cat "/sys/fs/cgroup$CG/memory.events"
```

Jangan mengunggah log Collabora mentah. Path internal `coolwsd.log` bisa berada di mount namespace proses CODE, dan URL dapat mengandung access token WOPI. Periksa langsung secara lokal; jika token pernah terpublikasi, hapus publikasi dan cabut/rotasi kredensial yang masih berlaku.

### Perubahan yang dilakukan di Eka Mulya

- Cache Redis distributed diaktifkan; APCu local dan Redis locking dipertahankan.
- CODE diperbarui dari 26.4.602 ke 26.4.603. Engine yang teramati: 26.04.6.2.
- Buffer pool MySQL awal sekitar 128 MiB, kemudian teramati 512 MiB setelah penyesuaian runtime. Ini bukan jaminan konfigurasi persisten setelah restart. Rasio hit historis tinggi; tidak cukup bukti untuk menaikkan buffer pool lagi.
- PHP memory limit 512 MiB, APCu 128 MiB. Rumus max children di Snap terikat konfigurasi internal. Jangan mengedit file `/snap/nextcloud/<revision>` yang read-only, atau memaksa konfigurasi pool tanpa mengetahui dukungan versi tersebut.
- Beberapa worker PHP-FPM pernah SIGKILL; counter OOM cgroup yang diperiksa tidak menunjukkan kejadian OOM. Penyebab SIGKILL belum terkonfirmasi.
- Callback localhost sempat dicoba kemudian dikembalikan. Reset Office pernah mengosongkan `wopi_url` dan justru menyebabkan Office gagal terbuka.

### Pemulihan konfigurasi Office yang berhasil

Perintah ini **hanya** untuk built-in CODE dengan topologi yang sama dan setelah membuat backup app config yang dituju. Tidak cocok untuk Collabora eksternal. Jangan jalankan pada Office yang sudah bekerja hanya untuk menyamakan konfigurasi.

```bash
# Periksa dahulu domain aktual dan nilai app config.
PUBLIC=$(nextcloud.occ config:system:get overwrite.cli.url)
printf 'Office public origin: %s\n' "$PUBLIC"
# Setelah menyetujui bahwa PUBLIC benar dan backup tersedia:
nextcloud.occ config:app:set richdocuments wopi_url \
  --value="$PUBLIC/extra-apps/richdocumentscode/proxy.php?req="
nextcloud.occ config:app:set richdocuments public_wopi_url --value="$PUBLIC"
nextcloud.occ richdocuments:activate-config
```

Pada Eka Mulya, pengguna mengonfirmasi Office kembali dapat dibuka setelah konfigurasi tersebut dipulihkan. Backup konfigurasi working disimpan dengan pola `/root/backup-office-working-*`. Uji membuka, mengedit, menyimpan, membuka ulang, dan kolaborasi dua akun tetap diperlukan untuk membuktikan pemulihan menyeluruh.

Pada Multitek, discovery publik sekitar 0,19 detik dan audit HTTP normal, tetapi uji edit/save Office lengkap belum tercatat. Jangan menghapus WOPI URL, mereset integrasi, atau memperbarui CODE tanpa kebutuhan yang jelas dan rencana rollback.

## 7. Optimalisasi cache dan reverse proxy

### Cache Nextcloud

Target pada kedua server:

| Parameter | Nilai |
|---|---|
| `memcache.local` | `\OC\Memcache\APCu` |
| `memcache.distributed` | `\OC\Memcache\Redis` |
| `memcache.locking` | `\OC\Memcache\Redis` |
| `filelocking.enabled` | Pertahankan aktif/default |

Periksa Redis aktif dan konfigurasi Redis Snap yang sudah ada. Jangan membuat host/port/password Redis baru tanpa alasan. Bila distributed cache belum disetel, setelah backup:

```bash
nextcloud.occ config:system:set memcache.distributed --value='\OC\Memcache\Redis'
nextcloud.occ config:system:get memcache.local
nextcloud.occ config:system:get memcache.distributed
nextcloud.occ config:system:get memcache.locking
```

Jika key sebelumnya tidak ada, rollback spesifiknya adalah `nextcloud.occ config:system:delete memcache.distributed`; jika sebelumnya ada, pulihkan nilai aslinya. Jangan melakukan `FLUSHALL` atau menghapus file lock/cache secara manual.

Eka Mulya juga mendapat `default_phone_region=ID` dan penambahan trusted domain LAN aktual. Indeks array trusted_domains harus dipilih setelah melihat isi array; jangan menimpa indeks existing tanpa pemeriksaan.

### Cloudflare Tunnel dan IP pengguna

Dalam studi kasus, origin menerima koneksi proxy lokal dari `127.0.0.1`. Konfigurasi akhir yang diamati:

```text
trusted_proxies        : 127.0.0.1
forwarded_for_headers  : HTTP_CF_CONNECTING_IP
overwriteprotocol      : https
overwrite.cli.url      : URL publik masing-masing server
```

Hanya percayai proxy yang benar-benar terkontrol. Header `CF-Connecting-IP` dapat dipalsukan jika origin menerima request langsung dari pihak yang tidak dipercaya. Jangan mempercayai seluruh internet/LAN atau semua header forwarded tanpa desain akses origin. Periksa jalur Cloudflared dan batasi akses langsung sebelum mengaktifkan konfigurasi. Uji alamat IP audit dari dua client dan pastikan login normal.

## 8. Grup pengguna aplikasi dan kebijakan akses

| Grup | Peran yang dituju |
|---|---|
| `admin` | Superadministrator Nextcloud |
| `manager` | Akses monitoring dan konten yang secara sah dibagikan |
| `anggota` | Pengguna operasional |
| Grup lain/Teams | Sesuai kebijakan departemen, tidak otomatis memperoleh hak admin |

Periksa lokal:

```bash
nextcloud.occ group:list admin
nextcloud.occ group:list manager
nextcloud.occ group:list anggota
nextcloud.occ user:list
```

Jangan unggah hasil nama akun ke repositori publik. Tambahkan user ke grup hanya setelah persetujuan; grup `manager` tidak boleh menggantikan `admin` secara otomatis.

- Eka Mulya: 8 anggota, 3 manager, total union anggota+manager 10 akun; satu superadmin. Satu akun sebelumnya superadmin kemudian dipindahkan ke peran manager/anggota sesuai keputusan saat sesi.
- Multitek: 5 anggota, 2 manager yang juga superadmin; kedua superadmin dipertahankan. Akun di luar kedua grup tidak diubah.

Aplikasi yang diselaraskan mencakup Activity, Deck, Contacts, Tables, Notes, Team Folders (`groupfolders`), Photos, Viewer, Calendar, Announcements. Office dan Talk yang sudah terpasang tidak diubah oleh paket parity. Versi tiap aplikasi harus diperiksa kompatibilitasnya melalui App Store; jangan memasang versi paksa.

### Team Folders, Deck dan Impersonate

Eka Mulya memiliki dua Team Folders: satu folder bersama dengan kuota unlimited dan satu folder dengan kuota 100 MB. ACL lanjutan belum aktif pada contoh tersebut. Jangan membuka ACL seluruh anggota sebelum menguji role dan izin delete. Deck dapat digunakan untuk workflow Kanban (misalnya backlog, siap, berjalan, review, selesai, arsip); rancangan kolom pernah dibahas tetapi board baru belum dikonfirmasi dibuat.

Impersonate 6.0.0 diaktifkan pada Eka Mulya untuk superadmin. Opsi pembatasan grup pada `app:enable` tidak berfungsi seperti yang sempat dicoba. Multitek belum mengaktifkannya karena masih memiliki dua superadmin. Impersonate adalah fitur sensitif, bukan cara mengalihkan kewenangan manager biasa. Catat alasan akses dan gunakan sesuai kebijakan privasi organisasi.

### Trashbin dan versions

Eka Mulya memakai `trashbin_retention_obligation = '180, auto'` dan parameter `files.trash.delete = false` yang terverifikasi melalui CLI. Retensi tersebut bukan backup independen; penghapusan otomatis tetap mengikuti semantik kebijakan dan ruang disk. Pembatasan penghapusan perlu diuji pada UI dan WebDAV/API sebelum dinyatakan sebagai kontrol keamanan efektif. Multitek masih menggunakan default. Versions tetap default. Jangan menerapkan parameter yang tidak didukung versi server atau menghapus trashbin/versions massal.

## 9. Photos dan Auto Sharing Manager

Photos tidak secara otomatis memberi admin hak melihat seluruh file pengguna. Pengaturan `photosSourceFolders = ["/"]` menentukan sumber foto dari filesystem virtual akun yang dapat diakses, termasuk sharing yang sah. Ini bukan pengalihan ownership.

### Desain Auto Sharing custom

Auto Sharing & Photos Manager adalah skrip khusus yang dibuat dalam studi kasus ini, bukan aplikasi resmi Nextcloud. Skrip berjalan melalui CLI Snap menggunakan API Nextcloud dan timer systemd. Tidak menulis tabel sharing secara langsung.

```text
/usr/local/sbin/auto-sharing-photos
/var/snap/nextcloud/common/auto-sharing-photos/reconcile.php
/var/snap/nextcloud/common/auto-sharing-photos/state.json
/etc/systemd/system/auto-sharing-photos.service
/etc/systemd/system/auto-sharing-photos.timer
```

| Aspek | Eka Mulya | Multitek |
|---|---|---|
| Sumber calon sharing | Root file/folder native milik anggota non-admin yang lolos filter | Hanya folder root `DOKUMENTASI PERUSAHAAN` milik anggota non-admin |
| Tujuan | Grup `manager` | Grup `manager` |
| Pengecualian | Dotfiles, Talk, Deck, incoming/external langsung, owner admin | Sama, ditambah allowlist folder perusahaan |
| Izin maksimum baru | Folder 7 (read/update/create), file 3 (read/update) | Folder 7 |
| Sharing existing | Dipertahankan, izin existing tidak dipaksa berubah | Dipertahankan |
| Pref Photos | Root `["/"]` bagi grup terkait | Sama |

Izin numerik menggunakan bitmask Nextcloud. Folder 7 tidak menambahkan bit delete/share, tetapi kontrol ini bukan jaminan menyeluruh terhadap semua kemungkinan akses: owner, superadmin, share lain, dan ACL existing dapat memberi kewenangan berbeda. Uji user sebenarnya.

> [!WARNING]
> Kebijakan Eka Mulya lebih luas dan dapat mencakup dokumen pribadi. Jangan mengadopsinya tanpa persetujuan eksplisit pemilik/kebijakan organisasi. Untuk instalasi baru gunakan allowlist perusahaan sebagai default aman. Simulasi wajib. Folder dengan nama yang benar masih perlu dipastikan benar-benar berisi data yang boleh dibagikan.

### Instalasi dan uji pada Eka Mulya

Skrip historis: `install-auto-sharing-photos-manager-v1.0.sh`. Versi awal mengecualikan Talk tetapi belum Deck. Pada server, Deck ditambahkan ke daftar pengecualian sebelum enable. Installer pendamping privat memuat salinan dengan pengecualian tersebut sudah diperbaiki. Jangan jalankan installer ulang bila unit dan state sudah ada.

```bash
bash /tmp/install-auto-sharing-photos-manager-v1.0.sh
# Staging; timer belum aktif. Periksa hasil dan jalankan patch PSI pada bagian 13.
auto-sharing-photos preview
# Setelah semua SHARE PLAN sesuai kebijakan dan PSI bridge berhasil:
auto-sharing-photos enable
auto-sharing-photos status
```

Fungsi CLI:

| Mode | Dampak |
|---|---|
| `preview` | Simulasi, tanpa membuat sharing atau mengubah preferensi Photos |
| `apply` | Rekonsiliasi sekali setelah preview sukses |
| `enable` | Apply, lalu aktifkan timer |
| `status` | Ringkasan state dan timer |
| `pause` | Hentikan timer; tidak mencabut sharing |
| `rollback` | Pulihkan perubahan Photos dan sharing yang tercatat dibuat skrip, dengan pemeriksaan konflik |

Timer berjalan sekitar setiap lima menit setelah siklus sebelumnya selesai. `Mutasi tertunda: False` hanya menjelaskan state transaksi, bukan jaminan semua calon sharing sudah diproses. Jika batas resource/batch tercapai, calon sharing dapat menunggu siklus berikutnya.

Hasil historis Eka Mulya: proses awal mendapati 112 sharing existing yang memenuhi pemeriksaan, 0 rencana tambahan setelah pengecualian Deck. Jumlah akun yang diproses 10. Sharing sebelumnya berasal dari proses lain dan tidak otomatis dicabut oleh rollback skrip ini. Pengujian Photos oleh salah satu manager berhasil, tetapi pembuatan sharing baru dengan akun/folder baru belum diuji secara end-to-end.

## 10. Admin Audit dan Monitoring Anggota

### Mengaktifkan audit

Activity biasa tidak selalu cukup untuk pencatatan terpusat. Admin Audit menghasilkan event audit, lalu aplikasi custom Monitoring Anggota mengindeks subset event tersebut.

Backup `config.php` dan nilai key yang akan diubah. Periksa apakah `log.condition` dan target audit telah mempunyai konfigurasi lain; jangan menimpa kebijakan existing. Pada kedua server, konfigurasi yang digunakan adalah:

```bash
# Hanya setelah review konfigurasi existing dan backup.
nextcloud.occ app:enable admin_audit
nextcloud.occ config:system:set log.condition apps 0 --value=admin_audit
nextcloud.occ config:system:set log_type_audit --value=file
nextcloud.occ config:system:set logfile_audit \
  --value=/var/snap/nextcloud/current/logs/nextcloud.log
```

Global loglevel tidak perlu diturunkan menjadi debug. Pada contoh Eka Mulya loglevel 2 dipertahankan dan audit event dapat muncul melalui `log.condition`.

### Monitoring Anggota v1.2

Aplikasi khusus yang menggunakan Python/SQLite untuk membaca log secara incremental. Tidak menampilkan log mentah di browser.

| Komponen | Rancangan |
|---|---|
| App ID | `monitoringanggota` |
| Versi | 1.2.0 |
| Indexer | `/usr/local/sbin/monitoringanggota-index.py` |
| DB | `/var/snap/nextcloud/common/monitoringanggota/index.sqlite3` |
| Unit | `monitoringanggota-index.service` / `.timer` |
| Interval | 5 menit |
| Batas baca per siklus | 2 MiB |
| Retensi indeks | Maksimum 365 hari / 100.000 event |
| Dashboard / CSV | Maksimum 200 baris / 5.000 baris |
| Prioritas indexer | Nice 15, I/O idle |
| Akses | Superadmin: seluruh indeks; manager non-admin: actor grup anggota; anggota biasa: ditolak |
| Notifikasi | Belum diaktifkan |

Kategori event antara lain login/logout, akses, buat, ubah, pindah, berbagi, hapus. Indexer memiliki redaksi untuk beberapa pola token/credential dan mekanisme pembatasan riwayat; tidak menjamin setiap format log baru akan terbaca atau semua data sensitif hilang. Audit nama file dan identitas pengguna tetap data pribadi. Terapkan retensi, kontrol akses, dan kebijakan organisasi.

Instalasi/upgrade pada VM yang sesuai. Installer Eka Mulya historis v1.2 adalah **upgrade dari v1.1.0**, bukan fresh install. Untuk fresh install disediakan adaptasi installer Multitek dengan guard Eka Mulya; adaptasi baru ini hanya diperiksa sintaks, belum diuji di server produksi:

```bash
# Eka Mulya, jika versi 1.1.0 telah terpasang:
bash /tmp/install-monitoring-anggota-v1.2.sh
# ATAU fresh install (adaptasi baru, uji staging dahulu):
# bash /tmp/install-monitoring-anggota-ekamulya-fresh-v1.2.sh
# Multitek (paket parity, dijalankan dari direktori yang diekstrak):
# bash install-monitoring-anggota-multitek.sh
```

Dashboard: `https://<DOMAIN-ANDA>/index.php/apps/monitoringanggota/`.

### Bug deteksi GID PHP-FPM pada Multitek

Installer awal berhenti dengan `STOP: Tidak dapat memastikan grup worker PHP-FPM. Buka halaman Nextcloud dan ulangi.` Guard belum mengubah aplikasi pada saat itu. PHP-FPM Snap menggunakan pool worker yang dapat muncul sesuai permintaan.

```bash
systemctl show snap.nextcloud.php-fpm.service -p MainPID -p ControlGroup -p ActiveState
ps -eo pid,ppid,euid,egid,user,group,args | grep -E '[p]hp-fpm'
ps -eo egid,args | awk '$2=="php-fpm:" && $3=="pool" && $4=="www" {print $1}' | sort -u
```

Buka Nextcloud pada browser dan ulangi pemeriksaan. Cocokkan worker dengan master/service Snap yang benar (jangan mengambil GID dari PHP container lain). Pada kasus aktual worker Snap terdeteksi GID 0, lalu installer berhasil. GID 0 bukan nilai universal; jangan memaksa GID atau menggunakan chmod 777. SQLite PHP diuji terlebih dahulu, database dibuat root dengan group worker dan mode 0640. Uji dashboard nyata untuk memastikan worker bisa membaca DB.

### Verifikasi indeks

```bash
systemctl is-enabled monitoringanggota-index.timer
systemctl is-active monitoringanggota-index.timer
systemctl list-timers monitoringanggota-index.timer --all --no-pager
systemctl start monitoringanggota-index.service
systemctl show monitoringanggota-index.service -p Result -p ExecMainStatus
journalctl -u monitoringanggota-index.service -n 10 --no-pager
python3 - <<'PY'
import sqlite3
p='/var/snap/nextcloud/common/monitoringanggota/index.sqlite3'
with sqlite3.connect('file:'+p+'?mode=ro', uri=True) as db:
    print('Integritas:',db.execute('PRAGMA quick_check').fetchone()[0])
    print('Total:',db.execute('SELECT COUNT(*) FROM events').fetchone()[0])
    for row in db.execute('SELECT kind, COUNT(*) FROM events GROUP BY kind'):
        print(*row)
PY
```

Hasil Eka Mulya: awal sekitar 2.758, kemudian 2.759 event, integritas `ok`. Hasil Multitek: indeks awal 0 karena audit baru diaktifkan, kemudian 4 event login/logout; integritas `ok`, `Result=success`, `ExecMainStatus=0`. Indeks awal hanya bagian akhir log, bukan arsip seluruh aktivitas sebelumnya.

Uji dengan akun anggota: upload, buka, edit, rename, share dan hapus file dummy. Periksa admin, manager non-admin, anggota biasa, CSV dan API. Pengujian role penuh belum tercatat selesai pada kedua server. Notifikasi penghapusan serta deteksi >=10 penghapusan/10 menit pernah direncanakan, belum dipasang; SMTP belum diverifikasi.

## 11. Audit Multitek dan penyimpanan NFS

Multitek menggunakan data directory pada NFS 4.2. Sistem, database, dan layanan Snap berada di VM Multitek; file pengguna serta appdata/preview pada data directory dapat membebani NFS. Audit guest tidak cukup untuk menilai kesehatan storage fisik server NFS.

### Topologi mount yang dipertahankan

```text
NFS server: <IP-NFS>:/<EXPORT>
             |
             v
/mnt/nextcloud-remote
             |
             +-- /data -> bind mount -> /var/snap/nextcloud/common/nextcloud/data
             |
             +-- mount tambahan sesuai konfigurasi lokal
```

Audit berikut tidak mengubah `/etc/fstab` atau mount:

```bash
DATA=$(nextcloud.occ config:system:get datadirectory)
findmnt -T "$DATA" -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt -T /mnt/nextcloud-remote
nfsstat -m
nfsstat -c
# Gunakan alamat server NFS yang benar, bukan IP Eka Mulya.
# ping -c 5 <IP-NFS>
df -hT "$DATA"
```

Hasil audit Multitek: NFS 4.2, TCP, `hard`, rsize/wsize 1 MiB, rata-rata ping sekitar 0,4 ms tanpa packet loss, 19 retransmisi dari sekitar 2 juta RPC pada waktu pemeriksaan. Counter bersifat kumulatif; ambil dua sampel untuk menilai retransmisi per interval. Tidak ada perubahan mount yang dilakukan. Bind mount data directory perlu mempertahankan ketergantungan systemd terhadap mount NFS agar Nextcloud tidak menulis ke folder lokal yang kosong apabila mount gagal.

### Audit server NFS terpisah

Jalankan hanya pada server storage NFS yang telah dipastikan identitasnya:

```bash
hostname
exportfs -v
findmnt -t ext4,xfs,btrfs
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
free -h
cat /proc/pressure/io
nfsstat -s
# Jika terpasang:
iostat -xz -y 2 5
```

Mode `nfs-server` pada skrip audit Multitek hanya boleh dijalankan pada server NFS yang tepat. Percobaan pada VM Multitek ditolak oleh guard; audit fisik server NFS belum selesai. Jangan menjalankan `umount`, `mount -a`, perubahan export, `soft` mount, `no_root_squash`, `chmod -R`, atau `chown -R` untuk mengatasi gejala lambat secara coba-coba. Jangan mengubah mount ketika Nextcloud aktif.

### Skrip audit Multitek v1.1

```bash
bash /tmp/audit-optimalisasi-nextcloud-multitek-v1.1.sh audit
bash /tmp/audit-optimalisasi-nextcloud-multitek-v1.1.sh plan
# Setelah backup, review rencana dan guard resource berhasil:
bash /tmp/audit-optimalisasi-nextcloud-multitek-v1.1.sh apply-preview
```

Mode `audit` membaca identitas, mount NFS, Snap, layanan, cache, Office/Talk, jumlah grup, latensi HTTP, serta ringkasan log terbatas. Mode `plan` tidak mengubah konfigurasi. Mode `apply-preview` mengatur empat parameter preview dan membuat backup state. Jika mode tersebut sudah sukses, jangan diulang tanpa kebutuhan.

Hasil: preview 1024 x 1024, concurrency new 2, all 4. Backup berbentuk `state.json` di `/root/nextcloud-multitek-optimization/backup-*/`. Public HTTP 200 sekitar 0,223 detik setelah tahap ini. Data directory dan NFS tetap utuh.

## 12. Penyamaan fitur Multitek

Paket historis: `multitek-parity-v1.0.zip`, berisi konfigurasi dasar, audit v1.1, installer Auto Sharing, serta installer Monitoring Anggota. Ekstrak terlebih dahulu dan pastikan direktori berisi file yang dimaksud, bukan direktori induk yang memiliki subfolder tambahan.

```bash
cd /tmp/multitek-parity-v1.0
ls -l
bash configure-multitek.sh plan base
# Jika rencana sesuai:
bash configure-multitek.sh apply base
bash audit-optimalisasi-nextcloud-multitek-v1.1.sh plan
bash audit-optimalisasi-nextcloud-multitek-v1.1.sh apply-preview
```

Tahap base membuat grup manager bila belum ada, menambahkan dua superadmin existing ke manager tanpa mengurangi hak superadmin mereka, dan mengaktifkan Redis distributed. Jangan mengadopsi identitas akun yang di-hardcode pada skrip lingkungan lain.

### Staging Auto Sharing yang aman untuk Multitek

Pada preview awal, skrip lama merencanakan 98 calon sharing milik satu anggota. Di antaranya berpotensi mencakup dokumen pribadi. Karena itu **timer tidak diaktifkan sebelum filter diperketat**.

Salinan installer pada lampiran privat sudah memuat filter ini. Jika menggunakan installer asli yang belum diperbaiki, lakukan perubahan berikut pada `reconcile.php` setelah staging dan sebelum enable, dengan backup kode terlebih dahulu:

```php
$name=$node->getName();
if (!($node instanceof Folder) || $name !== 'DOKUMENTASI PERUSAHAAN') {
    $skipped++;
    continue;
}
```

Filter ditempatkan di loop calon node sebelum pembuatan sharing. Existing share tidak dicabut; hanya calon sharing baru dibatasi. Pastikan state belum mencatat sharing baru dan timer nonaktif. Jika sudah ada sharing yang tidak diinginkan, gunakan review dan rollback yang memeriksa fingerprint; jangan sekadar mengganti filter lalu menganggap share lama hilang.

Urutan fresh install menggunakan installer pendamping yang sudah berisi allowlist:

```bash
bash install-auto-sharing-photos-multitek.sh
# Periksa semua SHARE PLAN. Jalankan patch PSI bagian 13 sebelum enable.
auto-sharing-photos preview
# Hanya setelah persetujuan dan pengujian PSI:
auto-sharing-photos enable
auto-sharing-photos status
```

Hasil aktual setelah filter: `planned=0 created=0 existing=0 skipped=110 errors=0 conflicts=0`. Lima akun memperoleh konfigurasi sumber Photos; akun di luar grup tidak berubah. Tidak ada sharing pribadi baru yang dibuat oleh skrip.

### Audit dan aplikasi

```bash
bash configure-multitek.sh plan audit
bash configure-multitek.sh apply audit
bash configure-multitek.sh plan apps
bash configure-multitek.sh apply apps
bash install-monitoring-anggota-multitek.sh
```

Pada percobaan awal monitoring installer terhenti karena GID PHP-FPM tidak terdeteksi. Setelah worker tersedia, instalasi berhasil (lihat bagian 10). Backup base/audit/apps disimpan sebagai state terpisah di `/root/multitek-parity-backups/`. Rollback satu tahap tidak otomatis membatalkan semua tahap lain.

Impersonate, retensi Trashbin, notifikasi penghapusan, perubahan Team Folder ACL, Talk, dan SMTP tidak dipaksakan pada Multitek. Office dan data NFS tidak diubah oleh paket parity.

## 13. Perbaikan PSI Auto Sharing v1.2

### Gejala dan akar masalah

Auto Sharing v1.0 terus menghasilkan pesan berikut walaupun Linux menunjukkan RAM tersedia sekitar 8,4 GiB dan PSI rendah:

```text
DEFER new shares: high IO or low RAM
```

Pemeriksaan dari lingkungan PHP Snap mengungkapkan:

```text
/proc/pressure/io: GAGAL DIBACA
/proc/meminfo: OK
```

Guard lama menggunakan `file_get_contents('/proc/pressure/io')`. Jika pembacaan gagal, fungsi `pressureHigh()` mengembalikan true. Ini benar secara fail-closed, tetapi membuat semua sharing baru tertunda akibat batas isolasi Snap, bukan selalu karena I/O aktual tinggi.

Uji diagnosis di VM:

```bash
cat /proc/pressure/io
snap run --shell nextcloud.occ <<'SH'
. "$SNAP/utilities/mysql-utilities"
. "$SNAP/utilities/php-utilities"
. "$SNAP/utilities/redis-utilities"
. "$SNAP/utilities/nextcloud-utilities"
"$SNAP/bin/run-php" -r '
foreach (["/proc/pressure/io","/proc/meminfo"] as $p) {
  $v=@file_get_contents($p);
  echo $p,": ",($v===false?"GAGAL DIBACA":"OK"),PHP_EOL;
}'
SH
```

### Desain patch

```mermaid
flowchart TD
    A[Timer / CLI Auto Sharing pada VM] --> B[Host wrapper membaca PSI dan MemAvailable]
    B --> C[resource.json root-only, atomic replace]
    C --> D[PHP dalam Snap memvalidasi snapshot]
    D --> E{Valid, segar, resource cukup?}
    E -->|Ya| F[Rekonsiliasi sesuai kebijakan dan batch limit]
    E -->|Tidak| G[Tunda sharing baru]
```

File bridge: `/var/snap/nextcloud/common/auto-sharing-photos/resource.json`. Snapshot mengandung timestamp epoch, persentase PSI full, dan RAM tersedia dalam kB. Wrapper membaca kernel dari **guest VM di luar Snap**, bukan host Proxmox. Data ditulis melalui file sementara dan atomic rename, root-only; bukan endpoint HTTP. Snapshot hilang/invalid/kedaluwarsa lebih dari 30 detik atau waktu negatif menyebabkan penundaan. MemAvailable juga dicek dari dalam Snap dan dipakai nilai yang lebih konservatif.

| Parameter | Multitek v1.2 | Eka Mulya v1.2 |
|---|---:|---:|
| Ambang PSI Full avg10 | 10% | 5% |
| Minimum RAM | 1.048.576 kB | 1.572.864 kB |
| Max age snapshot | 30 detik | 30 detik |
| Max sharing baru per siklus | 20 | 5 |
| Interval timer | 5 menit | 5 menit |

Tidak menghapus pengaman resource, tidak membuat AppArmor permissive, tidak memindahkan Snap ke classic mode, dan tidak memodifikasi permission `/proc`.

### Penerapan patch sesuai server

```bash
# Multitek saja:
bash /tmp/patch-auto-sharing-multitek-v1.2.sh
# ATAU Eka Mulya saja:
# bash /tmp/patch-auto-sharing-ekamulya-v1.2.sh
```

Patch memvalidasi identitas, mem-pause timer, memperoleh lock, mencadangkan wrapper dan PHP, menyimpan salinan referensi state, mencocokkan pola kode, memasang perubahan dan memvalidasi sintaks, lalu menjalankan preview. Guard kegagalan membiarkan timer nonaktif. Patch bersifat spesifik versi v1.0, bukan installer universal/idempotent; jika versi tidak cocok, jangan memaksa replace.

Target keluaran:

```text
Patch host PSI diterapkan
No syntax errors detected
RESOURCE host: full avg10=... MemAvailable=... kB
Mode=preview anggota=... manager=...
SUMMARY planned=... created=0 ... errors=0 conflicts=0
RESOURCE SNAP OK: full=... mem=... age=...s
SELESAI STAGING
```

`planned` tidak harus nol, tetapi semua rencana harus sesuai kebijakan. Pada Eka Mulya, review sangat penting karena kebijakan lebih luas daripada Multitek. Hanya jika sesuai, aktifkan:

```bash
auto-sharing-photos enable
auto-sharing-photos status
systemctl is-active auto-sharing-photos.timer
journalctl -u auto-sharing-photos.service -n 15 --no-pager
```

Pada Multitek hasil preview dan apply: 0 sharing baru, 110 dilewati, tidak ada error/konflik, snapshot PSI terbaca. Pada Eka Mulya: 112 existing dipertahankan, 10 akun diproses, timer tetap berjalan. Pengukuran resource dari host VM muncul pada journal siklus berikutnya. Bukti realisasi sharing baru tetap memerlukan akun/folder pengujian yang disetujui.

### Rollback PSI

Gunakan `rollback.sh` yang dicetak patch (direktori `/root/backup-multitek-psi-v1.2-*` atau `/root/backup-ekamulya-psi-v1.2-*`). Rollback kode menonaktifkan timer dan mengembalikan wrapper serta PHP, **tidak memulihkan state lama atau mencabut sharing yang sudah dibuat**. Jika ingin mencabut perubahan sharing yang tercatat, gunakan mode rollback aplikasi secara terpisah dengan pemeriksaan konflik. Jangan menyalin `state-reference.json` lama di atas state aktif.

## 14. Troubleshooting pemutaran video

Gejala pada Multitek: browser laptop dapat memutar video, sementara HP awalnya gagal. Audit menemukan Viewer 8.0.0, Photos 8.0.0, NextGallery 0.4.48 aktif, FFmpeg host terpasang tetapi tidak ada dalam Snap. Beberapa preview HTTP 404 muncul.

**Streaming video dan pembuatan thumbnail adalah dua mekanisme berbeda.** FFmpeg untuk Movie preview tidak berarti video ditranscode otomatis agar kompatibel dengan browser/HP. Tidak semua video MP4 menggunakan codec H.264/AAC.

### Buat video uji kompatibel

Jika FFmpeg host tersedia, gunakan file sintetis baru, bukan video pribadi:

```bash
ffmpeg -nostdin -hide_banner -loglevel error -n \
  -f lavfi -i 'testsrc2=size=640x360:rate=25' \
  -f lavfi -i 'sine=frequency=440:sample_rate=44100' \
  -t 5 -c:v libx264 -threads 1 -pix_fmt yuv420p \
  -c:a aac -movflags +faststart /tmp/TEST-VIDEO-NEXTCLOUD.mp4
ffprobe -v error -show_entries stream=codec_name,codec_type \
  -of compact /tmp/TEST-VIDEO-NEXTCLOUD.mp4
```

Transfer video uji ke laptop via SSH/SCP lalu upload lewat Files, jangan menyalin langsung ke data directory dan melakukan scan massal. Uji file yang sama, akun sama, dari laptop, browser HP, aplikasi Nextcloud HP, Photos dan NextGallery jika digunakan. Download lalu putar secara lokal untuk membedakan masalah codec dari streaming.

Jika khusus aplikasi Android, cek versi aplikasi, restart aplikasi, hapus cache saja (jangan hapus data akun), periksa status offline dan sinkronisasi. Jangan menghapus file lokal yang belum tersinkron.

### Monitoring HTTP tanpa menampilkan nama file/token

Jalankan setelah memastikan lokasi log Apache pada versi Snap yang digunakan. Buka video dari HP selama monitoring.

```bash
timeout 90s tail -n 0 -F /var/snap/nextcloud/current/logs/apache_access.log \
| python3 -u -c '
import sys,re
from urllib.parse import unquote
for line in sys.stdin:
    m=re.search(r"\"(GET|HEAD|PROPFIND) (.*?) HTTP/[^\"]+\" (\d{3})",line)
    if not m: continue
    method,url,status=m.groups()
    url=unquote(url).lower()
    if "test-video-nextcloud.mp4" in url: kind="TEST VIDEO"
    elif "/preview" in url: kind="THUMBNAIL"
    elif url.count("remote.php/dav")>1: kind="DAV DUPLIKAT"
    elif "remote.php" in url: kind="WEBDAV"
    elif "/download" in url: kind="DOWNLOAD"
    else: continue
    device="ANDROID" if "android" in line.lower() else "IPHONE" if "iphone" in line.lower() else "LAINNYA"
    print(device,method,kind,"HTTP",status)
'
```

`Ctrl+C` dapat menghasilkan `KeyboardInterrupt`; ini bukan kerusakan Nextcloud. Status 124 dari timeout merupakan akhir interval monitoring yang normal.

| HTTP | Arti dalam diagnosis |
|---|---|
| 200 | Request berhasil, bukan selalu bukti playback lengkap |
| 206 | Partial Content; mendukung pembacaan byte range |
| 207 | Multi-Status untuk WebDAV PROPFIND |
| 403 | Izin atau kebijakan akses menolak request |
| 404 preview | Preview tidak tersedia; dapat terjadi pada file tanpa provider |
| 404 DAV | Endpoint/path file salah atau tidak ditemukan; perlu korelasi |
| 416 | Range tidak dapat dipenuhi |
| 500/502/504 | Error server/upstream/timeout; periksa log dan resource |

Hasil Multitek: WebDAV 207, 200 dan 206 terdeteksi dari Android, pengguna mengonfirmasi video kembali dapat diputar melalui HP. Tidak ada perubahan konfigurasi streaming dalam tahap ini. Penyebab awal tidak diketahui secara pasti. Banyak HTTP 404 pada thumbnail masih terjadi; tidak dapat dipastikan semua 404 berasal dari video. Lanjutkan ke Movie provider untuk memperbaiki preview.

## 15. Instalasi FFmpeg dan uji thumbnail Snap

Movie provider belum diaktifkan secara default pada konfigurasi kasus ini. Perintah `command -v ffmpeg` di Ubuntu menemukan `/usr/bin/ffmpeg`, tetapi Snap tidak melihat binary itu. Solusi yang teruji adalah menggunakan static build di direktori Snap common. Ini workaround komunitas, bukan paket FFmpeg yang dipelihara resmi oleh Nextcloud Snap. Binary tersebut juga tidak ikut patch keamanan dari paket Ubuntu.

### Download dan verifikasi integritas

Rilis yang dipakai dalam sesi ini: FFmpeg static Linux x86_64 `n8.1.3-41-ga8029b6528-20261125`, archive 146,6 MiB; ukuran terpasang dua binary sekitar 335 MiB. Kedua server berhasil memverifikasi checksum dan menghasilkan JPEG melalui PHP Snap.

Sebelum memakai rilis ini kembali, periksa dukungan, lisensi dan advisory keamanan. Pilih build terpelihara dari sumber tepercaya yang kompatibel dengan Snap/arsitektur. Checksum dari kanal distribusi yang sama memeriksa integritas download, tetapi tidak menggantikan verifikasi provenance/signature independen. Jangan menjalankan binary tak dikenal sebagai root.

Contoh download historis (dijalankan di VM Nextcloud yang sudah diidentifikasi; pilih satu VM, bukan Proxmox):

```bash
(
set -Eeuo pipefail
umask 077
case "$(hostname -s)" in ekamulyaoffice|multitekoffice) ;; *) exit 1;; esac
[ "$(id -u)" = 0 ] && [ "$(uname -m)" = x86_64 ] || exit 1
BASE=/var/snap/nextcloud/common/video-preview-tools
# Pastikan PSI dan RAM memenuhi batas lokal sebelum tahap ini.
cat /proc/pressure/io
free -h
df -h /var/tmp "$BASE" 2>/dev/null || df -h /var/tmp /var/snap/nextcloud/common
# Gunakan disk, bukan tmpfs /tmp pada Eka Mulya.
WORK=$(mktemp -d /var/tmp/nextcloud-ffmpeg-XXXXXXXX)
trap 'rm -rf -- "$WORK"' EXIT
cd "$WORK"
URL='https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-25-12-41'
FILE='ffmpeg-n8.1.3-41-ga8029b6528-linux64-gpl-8.1.tar.xz'
curl -fL --retry 3 --connect-timeout 20 --max-time 600 "$URL/$FILE" -o "$FILE"
curl -fL --retry 3 --max-time 60 "$URL/checksums.sha256" -o checksums.sha256
awk -v f="$FILE" '$2==f || $2=="*"f' checksums.sha256 > selected.sha256
[ "$(wc -l < selected.sha256)" = 1 ]
sha256sum -c selected.sha256
# Review PSI sebelum ekstraksi; gunakan prioritas rendah.
nice -n 15 ionice -c 3 tar --no-same-owner --no-same-permissions -xJf "$FILE"
[ ! -L "$BASE" ]
install -d -o root -g root -m 0755 "$BASE"
for BIN in ffmpeg ffprobe; do
    SRC=$(find "$WORK" -type f -path "*/bin/$BIN" -print -quit)
    [ -n "$SRC" ] && [ ! -L "$BASE/$BIN" ]
    if [ -e "$BASE/$BIN" ]; then
        cmp -s "$SRC" "$BASE/$BIN" || { echo "STOP: binary $BIN berbeda"; exit 1; }
    else
        install -o root -g root -m 0755 "$SRC" "$BASE/$BIN"
    fi
    "$BASE/$BIN" -version | head -n 1
 done
)
```

Contoh di atas mendemonstrasikan pemasangan manual. Installer Eka Mulya v1.1 memiliki guard domain/data directory, pemeriksaan resource otomatis, backup/rollback, dan validasi lebih lengkap; gunakan installer pendamping untuk lingkungan tersebut. Jangan ekstrak atau download ulang apabila binary sudah lolos validasi dan hanya konfigurasi yang tertunda.

### Buat test fixture dan uji dalam Snap

Gunakan direktori khusus, bukan data directory pengguna. `-nostdin`, input `/dev/null` dan timeout dengan `-k` mencegah pengulangan bug terminal yang dialami Eka Mulya.

```bash
(
set -Eeuo pipefail
case "$(hostname -s)" in ekamulyaoffice|multitekoffice) ;; *) exit 1;; esac
BASE=/var/snap/nextcloud/common/video-preview-tools
TEST=$(mktemp -d "$BASE/test-XXXXXXXX")
chmod 0755 "$TEST"
nice -n 15 ionice -c 3 timeout -k 5s 30s "$BASE/ffmpeg" \
  -nostdin -hide_banner -loglevel error -n \
  -f lavfi -i 'testsrc2=size=320x180:rate=10' -t 2 \
  -c:v libx264 -threads 1 -pix_fmt yuv420p -movflags +faststart \
  "$TEST/test.mp4" </dev/null
chmod 0644 "$TEST/test.mp4"
(umask 077; printf '%s\n' "$TEST" > "$BASE/test-path")
timeout -k 5s 90s nice -n 15 ionice -c 3 snap run --shell nextcloud.occ <<'SH'
set -e
. "$SNAP/utilities/mysql-utilities"
. "$SNAP/utilities/php-utilities"
. "$SNAP/utilities/redis-utilities"
. "$SNAP/utilities/nextcloud-utilities"
"$SNAP/bin/run-php" -r '
$b="/var/snap/nextcloud/common/video-preview-tools";
$t=trim(file_get_contents($b."/test-path"));
foreach ([[$b."/ffprobe","-v","error","-show_entries","stream=codec_name","-of","compact",$t."/test.mp4"],
          [$b."/ffmpeg","-nostdin","-n","-loglevel","error","-threads","1","-ss","0.5","-i",$t."/test.mp4","-frames:v","1",$t."/test.jpg"]] as $cmd) {
    $p=proc_open($cmd,[0=>["file","/dev/null","r"],1=>STDOUT,2=>STDERR],$pipes);
    if (!is_resource($p)||proc_close($p)!==0) exit(1);
}
$i=@getimagesize($t."/test.jpg");
if (!$i || $i[2]!==IMAGETYPE_JPEG) exit(1);
printf("THUMBNAIL OK: %d bytes\n",filesize($t."/test.jpg"));'
SH
)
```

Multitek menghasilkan thumbnail 17.181 bytes (fixture awal 640 x 360). Eka Mulya menghasilkan 8.359 bytes (fixture kecil 320 x 180). Ukuran bukan ukuran kualitas atau performa yang dapat dibandingkan langsung karena fixture berbeda. Pengujian CLI membuktikan binary dapat berjalan dalam konteks OCC Snap; tetap perlu uji web worker dan aplikasi nyata.

Jika gagal `Permission denied`, periksa izin file, confinement, arsitektur, dependensi binary dan journal. Jangan menonaktifkan AppArmor/Snap confinement. Jangan aktifkan provider sebelum uji berhasil.

## 16. Aktivasi thumbnail dan pembatasan resource

Pengaturan akhir yang berhasil:

| Parameter | Multitek | Eka Mulya |
|---|---:|---:|
| `preview_max_x` | 1024 | 1024 |
| `preview_max_y` | 1024 | 1024 |
| `preview_concurrency_new` | 2 | 1 |
| `preview_concurrency_all` | 4 | 2 |
| `preview_ffmpeg_path` | `/var/snap/nextcloud/common/video-preview-tools/ffmpeg` | Sama |
| `preview_ffprobe_path` | `/var/snap/nextcloud/common/video-preview-tools/ffprobe` | Sama |
| Provider Movie | Aktif | Aktif |
| Strategi | On-demand | On-demand |

Konfigurasi concurrency membatasi proses preview di tingkat Nextcloud, bukan jaminan limit thread FFmpeg, CPU quota, atau IOPS per proses. Jangan menambahkan cron pre-generation, Preview Generator, scan semua file, atau penghapusan cache massal tanpa pengukuran dan kapasitas memadai.

### Backup parameter sebelum mengaktifkan provider

Untuk prosedur generik berikut, gunakan hostname yang cocok, uji Snap berhasil, serta pastikan resource stabil. Jangan jalankan jika provider sudah aktif dan bekerja. Installer Eka Mulya/skrip resume pendamping memiliki rollback otomatis; contoh manual ini menekankan parameter yang perlu disimpan.

```bash
(
set -Eeuo pipefail
umask 077
case "$(hostname -s)" in ekamulyaoffice|multitekoffice) ;; *) exit 1;; esac
BACKUP=$(mktemp -d /root/backup-nextcloud-preview-manual-XXXXXXXX)
cp -a /var/snap/nextcloud/current/nextcloud/config/config.php "$BACKUP/config.php"
nextcloud.occ config:list system | python3 -c '
import sys,json
s=json.load(sys.stdin)["system"]
keys=["enabledPreviewProviders","preview_ffmpeg_path","preview_ffprobe_path",
      "preview_max_x","preview_max_y","preview_concurrency_new","preview_concurrency_all"]
if s.get("enable_previews",True) is not True: sys.exit("STOP: preview nonaktif")
print(json.dumps({k:s[k] for k in keys if k in s},indent=2))' > "$BACKUP/keys.json"
echo "BACKUP: $BACKUP"
)
```

Periksa `keys.json` lokal. Jika provider custom sudah ada, pertahankan array tersebut dan tambahkan Movie; jangan menggantinya dengan daftar default. Jika FFmpeg path sudah dikonfigurasi, jangan timpa tanpa memastikan tujuan perubahan. Daftar default yang digunakan pada Nextcloud 35.0.3 dalam studi kasus (10 provider + Movie):

```json
[
  "OC\\Preview\\PNG", "OC\\Preview\\JPEG", "OC\\Preview\\GIF",
  "OC\\Preview\\BMP", "OC\\Preview\\XBitmap", "OC\\Preview\\Krita",
  "OC\\Preview\\WebP", "OC\\Preview\\MarkDown", "OC\\Preview\\TXT",
  "OC\\Preview\\OpenDocument", "OC\\Preview\\Movie"
]
```

Untuk versi lain, periksa default provider dari dokumentasi/kode versi tersebut. Menyetel `enabledPreviewProviders` mengganti daftar eksplisit; tidak otomatis melakukan append terhadap default. OCC menerima JSON melalui `--type=json`.

### Perintah aktivasi setelah backup dan validasi

```bash
# Khusus VM yang telah divalidasi dan belum memiliki konfigurasi FFmpeg.
BASE=/var/snap/nextcloud/common/video-preview-tools
nextcloud.occ config:system:set preview_ffmpeg_path --value="$BASE/ffmpeg"
nextcloud.occ config:system:set preview_ffprobe_path --value="$BASE/ffprobe"
nextcloud.occ config:system:set preview_max_x --type=integer --value=1024
nextcloud.occ config:system:set preview_max_y --type=integer --value=1024
# Contoh Eka Mulya; untuk Multitek gunakan 2 dan 4.
nextcloud.occ config:system:set preview_concurrency_new --type=integer --value=1
nextcloud.occ config:system:set preview_concurrency_all --type=integer --value=2
# Hanya untuk konfigurasi yang sebelumnya memakai daftar default Nextcloud 35.0.3.
nextcloud.occ config:system:set enabledPreviewProviders --type=json --value='[
"OC\\Preview\\PNG","OC\\Preview\\JPEG","OC\\Preview\\GIF","OC\\Preview\\BMP",
"OC\\Preview\\XBitmap","OC\\Preview\\Krita","OC\\Preview\\WebP","OC\\Preview\\MarkDown",
"OC\\Preview\\TXT","OC\\Preview\\OpenDocument","OC\\Preview\\Movie"]'
```

Jika salah satu perintah gagal, berhenti dan pulihkan key yang berubah dari backup. Jangan mengeksekusi provider baru apabila preflight gagal. Pada Eka Mulya, pakai resume script bagian berikut untuk melanjutkan dari binary yang sudah diuji tanpa download ulang.

### Verifikasi dan uji visual

```bash
nextcloud.occ config:system:get enabledPreviewProviders
nextcloud.occ config:system:get preview_ffmpeg_path
nextcloud.occ config:system:get preview_ffprobe_path
for KEY in preview_max_x preview_max_y preview_concurrency_new preview_concurrency_all; do
    echo "$KEY"; nextcloud.occ config:system:get "$KEY"
done
nextcloud.occ status
```

Upload file sintetis baru dengan nama baru agar menghindari cache client lama. Buka satu folder berisi satu atau dua video. Uji thumbnail melalui laptop dan HP; cek pemutaran, foto lama dan Office. Tidak perlu restart Nextcloud dalam penerapan yang berhasil. Tidak semua HTTP 404 akan hilang karena tipe file lain dapat tidak memiliki provider.

## 17. Troubleshooting installer Eka Mulya

### Masalah 1: Installer berhenti tanpa output

Awalnya diduga ekstraksi TAR lambat karena nice/ionice. Pemeriksaan sesi SSH kedua menunjukkan ekstraksi selesai; installer menunggu proses `timeout 30 ... ffmpeg`, sementara timeout dan FFmpeg sama-sama berstatus `TN`, `wchan=do_signal_stop` selama lebih dari enam menit.

```bash
ps -eo pid,ppid,pgid,tpgid,stat,ni,pcpu,pmem,etime,wchan:24,comm \
| grep -E 'ffmpeg|ffprobe|timeout|tar|xz|bash'
```

Status `T` menunjukkan proses stopped karena sinyal, bukan sekadar CPU/I/O rendah. Dugaan kuat ialah FFmpeg mencoba membaca terminal ketika berjalan di background process group. Installer v1.0 belum memakai `-nostdin`. Timeout biasa juga tidak menjamin terminasi proses stopped.

Pemulihan aktual: dua PID proses pengujian diperiksa melalui `/proc/<PID>/cmdline` dan `/proc/<PID>/status` untuk memastikan parent/command/state, kemudian hanya kedua proses yang macet dihentikan. PID lama tidak dicantumkan sebagai perintah karena PID dapat didaur ulang. Jangan gunakan `killall ffmpeg`, `pkill -f ffmpeg`, atau menghentikan PHP-FPM. Jangan menjalankan installer kedua ketika yang pertama masih berjalan.

### Perbaikan installer v1.1

| Masalah v1.0 | Perbaikan |
|---|---|
| FFmpeg stdin aktif | `-nostdin` dan `</dev/null` untuk pembuatan fixture |
| Timeout biasa | `timeout -k 5s 30s` / `timeout -k 5s 90s` |
| `/tmp` merupakan tmpfs 3,6 GiB | Ekstraksi dialihkan ke `/var/tmp` dan guard disk disesuaikan |
| Tidak ada informasi progres setelah checksum | Tambah banner binary terpasang dan video uji |

Jalankan versi yang sudah diperbaiki, bukan v1.0 historis:

```bash
bash -n /tmp/optimalisasi-thumbnail-ekamulya-v1.1.sh
bash /tmp/optimalisasi-thumbnail-ekamulya-v1.1.sh </dev/null
```

Installer v1.1 memvalidasi hostname/domain/filesystem/versi, lock, ruang minimal 2 GiB, PSI di bawah 5%, dan RAM minimal 1,5 GiB; menyimpan backup, verifikasi checksum, tidak menimpa binary berbeda, menguji JPEG dalam Snap dan baru mengubah lima key konfigurasi. Resolusi 1024 sudah diatur sebelumnya, sehingga tidak termasuk lima key tersebut.

### Masalah 2: PSI naik setelah FFmpeg berhasil

Output aktual:

```text
RESOURCE: PSI full=0.37% ...
RESOURCE: PSI full=2.15% ...
THUMBNAIL OK: 8359 bytes
RESOURCE: PSI full=42.35% ...
STOP: resource belum cukup; ulangi saat sepi
```

Pengaman bekerja **sebelum perubahan konfigurasi**. Tidak perlu download 146,6 MiB atau ekstraksi lagi. Pastikan `ffmpeg`, `ffprobe`, `test-path`, JPEG dan backup `keys.json` serta `rollback.sh` masih tersedia. Tunggu kondisi stabil dengan cara mengukur ulang, bukan mematikan guard.

### Resume konfigurasi tanpa download

Contoh audit awal:

```bash
for I in 1 2 3; do
    date
    cat /proc/pressure/io
    grep MemAvailable /proc/meminfo
    [ "$I" = 3 ] || sleep 10
done
ls -lh /var/snap/nextcloud/common/video-preview-tools/
```

Dalam sesi ini resume melakukan tiga pengukuran PSI/RAM/disk selama sekitar 20 detik, memastikan konfigurasi belum berubah dibanding backup, lalu mengaktifkan Movie dengan rollback otomatis. Skrip `resume-thumbnail-ekamulya.sh` di lampiran menerima satu argumen berupa direktori backup aktual. Jangan gunakan backup dari server atau instalasi lain.

```bash
bash /tmp/resume-thumbnail-ekamulya.sh /root/backup-ekamulya-video-preview-XXXXXXXX
```

Ganti `XXXXXXXX` dengan nama yang ditampilkan installer. Pada eksekusi sukses historis, PSI tiga kali 0,97%, 2,33%, 1,42%; lima parameter berhasil disimpan. Tidak diperlukan restart atau ekstraksi ulang. Setelah aktivasi PSI sempat 9,59%, kemudian turun dan kembali melonjak saat monitoring berikutnya; lanjutkan evaluasi pada bagian 18.

## 18. Verifikasi akhir dan hasil pengukuran

### Multitek Office

| Pemeriksaan | Hasil aktual |
|---|---|
| Streaming laptop dan Android | Berhasil menurut uji pengguna |
| HTTP WebDAV Range | HTTP 206 terdeteksi |
| FFmpeg / FFprobe Snap | Berhasil dieksekusi, thumbnail uji 17.181 bytes |
| Thumbnail video | Pengguna mengonfirmasi sudah terlihat |
| RAM tersedia setelah aktivasi | 8,4 GiB |
| CPU idle saat sampel interval | 81–90% |
| PSI Full avg10 setelah aktivasi | 0,91% |
| Auto Sharing | 5 akun, 0 sharing baru, 0 error/konflik pada apply terakhir |
| Monitoring Anggota | 4 login/logout, SQLite `ok` |
| NFS | Aktif; server storage belum diaudit langsung |

### Eka Mulya

| Pemeriksaan | Hasil aktual |
|---|---|
| FFmpeg / FFprobe Snap | Berhasil; thumbnail uji 8.359 bytes |
| Movie provider | Aktif, concurrency 1/2 |
| Thumbnail video | Pengguna mengonfirmasi berhasil pada akhir sesi |
| RAM tersedia saat audit akhir | 3,7 GiB |
| CPU idle saat sampel terakhir | 96,09% |
| Swap terpakai | Sekitar 1 GiB |
| PSI Full avg10 setelah audit | 1,92% |
| Utilisasi disk virtual sampel terakhir | 1,45% |
| Auto Sharing | 10 akun, timer aktif, tidak ada mutasi tertunda pada status akhir |
| Monitoring Anggota | v1.2 aktif, SQLite `ok` pada pengujian sebelumnya |

Perbandingan PSI selama troubleshooting Eka Mulya:

| Tahap | Full avg10 |
|---|---:|
| Awal installer v1.1 | 0,37% |
| Setelah download | 2,15% |
| Setelah uji JPEG | 42,35% (aktivasi dihentikan) |
| Resume, pengukuran 1 | 0,97% |
| Resume, pengukuran 2 | 2,33% |
| Resume, pengukuran 3 | 1,42% |
| Setelah aktivasi | 9,59% |
| Monitoring berikutnya, puncak | 15,31% |
| Audit terakhir | 1,92% |

Pada interval monitoring 5 detik tidak terlihat proses FFmpeg, tetapi proses yang selesai di antara sampel bisa terlewat. Tidak cukup bukti untuk menyimpulkan FFmpeg adalah penyebab lonjakan. Audit terakhir juga dilakukan setelah lonjakan mereda.

`iostat` Eka Mulya menunjukkan rata-rata sejak boot latensi tulis `sda` 103,37 ms dan `dm-0` 178,38 ms, sementara sampel terakhir hanya 3,75 ms dan 4,00 ms. Rata-rata penulisan `pidstat` selama 10 detik audit: MySQL 27,04 kB/s, journal 21,47 kB/s, Redis 15,51 kB/s. Tidak ada pelaku dominan yang terbukti ketika sampel diambil. Prioritas perbaikan berikutnya adalah mengukur saat lonjakan, bukan menyesuaikan database secara spekulatif.

### Monitoring ringan ketika masalah terulang

```bash
for I in $(seq 1 12); do
    date -u
    cat /proc/pressure/io
    grep MemAvailable /proc/meminfo
    ps -C ffmpeg,ffprobe -o pid,pcpu,pmem,etime
    [ "$I" = 12 ] || sleep 5
done
```

Untuk korelasi, jalankan `iostat -xz -y 2 30` dan `pidstat -d 2 30` di sesi lain pada VM saat gejala terjadi. Jika diperlukan, lakukan audit read-only host Proxmox pada interval waktu yang sama. Catat waktu UTC agar mudah membandingkan log. Jangan menjalankan benchmark disk destruktif, `fio` write test, atau scan seluruh storage produksi.

### Status fitur kedua server

| Fitur | Multitek | Eka Mulya |
|---|---|---|
| Redis distributed / APCu / locking | Aktif | Aktif |
| Photos dan Viewer | Aktif | Aktif |
| Thumbnail video | Teruji visual | Teruji visual |
| Streaming laptop/Android | Teruji | Perlu uji lintas perangkat lengkap bila belum dilakukan |
| Movie preview / FFmpeg | Aktif | Aktif |
| Auto Sharing PSI v1.2 | Aktif, allowlist | Aktif, kebijakan lebih luas |
| Monitoring Anggota v1.2 | Aktif, indexing teruji | Aktif, indexing teruji |
| Uji sharing baru dan role lengkap | Belum terdokumentasi selesai | Belum terdokumentasi selesai |
| Office | Discovery teruji; edit/save belum lengkap | Dapat dibuka kembali; uji kolaborasi menyeluruh belum tercatat |
| Talk | Aplikasi aktif; koneksi panggilan belum teruji berhasil | Aplikasi tersedia; uji panggilan belum tercatat lengkap |
| Impersonate | Belum diaktifkan | Aktif untuk superadmin |
| Trashbin 180 hari | Default | Dikonfigurasi |
| Pembatasan delete trashbin | Belum | CLI terkonfirmasi, UI/API belum |
| Notifikasi penghapusan | Belum | Belum |
| Backup independen dan restore | Belum terverifikasi | Belum terverifikasi |

## 19. Backup rollback dan pemulihan

### Inventaris rollback

Simpan daftar lokasi berikut dalam catatan administrasi privat. `*` adalah pola nama, bukan path untuk langsung dijalankan. Pilih direktori backup yang dicetak oleh tahap yang tepat; jangan otomatis memilih backup terbaru jika ada beberapa operasi.

| Operasi | Lokasi backup/pemulihan |
|---|---|
| Office working Eka Mulya | `/root/backup-office-working-*` |
| Admin Audit Eka Mulya | `/root/config-before-audit-*.php` |
| Proxy Eka Mulya | `/root/config-before-proxy-*.php` |
| Auto Sharing v1.0 | `/root/backup-auto-sharing-photos-v1.0-*`, state aktif di Snap common |
| Monitoring Eka Mulya | `/root/backup-monitoringanggota-v1.1-*` (nama backup historis upgrade v1.2) |
| Monitoring fresh Multitek | `/root/backup-monitoringanggota-fresh-*` |
| Parity base/audit/apps | `/root/multitek-parity-backups/*/state.json` |
| Preview awal Multitek | `/root/nextcloud-multitek-optimization/backup-*/state.json` |
| PSI patch Multitek | `/root/backup-multitek-psi-v1.2-*/rollback.sh` |
| PSI patch Eka Mulya | `/root/backup-ekamulya-psi-v1.2-*/rollback.sh` |
| Video preview Multitek | `/root/backup-video-preview-*/config.php` |
| Video preview Eka Mulya | `/root/backup-ekamulya-video-preview-*/rollback.sh` dan `keys.json` |

### Rollback thumbnail

Eka Mulya: gunakan skrip rollback dari installer yang berhasil, yang mengembalikan lima parameter dari JSON lama. Pada Multitek, ketiga key Movie provider/FFmpeg sebelumnya tidak ada, sehingga rollback historisnya:

```bash
# HANYA Multitek, jika tidak ada perubahan konfigurasi lain sejak aktivasi.
nextcloud.occ config:system:delete enabledPreviewProviders
nextcloud.occ config:system:delete preview_ffmpeg_path
nextcloud.occ config:system:delete preview_ffprobe_path
```

Jika mengikuti backup manual tujuh parameter pada bagian 16, gunakan pemulihan berdasarkan snapshot berikut. Isi path backup secara eksplisit, review diff konfigurasi terlebih dahulu, dan jangan menimpa perubahan admin lain yang terjadi setelah snapshot.

```bash
BACKUP='/root/backup-nextcloud-preview-manual-XXXXXXXX' # Ganti path
python3 - "$BACKUP/keys.json" <<'PY'
import json,sys,subprocess
s=json.load(open(sys.argv[1]))
keys=['enabledPreviewProviders','preview_ffmpeg_path','preview_ffprobe_path',
      'preview_max_x','preview_max_y','preview_concurrency_new','preview_concurrency_all']
for k in keys:
    cmd=['nextcloud.occ','config:system:set',k,'--type=json','--value='+json.dumps(s[k])] if k in s else ['nextcloud.occ','config:system:delete',k]
    subprocess.run(cmd,check=True)
print('Rollback parameter selesai')
PY
```

Binary, cache preview, dan file asli tidak perlu dihapus. Apabila rollback gagal di tengah jalan, periksa key per key dan selesaikan dengan backup yang sama; jangan mengklaim rollback sukses sebelum verifikasi.

### Rollback Auto Sharing dan Monitoring

```bash
# Hentikan siklus Auto Sharing tanpa mencabut file sharing:
auto-sharing-photos pause
# Hanya jika ingin membatalkan perubahan yang dikelola Auto Sharing:
auto-sharing-photos rollback
# Untuk rollback kode PSI, jalankan rollback.sh patch yang benar (lihat tabel).
```

Mode rollback sharing menggunakan state dan pemeriksaan fingerprint; share existing di luar skrip tetap dipertahankan. Perubahan manual yang berkonflik harus direview. Rollback kode PSI tidak sama dengan rollback sharing. Jangan mengembalikan state referensi lama ke sistem live.

Monitoring: gunakan rollback installer masing-masing. Verifikasi apakah timer dihentikan dan app/versi dipulihkan sesuai backup. Jangan menghapus indeks secara manual jika ada kewajiban retensi audit. Parity: `bash configure-multitek.sh rollback /root/multitek-parity-backups/<backup>/state.json`; rollback dapat mempertahankan grup manager untuk menghindari kerusakan ACL dan hanya menonaktifkan app yang baru diaktifkan. Audit preview: gunakan mode `rollback` dari audit v1.1 dengan state tepat. Periksa tiap hasil.

### Backup independen: pekerjaan penting yang masih terbuka

Backup konfigurasi tidak mencakup database, seluruh file, keys/encryption, external storage, maupun data aplikasi. Snapshot pada datastore yang sama tidak melindungi dari kegagalan disk/host.

Sebelum perubahan produksi yang lebih berisiko:

1. Inventaris data directory, database, config, custom app, encryption keys (jika ada), external mount, serta versi Snap.
2. Tentukan target backup independen yang cukup ruang, terenkripsi, dan tidak bergantung pada storage fisik produksi yang sama.
3. Buat backup konsisten database dan file dengan metode resmi yang sesuai versi Snap. Jika perlu maintenance mode, jadwalkan dan siapkan prosedur mematikannya kembali; jangan menjalankan backup penuh di root VM yang kekurangan ruang.
4. Untuk Multitek, backup harus mencakup NFS secara konsisten dengan database; snapshot guest saja tidak mencakup seluruh data pada server NFS eksternal.
5. Untuk Eka Mulya, audit pernah menemukan jadwal backup Proxmox tetapi hanya backup lama yang terlihat. Jadwal bukan bukti backup terkini atau kemampuan restore. Periksa log job, lokasi target, kapasitas, retensi dan backup VM yang benar.
6. Lakukan uji restore pada VM terisolasi, dengan akses publik dimatikan, lalu cek login, file, database, group/share dan Office. Dokumentasikan RPO/RTO.
7. Jangan menyertakan Agent2 dalam perubahan atau pengujian ini.

## 20. Checklist pengujian dan pemeliharaan

### Checklist operasional setelah perubahan

- [ ] Hostname dan data directory sesuai target; bukan host Proxmox/Agent2.
- [ ] Backup dan rollback parameter tersedia serta dapat dibaca administrator.
- [ ] `nextcloud.occ status`: installed, tidak maintenance, tidak memerlukan upgrade DB.
- [ ] Login pengguna normal melalui HTTPS dan aplikasi HP.
- [ ] Files: upload, download, rename, edit, hapus file dummy.
- [ ] Photos: thumbnail foto dan video terlihat pada folder kecil.
- [ ] Video: play dan seek; cek Android/laptop dan format yang kompatibel.
- [ ] Office: buka, edit, simpan, buka ulang, uji dua pengguna.
- [ ] Auto Sharing: preview sesuai kebijakan; tidak ada folder pribadi baru yang terbagi tanpa persetujuan.
- [ ] Auto Sharing: buat satu folder pengujian yang disetujui, cek share ke manager dan akses anggota biasa.
- [ ] Monitoring: SQLite quick_check, timer sukses, peran admin/manager/anggota dan CSV.
- [ ] I/O: ukur sebelum, saat, dan sesudah aktivitas; rollback jika degradasi terkait perubahan berkelanjutan.
- [ ] Backup independen dan restore diuji.

Checklist ini untuk digunakan kembali; bukan klaim seluruh tes tersebut sudah dilakukan.

### Pemeliharaan berkala

| Frekuensi yang disarankan | Pemeriksaan |
|---|---|
| Harian | Status layanan, disk bebas, timer, error baru dan keberhasilan backup |
| Mingguan | PSI, latensi disk, pertumbuhan preview/cache, indeks monitoring, share baru dan ACL |
| Bulanan | Update keamanan Snap/app/FFmpeg, uji file video dan Office, review hak admin/manager |
| Berkala sesuai RPO/RTO | Uji restore, audit RAID/SMART/NFS, kebijakan retensi dan akses |

Setelah update Snap/Nextcloud, ulangi tes FFmpeg dalam Snap, provider, PHP-FPM worker, API internal custom apps, dan patch PSI. Custom PHP yang menggunakan bootstrap Nextcloud dapat membutuhkan penyesuaian versi. Jangan otomatis menjalankan installer fresh pada aplikasi yang sudah ada.

### Roadmap setelah sesi selesai

1. Verifikasi backup independen dan restore kedua server (prioritas risiko data).
2. Audit fisik server NFS Multitek, pengukuran storage host Eka Mulya saat lonjakan.
3. Dashboard Monitoring Kesehatan Server: sampling ringan 60 detik, riwayat PSI, CPU, RAM, swap, kapasitas dan status service. Ini baru rancangan, belum diimplementasikan.
4. Uji end-to-end akses Monitoring Anggota/Auto Sharing, review kebijakan privasi Eka Mulya.
5. Penyamaan retensi Trashbin dan pembatasan delete setelah tes UI/API; keputusan Impersonate Multitek.
6. Notifikasi penghapusan dan anomali setelah SMTP serta batas frekuensi/privasi disetujui.
7. Optimasi Office lebih lanjut berdasarkan korelasi log dan storage, bukan perubahan coba-coba.
8. Uji Talk/WebRTC terpisah: akses web melalui Cloudflare Tunnel tidak otomatis menyediakan TURN/media relay. STUN/TURN, browser/HP dan jaringan perlu didiagnosis tersendiri; jangan mengubah Talk yang tidak terkait thumbnail.

## 21. Katalog skrip dan kronologi perubahan

### Skrip pendamping privat

Arsip pendamping `skrip-pendukung-nextcloud-privat.zip` berisi salinan sumber skrip dari sesi ini dan koreksi yang sebelumnya dilakukan langsung melalui terminal. Arsip merupakan bantuan reproduksi, bukan installer yang boleh dijalankan sekaligus atau paket software resmi. Review seluruh kode, guard, kebijakan sharing, versi, dan backup sebelum eksekusi. Simpan di repositori privat/penyimpanan administrasi; jangan unggah ke GitHub publik tanpa menyamarkan identitas infrastruktur dan melakukan review keamanan.

| File dalam arsip | Fungsi dan status |
|---|---|
| `multitek-parity-v1.0/configure-multitek.sh` | Plan/apply base, audit, apps, impersonate opsional; rollback |
| `multitek-parity-v1.0/audit-optimalisasi-nextcloud-multitek-v1.1.sh` | Audit, plan, preview, rollback dan mode NFS server |
| `multitek-parity-v1.0/install-auto-sharing-photos-multitek.sh` | Installer staging, dengan koreksi allowlist perusahaan dari sesi ini |
| `multitek-parity-v1.0/install-monitoring-anggota-multitek.sh` | Monitoring Anggota fresh install v1.2 |
| `install-auto-sharing-photos-manager-v1.0.sh` | Eka Mulya, installer staging dengan pengecualian Deck yang ditambahkan pada sesi |
| `install-monitoring-anggota-v1.2.sh` | Upgrade Monitoring Anggota Eka Mulya dari v1.1.0 |
| `install-monitoring-anggota-ekamulya-fresh-v1.2.sh` | Adaptasi baru fresh install, dari kode Multitek; belum diuji di VM Eka Mulya |
| `patch-auto-sharing-multitek-v1.2.sh` | PSI bridge dan rollback kode Multitek |
| `patch-auto-sharing-ekamulya-v1.2.sh` | PSI bridge, 5 sharing/siklus dan rollback kode Eka Mulya |
| `optimalisasi-thumbnail-ekamulya-v1.1.sh` | Installer FFmpeg dengan perbaikan stdin/timeout/tmpfs |
| `resume-thumbnail-ekamulya.sh` | Aktivasi lima parameter dari hasil uji sebelumnya, tanpa download ulang |
| `README-PRIVAT.txt` | Cara pakai, batasan dan perubahan terhadap sumber asli |
| `SHA256SUMS` | Checksum berkas arsip (bukan signature keamanan) |

Versi installer thumbnail v1.0 yang macet sengaja tidak dimasukkan sebagai installer aktif. Audit Multitek v1.0 yang salah membaca datadir juga digantikan v1.1. Jangan menginstal ulang aplikasi hanya karena arsip tersedia. Skrip pendamping telah diperiksa sintaks lokal Bash; tidak dijalankan lagi terhadap server produksi dari proses pembuatan dokumentasi.

### Kronologi studi kasus

| Urutan | Kejadian | Keputusan akhir |
|---:|---|---|
| 1 | Excel/Office lambat pada Eka Mulya | Audit HTTP, CODE, cache, guest/host, storage |
| 2 | Latensi fisik tinggi, host berbagi HDD | Tidak mengubah Agent2; hardware/backup menjadi agenda terpisah |
| 3 | Cache dan trusted proxy ditinjau | Redis distributed dan konfigurasi IP proxy lokal diterapkan |
| 4 | Reset Office mengosongkan WOPI URL; update CODE | Konfigurasi working dipulihkan; Office kembali terbuka |
| 5 | Peran admin/manager dan Photos ditata | Akses sesuai grup dan sharing yang sah |
| 6 | Auto Sharing awal mendeteksi Deck | Deck dikecualikan; existing share dipertahankan |
| 7 | Admin Audit dan Monitoring Anggota berkembang hingga v1.2 | Indexer incremental, SQLite dan timer aktif |
| 8 | Audit Multitek v1.0 salah membaca datadir | v1.1 memperbaiki getter dan menerapkan preview 1024, concurrency 2/4 |
| 9 | Penyamaan fitur Multitek | Grup manager, cache, audit, app; kedua admin tetap |
| 10 | Simulasi 98 calon sharing termasuk data pribadi | Allowlist perusahaan, preview ulang: 0 calon sharing |
| 11 | Monitoring Multitek gagal deteksi worker | Warm request/browser, verifikasi worker Snap; instalasi sukses |
| 12 | Auto Sharing selalu defer meski PSI rendah | Snapshot PSI host VM ke Snap; fail-closed dipertahankan |
| 13 | Video gagal dibuka pada HP | Uji codec H.264/AAC, WebDAV 206; pengguna mengonfirmasi kembali bisa |
| 14 | Thumbnail 404, FFmpeg tidak tersedia dalam Snap | Static build diverifikasi dan diuji melalui PHP Snap |
| 15 | Movie provider Multitek aktif | Thumbnail teruji visual, resource memadai |
| 16 | PSI Eka Mulya v1.2 | Ambang 5%, RAM 1,5 GiB, batch 5; timer aktif |
| 17 | Installer thumbnail Eka Mulya v1.0 stopped | v1.1: nostdin, timeout kill-after, var/tmp |
| 18 | Thumbnail test sukses tetapi PSI 42,35% | Guard stop; tidak download ulang, resume setelah tiga pengukuran stabil |
| 19 | PSI kembali naik lalu turun | Pertahankan concurrency 1/2; identifikasi storage saat lonjakan di masa depan |
| 20 | Pengguna mengonfirmasi thumbnail Eka Mulya berhasil | Konfigurasi multimedia kedua server dipertahankan |

## 22. Referensi teknis

Sumber teknis untuk memeriksa ulang ketika versi berubah (tautan dokumentasi, bukan klaim bahwa semua versi memiliki perilaku identik):

- [Nextcloud Administration Manual — konfigurasi server](https://docs.nextcloud.com/server/latest/admin_manual/configuration_server/index.html)
- [Nextcloud — parameter config.php](https://docs.nextcloud.com/server/latest/admin_manual/configuration_server/config_sample_php_parameters.html)
- [Nextcloud — memory caching](https://docs.nextcloud.com/server/latest/admin_manual/configuration_server/caching_configuration.html)
- [Nextcloud — reverse proxy configuration](https://docs.nextcloud.com/server/latest/admin_manual/configuration_server/reverse_proxy_configuration.html)
- [Nextcloud — OCC command](https://docs.nextcloud.com/server/latest/admin_manual/configuration_server/occ_command.html)
- [Nextcloud — logging](https://docs.nextcloud.com/server/latest/admin_manual/configuration_server/logging_configuration.html)
- [Nextcloud — backup](https://docs.nextcloud.com/server/latest/admin_manual/maintenance/backup.html)
- [Nextcloud Snap — proyek dan wiki](https://github.com/nextcloud-snap/nextcloud-snap/wiki)
- [Nextcloud Server — source code](https://github.com/nextcloud/server/tree/v35.0.3)
- [Nextcloud Office — admin documentation](https://docs.nextcloud.com/server/latest/admin_manual/office/index.html)
- [Linux kernel — PSI](https://docs.kernel.org/accounting/psi.html)
- [Proxmox VE — administration guide](https://pve.proxmox.com/pve-docs/pve-admin-guide.html)
- [FFmpeg — dokumentasi command-line termasuk `-nostdin`](https://ffmpeg.org/ffmpeg.html)
- [FFmpeg — download dan sumber build](https://ffmpeg.org/download.html)
- [FFmpeg static build — repositori distribusi yang dipakai](https://github.com/FFmpeg-Builds/FFmpeg-Builds)
- [GNU Coreutils — timeout](https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html)

**Sumber studi kasus:** percakapan administrasi dan hasil terminal 26 November 2026, termasuk audit awal Eka Mulya, pengukuran host Proxmox, audit/plan Multitek, log installer dan patch, aktivasi thumbnail Eka Mulya, dan konfirmasi visual pengguna pada kedua server. Informasi historis bukan pengganti pemeriksaan ulang sebelum eksekusi. Dokumentasi ini tidak menyertakan log mentah, alamat internal, atau credential.

---

**Kesimpulan:** pemutaran video Multitek, thumbnail video kedua server, cache, Auto Sharing dengan PSI bridge, serta indexing Monitoring Anggota telah berhasil pada pengujian yang dicatat. Konfigurasi dibuat berbeda sesuai kapasitas penyimpanan masing-masing. Pekerjaan yang tersisa adalah backup independen, validasi hak akses penuh, dan analisis lonjakan I/O yang intermiten. Agent2 tidak termasuk dalam perubahan Nextcloud ini.
