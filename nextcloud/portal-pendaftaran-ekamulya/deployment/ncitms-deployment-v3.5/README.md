# NCITMS V3.5.0-rc1 — Universal Deployment

Kandidat fresh install dari backend V3.0 dan fitur Portal Builder V3.4. Tidak perlu menjalankan patch V3.1–V3.4 satu per satu. Modul inti Builder V3.4 identik dengan arsip sebelumnya; perubahan ada pada bootstrap, konfigurasi, Nginx khusus, dan alat deployment. **Bukan upgrade in-place.** Jangan jalankan `install.sh` pada server NCITMS lama.

- Panduan: [MANUAL_BOOK.md](MANUAL_BOOK.md)
- Batas dan hasil uji: [TEST-REPORT.md](TEST-REPORT.md)
- Roadmap: [ROADMAP.md](ROADMAP.md)
- Riwayat: [CHANGELOG.md](CHANGELOG.md)
- Publikasi GitHub: [GITHUB.md](GITHUB.md)

## Quick start (VPS uji Ubuntu, systemd)

Prasyarat: Python 3.11+, Pillow, Nginx, curl, iproute2, util-linux, tzdata, useradd, port 8095/8096 bebas, domain portal dan Nextcloud HTTPS yang berbeda. Pastikan instalasi paket Nginx tidak mengganggu web server lain (paket distro dapat mengaktifkan Nginx default pada port 80). Gunakan VPS baru yang bersih.

```bash
sudo apt update
sudo apt install python3 python3-pil nginx curl iproute2 util-linux tzdata
sudo bash install.sh
sudo /opt/ncitms-hub/manage/audit.sh
```

Hub dan reverse proxy khusus hanya mendengarkan loopback. Siapkan terminasi HTTPS eksternal sebelum login: Cloudflare Tunnel yang telah tersedia atau reverse proxy TLS yang Anda kelola. **Jangan ekspos port 8096**. Secure cookies tidak dirancang untuk akses HTTP publik.

Sinkronisasi Forms–Tables belum universal: script lama memuat ID dan mapping tertentu. Jangan menjalankannya di VPS baru sebelum konfigurasi dan audit mapping. Portal dapat menampilkan link publik Forms tanpa sinkronisasi Tables.

## Status

20 pemeriksaan lokal fresh runtime dengan Python/Nginx dan backup/restore helper lulus. Tidak ada pengujian fresh install systemd, tunnel publik, rollback service, atau pemulihan penuh VPS. Tidak ada janji kompatibilitas dengan semua distro, Nextcloud atau penyedia VPS. RC1 untuk staging, bukan pengganti V3.3.2/V3.4 di produksi.
