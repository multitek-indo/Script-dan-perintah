# Manual Book — NCITMS Production Migration RC2

## 1. Cakupan dan prasyarat

Migrasi dari legacy Builder 3.4, dengan modul Appearance dan Builder identik terhadap RC2. `app.py` produksi harus persis sama dengan fingerprint yang dicatat pada audit; file produksi itu sendiri tidak ada di paket. Struktur V3.4 lama dipertahankan. Tidak mendukung instalasi baru, dan tidak mengubah penanda universal `DEPLOYMENT_VERSION`.

Syarat: service `ncitms-hub.service` menggunakan `/usr/bin/python3 /opt/ncitms-hub/app.py` dengan user `ncitms-hub`; `ncitms-portal.service` menggunakan `/etc/ncitms-portal/nginx.conf`; port 8095 dan 8096; DB `/var/lib/ncitms-hub/hub.sqlite3`; source files biasa, bukan symlink; folder `manage`, module training dan marker `TRAINING_VERSION` belum ada; belum ada tabel training. Package checksum harus lulus. Pastikan maintenance dimatikan, layanan sehat, cukup ruang backup, jadwal downtime disetujui, serta salinan backup di server lain tersedia. Jangan jalankan pada RC1/RC2 universal.

## 2. Instalasi

```bash
sudo bash migrate.sh
```

Baca preflight, ketik `MIGRATE` untuk konfirmasi. Keluaran akhir menampilkan lokasi backup. Kedua layanan portal khusus mengalami downtime singkat. Tidak ada perubahan unit sync, Nextcloud, atau Cloudflare. Nginx ditambah exact route `/programs` dan `/verify-certificate`; `/admin/training` memakai route admin lama. Tidak ada instalasi ulang Nextcloud atau pengaturan ulang akun.

Versi tampak pada HTML sebagai Builder 3.4 dan deployment 3.5.0-rc2. Ini normal karena modul Builder dipertahankan. Marker `TRAINING_VERSION` menunjukkan kandidat migration. Jangan menjalankan `upgrade.sh` RC2 staging.

## 3. Pengujian penerimaan produksi

- Pastikan installer menampilkan `[PASS] Training Center aktif lokal.` dan periksa hasil HTTPS.
- Buka portal, uji formulir lama, media, slideshow, pengumuman, live search, kontak, link ke Nextcloud.
- Login Super Admin, masuk Training Center (`/admin/training`), buat program draft, tambah peserta uji tanpa data pribadi nyata, jalankan verifikasi, approval, completion, penerbitan sertifikat; periksa QR dan status pencabutan.
- Login operator dari Incognito; tanpa grant tidak dapat mengakses Training Center. Beri hak terbatas pada lembaga melalui menu Lembaga & akses, uji akses lintas lembaga ditolak. Operator lama tetap memiliki kebijakan Builder V3.4.
- Periksa sinkronisasi Forms–Tables lewat workflow lama. Timer aktif tidak membuktikan hasil sinkronisasi berhasil. Jangan mencampur data uji dengan data peserta nyata.

## 4. Menu dan pengoperasian

Training Center: Statistik menghitung peserta lokal; program draft/publik; peserta input manual dan impor CSV `external_id,name,email` maksimal 50 baris per batch. ID sumber stabil mencegah duplikasi. `pending` → `verified` → `approved` (nomor registrasi) → `completed` → sertifikat. Penolakan dari status pending/verified. Sertifikat PDF internal, QR memverifikasi nomor, program, lembaga dan status; nama/email tidak ditampilkan publik. Tidak ada tanda tangan digital tersertifikasi. AI Ollama opsional, default tidak aktif, tidak diberi akses data peserta atau shell. Multi-lembaga terbatas pada data Training Center; portal publik, branding dan integrasi lama tidak terisolasi per lembaga.

## 5. Maintenance

```bash
sudo /opt/ncitms-hub/manage/audit.sh
sudo /opt/ncitms-hub/manage/backup.sh
sudo /opt/ncitms-hub/manage/backup.sh list
sudo /opt/ncitms-hub/manage/update.sh check
```

