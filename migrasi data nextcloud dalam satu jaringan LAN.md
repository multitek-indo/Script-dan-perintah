# SOP Migrasi Data Antar-Server dalam Satu Jaringan LAN

**Versi 2.0 — 20 November 2026**  
**Format:** panduan praktis, universal, dan dapat digunakan ulang  
**Metode contoh:** salin data dengan `rsync`, simpan data di server kedua melalui **NFSv4**, lalu alihkan aplikasi dengan **bind mount**.  
**Contoh teruji:** Nextcloud **Snap** pada VM 100 → storage VM 104.  
**Status contoh:** transfer, verifikasi, cutover, konfigurasi boot, dan start layanan **berhasil**. Uji menyeluruh melalui UI, backup data independen, dan persetujuan penghapusan data sumber **belum dikonfirmasi**.

> **PENTING:** Ini SOP untuk *memindahkan lokasi penyimpanan*, **bukan** memindahkan aplikasi/database atau seluruh VM. Jangan mengulang langkah format, `mv`, unmount, atau cutover pada server yang sudah dimigrasikan. Setiap blok harus dijalankan pada server yang disebutkan.

---

## 1. Gambaran singkat dan cara memakai SOP

```text
Pengguna ── HTTPS/domain yang sama ──> SERVER A (aplikasi + database)
                                        │
                                        ├─ data aplikasi (bind mount)
                                        └─ folder tambahan (opsional)
                                             │
                                         NFSv4 lewat LAN
                                             │
                                 SERVER B (disk penyimpanan)
```

- **SERVER A / sumber / klien NFS:** aplikasi tetap berjalan di sini; data awal juga berasal dari sini.
- **SERVER B / tujuan / server NFS:** disk/folder yang menyimpan data baru.
- **Folder sumber:** data lama yang akan disalin, mis. `/srv/app/data`.
- **Folder tujuan:** folder di disk server B, mis. `/srv/storage/app/data`.
- **Mount NFS klien:** tempat server A melihat disk server B, mis. `/mnt/storage-nfs`.
- **Folder cadangan lokal:** hasil *rename* data lama, mis. `/srv/app/data.pre-nfs`; masih menghabiskan disk sumber sampai dihapus secara aman.
- **Backup independen:** salinan file + database + konfigurasi di media/lokasi pemulihan berbeda. **NFS bukan backup.**

**Urutan yang benar:** inventaris → disk & NFS → salin awal → maintenance & backup → salin final & verifikasi → bind mount → fstab & proteksi startup → tes aplikasi/reboot → backup independen → bersihkan sumber lama.

**Cara pakai untuk VPS lain:** isi tabel Bagian 2, lalu ganti semua nilai contoh sesuai hasil pemeriksaan. Perintah pada bagian **KHUSUS NEXTCLOUD SNAP** tidak berlaku otomatis untuk Nextcloud Docker/AIO ataupun aplikasi lain.

---

## 2. Lembar parameter universal (WAJIB diisi)

| Parameter | Fungsi dan contoh **yang harus diganti** |
|---|---|
| `SERVER_A` | Host aplikasi/sumber, contoh `app01` |
| `IP_A` | IP LAN sumber, contoh `10.10.0.10` |
| `SERVER_B` | Host storage/tujuan, contoh `storage01` |
| `IP_B` | IP LAN storage, contoh `10.10.0.20` |
| `DISK_B` / `PARTISI_B` | Disk baru dan partisinya, contoh `/dev/sdb` / `/dev/sdb1` (**identifikasi, jangan tebak**) |
| `ROOT_B` | Direktori yang dipasang dari disk storage, contoh `/srv/storage/aplikasi` |
| `NFS_A` | Titik mount NFS di server A, contoh `/mnt/storage-nfs` |
| `DATA_A` | Direktori data asli aplikasi, contoh `/srv/aplikasi/data` |
| `DATA_B` | Direktori tujuan di server B, contoh `$ROOT_B/data` |
| `OLD_DATA_A` | Folder cadangan lokal, contoh `/srv/aplikasi/data.pre-nfs` |
| `EXTRA_A` | **Opsional:** sumber folder tambahan, mis. `/home/backup/arsip` |
| `EXTRA_MOUNT_A` | **Opsional:** mount yang sudah dikenali aplikasi, mis. `/mnt/arsip` |
| `EXTRA_B` | **Opsional:** tujuan data tambahan, mis. `$ROOT_B/arsip` |
| `DB_BACKUP` | Lokasi dump database, mis. `$ROOT_B/migration-backups/db.sql` |
| `BACKUP_INDEPENDEN` | Disk/host/media cadangan selain lokasi produksi baru |
| `DOMAIN` | Domain aplikasi; biasanya **tidak berubah** |

**Folder mana yang ingin dijadikan backup?** Ada tiga hal berbeda:

1. **Backup data lama saat cutover:** `DATA_A` **di-rename** menjadi `OLD_DATA_A`. Ini **rollback lokal sementara**, bukan backup independen.
2. **Backup database & konfigurasi:** simpan di folder khusus, misalnya `$ROOT_B/migration-backups/`, serta salinan kedua yang aksesnya dibatasi.
3. **Backup jangka panjang:** tetapkan `BACKUP_INDEPENDEN` dan jadwal/tes restore. Tidak harus berada di folder NFS.

Pada implementasi tanpa folder tambahan, **lewati semua langkah `EXTRA_*`, PORT3, dan pemeriksaan mount tambahannya**.

### Pemetaan kasus nyata (contoh, bukan nilai wajib)

