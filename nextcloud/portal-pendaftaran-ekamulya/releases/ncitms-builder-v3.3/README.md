# NCITMS Hub V3.3 — Friendly Administration

Upgrade kumulatif dari paket V3.2.3 asli. Hanya mengganti `/opt/ncitms-hub/ncitms_builder.py`. Tidak mengubah app.py, Nginx, Cloudflare, akun, logo, tema, Forms, Tables, sinkronisasi, atau skema SQLite. Data draft, publikasi, media, statistik dan snapshot tetap ada.

## Instalasi
Upload ZIP ke `/home/office` lalu:

```bash
cd /home/office && unzip -o NCITMS-Builder-Friendly-Admin-V3.3.zip && cd ncitms-builder-v3.3 && sudo bash install.sh && sudo bash audit.sh
```

Installer mencocokkan SHA256 modul V3.2.3 asli, menguji sintaks, memeriksa layanan, membuat backup modul dan snapshot SQLite konsisten, lalu restart Hub dan verifikasi marker serta penolakan POST anonim. Berhenti tanpa perubahan jika versi berbeda. Jika verifikasi gagal, modul lama dipulihkan; DB aktif tidak ditimpa. Ada jeda singkat pada portal saat restart Hub. Tidak restart Nextcloud atau Cloudflare.

## Panduan admin
Buka `/admin/builder` setelah Ctrl+Shift+R.
- **Hero banner**: pilih gambar berdasarkan nama, lihat pratinjau gambar yang sudah tersimpan. Klik `+ Gambar banner` untuk slot baru. Atur nomor urutan tayang (1 paling awal); jika nomor sama, urutan kartu menentukan. Centang Lepas dari slideshow atau pilih Tidak digunakan untuk melepas slide tanpa menghapus file. Maksimal 8. Atur autoplay dan durasi seperti sebelumnya. Klik Simpan draft atau Simpan dan terbitkan semua perubahan. Preview menampilkan draft yang sudah disimpan, bukan perubahan belum disimpan. Pratinjau gambar baru tampil setelah penyimpanan; tidak ada drag-and-drop.
- **Warna, font & favicon**: pilih Ikuti tema atau Gunakan warna pilihan sendiri, klik kotak warna. Font memakai nama yang jelas. Favicon dan gambar SEO dipilih berdasarkan nama, bukan ID. Gambar lama tampil sebagai pratinjau.
- **FAQ & panduan**: buka slot baru, isi pertanyaan/jawaban terpisah. Centang Hapus dari daftar ini untuk menghapus. Maksimal 20.
- **Navigasi**: isi nama menu, pilih tujuan internal atau Website lain; URL HTTPS hanya untuk pilihan website lain. Centang hapus atau pilih Tidak digunakan. Jika semua dihapus, menu default kembali tampil. Maksimal 10.
- **Pengumuman**: isi judul, isi, tanggal opsional dan pilihan popup yang jelas. Maksimal 10. Centang hapus untuk menghapus.
- **Media library**: upload PNG/JPEG/WebP statis <=1 MiB, nama gambar, pilih penempatan, simpan/publikasikan. Status dan penggunaan (banner, favicon, thumbnail, preview tautan, snapshot) terlihat; ID tidak ditampilkan. Gambar yang digunakan tidak dapat dihapus. Gambar yang tidak digunakan memerlukan centang konfirmasi.
- **Thumbnail & jadwal**: pilih gambar dengan nama; tanggal kosong berarti tidak ada batas pada sisi tersebut. Status jadwal tidak menggantikan status aktif/nonaktif di katalog formulir. Penutupan hanya berlaku pada portal, bukan URL Nextcloud langsung.
- **Profil**: nomor telepon dan WhatsApp memakai input telepon, email dan Instagram memakai jenis input sesuai. Nomor WA dapat diawali 08 atau +62. Kontak kosong tidak ditampilkan.
- **Backup & audit**: snapshot ditampilkan berdasarkan waktu, aktivitas berbahasa Indonesia. Restore hanya ke draft, perlu publikasi agar berlaku pada situs publik. Snapshot bukan backup Nextcloud/akun.
- **Maintenance**: pilih dibuka atau ditutup sementara dengan pesan. Admin tetap dapat masuk.

## Batasan
Form memakai native HTML tanpa script admin baru. Pemilihan warna kustom memerlukan mode warna sendiri. Batas request konfigurasi tetap 16 KiB dan batas media lama tetap berlaku (100 gambar/64 MiB). Untuk daftar berisi banyak teks panjang, pendekkan total konten jika request melampaui batas. Kesalahan validasi menampilkan pesan dan halaman terakhir tersimpan; gunakan tombol Back bila perlu untuk mencoba memulihkan isian belum tersimpan. Browser tidak selalu mempertahankan isian. Format API lama tetap diterima demi kompatibilitas. ID internal tetap ada dalam nilai HTML/DB. Tidak ada perubahan keamanan autentikasi, CSRF, Origin, atau CSP. Publikasi gabungan menerbitkan SEMUA draft tersimpan, bukan hanya menu aktif. Tidak menambahkan statistik jumlah pendaftar aktual atau mengubah integrasi Nextcloud.

## Rollback
```bash
sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.3-XXXXXXXX
```
Gunakan path aktual installer. Rollback mengembalikan modul V3.2.3 tanpa menimpa SQLite. Editor lama tidak nyaman mengedit teks yang mengandung `|` atau baris baru dari editor V3.3; tampilan publik masih dapat membacanya. Snapshot DB adalah cadangan darurat, jangan restore DB aktif tanpa prosedur pemulihan tersendiri.

## Pengujian (lingkungan lokal, bukan VPS produksi)
- `UI_FIXTURE_DIR=/tmp/ncitms33-ui python3 tests/test_integration.py`: membutuhkan nginx, Pillow, BeautifulSoup4; port 8095/8096 kosong. Menggunakan DB simulasi, bukan DB produksi. 94 pemeriksaan lulus.
- `python3 tests/test_admin_browser.py /tmp/ncitms33-ui`: membutuhkan Chromium, Playwright. Memeriksa HTML yang dihasilkan oleh backend aktual, dengan jaringan diblokir; 20 pemeriksaan lulus. Tidak melakukan login jaringan atau menguji gambar yang diunduh browser. Pengiriman field diuji terpisah melalui HTTP/Nginx.
- `python3 tests/test_carousel_browser.py`: 10 pemeriksaan komponen slideshow Chromium lulus.
- `bash -n install.sh rollback.sh audit.sh` (jalankan untuk masing-masing file): sintaks installer valid. Installer systemd dan Cloudflare produksi belum dijalankan di VPS.
