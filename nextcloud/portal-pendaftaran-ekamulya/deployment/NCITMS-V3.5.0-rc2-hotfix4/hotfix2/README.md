# NCITMS — V3.5.0 RC2 Hotfix 2 (Submission Statistics)

Patch tambahan untuk Builder V3.4 dengan SHA-256 `39553c16cc9efcc2219acdc218bbc68057db796e7204d4dba307c79a64e4f834` sebagaimana tercantum dalam paket RC2 Hotfix 1. Tidak menjalankan ulang migrate.sh. Kandidat diuji lokal, belum disertifikasi di VPS produksi.

## Perubahan
- Statistik menampilkan jumlah kumulatif respons yang masih tersimpan pada Nextcloud Forms, termasuk respons lama dan dari link langsung. Tidak menghitung pageview, klik, draft, atau pengiriman gagal. Dua respons dari orang yang sama dihitung dua kali. Respons yang dihapus dari Nextcloud tidak lagi dihitung.
- Tidak mengubah database portal, tabel training, atau data Nextcloud. Historis builder_stats tidak dihapus, hanya tidak digunakan lagi. Pengumpulan klik/pageview dihentikan. Tabel tanggal harian diganti dengan jumlah per formulir dan waktu sinkronisasi WIB karena API metadata tidak memberikan rincian tanggal; tidak mengunduh jawaban peserta.
- GET OCS Forms API v3: `/ocs/v2.php/apps/forms/api/v3/forms/{formId}`. Memerlukan izin results, informasi share publik untuk verifikasi token, dan submissionCount. Bila API tidak kompatibel, mapping salah, izin ditolak, atau data basi, tampil tanda —, bukan nol. Total tidak ditampilkan jika ada formulir yang belum terverifikasi. Link ganda ke form Nextcloud sama dihitung sekali dalam total.
- Timer sekitar 60 detik, snapshot agregat lokal. Tidak ada permintaan API dari request browser. Snapshot lebih dari 180 detik ditolak. Hanya ID, fingerprint URL, jumlah, dan waktu disimpan di snapshot; kredensial di konfigurasi root-only. Tidak ada jawaban, nama, atau kontak peserta yang disalin.

## Instalasi pada VPS yang sudah menjalankan portal
1. Buat backup rutin di luar VPS dan siapkan waktu maintenance singkat; patch hanya restart ncitms-hub, tidak restart Nextcloud/Nginx. Ekstrak ZIP ke folder privat yang dipercaya; review kode sebelum sudo.
2. Jalankan:
   ```bash
   sudo bash install.sh --check
   sudo bash install.sh
   ```
   Ketik PATCH jika siap. Catat path backup `/var/backups/ncitms-stats-...` yang tercetak. Jika STOP karena hash berbeda/path sudah ada, jangan bypass guard atau hapus folder; lakukan audit versi live.
3. Masuk ke Nextcloud sebagai pemilik formulir (atau akun khusus dengan izin results dan akses informasi share). Buat App password dari pengaturan pribadi > Security > Devices & sessions (nama menu tergantung versi). Jangan kirim password ke ChatGPT atau menaruhnya dalam command line. Untuk tiap formulir, buka halaman pengelolaan/respons Nextcloud dan identifikasi ID numerik internal form, bukan ID portal dan bukan token tautan publik. Jika UI tidak menampilkan ID numerik, lihat request GET Forms API melalui Network DevTools saat membuka halaman hasil. ID juga tersedia pada daftar form milik akun melalui GET `/ocs/v2.php/apps/forms/api/v3/forms`.
4. Di terminal VPS, jalankan konfigurasi interaktif (app password tidak ditampilkan saat diketik):
   ```bash
   sudo python3 /opt/ncitms-submission-stats/sync_stats.py configure
   ```
   Masukkan username, app password, kemudian ID numerik Nextcloud masing-masing formulir yang ditampilkan. API memverifikasi kecocokan link publik serta izin results. Jika salah, konfigurasi lama tidak diganti. Form kosong/lewat akan ditandai belum terverifikasi; petakan semua untuk total lengkap. Ulangi konfigurasi saat menambah/mengganti form atau merotasi app password. Jika share tidak terlihat untuk akun khusus, gunakan akun pemilik dengan app password terpisah. App password memiliki hak akun tersebut, bukan token khusus baca-saja; batasi akun sesuai kebutuhan dan cabut token saat tidak digunakan.
5. Aktifkan sinkronisasi:
   ```bash
   sudo systemctl start ncitms-submission-stats.service
   sudo systemctl enable --now ncitms-submission-stats.timer
   sudo systemctl list-timers ncitms-submission-stats.timer
   ```
   Jika service gagal, periksa `sudo journalctl -u ncitms-submission-stats.service -n 30 --no-pager`. Jangan cetak config.json ke log atau chat. Service mengirim GET saja melalui TLS tervalidasi, tanpa mengikuti redirect. Jika API v3 atau skema berbeda, diperlukan adaptasi setelah melihat versi Forms aktual.
6. Buka Portal Builder > Statistik. Bandingkan dengan Responses masing-masing form. Buka link 5 kali, isi tanpa kirim, cek angka tidak berubah; kirim satu respons uji, tunggu siklus sinkronisasi atau jalankan `sudo systemctl start ncitms-submission-stats.service`, refresh; harus +1. Hapus respons uji di Nextcloud bila diizinkan, sinkronisasi ulang; harus kembali ke nilai semula. Uji dengan login operator dan admin.

## Rollback kode
Jika perlu pulihkan Builder lama, hentikan timer dan worker:
```bash
sudo systemctl disable --now ncitms-submission-stats.timer
sudo systemctl stop ncitms-submission-stats.service
```
Ganti PATH_BACKUP dengan direktori backup persis yang dilaporkan installer:
```bash
sudo install -o root -g root -m 0644 PATH_BACKUP/ncitms_builder.py /opt/ncitms-hub/ncitms_builder.py.restore
sudo mv /opt/ncitms-hub/ncitms_builder.py.restore /opt/ncitms-hub/ncitms_builder.py
sudo systemctl restart ncitms-hub.service
sudo systemctl status ncitms-hub.service --no-pager
```
Kode lama kembali menghitung klik/pageview; database dan respons tetap utuh. File tambahan sengaja tidak dihapus oleh rollback. Jika ingin membuang integrasi, cabut app password dan audit path tambahan sebelum penghapusan atau pemasangan ulang.

## Pengujian
- TEST-REPORT.txt: 14 pengujian unit (API dimock; bukan server Nextcloud nyata).
- RUNTIME-REPORT.txt: 63 pemeriksaan HTTP/Nginx lokal berdasarkan fixture migrasi asli, termasuk redirect, statistik tidak bertambah, akses admin dan training/rollback. Tidak menguji service systemd pada VPS atau API Nextcloud produksi.
- Reproduksi unit: `python3 test_stats.py /path/to/original/tests/fixtures/ncitms_builder.py`.
- Referensi resmi: https://github.com/nextcloud/forms/blob/main/docs/API_v3.md dan https://github.com/nextcloud/forms/blob/main/docs/DataStructure.md.