| Parameter | Nilai VM 100 → VM 104 |
|---|---|
| Server A | `multitekoffice`, `192.168.18.9` |
| Server B | `tosbos`, `192.168.18.44` |
| Disk storage B | `/dev/sdb1`, `ext4`, label `NC_STORAGE` (sudah disiapkan) |
| `ROOT_B` | `/home/office.multititekindo.com` |
| `NFS_A` | `/mnt/nextcloud-remote` |
| `DATA_A` | `/var/snap/nextcloud/common/nextcloud/data` |
| `OLD_DATA_A` | `/var/snap/nextcloud/common/nextcloud/data.pre-nfs` |
| `DATA_B` | `/home/office.multititekindo.com/data` |
| `EXTRA_A` | `/home/backup/port3` |
| `EXTRA_MOUNT_A` | `/mnt/port3` |
| `EXTRA_B` | `/home/office.multititekindo.com/port3` |
| Database aplikasi | Tetap berada di VM 100; dump migrasi 65 MB |
| Domain | `office.multitekindo.com` (tidak dipindah) |

> Nama folder `office.multititekindo.com` **sengaja dipertahankan persis seperti konfigurasi yang digunakan**, termasuk ejaannya. Jangan mengganti nama direktori hanya karena berbeda dari domain.

---

## 3. Inventaris dan pengamanan sebelum mulai

**SERVER A (sumber):**

```bash
hostname
ip -4 -br address
ip route
lsblk -f
df -hT
findmnt
```

**SERVER B (tujuan):**

```bash
hostname
ip -4 -br address
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
findmnt
sudo exportfs -v                 # jika server NFS sudah terpasang
```

**Khusus Nextcloud Snap pada SERVER A:**

```bash
snap list nextcloud
nextcloud.occ status
nextcloud.occ config:system:get datadirectory
nextcloud.occ files_external:list
snap services nextcloud
```

Catat layanan lain yang menggunakan data/folder tambahan. Pada contoh, `/PORT3` dan `/MANUAL BOOK` adalah external storage lokal Nextcloud; **MANUAL BOOK sudah termasuk di dalam PORT3**. External WebDAV `/nextcloudem` tidak disalin dengan rsync ini.

**Prasyarat keamanan:** tersedia ruang disk server B (termasuk kapasitas **fisik** host Proxmox bila thin-provisioned), jalur LAN, rencana downtime, izin UID/GID, akses konsol alternatif, dan backup independen. Jangan menambah disk/format disk yang ternyata berisi data atau dipakai aplikasi lain.

---

## 4. Menyiapkan disk server B (hanya jika belum disiapkan)

**SERVER B — pemeriksaan non-destruktif:**

```bash
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS,MODEL
sudo wipefs -n /dev/sdX      # GANTI sdX dengan disk yang benar; -n hanya membaca
sudo blkid
```

Jika disk **sudah punya partisi, filesystem, dan mount benar**, **LEWATI** format serta lanjut ke Bagian 5.

Untuk disk baru yang **telah dipastikan kosong dan disetujui untuk dihapus**:

```bash
# CONTOH DESTRUKTIF — jangan jalankan sebelum identitas disk benar!
sudo parted -s /dev/sdX mklabel gpt
sudo parted -s /dev/sdX mkpart primary ext4 1MiB 100%
sudo partprobe /dev/sdX
sudo mkfs.ext4 -L APP_STORAGE /dev/sdX1
```

Pasang partisi itu pada `ROOT_B`, lalu gunakan **UUID** di `/etc/fstab` server B:

```bash
sudo mkdir -p /srv/storage/aplikasi               # contoh ROOT_B
sudo mount /dev/sdX1 /srv/storage/aplikasi         # contoh; sesuaikan
findmnt -M /srv/storage/aplikasi
sudo blkid -s UUID -o value /dev/sdX1
```

Contoh entri `/etc/fstab` server B (ganti UUID):

```fstab
UUID=UUID_PARTISI_B /srv/storage/aplikasi ext4 defaults 0 2
```

Validasi:

```bash
sudo systemctl daemon-reload
findmnt --verify
findmnt -M /srv/storage/aplikasi
df -hT /srv/storage/aplikasi
```

> Untuk VM dengan disk virtual 762 GiB, jangan otomatis menganggap Proxmox punya 762 GiB ruang **fisik**. Periksa backing storage host jika memungkinkan; jangan hanya mengandalkan `df -h` dalam VM.

---

## 5. Membuat NFS server (SERVER B)

```bash
sudo apt update
sudo apt install -y nfs-kernel-server
sudo systemctl enable --now nfs-kernel-server
sudo mkdir -p /etc/exports.d
sudo nano /etc/exports.d/storage.exports
```

**Template lebih aman (direkomendasikan):**

```exports
/srv/storage/aplikasi 10.10.0.10(rw,sync,no_subtree_check,root_squash,mountpoint)
```

Ganti **kedua contoh nilai** (`/srv/storage/aplikasi` dan `10.10.0.10`) sesuai `ROOT_B` dan `IP_A` pada tabel. `mountpoint` membantu menolak ekspor apabila disk tujuan tidak ter-mount. `root_squash` membatasi hak root dari klien; **pastikan proses transfer/akun aplikasi memiliki izin yang diperlukan**. Untuk pemeliharaan atribut/owner yang memerlukan root, gunakan rsync melalui SSH langsung ke server B, atau atur UID/GID dan ACL dengan benar.

**Konfigurasi yang digunakan dalam contoh nyata:**

```exports
/home/office.multititekindo.com 192.168.18.9(rw,sync,no_subtree_check,no_root_squash,mountpoint)
```

`no_root_squash` dipakai saat contoh karena penulisan root ke NFS sempat `Permission denied`, **tetapi ini risiko keamanan lebih tinggi**. Jangan jadikan opsi tersebut default untuk instalasi baru; batasi hanya ke klien tepercaya dan firewall LAN.

Aktifkan konfigurasi:

```bash
sudo exportfs -ra
sudo exportfs -v
sudo ss -lnt | grep ':2049'
```

Jika menggunakan UFW, **hanya jika sudah aktif dan SSH aman**, izinkan TCP 2049 dari **IP_A**, bukan seluruh internet:

