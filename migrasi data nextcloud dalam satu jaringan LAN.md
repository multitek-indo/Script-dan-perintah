# Migrasi Data NEXTCLOUD dalam Satu Jaringan LAN

**Manual Book / Standard Operating Procedure (SOP)**  
**Skenario utama:** Migrasi penyimpanan data Nextcloud Snap dari satu VPS/VM ke VPS/VM lain menggunakan NFSv4 melalui LAN, tanpa memindahkan aplikasi dan database.  
**Versi dokumen:** 1.0 — 20 November 2026  
**Status contoh kasus:** Koneksi NFS dan tes baca/tulis **berhasil**; penyalinan data dan cutover **belum dimulai** pada akhir pemeriksaan.  
**Sasaran penggunaan:** Administrator Linux, Ubuntu Server, dan Proxmox; dapat diadaptasi ke VM atau VPS lain.

> **Peringatan:** Dokumen ini berisi perintah yang dapat memformat disk, mengubah mount, dan menghentikan layanan. Jangan menyalin seluruh perintah tanpa membaca keterangan **SERVER**, **PRASYARAT**, dan **RISIKO** pada setiap tahap. Bagian *persiapan dari nol* hanya untuk server tujuan yang BELUM disiapkan. Untuk contoh `tosbos`, disk sudah diformat dan NFS telah aktif: **JANGAN ULANGI format `/dev/sdb`**.

---

## Daftar Isi

