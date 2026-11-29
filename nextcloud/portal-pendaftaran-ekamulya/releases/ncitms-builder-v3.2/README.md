# NCITMS Hub V3.2 — Professional Portal Builder

Upgrade additif khusus portal pendaftaran LPK Eka Mulya (`registration.example.com`). Memakai Python HTTP server bawaan, SQLite, Pillow dan Nginx yang sudah terpasang; tidak memerlukan Docker, Flask, WordPress, database baru atau koneksi API tambahan. Berdasarkan paket NCITMS GitHub Guide V3.0, Appearance V3.1 dan hotfix V3.1.1 yang diberikan pengguna. Kompatibilitas produksi harus diverifikasi.

## Prasyarat

- Host portal menjalankan `/opt/ncitms-hub/app.py` melalui `ncitms-hub.service` sebagai `ncitms-hub` (Python `/usr/bin/python3`).
- Nginx khusus `/etc/ncitms-portal/nginx.conf`, service `ncitms-portal.service`, listener lokal 8095 dan backend 8096.
- Appearance V3.1 **dan** hotfix V3.1.1 telah dipasang (V3.1.2 kompatibel dengan bentuk konfigurasi yang diketahui, tetapi tidak diuji terpisah). Installer berhenti jika anchor/route berbeda.
- `python3-pil` dan data timezone Asia/Jakarta tersedia. Dari log instalasi pengguna Pillow telah terpasang; tidak perlu memasang ulang.
- Akses root untuk upgrade, ruang disk untuk snapshot DB. Jangan jalankan bersamaan dengan update lain.

## Instalasi

Upload ZIP ke VPS dengan WinSCP/SFTP, misalnya `/home/office`. Dari direktori tersebut:

```bash
unzip NCITMS-Professional-Portal-Builder-V3.2.zip
cd ncitms-builder-v3.2
sudo bash install.sh
```

Installer memeriksa source dan service, menguji kandidat Nginx, membuat snapshot SQLite menggunakan API backup, menyimpan source dan konfigurasi lama di `/var/backups/ncitms-portal/builder-v3.2-XXXXXXXX` (akses root), memasang modul, restart hanya Hub, mengirim HUP ke Nginx portal, dan mengecek endpoint lokal. Jika gagal setelah perubahan, installer mencoba rollback otomatis **tanpa menimpa database live**. Tabel builder yang telah dibuat dapat tetap ada (tidak dipakai V3.1).

Jika berhasil: `[PASS] NCITMS BUILDER V3.2 AKTIF LOKAL`. Ini bukan bukti browser publik. Catat path backup yang tercetak. Buka `https://registration.example.com/admin/`, login akun lama, pilih menu sidebar. Logout/login ulang dan refresh jika cache lama masih muncul. Periksa `https://registration.example.com/`.

## 18 modul dan cara menggunakannya

