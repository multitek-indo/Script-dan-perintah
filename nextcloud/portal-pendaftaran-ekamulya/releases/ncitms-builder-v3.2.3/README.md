# NCITMS Builder V3.2.3 — Auto Slideshow

Hotfix khusus untuk source V3.2.2 asli. Mengubah modul `ncitms_builder.py` saja, bukan `app.py`, Nginx, Cloudflare, database schema, Forms, Tables, tema, logo, atau timer sinkronisasi.

## Fitur
- Autoplay aktif secara default (5 detik per slide, minimal 2 banner terpublikasi).
- Hero banner: pengaturan Aktif/Nonaktif serta pilihan 3, 5, 7, 10, 15 detik. Simpan draft dan publikasikan. Konfigurasi lama menggunakan default tanpa migrasi.
- Navigasi sebelumnya/berikutnya, nomor aktif, Jeda/Putar, geser manual. Autoplay berhenti sementara ketika pointer mouse berada di carousel, fokus keyboard berada di dalam carousel, atau tab tidak terlihat. Preferensi reduced motion mematikan autoplay awal. Tanpa JS navigasi angka masih tersedia.
- Poster utuh (object-fit: contain), mungkin terdapat ruang putih karena rasio gambar berbeda. Tidak mengubah file media.
- CSP mengizinkan hanya hash SHA-256 skrip carousel statis di halaman publik/preview dengan dua banner atau lebih. Tidak mengaktifkan unsafe-inline untuk script, tidak mengubah CSP dashboard.

## Instalasi
Upload ZIP ke `/home/office/`, ekstrak, masuk ke `ncitms-builder-v3.2.3`, jalankan `sudo bash install.sh` dan `sudo bash audit.sh`. Installer mengecek SHA256 V3.2.2, snapshot SQLite dan backup modul, restart Hub, memeriksa marker lokal serta POST anonim. Jika gagal, modul sebelumnya dipulihkan. Database aktif tidak ditimpa.

## Penggunaan
Publikasikan kedua gambar yang sudah dipilih pada Media Library. Pastikan audit menunjukkan `Jumlah banner ... publik: 2`. Buka Hero banner, atur slideshow otomatis dan durasi jika diinginkan, simpan & publikasikan seluruh draft (termasuk perubahan draft lain). Buka portal publik, hard refresh, arahkan pointer di luar banner, tunggu pergantian. Pada satu gambar tidak ada rotasi. Jika tidak bergerak, periksa pengaturan reduced motion, Jeda/Putar, jumlah banner, dan F12 Console untuk CSP error. Jangan menghapus CSP.

## Rollback
`sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.2.3-XXXXXXXX` (ganti dengan path aktual dari installer). Database aktif tidak ditimpa. Pengaturan autoplay baru diabaikan oleh renderer sebelumnya.

## Pengujian
- `python3 tests/test_integration.py`: 71 pemeriksaan HTTP/Nginx lokal lulus dengan DB sementara. Memerlukan nginx, Pillow dan port 8095/8096 kosong; jangan jalankan di VPS produksi.
- `python3 tests/test_carousel_browser.py`: 10 pemeriksaan Chromium fixture lulus. Menggunakan renderer/CSS/JS asli dan poster portrait simulasi; CSP hash via meta pada fixture, bukan header jaringan. Memerlukan Chromium, Playwright, Pillow. Navigasi browser ke portal lokal penuh diblokir kebijakan lingkungan. CSP header aktual diperiksa terpisah pada pengujian HTTP. VPS produksi, Cloudflare, dan seluruh layout portal belum diuji secara visual.
- Lihat `tests/test-output.txt` dan `tests/browser-output.txt`.
