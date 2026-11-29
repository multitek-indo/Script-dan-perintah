# Laporan verifikasi RC1

- Source Builder V3.4 dibandingkan dengan arsip installer V3.4 asli; SHA-256 keduanya `39553c16cc9efcc2219acdc218bbc68057db796e7204d4dba307c79a64e4f834`.
- Sintaks semua Bash (`bash -n`) dan kompilasi Python lulus.
- `tests/test_fresh.py`: 20 pemeriksaan lulus, fresh init DB asli, Nginx nyata dengan port acak, dua domain contoh, nama lembaga baru, login HTTP simulasi origin HTTPS dan cookie manual, URL form, penolakan akses anonim, snapshot dan helper restore (checksum, domain, pencabutan sesi). Lihat `tests/test-output.txt`.
- Nginx config `nginx -t` juga lulus saat dijalankan dengan user non-root `nobody` pada direktori uji.
- `systemd-analyze verify` tidak dapat memvalidasi executable backup yang belum diinstal ke `/opt/ncitms-hub/manage/backup.sh`; PID 1 lingkungan uji adalah supervisord, bukan systemd. Jadi tidak ada klaim test install systemd.
- Tidak dilakukan pengujian GUI Chromium baru, TLS publik, akses Nextcloud nyata, sinkronisasi, export legacy pada VPS, shell restore/rollback dengan service nyata, instalasi dependensi Ubuntu baru, uji beban, atau audit keamanan independen.
- Data dan kredensial uji adalah simulasi. Pemindaian sederhana pola hostname produksi/token/form placeholder tidak menemukan pola tersebut di paket; bukan scan rahasia lengkap.

Jalankan ulang dengan `python3 tests/test_fresh.py` di lingkungan uji yang memiliki Pillow dan nginx. Pengujian memakai temporary directory dan dua port lokal acak, bukan database produksi. Jangan menjalankan installer pada host produksi untuk tujuan uji.
