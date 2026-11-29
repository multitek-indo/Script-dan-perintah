# Edisi publik — referensi pengembangan

**Baca [PUBLIC-RELEASE.md](PUBLIC-RELEASE.md) sebelum menggunakan kode.** Paket ini menggunakan domain contoh dan bukan installer siap pakai untuk VPS produksi.

# NCITMS Registration Hub

Portal pendaftaran LPK Eka Mulya dengan integrasi Nextcloud Forms dan Tables. Python HTTP server, SQLite, Nginx, Cloudflare Tunnel, dan sinkronisasi systemd.

**Baseline produksi terkonfirmasi:** V3.3.2 (29 November 2026). **Kandidat upgrade terbaru:** V3.4 (hasil tes lokal tersedia; penerimaan produksi belum tercatat pada saat dokumentasi disusun).

## Mulai dari sini

- [Manual book lengkap](MANUAL_BOOK.md): instalasi, penggunaan admin/operator, pemeliharaan, backup, troubleshooting dan pengembangan.
- [Panduan infrastruktur V3.0](MANUAL-INFRASTRUCTURE-V3.0.md): pembangunan awal, Forms/Tables, tunnel, integrasi sinkronisasi dan recovery.
- [Release V3.4](releases/ncitms-builder-v3.4/README.md): upgrade dari V3.3.2 asli, audit dan rollback.
- [Release V3.3.2](releases/ncitms-builder-v3.3.2/README.md): baseline slideshow stabil.
- [Riwayat versi](CHANGELOG.md) dan [keamanan](SECURITY.md).
- [Panduan pengembangan](DEVELOPMENT.md) dan [publikasi GitHub](GITHUB.md).

## Struktur

`releases/` berisi source release asli, installer, patch, rollback, dan bukti pengujian yang tersedia. `scripts/` dan `theme/` berasal dari paket panduan infrastruktur V3.0 tersanitasi. Versi historis tidak dimaksudkan untuk dijalankan ulang di server yang sudah lebih baru. Tidak ada database produksi, backup server atau kredensial yang sengaja disertakan.

## Upgrade dari V3.3.2 ke V3.4

Pada VPS yang benar, dari salinan repository yang sudah direview:

```bash
cd releases/ncitms-builder-v3.4
sudo bash install.sh && sudo bash audit.sh
```

Installer memeriksa checksum baseline asli. Jika versi berbeda, berhenti dan audit. Jangan mengganti checksum agar installer lolos. Uji fungsi publik dan hak akses operator melalui HTTPS sebelum menetapkan baseline produksi baru.

**Catatan:** repository ini menyimpan snapshot distribusi, bukan riwayat commit Git asli dari setiap putaran pengembangan. Source beberapa release berisi domain/host produksi; gunakan repository privat. Lisensi redistribusi belum ditentukan pemilik proyek.
