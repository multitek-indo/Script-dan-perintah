# Publikasi ke repository existing

Folder tujuan: `nextcloud/portal-pendaftaran-ekamulya/deployment/ncitms-production-migration-rc2-hotfix1/` di `multitek-indo/Script-dan-perintah` (main).

Jalankan `bash publish-github.sh` setelah ekstrak dan review source. Script hanya menyalin file yang terdaftar pada manifest paket, memvalidasi checksum, memerlukan working tree bersih, tidak force push, dan meminta konfirmasi PUBLISH. Ia tidak menyalin DB atau backup produksi. Gunakan identitas noreply akun GitHub. Periksa perubahan staged sebelum konfirmasi; untuk repository publik pastikan tidak ada kredensial atau data pribadi. Jika folder tujuan sudah ada, hentikan, jangan menimpa release. Jangan commit source hasil patch VPS, `portal.env`, atau folder backup.

## Hotfix 1 — runtime Nginx
Jika migrasi lama gagal karena `/run/ncitms-portal/nginx.pid` tidak ada, pulihkan service dengan `sudo systemctl start ncitms-hub.service` lalu `sudo systemctl start ncitms-portal.service`. Periksa HTTPS dan SQLite sebelum mencoba kembali. Jangan hapus database atau bypass guard. Paket ini memvalidasi Nginx sebelum stop, lalu menyerahkan startup/runtime directory kepada systemd; tidak melakukan `nginx -t` saat runtime dir sudah dihapus. Jika tabel training sudah ada, guard tetap menolak migrasi ulang.
