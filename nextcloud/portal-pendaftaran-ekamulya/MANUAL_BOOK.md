# MANUAL BOOK — NCITMS Registration Hub

Panduan operasional, administrasi dan pengembangan | Edisi V3.4 | 29 November 2026

**Status:** V3.3.2 lulus 9/9 pengujian visual produksi menurut operator dan audit server menunjukkan layanan aktif. V3.4 memiliki laporan 144 tes HTTP/Nginx dan 18 tes Chromium lokal; instalasi serta uji penerimaan produksi V3.4 belum tercatat. Jangan menyamakan laporan pengujian lokal dengan hasil produksi.

## 1. Tujuan dan arsitektur

Portal menjadi katalog dan pusat informasi pendaftaran. Pengunjung memilih formulir lalu diarahkan ke Nextcloud Forms; jawaban tersimpan di Nextcloud. Sinkronisasi terpisah membawa data ke Nextcloud Tables sesuai pemetaan. Builder tidak mengganti Forms atau Tables.

```mermaid
flowchart LR
  U[Pengunjung / petugas] --> C[Cloudflare Tunnel]
  C --> N[Nginx portal :8095]
  N --> H[Python Hub :8096]
  H --> D[(SQLite Hub)]
  U --> F[Nextcloud Forms]
  F --> S[Job sinkronisasi]
  S --> T[Nextcloud Tables]
```

| Komponen | Lokasi / fungsi |
|---|---|
| Portal | `https://registration.example.com/` |
| Akses petugas | `/admin/` |
| App | `/opt/ncitms-hub/app.py` |
| Builder | `/opt/ncitms-hub/ncitms_builder.py` |
| SQLite | `/var/lib/ncitms-hub/hub.sqlite3` |
| Nginx portal | `/etc/ncitms-portal/nginx.conf` |
| Backup | `/var/backups/ncitms-portal/` |
| Service | `ncitms-hub.service`, `ncitms-portal.service`, `cloudflared.service`, `ncitms-sync.timer` |

Port 8095 dan 8096 adalah listener lokal; jangan dibuka ke internet. Nextcloud Snap, Cloudflare dan sinkronisasi tidak perlu direstart untuk upgrade builder biasa.

## 2. Instalasi baru dan upgrade

Untuk host baru baca [MANUAL-INFRASTRUCTURE-V3.0.md](MANUAL-INFRASTRUCTURE-V3.0.md). Source V3.0 adalah referensi tersanitasi yang harus disesuaikan lokal. Jangan gunakan installer fresh-install di host produksi yang sudah aktif. Siapkan Forms, Tables, token share publik yang memang diperuntukkan untuk umum, akun integrasi dengan hak minimum, Nginx dan tunnel. Aktifkan sinkronisasi hanya setelah dry run dan pemetaan berhasil.

Prasyarat: Linux dengan systemd, Python 3, SQLite (modul stdlib), Pillow (`python3-pil`), Nginx khusus portal, curl, unzip, tar, flock, timezone Asia/Jakarta, akses teknisi yang sah dan ruang backup. Git diperlukan untuk pengembangan, bukan runtime.

Jalur upgrade historis: V3.0 → V3.1 → hotfix V3.1.1 → V3.1.2 (penyesuaian Referrer-Policy jika diperlukan) → V3.2 → V3.2.1 → V3.2.2 → V3.2.3 → V3.3 → V3.3.1 → V3.3.2 → V3.4. Ikuti README per versi, periksa anchor/hash dan kondisi host; V3.1.2 tidak tersedia sebagai artefak standalone di paket ini. Jangan mengulang semua versi pada VPS yang sudah lebih baru.

Pada V3.3.2 asli:

```bash
cd releases/ncitms-builder-v3.4
sudo bash install.sh && sudo bash audit.sh
```

Installer mencadangkan source dan SQLite, mengganti modul, restart Hub, memeriksa kesehatan lokal dan penolakan POST anonim. Simpan path backup yang dicetak. Jika source berbeda, jangan bypass checksum. Jika sudah V3.4, cukup audit. Tidak perlu reinstall Nextcloud.