| Modul | Menu / cara pakai |
|---|---|
| Halaman utama | Desain responsif, hero, katalog, pencarian, panduan, FAQ, footer. Default builder langsung tampil setelah upgrade; isi branding lama berupa tema/logo tetap digunakan. |
| Sidebar admin | Dashboard lama tetap tersedia pada Kelola formulir & tema; menu builder terbagi berdasarkan fungsi. |
| Banner/slideshow | Upload gambar di Media library, salin ID. Hero banner: satu baris `ID_MEDIA \| Caption` per slide, maksimal 8. Carousel manual melalui tombol nomor atau geser; tidak auto-play. |
| Warna & font | Warna utama/aksen heksadesimal `#RRGGBB`, kosong untuk mengikuti tema lama. Empat font lokal; tidak mengambil font eksternal. Warna ini berlaku pada halaman publik/preview, bukan seluruh admin. Pilih kombinasi yang mudah dibaca. |
| Favicon | Upload gambar dan pilih di Warna, font & favicon. Browser menggunakan PNG; tab lama dapat menyimpan cache. |
| Thumbnail/kategori | Thumbnail & jadwal: pilih media/kategori per formulir lama. Kategori dan pencarian bekerja di halaman utama. |
| Pengumuman/popup | Satu baris `Judul \| Isi \| Mulai \| Selesai \| 1` (1 = popup, 0 = hanya banner). Waktu kosong diperbolehkan, format WIB `2026-12-01T08:00`. Popup berupa panel informasi mengambang yang bisa dilipat, bukan modal; hanya pengumuman popup aktif pertama. |
| Jadwal buka/tutup | Isi datetime-local WIB per form. Awal inklusif, akhir eksklusif. Form tidak aktif dari admin lama tetap tersembunyi. Portal memeriksa jadwal juga saat redirect. Link Nextcloud langsung tetap dapat dibuka jika Nextcloud mengizinkan. |
| Profil/footer | Nama, tagline, alamat, email, telepon, Instagram, jam, deskripsi dan teks footer. |
| WhatsApp | Nomor format `628123456789`, tanpa plus/spasi; kosong untuk menyembunyikan tombol. |
| FAQ/panduan | Panduan bebas teks, FAQ `Pertanyaan \| Jawaban` per baris. Maksimum 20 FAQ. |
| Menu navigasi | `Label \| URL` per baris, maksimal 10. Link HTTPS atau anchor `#formulir`, `#panduan`, `#faq`, `#kontak`, `/`. Kosong mengembalikan menu standar. |
| Media library | Upload PNG/JPEG/WebP statis, maksimum 1 MiB per input, 4096 px/8 MP. Normalisasi PNG maksimal 1200 px, tanpa metadata asli. Maksimum 100 gambar/64 MiB. Media berreferensi dalam draft/publikasi/snapshot tidak dapat dihapus. |
| Draft/preview/publish | Klik Simpan draft pada tiap bagian, buka Pratinjau draft, lalu Publikasikan. Preview server-rendered setelah simpan, bukan editor real-time per ketikan. Tema/logo dan CRUD form lama tetap langsung aktif; tidak termasuk transaksi draft. Revisi mencegah timpa draft dari tab admin lama. |
| SEO | Judul, deskripsi, canonical, Open Graph image/title/description/URL. Gambar harus sudah dipublikasikan. Preview WhatsApp bergantung pada crawler/cache pihak ketiga. |
| Analytics | Pageview dan redirect click agregat per hari/form (WIB), bukan pengunjung unik atau jumlah jawaban Forms. Bot, refresh dan health check ikut dihitung. Retensi sekitar 90 hari, pembersihan pada trafik. |
| Backup/restore/audit | Snapshot konfigurasi builder + referensi media, maksimal 20 snapshot terbaru; publish menyimpan konfigurasi publik sebelumnya otomatis. Restore ke draft lalu publish. Audit 1.000 aksi builder terakhir; tidak merekam operasi lama/aktivitas Nextcloud. Backup DB penuh saat instalasi tersimpan di server, bukan download via admin. |
| Maintenance/keamanan | Simpan mode maintenance ke draft, preview lalu publish; portal/redirect mengembalikan 503, admin tetap aktif. Session, CSRF, origin, batas upload, escaping HTML, validasi URL, revision guard. Tidak ada penambahan 2FA/role baru; perlindungan admin lama tetap dipakai. |

Untuk input berbentuk daftar: pemisah adalah karakter `|`, tanpa baris baru di dalam satu item. Jangan gunakan `|` di isi caption/jawaban/pengumuman. Gunakan satu item per baris. Jika mengunggah gambar, gunakan media ID yang ditampilkan atau dropdown di bagian lain. Untuk SEO dan favicon, pilih gambar terpisah dengan rasio yang sesuai (saran SEO 1200×630; favicon persegi).

## Data dan batas integrasi

- DB: `/var/lib/ncitms-hub/hub.sqlite3`. Tabel lama tidak di-drop atau ditimpa. Modul membuat `builder_state`, `builder_media`, `builder_backup`, `builder_audit`, `builder_stats`.
- `admins`, `forms`, `sessions`, `attempts`, `appearance_v31` digunakan sesuai struktur lama. Installer tidak menjalankan `app.py init`. Tema dan logo tidak di-reset.
- Nextcloud Forms/Tables, jawaban, script/timer sinkronisasi, dan Cloudflare Tunnel tidak diedit atau direstart. Pendaftaran tetap diarahkan ke URL Forms yang sudah terdaftar, divalidasi ulang oleh fungsi canonical lama. Builder bukan pengganti Nextcloud Forms.
- Semua asset/preview/redirect baru memakai prefix `/admin/builder...` agar cocok dengan reverse proxy lama. Asset terpublikasi dan redirect sengaja dapat diakses tanpa akun; draft asset dan preview membutuhkan sesi admin. Jika Cloudflare Access memproteksi seluruh `/admin/`, diperlukan kebijakan yang membolehkan asset/redirect publik secara spesifik, tanpa membuka endpoint admin. Jangan mengubah kebijakan tanpa audit.
- Nginx upload menggunakan exact route `/admin/builder-upload` dengan buffer 1100k, backend tetap membatasi file 1 MiB. Tidak membuka batas upload global. Header no-referrer yang eksplisit di config portal dinormalisasi ke same-origin. Header tambahan dari include/Cloudflare perlu diaudit terpisah.

## Uji penerimaan di VPS (manual)

