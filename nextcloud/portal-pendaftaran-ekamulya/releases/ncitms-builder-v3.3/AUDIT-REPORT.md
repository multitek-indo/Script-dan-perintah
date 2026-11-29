# Audit UI NCITMS Builder V3.2.3 → V3.3

Basis: source ZIP V3.2.3 yang sebelumnya digunakan, screenshot admin pengguna, regression HTTP lokal, dan fixture HTML Chromium. Bukan inspeksi langsung VPS.

| Menu | Temuan V3.2.3 | Implementasi V3.3 |
|---|---|---|
| Dashboard lama | Tautan dan urutan numerik merupakan isian operasional | Dipertahankan; sidebar responsif. Tidak mengubah pengelolaan Forms, akun, logo, tema lama |
| Profil | Jenis input teks generik, WA tidak jelas | Input email/telepon/URL dan bantuan format |
| Hero | ID media dan tanda pipe manual | 8 slot visual, nama media, preview gambar tersimpan, caption, nomor urutan, lepas slide, autoplay |
| Warna/font/favicon | Kode HEX dan nama font teknis | Native color picker dengan mode tema/custom, label font, media dengan nama |
| Thumbnail & jadwal | ID pada opsi dan keterangan tanggal minim | Nama gambar, preview tersimpan, status jadwal dan bantuan tanggal kosong |
| Pengumuman | Pipe, timestamp, angka popup | Form judul/isi/tanggal/popup, tambah dan hapus slot |
| FAQ | Pipe dan satu baris | Form terpisah, jawaban multiline, tambah/hapus slot |
| Navigasi | Anchor harus diketahui | Pilihan tujuan internal atau URL HTTPS, tambah/hapus slot |
| Media | ID terlihat, penggunaan kurang spesifik | Nama dan preview lebih besar, status draft/publik, peran media, snapshot, konfirmasi hapus |
| SEO | Pilihan gambar disertai ID | Nama gambar dan preview tersimpan |
| Statistik | Referensi formulir terhapus memakai ID | Label yang mudah dipahami; metrik lama tetap |
| Backup & audit | ID snapshot, aksi teknis | Timestamp snapshot, label aksi bahasa Indonesia |
| Maintenance | Checkbox tanpa opsi eksplisit | Dropdown buka/tutup, batas cakupan portal dijelaskan |
| Publikasi | Draft/publik berpotensi tertukar | Status lebih jelas, tombol simpan dan terbitkan semua perubahan, bantuan preview |

## Pengujian aktual
- 94 assertion HTTP lokal/Nginx (`tests/test-output.txt`), meliputi seluruh regresi 71 sebelumnya dan editor visual, urutan slide, pemisahan draft, konfirmasi hapus, validasi URL/warna/tanggal, kompatibilitas profil/akun/logo/form lama.
- 20 assertion Chromium admin DOM (`tests/admin-browser-output.txt`), lebar 390 px seluruh 12 menu, desktop Hero, pengiriman FormData native termasuk slot kosong, input dan pilihan native. HTML diambil dari backend test. Browser menggunakan jaringan yang diblokir, bukan pengujian VPS atau navigasi login end-to-end.
- 10 assertion Chromium slideshow (`tests/browser-output.txt`), autoplay, navigasi, pause, loop, reduced motion dan poster utuh.
- Source Python dan sintaks Bash tervalidasi. SHA256 versi sebelumnya sesuai ZIP V3.2.3 asli.

## Batasan
Tidak ada drag-and-drop atau preview gambar yang belum disimpan. ID internal tetap dalam nilai form dan DB, tidak terlihat sebagai label UI. Request konfigurasi tetap dibatasi 16 KiB. Pengujian produksi, visual end-to-end, dan sinkronisasi aktual tetap perlu verifikasi di VPS. Installer/rollback berbasis systemd tidak dijalankan pada layanan produksi. Tidak ada migrasi skema atau penulisan ulang DB.