```bash
sudo ufw status verbose
sudo ufw allow from IP_A to any port 2049 proto tcp  # ganti IP_A
```

**Pencegahan perubahan IP:** pasang **DHCP reservation** berdasarkan MAC address, atau IP statis yang sesuai dengan pengaturan jaringan. Jika menggunakan DNS lokal seperti `storage-nfs.lan`, pastikan resolver andal dan alamat IP yang dihasilkan stabil. NFS tidak sebaiknya diteruskan melalui Cloudflared HTTP Tunnel; gunakan LAN privat atau VPN jaringan yang sesuai.

---

## 6. Memasang NFS client (SERVER A)

```bash
sudo apt install -y nfs-common rsync tmux acl
sudo mkdir -p /mnt/storage-nfs               # contoh NFS_A
sudo mount -t nfs -o vers=4.2,hard \
  10.10.0.20:/srv/storage/aplikasi /mnt/storage-nfs  # CONTOH, ganti IP/path
findmnt -M /mnt/storage-nfs
```

**Perintah yang benar-benar digunakan pada VM 100:**

```bash
sudo mkdir -p /mnt/nextcloud-remote
sudo mount -t nfs -o vers=4.2,hard \
  192.168.18.44:/home/office.multititekindo.com \
  /mnt/nextcloud-remote
findmnt -M /mnt/nextcloud-remote
sudo snap connect nextcloud:removable-media
```

**Uji baca/tulis di SERVER A, bukan SERVER B:**

```bash
mountpoint -q /mnt/nextcloud-remote && echo 'NFS AKTIF'
touch /mnt/nextcloud-remote/test-nfs.txt
ls -l /mnt/nextcloud-remote/test-nfs.txt
rm /mnt/nextcloud-remote/test-nfs.txt
```

Jika `Permission denied`, periksa ekspor NFS, firewall, UID/GID dan ACL. **Jangan memakai `chmod -R 777` sebagai solusi.** Jika NFS gagal ter-mount, **jangan menulis data ke direktori mount kosong di disk lokal**.

---

## 7. Persiapan folder, backup, dan sinkronisasi awal

**SERVER A:** pastikan NFS yang dituju ter-mount sebelum membuat folder atau menyalin file.

```bash
findmnt -rn -M /mnt/nextcloud-remote -o FSTYPE
sudo mkdir -p /mnt/nextcloud-remote/{data,port3,migration-backups}
sudo chmod 700 /mnt/nextcloud-remote/migration-backups
```

Untuk VPS baru, ganti nama subfolder sesuai parameter `DATA_B`, `EXTRA_B` dan `DB_BACKUP`. Jika tidak ada folder tambahan, jangan buat `port3`.

**Rsync awal dapat dilakukan saat aplikasi masih hidup**, tetapi harus disusul salinan final ketika semua penulis berhenti. Gunakan `tmux` jika koneksi SSH tidak stabil:

```bash
tmux new -s migrasi-data
# keluar sementara: Ctrl+B lalu D
# kembali: tmux attach -t migrasi-data
```

**Salin data utama — contoh kasus:**

```bash
set -o pipefail
rsync -aHAX --numeric-ids --partial --info=progress2 \
  /var/snap/nextcloud/common/nextcloud/data/ \
  /mnt/nextcloud-remote/data/ \
  2>&1 | tee -a /root/rsync-data.log
printf 'Exit rsync: %s\n' "$?"
```

**Salin folder tambahan — contoh kasus:**

```bash
set -o pipefail
rsync -aHAX --numeric-ids --partial --info=progress2 \
  /home/backup/port3/ \
  /mnt/nextcloud-remote/port3/ \
  2>&1 | tee -a /root/rsync-port3.log
printf 'Exit rsync: %s\n' "$?"
```

`-a` menjaga atribut umum; `-H` hardlinks; `-A` POSIX ACL; `-X` extended attributes; `--numeric-ids` UID/GID apa adanya. **Tidak memakai `--delete`** saat penyalinan awal. `/` di akhir sumber berarti menyalin **isi** direktori.

> **Penting:** Jika rsync lewat NFS gagal dengan `set_acl ... Operation not supported (95)` dan `exit 23`, lihat pemulihan ACL pada Bagian 9. Jangan menganggap semua metadata berhasil disalin.

---

## 8. Maintenance, database, dan rsync final (KHUSUS NEXTCLOUD SNAP)

> Mulai downtime di SERVER A; hentikan juga semua **penulis data eksternal** (bukan hanya Nextcloud) agar salinan final konsisten.

1. Periksa mount dan pastikan direktori tujuan, termasuk `migration-backups`, **sudah dibuat**.
2. Aktifkan maintenance.
3. Backup database ketika MySQL masih berjalan.
4. Hentikan Nextcloud.
5. Ulangi rsync untuk perubahan terakhir dan verifikasi.

**Perintah contoh yang benar:**

```bash
mountpoint -q /mnt/nextcloud-remote || { echo 'NFS TIDAK AKTIF'; exit 1; }
mkdir -p /mnt/nextcloud-remote/migration-backups
chmod 700 /mnt/nextcloud-remote/migration-backups
nextcloud.occ maintenance:mode --on
umask 077
nextcloud.mysqldump > /mnt/nextcloud-remote/migration-backups/nextcloud-db.sql
# segera periksa exit code dump:
echo $?
test -s /mnt/nextcloud-remote/migration-backups/nextcloud-db.sql && echo 'DB BACKUP ADA'
snap stop nextcloud
snap services nextcloud
```

**Kendala yang benar-benar terjadi:** percobaan dump pertama gagal `No such file or directory` karena folder `migration-backups` belum dibuat. Saat Nextcloud telanjur dihentikan, **hanya MySQL** diaktifkan lagi untuk dump:

