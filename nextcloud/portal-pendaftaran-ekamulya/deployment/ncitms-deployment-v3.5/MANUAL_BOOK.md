# Manual Book NCITMS V3.5.0-rc1

## 1. Arsitektur

```text
Browser HTTPS → terminator TLS eksternal → Nginx khusus 127.0.0.1:8095
                                           ↓
                                     Hub 127.0.0.1:8096
                                           ↓
                                       SQLite
Browser → Nextcloud Forms HTTPS (layanan terpisah)
```

Hub menggunakan Python HTTP server dan modul Appearance/Builder. Bukan Flask, bukan container, bukan installer Nextcloud. Lembaga, host portal dan host Nextcloud dipilih saat instalasi. Operator mengikuti hak akses V3.4; tidak ada custom RBAC/2FA baru di RC1. Tidak ada formulir dummy yang di-seed.

| Lokasi | Fungsi |
|---|---|
| `/opt/ncitms-hub/` | Source runtime |
| `/opt/ncitms-hub/manage/` | Backup, restore, audit |
| `/var/lib/ncitms-hub/hub.sqlite3` | Database portal |
| `/etc/ncitms-portal/portal.env` | Konfigurasi identitas dan domain |
| `/etc/ncitms-portal/nginx.conf` | Konfigurasi Nginx instance khusus |
| `/var/backups/ncitms-portal/` | Backup privat |
| `/run/ncitms-portal/` | Direktori runtime Nginx |

## 2. Instalasi baru

Gunakan VPS/VM uji Ubuntu dengan systemd, Python 3.11+, Pillow, Nginx dan port 8095/8096 kosong. Pastikan paket Nginx default tidak konflik dengan web server lain sebelum menginstal paket. Tidak perlu akses database Nextcloud. Nextcloud harus telah tersedia di domain HTTPS. DNS/sertifikat/tunnel tidak dibuat otomatis oleh installer. Jangan menjalankan pada VPS produksi dengan aplikasi NCITMS yang sudah terpasang; installer menolak direktori, unit dan akun sistem yang telah ada. Jika instalasi parsial gagal, file ditinggalkan untuk diagnosis, bukan dihapus otomatis.

```bash
sudo apt update
sudo apt install python3 python3-pil nginx curl iproute2 util-linux tzdata
cd ncitms-deployment-v3.5
sudo bash install.sh
```

Masukkan nama lembaga (huruf, angka, spasi dan tanda baca terbatas), domain portal dan domain Nextcloud terpisah tanpa `https://`, username administrator, password minimal 14 karakter dan konfirmasi. Password dimasukkan lewat terminal, bukan CLI argument. Pilih backup harian jika diinginkan. Ketik INSTALL untuk melanjutkan. Username mengikuti validasi aplikasi V3.4.

## 3. HTTPS publik

- Cloudflare Tunnel: pada tunnel yang sudah tersedia, buat public hostname sesuai domain portal dan arahkan service HTTP ke `127.0.0.1:8095`. Pastikan cloudflared berada pada host/network namespace yang dapat mencapai loopback tersebut. Hindari caching admin dan portal dinamis. Jangan menimpa tunnel Nextcloud. Pembuatan tunnel, DNS dan credential Cloudflare merupakan pekerjaan terpisah.
- IP publik: gunakan reverse proxy HTTPS yang sudah Anda kelola, sertifikat valid, dan arahkan domain portal ke `http://127.0.0.1:8095`. Pastikan host HTTPS publik sama dengan `NCITMS_HOST`. Konfigurasi TLS/firewall bukan bagian installer. Jangan mengikat backend ke IP publik. Jangan mematikan HTTPS atau Secure cookie.

Uji `curl -fsS https://portal.example.com/` (ganti domain), lalu buka `/admin/` melalui browser. Gunakan Ctrl+Shift+R bila tampilan lama tertahan. Pemeriksaan lokal tidak membuktikan login browser HTTPS berjalan.

## 4. Operasional

Super Admin membuka `/admin/`, menambahkan link publik Nextcloud Forms dari domain yang dikonfigurasi, mengatur profil, tema, media, hero banner, kategori, thumbnail, FAQ, navigasi, jadwal, pengumuman dan publikasi. Menu Pengguna & akses membuat operator dengan password kuat; uji dengan Incognito. Operator tidak mendapat akses manajemen pengguna, maintenance, backup/restore, audit atau SEO khusus Super Admin. Statistik portal adalah pageview/klik, bukan hasil submission. Fitur yang berasal dari V3.4 perlu diuji regresi di deployment baru.

## 5. Audit dan troubleshooting

```bash
sudo /opt/ncitms-hub/manage/audit.sh
systemctl status ncitms-hub.service ncitms-portal.service --no-pager
journalctl -u ncitms-hub.service -u ncitms-portal.service -n 100 --no-pager
ss -lntp | grep -E ':(8095|8096)\b'
curl -sSI http://127.0.0.1:8095/ # HEAD dapat tidak didukung; gunakan GET berikut
curl -fsS http://127.0.0.1:8095/ -o /dev/null
```

