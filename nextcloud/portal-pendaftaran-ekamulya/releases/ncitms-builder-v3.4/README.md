# NCITMS Portal Builder V3.4 — UX & Operator Portal

Upgrade kumulatif khusus V3.3.2 asli. Tidak mengubah Nextcloud Forms/Tables, Nginx, Cloudflare, atau timer sinkronisasi. Hanya modul builder diganti; Hub direstart singkat. Dua tabel SQLite baru dibuat secara additive untuk akun dan sesi operator. Akun utama tetap di tabel admins; password memakai fungsi PBKDF2 yang sudah ada. Jangan membagikan database/backup ke GitHub.

## Instalasi
Upload NCITMS-Builder-Portal-UX-V3.4.zip ke /home/office.

```bash
cd /home/office && unzip -o NCITMS-Builder-Portal-UX-V3.4.zip && cd ncitms-builder-v3.4 && sudo bash install.sh && sudo bash audit.sh
```

Installer memeriksa SHA256 modul V3.3.2 asli, membuat snapshot SQLite konsisten dan salinan modul, lalu memeriksa marker HTTP serta penolakan POST anonim. Jika gagal setelah penggantian, modul dikembalikan otomatis. Tidak ada overwrite database saat rollback. Simpan path backup yang dicetak installer.

## Penggunaan
- Notifikasi penting di atas hero, bukan popup melayang. Klik Lihat info untuk menuju pengumuman lengkap. Pengaturan lama popup=1 tetap bekerja sebagai notifikasi ringkas.
- Login melalui https://registration.example.com/admin/ atau tautan Akses petugas di footer. Tombol header dihapus.
- Pencarian judul/deskripsi/kategori langsung di browser. Reset mengembalikan daftar. Jika JavaScript diblokir, tombol Cari melakukan GET ke #formulir; filter server tetap bekerja. Tidak ada akses data respons Nextcloud.
- Super Admin: login lama, pilih Pengguna & akses, masukkan username 3–40 karakter (huruf/angka/._-) dan password minimal 14 karakter, ulangi password. Username unik tanpa membedakan kapital saat pembuatan. Login memakai username persis. Akun baru adalah Operator Portal, bukan akun Nextcloud.
- Super Admin dapat nonaktifkan, aktifkan kembali, reset password. Reset/nonaktifkan memutus sesi operator. Operator meminta Super Admin untuk reset password; belum tersedia penggantian password mandiri operator.
- Operator: formulir/tema/logo, profil, hero, warna/font/favicon, thumbnail/jadwal, pengumuman, FAQ, navigasi, media, statistik, simpan/preview/publikasi konten. Statistik hanya pageview dan klik, bukan pendaftar aktual. Penghapusan tautan formulir hanya dari katalog portal. Operator tidak dapat mengelola SEO/OG, backup/restore, maintenance, pengguna atau audit log. Pembatasan GET dan POST di server; publikasi operator hanya menyalin kunci yang diizinkan, menyisakan draft khusus pemilik. Draft konten merupakan ruang bersama, bukan per pengguna. Aksi legacy formulir/tema belum ditambahkan ke builder audit; aksi builder dan pengelolaan operator tercatat.
- Akun dan sesi operator disimpan terpisah dari akun/sesi native, agar V3.3.2 tidak memperlakukan operator sebagai Super Admin setelah rollback. Saat kembali ke V3.4, data operator tetap ada; sesi yang belum kedaluwarsa dapat tetap berlaku kecuali dicabut.

## Rollback
```bash
cd /home/office/ncitms-builder-v3.4
sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.4-XXXXXXXX
```
Ganti path sesuai output install. Hanya modul dikembalikan; data konfigurasi terbaru tidak ditimpa. Operator tidak dapat login di versi lama. Untuk pembaruan kembali, nonaktifkan/reset akun bila diperlukan. Jangan memulihkan snapshot database tanpa memeriksa data yang lebih baru.

## Validasi produksi
1. Ctrl+Shift+R, desktop dan HP: popup tidak menutupi poster, admin tidak ada di header, cari/reset tidak refresh, slideshow masih berganti dan klik lightbox bekerja.
2. Super Admin login, buat operator uji dengan password unik, gunakan jendela incognito untuk operator. Verifikasi menu yang diizinkan, dan GET langsung /admin/builder?section=users, seo, backup, maintenance harus 403 ketika operator login.
3. Nonaktifkan operator uji dan pastikan sesi lama tidak bisa masuk kembali. Jangan kirimkan password dalam log/chat.
4. `sudo bash audit.sh` menampilkan jumlah operator aktif/nonaktif, status SQLite, banner dan CSP. Audit HTTP bukan bukti eksekusi JS. Tidak ada perubahan pada konfigurasi Cloudflare/Nginx.

## Pengujian lokal (bukan VPS produksi)
`UI_FIXTURE_DIR=/tmp/ncitms34-ui python tests/test_integration.py` menggunakan database simulasi dan Nginx lokal, lalu `python tests/test_public_browser.py /tmp/ncitms34-ui` menguji HTML hasil Nginx dengan CSP sebagai meta dan gambar simulasi. Hasil tersimpan di tests/test-output.txt dan tests/public-browser-output.txt. Browser tidak mengakses VPS produksi. Uji pemulihan bencana penuh dan audit keamanan independen belum dilakukan.
