# Keamanan dan kebijakan repository

Gunakan repository **privat** untuk distribusi produksi. Edisi publik ini mengganti domain portal produksi dengan domain contoh dan tetap memerlukan review pemilik sebelum publikasi. Tidak ada lisensi redistribusi yang ditetapkan.

Dilarang commit database SQLite, backup, auth file, `.env`, token Cloudflare/Tailscale/Nextcloud, private key, cookie sesi, log mentah, password atau data peserta. Test fixture memakai kredensial simulasi, bukan akun produksi. Simpan rahasia di server dengan hak minimum. Jangan menaruh token GitHub dalam command, URL remote, README atau chat. `.gitignore` hanya pencegahan tambahan, bukan pemindai rahasia; review `git diff --cached`.

Pertahankan validasi autentikasi, CSRF, Origin, CSP, URL, batas upload, revision guard dan pembatasan akses GET/POST. Jangan membuka seluruh `/admin/` lewat Cloudflare Access tanpa mempertimbangkan asset/redirect publik yang memang harus dapat diakses. Jangan menonaktifkan keamanan global untuk memperbaiki upload.

Operator dipisahkan dari tabel admin/sesi native. Uji akses terlarang melalui backend, publikasi selektif, reset password dan pencabutan sesi. Belum ada audit keamanan independen atau 2FA baru. Laporkan kerentanan secara privat kepada pemilik repo; jangan memasukkan rahasia atau data peserta dalam issue publik. Jika rahasia terlanjur commit, cabut/rotasi segera; penghapusan file dari commit terbaru tidak menghapus riwayat.