| Masalah | Tindakan |
|---|---|
| Port digunakan | Cari pemilik port; jangan kill service sembarangan |
| PIL tidak tersedia | Instal python3-pil distro untuk /usr/bin/python3 |
| Nginx gagal | Periksa log unit dan runtime directory; jangan ubah nginx global |
| 403 pada login | Gunakan HTTPS dan host tepat, refresh sesi; periksa origin |
| Link form ditolak | Gunakan URL publik `/index.php/apps/forms/s/TOKEN` dari domain Nextcloud terkonfigurasi |
| 503 maintenance | Nonaktifkan maintenance sebelum audit/restore; audit saat ini mensyaratkan HTTP 200 |
| HTTPS belum aktif | Periksa tunnel, DNS, sertifikat dan reverse proxy eksternal |
| Installer berhenti | Periksa log; jangan hapus direktori lama atau ulangi secara membabi buta |

## 6. Backup portal

```bash
sudo /opt/ncitms-hub/manage/backup.sh
systemctl list-timers ncitms-backup.timer
```

Backup online SQLite mencakup akun, password hash, daftar form, media BLOB, pengaturan, statistik dan audit dalam DB. Manifest menyimpan checksum dan identitas konfigurasi. Direktori mode privat. Jadwal harian opsional, tidak menghapus backup lama otomatis; pantau kapasitas disk dan salin ke storage privat terpisah. Backup ini **bukan** image VPS, backup Nextcloud Forms/Tables, sync state, atau credential tunnel. Simpan source release yang cocok, serta konfigurasi dan credential eksternal melalui mekanisme terpisah. Jangan upload DB atau manifest produksi ke GitHub publik.

## 7. Restore dan migrasi antar-VPS

Install RC1 di VPS tujuan terlebih dahulu dengan domain Nextcloud yang sama. Domain portal boleh berbeda. Pindahkan direktori PORTABLE via metode transfer privat (misalnya SFTP). Nonaktifkan maintenance pada portal asal sebelum membuat backup. Backup dan restore belum diuji lewat systemd produksi; lakukan latihan pada staging.

```bash
sudo /opt/ncitms-hub/manage/restore.sh /path/PORTABLE-backup
```

Restore memeriksa checksum, struktur DB dan kesamaan domain Nextcloud. Menghentikan hanya service portal/hub sementara, membuat snapshot sebelum restore, mengganti database, mencabut sesi login, menjalankan kembali service dan audit. Kegagalan sesudah penggantian memicu percobaan rollback DB sebelumnya. Jika rollback gagal, ikuti log dan jangan memaksa start. Kredensial admin berasal dari DB sumber setelah restore; akun awal VPS tujuan ditimpa. Media dan konten publik ikut berpindah. Periksa URL kustom dalam nav, SEO, footer dan kontak secara manual karena tidak ditulis ulang.

Untuk sumber legacy V3.4 (bukan V3.3.2), dari paket RC1:

```bash
sudo bash export-legacy.sh
```

Script mencocokkan hash modul asli V3.4, membaca konstanta HOST dan NC secara statis, dan mengambil snapshot DB. Ini tidak mengubah sistem lama. Export legacy belum diuji langsung di VPS lama. Jangan hapus VPS asal hingga seluruh pengujian tujuan lulus. Bila Nextcloud juga pindah domain, alat migrasi URL/Forms/Tables belum tersedia; jangan memaksakan restore.

## 8. Sinkronisasi Nextcloud Forms–Tables

Belum diaktifkan otomatis. Script historis V1/V2 pada repository memakai form ID, table ID, UUID dan mapping khusus; review dengan API, hak akses service account minimum, dry-run, backup Nextcloud, dan verifikasi kolom sebelum mengaktifkan timer. Hindari penggunaan token admin utama. Portal tetap dapat berfungsi sebagai katalog form tanpa sync.

## 9. Pengembangan dan pembaruan

RC1 tidak meng-upgrade instalasi lama in-place. Untuk update: review perubahan sumber, gunakan release/commit yang dipatok, staging, backup, pengujian migrasi, dan persetujuan operator. Jangan menggunakan curl-pipe-bash atau update otomatis dari main. Update Manager, uninstall, sinkronisasi generik dan automated GitHub Actions adalah pekerjaan berikutnya. Lihat ROADMAP.md dan TEST-REPORT.md.

## 10. Checklist penerimaan

- [ ] Install dari VPS systemd kosong; audit 200 dan kedua service aktif.
- [ ] HTTPS domain baru, login nyata browser, formulir Nextcloud publik.
- [ ] Uji operator, pencarian, slideshow, banner, upload media, tema, profil, publikasi, navigasi, FAQ, pengumuman.
- [ ] Backup harian, simulasi backup rusak, restore setelah restart, verifikasi akun/media/konfigurasi.
- [ ] Migrasi ke VPS kedua dengan domain portal baru.
- [ ] Konflik port dan direktori lama ditolak tanpa perubahan.
- [ ] Uji rollback ketika service gagal, tanpa gangguan Nextcloud.
- [ ] Review keamanan dan log tanpa membocorkan kredensial.

Hanya setelah semua pengujian yang relevan lulus dapat RC1 dipromosikan menjadi release stabil.
