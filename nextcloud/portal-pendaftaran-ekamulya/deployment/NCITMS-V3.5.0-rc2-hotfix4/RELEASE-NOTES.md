# NCITMS V3.5.0-rc2-hotfix4

Pre-release kumulatif untuk migrasi dari NCITMS Builder V3.4 (baseline kompatibel) pada Nextcloud Snap.

- Hotfix 1: perbaikan urutan startup Nginx dan runtime directory saat migrasi Training Center.
- Hotfix 2: pisahkan klik formulir dari jumlah respons tersimpan; tampilkan status belum terverifikasi jika data tidak valid.
- Hotfix 3: sinkronisasi respons lokal MySQL Nextcloud Snap, pencocokan token share publik, tanpa app password atau API eksternal.
- Hotfix 4: pulihkan pageview harian dan total 90 hari, dengan statistik respons tetap terpisah.

## Verifikasi
Hotfix 3/4 dipasang pada VPS asal; timer berjalan sekitar 60 detik dengan status worker 0/SUCCESS. Screenshot produksi menunjukkan statistik kunjungan dan respons terpisah; data runtime tidak dibundel. Label portal pada VPS asal belum sesuai target formulir. Pengujian submit aktual dan installer kumulatif pada VPS baru belum dilakukan. Lihat laporan pengujian masing-masing hotfix dan README untuk prasyarat, backup, dan keterbatasan.

## Instalasi
Unduh ZIP dan file checksum dari Assets. Verifikasi checksum, ekstrak ke direktori privat root. Siapkan Builder V3.4 yang kompatibel dan Nextcloud Snap terlebih dahulu. Jalankan `sudo bash install.sh` dari direktori paket. Tidak perlu instal ulang bila Hotfix 4 sudah berjalan.
