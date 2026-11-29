# NCITMS Builder V3.2.2 — Media Upload Fix

Upgrade khusus dari modul V3.2.1 asli. Tidak mengubah app.py, Nginx, database schema, akun, profil, tema, logo, Forms, Tables atau timer sinkronisasi.

## Perbaikan
- Foto JPEG/PNG/WebP statis <= 1 MiB, maksimum 4096 px per sisi dan 8 megapiksel, tetap divalidasi dengan Pillow. Metadata dibuang. Orientasi EXIF diperbaiki. Foto opaque disimpan sebagai RGB PNG; transparansi dipertahankan sebagai RGBA PNG. Jika hasil melebihi 2 MiB, resolusi diturunkan bertahap (1200, 1000, 850, 700, 550, 400 px pada sisi terpanjang) tanpa memperbesar gambar. Tidak mengubah format penyimpanan atau endpoint gambar lama.
- Pesan kesalahan upload pada halaman media. Journal mencatat tahap auth, origin, parse, csrf, endpoint, normalize, database, serta keberhasilan commit, tanpa mencatat data gambar, nama file atau token.
- Batas input, kuota media, autentikasi, Origin, CSRF, dan kontrol draft/publikasi tetap berlaku.

## Instalasi
Upload ZIP ke /home/office, ekstrak, jalankan `sudo bash install.sh` lalu `sudo bash audit.sh`. Installer memeriksa SHA256 modul V3.2.1, membuat snapshot SQLite dan backup modul, mengganti modul saja, restart Hub, dan menguji marker serta penolakan POST anonim. Bila gagal setelah perubahan, modul dipulihkan. Tidak menimpa database aktif. Simpan path backup yang dicetak.

## Pengujian VPS
Login ulang melalui HTTPS. Buka Media Library, beri nama, pilih JPEG/PNG/WebP <= 1 MiB, klik Upload dan pastikan kartu media muncul. Pilih penempatan banner dan klik Simpan & publikasikan seluruh draft. Audit: Media tersimpan >= 1, banners draft/publik True. Periksa tampilan portal. Jika gagal, buka F12 > Network > Preserve log, klik Upload dan lihat status POST /admin/builder-upload, termasuk pesan respons tanpa token, cookie atau data gambar. Jalankan audit.sh. Jika 413/500 dari Nginx atau Cloudflare sebelum request sampai ke backend, log Builder upload mungkin tidak muncul. Jangan mengubah proxy atau menghapus DB tanpa diagnosis.

## Rollback
`sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.2.2-XXXXXXXX` (gunakan path backup aktual). Database tetap aktif dan tidak ditimpa.

## Tests
`python3 tests/test_integration.py` pada lingkungan test terisolasi yang memiliki nginx dan Pillow, port lokal 8095/8096 bebas. Jangan jalankan pada VPS produksi yang menggunakan port tersebut. Fixture membuat DB sementara. 62 assertions lulus pada pengujian lokal HTTP/Nginx; lihat tests/test-output.txt. Browser Chrome aktual, Cloudflare produksi, installer systemd di VPS, dan JPEG pengguna belum diuji. Penyebab spesifik kegagalan upload pengguna belum terkonfirmasi.
