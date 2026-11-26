# NCITMS Registration Hub — Panduan Instalasi & Operasional

**Dokumentasi teknis berbahasa Indonesia | revisi 27 November 2026**

Panduan membangun dan mengelola portal induk pendaftaran LPK berbasis Nextcloud Forms, Nextcloud Tables, Python, SQLite, Nginx dan Cloudflare Tunnel. Sistem tidak menggunakan Docker atau memerlukan IP publik pada VPS. Management mengelola katalog tautan dari dashboard web, sedangkan mesin sinkronisasi memindahkan jawaban ke tabel peserta dan menyesuaikan struktur kolom.

> Status referensi: Registration Hub V3.0 (recovery V3.0.1), Sync Engine V2.0 dan Forms Theme V1.1. Dokumen disusun dari percakapan, source installer, dan log pengujian pada 26–27 November 2026. Paket ini bukan installer otomatis satu klik dari server kosong. Skrip sumber disanitasi untuk publikasi; sesuaikan konfigurasi dan lakukan uji staging sebelum deployment baru.

## Daftar isi

1. [Arsitektur](#1-arsitektur)
2. [Prasyarat dan konfigurasi](#2-prasyarat-dan-konfigurasi)
3. [Membuat Forms dan Tables](#3-membuat-forms-dan-tables)
4. [Membangun portal dan tunnel](#4-membangun-portal-dan-tunnel)
5. [Instalasi Registration Hub](#5-instalasi-registration-hub)
6. [Pengaturan dashboard management](#6-pengaturan-dashboard-management)
7. [Tema formulir dan perbaikan scroll](#7-tema-formulir-dan-perbaikan-scroll)
8. [Integrasi Forms ke Tables](#8-integrasi-forms-ke-tables)
9. [Audit dan monitoring](#9-audit-dan-monitoring)
10. [Troubleshooting](#10-troubleshooting)
11. [Backup, rollback dan pemulihan](#11-backup-rollback-dan-pemulihan)
12. [Keamanan dan publikasi GitHub](#12-keamanan-dan-publikasi-github)
13. [Hasil pengujian dan batasan](#13-hasil-pengujian-dan-batasan)

## 1. Arsitektur

```mermaid
flowchart TD
    U[Calon peserta] --> CF[Cloudflare Tunnel]
    M[Management] --> CF
    CF --> NG[Nginx portal: 8095]
    NG --> HUB[Python Registration Hub: 8096]
    HUB --> CAT[(SQLite katalog dan admin)]
    HUB -->|Link publik, tanpa iframe| F[Nextcloud Forms]
    M -->|Buat dan edit pertanyaan| F
    F -->|API submissions| S[Sync Engine V2.0]
    S -->|API kolom dan baris| T[Nextcloud Tables]
    TIMER[Systemd timer: 30 detik setelah selesai] --> S
    CSS[Custom CSS] --> F
```

Ada dua jalur terpisah: **portal katalog** dan **sinkronisasi data**. Hub tidak menerima jawaban peserta. Browser membuka Nextcloud Forms langsung; hasil disimpan oleh Nextcloud, kemudian dibaca Sync Engine. SQLite hanya menyimpan katalog, admin, sesi, dan percobaan login. Menghapus kartu katalog tidak menghapus formulir atau data peserta.

| Komponen | Versi / teknologi referensi | Fungsi |
|---|---|---|
| OS | Ubuntu 26.04 LTS (log server) | Host systemd |
| Nextcloud | Snap 35.0.3 | Platform Forms/Tables |
| Forms | 5.4.4 | Pertanyaan dan submission |
| Tables | 2.4.0 | Database operasional peserta |
| Nginx portal | Instance terpisah | Reverse proxy / static fallback |
| Registration Hub | V3.0 | Katalog multi-form dan admin |
| Sync Engine | V2.0 | Pemetaan struktur dan data dinamis |
| Forms Theme | V1.1 | Custom CSS dan mobile footer fix |
| Cloudflare Tunnel | cloudflared | Akses HTTPS tanpa IP publik |

## 2. Prasyarat dan konfigurasi

Nama host, domain, token share dan UUID di paket ini adalah placeholder. Ganti **semua** kemunculan yang relevan pada salinan kerja lokal sebelum menjalankan script. Jangan commit konfigurasi yang telah berisi kredensial. Nilai ID numerik pada contoh berasal dari instalasi referensi dan tidak universal.

| Parameter contoh | Keterangan |
|---|---|
| `registration-host` | Hostname pendek VPS, cek `hostname -s` |
| `registration.example.com` | Domain portal publik |
| `nextcloud.example.com` | Domain Nextcloud |
| `REPLACE_WITH_PUBLIC_FORM_TOKEN` | Token dari link share publik, bukan ID numerik |
| `REPLACE_WITH_TABLE_UUID` | UUID tabel tujuan yang diverifikasi melalui API/metadata |
| Form ID `1`, Table ID `3` | Satu pasangan sinkronisasi referensi |
| `127.0.0.1:8095` | Nginx khusus portal |
| `127.0.0.1:8096` | Backend Python Hub |
| `127.0.0.1:80` | Contoh origin Nextcloud Apache bila port 80 tersedia |

Path yang digunakan:

```text
/etc/ncitms-portal/nginx.conf
/var/www/ncitms-portal/index.html
/etc/systemd/system/ncitms-portal.service
/opt/ncitms-hub/app.py
/var/lib/ncitms-hub/hub.sqlite3
/etc/systemd/system/ncitms-hub.service
/opt/ncitms-sync/sync.py
/opt/ncitms-sync/sync-v2.py
/etc/ncitms-sync/auth
/var/lib/ncitms-sync/
/etc/systemd/system/ncitms-sync.service
/etc/systemd/system/ncitms-sync.timer
/etc/systemd/system/ncitms-sync.service.d/20-dynamic-schema.conf
/var/backups/ncitms-portal/
/var/backups/ncitms-sync/
/var/backups/ncitms-forms-theme/
```

Perintah awal (root atau sudo):

```bash
hostname -s
nextcloud.occ status
nextcloud.occ app:list
ss -lntp | grep -E ':(80|443|8095|8096)\b' || true
systemctl is-active cloudflared.service
```

Untuk host baru, siapkan Nextcloud Snap, akun administrator, domain tepercaya dan konfigurasi tunnel sesuai dokumentasi resmi. Jangan memasang ulang Nextcloud di host produksi. Install Forms/Tables hanya jika belum tersedia dan versi kompatibel:

```bash
nextcloud.occ app:install forms
nextcloud.occ app:install tables
```

Periksa `nextcloud.occ app:list` sebelum install/enable. Jangan gunakan `--force` untuk melewati batas kompatibilitas. Jalankan backup Nextcloud sebelum perubahan versi. Perangkat yang mengelola VPS boleh memakai Tailscale/SSH; peserta publik tidak perlu Tailscale.

## 3. Membuat Forms dan Tables

### 3.1 Nextcloud Forms

1. Login Nextcloud dan buka Forms.
2. Buat formulir baru, judul dan deskripsi yang jelas.
3. Tambahkan pertanyaan, pilih tipe, opsi jawaban dan status wajib.
4. Gunakan pilihan tunggal untuk satu jawaban, misalnya jenis kelamin; checkbox hanya jika beberapa jawaban sah.
5. Tambahkan pemberitahuan pemrosesan data pribadi dan persetujuan yang sesuai kebutuhan lembaga.
6. Aktifkan share publik jika formulir memang untuk umum, salin link responden `https://nextcloud.example.com/index.php/apps/forms/s/TOKEN`.
7. Uji dalam incognito dan pastikan submission benar-benar tersimpan sebelum memasang integrasi.

Link publik bukan link editor. Token share tidak sama dengan Form ID. Membuat Forms baru menghasilkan identitas baru; jangan mengganti token lama tanpa memperbarui katalog.

### 3.2 Nextcloud Tables

Buat tabel `DATABASE PENDAFTARAN PESERTA LPK EKA MULYA`. Tentukan kolom administratif dan kolom jawaban. Pakai teks untuk nomor WhatsApp agar nol di depan tidak hilang; email sebagai teks; tanggal lahir sebagai date; tanggal daftar sebagai datetime. Pilihan tunggal di Tables harus memiliki label yang sesuai dengan Forms.

| QID contoh | Pertanyaan | CID contoh | Kolom tujuan | Tipe referensi |
|---:|---|---:|---|---|
| 1 | Nama lengkap | 17 | Nama Lengkap | text/line |
| 2 | Tempat lahir | 18 | Tempat Lahir | text/line |
| 4 | Tanggal Lahir | 19 | Tanggal Lahir | datetime/date |
| 9 | Jenis Kelamin | 20 | Jenis Kelamin | selection |
| 10 | Kota/Kabupaten domisili | 21 | Domisili | text/line |
| 11 | Nomor WhatsApp | 22 | WhatsApp | text/line |
| 12 | Email aktif | 23 | Email | text/line |
| 14 | Pendidikan terakhir | 24 | Pendidikan | selection |
| 15 | Asal sekolah/perusahaan | 25 | Asal Instansi | text/line |
| 17 | Status pekerjaan | 26 | Status Pekerjaan | selection |
| 18 | Program pelatihan | 27 | Program Training | text/line |
| 19 | Motivasi mengikuti pelatihan | 28 | Motivasi | text/line (referensi) |
| 20 | Sumber informasi | 29 | Sumber Informasi | selection |
| 21 | Persetujuan Privasi | 36 | Persetujuan Privasi [Q21] | text/long (dibuat V2) |

Kolom administratif yang tidak ditimpa mesin sinkronisasi pada row yang sudah ada:

| CID contoh | Kolom | Pengaturan |
|---:|---|---|
| 14 | ID Submission | text/line; disarankan unique jika data sudah diverifikasi |
| 15 | Nomor Registrasi | text/line, format contoh `EM-2026-000001` |
| 16 | Tanggal Daftar | datetime |
| 30 | Persetujuan Privasi | selection/check; tidak otomatis diset true |
| 31 | Status Pendaftaran | selection; opsi awal `Pendaftaran Baru` |

Opsi status referensi: Pendaftaran Baru, Proses Verifikasi, Menunggu Pembayaran, Diterima, Training Berlangsung, Lulus, Tidak Lulus, Dibatalkan. Opsi jenis kelamin perlu dilengkapi di Forms; samakan label pendidikan, pekerjaan dan sumber informasi. Pada audit awal ditemukan `Lainnya   Salin` di Tables dan motivasi masih text/line; periksa apakah perlu diperbaiki. Jangan mengubah tipe kolom berisi data tanpa backup dan uji migrasi. Untuk consent, CID 36 mencatat jawaban yang benar-benar diberikan; CID 30 adalah kolom administratif lama, bukan bukti bahwa peserta setuju. Jawaban lama sebelum pertanyaan consent dibuat tidak boleh direkayasa.

### 3.3 Identifikasi ID aktual

Gunakan `scripts/audit-ncitms.sh` setelah Nextcloud tersedia. Audit skema membaca metadata DB secara read-only; ia tidak menampilkan isi jawaban. Tinjau Form ID, QID, Table ID, CID, UUID, dan opsi. Sesuaikan konstanta mapping di kedua script sinkronisasi; ID dapat berubah pada instalasi lain.

## 4. Membangun portal dan tunnel

Bagian ini adalah contoh konfigurasi rekonstruksi untuk host baru, bukan salinan lengkap konfigurasi Nginx/Cloudflare asli. Host produksi referensi sudah memiliki Apache Snap di port 80 dan Nginx portal pada 8095. Jangan mengaktifkan Nginx default pada port 80/443 karena dapat bentrok dengan Apache.

Untuk host tanpa Nginx, pada distro berbasis apt dan setelah memeriksa tidak ada layanan Nginx yang diperlukan, cegah service default otomatis start sebelum memasang paket:

```bash
# Hanya untuk host baru, bukan Nginx produksi yang sudah digunakan.
systemctl mask nginx.service
apt-get update
apt-get install -y --no-install-recommends nginx
```

Buat direktori portal dan contoh landing page awal. Ganti token terlebih dahulu agar installer Hub mengenali form yang sama.

```bash
install -d -m 0755 /etc/ncitms-portal /var/www/ncitms-portal
cat > /var/www/ncitms-portal/index.html <<'HTML'
<!doctype html><html lang="id"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pendaftaran LPK</title><h1>LPK EKA MULYA</h1>
<a href="https://nextcloud.example.com/index.php/apps/forms/s/REPLACE_WITH_PUBLIC_FORM_TOKEN">Daftar sekarang</a></html>
HTML
chmod 0644 /var/www/ncitms-portal/index.html
```

Contoh `/etc/ncitms-portal/nginx.conf`:

```nginx
worker_processes 1;
pid /run/ncitms-portal.pid;
error_log /var/log/nginx/ncitms-portal-error.log;
events { worker_connections 256; }
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    access_log /var/log/nginx/ncitms-portal-access.log;
    server_tokens off;
    server {
        listen 127.0.0.1:8095;
        server_name registration.example.com;
        root /var/www/ncitms-portal;
        index index.html;
        location / { try_files $uri $uri/ =404; }
    }
}
```

Pastikan direktori log ada dan permissions sesuai paket Nginx. Contoh unit `/etc/systemd/system/ncitms-portal.service`:

```ini
[Unit]
Description=NCITMS isolated Nginx portal
After=network.target

[Service]
Type=simple
ExecStartPre=/usr/sbin/nginx -t -c /etc/ncitms-portal/nginx.conf
ExecStart=/usr/sbin/nginx -c /etc/ncitms-portal/nginx.conf -g 'daemon off;'
ExecReload=/bin/kill -HUP $MAINPID
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now ncitms-portal.service
curl -fsS --max-time 10 http://127.0.0.1:8095/
```

### Cloudflare Tunnel

Dalam dashboard Cloudflare Zero Trust, gunakan tunnel yang sudah berjalan dan tambahkan published application route untuk `registration.example.com` menuju HTTP `127.0.0.1:8095`. Domain Nextcloud diarahkan ke origin Apache Snap yang benar, bukan Hub. Contoh ingress untuk tunnel yang dikelola lokal (gabungkan dengan konfigurasi yang ada, jangan timpa route lain):

```yaml
ingress:
  - hostname: registration.example.com
    service: http://127.0.0.1:8095
  - hostname: nextcloud.example.com
    service: http://127.0.0.1:80
  - service: http_status:404
```

Origin port 80 hanya contoh; gunakan origin aktual. Jangan expose port 8095/8096 ke jaringan publik. Pastikan HTTPS publik, trusted domain/proxy Nextcloud yang tepat, dan aturan cache tidak menyimpan halaman admin/login atau data personal. Jika tunnel dikelola secara remote, ubah route di dashboard, bukan YAML lokal. Token tunnel, file credential dan service environment tidak boleh dipublikasikan. Uji HTTP publik sebelum menginstal Hub.

## 5. Instalasi Registration Hub

Sumber: [`scripts/install-ncitms-hub-v3.sh`](scripts/install-ncitms-hub-v3.sh). Ini salinan installer percakapan dengan domain/hostname/token disamarkan dan perbaikan penggunaan PTY pada init admin. Ia memerlukan Nginx portal khusus yang aktif, file HTML awal dengan token share yang sama, port 8096 kosong, dan belum adanya direktori/akun Hub. Bukan installer Nextcloud dari nol.

1. Salin paket ke VPS melalui SCP/SSH. Sesuaikan placeholder pada salinan installer, cek dengan `bash -n`.
2. Jalankan dari terminal SSH interaktif (bukan pipe):

```bash
sudo bash scripts/install-ncitms-hub-v3.sh
```

3. Masukkan username admin portal (default admin) dan password baru minimal 14, maksimal 256 karakter; ketik ulang. Password tidak terlihat di terminal.
4. Installer membuat user Linux tanpa login, SQLite, backend, unit systemd, lalu reverse proxy Nginx. Backup Nginx/HTML berada di `/var/backups/ncitms-portal/hub-v3-*`.
5. Buka `https://registration.example.com/` dan `/admin/` melalui HTTPS. Verifikasi login sebenarnya, tambah/edit/sembunyikan satu kartu uji dan logout.

Backend hanya bind loopback. Installer menambahkan lokasi exact `/`, `/index.html`, `/admin`, dan prefix `/admin/` untuk proxy ke 8096; static fallback tetap ada. Tidak ada perubahan Nextcloud DB.

```bash
systemctl is-enabled ncitms-hub.service
systemctl is-active ncitms-hub.service ncitms-portal.service
curl -fsS http://127.0.0.1:8096/ | grep -o 'NCITMS-HUB-3.0'
curl -fsS http://127.0.0.1:8095/ | grep -o 'NCITMS-HUB-3.0'
```

### Recovery instalasi parsial (kejadian nyata)

Error `STOP: /opt/ncitms-hub sudah ada` terjadi saat installer dijalankan ulang setelah init admin gagal. Audit menunjukkan app.py valid, SQLite `ok`, tabel admins/forms/sessions tersedia namun kosong, unit backend belum ada. Portal V2.1 tetap aktif.

Jangan `rm -rf` direktori. Periksa dengan audit, lalu hanya bila admin belum ada:

```bash
sudo runuser --pty -u ncitms-hub -- /usr/bin/python3 /opt/ncitms-hub/app.py init
```

Jika gagal `Password tidak sesuai syarat / tidak cocok`, ulangi input interaktif dengan password yang memenuhi syarat. Setelah init, target admin=1 dan form=1. Gunakan bagian recovery pada `scripts/recover-hub-v3.sh` yang diambil dari pemulihan berhasil, hanya untuk kondisi unit belum ada, port kosong, Nginx masih portal V2.1. Sesuaikan hostname/domain. Jangan gunakan jika Hub sudah aktif; audit terlebih dahulu. Jika unit sudah ada tetapi gagal, periksa log dan perbaiki unit, bukan init ulang.

## 6. Pengaturan dashboard management

Akses `/admin/` melalui domain HTTPS. Login admin ini terpisah dari akun Nextcloud. Pada dashboard:

1. Buat Forms baru di Nextcloud dan aktifkan link publik.
2. Klik Tambah formulir. Isi judul (maks. 120 karakter), deskripsi (maks. 1000 karakter), link publik, urutan (0–99999), dan status publikasi.
3. Simpan. Kartu publik akan muncul tanpa SSH atau restart.
4. Edit judul/deskripsi/urutan sesuai kebutuhan. Ubah status untuk menyembunyikan; hapus untuk menghilangkan tautan dari katalog.
5. Gunakan menu perubahan password bila diperlukan; sesi lama dibatalkan setelah perubahan password.

Validasi Hub hanya menerima HTTPS Forms di domain Nextcloud yang dikonfigurasi, pola `/apps/forms/s/` atau `/embed/` yang dikanonisasi ke `/s/`, tanpa query/fragment. Link duplikat ditolak. Link yang masih diketahui orang lain tetap bisa dibuka walaupun disembunyikan di katalog; nonaktifkan share di Forms untuk benar-benar menutup akses.

**Penting:** multi-form katalog sudah tersedia; multi-form → multi-table belum tersedia. Form baru langsung dapat menerima jawaban di Forms, tetapi tidak otomatis tersinkron ke Tables sampai dipasangkan ke mesin integrasi yang sesuai.

Tampilan desktop Hub fluid width (`width:100%`, padding `clamp(16px,4vw,90px)`), kartu grid auto-fill; HP menjadi satu kolom. Seluruh perangkat membuka form penuh tanpa iframe. CSS Hub berada di konstanta `CSS` pada `app.py`, berbeda dari Custom CSS Nextcloud.

## 7. Tema formulir dan perbaikan scroll

Riwayat solusi: V1 portal memakai iframe; scroll macet pada HP dan desktop. V2.0 membuka form langsung di HP; V2.1 menghilangkan iframe di desktop juga. Hub V3.0 mempertahankan navigasi langsung. Ini menghilangkan nested scroll pada portal, bukan menjamin semua bug browser di Nextcloud terselesaikan.

Halaman Forms asli berada di domain Nextcloud, sehingga CSS portal tidak mengubah desain internalnya. Gunakan app `theming_customcss` jika tersedia dan kompatibel. Contoh CSS gabungan di [`theme/ncitms-forms-theme.css`](theme/ncitms-forms-theme.css) merupakan rekonstruksi ringkas V1.0 + patch V1.1 dari percakapan; tampilan aktual harus diperiksa.

```bash
nextcloud.occ app:list | grep -E 'forms:|theming_customcss:'
# Jika belum terpasang dan kompatibel:
nextcloud.occ app:install theming_customcss
# Jika terpasang tetapi disabled:
nextcloud.occ app:enable theming_customcss
```

Gunakan `scripts/apply-forms-theme.sh` untuk backup dan menggabungkan blok tema tanpa menghapus CSS lain. Atau buka Administration settings → Theming / Tampilan → Custom CSS (label menu tergantung versi). Jangan menimpa konfigurasi CSS global secara sembarangan. Script menggunakan key `customcss` dan `cachebuster` sebagaimana instalasi referensi.

```bash
sudo bash scripts/apply-forms-theme.sh theme/ncitms-forms-theme.css
```

Warna: dark emerald `#103d38`, emerald `#164d43`, gold `#e7c889`, soft mint `#edf2ee`. Selector utama `.app-content.app-content--public:not(.app-forms-embedded *)`; desktop width 92% pada >=1200px, mobile width `calc(100% - 20px)` pada <=700px. Jangan ubah core Forms/Snap. Scope selector harus diuji ulang setelah update aplikasi.

**Footer HP menutupi Submit:** footer branding Nextcloud dapat memakai posisi fixed. Patch V1.1 menyediakan ruang bawah minimal 160px (dengan tambahan safe-area bila diperlukan), tombol 54px, dan footer ringkas khusus Forms publik pada <=900px. Footer dan tautan branding tetap ada. Uji scroll hingga bawah, keyboard, dropdown, input tanggal, dan submit dari perangkat asli. Jika footer masih menutupi tombol, periksa DOM aktual dan tinggi footer dengan developer tools; tambah ruang aman secara scoped, bukan sembunyikan footer global.

## 8. Integrasi Forms ke Tables

### 8.1 Prinsip dan API

Forms dan Tables tidak otomatis terhubung hanya karena dibuat bersamaan. Mesin ini memakai API resmi, bukan menulis langsung ke database MySQL. SQLite Hub tidak ikut menyimpan data peserta.

| Operasi | Endpoint referensi |
|---|---|
| Metadata Forms | GET `/ocs/v2.php/apps/forms/api/v3/forms/1` |
| Submission | GET `/ocs/v2.php/apps/forms/api/v3/forms/1/submissions` |
| Metadata Table | GET `/index.php/apps/tables/api/1/tables/3` |
| Kolom | GET/POST `/index.php/apps/tables/api/1/tables/3/columns` |
| Ubah kolom | PUT `/index.php/apps/tables/api/1/columns/{columnId}` |
| Baris | GET/POST `/index.php/apps/tables/api/1/tables/3/rows` |
| Verifikasi / update baris | GET/PUT `/index.php/apps/tables/api/1/rows/{rowId}` |

Header `OCS-APIRequest: true`, `Accept: application/json`, Basic auth via app password HTTPS. V1 membungkus OCS response, menggunakan pagination limit/offset, menolak redirect, dan tidak mencetak response peserta. V2 mengimpor helper `api` dan `pages` dari V1 (`runpy`), jadi V1 **wajib dipertahankan** walaupun service memakai V2.

### 8.2 Instalasi V1 (prasyarat V2)

Sumber [`scripts/install-sync-v1.sh`](scripts/install-sync-v1.sh) diambil dari terminal instalasi yang sukses. Script khusus host baru yang belum memiliki `/opt/ncitms-sync`, `/etc/ncitms-sync`, `/var/lib/ncitms-sync`, user atau unit terkait. Jangan menjalankan ulang pada produksi.

Sebelum install, buat App Password di Nextcloud → Personal Settings → Security → Devices & Sessions. Akun harus memiliki akses membaca submissions dan mengelola rows/columns target. Referensi awal memakai admin; untuk produksi gunakan akun integrasi khusus dengan akses minimum. Jangan memasukkan password melalui command line atau commit file auth.

Sesuaikan hostname, BASE, FORM_ID/TABLE_ID, judul, MAPPING, tipe dan CID administratif. V1 hanya mendukung konfigurasi 13 pertanyaan referensi. Jika form sudah berubah, dry run V1 bisa gagal setelah file dan unit dibuat; audit file dan lanjut V2, jangan jalankan ulang installer V1. V1 membuat file auth dua baris (`username`, `app password`), owner root: ncitms-sync, mode 0640, direktori state 0700, dan timer belum diaktifkan.

```bash
sudo bash scripts/install-sync-v1.sh
# Hanya bila audit V1 berhasil dan struktur sesuai, uji SID tertentu:
runuser -u ncitms-sync -- python3 /opt/ncitms-sync/sync.py --apply --submission 1
# Ulangi perintah; target SKIP, bukan CREATE.
```

Jika form sudah memakai struktur dinamis, langsung lanjut ke audit V2 dan jangan aktifkan V1 sebagai timer produksi.

### 8.3 Upgrade V2.0

Sumber [`scripts/ncitms-sync-v2.py`](scripts/ncitms-sync-v2.py). Ganti `TABLE_UUID`, `TABLE_TITLE`, `FORM_ID/TABLE_ID`, endpoint `F/T`, BASELINE, ADMIN, `technical()` dan semua CID administratif sesuai tabel aktual. Untuk implementasi baru, periksa literal `ncitms_f1_q`, `Forms ID 1`, dan semua referensi ID; script masih khusus satu pasangan. Jangan hanya mengganti ID pada satu konstanta.

```bash
install -o root -g root -m 0644 scripts/ncitms-sync-v2.py /opt/ncitms-sync/sync-v2.py
python3 -m py_compile /opt/ncitms-sync/sync-v2.py
runuser -u ncitms-sync -- python3 /opt/ncitms-sync/sync-v2.py --audit
```

Audit adalah default dan tidak menulis Forms/Tables. Hasil plan: `[CREATE COLUMN]`, `[UPDATE COLUMN]`, `[CREATE ROW]`, `[UPDATE ROW]`. Jika `BLOCKED` atau `UNSUPPORTED` bukan 0, atau ada error, hentikan dan perbaiki. `CONFLICT` perlu ditinjau, bukan langsung ditimpa. Backup data Nextcloud/ekspor Tables sebelum apply. Upgrade pertama menulis skema/baris; rollback service tidak membatalkan perubahan tersebut.

Aktivasi (setelah audit bersih dan backup):

```bash
sudo bash scripts/activate-sync-v2.sh
```

Script menonaktifkan timer sementara, menunggu job selesai, menjalankan audit ulang, membuat drop-in systemd, menjalankan apply, lalu audit dan mengaktifkan timer kembali hanya jika sukses. Jika gagal, timer sengaja ditahan sampai diagnosis. Tidak restart Nextcloud. Timer `OnUnitInactiveSec=30s`, `OnBootSec=30s`, `AccuracySec=1s`: interval nyata kira-kira 30 detik + durasi job. Service `oneshot` biasanya inactive/dead setelah selesai dengan Result=success.

### 8.4 Kebijakan sinkronisasi

- QID lama memakai BASELINE tetap; QID baru diberi technicalName `ncitms_f1_q<QID>` agar identitas tidak bergantung pada judul. Bentrok nama diberi suffix `[Q<ID>]`.
- Pertanyaan baru membuat kolom. Nama dapat mengikuti perubahan dengan pengecualian alias awal. Selection baru menambah ID opsi, mempertahankan ID/label lama; jangan mengganti nomor opsi sembarangan.
- Tipe tidak kompatibel diblokir. Multi-answer disimpan sebagai JSON text bila tujuan text; selection tunggal menolak lebih dari satu jawaban. File upload/grid tidak didukung oleh kode saat ini.
- Pertanyaan/opsi yang dihapus tidak menghapus kolom atau jawaban historis. Baris tanpa sumber tetap dipertahankan. Row manual tanpa SID juga dipertahankan.
- Row baru memakai SID pada CID 14 dan nomor registrasi `EM-YYYY-XXXXXX`; CID 31 status awal. Existing row diisi hanya pada sel kosong; nilai berbeda ditandai `[REVIEW]`. `--update-existing` menimpa nilai sumber yang berbeda; hanya jalankan manual setelah backup dan persetujuan, bukan sebagai mode timer default.
- Jika row Tables dihapus namun submission Forms masih ada, row dapat dibuat ulang; untuk pembatalan gunakan status peserta. Jika submission dihapus di Forms, row Tables tidak otomatis dihapus.
- Penanda `pending` dan `pending-column-v2` mencegah retry buta jika hasil POST tidak pasti. Jangan hapus penanda sebelum memeriksa tujuan dan sumber. `sync.lock` mencegah dua eksekusi lokal bersamaan.
- Kolom baru mungkin perlu ditambahkan secara manual ke custom View Tables. Kolom administratif terlindungi dari pemetaan otomatis. Data participant tidak dipublikasikan lewat katalog.

## 9. Audit dan monitoring

```bash
sudo bash scripts/audit-ncitms.sh
```

Audit gabungan menampilkan versi, service, port, status HTTP, integritas SQLite, jumlah admin/form, QID/CID, jumlah submission dan row, SID yang belum ada, duplikasi, marker pending, dan log terbatas. Atur `PORTAL_URL`, `FORM_ID`, `TABLE_ID`, dan `SUBMISSION_COLUMN_ID` melalui environment bila berbeda dari contoh. Query Nextcloud memakai transaksi READ ONLY. Audit API opsional dijalankan sebagai user sinkronisasi, bukan root. Tidak melakukan submit atau restart. Jika audit bertepatan dengan timer, hasil hitungan dapat berbeda sesaat; ulangi setelah job selesai.

Perintah cepat:

```bash
systemctl show ncitms-sync.service --no-pager -p ActiveState -p Result -p ExecMainStatus
systemctl list-timers --all --no-pager | grep ncitms
journalctl -u ncitms-sync.service -n 100 --no-pager -o cat | grep -E 'SUMMARY|CREATE COLUMN|UPDATE COLUMN|ERROR|BLOCKED|PASS'
runuser -u ncitms-sync -- python3 /opt/ncitms-sync/sync-v2.py --audit
```

Jangan kirim output log yang berisi link publik privat, user/token atau informasi personal tanpa redaksi. Untuk log live, `journalctl -u ncitms-sync.service -f`; hentikan dengan Ctrl+C, tidak menghentikan service.

Arti ringkasan: `SCHEMA` tindakan struktur; `CREATE` row baru; `UPDATE` row dilengkapi; `SKIP` row tidak memerlukan update; `CONFLICT` nilai berbeda yang dipertahankan; `BLOCKED` submission tidak bisa dipetakan; `UNSUPPORTED` pertanyaan yang tidak kompatibel. Jumlah Tables dapat lebih banyak karena data historis/manual; bandingkan SID, bukan hanya total.

## 10. Troubleshooting

| Gejala | Diagnosis / tindakan |
|---|---|
| Portal HTTP 502 | Periksa `ncitms-hub.service`, port 8096, journal; jika 8095 gagal periksa Nginx terisolasi dan route tunnel |
| Portal masih V2.1 | Backend belum terpasang atau proxy belum reload; periksa marker dan config khusus, bukan Nginx global |
| `STOP: /opt/ncitms-hub sudah ada` | Audit instalasi parsial, jangan hapus DB. Lihat bagian 5 |
| `Password tidak sesuai syarat / tidak cocok` | Jalankan init dengan `runuser --pty`; jangan ulang init jika admin sudah ada |
| Admin Login berulang | Gunakan HTTPS domain benar; Secure cookie tidak dikirim melalui HTTP; periksa waktu server, cookie/cache, sesi dan rate limit |
| HTTP 401/403 API | Periksa App Password, hak akses Forms dan Tables, Cloudflare Access/rule; jangan disable keamanan global atau TLS verification |
| `Struktur Forms berubah; periksa pemetaan QID` | V1 statis; pasang V2 dengan audit dan backup |
| Forms lebih banyak daripada Tables | Periksa timer, summary, pending, QID unsupported, konflik opsi; jangan submit ulang tanpa memeriksa SID |
| `Pilihan tidak cocok` | Samakan label, pastikan jenis single vs multi; jangan mengubah ID pilihan historis |
| `POST ... belum pasti` | Stop timer dan tunggu job selesai, audit pending + API/DB, verifikasi apakah row/column sudah dibuat sebelum retry |
| `inactive/dead` pada sync service | Normal untuk oneshot jika Result=success dan timer aktif |
| Terminal terlihat macet | Ctrl+C bila aman untuk audit read-only, gunakan `--no-pager`, `timeout`, sesi SSH lain |
| Scroll HP/desktop tertahan | Buka direct public form tanpa iframe; pastikan link `/s/` |
| Footer menutupi Submit | Terapkan patch V1.1, refresh, uji safe-area; jangan kunci overflow body |
| Custom CSS tidak tampil | Cek app enabled, key `customcss`, cachebuster, CSS selector dan cache browser |
| Kolom baru tidak terlihat | Audit API metadata; cek custom View Tables dan refresh |
| Waktu log berbeda 7 jam | Systemd/server UTC, log Python WIB; jangan salah membaca waktu submission |
| Restart required / security updates | Jadwalkan maintenance terpisah; backup dan verifikasi timer/tunnel/Hub setelah reboot |

### Penanganan pending yang aman

```bash
systemctl stop ncitms-sync.timer
systemctl show ncitms-sync.service --no-pager -p ActiveState -p Result
ls -l /var/lib/ncitms-sync/
# Baca hanya marker yang relevan, bukan auth:
cat /var/lib/ncitms-sync/pending 2>/dev/null || true
cat /var/lib/ncitms-sync/pending-column-v2 2>/dev/null || true
```

Tunggu service menjadi inactive/failed; jangan memutus request POST yang sedang berjalan. Cocokkan SID dengan row ID dan seluruh nilai yang dimaksud melalui UI/API, atau technicalName dengan kolom. V2 dapat mengenali marker kolom yang sudah ditemukan, tetapi marker row memerlukan verifikasi manual. Jika status server tidak pasti, jangan hapus marker. Jika benar-benar sudah diverifikasi, cadangkan marker sebelum memindahkannya keluar dari direktori state; audit kembali dan baru aktifkan timer. Jangan membuat ulang row secara manual saat job masih berjalan. Tidak ada skrip penghapusan marker otomatis dalam paket ini.

## 11. Backup, rollback dan pemulihan

Backup file aplikasi, unit systemd, Nginx config, SQLite Hub, CSS, serta Nextcloud (database, config, data directory) sesuai prosedur Snap/storage yang digunakan. Ekspor Forms dan Tables untuk pemeriksaan logis, tetapi ekspor CSV saja bukan backup lengkap konfigurasi/ID. Simpan backup off-host, terenkripsi dan uji restore. Backup autentikasi hanya pada lokasi privat terenkripsi; bila restore ke host lain, buat App Password baru.

Backup SQLite live memakai API backup (bukan sekadar cp saat sedang ditulis):

```bash
umask 077
B="/var/backups/ncitms-portal/manual-$(date +%Y%m%d-%H%M%S)"
install -d -m 0700 "$B"
python3 - "$B/hub.sqlite3" <<'PY'
import sqlite3,sys
src=sqlite3.connect('file:/var/lib/ncitms-hub/hub.sqlite3?mode=ro',uri=True)
dst=sqlite3.connect(sys.argv[1]); src.backup(dst); dst.close(); src.close()
PY
chmod 0600 "$B/hub.sqlite3"
cp -a /etc/ncitms-portal/nginx.conf /opt/ncitms-hub/app.py "$B/"
```

### Rollback Hub

Pilih backup Nginx yang tepat (bukan asal terbaru), pastikan HTML legacy tersedia, validasi konfigurasi, reload hanya Nginx portal, uji portal lokal/publik; setelah legacy aktif, baru stop Hub. SQLite dan data tetap dipertahankan. Contoh:

```bash
# Ganti dengan path backup yang dipilih dan sudah diverifikasi.
B=/var/backups/ncitms-portal/REPLACE_WITH_BACKUP
cp -a "$B/nginx.conf" /etc/ncitms-portal/nginx.conf
/usr/sbin/nginx -t -c /etc/ncitms-portal/nginx.conf
kill -HUP "$(systemctl show ncitms-portal.service -p MainPID --value)"
curl -fsS http://127.0.0.1:8095/ | grep -o 'NCITMS-2.1'
# Hanya jika portal lama benar-benar berhasil dipulihkan:
systemctl disable --now ncitms-hub.service
```

### Rollback sync

Stop timer, tunggu job selesai, backup drop-in, lalu hapus drop-in V2 dan `systemctl daemon-reload`. **Jangan aktifkan V1** jika Forms sudah tidak lagi sesuai struktur 13 pertanyaan; jalankan dry run dahulu. V2 yang telah menulis skema/data tidak dibatalkan oleh rollback service. Jangan restore DB penuh ke produksi hanya untuk menghapus satu kolom.

```bash
systemctl disable --now ncitms-sync.timer
# Setelah dipastikan tidak ada job berjalan:
cp -a /etc/systemd/system/ncitms-sync.service.d/20-dynamic-schema.conf /var/backups/
rm /etc/systemd/system/ncitms-sync.service.d/20-dynamic-schema.conf
systemctl daemon-reload
runuser -u ncitms-sync -- python3 /opt/ncitms-sync/sync.py
# Aktifkan timer hanya jika dry run sukses dan pemetaan benar.
```

### Rollback CSS

Pilih backup `customcss-original.css` dari perubahan yang hendak dikembalikan. Pastikan tidak ada edit CSS baru yang akan hilang. Restore menggunakan `config:app:set` dan ubah `cachebuster`. Tidak restart server.

```bash
B=/var/backups/ncitms-forms-theme/REPLACE_WITH_BACKUP
nextcloud.occ config:app:set theming_customcss customcss --value="$(cat "$B/customcss-original.css")"
nextcloud.occ config:app:set theming_customcss cachebuster --value="$(date +%s)"
```

## 12. Keamanan dan publikasi GitHub

Hub menggunakan PBKDF2-HMAC-SHA256 dengan salt dan 600.000 iterasi, token sesi random, cookie Secure/HttpOnly/SameSite=Strict, CSRF token, validasi link, parameterized SQLite queries dan rate limiting percobaan login. Ini proteksi dasar, bukan hasil penetration test. Backend Python stdlib cocok sebagai prototipe/implementasi kecil di balik reverse proxy; lakukan review keamanan, pengujian beban dan pemeliharaan sebelum penggunaan publik luas. Rate limit login bersifat global, sehingga pihak lain dapat menghabiskan jatah percobaan; pertimbangkan rate limiting tambahan pada edge dan pembatasan akses admin yang tidak mengganggu jalur publik.

Jangan upload password Nextcloud/admin/root, App Password, token Cloudflare, Tailscale key, IP privat, token share yang tidak dimaksud untuk publikasi, SQLite produksi, log mentah atau data peserta. Source dalam paket mengganti hostname/domain/token/UUID asli; judul lembaga dan mapping contoh dipertahankan. Gunakan repo privat untuk konfigurasi operasional sensitif. Pertimbangkan akun service Nextcloud khusus, rotasi kredensial, kontrol akses Tables dan kebijakan retensi data. Jangan jadikan seluruh database peserta sebagai share publik. Pastikan data consent tidak diisi otomatis tanpa persetujuan.

Publikasikan folder ini setelah review. Contoh dengan git:

```bash
git init
git add README.md scripts theme .gitignore
git diff --cached
git commit -m "docs: NCITMS registration hub operations guide"
git branch -M main
git remote add origin https://github.com/USERNAME/REPOSITORY.git
git push -u origin main
```

Buat repository di GitHub dahulu; ganti URL remote. Jangan tambahkan file operasional berisi rahasia. Tidak ada lisensi proyek yang ditetapkan dalam percakapan; pemilik repo perlu memilih lisensi sendiri sebelum mengizinkan redistribusi. Tinjau lisensi dependensi dan penggunaan nama/logo Nextcloud. Tidak ada source code Nextcloud yang disalin ke paket ini.

## 13. Hasil pengujian dan batasan

Catatan implementasi 26–27 November 2026 (ringkasan dari log, bukan salinan data peserta):

| Tahap | Bukti hasil |
|---|---|
| Audit awal | Form 1 memiliki 13 pertanyaan, 1 submission; Table 3 kosong |
| V1 sync | SID 1 → row 18; rerun SKIP; berikutnya 3/3 tersinkron lewat timer |
| Hub recovery | Admin=1, form=1; marker V3.0 lokal/publik; service Hub/portal/tunnel/timer aktif |
| Tema | Pengguna melaporkan lebih menarik; footer HP diperbaiki dan dikonfirmasi OK |
| Perubahan Forms | QID 21 ditambahkan; V1 menolak perubahan struktur |
| V2 apply | CID 36 dibuat; SID 4 → row 21, SID 5 → row 22; audit 5/5, tindakan tersisa 0 |
| V2 otomatis | SID 6 → row 23 lewat timer pukul 01:04:42 WIB, `CONFLICT=0 BLOCKED=0 UNSUPPORTED=0` |

Uji yang masih dibutuhkan: semua perubahan nama/opsi/tipe, custom views, kegagalan koneksi/pemulihan pending, reboot, backup-restore, multi-user dan beban produksi. Timer aktif bukan jaminan bahwa semua job berhasil; monitor result dan log. V2 hanya satu Form ID → Table ID. Roadmap: multi-form/multi-table mapping dari dashboard, akun management per peran, notifikasi gagal, dashboard statistik, kredensial API terbatas, optimasi origin internal, dan pencatatan persetujuan yang lebih lengkap.

### Referensi resmi untuk pemeliharaan

- Nextcloud Snap: https://github.com/nextcloud-snap/nextcloud-snap
- Nextcloud Forms: https://github.com/nextcloud/forms
- Nextcloud Tables: https://github.com/nextcloud/tables
- Custom CSS: https://apps.nextcloud.com/apps/theming_customcss
- Cloudflare Tunnel: https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/
- Nextcloud admin manual: https://docs.nextcloud.com/server/latest/admin_manual/

Tautan di atas adalah rujukan untuk pemeriksaan versi dan pemeliharaan berikutnya; dokumentasi ini tidak menyatakan semua versi terbaru telah diuji.

### Validasi paket dokumentasi

Salinan skrip Bash telah diperiksa dengan `bash -n` dan Python (termasuk blok heredoc) dengan parser AST. Tautan relatif README telah diperiksa. Paket yang sudah disanitasi dan contoh konfigurasi host baru belum dijalankan pada server produksi; log keberhasilan merujuk pada versi asli yang dipakai dalam percakapan.