```bash
snap start nextcloud.mysql
umask 077
nextcloud.mysqldump > /mnt/nextcloud-remote/migration-backups/nextcloud-db.sql
echo $?
test -s /mnt/nextcloud-remote/migration-backups/nextcloud-db.sql
snap stop nextcloud.mysql
```

Dump kasus nyata menghasilkan **65 MB, exit code 0**. Untuk aplikasi lain, gunakan prosedur backup database aplikasi tersebut; perintah `nextcloud.mysqldump` tidak berlaku umum.

**Rsync final**: ulangi perintah Bagian 7 (setelah layanan berhenti). Periksa exit statusnya; jika ada kendala ACL pada PORT3, gunakan metode Bagian 9.

**Verifikasi checksum (membaca isi file; bisa memakan waktu):**

```bash
rsync -aHAXnc --numeric-ids --itemize-changes \
  /var/snap/nextcloud/common/nextcloud/data/ \
  /mnt/nextcloud-remote/data/ > /root/cek-data-nextcloud.txt
echo "Exit: $?"
wc -l /root/cek-data-nextcloud.txt
```

Pada contoh: `Exit 0`, **0 baris perbedaan**. Periksa penanda asli `.ncdata` **atau** `.ocdata`; jangan membuat penanda palsu:

```bash
ls -l /var/snap/nextcloud/common/nextcloud/data/.ncdata
ls -l /mnt/nextcloud-remote/data/.ncdata
```

**Backup database dan konfigurasi juga ke disk lokal SERVER A:**

```bash
mkdir -p /root/nextcloud-migration-backup
chmod 700 /root/nextcloud-migration-backup
cp /mnt/nextcloud-remote/migration-backups/nextcloud-db.sql \
  /root/nextcloud-migration-backup/
cp /var/snap/nextcloud/current/nextcloud/config/config.php \
  /root/nextcloud-migration-backup/
chmod 600 /root/nextcloud-migration-backup/*
cmp /mnt/nextcloud-remote/migration-backups/nextcloud-db.sql \
  /root/nextcloud-migration-backup/nextcloud-db.sql
```

Pada kasus nyata `cp -a` untuk dump pernah menampilkan `Operation not supported` saat mempertahankan metadata, **tetapi `cmp` membuktikan isi dump lokal identik**. Ini bukan bukti kegagalan isi jika `cmp` sukses. Tetap butuh backup **file data** yang independen sebelum penghapusan sumber lama.

---

## 9. Penanganan ACL yang tidak didukung NFS (kasus PORT3)

**Gejala:** `rsync: set_acl ... Operation not supported (95)` dan kode `23` saat `-A` digunakan lewat NFSv4.2. Pada contoh, penyalinan data utama berhasil, tetapi PORT3 memerlukan langkah berikut.

**SERVER A — simpan seluruh ACL sumber:**

```bash
sudo apt install -y acl
getfacl -R -n -p /home/backup/port3 \
  > /mnt/nextcloud-remote/migration-backups/port3-acl-original.txt
```

**SERVER A — ulangi rsync tanpa `-A` (jangan hapus `-X` tanpa memeriksa error):**

```bash
set -o pipefail
rsync -aHX --numeric-ids --partial --info=progress2 \
  /home/backup/port3/ /mnt/nextcloud-remote/port3/ \
  2>&1 | tee /root/rsync-port3-retry.log
echo "Exit rsync: $?"
rsync -aHXnc --numeric-ids --itemize-changes \
  /home/backup/port3/ /mnt/nextcloud-remote/port3/
```

**Hasil contoh:** rsync ulang `exit 0`, checksum tanpa perbedaan.

**SERVER B — terapkan ACL langsung pada filesystem ext4 (bukan lewat klien NFS):**

```bash
sudo apt install -y acl
sed 's|^# file: /home/backup/port3|# file: /home/office.multititekindo.com/port3|' \
  /home/office.multititekindo.com/migration-backups/port3-acl-original.txt \
  | sudo setfacl --restore=-
getfacl /home/office.multititekindo.com/port3
```

**Untuk VPS lain:** ganti **kedua prefix absolut** pada `sed` sesuai `EXTRA_A` dan `EXTRA_B`, periksa isi hasil penggantian dengan `head` sebelum `setfacl`. Jangan terapkan restore jika sumber dan tujuan belum dipetakan dengan benar.

Pada contoh `getfacl` memperlihatkan `user:www-data:rwx` dan `default:user:www-data:rwx`. Tes `touch` / `rm` sebagai `www-data` melalui NFS dari SERVER A berhasil. Tetap lakukan tes fitur di aplikasi setelah cutover.

---

## 10. Alihkan direktori data utama dan folder tambahan (cutover)

**SERVER A — aplikasi berhenti, NFS aktif, checksum dan backup sudah diverifikasi.**

### 10.1 Data utama Nextcloud

```bash
cd /var/snap/nextcloud/common/nextcloud
test ! -e data.pre-nfs || { echo 'STOP: backup lama sudah ada'; exit 1; }
mv data data.pre-nfs               # rename, BUKAN hapus
mkdir -m 770 data
mount --bind /mnt/nextcloud-remote/data \
  /var/snap/nextcloud/common/nextcloud/data
findmnt -M /var/snap/nextcloud/common/nextcloud/data
cmp data.pre-nfs/.ncdata data/.ncdata && echo 'PENANDA IDENTIK'
du -sh data
```

**Pada contoh:** mount mengarah ke `192.168.18.44:/home/office.multititekindo.com/data`, `.ncdata` identik, kapasitas terpakai `76G`. **Jangan jalankan `mv` ini lagi pada server yang sudah cutover.**

### 10.2 Folder tambahan PORT3 (opsional)

```bash
findmnt -M /mnt/port3           # cek sumber lama
umount /mnt/port3               # jika busy: STOP, lihat Bagian 14
mount --bind /mnt/nextcloud-remote/port3 /mnt/port3
findmnt -M /mnt/port3
sudo -u www-data touch /mnt/port3/.test-migrasi
sudo -u www-data rm /mnt/port3/.test-migrasi
```

