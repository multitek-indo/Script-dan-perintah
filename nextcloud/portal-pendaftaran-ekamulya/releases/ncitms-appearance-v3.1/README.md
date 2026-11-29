# NCITMS Registration Hub — Appearance & Branding V3.1

Upgrade in-place untuk portal LPK Eka Mulya (`https://registration.example.com`). Acuan: `NCITMS-GitHub-Guide(1).zip` (Hub V3.0 / recovery V3.0.1). Source yang disertakan di panduan adalah contoh tersanitasi, bukan salinan live; installer memodifikasi source live dengan anchor yang diperiksa, bukan mengganti domain atau token.

## Fitur
- Panel **Tampilan & Branding** di dashboard admin, enam kartu pilihan tema dengan swatch warna.
- Tema Emerald Gold (default), Royal Navy, Modern Ocean, Burgundy Prestige, Minimalist Slate, Forest Nature.
- Simpan dan reset tema; tautan pratinjau membuka portal publik dengan tema yang sudah disimpan.
- Upload PNG/JPEG/WebP statis maksimal 1 MiB (dimensi maksimum 4096 px dan 8 megapiksel), normalisasi PNG sampai 512 px, menjaga aspek rasio dan transparansi. Metadata sumber tidak disalin. Logo aktif ditampilkan di header dan panel admin; hapus logo untuk kembali ke monogram EM.
- Penyimpanan SQLite pada tabel tambahan `appearance_v31`. Tidak mengubah tabel admins/forms/sessions/attempts, kecuali operasi admin asli tetap berjalan normal. Logo bersifat publik karena merupakan identitas portal; jangan unggah dokumen pribadi.
- Auth admin, CSRF, origin check, whitelist tema, validasi gambar server-side, CSP mengizinkan gambar same-origin saja. Tidak menerima SVG atau gambar animasi. Tidak memakai CDN, JavaScript tambahan, atau font eksternal.
- CSS responsif, tanpa perubahan tema global Nextcloud, Nextcloud Forms, Tables, timer sync, Cloudflare Tunnel maupun port Apache.

## Instalasi di VPS
Unduh ZIP upgrade lalu kirim ke VPS via SCP/SFTP (melalui Tailscale jika akses SSH hanya internal). Ekstrak di direktori privat:

```bash
unzip NCITMS-Appearance-V3.1.zip
cd ncitms-appearance-v3.1
sudo bash install.sh
```

Jika installer berhenti karena Pillow belum tersedia:

```bash
sudo apt-get update
sudo apt-get install --no-install-recommends python3-pil
sudo bash install.sh
```

Installer memerlukan Python sistem `/usr/bin/python3`, akun `ncitms-hub`, service `ncitms-hub.service` dan `ncitms-portal.service` aktif, app `/opt/ncitms-hub/app.py`, konfigurasi `/etc/ncitms-portal/nginx.conf`, dan database `/var/lib/ncitms-hub/hub.sqlite3`. Port lokal 8095/8096 harus sesuai panduan. Installer berhenti jika struktur tidak cocok. Jangan menimpa app live dengan source dari panduan.

Sebelum perubahan, installer memeriksa service/HTTP/source, membuat backup aplikasi, konfigurasi Nginx dan snapshot konsisten SQLite di `/var/backups/ncitms-portal/appearance-v3.1-*`. Hanya endpoint exact `/admin/appearance` diberi batas body 1100k; kode server membatasi file 1 MiB. Instalasi me-restart Hub dan reload Nginx khusus portal; mungkin ada interupsi singkat pada akses katalog. Installer memeriksa marker portal dan admin serta penolakan POST tanpa login. Jika penerapan gagal, installer mencoba rollback aplikasi dan konfigurasi lama, tidak menimpa database. Jangan lakukan perubahan aplikasi bersamaan.

## Uji setelah instalasi
1. Buka `https://registration.example.com/admin/` dan login menggunakan akun lama.
2. Pilih menu **Tampilan & Branding**. Pilih tema, klik Simpan tema, lalu klik Pratinjau portal. Warna dashboard dan portal berubah.
3. Upload logo PNG transparan. Logo muncul di header dan preview. Coba reload halaman dan buka portal di HP.
4. Uji form katalog lama: klik tautan, pastikan form asli bisa diakses. Cek status sync dengan `systemctl is-active ncitms-sync.timer`.
5. Coba reset tema dan hapus logo jika diperlukan; pilih kembali desain yang diinginkan. Tema tidak mengubah halaman internal Nextcloud Forms (CSS pada domain lain).
6. Jika Cloudflare memiliki custom cache rules, pastikan halaman portal, admin dan logo tidak dicache secara paksa; backend mengirim `no-store`.

## Troubleshooting
```bash
sudo systemctl status ncitms-hub.service ncitms-portal.service --no-pager
sudo journalctl -u ncitms-hub.service -n 80 --no-pager
sudo /usr/sbin/nginx -t -c /etc/ncitms-portal/nginx.conf
curl -fsS http://127.0.0.1:8095/ | grep -o 'NCITMS-APPEARANCE-3.1'
```

- STOP source berbeda: jangan paksa patch. Kirim output error dan hasil audit, tanpa database, cookie, token, kata sandi, atau secret.
- 413: cek ukuran file dan batas upload Nginx khusus, jangan menaikkan limit global.
- Logo tidak berubah: periksa hasil upload, gunakan PNG statis, refresh halaman, cek respons `/admin/brand-logo` setelah logo ada.
- Tema tidak mengubah Forms: memang terpisah; pengaturan ini hanya Hub.

## Rollback manual
Gunakan path backup yang dicetak saat instalasi, bukan contoh berikut secara literal:

```bash
sudo bash rollback.sh /var/backups/ncitms-portal/appearance-v3.1-XXXXXXXX
```

Rollback hanya mengembalikan app.py dan nginx.conf, menghapus modul upgrade, restart Hub/reload proxy. Tabel branding tambahan tetap tersimpan untuk mempertahankan data; tidak memulihkan snapshot database lama karena akan berisiko kehilangan perubahan katalog setelah upgrade. Backup mengandung hash password dan data sesi, simpan secara privat, jangan unggah ke GitHub.

## Status pengujian
Lihat TEST-REPORT.md. Pengujian lokal memakai source Python tersanitasi dari ZIP yang diberikan dan database sintetis. Tidak ada akses VPS produksi, tidak ada deployment nyata, dan tampilan browser/HP produksi belum diverifikasi. Installer melakukan pemeriksaan tambahan pada VPS sebelum dan sesudah perubahan.
