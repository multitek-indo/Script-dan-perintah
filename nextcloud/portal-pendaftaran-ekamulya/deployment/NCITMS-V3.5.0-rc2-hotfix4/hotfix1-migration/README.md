# NCITMS — Migration Edition V3.5.0 RC2

Kandidat migrasi aditif untuk instalasi legacy Builder V3.4 dengan tiga SHA-256 persis sesuai baseline audit. Bukan fresh installer, bukan pengganti universal RC2, dan belum dinyatakan stabil produksi. Domain diambil dari app legacy; nama lembaga diambil dari profil published. Tidak mengirim isi database atau konfigurasi live ke GitHub.

## Cara penggunaan

Ekstrak ZIP ke direktori kerja privat. Pastikan dependensi `python3`, Pillow, ReportLab, qrcode, DejaVu fonts, nginx, curl, util-linux telah tersedia. Baca manual. Pastikan ada jadwal maintenance dan backup di luar VPS.

```bash
sudo bash migrate.sh --check  # opsional, persiapan/check saja
sudo bash migrate.sh          # konfirmasi MIGRATE untuk menerapkan
```

Installer memeriksa manifest paket, tiga hash source, struktur app, SQLite, konflik path, service, route dan sintaks Nginx; membuat snapshot database serta salinan app/config sebelum perubahan. Hub dan Nginx portal khusus dihentikan sementara. Builder/Appearance asli tidak diganti. Cloudflare, Nextcloud dan sync unit tidak diubah. Dua route exact ditambahkan; `/admin/` sudah menangani training. Audit lokal wajib lulus; kegagalan yang tertangkap memicu rollback kode/config, bukan rollback database otomatis.

Jika preflight STOP, jangan menghapus folder atau memodifikasi hash/guard. Kirim output STOP. Jika `manage` sudah ada, perlu review kompatibilitas, bukan overwrite.

Baca [MANUAL_BOOK.md](MANUAL_BOOK.md), [TEST-REPORT.md](TEST-REPORT.md), [GITHUB.md](GITHUB.md) dan [CHANGELOG.md](CHANGELOG.md).

## Hotfix 1 — runtime Nginx
Jika migrasi lama gagal karena `/run/ncitms-portal/nginx.pid` tidak ada, pulihkan service dengan `sudo systemctl start ncitms-hub.service` lalu `sudo systemctl start ncitms-portal.service`. Periksa HTTPS dan SQLite sebelum mencoba kembali. Jangan hapus database atau bypass guard. Paket ini memvalidasi Nginx sebelum stop, lalu menyerahkan startup/runtime directory kepada systemd; tidak melakukan `nginx -t` saat runtime dir sudah dihapus. Jika tabel training sudah ada, guard tetap menolak migrasi ulang.