**Pada contoh:** mount baru berasal dari NFS `192.168.18.44`, dan tes `www-data` berhasil. Folder `/home/backup/port3` tetap ada sebagai salinan lokal sementara.

**Prinsip universal:** jika aplikasi harus terus melihat `DATA_A` dan `EXTRA_MOUNT_A` pada path lama, pasang bind dari `NFS_A/data` dan `NFS_A/folder-tambahan`. Jika aplikasi mendukung penggantian path secara resmi, ikuti petunjuk vendor, jangan memaksakan bind mount untuk semua aplikasi.

---

## 11. Mount permanen dan fail-safe saat startup (SERVER A)

Backup fstab sebelum mengubahnya:

```bash
cp -a /etc/fstab /etc/fstab.before-nextcloud-migration
nano /etc/fstab
```

**Kasus nyata:** baris lama berikut **dikomentari** (bukan dibiarkan aktif):

```fstab
#/home/backup/port3 /mnt/port3 none bind,nofail 0 0
```

Lalu ditambahkan **tiga baris** berikut:

```fstab
192.168.18.44:/home/office.multititekindo.com /mnt/nextcloud-remote nfs4 rw,hard,vers=4.2,_netdev,x-systemd.mount-timeout=45s 0 0
/mnt/nextcloud-remote/data /var/snap/nextcloud/common/nextcloud/data none bind,x-systemd.requires-mounts-for=/mnt/nextcloud-remote 0 0
/mnt/nextcloud-remote/port3 /mnt/port3 none bind,x-systemd.requires-mounts-for=/mnt/nextcloud-remote 0 0
```

**Untuk VPS lain:** ganti IP, export, titik mount dan semua path; jangan simpan baris sumber PORT3 lama aktif. **Jangan tambah entri mount ganda** untuk path yang sama. Jika tanpa folder tambahan, cukup NFS dan satu bind data utama.

Validasi (jangan lanjut jika pemeriksaan gagal):

```bash
findmnt --verify --verbose
systemctl daemon-reload
mount -a
findmnt -M /mnt/nextcloud-remote
findmnt -M /var/snap/nextcloud/common/nextcloud/data
findmnt -M /mnt/port3
```

Pada contoh, `findmnt --verify` mengeluarkan **0 error** dan satu warning agar `daemon-reload`; sesudah `daemon-reload`, seluruh mount benar. Tanpa opsi `nofail`, NFS yang tidak tersedia bisa menunda/menggagalkan ketergantungan boot; jika ingin host tetap boot tanpa storage, evaluasi `nofail` **bersama** proteksi fail-closed layanan dan uji restart terjadwal. Jangan asal mengubah opsi NFS produksi.

### Proteksi systemd yang benar-benar diterapkan

Pada SERVER A, override berikut ditambahkan ke layanan `snap.nextcloud.*.service` yang ada:

```ini
[Unit]
RequiresMountsFor=/mnt/nextcloud-remote
RequiresMountsFor=/var/snap/nextcloud/common/nextcloud/data
RequiresMountsFor=/mnt/port3

AssertPathIsMountPoint=/mnt/nextcloud-remote
AssertPathIsMountPoint=/var/snap/nextcloud/common/nextcloud/data
AssertPathIsMountPoint=/mnt/port3
```

Untuk membuat override seperti kasus nyata:

```bash
for unit in $(systemctl list-unit-files 'snap.nextcloud.*.service' --no-legend | awk '{print $1}'); do
  mkdir -p "/etc/systemd/system/${unit}.d"
  cat > "/etc/systemd/system/${unit}.d/10-nfs-storage.conf" <<'UNIT'
[Unit]
RequiresMountsFor=/mnt/nextcloud-remote
RequiresMountsFor=/var/snap/nextcloud/common/nextcloud/data
RequiresMountsFor=/mnt/port3
AssertPathIsMountPoint=/mnt/nextcloud-remote
AssertPathIsMountPoint=/var/snap/nextcloud/common/nextcloud/data
AssertPathIsMountPoint=/mnt/port3
UNIT
done
systemctl daemon-reload
systemctl cat snap.nextcloud.apache.service
```

**Perhatian:** loop itu contoh **khusus Nextcloud Snap** dan harus disesuaikan untuk nama layanan dan mount pada VPS lain; jangan jalankan pada host aplikasi non-Snap. `RequiresMountsFor`/`AssertPathIsMountPoint` membantu mencegah startup tanpa mount, **bukan** jaminan operasi tetap normal jika jaringan NFS putus setelah startup atau mount diarahkan ke server yang salah. Untuk proteksi lebih ketat, tambahkan pemeriksaan sumber NFS/marker sebelum start dan uji di jendela maintenance. Jangan mematikan proteksi hanya agar aplikasi menyala.

---

## 12. Start aplikasi, validasi, reboot, dan hasil kasus nyata

**SERVER A — Nextcloud Snap:**

```bash
snap start nextcloud
snap services nextcloud
nextcloud.occ status
nextcloud.occ config:system:get datadirectory
```

Jika fixer Nextcloud berjalan setelah restart, maintenance mode dapat **sementara** menjadi `true`. Periksa log fixer dan status akhir sebelum melakukan tindakan:

```bash
snap logs nextcloud.nextcloud-fixer -n 50
nextcloud.occ status
```

**Yang benar-benar terjadi:** fixer mengaktifkan maintenance mode pada `21:23:51 UTC`, menyelesaikan perbaikan, dan **menonaktifkannya** pada `21:24:16 UTC`; status terakhir `maintenance: false`, `needsDbUpgrade: false`. Perintah `maintenance:mode --off` sempat menampilkan `Maintenance mode already disabled`; itu konsisten dengan fixer yang sudah selesai. Jika fixer tidak lagi berjalan, tetapi maintenance tetap `true`, tinjau log dan baru jalankan `nextcloud.occ maintenance:mode --off` secara terkontrol.

