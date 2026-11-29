# Panduan pengembangan

Gunakan `releases/ncitms-builder-v3.4/` sebagai snapshot kandidat terbaru; baseline produksi masih V3.3.2 hingga diterima. Salin ke direktori release versi baru saat membuat upgrade, jangan mengubah arsip historis. Installer V3.4 memerlukan SHA-256 modul V3.3.2 yang persis; ubah target baseline pada release baru hanya setelah review diff dan tes migrasi. Simpan patch, installer, rollback, audit, README, changelog dan bukti tes.

## Lingkungan tes

Gunakan VM/container Linux nonproduksi dengan port lokal 8095/8096 kosong, Nginx, Python, Pillow, Playwright dan Chromium. Test suite memulai backend/Nginx dengan SQLite simulasi dan fixture sendiri, bukan database VPS. Jangan jalankan di host produksi. Contoh pada mesin pengembangan:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install Pillow playwright
python -m playwright install chromium
cd releases/ncitms-builder-v3.4
UI_FIXTURE_DIR=/tmp/ncitms34-ui python tests/test_integration.py
python tests/test_public_browser.py /tmp/ncitms34-ui
```

Nginx dan dependensi OS Chromium harus tersedia. Lihat header masing-masing skrip tes untuk argumen tambahan; catat versi dependensi dalam laporan baru. File output di release merupakan hasil sebelumnya, bukan hasil run saat pengemasan GitHub.

## Workflow

1. Buat branch `feature/nama-fitur` dari main yang sudah direview. Simpan perubahan di release baru dan tambahkan tes regresi.
2. Jalankan `python3 tools/verify-repository.py` dari root. Uji integrasi HTTP dan Chromium di staging; periksa CSS fallback, CSP, responsive desktop/HP, autentikasi/otorisasi termasuk POST langsung, publikasi draft, SQLite dan rollback.
3. Review diff dan rahasia, buat pull request. Jangan langsung menerapkan patch ke VPS dari branch belum direview. Catat batasan dan hasil aktual.
4. Buat arsip release dengan folder versi utuh, SHA256, installer/rollback dan manual. Backup sebelum deploy. Jalankan audit dan checklist penerimaan produksi, baru buat tag release melalui Git.

## Peta source

- `app.py` (template historis dalam installer V3.0): server HTTP, auth native, CRUD form.
- `ncitms_appearance.py`: tema/logo dan patch branding.
- `ncitms_builder.py`: UI publik/admin, state, media, slideshow, operator pada V3.4.
- `patch.py`: integrasi builder dan route dengan source dasar; bukan perintah untuk dipakai sembarang host.
- `scripts/ncitms-sync-v2.py`: sinkronisasi, bergantung helper V1; lihat manual infrastruktur.

Usulan berikutnya: audit menyeluruh aksi legacy, ganti password mandiri operator, statistik submission dengan hak akses minimum, backup off-host terjadwal, 2FA dan monitoring. Ini backlog, bukan fitur yang sudah tersedia.
