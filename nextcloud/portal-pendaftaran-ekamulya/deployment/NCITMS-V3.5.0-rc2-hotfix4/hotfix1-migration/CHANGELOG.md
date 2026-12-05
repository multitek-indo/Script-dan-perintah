# Changelog

## 3.5.0-rc2-production-candidate

- Menambahkan migrator khusus V3.4 lama dengan guard hash tiga file.
- Mempertahankan source Appearance dan Builder, domain lama, unit systemd dan sinkronisasi.
- Patch aditif app dan dua route Nginx; nama lembaga dari published profile.
- Snapshot database, checksum, rollback kode/config; database tidak di-reset.
- CLI maintenance disesuaikan dengan metadata legacy; timer tidak diubah.
- Uji runtime legacy dengan data sebelumnya dan rollback kode.
- Kandidat, belum uji VPS produksi.

## RC2 Migration Hotfix 1
- Hapus nginx -t setelah stop portal pada migrasi serta rollback otomatis/manual. Preflight tetap memvalidasi konfigurasi; systemd menangani RuntimeDirectory saat start.
- Hilangkan trailing whitespace pada migrate.sh, tanpa mengubah fixture/hash baseline.
