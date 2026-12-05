# NCITMS V3.5.0-rc2-hotfix4 — cumulative migration candidate

Distribusi kumulatif untuk **Nextcloud Snap + NCITMS Builder V3.4** dengan baseline hash yang cocok. Bukan instalasi dari VPS kosong, bukan release stable. Tidak berisi database, kredensial, data peserta atau konfigurasi runtime produksi. Paket sumber Hotfix 1–4 dipertahankan sesuai manifest masing-masing.

## Persiapan VPS lain

1. Siapkan Nextcloud Snap dan NCITMS Builder V3.4 sesuai dokumentasi repository `nextcloud/portal-pendaftaran-ekamulya`. Siapkan domain, HTTPS, service, dan dependensi sebagaimana panduan baseline; gunakan domain dan akun VPS baru, bukan konfigurasi produksi lama. Versi Snap/Forms yang terbukti pada VPS asal: 35.0.3 / Forms 5.4.4 (versi Forms sesuai dokumentasi referensi). Skema MySQL Forms dan hash Builder harus cocok. Jangan bypass guard hash.
2. Buat minimal satu formulir Nextcloud dengan link berbagi publik dan cocokkan label portal dengan judul formulir tujuan. Simpan backup di luar VPS. Baca `hotfix1-migration/MANUAL_BOOK.md` dan README masing-masing hotfix.
3. Ekstrak paket di direktori privat root; jalankan `sha256sum -c RELEASE-SHA256SUMS`, lalu `sudo bash install.sh`. Wrapper menjalankan preflight dan installer asli secara berurutan, dengan konfirmasi tiap tahap. Tidak menjalankan konfigurasi API Hotfix 2; Hotfix 3 menggantikannya dengan pembacaan lokal. Jika berhenti, jangan mengulang dari awal: periksa status dan lanjutkan hanya tahap yang belum terpasang dengan panduan masing-masing. Backup/rollback per tahap, bukan rollback atomik lintas tahap.
4. Periksa `systemctl status ncitms-submission-stats.timer --no-pager` dan `journalctl -u ncitms-submission-stats.service -n 30 --no-pager`. Uji buka portal, refresh, klik, submit uji, hapus respons uji, dan Training Center. `inactive (dead)` setelah worker oneshot sukses normal.

## Sistem yang sudah menggunakan Hotfix 4

Tidak perlu memasang paket ini ulang. Jika versi lebih lama, gunakan hanya installer tahap tersisa setelah pemeriksaan kompatibilitas. Jangan timpa kode yang telah dimodifikasi.

## Batasan yang diketahui

- Pageview bukan pengunjung unik. Kunjungan saat penghitung nonaktif tidak dipulihkan.
- Total respons adalah respons yang masih tersimpan, bukan peserta unik. Hapus respons akan mengurangi total. Klik/draft tidak dihitung.
- Token share publik mencocokkan target, bukan judul. Label portal harus diperiksa manual. Pada VPS asal masih ditemukan dua label yang tidak sesuai dengan formulir tujuan; tidak ada pengubahan tautan otomatis. Jangan menganggap status "Terverifikasi" sebagai validasi kesesuaian judul.
- Worker lokal memerlukan akses root pada host Snap; query transaksi read-only tidak sama dengan akun database berhak SELECT saja. Jangan mengekspos worker ke jaringan. Perubahan skema Forms atau instalasi non-Snap tidak didukung tanpa audit.
- Installer gabungan belum diuji end-to-end pada VPS kosong. Pengujian lokal dan log produksi membuktikan tahapan terpisah; submit baru end-to-end dan kecocokan label tetap perlu uji. Rilis berstatus pre-release.

## Publikasi GitHub

Jalankan `bash publish-github.sh /path/to/NCITMS-V3.5.0-rc2-hotfix4.zip` dari terminal VPS/workstation dengan GitHub CLI (`gh auth status --hostname github.com`) dan akses tulis repository. Skrip membuat clone baru, menambahkan folder distribusi tanpa mengganti file lama, menampilkan daftar file, meminta `PUBLISH`, lalu commit/push main dan membuat pre-release beserta ZIP dan checksum. Jika branch dilindungi atau tag sudah ada, berhenti; jangan force push.