## 3. Manual pengunjung

1. Buka halaman utama; poster hero berganti otomatis sesuai pengaturan. Klik poster untuk membaca ukuran besar dan tutup agar slideshow berjalan kembali (jika JavaScript aktif).
2. Klik Lihat formulir atau menu Formulir. Pada V3.4 ketik kata kunci atau pilih kategori untuk memfilter tanpa reload. Reset untuk melihat semua formulir; fallback GET kembali ke bagian formulir jika JavaScript tidak berjalan.
3. Pilih program dan buka formulir resmi. Lengkapi dan kirim di Nextcloud Forms. Hub hanya mencatat klik, bukan konfirmasi keberhasilan submission.
4. Lihat Panduan, FAQ, kontak, informasi penting di bagian atas atau hubungi WhatsApp. V3.4 mengganti popup mengambang dengan notifikasi ringkas inline.

## 4. Manual petugas dan Super Admin

Login lewat footer **Akses petugas** (V3.4) atau `/admin/`. Gunakan password unik; logout saat selesai. Tombol login tersembunyi dari header tidak berarti endpoint menjadi rahasia.

| Menu | Prosedur |
|---|---|
| Kelola formulir & tema | Tambah/edit judul, deskripsi, link Forms, urutan dan status aktif. Pilih tema dan upload logo. Penghapusan katalog tidak menghapus Forms di Nextcloud. Aksi legacy langsung aktif, bukan draft. |
| Profil & footer | Isi nama, tagline, alamat, kontak, jam operasional dan footer. Simpan atau terbitkan; kosongkan WhatsApp jika tidak digunakan. |
| Hero banner | Isi judul, deskripsi dan label tombol. Pilih media berdasarkan nama, keterangan dan urutan. Maksimal 8 slide. Aktifkan autoplay dan durasi (3/5/7/10/15 detik). Lepas gambar dari daftar tanpa menghapus file asli. |
| Warna, font & favicon | Gunakan color picker, pilihan font dan media favicon; ikuti tema jika tidak ingin custom. |
| Thumbnail & jadwal | Pilih thumbnail dan kategori tiap form, atur awal/akhir dalam WIB; kosong berarti tanpa batas pada sisi terkait. Form nonaktif tetap tersembunyi. Link langsung Nextcloud tidak dibatasi jadwal portal. |
| Pengumuman & popup | Isi judul, isi, tanggal berlaku dan pilihan cara tampil. V3.4 mode popup menjadi notifikasi ringkas di atas hero. |
| FAQ & panduan | Isi panduan dan pasangan pertanyaan/jawaban dengan editor terpisah. |
| Navigasi | Nama menu dan tujuan internal via dropdown atau link HTTPS yang valid. Kosong mengembalikan menu standar. |
| Media Library | Upload PNG/JPEG/WebP statis ≤1 MiB; pilih tujuan (banner, thumbnail, favicon; SEO hanya Super Admin), simpan/publikasikan. File dirujuk draft/publikasi/snapshot tidak dapat dihapus. |
| Statistik | Baca pageview dan klik tautan per hari/form; bukan jumlah peserta, pengunjung unik atau submission aktual. |
| SEO & preview link | Khusus Super Admin: judul, deskripsi, canonical dan Open Graph; crawler pihak ketiga dapat menyimpan cache. |
| Backup & audit | Khusus Super Admin: snapshot konfigurasi, restore ke draft, audit tindakan builder. Bukan backup server penuh. |
| Maintenance | Khusus Super Admin: atur mode maintenance dan terbitkan. Portal/redirect dapat 503, admin tetap tersedia. |
| Pengguna & akses | Khusus Super Admin V3.4: buat akun Operator Portal, aktif/nonaktif dan reset password. |

### 4.1 Draft, pratinjau dan publikasi