### Checklist validasi (jangan dilewati)

- [ ] Ketiga mount menunjukkan server **B** (`findmnt -M ...`).
- [ ] Layanan aplikasi/database aktif; tidak ada upgrade database tertunda.
- [ ] Login melalui domain seperti biasa.
- [ ] Buka dan download file lama (file kecil dan besar).
- [ ] **Upload file baru**, lalu download kembali; cari file itu secara langsung di **server B**.
- [ ] External storage / folder tambahan dapat dibuka dan ditulis sesuai hak akses.
- [ ] Akses MANUAL BOOK, sharing, desktop/mobile sync jika digunakan.
- [ ] Tidak ada error kritis pada log aplikasi dan kernel.
- [ ] **Reboot terencana SERVER A**, lalu ulangi cek mount, service, dan upload/download.
- [ ] Backup independen file + DB + konfigurasi dan uji restore tersedia.

**Contoh tes di SERVER B** setelah upload `tes-migrasi-lan.txt` dari antarmuka Nextcloud:

```bash
find /home/office.multititekindo.com/data -type f -name 'tes-migrasi-lan.txt'
```

**Status terakhir yang dibuktikan oleh terminal:** ketiga mount NFS benar; service Snap aktif; Nextcloud 35.0.3.2; `maintenance: false`; `needsDbUpgrade: false`; fixer selesai tanpa error yang terlihat. **Tes upload/download melalui browser, bukti backup independen data, dan persetujuan hapus sumber belum disampaikan**, sehingga jangan menandai langkah-langkah itu sebagai sudah selesai.

---

## 13. Membebaskan ruang server A dan rollback

**Kenapa disk A belum kosong?** Bind mount memindahkan *lokasi aktif*, sedangkan direktori lama yang di-*rename* tetap memakai ruang lokal.

Dalam contoh, calon pembersihan adalah:

| Folder lama (lokal VM 100) | Perkiraan |
|---|---:|
| `/var/snap/nextcloud/common/nextcloud/data.pre-nfs` | 76 GiB |
| `/home/backup/port3` | 23 GiB |
| **Total potensial** | **±99 GiB** |

**JANGAN hapus** `.../data`, `/mnt/port3`, `/mnt/nextcloud-remote`, atau folder data pada server B: itu adalah mount/data **produksi**.

Sebelum menyetujui penghapusan sumber lama:

```bash
# SERVER A: inspeksi aman, TIDAK menghapus
findmnt -M /var/snap/nextcloud/common/nextcloud/data
findmnt -M /mnt/port3
findmnt -T /var/snap/nextcloud/common/nextcloud/data.pre-nfs
findmnt -T /home/backup/port3
du -sh /var/snap/nextcloud/common/nextcloud/data.pre-nfs /home/backup/port3
df -h /
```

Pastikan dua direktori lama benar-benar berada di **filesystem lokal**, tidak dipakai aplikasi lain, backup independen tersedia dan restore diuji, serta reboot dan transaksi file baru berhasil. Baru lakukan pembersihan **manual terjadwal** dengan path spesifik yang telah diperiksa dua kali; SOP ini **sengaja tidak menyertakan perintah penghapusan massal siap-tempel**.

### Rollback bila migrasi gagal (sebelum ada penulisan baru)

**Catatan sangat penting:** jika pengguna sudah meng-upload/ubah file atau share setelah cutover, **jangan** kembali ke salinan lama tanpa rekonsiliasi dengan database dan file terbaru.

1. Aktifkan maintenance bila aplikasi masih responsif; hentikan layanan aplikasi dan semua penulis folder tambahan.
2. Pastikan operasi NFS/rsync tidak lagi berlangsung dan unmount bisa dilakukan secara normal.
3. Lepas bind folder tambahan **dulu**, lalu bind data utama. Jangan gunakan `umount -l/-f` untuk menyembunyikan masalah.
4. Pulihkan direktori lama dan `/etc/fstab` backup yang **benar-benar dibuat sebelum cutover**.
5. Hapus **hanya** override systemd yang dibuat migrasi; daemon-reload; pasang kembali mount lokal lama.
6. Mulai aplikasi, periksa database & file. Jika pernah ada penulisan baru, gunakan rencana restore/rekonsiliasi, bukan rollback buta.

**Perintah pola kasus (hanya dalam maintenance dan setelah pemeriksaan):**

```bash
snap stop nextcloud
umount /mnt/port3
umount /var/snap/nextcloud/common/nextcloud/data
rmdir /var/snap/nextcloud/common/nextcloud/data
mv /var/snap/nextcloud/common/nextcloud/data.pre-nfs \
   /var/snap/nextcloud/common/nextcloud/data
cp -a /etc/fstab.before-nextcloud-migration /etc/fstab
# Hapus override 10-nfs-storage.conf yang dibuat migrasi dari unit snap.nextcloud.*
systemctl daemon-reload
mount /mnt/port3       # hanya jika fstab lama memuat bind lokal PORT3
```

Jangan jalankan blok rollback pada server yang saat ini normal. Jika mount hard NFS tersangkut karena server B mati, prioritaskan pemulihan server/jaringan dahulu; pemaksaan unmount saat aplikasi menulis berisiko kehilangan atau merusak data.

---

## 14. Troubleshooting cepat (masalah nyata dan yang mungkin terjadi)

