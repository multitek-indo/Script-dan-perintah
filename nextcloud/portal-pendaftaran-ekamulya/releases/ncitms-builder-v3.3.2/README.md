# NCITMS Builder V3.3.2 — Stable Hero & Slideshow

Hotfix khusus modul asli V3.3.1. Tidak mengubah konfigurasi database, Nginx, Cloudflare, Nextcloud maupun sinkronisasi. Installer membuat backup modul dan snapshot SQLite, lalu mengganti modul secara atomik dan restart Hub. Seluruh konfigurasi lama dipertahankan.

## Instalasi VPS
Upload `NCITMS-Builder-Stable-Slideshow-V3.3.2.zip` ke `/home/office/`, lalu:

```bash
cd /home/office && unzip -o NCITMS-Builder-Stable-Slideshow-V3.3.2.zip && cd ncitms-builder-v3.3.2 && sudo bash install.sh && sudo bash audit.sh
```

Installer berhenti jika hash modul V3.3.1 tidak cocok. Jika aktivasi gagal, installer mencoba rollback modul. Jangan gunakan `patch.py` pada VPS, file ini hanya untuk fixture pengujian.

## Operasi
- Hero desktop dibatasi maksimum 1600px, dua kolom seimbang, poster maksimum 590px lebar dan 480px tinggi. HP menggunakan satu kolom. Semua poster menempati sel grid sama; tidak ada tumpukan vertikal, scrollbar, tombol navigasi atau jeda.
- Autoplay sesuai durasi admin (3/5/7/10/15 detik). Pergantian tanpa efek gerak untuk semua perangkat, termasuk reduced motion. Jika admin mematikan autoplay, hanya poster pertama ditampilkan. Klik poster membuka lightbox; tutup dengan tombol ×, Escape, atau klik area gelap untuk melanjutkan. Tab tersembunyi menjeda timer JS.
- Jika skrip diblokir, CSS tetap mengganti poster secara diskret. Link gambar fallback membuka file gambar di halaman browser; kembali dengan Back. Fokus keyboard/klik dapat menjeda CSS fallback sampai fokus dilepas. Lightbox dan timer jeda normal membutuhkan JavaScript yang diizinkan. Poster yang dibuka adalah media hasil optimasi yang tersimpan, bukan file asli sebelum optimasi.
- CSP tetap memakai hash script spesifik; `data-cfasync="false"` menghindari transformasi Rocket Loader terhadap skrip. Audit memeriksa hash dari respons lokal dan publik tanpa menampilkan data kontak atau media ID. Tidak mengubah CSP Nginx/Cloudflare secara global.

## Rollback
```bash
sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.3.2-XXXXXXXX
```
Gunakan direktori backup aktual dari installer; DB aktif tidak ditimpa.

## Pengujian
96 pemeriksaan HTTP/Nginx lokal; 41 pemeriksaan slideshow Chromium yang selesai (18 desktop/HP pada run yang terhenti karena batas waktu alat; 9 reduced motion, 5 fallback desktop, 5 fallback HP, 4 static pada run terpisah); 20 pemeriksaan UI admin. Browser memakai HTML penuh hasil HTTP lokal dengan CSP asli (ditambah data: untuk gambar fixture), bukan akses langsung HTTPS produksi. Installer systemd dan VPS produksi belum dijalankan dari lingkungan pengujian. Tidak ada dependensi runtime baru.

```bash
UI_FIXTURE_DIR=/tmp/ncitms332-ui python tests/test_integration.py
for mode in desktop mobile reduced fallback-desktop fallback-mobile static; do
  python tests/test_carousel_browser.py /tmp/ncitms332-ui "$mode" || break
done
python tests/test_admin_browser.py /tmp/ncitms332-ui
```
Hanya jalankan tes ini di lingkungan terisolasi dengan port 8095/8096 kosong. Dependensi tes: Python, Pillow, BeautifulSoup, Nginx, Playwright, Chromium.
