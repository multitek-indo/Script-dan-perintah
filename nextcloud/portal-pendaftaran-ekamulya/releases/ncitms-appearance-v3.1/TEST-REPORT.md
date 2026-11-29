# Hasil pengujian lokal

| Pengujian | Hasil |
|---|---|
| Patch terhadap source Python dari ZIP dan contoh blok proxy | Lulus |
| Kompilasi Python dan sintaks Bash | Lulus |
| Halaman publik, katalog awal dan CSP gambar same-origin | Lulus |
| Endpoint tanpa login dan sesi anonim | Ditolak (403) |
| Login admin dan panel tampilan | Lulus |
| CSRF salah, origin eksternal | Ditolak (403) |
| Tema di luar whitelist | Ditolak (400) |
| Simpan 6 tema dan perubahan CSS publik | Lulus |
| PNG transparan 900×450 → 512×256, akses logo publik | Lulus |
| SVG dan file >1 MiB | Ditolak (400), logo sebelumnya tetap ada |
| JPEG dan WebP | Lulus |
| Reset tema / hapus logo | Lulus |
| Penambahan formulir lama dan data akun/formulir awal | Lulus |
| Logout dan penolakan sesi lama | Lulus |

Lingkungan: backend Python lokal dengan HTTP loopback, Pillow dan SQLite sintetis. Bukan simulasi Cloudflare maupun Nginx produksi. Pengujian runtime Nginx, rollback service, HTTPS, browser, dan ukuran layar HP perlu dilakukan pada VPS; installer mempunyai gate dan rollback otomatis untuk deployment. Tidak mengklaim portal produksi sudah diperbarui.
