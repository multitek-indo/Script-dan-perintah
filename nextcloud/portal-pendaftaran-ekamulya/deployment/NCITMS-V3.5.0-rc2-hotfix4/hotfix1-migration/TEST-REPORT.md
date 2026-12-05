# Laporan pengujian lokal — kandidat migration RC2

- 4 unit test patch: penambahan anchor, penolakan anchor hilang, route exact dan penolakan proxy berbeda.
- 60 pemeriksaan runtime HTTP/Nginx: startup DB lama sebelum patch, baris admin/form/appearance/published/media/operator tidak berubah pada migrasi, nama lembaga dari profil existing, fitur Training Center, role, isolasi data, registrasi, sertifikat, backup/restore helper dan rollback kode. Log: `tests/legacy-runtime-output.txt`.
- Fixture app merupakan hasil patch V3.4 historis dengan domain contoh. Hash app fixture berbeda dari app produksi; hash modul Appearance dan Builder cocok dengan fingerprint user. Guard produksi diuji sebagai aturan statis, tidak menjalankan source produksi aktual.
- Sintaks Bash/Python dan validasi manifest diperiksa.

Tidak menguji layanan systemd dengan PID 1, installer live, penggantian file produksi, rollback service, restore live, HTTPS Cloudflare, atau integrasi Nextcloud aktual. Tidak semua uji browser historis V3.4 dijalankan ulang. Tidak ada audit keamanan independen. Status: release candidate.

Reproduksi pada lingkungan Linux uji dengan Python, Pillow, ReportLab, qrcode, DejaVu fonts dan Nginx:

```bash
python3 tests/test_patch.py
python3 tests/test_legacy_runtime.py
```

## Hotfix 1
Laporan 64 pemeriksaan di atas adalah hasil paket sebelumnya, bukan pengujian ulang pada VPS. Pengujian tambahan: `python3 tests/test_runtime_order.py` (simulasi lifecycle service dengan Nginx nyata, serta pemeriksaan urutan script); lihat `tests/runtime-order-output.txt`. Systemd produksi belum diuji.