Simpan draft menyimpan isian editor. Pratinjau menampilkan draft yang telah disimpan. Publikasikan draft tersimpan menerbitkan perubahan yang sebelumnya disimpan; tombol Simpan & publikasikan menyimpan isian saat ini sekaligus menerbitkan perubahan dalam scope yang diizinkan. Draft dibagi antaroperator; koordinasikan edit agar tidak saling menimpa. Jika konflik revisi, muat ulang dan periksa perubahan staf lain. Operator tidak menerbitkan draft khusus Super Admin. CRUD formulir/tema/logo legacy berlaku langsung; bukan bagian transaksi draft.

### 4.2 Membuat operator

Super Admin → Pengguna & akses → Tambah pengguna. Username 3–40 karakter, huruf/angka/titik/garis bawah/tanda hubung; password minimal 14 karakter. Gunakan username persis saat login. Jangan menggunakan password yang sama dengan Nextcloud atau SSH. Buat akun terpisah untuk tiap staf. Uji dengan Incognito; jangan membagikan kata sandi lewat chat atau log.

Operator dapat mengelola formulir, tema/logo, profil/footer, hero, warna/font/favicon, thumbnail/jadwal, pengumuman, FAQ, navigasi, media dan statistik serta draft/preview/publikasi konten yang diizinkan. Operator tidak dapat mengelola pengguna, SEO, backup/restore, maintenance atau audit. Akun utama tetap Super Admin. Reset atau nonaktifkan operator mencabut sesi aktif; penggantian password mandiri operator belum ada. Jangan mengandalkan menu tersembunyi: pembatasan backend harus diuji.

## 5. Audit dan troubleshooting

```bash
systemctl is-active ncitms-hub.service ncitms-portal.service cloudflared.service ncitms-sync.timer
cd releases/ncitms-builder-v3.4
sudo bash audit.sh
```

Jalankan audit versi yang sedang dipasang. Periksa HTTP lokal/publik, marker versi terbaru, SQLite, jumlah media/banner, draft/publik, CSP dan operator. Hash CSP yang sesuai belum membuktikan skrip berjalan di browser. Log lama `stage=auth` juga dapat berasal dari tes POST anonim; lihat waktu dan gejala yang aktual.

| Gejala | Tindakan |
|---|---|
| ZIP tidak ditemukan | `ls -lh /home/office/` dan upload ulang; gunakan `&&` agar proses berhenti bila gagal. |
| Banyak `command not found` | Hentikan dengan Ctrl+C, buka SSH baru, salin hanya blok perintah, bukan output lama. |
| Origin tidak diizinkan / upload 500 | Audit Origin, Referrer-Policy (jangan duplikat), route `/admin/builder-upload`, limit 1100k dan log Hub. Jangan longgarkan CSP/CSRF global. |
| Media kosong | Periksa batas file, stage auth/parse/normalize/database/committed, lalu jumlah media. Jangan langsung menganggap publikasi gagal. |
| Media tersimpan tapi poster belum tampil | Pilih penempatan, simpan dan publikasikan; cek jumlah banner publik. |
| Banner bertumpuk / tidak autoplay | Gunakan V3.3.2 atau lebih baru; periksa autoplay, ≥2 banner publik, CSP, Rocket Loader dan uji desktop/HP. Ctrl+Shift+R. |
| Pencarian kembali ke atas | Pastikan V3.4 aktif; uji live search dan fallback `#formulir`. |
| 403 operator | Periksa scope, sesi, status aktif; larangan menu sensitif adalah normal. Jangan mengubah operator ke tabel admins untuk bypass. |
| Sync tidak berjalan | Lihat timer/service, audit mapping dan dry run sesuai manual infrastruktur. Jangan membuat ulang tabel peserta. |
| SQLite tidak ditemukan | Path yang benar pada referensi ini `/var/lib/ncitms-hub/hub.sqlite3`, bukan `/opt/ncitms-hub/hub.sqlite3`. |
| Checksum baseline berbeda | Hentikan upgrade, identifikasi perubahan live, buat backup dan review diff. |

Log teknis:

```bash
sudo journalctl -u ncitms-hub.service --since '30 min ago' --no-pager
sudo journalctl -u ncitms-sync.service --since '30 min ago' --no-pager
```

