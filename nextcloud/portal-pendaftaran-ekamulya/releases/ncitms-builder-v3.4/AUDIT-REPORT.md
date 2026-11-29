# Audit V3.4
- 144 pemeriksaan HTTP/Nginx lokal lulus, mencakup alur lama, login pemilik, pembuatan operator, validasi password, pembatasan GET/POST, penolakan assign media SEO, publikasi selektif, reset, disable, re-enable, logout.
- 18 pemeriksaan Chromium lulus pada 1440px dan 390px, termasuk pengumuman tidak menutupi hero, hilangnya login di header, carousel masih berjalan, filter langsung, Enter tanpa lompat, reset.
- Pengujian browser memakai HTML hasil Nginx dengan CSP sebagai meta, gambar simulasi. Percobaan awal menggunakan wait_for_function ditolak CSP karena eval; pengujian diulang menggunakan locator tanpa melonggarkan CSP dan berhasil.
- Batasan: belum diuji VPS produksi, tidak ada pengujian restore bencana penuh, tidak ada audit keamanan independen, perubahan password operator melalui Super Admin saja, audit aksi legacy formulir/tema belum tersedia. Tidak mengklaim semua ancaman keamanan telah diuji.