1. Buka portal di desktop dan HP; pastikan daftar form lama, logo dan tema muncul, tidak ada scroll horizontal.
2. Login admin lama. Uji menu V3.1 dengan ganti tema dan upload logo yang valid; pastikan klik simpan tidak menghasilkan Origin/error 500.
3. Di Media library upload satu gambar. Pilih sebagai thumbnail, favicon, SEO image, dan banner. Simpan perubahan draft; tab publik masih menunjukkan versi lama.
4. Pratinjau draft sebagai admin; buka URL preview dari tab incognito untuk memastikan ditolak. Publikasikan dan refresh portal publik. Uji filter dan tombol form.
5. Pada satu form tes, atur jadwal di masa depan; setelah publish, pastikan tombol tutup dan endpoint redirect ditolak. Kembalikan jadwal semula. Jangan menguji jadwal tutup pada form aktif yang sedang digunakan peserta tanpa persetujuan.
6. Uji announcement, FAQ, profil, WhatsApp, navigasi, favicon, SEO. Verifikasi statistik dan snapshot/audit.
7. Uji maintenance **pada waktu aman**; matikan lagi setelah pengujian. Uji restore konfigurasi dari snapshot tanpa menimpa data lama.
8. Jalankan `sudo bash audit.sh`. Pastikan Hub, Portal dan sinkronisasi yang sebelumnya aktif masih aktif. Uji Nextcloud Forms dan Tables dari alur kerja nyata bila ada izin.

## Troubleshooting

```bash
sudo bash audit.sh
sudo journalctl -u ncitms-hub.service -n 80 --no-pager
sudo journalctl -u ncitms-portal.service -n 80 --no-pager
sudo /usr/sbin/nginx -T -c /etc/ncitms-portal/nginx.conf 2>&1 | grep -E '^[[:space:]]*(error_log|access_log|add_header Referrer-Policy)'
```

- **Origin tidak diizinkan:** akses URL HTTPS publik, logout/login, hard refresh. Periksa Origin, Sec-Fetch-Site, meta referrer dan response headers. Jangan menonaktifkan CSRF atau membolehkan semua origin.
- **Upload 500/413:** cek size dan format gambar, status service, log Nginx aktual (lokasi dapat berbeda), Pillow pada `/usr/bin/python3`, storage dan route exact. Jangan `chmod 777` direktori sistem.
- **Draft berubah:** muat ulang menu dan edit ulang; jangan membuka beberapa tab admin untuk konfigurasi bersamaan.
- **Link form tidak terbuka:** periksa status aktif, jadwal, maintenance dan canonical URL; uji Nextcloud langsung.
- **Gambar hilang:** cek bahwa media dipilih dan draft sudah publish; cek HTTP status asset publik, kebijakan Cloudflare dan CSP. Jika draft preview, gunakan sesi admin aktif.
- **Header duplikat:** audit konfigurasi Nginx/Cloudflare. Dua header same-origin tidak saling bertentangan, tetapi header no-referrer lama perlu diperiksa.
- Sebelum membagikan output log, samarkan token sesi, link formulir rahasia, data pendaftar dan kredensial. `audit.sh` hanya menampilkan kategori error backend, bukan body request.

## Rollback ke V3.1

Gunakan path backup dari installer (ganti contoh berikut):

```bash
sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.2-XXXXXXXX
```

Rollback mengembalikan `app.py` dan Nginx sebelum upgrade, menyimpan source V3.2 saat ini, restart Hub dan HUP Nginx. Tabel builder dan data lama dipertahankan. Tidak merestore snapshot DB lama di atas DB aktif: tindakan tersebut dapat menghapus perubahan setelah backup. Untuk pemulihan bencana penuh, lakukan saat service berhenti setelah menyalin DB live saat ini, validasi backup, ownership/mode dan koordinasi waktu pemulihan. Snapshot mengandung data sensitif (hash akun, sesi, link); jangan unggah backup atau file konfigurasi produksi ke GitHub.

## Pengujian lokal / GitHub

Kode test memuat fixture source V3.0/V3.1 dan hotfix yang disanitasi: domain contoh Nextcloud dan akun tes sintetis. Tidak berisi data VPS produksi. Jalankan hanya pada mesin pengembangan dengan port 8095/8096 kosong dan Nginx/Python/Pillow terpasang, **bukan pada VPS portal aktif**:

```bash
python3 -m py_compile ncitms_builder.py patch.py
bash -n install.sh rollback.sh audit.sh
python3 tests/test_integration.py
# Opsional jika Playwright + Chromium tersedia dan akses localhost diizinkan:
RUN_BROWSER=1 python3 tests/test_integration.py
```

Hasil aktual: lihat `TEST-REPORT.md` dan `tests/test-output.txt`. Nginx lokal dan HTTP integration test lulus; uji browser diblokir oleh environment, sehingga layout desktop/HP belum terverifikasi visual. Installer dan rollback berbasis systemd belum dijalankan pada VPS produksi. Tidak ada klaim security audit independen.
