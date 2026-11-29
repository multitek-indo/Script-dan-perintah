# Audit V3.3.1

Source V3.3 mempunyai kondisi `!hovered && !focused` pada scheduler, sesuai gejala desktop berhenti saat mouse/fokus berada di carousel. Scroll horizontal menyebabkan scrollbar terlihat. Versi ini menghilangkan kedua dependensi tersebut. Penyebab tepat pada perangkat produksi belum diperiksa langsung.

## Verifikasi
Lihat laporan terbaru dalam `tests/`. Pengujian HTTP dilakukan melalui Nginx dan backend lokal, tanpa database produksi. Pengujian Chromium menggunakan HTML penuh dari respons HTTP dan hash CSP asli; gambar fixture diubah menjadi data URI dan kebijakan gambar fixture disesuaikan karena sandbox memblokir navigasi. CSP produksi tidak diubah kecuali hash skrip statis baru. Uji tidak membuktikan konektivitas jaringan browser ke VPS produksi atau systemd installer. Lakukan uji browser setelah instalasi.
