# NCITMS Builder V3.3.1 — Clean Auto Slideshow

Hotfix khusus V3.3 asli. Tidak mengubah skema database, Nginx, Cloudflare, Nextcloud atau sinkronisasi. Tema, logo, media, profil, urutan banner, pengaturan autoplay dan durasi dipertahankan.

## Instalasi
Upload `NCITMS-Builder-Clean-Slideshow-V3.3.1.zip` ke `/home/office/`.

```bash
cd /home/office && unzip -o NCITMS-Builder-Clean-Slideshow-V3.3.1.zip && cd ncitms-builder-v3.3.1 && sudo bash install.sh && sudo bash audit.sh
```

Installer memeriksa hash modul V3.3 asli, membuat snapshot SQLite konsisten dan backup modul, mengganti modul secara atomik, restart Hub, memeriksa release marker dan penolakan POST anonim. Jika pemeriksaan aktivasi gagal, installer mencoba rollback. Tidak menimpa DB aktif. Jika source berbeda, berhenti sebelum perubahan. `patch.py` hanya fixture untuk pengujian, jangan jalankan di VPS.

## Operasi
1. Buka `/admin/builder?section=hero`; pastikan minimal dua banner dipublikasikan dan autoplay Aktif. Durasi 3/5/7/10/15 detik tetap tersedia.
2. Buka portal dengan Ctrl+Shift+R. Slideshow tidak memiliki navigasi angka, panah, tombol jeda atau scrollbar horizontal. Hover/fokus tidak menjeda.
3. Klik/tap gambar aktif untuk membuka lightbox yang memuat gambar tersimpan tanpa crop; selama lightbox terbuka putaran berhenti. Tutup dengan × Tutup atau Escape, atau klik area gelap di luar dialog. Putaran kembali dimulai setelah satu interval penuh.
4. Jika autoplay dimatikan admin atau perangkat meminta reduced motion, semua banner tampil berurutan ke bawah. Tab yang tidak terlihat menjeda timer dan melanjutkan ketika aktif. Gambar tunggal juga dapat dibuka.
5. Jika JavaScript tidak tersedia, semua banner dapat dibuka melalui link gambar biasa. Gambar ukuran besar adalah file hasil optimasi yang tersimpan di Media Library, bukan file upload asli sebelum optimasi.

## Rollback
```bash
sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.3.1-XXXXXXXX
```
Ganti path dengan lokasi yang ditampilkan installer. Hanya modul dipulihkan; DB tidak ditimpa. Verifikasi portal sesudah rollback.

## Pengujian lokal
- HTTP/Nginx dengan SQLite simulasi: 94 pemeriksaan.
- Chromium public fixture: 20 pemeriksaan (HTML penuh aktual dari HTTP, CSP hash script yang sama, gambar fixture data URI; navigasi network diblokir sandbox).
- Chromium admin fixture: lihat `tests/admin-browser-output.txt`.
- Bash syntax dan Python compile. Tidak menguji systemd installer atau HTTPS produksi secara langsung.

Reproduksi (lingkungan test terisolasi, jangan pada VPS produksi, menggunakan port 8095/8096 yang harus kosong):
```bash
UI_FIXTURE_DIR=/tmp/ncitms331-ui python tests/test_integration.py
python tests/test_carousel_browser.py /tmp/ncitms331-ui
python tests/test_admin_browser.py /tmp/ncitms331-ui
```
Dependensi pengujian: Python, Pillow, BeautifulSoup, Nginx, Playwright, Chromium. Tidak menambah dependensi runtime.