1. [Tujuan, batasan, dan gambaran arsitektur](#1-tujuan-batasan-dan-gambaran-arsitektur)
2. [Inventaris lingkungan dan parameter untuk penggunaan ulang](#2-inventaris-lingkungan-dan-parameter-untuk-penggunaan-ulang)
3. [Rencana kerja, dampak layanan, dan pemeriksaan awal](#3-rencana-kerja-dampak-layanan-dan-pemeriksaan-awal)
4. [Mempersiapkan disk storage pada server tujuan](#4-mempersiapkan-disk-storage-pada-server-tujuan)
5. [Menginstal dan mengamankan NFS Server](#5-menginstal-dan-mengamankan-nfs-server)
6. [Mengonfigurasi NFS Client di server aplikasi](#6-mengonfigurasi-nfs-client-di-server-aplikasi)
7. [Inventaris data Nextcloud Snap dan storage eksternal](#7-inventaris-data-nextcloud-snap-dan-storage-eksternal)
8. [Backup dan persiapan penyalinan](#8-backup-dan-persiapan-penyalinan)
9. [Penyalinan awal online menggunakan rsync](#9-penyalinan-awal-online-menggunakan-rsync)
10. [Maintenance, backup database, dan sinkronisasi final](#10-maintenance-backup-database-dan-sinkronisasi-final)
11. [Pengalihan mount dan pengamanan boot](#11-pengalihan-mount-dan-pengamanan-boot)
12. [Mengaktifkan kembali dan memvalidasi Nextcloud](#12-mengaktifkan-kembali-dan-memvalidasi-nextcloud)
13. [Rollback dan pemulihan darurat](#13-rollback-dan-pemulihan-darurat)
14. [Pembersihan data lama dan TRIM](#14-pembersihan-data-lama-dan-trim)
15. [Troubleshooting](#15-troubleshooting)
16. [Operasional, monitoring, dan backup berkala](#16-operasional-monitoring-dan-backup-berkala)
17. [Template migrasi ulang ke VPS lain](#17-template-migrasi-ulang-ke-vps-lain)
18. [Checklist final dan catatan pelaksanaan](#18-checklist-final-dan-catatan-pelaksanaan)
19. [Referensi resmi](#19-referensi-resmi)

---

## 1. Tujuan, batasan, dan gambaran arsitektur

### 1.1 Tujuan

Memindahkan **data utama Nextcloud** dan, jika dipilih, **folder eksternal lokal** ke server penyimpanan lain melalui jaringan LAN. Pengguna tetap mengakses domain Nextcloud yang sama. Aplikasi Nextcloud, database, sertifikat/Cloudflared, dan layanan lain di server sumber **tidak dimigrasikan**.

```text
Pengguna (browser / desktop / HP)
             |
       HTTPS / Cloudflare Tunnel
             |
        VM 100 — multitekoffice
        192.168.18.9
        Nextcloud Snap + database + aplikasi lainnya
             |
           NFSv4.2 lewat LAN
             |
        VM 104 — tosbos
        192.168.18.44
        /home/office.multititekindo.com
        /dev/sdb1, ext4
             |
        data/       (data utama Nextcloud)
        port3/      (external storage lokal)
```

**Sifat solusi:** Penyimpanan tersentralisasi pada server tujuan, bukan cluster/HA. Jika VM penyimpanan atau jalur LAN mati, file Nextcloud bisa tidak tersedia atau operasi I/O tersangkut. NFS bukan backup. Tetap diperlukan cadangan independen.

### 1.2 Yang ikut / tidak ikut

| Item | Perlakuan |
|---|---|
| Direktori data utama Nextcloud | Disalin, lalu dialihkan ke NFS saat cutover |
| Folder PORT3 (`/home/backup/port3`) | Disalin terpisah, lalu bind mount ke `/mnt/port3` jika ingin dipindahkan |
| Subfolder MANUAL BOOK | Sudah termasuk di dalam PORT3; **jangan dihitung ganda** |
| External Storage `/nextcloudem` via WebDAV | **Tidak otomatis ikut**, karena merupakan koneksi ke server eksternal |
| Database Nextcloud | **Tetap di VM 100**; dibuat backup untuk pemulihan |
| Konfigurasi dan Snap Nextcloud | Tetap di VM 100; di-backup |
| Docker Odoo, Portainer, CCTV, dll. | Tidak diubah; periksa lebih dahulu bila aplikasi tersebut memakai PORT3 |
| TosBot di VM 104 | Tidak dipindahkan atau diubah |

---

## 2. Inventaris lingkungan dan parameter untuk penggunaan ulang

### 2.1 Contoh kasus nyata (November 2026)

| Parameter | Sumber (VM 100) | Tujuan (VM 104) |
|---|---|---|
| Host Proxmox | `t560proxmox` | `tos` |
| Hostname Ubuntu | `multitekoffice` | `tosbos` |
| IP LAN | `192.168.18.9/24` | `192.168.18.44/24` |
| IP Tailscale (opsional) | `100.123.222.1` | `100.67.28.36` |
| Sistem | Ubuntu 24.04 | Ubuntu 26.04 |
| Aplikasi | Nextcloud Snap 35.0.3 | NFS Server + TosBot |
| Data utama | `/var/snap/nextcloud/common/nextcloud/data` | `/home/office.multititekindo.com/data` |
| Data PORT3 | `/home/backup/port3` (bind mount ke `/mnt/port3`) | `/home/office.multititekindo.com/port3` |
| Mount NFS pada klien | `/mnt/nextcloud-remote` | — |
| Disk virtual data | VM 100: 320 GiB | `/dev/sdb`, 762 GiB virtual |
| Partisi dan FS tujuan | — | `/dev/sdb1` ext4, label `NC_STORAGE` |
| Data terukur | Utama ~76 GiB, PORT3 ~23 GiB | Filesystem melapor ~711 GiB tersedia sebelum transfer |

**Jangan menganggap 762 GiB virtual = ruang fisik 762 GiB.** Proxmox dengan LVM-thin dapat menjanjikan kapasitas virtual lebih besar daripada backing fisiknya. Pengguna kasus ini memilih melewati audit kapasitas host `tos`; risiko tersebut tetap berlaku. Hentikan transfer jika muncul `No space left on device`, error I/O, atau thin pool penuh.

### 2.2 Parameter yang wajib diganti untuk migrasi berikutnya

```bash
# CONTOH SAJA — jangan langsung jalankan sebagai konfigurasi otomatis.
SRC_HOST="multitekoffice"                 # server aplikasi
DST_HOST="tosbos"                         # server storage
SRC_IP="192.168.18.9"
DST_IP="192.168.18.44"
DST_DISK="/dev/sdb"                       # DISK YANG SUDAH DIPASTIKAN BENAR
DST_PART="/dev/sdb1"
DST_ROOT="/home/office.multititekindo.com"
CLIENT_NFS="/mnt/nextcloud-remote"
NC_DATA="/var/snap/nextcloud/common/nextcloud/data"
LOCAL_EXTRA="/home/backup/port3"
EXTRA_MOUNT="/mnt/port3"
```

Pada VPS lain, **semua** IP, nama disk, nama direktori, dan jenis instalasi Nextcloud harus ditemukan ulang. Prosedur khusus Snap tidak otomatis sesuai untuk Nextcloud Docker, paket Debian, atau Nextcloud AIO.

---

## 3. Rencana kerja, dampak layanan, dan pemeriksaan awal

### 3.1 Tahap kerja

| Fase | Downtime? | Sifat | Kriteria lanjut |
|---|---|---|---|
| Persiapan server storage | Tidak | Infrastruktur | Disk tujuan terpasang benar |
| Konfigurasi NFS & uji akses | Tidak | Infrastruktur | Koneksi baca/tulis sukses |
| Penyalinan awal `rsync` | Tidak (umumnya) | **Copy**, bukan pemindahan | Tidak ada error dan data terlihat |
| Backup final, maintenance, final rsync | Ya | Jendela maintenance | Backup dan sinkronisasi konsisten |
| Cutover mount | Ya | Mengubah sumber file aktif | Mount yang benar terverifikasi |
| Uji aplikasi | Ya, lalu dibuka | Validasi | Upload/download/sharing berhasil |
| Penghapusan data lama | Jauh setelah cutover | **Berisiko tidak dapat dibatalkan** | Backup independen, rollback, dan uji reboot berhasil |

### 3.2 Pemeriksaan dasar (tanpa perubahan)

**SERVER SUMBER — VM 100:**

```bash
hostname
ip -4 -br addr
snap list nextcloud
nextcloud.occ status
nextcloud.occ config:system:get datadirectory
nextcloud.occ files_external:list
findmnt /mnt/port3
df -hT
```

**SERVER TUJUAN — VM 104:**

```bash
hostname
ip -4 -br addr
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
findmnt /home/office.multititekindo.com
exportfs -v
```

**Bila diizinkan memeriksa backing Proxmox (direkomendasikan namun pada kasus ini dilewati):**

```bash
# DI HOST PROXMOX, BUKAN DI DALAM VM
pvesm status
qm config 104
lvs -a -o lv_name,lv_size,data_percent,metadata_percent
```

### 3.3 Aturan keselamatan

- Jangan **format** disk yang sudah berisi file.
- Jangan gunakan `rsync --delete` saat penyalinan awal atau tanpa verifikasi dan backup.
- Jangan membuat snapshot besar pada thin pool sumber yang hampir penuh.
- Jangan menganggap tes `ping` membuktikan NFS/port 2049 dapat diakses.
- Jangan menghapus folder asli sampai storage baru dan backup independen berhasil diuji.
- Gunakan NFS di LAN privat tepercaya atau VPN Layer 3 yang mendukung NFS, **bukan melalui Cloudflared HTTP Tunnel**.
- Pastikan aplikasi non-Nextcloud yang menggunakan `/mnt/port3` diberhentikan sebelum pengalihan folder itu.
- Pastikan data yang sudah dipindah tidak memiliki aktifitas tulis selama rollback; jika sudah aktif ditulis, lakukan rekonsiliasi terlebih dahulu.

---

## 4. Mempersiapkan disk storage pada server tujuan

> **UNTUK VPS/VM BARU SAJA. Jangan ulangi Tahap 4.2 pada `tosbos` karena `/dev/sdb1` sudah berhasil diformat dan digunakan.**

**SERVER TUJUAN — root@tosbos**

### 4.1 Identifikasi disk dan cek signature (hanya baca)

```bash
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS,MODEL
sudo wipefs -n /dev/sdb
sudo blkid /dev/sdb /dev/sdb1 2>/dev/null || true
```

`wipefs -n` hanya membaca signature. Ketiadaan signature bukan jaminan mutlak disk tidak pernah berisi data. Pastikan disk yang benar dari inventaris hypervisor dan kepemilikan data.

### 4.2 Inisialisasi disk baru (DESTRUKTIF — opsional)

**Prasyarat:** disk sudah disetujui untuk dihapus, tidak digunakan oleh OS/bot/aplikasi lain, dan identitas disk sudah diverifikasi.

```bash
# HANYA UNTUK DISK KOSONG BARU — PERINTAH INI MENGHAPUS STRUKTUR PARTISI!
sudo apt update
sudo apt install -y parted
sudo parted -s /dev/sdb mklabel gpt
sudo parted -s /dev/sdb mkpart primary ext4 1MiB 100%
sudo partprobe /dev/sdb

# FORMAT — DATA LAMA PADA /dev/sdb1 AKAN HILANG!
sudo mkfs.ext4 -L NC_STORAGE /dev/sdb1
```

### 4.3 Mount pada folder pilihan

```bash
sudo mkdir -p /home/office.multititekindo.com
sudo mount /dev/sdb1 /home/office.multititekindo.com
findmnt /home/office.multititekindo.com
df -hT /home/office.multititekindo.com
```

**Penting:** Pastikan folder tujuan kosong **sebelum** mount; jika ada isi di bawah mount point, isi tersebut akan tertutup sementara selama disk terpasang.

### 4.4 Mount permanen berdasarkan UUID

```bash
sudo cp -a /etc/fstab /etc/fstab.bak-before-nc-storage
sudo blkid -s UUID -o value /dev/sdb1
sudo nano /etc/fstab
```

Tambahkan **satu baris** dengan UUID hasil `blkid` (bukan placeholder literal):

```fstab
UUID=GANTI_DENGAN_UUID_SDB1 /home/office.multititekindo.com ext4 defaults 0 2
```

```bash
sudo systemctl daemon-reload
findmnt /home/office.multititekindo.com
sudo findmnt --verify
```

Jangan menambah entri ganda. Penggantian lokasi mount lama (`/srv/nextcloud-storage`) ke folder tujuan pada contoh sudah dilakukan; jangan diulang.

### 4.5 Proteksi agar NFS tidak mengekspor direktori OS saat disk tidak terpasang

Pada konfigurasi export nanti gunakan opsi `mountpoint`. Dengan demikian ekspor NFS tidak boleh beroperasi di folder biasa yang ada di root filesystem ketika disk data tidak ter-mount.

---

## 5. Menginstal dan mengamankan NFS Server

**SERVER TUJUAN — root@tosbos**

### 5.1 Instalasi (jika belum ada)

```bash
sudo apt install -y nfs-kernel-server
sudo systemctl enable --now nfs-kernel-server
systemctl status nfs-kernel-server
```

`active (exited)` dapat normal pada unit induk NFS; periksa juga `exportfs -v` dan uji mount dari klien.

### 5.2 Konfigurasi export

```bash
sudo mkdir -p /etc/exports.d
sudo nano /etc/exports.d/nextcloud.exports
```

**Konfigurasi yang benar-benar dipakai pada contoh saat tes berhasil:**

```exports
/home/office.multititekindo.com 192.168.18.9(rw,sync,no_subtree_check,no_root_squash,mountpoint)
```

Penjelasan:

- `192.168.18.9`: hanya klien VM 100, bukan seluruh internet/subnet.
- `rw`: bisa baca/tulis.
- `sync`: penulisan disinkronkan sesuai semantik NFS.
- `no_subtree_check`: mengurangi masalah pada export direktori.
- `mountpoint`: mencegah export jika disk data tidak dipasang.
- `no_root_squash`: **berisiko tinggi**; mengizinkan root VM sumber bertindak sebagai root pada export. Pada kasus ini digunakan karena root sumber perlu membuat/mempertahankan file dan sudah diuji. Untuk desain baru, lebih aman memakai `root_squash` dengan akun/UID/GID layanan dan ACL yang direncanakan secara eksplisit.

Terapkan:

```bash
sudo exportfs -ra
sudo systemctl restart nfs-kernel-server
sudo exportfs -v
```

Harus terlihat hanya klien `192.168.18.9` pada path export yang dimaksud. Jangan ekspor seluruh `/home` atau seluruh root filesystem.

### 5.3 Firewall

Jika firewall aktif, izinkan **TCP 2049** hanya dari `192.168.18.9`, pada VM tujuan dan/atau firewall hypervisor. Contoh untuk sistem yang benar-benar memakai UFW:

```bash
sudo ufw status verbose
# HANYA JIKA UFW MEMANG AKTIF DAN ATURAN SSH SUDAH AMAN:
sudo ufw allow from 192.168.18.9 to any port 2049 proto tcp
```

Jangan menjalankan `ufw enable` secara membabi buta pada VPS jarak jauh karena bisa memutus SSH. NFS `sec=sys` tidak mengenkripsi isi file; gunakan segmen privat yang dipercaya atau tunnel VPN jaringan yang sesuai.

### 5.4 Verifikasi tujuan

```bash
findmnt /home/office.multititekindo.com
exportfs -v
sudo ss -lnt | grep ':2049' || true
```

---

## 6. Mengonfigurasi NFS Client di server aplikasi

**SERVER SUMBER — root@multitekoffice**

### 6.1 Uji LAN dan instal client

```bash
ping -c 4 192.168.18.44
sudo apt update
sudo apt install -y nfs-common rsync tmux
```

### 6.2 Mount sementara terlebih dahulu

```bash
sudo mkdir -p /mnt/nextcloud-remote
sudo mount -t nfs -o vers=4.2,hard \
  192.168.18.44:/home/office.multititekindo.com \
  /mnt/nextcloud-remote
findmnt /mnt/nextcloud-remote
df -hT /mnt/nextcloud-remote
```

Verifikasi bahwa FSTYPE adalah `nfs4` dan SOURCE menunjuk ke server tujuan yang benar. Bila mount gagal, jangan membuat atau menyalin file ke direktori lokal `/mnt/nextcloud-remote`.

### 6.3 Izin Nextcloud Snap

```bash
sudo snap connect nextcloud:removable-media
snap connections nextcloud | grep removable-media || true
```

Ini diperlukan untuk akses Snap ke storage eksternal pada `/mnt` atau `/media`.

### 6.4 Tes tulis kecil

```bash
# Pastikan NFS benar-benar terpasang sebelum menulis.
findmnt -rn -M /mnt/nextcloud-remote -o FSTYPE | grep -Eq '^nfs4?$' \
  || { echo 'STOP: NFS tidak terpasang'; exit 1; }

sudo touch /mnt/nextcloud-remote/test-nfs.txt
ls -l /mnt/nextcloud-remote/test-nfs.txt
sudo rm /mnt/nextcloud-remote/test-nfs.txt
```

**Hasil kasus:** Tes `touch`, `ls`, `rm` dari VM 100 berhasil. Tes yang sama di VM 104 pada path `/mnt/nextcloud-remote` salah sasaran karena mount tersebut hanya ada di VM 100.

Jika `Permission denied`, periksa hak akses, UID/GID, dan pengaturan `root_squash` dari server tujuan. Hindari `chmod -R 777`.

---

## 7. Inventaris data Nextcloud Snap dan storage eksternal

**SERVER SUMBER — root@multitekoffice**

```bash
snap list nextcloud
nextcloud.occ config:system:get datadirectory
nextcloud.occ config:system:get maintenance
nextcloud.occ files_external:list
sudo du -sh /var/snap/nextcloud/common/nextcloud/data
sudo du -sh /home/backup/port3
findmnt /mnt/port3
```

Hasil contoh:

```text
Data utama: /var/snap/nextcloud/common/nextcloud/data = 76 GiB
PORT3:      /home/backup/port3 = 23 GiB
MANUAL BOOK: subfolder dari PORT3, sudah termasuk 23 GiB
Total salinan awal sekitar 99 GiB
```

Struktur target:

```text
/home/office.multititekindo.com/
├── data/                 <- salinan data utama
├── port3/                <- salinan PORT3, termasuk MANUAL BOOK
└── migration-backups/    <- salinan konfigurasi dan dump DB untuk pekerjaan migrasi
```

Periksa *apakah ada aplikasi lain* yang menggunakan `/home/backup/port3` dan apakah mount `/mnt/port3` berasal dari bind mount di `/etc/fstab`, service, atau manual:

```bash
findmnt /mnt/port3
findmnt -T /home/backup/port3
sudo grep -nE 'port3|nextcloud' /etc/fstab || true
systemctl cat mnt-port3.mount 2>/dev/null || true
```

**Penting:** `nextcloud.occ files_external:list` mencatat mount lokal `/PORT3`, `/MANUAL BOOK`, dan mount Nextcloud WebDAV `/nextcloudem`. WebDAV eksternal bukan data lokal yang otomatis masuk rsync.

---

## 8. Backup dan persiapan penyalinan

### 8.1 Backup independen adalah syarat cutover

Simpan **database + konfigurasi + salinan data atau backup yang teruji** di media lain. Menyalin data ke server tujuan yang sama **bukan** cadangan yang independen dari server tujuan. Jika belum ada tempat backup, penyalinan awal boleh dilakukan, tetapi **jangan cutover** sampai opsi pemulihan memadai.

Simpan pula daftar user/share dan identitas storage agar audit perubahan dapat dilakukan. Jangan tampilkan isi `config.php` atau database dump di chat publik karena berisi kredensial/kunci sensitif.

### 8.2 Folder tujuan dan perlindungan awal

**SERVER SUMBER:**

```bash
# Pastikan ini NFS; jika bukan, STOP.
findmnt -rn -M /mnt/nextcloud-remote -o FSTYPE | grep -Eq '^nfs4?$' \
  || { echo 'STOP: NFS tidak terpasang'; exit 1; }

sudo mkdir -p /mnt/nextcloud-remote/{data,port3,migration-backups}
sudo chmod 700 /mnt/nextcloud-remote/migration-backups
```

### 8.3 Backup konfigurasi awal

```bash
sudo cp -a /var/snap/nextcloud/current/nextcloud/config/config.php \
  /mnt/nextcloud-remote/migration-backups/config.php.before-migration
sudo cp -a /etc/fstab \
  /mnt/nextcloud-remote/migration-backups/fstab.vm100.before-migration
```

File backup tersebut sebaiknya juga disalin ke media independen yang aksesnya dibatasi. Jangan memakai snapshot VM besar pada thin pool sumber yang hampir penuh tanpa memastikan kapasitas.

---

## 9. Penyalinan awal online menggunakan rsync

> **Fase ini tidak mengubah data aktif Nextcloud.** File bisa berubah selama proses berjalan; akan ada sinkronisasi final saat maintenance.

**SERVER SUMBER — root@multitekoffice**

### 9.1 Gunakan tmux

```bash
tmux new -s migrasi-nextcloud
```

Untuk lepas tanpa menghentikan rsync: `Ctrl+B`, lalu `D`. Untuk masuk kembali:

```bash
tmux attach -t migrasi-nextcloud
```

### 9.2 Salin data utama

```bash
set -o pipefail
rsync -aHAX --numeric-ids --partial --info=progress2 \
  /var/snap/nextcloud/common/nextcloud/data/ \
  /mnt/nextcloud-remote/data/ \
  2>&1 | tee -a /root/rsync-nextcloud-data.log
printf 'Exit rsync data: %s\n' "$?"
```

Perhatikan garis miring `/` di akhir source: **isi folder** disalin ke destination, tanpa lapisan direktori ekstra.

### 9.3 Salin PORT3

```bash
set -o pipefail
rsync -aHAX --numeric-ids --partial --info=progress2 \
  /home/backup/port3/ \
  /mnt/nextcloud-remote/port3/ \
  2>&1 | tee -a /root/rsync-nextcloud-port3.log
printf 'Exit rsync port3: %s\n' "$?"
```

`-aHAX` mempertahankan owner/group, waktu, hardlink, ACL, xattrs **sejauh didukung NFS**. Jika ada `Operation not supported` atau error metadata, jangan diam-diam mengabaikannya: catat, periksa kebutuhan metadata, dan koreksi sebelum cutover. Tidak ada `--delete` pada penyalinan awal.

### 9.4 Periksa hasil awal

```bash
sudo du -sh /mnt/nextcloud-remote/data /mnt/nextcloud-remote/port3
sudo ls -la /mnt/nextcloud-remote/data | head
sudo ls -la /mnt/nextcloud-remote/port3 | head
sudo find /mnt/nextcloud-remote/data -maxdepth 1 \
  \( -name '.ocdata' -o -name '.ncdata' \) -print
```

**Ukuran sama bukan bukti data identik.** Periksa log rsync, exit status, file penanda, serta uji sample file. Jika penyalinan terputus, ulangi perintah rsync yang sama — hanya file yang belum sinkron akan diperiksa/ditransfer kembali.

### 9.5 Batas aman transfer

Jika ada:

- `No space left on device`
- `Input/output error`
- `Transport endpoint is not connected`
- `Permission denied` atau `Operation not supported` pada metadata penting

**hentikan pekerjaan migrasi**, jangan hapus sumber, dan tangani penyebabnya terlebih dahulu. Kapasitas filesystem remote yang terlihat besar tidak membuktikan ruang fisik thin pool hypervisor cukup.

---

## 10. Maintenance, backup database, dan sinkronisasi final

> **Fase downtime.** Lakukan setelah fase online sukses, backup independen ada, dan pengguna diberi pemberitahuan.

### 10.1 Inventaris kondisi sebelum maintenance

**SERVER SUMBER:**

```bash
nextcloud.occ status
nextcloud.occ config:system:get datadirectory
nextcloud.occ files_external:list
findmnt /mnt/port3
findmnt /mnt/nextcloud-remote
```

Catat output ke log administrasi tanpa menyebarkan kredensial.

### 10.2 Aktifkan maintenance mode

```bash
sudo nextcloud.occ maintenance:mode --on
sudo nextcloud.occ config:system:get maintenance
```

Harus `true`. Hentikan juga **semua penulis PORT3 di luar Nextcloud** (pekerjaan cron, backup, rsync, SMB, aplikasi lain). Maintenance mode Nextcloud *tidak otomatis menghentikan* penulis filesystem dari luar aplikasi.

### 10.3 Dump database ketika layanan database masih aktif

```bash
umask 077
sudo nextcloud.mysqldump > /mnt/nextcloud-remote/migration-backups/nextcloud-db.sql
sudo test -s /mnt/nextcloud-remote/migration-backups/nextcloud-db.sql \
  && echo 'Dump database tidak kosong'
```

**Penting:** Jalankan `nextcloud.mysqldump` **sebelum** `snap stop nextcloud`, sebab perintah `snap stop nextcloud` juga dapat menghentikan DB Snap.

Periksa error command dan kemampuan restore dump pada lingkungan uji bila memungkinkan. Dump bukan backup lengkap tanpa file dan konfigurasi.

### 10.4 Hentikan Nextcloud Snap

```bash
sudo snap stop nextcloud
snap services nextcloud
```

Jangan menganggap PORT3 sudah bebas; periksa proses eksternal terpisah.

### 10.5 Sinkronisasi final

```bash
set -o pipefail
rsync -aHAX --numeric-ids --partial --info=progress2 \
  /var/snap/nextcloud/common/nextcloud/data/ \
  /mnt/nextcloud-remote/data/ \
  2>&1 | tee -a /root/rsync-nextcloud-data-final.log
printf 'Exit final data: %s\n' "$?"

rsync -aHAX --numeric-ids --partial --info=progress2 \
  /home/backup/port3/ \
  /mnt/nextcloud-remote/port3/ \
  2>&1 | tee -a /root/rsync-nextcloud-port3-final.log
printf 'Exit final port3: %s\n' "$?"
```

Lakukan dry-run sebelum cutover:

```bash
rsync -aHAXn --numeric-ids --itemize-changes \
  /var/snap/nextcloud/common/nextcloud/data/ \
  /mnt/nextcloud-remote/data/

rsync -aHAXn --numeric-ids --itemize-changes \
  /home/backup/port3/ \
  /mnt/nextcloud-remote/port3/
```

Hasil ideal: tidak ada perubahan yang dilaporkan. Untuk pemeriksaan konten lebih kuat gunakan `--checksum` saat jendela maintenance yang cukup panjang, karena membaca seluruh file:

```bash
rsync -aHAXnc --numeric-ids --itemize-changes \
  /var/snap/nextcloud/common/nextcloud/data/ \
  /mnt/nextcloud-remote/data/
```

Cek juga kelebihan file di tujuan (jangan langsung hapus):

```bash
rsync -aHAXn --numeric-ids --delete --itemize-changes \
  /var/snap/nextcloud/common/nextcloud/data/ \
  /mnt/nextcloud-remote/data/
```

**`--delete` di atas hanya bersama `-n` (dry-run)**. Jika ada file tak terduga, investigasi sebelum tindakan. Jangan menjalankan `--delete` nyata kecuali sumber sudah diverifikasi dan backup aman.

---

## 11. Pengalihan mount dan pengamanan boot

> **TAHAP PALING KRITIS.** Hanya lanjutkan jika (a) Snap berhenti, (b) NFS benar-benar terpasang, (c) file sudah sinkron, (d) backup tersedia, dan (e) PORT3 tidak sedang digunakan layanan lain. Semua eksekusi berikut pada **VM 100**.

### 11.1 Pastikan mount remote dan file penanda

```bash
findmnt -rn -M /mnt/nextcloud-remote -o FSTYPE | grep -Eq '^nfs4?$' \
  || { echo 'STOP: NFS tidak terpasang'; exit 1; }

sudo find /mnt/nextcloud-remote/data -maxdepth 1 \
  \( -name '.ocdata' -o -name '.ncdata' \) -print
snap services nextcloud
```

Jika tidak ditemukan `.ocdata` **maupun** `.ncdata`, jangan cutover. Jangan membuat penanda palsu untuk menutupi masalah penyalinan.

### 11.2 Simpan direktori lokal sebagai jalur rollback

```bash
cd /var/snap/nextcloud/common/nextcloud
sudo test ! -e data.pre-nfs || { echo 'STOP: backup data.pre-nfs sudah ada'; exit 1; }
sudo mv data data.pre-nfs
sudo mkdir data
```

`mv` hanya mengubah nama pada filesystem yang sama. Tidak membuang data lama dan biasanya cepat. Folder `data.pre-nfs` **jangan dihapus** sekarang.

### 11.3 Bind mount data utama

```bash
sudo mount --bind /mnt/nextcloud-remote/data \
  /var/snap/nextcloud/common/nextcloud/data
findmnt -M /var/snap/nextcloud/common/nextcloud/data
sudo find /var/snap/nextcloud/common/nextcloud/data -maxdepth 1 \
  \( -name '.ocdata' -o -name '.ncdata' \) -print
```

Dengan bind mount ini, path `datadirectory` Nextcloud **tetap sama**. Ini meminimalkan perubahan metadata/storage yang dikenali Nextcloud.

### 11.4 Alihkan PORT3

Periksa terlebih dahulu asal dan konfigurasi mount lama, serta pastikan semua penulis PORT3 sudah dihentikan:

```bash
findmnt /mnt/port3
sudo grep -n 'port3' /etc/fstab || true
```

Lalu, hanya jika aman:

```bash
sudo umount /mnt/port3
sudo mount --bind /mnt/nextcloud-remote/port3 /mnt/port3
findmnt /mnt/port3
sudo ls -la /mnt/port3 | head
```

Jika `umount` mengembalikan `target is busy`, **STOP**, cari proses aktif. Jangan gunakan `umount -l`, `umount -f`, atau memaksa kill proses. Data asli `/home/backup/port3` tetap ada untuk rollback.

### 11.5 Backup fstab dan tambah mount permanen

```bash
sudo cp -a /etc/fstab /etc/fstab.before-nextcloud-nfs
sudo nano /etc/fstab
```

**Pertama:** nonaktifkan baris lama yang me-mount `/mnt/port3`, jika ada, dengan awalan `#`. **Kedua:** tambahkan tiga baris berikut tanpa baris kosong di dalam satu baris mount:

```fstab
192.168.18.44:/home/office.multititekindo.com /mnt/nextcloud-remote nfs4 rw,hard,vers=4.2,_netdev,nofail,x-systemd.mount-timeout=30s 0 0
/mnt/nextcloud-remote/data /var/snap/nextcloud/common/nextcloud/data none bind,x-systemd.requires=/mnt/nextcloud-remote 0 0
/mnt/nextcloud-remote/port3 /mnt/port3 none bind,x-systemd.requires=/mnt/nextcloud-remote 0 0
```

**Batasan:** Opsi `nofail` membiarkan OS tetap boot ketika NFS gagal. Baris bind dan dependency membantu urutan mount, **namun fstab sendiri belum cukup untuk menjamin Nextcloud gagal tertutup dengan aman**. Lanjutkan dengan guard service.

```bash
sudo systemctl daemon-reload
sudo findmnt --verify
findmnt /mnt/nextcloud-remote
findmnt /var/snap/nextcloud/common/nextcloud/data
findmnt /mnt/port3
```

Jangan mencoba `mount -a` secara membabi buta ketika mount yang sama sudah aktif; gunakan `findmnt` dan inspeksi entri duplikat terlebih dahulu.

### 11.6 Guard layanan Snap saat boot (wajib untuk produksi)

`RequiresMountsFor=` menentukan dependency systemd, tetapi kegagalan NFS **setelah** layanan hidup tetap perlu monitoring. Tambahkan skrip fail-closed supaya saat start normal, layanan menolak berjalan jika NFS, bind data, atau PORT3 tidak tersedia. Untuk server dengan kebutuhan hanya data utama (tanpa PORT3), hapus pengecekan PORT3 pada contoh.

Buat skrip:

```bash
sudo tee /usr/local/sbin/nextcloud-nfs-guard >/dev/null <<'GUARD'
#!/bin/sh
set -eu
NFS=/mnt/nextcloud-remote
NC=/var/snap/nextcloud/common/nextcloud/data
PORT=/mnt/port3
# 1. Root mount harus NFS, bukan direktori lokal biasa.
type="$(findmnt -rn -M "$NFS" -o FSTYPE 2>/dev/null || true)"
[ "$type" = "nfs4" ] || [ "$type" = "nfs" ] || exit 1
# 2. Keduanya harus mountpoint nyata.
mountpoint -q "$NC" || exit 1
mountpoint -q "$PORT" || exit 1
# 3. Data harus memiliki file marker yang disalin dari Nextcloud asli.
[ -e "$NC/.ocdata" ] || [ -e "$NC/.ncdata" ] || exit 1
# 4. Verifikasi mount bind benar-benar bersumber dari export NFS.
case "$(findmnt -rn -M "$NC" -o SOURCE 2>/dev/null || true)" in
  192.168.18.44:/home/office.multititekindo.com*) ;;
  *) exit 1 ;;
esac
case "$(findmnt -rn -M "$PORT" -o SOURCE 2>/dev/null || true)" in
  192.168.18.44:/home/office.multititekindo.com*) ;;
  *) exit 1 ;;
esac
exit 0
GUARD
sudo chmod 750 /usr/local/sbin/nextcloud-nfs-guard
sudo /usr/local/sbin/nextcloud-nfs-guard && echo 'GUARD: OK'
```

**Catatan kompatibilitas:** `findmnt SOURCE` untuk bind mount dapat berbeda antar versi util-linux/NFS. **Periksa nilai nyata** terlebih dahulu dengan `findmnt -M <mountpoint> -o SOURCE`. Jika guard gagal padahal mount benar, sesuaikan pola SOURCE berdasarkan hasil nyata—**jangan menghapus pengecekan begitu saja**. Uji guard sebelum mengaktifkan layanan.

Tambahkan unit override untuk service Snap Nextcloud yang aktif di host tersebut (nama-nama unit dapat berbeda antarrevisi):

```bash
systemctl list-unit-files 'snap.nextcloud.*.service'
```

Contoh pembuatan override untuk service Nextcloud Snap yang terdaftar (periksa dulu daftar; hanya service yang memang milik instance Nextcloud ini):

```bash
for u in $(systemctl list-unit-files 'snap.nextcloud.*.service' --no-legend \
            | awk '{print $1}'); do
  sudo mkdir -p "/etc/systemd/system/$u.d"
  printf '[Unit]\nRequiresMountsFor=/mnt/nextcloud-remote /var/snap/nextcloud/common/nextcloud/data /mnt/port3\n[Service]\nExecStartPre=/usr/local/sbin/nextcloud-nfs-guard\n' \
    | sudo tee "/etc/systemd/system/$u.d/10-nfs-guard.conf" >/dev/null
done
sudo systemctl daemon-reload
```

**PERHATIAN:** `ExecStartPre` diterapkan ke unit layanan Snap, termasuk unit database jika ada. Jika database perlu berjalan untuk maintenance ketika NFS down, override dapat membuatnya ikut gagal start; ini keputusan fail-closed yang harus dicatat. Beberapa Snap auto-refresh dapat menambah service baru; audit daftar unit dan override setiap update. Uji reboot terjadwal saat jendela maintenance, bukan saat pengguna aktif.

**Kriteria sebelum start:** guard menghasilkan `GUARD: OK`; tiga mount benar; fstab tanpa duplikat.

---

## 12. Mengaktifkan kembali dan memvalidasi Nextcloud

**SERVER SUMBER — VM 100:**

```bash
sudo /usr/local/sbin/nextcloud-nfs-guard
sudo snap start nextcloud
snap services nextcloud
sudo nextcloud.occ status
sudo nextcloud.occ config:system:get datadirectory
```

Path `datadirectory` **harus tetap**:

```text
/var/snap/nextcloud/common/nextcloud/data
```

Jika layanan gagal:

```bash
sudo journalctl -u snap.nextcloud.apache.service -n 60 --no-pager
sudo systemctl --failed
findmnt -M /mnt/nextcloud-remote
findmnt -M /var/snap/nextcloud/common/nextcloud/data
```

**Jangan otomatis mematikan guard** hanya supaya layanan bisa berjalan: cari root cause mount.

Jika sehat, buka maintenance:

```bash
sudo nextcloud.occ maintenance:mode --off
sudo nextcloud.occ config:system:get maintenance
```

Lalu lakukan tes **pada UI `office.multitekindo.com`**:

- Login akun admin dan akun biasa.
- Buka file dan folder lama; unduh file sampel besar/kecil.
- Upload file baru (coba nama unik) dan unduh kembali, bandingkan hash jika kritis.
- Uji sharing lama (tautan internal dan publik jika digunakan).
- Akses `/PORT3` dan `/MANUAL BOOK`; cek tidak ada storage unavailable.
- Uji file baru benar-benar muncul di storage VM 104, bukan di disk lokal VM 100.
- Uji klien sync desktop/mobile dan aplikasi Nextcloud relevan.
- Verifikasi log Nextcloud dan error filesystem.
- Lakukan reboot uji **pada maintenance terjadwal**, satu server dalam satu waktu, sambil menguji guard.

**SERVER TUJUAN:**

```bash
findmnt /home/office.multititekindo.com
sudo du -sh /home/office.multititekindo.com/data
sudo du -sh /home/office.multititekindo.com/port3
sudo exportfs -v
```

**SERVER SUMBER:**

```bash
findmnt /mnt/nextcloud-remote
findmnt /var/snap/nextcloud/common/nextcloud/data
findmnt /mnt/port3
sudo nextcloud.occ files_external:list
```

---

## 13. Rollback dan pemulihan darurat

> **Rollback sederhana hanya aman jika belum ada perubahan pengguna pada data tujuan sejak cutover.** Jika ada upload/edit/share/perubahan database sesudah cutover, jangan kembali ke salinan lama tanpa strategi rekonsiliasi: bisa kehilangan perubahan terbaru.

**SERVER SUMBER — VM 100:**

1. Beritahu pengguna; aktifkan maintenance bila `occ` masih bisa berjalan. Hentikan penulis eksternal PORT3.
2. Hentikan Nextcloud Snap.
3. Lepas mount bind, pulihkan direktori lokal dan mount PORT3 lama.
4. Pulihkan fstab/override lalu mulai layanan dan uji.

```bash
sudo snap stop nextcloud
# Pastikan semua layanan penulis lain ke PORT3 berhenti.

sudo umount /mnt/port3
sudo umount /var/snap/nextcloud/common/nextcloud/data

# Jangan lanjut kalau salah satu umount gagal.
sudo rmdir /var/snap/nextcloud/common/nextcloud/data
sudo mv /var/snap/nextcloud/common/nextcloud/data.pre-nfs \
  /var/snap/nextcloud/common/nextcloud/data

sudo cp -a /etc/fstab.before-nextcloud-nfs /etc/fstab
```

Hapus **hanya file override yang dibuat oleh prosedur ini**, bukan direktori service lain:

```bash
for u in $(systemctl list-unit-files 'snap.nextcloud.*.service' --no-legend \
            | awk '{print $1}'); do
  sudo rm -f "/etc/systemd/system/$u.d/10-nfs-guard.conf"
done
sudo systemctl daemon-reload
```

Pulihkan mount PORT3 lama sesuai inventaris (pilih salah satu):

```bash
# Jika memang ada entri aktif untuk PORT3 di fstab yang dipulihkan:
sudo mount /mnt/port3

# ATAU jika sebelumnya bind manual dan tidak ada entri fstab:
# sudo mount --bind /home/backup/port3 /mnt/port3
```

Periksa bahwa path data lokal kembali sebelum start:

```bash
findmnt /var/snap/nextcloud/common/nextcloud/data || true
ls -la /var/snap/nextcloud/common/nextcloud/data | head
findmnt /mnt/port3
sudo snap start nextcloud
sudo nextcloud.occ status
sudo nextcloud.occ maintenance:mode --off
```

Jangan langsung restore DB lama jika instance DB masih konsisten. Jika harus memulihkan DB, gunakan backup yang **dipasangkan** dengan snapshot/versi file data, dengan prosedur restore Nextcloud yang sesuai dan pengujian di lingkungan terpisah. Keadaan yang sudah menerima penulisan setelah cutover memerlukan penanganan khusus.

### 13.1 Ketika NFS putus saat produksi

- **Jangan** menghapus NFS mount atau memaksa `umount -f` saat proses aktif.
- Periksa koneksi LAN, server NFS, firewall, disk VM 104, dan kapasitas pool.
- Dengan `hard`, proses I/O bisa menggantung sampai server pulih; ini lebih baik daripada diam-diam kehilangan penulisan tetapi memerlukan tindakan operasional.
- Jika perlu stop Nextcloud, lakukan maintenance dan hentikan layanan secara terkendali.
- Jangan membiarkan data baru ditulis ke direktori lokal kosong akibat mount hilang.

---

## 14. Pembersihan data lama dan TRIM

**HANYA setelah beberapa kali uji, backup independen, dan rollback selesai:**

```bash
# HANYA BACA untuk mengukur calon pembersihan:
sudo du -sh /var/snap/nextcloud/common/nextcloud/data.pre-nfs
sudo du -sh /home/backup/port3
```

Jangan menghapus file asli pada hari cutover. Saat penghapusan sudah disetujui, pastikan path yang dihapus memang salinan lokal, bukan mount NFS; selalu periksa `findmnt -T <path>` terlebih dahulu. Tidak ada perintah `rm -rf` otomatis dalam manual ini karena berisiko fatal jika dijalankan pada mount yang salah.

Setelah benar-benar membebaskan blok di filesystem lokal VM 100, jalankan **jika disk virtual mendukung discard/TRIM**:

```bash
sudo fstrim -v /
```

Cek hasil di Proxmox:

```bash
# HOST PROXMOX t560proxmox
pvesm status
lvs -a -o lv_name,lv_size,data_percent,metadata_percent
```

Hasil `fstrim` tidak selalu sebanding 1:1 dengan ukuran file: tergantung filesystem, thin pool, blok dan implementasi discard.

---

## 15. Troubleshooting

| Gejala | Kemungkinan penyebab | Diagnostik / tindakan aman |
|---|---|---|
| `No such file or directory` saat `touch /mnt/nextcloud-remote` di VM 104 | Salah server. Path client hanya ada di VM 100 | Jalankan tes di `root@multitekoffice` |
| `Permission denied` | Export `root_squash`, UID/GID, mode direktori | `exportfs -v`, `stat -c '%u:%g %a %n' ...`; perbaiki identity/ACL; jangan `chmod 777` |
| `mount.nfs: access denied by server` | IP klien atau export salah | `exportfs -v`, `/etc/exports.d/*.exports`, firewall |
| `Connection timed out` | TCP 2049, routing/VLAN, firewall | `ping`, `ss -lnt`, `journalctl -u nfs-server` |
| Direktori NFS tampak kosong / root disk mulai penuh | NFS tidak ter-mount, perintah menulis ke folder lokal | **Stop** transfer; `findmnt -M /mnt/nextcloud-remote` |
| `No space left on device` | Filesystem/pool hypervisor penuh | Hentikan transfer, jangan hapus sumber; periksa `df -h` dan `pvesm status` |
| `Operation not supported` dari rsync | ACL/xattrs tidak didukung oleh NFS export atau metadata tertentu | Periksa log, FS/versi NFS, metadata; uji strategi copy yang sesuai sebelum cutover |
| Nextcloud `Your data directory is invalid` | NFS/bind hilang, marker `.ocdata`/`.ncdata` tidak tersalin | Jangan membuat marker baru; periksa sumber, mount, marker asli |
| Snap Nextcloud `Internal Server Error` | Snap confinement/removable-media, izin, storage | `snap connections nextcloud`, `journalctl`, mount |
| `umount: target is busy` | Proses masih memakai PORT3 | `fuser -vm /mnt/port3` (hanya inspeksi), hentikan penulis; jangan force unmount |
| `systemctl ...` berstatus `active (exited)` | Bisa normal untuk NFS parent unit | Uji `exportfs -v` + mount dan tes tulis dari klien |
| Reboot lalu Nextcloud tidak start | NFS belum siap, guard fail, fstab duplikat | `findmnt`, `systemctl --failed`, `systemctl status ...mount`, `journalctl` |
| `audit backlog limit exceeded`, VM soft-lockup | Tekanan memori, CPU, storage, I/O atau kernel | Diagnostik host dan guest; **bukan bukti tunggal** bahwa masalah berasal dari NFS |

Contoh diagnostik singkat:

**TUJUAN:**

```bash
exportfs -v
findmnt /home/office.multititekindo.com
df -h /home/office.multititekindo.com
sudo journalctl -u nfs-server -n 50 --no-pager
```

**SUMBER:**

```bash
findmnt /mnt/nextcloud-remote
findmnt /var/snap/nextcloud/common/nextcloud/data
findmnt /mnt/port3
snap services nextcloud
sudo journalctl -n 50 --no-pager
```

---

## 16. Operasional, monitoring, dan backup berkala

### 16.1 Monitoring rutin

- Ketersediaan VM storage dan TCP 2049 hanya dari klien privat.
- Kapasitas nyata NFS **dan** kapasitas backing Proxmox host storage (jika thin provisioning).
- Jumlah ruang free, inode, kesehatan disk, I/O errors.
- Mount data utama, PORT3, dan status Snap services.
- Alert bila NFS tidak tersedia, pool hampir penuh, atau backup gagal.

Contoh perintah (manual):

```bash
# VM 100
findmnt -M /mnt/nextcloud-remote
findmnt -M /var/snap/nextcloud/common/nextcloud/data
findmnt -M /mnt/port3
snap services nextcloud

# VM 104
findmnt -M /home/office.multititekindo.com
df -h /home/office.multititekindo.com
```

### 16.2 Kebijakan backup

Direkomendasikan prinsip 3-2-1: beberapa salinan, media berbeda, setidaknya satu salinan independen/off-site. Backup **harus memuat** DB, data utama, konfigurasi, dan external storage lokal jika ingin pulih utuh. Verifikasi secara berkala dengan restore uji. NFS dan RAID bukan backup.

### 16.3 Risiko desain

NFS `sec=sys` mempercayai identitas UID/GID dari klien; `no_root_squash` memperbesar dampak jika VM sumber disusupi. Batasi firewall, batasi export ke satu IP, pertimbangkan `root_squash` + kepemilikan layanan dan akses yang diuji untuk implementasi berikutnya. Jangan ekspor root directory sistem atau seluruh home secara umum.

Penulisan data Nextcloud bergantung pada LAN dan server storage. Performa upload/download dipengaruhi kecepatan jaringan, latency, dan performa disk. Tanpa IP publik tidak masalah selama kedua VM tetap memiliki konektivitas privat yang andal; Cloudflared tetap hanya menangani trafik web masuk ke Nextcloud.

---

## 17. Template migrasi ulang ke VPS lain

Isi tabel terlebih dahulu sebelum menjalankan satu perintah pun:

| Parameter | Isian VPS baru |
|---|---|
| Nama aplikasi / jenis instalasi | `...` |
| Hostname sumber | `...` |
| IP sumber | `...` |
| Hostname tujuan | `...` |
| IP tujuan | `...` |
| Disk tujuan yang disetujui untuk dipakai | `...` |
| Partisi dan filesystem | `...` |
| Mount storage server tujuan | `...` |
| Export NFS dan hak akses | `...` |
| Mount NFS pada server sumber | `...` |
| Direktori data aplikasi sumber | `...` |
| Folder tambahan / external storage | `...` |
| Ukuran data total | `...` |
| Bukti backup independen | `...` |
| Jendela downtime | `...` |
| Penulis filesystem eksternal yang harus dihentikan | `...` |
| Penanggung jawab dan persetujuan cutover | `...` |
| Rollback maksimum yang diterima | `...` |

**Pemetaan metode:**

1. Jika migrasi **hanya data**, gunakan NFS/SSH/rsync seperti SOP ini; path aplikasi dipertahankan jika diperlukan.
2. Jika migrasi **seluruh VM**, pilih mekanisme backup/restore/migrate Proxmox; SOP ini bukan petunjuk live migration VM.
3. Jika aplikasi **Docker**, periksa bind mounts, named volumes, database containers, UID/GID dan Compose; jangan pakai perintah Snap.
4. Jika aplikasi **Nextcloud AIO**, ikuti panduan backup/migration AIO, bukan langsung memindahkan data seperti Snap.
5. Jika **server di dua lokasi berbeda tanpa LAN langsung**, uji routing VPN, MTU, throughput, keamanan transport dan latency sebelum memilih NFS.

Contoh checklist ringkas untuk setiap migrasi ulang:

```text
[ ] Inventaris aplikasi, service, dataset, IP, disk dan dependensi
[ ] Tersedia backup independen + rencana restore
[ ] Identitas disk tujuan disetujui; tidak ada data penting
[ ] Disk data ter-mount otomatis dengan UUID
[ ] NFS export minimal dan dibatasi firewall
[ ] NFS client benar dan tes tulis di klien berhasil
[ ] Folder tujuan disiapkan; tidak menulis ke folder lokal kosong
[ ] Penyalinan awal sukses; sumber masih utuh
[ ] Pengguna diberitahu; maintenance dimulai
[ ] Database dump konsisten; penulis luar dimatikan
[ ] Final rsync + dry-run/checksum selesai
[ ] Cutover bind mount; path aplikasi tetap atau config direvisi terkendali
[ ] Fail-safe mount/boot dan rollback diuji
[ ] Aplikasi dibuka; upload/download/sharing OK
[ ] Backup baru terverifikasi dan data lama dipertahankan sampai aman
[ ] Pembersihan dan TRIM hanya setelah persetujuan
```

---

## 18. Checklist final dan catatan pelaksanaan

### 18.1 Status nyata untuk VM 100 → VM 104 (sebelum migrasi)

| Item | Status terakhir teramati |
|---|---|
| VM 104 disk `/dev/sdb1` ext4 | **Selesai** |
| Mount `/home/office.multititekindo.com` | **Selesai** |
| NFS Server ekspor ke `192.168.18.9` | **Selesai** |
| VM 100 NFS Client ter-mount di `/mnt/nextcloud-remote` | **Selesai** |
| `snap connect nextcloud:removable-media` | **Selesai** |
| Tes `touch`, `ls`, `rm` NFS dari VM 100 | **Selesai** |
| Data utama 76 GiB dan PORT3 23 GiB terinventarisasi | **Selesai** |
| Penyalinan awal rsync | **BELUM dimulai** |
| Backup database + backup independen | **BELUM dikonfirmasi** |
| Maintenance & sinkronisasi final | **BELUM** |
| Cutover data/PORT3 & konfigurasi permanen | **BELUM** |
| Verifikasi dan rollback | **BELUM** |

### 18.2 Lembar catatan eksekusi

```text
Tanggal/waktu mulai            : ___________________________
Operator                       : ___________________________
Sumber (VM/IP)                 : ___________________________
Tujuan (VM/IP)                 : ___________________________
Versi Nextcloud                : ___________________________
Total data + jumlah file       : ___________________________
Lokasi backup independen       : ___________________________
Hasil rsync data / exit code   : ___________________________
Hasil rsync PORT3 / exit code  : ___________________________
Hasil dump DB                  : ___________________________
Mulai maintenance              : ___________________________
Selesai final rsync            : ___________________________
Selesai pengalihan             : ___________________________
Tes upload/download/sharing    : ___________________________
Tes PORT3/MANUAL BOOK          : ___________________________
Tes restart mount              : ___________________________
Keputusan rollback/lanjut      : ___________________________
Waktu selesai dan penanggung   : ___________________________
```

---

## 19. Referensi resmi

- Nextcloud Snap — Change data directory: https://github.com/nextcloud-snap/nextcloud-snap/wiki/Wiki-Change-data-directory
- Nextcloud Snap — Managing external media, shares and storage: https://github.com/nextcloud-snap/nextcloud-snap/wiki/Managing-external-media%2C-shares-and-storage
- Nextcloud Snap — Included CLI utilities (`nextcloud.occ`, `nextcloud.mysqldump`): https://github.com/nextcloud-snap/nextcloud-snap/wiki/Included-CLI-utilities
- Nextcloud Snap — Backup and Restore: https://github.com/nextcloud-snap/nextcloud-snap/wiki/Backup-and-Restore
- Nextcloud Administration Manual — Backup: https://docs.nextcloud.com/server/stable/admin_manual/maintenance/backup.html
- Proxmox VE — LVM-thin storage: https://github.com/proxmox/pve-docs/blob/master/pve-storage-lvmthin.adoc
- systemd.mount manual (mount/fstab dependencies): https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html
- Ubuntu NFS server documentation: https://documentation.ubuntu.com/server/how-to/networking/install-nfs/

---

**Penutup:** Pada contoh `multitekoffice` → `tosbos`, pekerjaan infrastruktur sudah berhasil. Tahap operasional berikutnya adalah **rsync awal**, dilanjutkan backup independen, maintenance, sinkronisasi final, cutover, verifikasi, dan baru kemudian pembersihan sumber. Seluruh data sumber harus dipertahankan sampai pemulihan diuji. Dokumen ini dapat disalin dan parameternya diganti untuk server lain, tetapi tetap harus disesuaikan dengan jenis instalasi aplikasi dan tipe storage yang dipakai.