Redaksi token, cookies, URL privat, kredensial dan data peserta sebelum berbagi log.

## 6. Backup dan pemulihan

Backup terverifikasi V3.3.2 yang dilaporkan operator: 5,1 MB, SQLite `integrity_check=ok`, 1 admin, 2 formulir, 4 media, 12 snapshot, 24 audit, 3 baris statistik; checksum seluruh tujuh file lolos. Semua layanan aktif. Ini bukan backup Nextcloud penuh dan belum diuji restore bencana.

Gunakan backup SQLite online API, bukan `cp` database aktif. Simpan source aplikasi, konfigurasi portal dan unit systemd serta metadata owner/mode. Lihat `tools/backup-portal.sh` untuk contoh backup non-destruktif. Jalankan setelah memastikan tidak ada deployment paralel. Simpan salinan terenkripsi di luar VPS, verifikasi checksum, uji pemulihan di staging. Backup dapat mengandung akun, token sesi, URL formulir dan data sensitif: jangan commit.

```bash
sudo bash tools/backup-portal.sh
```

Rollback V3.4 ke V3.3.2 menggunakan path backup **dari installer V3.4**, bukan backup stable biasa:

```bash
cd releases/ncitms-builder-v3.4
sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.4-XXXXXXXX
```

Ganti placeholder dengan path valid. Rollback mengganti modul, tidak menimpa SQLite; tabel operator tetap ada, tidak dikenali versi lama. Saat upgrade kembali, sesi operator yang belum kedaluwarsa dapat berlaku lagi: reset/nonaktifkan sesuai kebutuhan. Jangan restore snapshot lama ke produksi tanpa persetujuan dan backup data terkini; data yang lebih baru dapat hilang. Pemulihan penuh, backup Cloudflare, sinkronisasi dan Nextcloud mengikuti manual infrastruktur.

## 7. Uji penerimaan setiap rilis

- [ ] Backup privat konsisten, checksum valid dan path dicatat.
- [ ] Audit versi lokal serta publik, semua service/timer yang diperlukan aktif, SQLite normal.
- [ ] Desktop/HP: layout, satu poster per waktu, autoplay, lightbox dan resume, tanpa scrollbar/nav/jeda.
- [ ] Pengumuman tidak menutupi poster, Admin Login tidak tampil di header, footer berfungsi.
- [ ] Cari, kategori, reset dan tidak ada hasil tanpa reload; fallback saat JS nonaktif.
- [ ] Login Super Admin, buat operator uji; uji CRUD yang diizinkan serta penolakan URL/POST yang dilarang.
- [ ] Operator tidak menerbitkan draft SEO/maintenance pemilik; reset/nonaktifkan mencabut sesi.
- [ ] Form lama tetap tersedia, media/logo/tema tidak hilang, sinkronisasi tetap normal.
- [ ] Catat versi, waktu, pemeriksa dan temuan. Hapus/nonaktifkan akun uji; jangan gunakan data peserta nyata.

## 8. Pengembangan dan GitHub

Baca [DEVELOPMENT.md](DEVELOPMENT.md), [SECURITY.md](SECURITY.md), [GITHUB.md](GITHUB.md) dan [CHANGELOG.md](CHANGELOG.md). Gunakan staging terisolasi untuk tes; jangan menjalankan test suite yang menggunakan port 8095/8096 pada VPS produksi. Perubahan versi harus kumulatif, dengan backup, rollback, pengujian regresi dan dokumentasi. V3.4 baru menjadi baseline setelah uji penerimaan produksi lulus.

## 9. Batasan

Statistik bukan pendaftar aktual, jadwal portal tidak mengunci URL Forms langsung, draft bersama, reset password operator oleh Super Admin, audit operasi legacy belum lengkap, belum ada 2FA tambahan atau audit keamanan independen. Pengujian restore bencana dan beban penuh belum dilakukan. Semua hasil tes di folder release adalah laporan historis, bukan jaminan bebas bug.
