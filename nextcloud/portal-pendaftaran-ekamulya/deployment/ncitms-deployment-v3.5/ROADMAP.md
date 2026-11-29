# Roadmap

| Bagian | Status RC1 |
|---|---|
| Fresh bootstrap + domain dinamis | Kode tersedia, runtime lokal lulus |
| Systemd dan preflight | Kode tersedia, perlu VPS uji |
| Backup SQLite + jadwal | Kode tersedia, timer belum teruji |
| Restore, export legacy, migrasi portal | Helper lulus, shell/service belum teruji |
| Cloudflare Tunnel / IP publik HTTPS | Panduan manual, bukan otomasi |
| Update Manager (pinned release, backup, rollback) | Belum |
| Universal sync Forms–Tables | Belum; membutuhkan mapping API |
| Uninstaller | Belum |
| Backup offsite dan retensi | Belum otomatis |
| GitHub Actions | Belum |
| 2FA/custom RBAC | Target V3.6 |

Prioritas berikut: (1) staging fresh install, (2) restore dan rollback end-to-end, (3) universal sync audit-first, (4) release/update manager dan CI. Jangan menambah patch ke arsip release historis.