| Gejala | Penyebab paling mungkin | Langkah aman |
|---|---|---|
| IP server B berubah | DHCP mengubah alamat storage | Lihat **14.1**; sebaiknya kembalikan IP lama melalui reservation, atau revisi fstab/DNS secara terencana |
| IP server A berubah | IP klien tak cocok dengan izin ekspor/firewall | Lihat **14.2**; ubah entri IP di server B + `exportfs -ra` |
| `mount.nfs: access denied by server` | IP A tidak diizinkan, export salah, `root_squash`/izin | `exportfs -v`, cek `/etc/exports.d/*.exports`, firewall, owner/ACL |
| `Connection timed out` / tidak dapat mount | Routing, VLAN, DNS, TCP 2049, NFS server mati | `ping`, `ip route`, `ss -lnt`, `journalctl -u nfs-server` |
| NFS `hard` macet saat server B mati | I/O menunggu NFS pulih | Jangan `umount -f/-l` saat produksi; pulihkan network/server storage dahulu |
| Direktori mount tampak kosong | Mount gagal, aplikasi melihat direktori lokal | **Jangan salin/upload lagi** sebelum cek `findmnt -M` |
| Disk tampak penuh meski data dipindah | Backup lokal `data.pre-nfs` dan `EXTRA_A` belum dibersihkan | Baca Bagian 13; jangan hapus sebelum validasi/backup |
| `No space left on device` | Disk server B atau backing Proxmox penuh | Stop operasi, cek `df -hT`, inode, thin pool fisik; pertahankan sumber |
| `Permission denied` saat `touch` | UID/GID, root squash, ACL, mode folder | Uji `sudo -u www-data ...`, `id`, `getfacl`, `exportfs -v`; jangan `chmod 777` |
| `rsync set_acl... Operation not supported (95)` | POSIX ACL tidak dapat ditulis lewat mount NFS | Simpan `getfacl`; rsync tanpa `-A`; pulihkan `setfacl` di server B; verifikasi checksum |
| `rsync exit 23` | Ada data/metadata gagal tersalin | Baca baris error sebelumnya; jangan abaikan hanya karena jumlah file cocok |
| Dump DB `No such file or directory` | Folder tujuan `migration-backups` belum ada | Buat folder lebih dulu, ulangi dump saat MySQL aktif; cek exit dan ukuran |
| `cp -a: preserving permissions... Operation not supported` | Metadata tidak bisa disalin utuh | Periksa exit dan **`cmp` isi file**, gunakan `cp` biasa jika perlu |
| `.ocdata` tidak ditemukan | Instalasi menggunakan `.ncdata`, atau salinan salah | Cari **keduanya** di sumber/tujuan; jangan membuat marker sendiri |
| `umount: target is busy` | Proses memakai mount/folder | `fuser -vm /mnt/port3`; hentikan penulis dengan aman; jangan paksa |
| Reboot: aplikasi tidak start | Mount belum siap, fstab keliru, dependensi guard aktif | `findmnt`, `findmnt --verify`, `systemctl --failed`, `journalctl` |
| Maintenance `true` setelah restart | Nextcloud Snap fixer masih bekerja | `snap logs nextcloud.nextcloud-fixer -n 50`; pastikan proses selesai dan status kembali `false` |
| `Internal Server Error` / upload gagal | Hak tulis, izin Snap, NFS I/O, PHP-fpm, disk | `snap connections nextcloud`, `snap logs nextcloud`, `journalctl`, coba upload kecil |
| Domain/Cloudflared tidak bisa dibuka, NFS normal | Masalah jalur web berbeda dari jalur data | Cek layanan `cloudflared`, DNS web dan proxy; jangan mengubah ekspor NFS tanpa alasan |

### 14.1 Jika **IP SERVER B (storage)** tiba-tiba berubah

**Diagnosis terlebih dahulu; jangan langsung restart VM atau menghapus mount:**

```bash
# SERVER B
ip -4 -br address
ip route
systemctl status nfs-kernel-server --no-pager
exportfs -v

# SERVER A
ip -4 -br address
ip route
findmnt -M /mnt/nextcloud-remote
ping -c 3 IP_B_BARU
```

**Solusi paling aman:** kembalikan **IP B lama** menggunakan DHCP reservation di router atau IP statis yang benar, sehingga konfigurasi NFS klien tetap valid. Jangan mengaktifkan IP statis secara sembarangan melalui SSH jarak jauh; pastikan konsol/akses alternatif tersedia.

**Jika IP B memang harus diganti:** jadwalkan maintenance dan hentikan penulisan data. Pada SERVER A, ubah alamat server B di baris NFS `/etc/fstab` (misal `192.168.18.44` → `IP_B_BARU`), dan pada pemeriksaan sumber IP hard-coded lainnya jika ada. Lakukan unmount/remount secara **terkendali** setelah layanan berhenti dan tidak ada I/O aktif: bind tambahan → bind data utama → NFS induk, lalu mount lagi berurutan terbalik, `systemctl daemon-reload`, `findmnt --verify`, dan `findmnt -M ...`. Jika NFS hard tersangkut, **pulihkan alamat/konektivitas lama dahulu**; jangan memaksa unmount saat file sedang dipakai.

Pada SERVER B, IP-nya sendiri **tidak perlu** mengganti IP klien yang diizinkan dalam `/etc/exports.d/*.exports` *jika IP A tetap sama*, tetapi firewall/network dan DNS harus tetap mengizinkan lalu lintas yang benar. Pengujian akhir: mount, UID/ACL, baca/tulis, aplikasi, reboot.

**Pencegahan permanen:** reservation DHCP berbasis MAC atau IP statis yang dikelola; catat alamat, MAC, gateway dan DNS. Alternatif hostname DNS internal hanya bila DNS sangat andal. Jangan mengandalkan IP publik atau Cloudflare Tunnel untuk NFS LAN.

### 14.2 Jika **IP SERVER A (klien)** tiba-tiba berubah

Contoh: A berubah dari `192.168.18.9` menjadi `192.168.18.20`, B tetap `192.168.18.44`.

**SERVER B:** perbarui alamat klien yang diizinkan dalam `/etc/exports.d/storage.exports` (atau file export yang digunakan):

