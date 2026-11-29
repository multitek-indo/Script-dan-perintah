# NCITMS Builder V3.2.1 — Publication & Media UX
Hotfix khusus instalasi V3.2 asli. Tidak mengubah Nginx, Nextcloud, akun, tabel atau schema SQLite. Installer memeriksa SHA-256 source lama, mengambil snapshot SQLite dan backup modul, lalu restart Hub dengan rollback bila health check gagal.

## Instalasi
Upload ZIP ke `/home/office`, ekstrak, `cd ncitms-builder-v3.2.1`, `sudo bash install.sh`, `sudo bash audit.sh`.

## Profil
Isi alamat dan telepon, lalu klik **Simpan & publikasikan seluruh draft** di bagian bawah form. Tombol atas hanya menerbitkan draft yang telah tersimpan. Tombol gabungan menerbitkan semua draft yang tertunda, bukan hanya profil; gunakan Simpan draft dan Pratinjau jika perlu memeriksa perubahan lainnya. Kontak tampil di bagian atas layanan dan footer. Nomor WhatsApp dapat ditulis 08..., +62..., atau 62...; nomor telepon tidak otomatis menjadi WhatsApp.

## Media
Upload PNG/JPEG/WebP statis <= 1 MiB, isi nama, klik Upload. Pilih penempatan di kartu gambar: banner, thumbnail formulir, favicon, atau gambar preview link. Klik Terapkan ke draft atau Simpan & publikasikan seluruh draft. Banner ditambahkan ke slideshow (maks 8), bukan mengganti banner lainnya. Favicon muncul di tab, OG image saat link dibagikan. Media tanpa penempatan tetap privat.

## Rollback
`sudo bash rollback.sh /var/backups/ncitms-portal/builder-v3.2.1-XXXXXXXX` (gunakan path yang dicetak installer). Database tidak ditimpa, termasuk perubahan admin setelah upgrade.

## Pengujian
55 assertion integrasi HTTP melalui Nginx lokal dengan database simulasi. `python3 tests/test_integration.py` pada mesin uji terpisah (port 8095/8096 harus kosong; perlu Nginx dan Pillow). Tidak menjalankan test suite di VPS produksi. Installer systemd dan browser produksi belum diuji. Penyebab aktual upload pengguna belum diketahui; audit menunjukkan jumlah media dan status draft tanpa menampilkan data kontak. Jika upload gagal, catat pesan halaman dan hasil audit.