Update Manager hanya cek commit dan staging sumber, tidak mengeksekusi kode remote. Gunakan `stage <SHA-40>` setelah review commit. Backup online mencakup database portal dan training dengan manifest/checksum. File backup privat, jangan unggah ke GitHub. Simpan salinan eksternal terenkripsi. Backup/monitoring timer lama tidak diaktifkan atau diubah otomatis; audit manual tersedia. Bukan backup seluruh Nextcloud atau sistem operasi.

Restore produksi memiliki dampak penggantian data dan pencabutan sesi. Uji restore terlebih dahulu di staging. Koordinasikan penghentian sync timer/service dan semua writer lain terlebih dahulu. Hanya restore backup portable yang memiliki tabel training lengkap, checksum valid, dan domain Nextcloud yang sama. Restore helper belum diuji dengan systemd produksi. Jangan gunakan restore untuk membatalkan upgrade biasa.

```bash
# hanya setelah validasi staging dan koordinasi downtime
sudo /opt/ncitms-hub/manage/restore.sh /path/PORTABLE-backup
```

## 6. Rollback

Jika audit lokal gagal saat migrasi, installer mencoba memulihkan app.py dan nginx.conf, melepas training module/manager yang ditambahkan dan menyalakan kembali service. Data SQLite tidak ditimpa; tabel training yang sudah terbentuk dapat tertinggal. Jika rollback otomatis gagal, lihat lokasi backup dan journal, jangan menghapus database.

Rollback manual memakai path backup asli yang tampil saat migrasi:

```bash
sudo bash rollback.sh /var/backups/ncitms-portal/MIGRATION-RC2-XXXXXX
```

Ketik `ROLLBACK`. Memeriksa checksum kode deployment dan backup, mengembalikan kode/config V3.4, menyimpan folder manage lama di backup. Data training tetap berada di database tetapi tidak terlihat di V3.4. Migrasi ulang setelah rollback berhenti bila tabel training sudah ada; diperlukan prosedur reaktivasi khusus. Tidak ada restore DB otomatis untuk menghindari kehilangan perubahan terbaru.

## 7. Troubleshooting

- `STOP: baseline berbeda`: source berbeda dari audit; jangan ubah hash, minta review.
- `STOP: path sudah ada`: kemungkinan manager/instalasi lain. Jangan hapus.
- Route tidak unik: audit Nginx lokal; patch tidak diterapkan.
- Nginx syntax error: berhenti sebelum perubahan jika preflight, atau rollback jika penerapan gagal.
- HTTPS belum terverifikasi: periksa Cloudflare, cache, access policy; jalankan audit lokal. Jangan mengubah tunnel sembarangan.
- Log: `journalctl -u ncitms-hub -n 80 --no-pager`, `journalctl -u ncitms-portal -n 80 --no-pager`. Redaksi data sensitif sebelum dibagikan.

## 8. Batas pengujian

Test suite memakai fixture V3.4 yang direkonstruksi dari patch historis dengan domain contoh dan DB simulasi yang sudah berisi konten. Tidak ada akses ke source live VPS selain fingerprint dan struktur yang dilaporkan. Sistem systemd, service stop/start, backup file production, restore aktual, HTTPS, Cloudflare dan sync Nextcloud nyata belum diuji. Jangan menyebut versi stabil hingga uji penerimaan selesai. Lihat TEST-REPORT.

## Hotfix 1 — runtime Nginx
Jika migrasi lama gagal karena `/run/ncitms-portal/nginx.pid` tidak ada, pulihkan service dengan `sudo systemctl start ncitms-hub.service` lalu `sudo systemctl start ncitms-portal.service`. Periksa HTTPS dan SQLite sebelum mencoba kembali. Jangan hapus database atau bypass guard. Paket ini memvalidasi Nginx sebelum stop, lalu menyerahkan startup/runtime directory kepada systemd; tidak melakukan `nginx -t` saat runtime dir sudah dihapus. Jika tabel training sudah ada, guard tetap menolak migrasi ulang.