```exports
/home/office.multititekindo.com 192.168.18.20(rw,sync,no_subtree_check,no_root_squash,mountpoint)
```

Baris di atas **hanya contoh kompatibilitas kasus lama**, bukan anjuran `no_root_squash` untuk instalasi baru. Ganti firewall UFW `allow ... from IP_A_LAMA` menjadi IP baru setelah akses baru berhasil dipastikan; **jangan longgarkan ke seluruh internet**.

Aktifkan ekspor tanpa memformat atau mengutak-atik data:

```bash
sudo exportfs -ra
sudo exportfs -v
sudo ufw status numbered   # bila UFW digunakan
```

**SERVER A:** uji mount lagi, cek `findmnt`, tes tulis sesuai UID layanan; bila koneksi lama macet, pulihkan IP atau gunakan jendela maintenance. Prioritaskan DHCP reservation/IP statis agar kejadian tidak berulang.

### 14.3 Paket diagnostik singkat

**SERVER B:**

```bash
ip -4 -br address
findmnt -M /home/office.multititekindo.com
exportfs -v
ss -lnt | grep ':2049'
df -hT /home/office.multititekindo.com
journalctl -u nfs-server -n 40 --no-pager
```

**SERVER A:**

```bash
ip -4 -br address
findmnt -M /mnt/nextcloud-remote
findmnt -M /var/snap/nextcloud/common/nextcloud/data
findmnt -M /mnt/port3
findmnt --verify
snap services nextcloud
nextcloud.occ status
snap logs nextcloud -n 40
```

---

## 15. Pemeriksaan rutin dan checklist migrasi berikutnya

**Monitoring operasional:** cek mount NFS, service aplikasi, TCP 2049 hanya lewat LAN privat, kapasitas filesystem dan **kapasitas backing storage hypervisor**, inode, performa dan latensi jaringan. Tetapkan alarm bila NFS putus atau disk hampir penuh. Uji restore backup secara berkala; backup file dan database harus konsisten.

**Checklist satu halaman:**

- [ ] Data/IP/disk/direktori sumber & tujuan dicatat, termasuk aplikasi lain yang memakai folder.
- [ ] IP A dan B distabilkan (DHCP reservation atau statis); akses konsol darurat tersedia.
- [ ] Disk B benar, mount UUID benar, kapasitas fisik cukup.
- [ ] Ekspor NFS dibatasi klien tepercaya; firewall hanya jaringan privat.
- [ ] NFS A berhasil mount dan tes tulis sesuai UID aplikasi.
- [ ] Folder data + backup telah dibuat **sebelum** `rsync`/dump.
- [ ] Rsync awal selesai tanpa error data; log dan exit code tercatat.
- [ ] Backup database, konfigurasi, dan file secara independen disimpan.
- [ ] Maintenance aktif; semua penulis dihentikan; rsync final & checksum berhasil.
- [ ] Bila ACL gagal, metadata disimpan dan dipulihkan langsung di server B.
- [ ] Bind mount baru benar; data sumber lama di-*rename*, tidak dihapus.
- [ ] Fstab tidak duplikat, `findmnt --verify` bersih, dependensi systemd terpasang.
- [ ] Aplikasi aktif, maintenance off, pengujian upload/download & external storage berhasil.
- [ ] Reboot terencana dan pemeriksaan ulang mount/layanan selesai.
- [ ] Backup/restore tervalidasi; baru jadwalkan penghapusan sumber lama & cek ruang.

### Catatan pelaksanaan kasus VM 100 → VM 104

| Bagian | Fakta terverifikasi dari terminal |
|---|---|
| Storage B | Disk ext4 di `/home/office.multititekindo.com` |
| NFS | VM 100 memount export dari `192.168.18.44` |
| Transfer utama | 76 GiB; final rsync dan checksum tidak menunjukkan perbedaan |
| PORT3 | 23 GiB; rsync sempat gagal ACL (exit 23), diperbaiki dengan `-aHX` (exit 0), ACL dipulihkan di B |
| Database | Dump 65 MB; `exit 0`; backup lokal & remote identik berdasarkan `cmp` |
| Cutover | Kedua bind mount mengarah ke NFS B; backup lokal sumber dipertahankan |
| Boot | `fstab` divalidasi, override systemd terlihat pada `systemctl cat` |
| Status aplikasi terakhir | Nextcloud 35.0.3.2, layanan aktif, `maintenance: false`, `needsDbUpgrade: false` |
| **Belum ada bukti final** | Upload/download melalui browser, salinan data independen yang teruji, izin penghapusan sumber lama |

**Catatan penting:** walaupun file sudah aktif di B, ruang di A tidak berkurang sampai backup lokal lama dihapus **setelah** seluruh checklist keamanan benar-benar terpenuhi. Jika server B mati, aplikasi tetap bergantung pada B; NFS adalah pemisahan penyimpanan, bukan high availability.

---

## Referensi teknis

- Ubuntu Server — NFS: https://ubuntu.com/server/docs/network-file-system-nfs/
- `exports(5)` (opsi NFS/root squash): https://manpages.ubuntu.com/manpages/jammy/man5/exports.5.html
- Nextcloud Snap — Change data directory: https://github.com/nextcloud-snap/nextcloud-snap/wiki/Wiki-Change-data-directory
- Nextcloud Snap — External storage: https://github.com/nextcloud-snap/nextcloud-snap/wiki/Managing-external-media%2C-shares-and-storage
- Nextcloud Snap — Backup and Restore: https://github.com/nextcloud-snap/nextcloud-snap/wiki/Backup-and-Restore
- `systemd.mount`: https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html
- `systemd.unit`: https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html

**Penutup:** Gunakan dokumen ini sebagai **template SOP**, bukan skrip yang dijalankan sekaligus. Ganti parameter, eksekusi per tahap pada server yang benar, dokumentasikan hasil, dan pertahankan backup independen sebelum menghapus data lama.
