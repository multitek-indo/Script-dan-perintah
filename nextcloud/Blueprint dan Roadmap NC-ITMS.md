# Blueprint dan Roadmap NC-ITMS

> **Nextcloud Integrated Training Management System**  
> LPK Eka Mulya & Multitek  
> Versi dokumen: **1.0.0-draft** · 26 November 2026  
> Status: **Usulan arsitektur dan rencana proyek — belum diimplementasikan**

Dokumen ini adalah master brief proyek lanjutan setelah audit dan optimalisasi Nextcloud. Gunakan sebagai acuan analisis kebutuhan, pembagian pekerjaan, pengembangan aplikasi, pengujian, dokumentasi GitHub, dan persetujuan sebelum produksi. Nama modul, target kapasitas, urutan pilot, dan durasi merupakan usulan yang perlu dikonfirmasi bersama penanggung jawab kedua perusahaan. Tidak ada perintah instalasi produksi yang perlu dijalankan untuk menyelesaikan tahap blueprint ini.

## Daftar isi

1. [Ringkasan eksekutif](#01-ringkasan)
2. [Kondisi awal dan batasan](#02-baseline)
3. [Visi, tujuan, ruang lingkup](#03-scope)
4. [Profil kebutuhan kedua perusahaan](#04-profil)
5. [Arsitektur sistem](#05-arsitektur)
6. [Peran dan hak akses](#06-rbac)
7. [Katalog modul](#07-modul)
8. [Alur bisnis](#08-workflow)
9. [Struktur folder dan pengelolaan dokumen](#09-folder)
10. [Model data dan sumber kebenaran](#10-data)
11. [Rancangan aplikasi Training Manager](#11-app)
12. [Absensi, penilaian, dan sertifikat](#12-akademik)
13. [Integrasi dan otomatisasi](#13-integrasi)
14. [Keamanan, privasi, dan retensi](#14-security)
15. [Infrastruktur dan performa](#15-infra)
16. [Backup, pemulihan, dan deployment](#16-backup)
17. [Roadmap dan milestone](#17-roadmap)
18. [Backlog dan kriteria penerimaan](#18-backlog)
19. [Pengujian dan indikator keberhasilan](#19-testing)
20. [Organisasi proyek dan GitHub](#20-github)
21. [Risiko dan keputusan yang belum final](#21-risk)
22. [Project kickoff dan instruksi melanjutkan](#22-kickoff)
23. [Referensi teknis](#23-ref)

---

<a id="01-ringkasan"></a>
## 1. Ringkasan eksekutif

NC-ITMS adalah ekosistem pengelolaan training berbasis Nextcloud untuk dua perusahaan yang masing-masing mempunyai lingkungan server dan data sendiri. Tujuannya bukan mengganti seluruh sistem dalam satu kali instalasi, melainkan menyatukan pekerjaan administrasi, operasional, dokumentasi, dan evaluasi secara bertahap.

| Lapisan | Keputusan rancangan |
|---|---|
| Digital Office | Nextcloud Files, Office, Calendar, Deck, Tables dan Team Folders |
| Administrasi training awal | Forms untuk intake; Tables untuk register; persetujuan petugas |
| Pengetahuan | Collectives dan pustaka dokumen terkelola |
| Aplikasi khusus | Training Manager, hanya untuk kebutuhan yang tidak dapat ditangani aplikasi standar secara aman |
| LMS profesional | Moodle, opsional pada infrastruktur terpisah setelah lulus evaluasi kapasitas |
| Pelaporan | Ringkasan dari data yang berwenang; Analytics bila dibutuhkan |
| Model deployment | Satu basis kode, dua instalasi independen, tanpa sinkronisasi data antarlembaga secara otomatis |

**Strategi:** konfigurasi dahulu, validasi proses bisnis, baru kembangkan kode. Jangan membuat aplikasi khusus untuk fungsi yang sudah terpenuhi dengan baik dan aman oleh Nextcloud. Jangan pula memaksakan Tables atau Forms menjadi LMS, sistem ujian, atau basis data yang membutuhkan isolasi per baris tanpa verifikasi kemampuan aksesnya.

**Deliverable MVP:** staf dapat mencatat pendaftaran, memverifikasi peserta, membuat program dan kelas, menjadwalkan sesi, menyimpan modul, mencatat kehadiran, dan menghasilkan laporan sederhana. Peserta belum perlu memiliki akun Nextcloud produksi pada tahap awal.

---

<a id="02-baseline"></a>
## 2. Kondisi awal dan batasan

Baseline bersumber dari percakapan audit dan optimalisasi sebelumnya, bukan pemeriksaan langsung yang baru. Ulangi audit sebelum implementasi.

| Komponen | LPK Eka Mulya | Multitek |
|---|---|---|
| Nextcloud | Snap 35.0.3 saat audit | Snap 35.0.3 saat audit |
| RAM VM | 7,2 GiB | 11 GiB |
| Penyimpanan | Disk VM; riwayat latensi HDD tinggi pada host | Data Nextcloud melalui NFS LAN |
| Publikasi layanan | Cloudflare Tunnel | Cloudflare Tunnel |
| Akses administrasi | Tailscale/SSH | Tailscale/SSH |
| Preview video | FFmpeg static dan Movie provider; berhasil secara visual | FFmpeg static dan Movie provider; berhasil secara visual |
| Preview maksimum | 1024 × 1024 | 1024 × 1024 |
| Concurrency preview baru/total | 1/2 | 2/4 |
| Auto Sharing | v1.2; kebijakan lama lebih luas | v1.2; khusus folder `DOKUMENTASI PERUSAHAAN` |
| Pengaman PSI Auto Sharing | Full avg10 ≥5% menunda sharing baru | Full avg10 ≥10% menunda sharing baru |
| Monitoring Anggota | v1.2 terpasang | v1.2 terpasang; indexing login/logout teruji |
| Office | Dapat dibuka setelah pemulihan; uji beban belum lengkap | Terpasang; uji edit/simpan dan beban perlu diulang |
| Talk | Terpasang; panggilan eksternal belum terverifikasi | Terpasang; panggilan eksternal belum terverifikasi |
| Backup independen | Belum terverifikasi | Belum terverifikasi |

Aplikasi Files, Photos, Viewer, Office, Calendar, Deck, Tables, Notes, Contacts, Activity dan Team Folders merupakan bagian dari lingkungan yang telah dikembangkan. Inventaris aplikasi, status aktif dan versi kompatibel harus diperiksa ulang; Forms, Collectives, dan Analytics adalah kandidat tambahan, bukan asumsi telah terpasang.

### Batas keselamatan yang tidak dapat ditawar

- **Agent2 (VM 300) tidak boleh disentuh.** Tidak mengubah CPU, RAM, disk, jaringan, IOPS, service, atau melakukan restart VM tersebut.
- Tidak restart Proxmox atau VM lain; tidak menghentikan Docker yang tidak terkait.
- Tidak mengubah mount NFS, database inti, AppArmor, Snap confinement, konfigurasi Office atau tunnel tanpa persetujuan perubahan tersendiri.
- Tidak menambah Docker untuk NC-ITMS; pertahankan Nextcloud Snap.
- Tidak melakukan scan file, regenerasi thumbnail, impor data, atau perubahan hak akses secara massal tanpa staging, backup, dan persetujuan.
- Tidak menempatkan akun peserta pada grup internal `anggota`, `manager`, atau `admin`.
- Tidak mengaktifkan fitur yang meningkatkan beban server hanya karena instalasi teknis berhasil. Uji dampak operasional terlebih dahulu.

---

<a id="03-scope"></a>
## 3. Visi, tujuan, ruang lingkup

**Visi:** setiap kegiatan training memiliki jejak administrasi yang konsisten, dapat ditelusuri, terukur, dan dapat diakses oleh pihak yang berwenang dari laptop maupun HP.

Tujuan bisnis:

1. Mengurangi duplikasi pencatatan, pengiriman berkas berulang, dan pencarian dokumen manual.
2. Menghubungkan program, angkatan, peserta, instruktur, jadwal, kehadiran, hasil evaluasi, serta sertifikat melalui ID yang konsisten.
3. Mempercepat penyusunan laporan internal maupun laporan pelanggan.
4. Memisahkan data pribadi, akademik, keuangan, dan dokumen publik.
5. Mempertahankan stabilitas Nextcloud sebagai layanan operasional harian.

### Lingkup rilis

| Rilis | Termasuk | Tidak termasuk |
|---|---|---|
| MVP / v0.1 | Intake, register, jadwal, folder, absensi manual, laporan dasar | Portal peserta, otomatisasi sertifikat, LMS, pembayaran online |
| v0.2 | Deck, SOP, review dokumen, evaluasi kepuasan, laporan berkala | CRM/akuntansi lengkap, chatbot AI |
| v1.0 | Training Manager: master data, enrollment, sesi, absensi, penilaian, ekspor, RBAC dan audit | Ujian daring canggih, sertifikat kompetensi resmi tanpa otorisasi |
| v1.1+ | QR absensi, sertifikat internal dan verifikasi, integrasi terpilih | Biometrik, pengawasan invasif, otomatisasi tanpa kontrol |
| Tahap opsional | Moodle, CRM lebih lanjut, AI via API | Model AI lokal pada VM produksi saat ini |

MVP dapat selesai dengan aplikasi bawaan tanpa aplikasi kustom. Tahap lanjutan hanya disetujui setelah manfaat dan biaya perawatan terbukti.

---

<a id="04-profil"></a>
## 4. Profil kebutuhan kedua perusahaan

Kebutuhan berikut merupakan hipotesis desain berdasarkan fungsi training kedua lembaga. Validasi bidang pelatihan, jenis peserta, alur bisnis nyata, dan kewenangan sertifikasi pada kickoff; jangan mengasumsikan jenis program tertentu.

| Aspek | LPK Eka Mulya | Multitek |
|---|---|---|
| Orientasi | Administrasi peserta dan akademik | Pelatihan teknis dan proyek pelanggan |
| Objek utama | Program, angkatan, sesi, hasil belajar, alumni | Pelanggan, permintaan training, penawaran, batch, laporan |
| Registrasi | Formulir, verifikasi administrasi, penerimaan | Permintaan pelanggan dan daftar peserta per kegiatan |
| Operasional | Kurikulum, kehadiran, instruktur, evaluasi | Jadwal trainer, alat praktik, lokasi, dokumen proyek |
| Laporan | Rekap kehadiran, kelulusan, alumni | Rekap proyek, penilaian, kepuasan, status dokumen komersial |
| Sertifikat | Sertifikat internal sesuai kewenangan | Sertifikat keikutsertaan/penyelesaian sesuai kebijakan |
| Keuangan | Status administrasi pembayaran jika dibutuhkan | Referensi penawaran dan invoice; bukan buku besar akuntansi |

Kedua profil menggunakan model Program → Batch → Sesi → Enrollment. Fitur pelanggan/quotation dapat diaktifkan khusus profil Multitek. Alumni atau administrasi akademik tambahan dapat diaktifkan khusus profil Eka Mulya. Tidak membuat dua fork aplikasi hanya untuk mengganti logo atau nama kolom.

---

<a id="05-arsitektur"></a>
## 5. Arsitektur sistem

```mermaid
flowchart TB
    R[Repositori kode NC-ITMS] --> P[Build dan pengujian rilis]
    P --> A[Deployment Eka Mulya]
    P --> B[Deployment Multitek]
    subgraph EM[Instalasi independen Eka Mulya]
      A --> E[Nextcloud Snap]
      E --> EA[Forms Tables Deck Calendar Office]
      E --> ET[Training Manager opsional]
      E --> ED[(DB dan file Eka Mulya)]
    end
    subgraph MT[Instalasi independen Multitek]
      B --> M[Nextcloud Snap]
      M --> MA[Forms Tables Deck Calendar Office]
      M --> MTM[Training Manager opsional]
      M --> MD[(DB Multitek dan data NFS)]
    end
    E -. Integrasi opsional .-> EL[Moodle Eka Mulya terpisah]
    M -. Integrasi opsional .-> ML[Moodle Multitek terpisah]
```

Arsitektur memilih **dua instance**, bukan aplikasi multitenant dalam satu database. Setiap perusahaan mempunyai akun, dokumen, database, cadangan, kredensial, dan konfigurasi sendiri. GitHub digunakan untuk distribusi kode dan dokumen, bukan penyimpanan database produksi.

### Pembagian tanggung jawab

| Komponen | Tanggung jawab |
|---|---|
| Nextcloud Identity | Login, grup, sesi, identitas pengguna |
| Nextcloud Files/Team Folders | Materi dan dokumen dengan ACL |
| Forms | Intake dan survei; bukan data final sebelum verifikasi |
| Tables | Register MVP yang hanya dapat diakses petugas berwenang |
| Calendar | Agenda sesi, bukan master absensi |
| Deck | Status pekerjaan dan tugas staff, bukan master data peserta |
| Collectives | SOP, kurikulum, panduan kerja |
| Training Manager | Master transaksi training setelah migrasi disetujui |
| Analytics | Pelaporan agregat jika lolos evaluasi akses dan performa |
| Moodle | Kelas daring, tugas, bank soal, quiz, gradebook (fase opsional) |

Integrasi awal bersifat manual dan terkendali. API, webhook, maupun otomasi tidak diasumsikan tersedia hanya karena aplikasi terpasang. Setiap integrasi wajib memiliki kontrak data, autentikasi, penanganan gagal, dan uji akses.

---

<a id="06-rbac"></a>
## 6. Peran dan hak akses (RBAC)

### Grup usulan

| Grup | Fungsi |
|---|---|
| `admin` (lama) | Administrator teknis; bukan peran wajib petugas training |
| `manager` (lama) | Manajemen internal; akses training tidak otomatis |
| `anggota` (lama) | Staff internal sesuai kebijakan yang berlaku |
| `training_admin` | Pengelola program, peserta dan batch |
| `training_instruktur` | Sesi, absensi, materi dan penilaian kelas yang ditugaskan |
| `training_peserta` | Portal dan dokumen sendiri; materi kelas yang diikuti |
| `training_alumni` | Akses terbatas pada dokumen/layanan alumni jika diperlukan |
| `training_marketing` | Prospek dan pelanggan yang ditugaskan |
| `training_keuangan` | Data pembayaran/invoice yang menjadi kewenangannya |
| `training_manager` | Persetujuan akademik dan laporan yang disetujui |
| `training_auditor` | Akses baca atas audit yang ditentukan; tanpa edit |

Peran teknis dan bisnis harus dipisahkan. Superadmin infrastruktur tetap mempunyai kemampuan administrasi istimewa; hal ini bukan jaminan data tidak dapat diakses oleh pengelola infrastruktur. Catat dan batasi pemakaian hak tersebut.

### Matriks akses target aplikasi Training Manager

`RW` = baca dan tulis, `R` = baca, `S` = hanya ruang lingkup penugasan/milik sendiri, `–` = tidak diizinkan. Matriks ini adalah target aplikasi, **bukan klaim bahwa Tables dapat menerapkan seluruh pembatasan baris**.

| Objek | Admin training | Manager training | Instruktur | Peserta | Marketing | Keuangan |
|---|---|---|---|---|---|---|
| Program/batch | RW | R/approval | S/R | S/R | R terbatas | R terbatas |
| Data identitas peserta | RW | R minimum | S/R minimum | S/R sendiri | – | R minimum |
| Dokumen pribadi peserta | RW sesuai tugas | R jika disetujui | – | S/R sendiri | – | – |
| Materi | RW | R | S/RW | S/R | – | – |
| Absensi | RW | R/approval | S/RW | S/R sendiri | – | – |
| Nilai | RW sesuai tugas | R/approval | S/RW | S/R sendiri setelah publikasi | – | – |
| Sertifikat | RW proses | Approve/revoke | S/R | S/R sendiri | – | – |
| Pelanggan dan penawaran | S/R | R/approval | R minimum | – | RW | R minimum |
| Pembayaran/invoice | R status minimum | R/approval | – | R milik sendiri jika perlu | R status | RW |

**Aturan teknis:** akses ditentukan di server untuk setiap request dan setiap objek; jangan mengandalkan tombol tersembunyi di UI. Cegah akses silang antarbatch, antarperan, dan antarinstance. Ekspor, unduhan, pencarian, API, notifikasi, serta lampiran harus mengikuti kebijakan yang sama.

Untuk MVP, register Tables hanya diberikan kepada staf yang memang diizinkan melihat seluruh register tersebut. Jika instruktur harus dibatasi hanya satu kelas, gunakan register terpisah yang telah diuji atau tunda sampai Training Manager. Jangan membuka tabel master peserta kepada seluruh instruktur/peserta.

---

<a id="07-modul"></a>
## 7. Katalog modul dan prioritas

| ID | Modul | Implementasi awal | Tahap | Prioritas |
|---|---|---|---|---|
| M01 | Intake calon peserta | Forms, verifikasi manual | MVP | P0 |
| M02 | Master peserta dan alumni | Tables; kemudian Training Manager | MVP | P0 |
| M03 | Master instruktur | Tables | MVP | P0 |
| M04 | Master program dan batch | Tables | MVP | P0 |
| M05 | Jadwal sesi dan ruang | Calendar + register | MVP | P0 |
| M06 | Enrolment / daftar kelas | Tables dengan ID konsisten | MVP | P0 |
| M07 | Perpustakaan materi | Team Folders, Files | MVP | P0 |
| M08 | Absensi manual | Register petugas | MVP | P0 |
| M09 | Rekap pelaksanaan | Office / ekspor | MVP | P0 |
| M10 | Pengelolaan tugas staff | Deck | v0.2 | P1 |
| M11 | SOP dan pengetahuan | Collectives | v0.2 | P1 |
| M12 | Survei kepuasan | Forms | v0.2 | P1 |
| M13 | Pelanggan dan permintaan training | Tables, Deck | v0.2 | P1 |
| M14 | Quotation & invoice tracking | Office dan register referensi | v0.2 | P1 |
| M15 | Inventaris alat training | Tables | v0.2 | P1 |
| M16 | Penilaian teori dan praktik | Register privat; aplikasi khusus | v1.0 | P1 |
| M17 | Dashboard manajemen | Ringkasan terkontrol / Analytics | v1.0 | P1 |
| M18 | Absensi QR | Training Manager | v1.1 | P2 |
| M19 | Sertifikat internal PDF | Training Manager | v1.1 | P2 |
| M20 | Verifikasi sertifikat | Endpoint publik minimal | v1.1 | P2 |
| M21 | Portal peserta | Training Manager / Moodle | v1.1+ | P2 |
| M22 | LMS, tugas, ujian online | Moodle terpisah | Opsional | P3 |
| M23 | Asisten AI dan otomatisasi | API eksternal terkontrol | Opsional | P3 |
| M24 | Monitoring kesehatan | Dashboard admin ringan | Paralel setelah P0 keamanan | P1 |

P0 adalah penghalang peluncuran MVP; P1 meningkatkan operasi; P2 memerlukan pengembangan dan pengujian tambahan; P3 tidak menjadi komitmen rilis. M24 tidak boleh digunakan untuk mengubah atau memonitor Agent2 melalui agen baru tanpa proyek dan persetujuan tersendiri.

---

<a id="08-workflow"></a>
## 8. Alur bisnis

### 8.1 Pendaftaran dan penerimaan peserta

```mermaid
flowchart LR
 A[Formulir masuk] --> B[Verifikasi staf]
 B --> C{Lengkap dan valid?}
 C -->|Tidak| D[Perbaikan atau penolakan]
 D --> B
 C -->|Ya| E[Master peserta]
 E --> F[Enrollment ke batch]
 F --> G[Jadwal dan materi]
 G --> H[Absensi dan evaluasi]
 H --> I[Review hasil]
 I --> J[Kelulusan / penyelesaian]
 J --> K[Arsip dan sertifikat bila berhak]
```

Status pendaftaran: `submitted`, `under_review`, `needs_revision`, `accepted`, `rejected`, `withdrawn`. Penerimaan tidak otomatis menciptakan akun Nextcloud atau membuka akses dokumen. Petugas memeriksa duplikasi dan membuat ID internal peserta sebelum enrollment.

### 8.2 Proyek training komersial

Permintaan pelanggan → review kebutuhan → penawaran → persetujuan → buat batch dan jadwal → persiapan instruktur/alat → pelaksanaan → evaluasi → laporan pelanggan → administrasi penutupan.

Status proyek usulan: `request`, `quoted`, `confirmed`, `preparation`, `in_progress`, `review`, `closed`, `cancelled`. Status pembayaran dicatat secara terpisah sehingga proyek selesai tidak otomatis berarti lunas.

### 8.3 Siklus batch

`draft` → `scheduled` → `active` → `completed` → `archived`. Pembatalan dan penjadwalan ulang mempunyai alasan dan jejak audit. Batch yang sudah diarsipkan bersifat baca saja untuk petugas biasa; pembukaan ulang perlu persetujuan. Penilaian dan sertifikat tidak diterbitkan hanya karena batch mencapai status `completed`.

### 8.4 Siklus materi

Instruktur membuat materi → review isi dan lisensi → persetujuan → publikasi read-only ke folder kelas → revisi bernomor → arsip versi lama. Materi ujian, kunci jawaban dan dokumen peserta tidak berada dalam folder materi yang dapat diakses peserta.

---

<a id="09-folder"></a>
## 9. Struktur folder dan pengelolaan dokumen

Gunakan beberapa Team Folders dengan batas izin yang jelas, bukan satu folder bersama yang terbuka untuk semua. Struktur berikut bersifat logis; pemisahan dapat dilakukan sebagai beberapa Team Folders nyata setelah pengujian ACL.

```text
TRAINING - ADMIN                 [staf administrasi terbatas]
  /Pendaftaran
  /Dokumen peserta
  /Master dan laporan
TRAINING - AKADEMIK              [staf akademik]
  /Kurikulum
  /Materi sumber
  /Bank soal - privat
  /Penilaian - privat
TRAINING - KELAS                 [akses per batch]
  /BATCH-YYYY-0001
    /Materi publik kelas          [peserta read-only]
    /Dokumentasi kelas            [izin sesuai peran dan persetujuan]
TRAINING - INSTRUKTUR            [penugasan]
TRAINING - SERTIFIKASI           [penerbit berwenang]
TRAINING - KOMERSIAL             [marketing/manajemen yang berhak]
TRAINING - KEUANGAN              [keuangan saja]
TRAINING - SOP                   [read-only untuk pihak terkait]
TRAINING - ARSIP                 [retensi terkontrol]
```

Pengumpulan tugas/dokumen peserta dilakukan melalui akses privat per peserta atau File Drop yang telah diuji; tidak menggunakan satu folder tulis bersama yang memungkinkan peserta melihat berkas orang lain. File Drop publik jika dipakai harus memiliki masa berlaku, password bila sesuai, batas ukuran, dan prosedur verifikasi berkas.

Konvensi nama: `PROGRAM-YYYY-0001`, `BATCH-YYYY-0001`, `MAT-<program>-<topik>-v01.pdf`. Jangan menempatkan NIK, nomor paspor, nomor telepon, nilai atau identitas sensitif pada nama file yang muncul dalam audit log. Dokumen komersial dan keuangan memakai nomor internal. Nomor dan format sertifikat disepakati dengan lembaga masing-masing.

Folder dokumentasi perusahaan yang dibagikan otomatis bukan tempat menyimpan dokumen pribadi peserta. Auto Sharing tidak dijadikan mesin pemberian akses akademik.

---
<a id="10-data"></a>
## 10. Model data dan sumber kebenaran

### 10.1 Entitas inti

| Entitas | Kolom inti yang diusulkan | Relasi / aturan |
|---|---|---|
| Participant | `id`, `participant_code`, `name`, `contact`, `status`, `user_uid` opsional | UID tidak menjadi ID utama peserta; akun dapat belum ada |
| Instructor | `id`, `instructor_code`, `name`, `user_uid`, `expertise`, `active` | Penugasan melalui relasi batch/sesi |
| Program | `id`, `code`, `title`, `version`, `duration_hours`, `active` | Satu program memiliki banyak batch |
| Batch | `id`, `code`, `program_id`, `start_date`, `end_date`, `capacity`, `status`, `customer_id` opsional | Program dan versi kurikulum diketahui |
| Enrollment | `id`, `batch_id`, `participant_id`, `status`, `enrolled_at` | Unik per peserta/batch; riwayat status disimpan |
| Session | `id`, `batch_id`, `starts_at`, `ends_at`, `location`, `topic`, `status` | Waktu akhir lebih besar dari awal |
| Assignment | `session_id`, `instructor_id`, `role` | Membatasi akses instruktur secara eksplisit |
| Attendance | `session_id`, `enrollment_id`, `status`, `recorded_by`, `recorded_at`, `source`, `revision` | Satu rekaman aktif per sesi/enrollment; keduanya harus satu batch |
| Assessment | `id`, `batch_id`, `title`, `type`, `max_score`, `weight`, `rubric_version` | Aturan bobot dan nilai disepakati tiap program |
| Result | `assessment_id`, `enrollment_id`, `score`, `status`, `approved_by`, `published_at` | Nilai tidak tampil sebelum publikasi |
| Certificate | `id`, `enrollment_id`, `serial`, `public_token_hash`, `status`, `issued_at`, `revoked_at`, `document_ref` | Nomor unik; tidak mendaur ulang nomor yang dicabut |
| Customer | `id`, `code`, `organization_name`, `contact_ref`, `status` | Opsional khusus kebutuhan pelanggan |
| TrainingRequest | `id`, `customer_id`, `program_id`, `status`, `quotation_ref` | Penawaran bukan ledger keuangan |
| DocumentRef | `id`, `entity_type`, `entity_id`, `file_ref`, `purpose`, `classification` | Referensi file harus diotorisasi ulang saat diakses |
| AuditEvent | `id`, `actor_uid`, `action`, `entity_type`, `entity_id`, `timestamp`, `correlation_id`, `safe_change_summary` | Tidak menyimpan token, password, atau salinan lengkap dokumen sensitif |

```mermaid
erDiagram
 PROGRAM ||--o{ BATCH : has
 BATCH ||--o{ SESSION : schedules
 BATCH ||--o{ ENROLLMENT : contains
 PARTICIPANT ||--o{ ENROLLMENT : registers
 SESSION ||--o{ ASSIGNMENT : staffed_by
 INSTRUCTOR ||--o{ ASSIGNMENT : teaches
 SESSION ||--o{ ATTENDANCE : records
 ENROLLMENT ||--o{ ATTENDANCE : attends
 BATCH ||--o{ ASSESSMENT : defines
 ASSESSMENT ||--o{ RESULT : scores
 ENROLLMENT ||--o{ RESULT : receives
 ENROLLMENT ||--o{ CERTIFICATE : earns
 CUSTOMER o|--o{ BATCH : commissions
```

### 10.2 Sumber kebenaran (system of record)

| Data | MVP | Setelah v1.0 |
|---|---|---|
| Pendaftaran mentah | Forms / register intake | Intake dengan import tervalidasi |
| Peserta, batch, enrollment | Tables privat | Training Manager |
| Jadwal | Register sesi; Calendar salinan publikasi | Training Manager; Calendar sinkronisasi terarah bila tersedia |
| Absensi/nilai | Register privat | Training Manager; nilai LMS hanya jika Moodle diaktifkan dan kontrak sinkronisasi disetujui |
| File asli | Nextcloud Files | Nextcloud Files |
| Pekerjaan staff | Deck | Deck |
| Laporan | Ekspor register | Ekspor dari sumber kebenaran |

Jangan memelihara dua master data aktif. Migrasi Tables → aplikasi menggunakan CSV UTF-8, mapping ID, validasi tipe, preview, laporan duplikasi, impor idempotent dan rekonsiliasi jumlah baris. Register lama dibuat read-only setelah cutover; perubahan pasca-cutover tidak otomatis dapat dikembalikan ke versi tabel lama. Lakukan rehearsal dengan data sintetis.

### 10.3 Aturan data

Gunakan ID internal stabil, tanggal ISO 8601, waktu sistem UTC dengan tampilan Asia/Jakarta, enum yang tervalidasi, transaksi database untuk perubahan multi-entitas, unique constraints untuk mencegah duplikasi, pagination dan indeks sesuai query. Pisahkan status pembayaran dari status akademik. Identitas legal hanya dikumpulkan jika benar-benar diperlukan; jangan memulai MVP dengan NIK/paspor atau unggahan identitas tanpa kebutuhan dan kebijakan retensi yang disetujui.

---

<a id="11-app"></a>
## 11. Rancangan aplikasi Training Manager

### 11.1 Prinsip teknis

- Nama aplikasi usulan `trainingmanager`; cek benturan App Store sebelum menetapkan ID.
- Backend PHP menggunakan framework aplikasi dan API publik `OCP` Nextcloud, database koneksi bawaan dengan query builder, mapper, dan migration resmi.
- Frontend responsif dengan komponen UI Nextcloud yang kompatibel; browser HP dan desktop menjadi target awal, bukan aplikasi native Android/iOS.
- Gunakan autentikasi Nextcloud, pemeriksaan izin per entitas, CSRF untuk request browser yang relevan, parameter query terikat, sanitasi keluaran, dan validasi server-side.
- Gunakan tabel milik aplikasi sendiri. Tidak menulis langsung ke tabel inti Nextcloud atau memodifikasi kode inti Snap.
- Background job ringan untuk batch kecil, retry terbatas, lock dan idempotency. Jangan memasang daemon tambahan sebelum kebutuhan terbukti.
- Akses dokumen melalui API Nextcloud dengan pemeriksaan izin aktual; referensi file ID bukan token akses.
- Rilis awal tanpa integrasi AI, pembayaran, atau video conferencing sebagai dependency.

### 11.2 Struktur repositori aplikasi usulan

```text
nc-itms/
  README.md
  docs/
    blueprint.md
    requirements.md
    data-dictionary.md
    access-matrix.md
    test-plan.md
    deployment.md
    rollback.md
    decisions/
  apps/trainingmanager/
    appinfo/info.xml
    appinfo/routes.php
    lib/AppInfo/
    lib/Controller/
    lib/Service/
    lib/Db/
    lib/Migration/
    lib/BackgroundJob/
    lib/Command/
    src/
    templates/
    tests/
  config/examples/
  scripts/
  CHANGELOG.md
  SECURITY.md
  LICENSE
```

Struktur aktual mengikuti generator dan dokumentasi Nextcloud versi target. Jangan menyimpan hasil build dengan kredensial atau konfigurasi server produksi dalam Git.

### 11.3 Navigasi aplikasi

Dashboard, Peserta, Instruktur, Program, Batch, Jadwal, Absensi, Penilaian, Sertifikat, Laporan, Pengaturan. Profil komersial dapat menampilkan Pelanggan dan Permintaan Training. Menu hanya muncul untuk peran relevan; API tetap memeriksa akses meskipun menu disembunyikan.

Dashboard menampilkan jumlah batch aktif, enrollment aktif, sesi akan datang, absensi yang belum diverifikasi, hasil yang belum disetujui, dan sertifikat yang perlu tindakan. Agregat dihitung dari objek yang boleh dilihat pengguna. Jangan tampilkan data contoh sebagai data nyata. Definisi metrik harus terdokumentasi.

### 11.4 Kontrak API konseptual

| Method / path relatif | Kegunaan | Syarat |
|---|---|---|
| `GET /api/v1/batches` | Daftar batch dengan pagination | Scope role dan penugasan |
| `POST /api/v1/batches` | Buat batch | Admin training |
| `GET /api/v1/batches/{id}` | Detail batch | Anggota kelas/penanggung jawab |
| `POST /api/v1/batches/{id}/enrollments` | Enrollment | Admin training, validasi duplikasi |
| `POST /api/v1/sessions/{id}/attendance` | Rekam absensi | Instruktur sesi atau petugas berwenang |
| `POST /api/v1/results/{id}/publish` | Publikasi nilai | Persetujuan sesuai matriks |
| `GET /api/v1/reports/attendance` | Ekspor ringkasan | Scope yang sama dengan data sumber |
| `GET /verify/{token}` | Verifikasi sertifikat | Token acak, rate limiting, data publik minimal |

Path di atas belum merupakan API nyata. Endpoint final ditetapkan saat pengembangan. Gunakan schema request/response, validasi status transisi, error yang konsisten dan tidak membocorkan data, serta pengujian request paralel. Ekspor CSV harus mencegah formula injection, terutama nilai yang dimulai `=`, `+`, `-`, atau `@`.

---

<a id="12-akademik"></a>
## 12. Absensi, penilaian, dan sertifikat

### Absensi manual (MVP)

Instruktur mencatat hadir, terlambat, izin, sakit atau tidak hadir untuk sesi yang ditugaskan. Status sakit tidak memerlukan detail diagnosis. Petugas memeriksa sebelum rekap. Perubahan setelah sesi ditutup memerlukan alasan, aktor, nilai lama/baru yang relevan, dan waktu. Kehadiran dan kelulusan adalah dua metrik berbeda.

### Absensi QR (v1.1)

1. Instruktur berwenang membuka sesi absensi.
2. Server membuat token acak dengan kedaluwarsa singkat (usulan 2–5 menit) dan rotasi token bila perlu.
3. Peserta login dan memindai QR melalui kamera HP.
4. Server memeriksa token, sesi aktif, enrollment, hak akses, dan aturan waktu server.
5. Transaksi menyimpan satu catatan per enrollment/sesi; pemindaian ulang tidak membuat duplikasi.
6. Instruktur meninjau dan mengonfirmasi kehadiran; koreksi diaudit.

QR bukan bukti mutlak kehadiran fisik karena dapat diteruskan. Gunakan verifikasi instruktur; hindari GPS presisi, pengenalan wajah, atau pengumpulan data invasif sebagai default. Sediakan absensi manual untuk peserta yang tidak memiliki HP atau koneksi memadai. Jangan memasukkan identitas pribadi ke payload QR.

### Penilaian

Aturan kelulusan ditentukan per program dan versi rubrik. Contoh simulasi: teori 30%, praktik 70%, kehadiran minimal 80%, nilai akhir minimal 75; **bukan kebijakan resmi kedua lembaga**. Skor dihitung dari bobot yang sudah ditetapkan sebelum evaluasi. Nilai tidak boleh terbit bila komponen wajib belum lengkap. Perubahan rumus atau ambang tidak diterapkan diam-diam pada angkatan lama.

### Sertifikat digital (v1.1)

Pembuatan PDF menggunakan template versi tertentu, nomor unik, nama, program, periode, penerbit, dan QR verifikasi. Proses penerbitan harus didahului approval. Status `draft`, `issued`, `revoked`, `superseded` dengan alasan pencabutan dan riwayat versi. Dokumen sertifikat tersimpan di lokasi privat; peserta hanya dapat mengunduh miliknya.

Halaman verifikasi publik mengungkap status, nomor, program, penerbit, dan informasi pemegang yang disetujui (misalnya nama tersamarkan). Gunakan token acak tidak mudah ditebak, bukan ID database urut. Batasi request dan cegah pengindeksan; robots/noindex tidak menggantikan pengamanan. Jangan tampilkan NIK, kontak, alamat, nilai atau dokumen asli. QR verifikasi tidak sama dengan tanda tangan elektronik tersertifikasi, dan sertifikat internal tidak sama dengan sertifikasi kompetensi resmi yang memerlukan kewenangan penerbit.

---

<a id="13-integrasi"></a>
## 13. Integrasi dan otomatisasi

| Integrasi | Rancangan | Gate |
|---|---|---|
| Forms → register | Ekspor dan verifikasi manual dahulu, import idempotent kemudian | Uji duplikasi dan hak akses respons |
| Calendar | Publikasi jadwal; peserta hanya melihat kalender kelas yang diikuti | Uji timezone dan izin |
| Deck | Board persiapan training tanpa data sensitif pada judul/kartu | Uji pembagian board |
| Collectives | SOP, modul dan panduan; akses ruang lingkup tim | Review permission dan sharing |
| Analytics | Ringkasan agregat read-only | Uji beban dan akses sumber data |
| Notifikasi | In-app dahulu; email bila SMTP tervalidasi | Tidak menaruh data sensitif dalam pesan |
| Talk | Chat/koordinasi; panggilan hanya setelah STUN/TURN dan jaringan teruji | Uji panggilan dari jaringan berbeda |
| Moodle | Repository Nextcloud melalui OAuth 2; SSO dan sinkronisasi nilai diuji sebagai pekerjaan terpisah | Kapasitas VM, izin file, backup, kontrak data |
| AI | Draft materi, pencarian SOP yang diizinkan, draft laporan anonim | Persetujuan penggunaan API, minimisasi data, review manusia |

Moodle mendukung repository Nextcloud dengan konfigurasi OAuth 2 [R8]. Ini tidak otomatis berarti single sign-on dua arah, sinkronisasi enrollment, atau sinkronisasi nilai sudah tersedia. Jangan mengandalkan Talk untuk kelas virtual sampai panggilan eksternal terbukti bekerja. Cloudflare Tunnel HTTP bukan pengganti universal TURN untuk media WebRTC.

---

<a id="14-security"></a>
## 14. Keamanan, privasi, dan retensi

### Gate keamanan utama sebelum akun peserta

1. Audit kode dan state Auto Sharing kedua server. Eka Mulya memiliki kebijakan yang lebih luas dari Multitek; rekomendasi perubahan terpisah adalah allowlist folder perusahaan yang eksplisit. Jangan membatalkan share lama secara otomatis tanpa inventaris dan persetujuan pemilik data.
2. Uji dengan akun peserta dummy yang **tidak** tergabung `anggota`, `admin`, atau `manager`. Cek grup, sharing langsung, share turun-temurun, Team Folders, Photos, pencarian dan link publik.
3. Audit Monitoring Anggota: admin dapat mempunyai cakupan audit lebih luas; manager dibatasi sesuai implementasi dan kebijakan. Audit log dapat memuat nama dokumen pribadi. Data training tidak boleh muncul di dashboard yang tidak berwenang.
4. Terapkan prinsip default-deny: akses baru ditolak hingga diberikan secara eksplisit. Setiap pengelola menggunakan akun sendiri; aktifkan MFA bagi peran sensitif jika tersedia dan tervalidasi.
5. Pisahkan grup dan ACL untuk keuangan, bank soal, data peserta, sertifikat dan materi. Nonaktifkan kemampuan reshare/delete pada akses peserta jika sesuai dan teruji.
6. Dokumentasikan pemberitahuan privasi, tujuan pengumpulan, akses, koreksi, retensi dan prosedur insiden. Verifikasi kewajiban perlindungan data Indonesia bersama pihak penanggung jawab; blueprint ini bukan penetapan kepatuhan hukum.

### Klasifikasi informasi

| Kelas | Contoh | Kontrol |
|---|---|---|
| Publik | Brosur, jadwal publik, status verifikasi minimal | Persetujuan publikasi |
| Internal | SOP, jadwal staff, materi internal | Grup organisasi yang berwenang |
| Terbatas | Kontak peserta, nilai, daftar hadir, pelanggan | Scope per tugas/kelas, audit akses |
| Sangat terbatas | Identitas resmi, dokumen kontrak/keuangan, credential | Kebutuhan nyata, ACL khusus, tidak di GitHub |

Jadwal retensi usulan: intake tidak diterima 90 hari setelah proses berakhir bila tidak ada kewajiban menyimpan, log operasional sesuai kebutuhan audit, dokumen akademik dan sertifikasi sesuai kebijakan lembaga, serta keuangan sesuai kewajiban yang berlaku. Angka 90 hari hanya usulan awal. Persetujuan retensi diperlukan sebelum otomatisasi hapus. Retensi trashbin bukan backup dan penghapusan dari aplikasi harus memperhitungkan versi, share, ekspor, dan salinan backup. Tetapkan pemilik data, prosedur legal hold dan mekanisme permintaan akses/koreksi/hapus.

### Skenario ancaman yang wajib diuji

- Peserta A mencoba membaca hasil peserta B dengan mengganti ID URL/API.
- Instruktur mengakses batch tanpa penugasan atau peserta yang sudah pindah kelas.
- Pengguna tanpa hak mengekspor tabel atau menebak tautan dokumen.
- File upload mengandung konten tidak sesuai, nama/path manipulatif atau ukuran berlebih.
- QR dipakai ulang, kedaluwarsa, diteruskan atau dipindai berkali-kali bersamaan.
- Sertifikat dicabut tetapi halaman publik masih mengembalikan status valid.
- Backup, log, token OAuth, app password, dan data uji produksi masuk ke repo publik.

---

<a id="15-infra"></a>
## 15. Infrastruktur dan performa

### Strategi sesuai kapasitas

Multitek diusulkan sebagai pilot teknis pertama karena RAM lebih longgar dan pengamatan I/O sebelumnya relatif baik. Ini bukan jaminan NFS selalu sehat. Sebelum pilot, audit NFS dan backup perlu dilengkapi. Eka Mulya tetap menjadi pilot bisnis bila kebutuhan LPK lebih mendesak; urutan final dipilih saat kickoff.

Pada Eka Mulya, beban HDD bersifat intermiten: sebelumnya PSI full avg10 sempat 42,35% ketika instalasi FFmpeg, kemudian turun dan muncul lonjakan lagi. Penyebab spesifik tidak sepenuhnya teridentifikasi. Jangan menambah LMS atau melakukan benchmark penulisan disk berat pada host yang sama. Evaluasi SSD dan kapasitas RAM/storage sebagai proyek tersendiri dengan rencana migrasi serta tanpa menyentuh Agent2.

### Batas rancangan awal (target usulan, bukan jaminan kapasitas)

| Parameter | Eka Mulya | Multitek |
|---|---:|---:|
| Preview new/all | 1/2 | 2/4 |
| Preview maksimum | 1024 × 1024 | 1024 × 1024 |
| PSI full avg10 gate perubahan terencana | <5% | <10% |
| Minimum RAM tersedia untuk job baru | 1,5 GiB | 1 GiB |
| Pilot akun aktif bersamaan | 3–5 | 5–10 |
| Batch job aplikasi | 10–25 record per iterasi, sesuaikan hasil uji | 10–25 record per iterasi, sesuaikan hasil uji |
| Video | On-demand, tanpa scan massal | On-demand, tanpa scan massal |

Ambang PSI yang sudah diterapkan pada Auto Sharing tidak otomatis mengontrol semua proses training/FFmpeg. Jika Training Manager memerlukan job berat, buat mekanisme resource guard yang sesuai, fail-closed ketika metrik tidak tersedia, dan terbukti pada Snap; jangan mengendurkan pengaman agar job selesai. Hindari menyimpan seluruh file besar dalam RAM; batasi pagination, ekspor, timeout dan konkurensi. Ekspor massal dilakukan bertahap dan dijadwalkan.

Pantau baseline idle dan saat pilot: `free -h`, `/proc/pressure/io`, `vmstat`, `iostat -xz`, `pidstat -d`, status layanan, penggunaan disk dan NFS. Periksa periode lonjakan yang sama; hasil audit setelah lonjakan tidak cukup untuk mengatribusikan penyebab. Dashboard kesehatan opsional harus ringan dan hanya mengumpulkan metrik VM Nextcloud yang disetujui; tidak membaca data Agent2.

---

<a id="16-backup"></a>
## 16. Backup, pemulihan, dan deployment

**Backup independen yang telah diuji restore adalah syarat sebelum onboarding peserta riil atau deployment aplikasi khusus.** Backup file konfigurasi dan rollback installer yang sudah ada belum mencukupi untuk melindungi data training.

### Cakupan backup

- Database Nextcloud termasuk tabel aplikasi, konfigurasi, aplikasi kustom dan versi rilis.
- File Nextcloud, appdata yang diperlukan, serta ACL/sharing yang tersimpan dalam metadata database.
- Pada Multitek: database VM dan data pada NFS harus dicadangkan secara konsisten; snapshot VM saja tidak otomatis mencadangkan data NFS.
- Pada Eka Mulya: cadangan disimpan ke tujuan independen yang cukup kapasitasnya; jangan menulis backup besar ke root VM/host tanpa perhitungan.
- Metadata sertifikat, template, riwayat audit, dokumentasi dan prosedur pemulihan.
- Enkripsi backup, akses terbatas, retensi yang disetujui, checksum, dan uji restore terisolasi.

Target awal usulan RPO ≤24 jam dan RTO ≤8 jam untuk MVP; baru dianggap terpenuhi setelah rehearsal dan disetujui pemilik layanan. Gunakan salinan independen/offsite yang sesuai kebijakan. Jangan melakukan restore ke produksi tanpa keputusan insiden dan penilaian kehilangan transaksi setelah titik backup.

### Siklus rilis

`development` → pengujian unit/integrasi → build terverifikasi → staging data sintetis → uji UAT dan restore → snapshot/backup yang sesuai → pilot produksi → review metrik → rollout.

Setiap installer wajib memiliki guard hostname/domain yang dikonfigurasi lokal, validasi versi, preflight kapasitas, dry-run jika bisa, checksum artefak, log perubahan, backup, rollback dan penguncian terhadap eksekusi ganda. Jangan menempatkan identitas produksi pada script publik. Rilis aplikasi dibuat versi tetap, bukan menjalankan kode dari branch `main` secara otomatis di produksi.

Rollback harus membedakan perubahan konfigurasi, binary aplikasi, dan migration database. Menonaktifkan aplikasi atau mengembalikan file kode tidak otomatis mengembalikan schema/data. Gunakan strategi migrasi kompatibel mundur bila memungkinkan; untuk migration destruktif, backup dan prosedur restore data teruji menjadi syarat. Catat transaksi yang terjadi sejak backup dan rencana rekonsiliasi sebelum restore.

---

<a id="17-roadmap"></a>
## 17. Roadmap dan milestone

Perkiraan di bawah adalah **alokasi kerja indikatif**, bukan jadwal pasti atau janji penyelesaian. Minggu dihitung dari kickoff setelah pemilik proses tersedia. Jika gate keamanan atau backup gagal, fase berikutnya ditunda.

| Fase | Durasi indikatif | Hasil / milestone | Gate sebelum lanjut |
|---|---|---|---|
| 0 — Discovery & readiness | 1–2 minggu | BRD, inventaris, matriks akses, rencana backup, standar data | Persetujuan kebutuhan, staging, data dummy; restore teruji sebelum data riil |
| 1 — MVP administrasi v0.1 | 2–3 minggu | Forms, Tables, Calendar, struktur folder, laporan dasar | Satu batch dummy end-to-end, tes negatif akses, UAT |
| 2 — Operasional v0.2 | 1–2 minggu | Deck, Collectives, survei, inventaris, komersial sesuai profil | Tidak ada duplikasi master; pengguna mampu menjalankan SOP |
| 3 — Training Manager v1.0 | 4–8 minggu | Aplikasi inti, RBAC, migration, absensi, penilaian, ekspor | Code review, tes keamanan, migration/restore, pilot stabil |
| 4 — QR dan sertifikat v1.1 | 2–4 minggu | QR absensi, PDF, verifikasi, revocation, portal terbatas | Uji replay, penugasan, privasi, persetujuan sertifikat |
| 5 — Evaluasi LMS | Discovery 1–2 minggu; implementasi terpisah | Keputusan Moodle, arsitektur dan sizing | Infrastruktur, biaya, izin, backup dan kebutuhan akademik |
| 6 — AI / otomasi lanjutan | Belum diestimasi | Proof of concept berbasis data dummy | Kebijakan API, privasi, evaluasi akurasi dan manfaat |

```mermaid
gantt
 title Roadmap indikatif NC-ITMS (minggu relatif dari kickoff)
 dateFormat YYYY-MM-DD
 axisFormat %d/%m
 section Fondasi
 Discovery dan readiness :a, 2026-12-01, 14d
 section MVP
 Administrasi v0.1 :b, after a, 21d
 Operasional v0.2 :c, after b, 14d
 section Aplikasi
 Training Manager v1.0 :d, after c, 56d
 QR dan sertifikat v1.1 :e, after d, 28d
 section Opsional
 Evaluasi LMS :f, after e, 14d
```

Tanggal pada diagram adalah **ilustrasi** untuk visualisasi relatif, bukan tanggal mulai yang disepakati. MVP dapat dipakai internal tanpa menunggu Training Manager, QR, sertifikat, Moodle atau AI. Prioritaskan bukti penggunaan nyata daripada menumpuk fitur.

### Fase 0 — langkah pertama yang konkret

- Tunjuk PIC proses training dan PIC teknis untuk masing-masing lembaga.
- Kumpulkan contoh formulir pendaftaran, daftar peserta, jadwal, absensi, penilaian, laporan dan sertifikat dalam bentuk anonim.
- Petakan alur aktual termasuk kasus pembatalan, pindah batch, keterlambatan, ujian susulan, penolakan dan revisi.
- Inventaris aplikasi aktif, versi, grup, share, Team Folders, penggunaan storage, backup, serta status Office/Talk.
- Buat staging atau lingkungan uji terisolasi dengan data dummy. Jangan membuat akun peserta produksi.
- Putuskan pilot, peran dan ACL, format ID, data minimum, retensi, tujuan backup serta kriteria go/no-go.

### Fase 1 — target demo end-to-end

Data dummy: satu program, satu batch, dua instruktur, lima peserta, dua sesi. Staf menerima satu form, memverifikasi, mendaftarkan peserta, membuat sesi Calendar, mempublikasikan materi yang diizinkan, mencatat absensi, dan mengekspor laporan. Uji satu peserta yang tidak terdaftar serta satu instruktur di luar penugasan. Jika Tables tidak memenuhi batas akses, MVP tetap staf-only sampai mekanisme aman tersedia.

---
<a id="18-backlog"></a>
## 18. Backlog dan kriteria penerimaan

Gunakan tabel ini sebagai sumber awal GitHub Issues. Setiap issue mencantumkan pemilik, dependensi, acceptance criteria, bukti uji, dan dampak keamanan.

| Issue | Pekerjaan | Prioritas | Dependensi | Kriteria penerimaan |
|---|---|---|---|---|
| ITMS-001 | Validasi kebutuhan kedua lembaga | P0 | — | BRD disetujui dua PIC, contoh dokumen anonim tersedia |
| ITMS-002 | Inventaris aplikasi dan resource | P0 | — | Versi, status, baseline dan kapasitas terdokumentasi |
| ITMS-003 | Audit Auto Sharing dan Monitoring Anggota | P0 | 002 | Tidak ada kebocoran akses pada akun dummy; rencana remediasi disetujui |
| ITMS-004 | Backup dan restore terisolasi | P0 | 002 | DB dan file konsisten; bukti restore dan durasi tercatat |
| ITMS-005 | Matriks grup dan ACL | P0 | 001, 003 | Tes akses positif/negatif per role lulus |
| ITMS-006 | Staging dengan data sintetis | P0 | 002 | Lingkungan uji tidak mengakses data produksi/Agent2 |
| ITMS-007 | Formulir intake | P0 | 001, 005, 006 | Submit, verifikasi, duplikasi dan izin respons lulus |
| ITMS-008 | Register peserta, program, batch dan sesi | P0 | 007 | ID stabil, validasi data dan rekap dapat dilakukan |
| ITMS-009 | Team Folders dan materi | P0 | 005, 006 | Peserta A tidak bisa membaca berkas B; materi read-only |
| ITMS-010 | Jadwal dan absensi manual | P0 | 008, 009 | Jadwal benar, satu catatan per sesi/enrollment, koreksi tercatat |
| ITMS-011 | Pilot dan laporan MVP | P0 | 004, 007–010 | UAT lulus; laporan cocok dengan data contoh; tidak ada regresi kritis |
| ITMS-012 | Deck, SOP, survei | P1 | 011 | Staff menjalankan satu alur penuh; akses terbatas sesuai tujuan |
| ITMS-013 | Register komersial dan inventaris | P1 | 011 | Hanya petugas berhak melihat pelanggan dan dokumen terkait |
| ITMS-014 | Skeleton Training Manager | P1 | 011 | App dapat diaktifkan/dinonaktifkan di staging; dependency dan versi jelas |
| ITMS-015 | Schema dan migration | P1 | 014 | Upgrade staging dan restore teruji; constraint dan indeks tersedia |
| ITMS-016 | RBAC dan master data | P1 | 015 | Endpoint, ekspor, dan lampiran lulus tes lintas peran/kelas |
| ITMS-017 | Enrollment, sesi dan absensi | P1 | 016 | State transition, constraint, koreksi dan request paralel lulus |
| ITMS-018 | Penilaian dan publikasi hasil | P1 | 017 | Rubrik versi tetap, approval, nilai sendiri, audit |
| ITMS-019 | Laporan dan dashboard | P1 | 018 | Rekap akurat, pagination, CSV aman, scope akses lulus |
| ITMS-020 | Migrasi MVP dan rilis v1.0 | P1 | 019, 004 | Import dry-run/idempotent, rekonsiliasi, rollback dan UAT |
| ITMS-021 | QR absensi | P2 | 020 | Expiry, replay, concurrency, fallback manual lulus |
| ITMS-022 | PDF dan verifikasi sertifikat | P2 | 020 | Approval, nomor unik, token acak, revocation, data publik minimal |
| ITMS-023 | Portal peserta | P2 | 003–005, 020 | Tidak ada akses lintas peserta, enrollment, share atau nilai |
| ITMS-024 | Evaluasi Moodle | P3 | 020 | Keputusan kebutuhan, sizing, biaya, keamanan dan backup |
| ITMS-025 | Monitoring kesehatan ringan | P1 | 002, 006 | Beban terukur, akses admin, riwayat bounded, tanpa Agent2 |
| ITMS-026 | Evaluasi AI | P3 | 020 | Data dummy, persetujuan API, evaluasi kualitas dan privasi |

### Definition of Done

Sebuah issue hanya dianggap selesai apabila: implementasi sesuai ruang lingkup, code/config review selesai, tes otomatis atau manual terdokumentasi, tes akses negatif lulus, migrasi dan rollback tersedia bila relevan, dokumentasi diperbarui, serta PIC menyetujui hasil. Jangan menutup issue hanya karena perintah `occ` sukses atau halaman dashboard dapat dibuka.

---

<a id="19-testing"></a>
## 19. Pengujian dan indikator keberhasilan

### Matriks UAT minimal

| ID | Skenario | Ekspektasi |
|---|---|---|
| U01 | Calon peserta submit form valid/tidak valid | Valid diterima; input tidak valid ditolak; tidak membuka respons pengguna lain |
| U02 | Admin training menerima peserta | ID unik dan enrollment benar; tidak otomatis memberikan hak admin |
| U03 | Instruktur melihat batch yang ditugaskan | Hanya batch yang diperbolehkan |
| U04 | Instruktur mencoba batch lain melalui URL/API | Ditolak tanpa bocor data |
| U05 | Peserta mencoba nilai/file peserta lain | Ditolak termasuk ekspor, share dan pencarian |
| U06 | Peserta membaca materi kelas | Berhasil sesuai enrollment; tidak boleh edit/hapus/reshare bila tidak diizinkan |
| U07 | Absensi ganda atau request simultan | Tidak muncul dua rekaman aktif untuk sesi yang sama |
| U08 | Nilai belum disetujui | Tidak tampil bagi peserta |
| U09 | Jadwal berubah | Kalender dan register konsisten; tampilan Asia/Jakarta benar |
| U10 | Export laporan | Jumlah baris/angka sesuai scope dan data uji; formula CSV tidak dijalankan |
| U11 | Akses dari HP/laptop | Form, daftar, materi, dan video dapat digunakan |
| U12 | QR expired atau enrollment salah | Ditolak dan audit minimal tercatat |
| U13 | Sertifikat dicabut | Halaman verifikasi menampilkan status dicabut; data sensitif tidak terbuka |
| U14 | Restore backup pada staging | Data dan izin dapat dipulihkan; jumlah baris/file direkonsiliasi |
| U15 | Deploy aplikasi versi baru | Tidak mengganggu Files, Photos, Office, Auto Sharing dan Monitoring Anggota |
| U16 | Gangguan resource atau job gagal | Job berhenti/menunda dengan aman; tidak membuat record ganda |
| U17 | Uji scope dua perusahaan | Tidak ada koneksi data otomatis atau kredensial silang |

### KPI usulan untuk pilot

| Indikator | Target awal | Cara ukur |
|---|---|---|
| Kelengkapan register | 100% field wajib pada data pilot | Validasi dan laporan data kosong |
| Duplikasi enrollment | 0 duplikasi aktif | Constraint dan rekonsiliasi |
| Kebocoran data | 0 skenario akses tidak sah yang berhasil | Tes negatif RBAC/ACL |
| Akurasi rekap | 100% cocok dengan kasus uji terverifikasi | Bandingkan manual dan ekspor |
| Penggunaan HP | Seluruh alur inti pilot lulus | UAT Android/iOS yang tersedia dan browser |
| Respons UI inti | Usulan p95 ≤3 detik pada beban pilot, tidak termasuk upload/video/Office | Ukur di staging dan pilot; baseline jaringan dicatat |
| Stabilitas layanan | Tidak ada regresi kritis; PSI kembali ke baseline setelah operasi | Perbandingan sebelum/sesudah dan log insiden |
| Backup | Restore lulus sesuai RPO/RTO yang disepakati | Rehearsal dan catatan durasi |
| Adopsi staff | Semua PIC pilot menyelesaikan skenario wajib tanpa bantuan teknis | UAT dan daftar pelatihan staff |

p95 adalah persentil ke-95 waktu respons, bukan rata-rata. Target performa ditinjau setelah baseline aktual. Jika beban produksi menunjukkan regresi, hentikan penambahan fitur dan lakukan analisis, bukan menaikkan concurrency secara spekulatif.

---

<a id="20-github"></a>
## 20. Organisasi proyek dan GitHub

Nama repo yang diusulkan: `nextcloud-itms` (organisasi dan lisensi belum diputuskan). Dokumen ini dapat diletakkan pada `docs/blueprint.md`. Gunakan README untuk tujuan, batasan, quick links, status release dan panduan kontribusi.

### Tata kelola

| Peran | Tanggung jawab |
|---|---|
| Sponsor/PIC perusahaan | Menentukan prioritas, anggaran, dan persetujuan go-live |
| PIC akademik/operasional | Menetapkan alur, aturan kelulusan, kebutuhan laporan, dan UAT |
| PIC data/privasi | Menyetujui data minimum, hak akses, retensi, dan prosedur insiden |
| Administrator teknis | Inventaris, backup, deployment, monitoring, rollback |
| Developer | Desain, implementasi, test, dokumentasi, perbaikan bug |
| Reviewer/UAT | Memverifikasi acceptance criteria dan risiko akses |

Satu orang boleh merangkap beberapa peran sesuai kemampuan organisasi, tetapi persetujuan perubahan sensitif sebaiknya memiliki pemeriksaan kedua. Tentukan nama penanggung jawab sebelum fase produksi.

### Board GitHub Projects

`Backlog → Ready → In Progress → Review → Testing/UAT → Approved → Done`. Tambahkan status `Blocked` untuk issue dengan dependensi atau risiko. Label: `P0-security`, `P1-operations`, `P2-enhancement`, `bug`, `docs`, `infrastructure`, `eka-mulya`, `multitek`, `shared-core`, `needs-decision`.

Gunakan tag versi (`v0.1.0`, `v0.2.0`, `v1.0.0`), changelog, release notes, checksum dan matriks kompatibilitas. Branch produksi tidak digunakan sebagai tempat eksperimen. CI menjalankan lint, unit test, build, pemeriksaan dependensi dan secret scanning sesuai fasilitas repo. CI publik tidak diberikan SSH langsung ke produksi atau akses Tailscale internal. Deployment produksi manual setelah approval.

### Repositori publik vs privat

Publik: blueprint yang telah disamarkan, kode yang memang akan dilisensikan, contoh konfigurasi dummy, panduan umum, issue tanpa data pribadi. Privat: hostname, IP, inventaris infrastruktur, backup, log asli, export peserta, dokumen kontrak, token, kredensial, private installer. Jangan commit data sensitif meskipun repo privat. Jika rahasia terlanjur masuk Git, rotasi rahasia dan lakukan remediasi history sesuai prosedur.

---

<a id="21-risk"></a>
## 21. Risiko dan keputusan yang belum final

| Risiko | Dampak | Mitigasi / keputusan |
|---|---|---|
| Auto Sharing terlalu luas | Kritis: folder pribadi peserta terbuka | Audit sebelum akun peserta; pisahkan grup; persetujuan perubahan allowlist |
| ACL Tables tidak cukup granular | Kritis: nilai/data peserta bocor | MVP staff-only; uji akses; aplikasi khusus untuk RBAC per objek |
| Backup belum teruji | Kritis: data training tidak dapat pulih | Backup independen dan rehearsal restore sebagai gate |
| HDD Eka Mulya lambat intermiten | Tinggi: Office/Photos/training melambat | Pilot bertahap, limit job, ukur baseline; evaluasi SSD terpisah |
| NFS Multitek belum diaudit penuh | Tinggi: ketergantungan storage/backup | Audit server NFS, konsistensi backup dan monitoring terpisah |
| App Store/Snap berubah | Tinggi: aplikasi tidak kompatibel | Pin versi, uji upgrade pada staging, gunakan API publik |
| AI mengirim data sensitif | Tinggi: kebocoran atau keputusan keliru | Tidak ada AI default; data dummy/minimal, persetujuan dan review |
| QR dibagikan antarpeserta | Sedang–tinggi: absensi tidak akurat | Token singkat, enrollment, deduplikasi, verifikasi instruktur |
| Sertifikat disalahartikan | Tinggi: klaim kewenangan tidak tepat | Validasi kewenangan penerbit dan redaksi sertifikat |
| Terlalu banyak fitur | Tinggi: maintenance membengkak | MVP konfigurasi dahulu, keputusan build/buy per modul |
| Integrasi Moodle gagal | Sedang: duplikasi akun/data | Uji OAuth, hak file, dan kontrak sinkronisasi secara terpisah |
| Akses VM lain terganggu | Kritis | Guard deployment; tidak mengubah Agent2/host/VM lain |

### Daftar keputusan (ADR) sebelum implementasi

| ADR | Pertanyaan | Rekomendasi awal | Status |
|---|---|---|---|
| ADR-001 | Satu instance atau dua? | Dua instance, satu codebase | Usulan diterima untuk blueprint |
| ADR-002 | Pilot pertama? | Multitek secara teknis, setelah backup dan audit NFS | Menunggu PIC |
| ADR-003 | Akun peserta sejak MVP? | Tidak; staff-only | Menunggu validasi proses |
| ADR-004 | Sistem master awal? | Tables privat, migrasi ke aplikasi bila diperlukan | Menunggu uji akses |
| ADR-005 | Retensi data? | Tentukan per jenis dokumen dan kewajiban | Belum diputuskan |
| ADR-006 | Aturan kelulusan dan sertifikat? | Per program, versi rubrik, approval | Belum diputuskan |
| ADR-007 | Apakah Moodle diperlukan? | Evaluasi setelah MVP dan kebutuhan ujian jelas | Belum diputuskan |
| ADR-008 | Hosting staging/backup? | Lingkungan terisolasi dan tujuan independen | Belum diputuskan |
| ADR-009 | Kewenangan admin/manager lama? | Jangan ubah tanpa audit dan approval | Belum diputuskan |
| ADR-010 | AI/SMTP/API eksternal? | Opt-in setelah evaluasi privasi dan konektivitas | Belum diputuskan |

---

<a id="22-kickoff"></a>
## 22. Project kickoff dan instruksi melanjutkan

### Checklist kickoff

- [ ] Nama PIC kedua perusahaan ditetapkan.
- [ ] Program pelatihan nyata, jenis peserta, dan volume kerja diketahui.
- [ ] Formulir, absensi, jadwal, laporan dan sertifikat contoh telah dianonimkan.
- [ ] Workflow aktual ditandatangani PIC.
- [ ] Inventaris aplikasi, grup, share, Team Folders dan resource diperbarui.
- [ ] Audit Auto Sharing/Monitoring Anggota serta akses calon peserta selesai.
- [ ] Tujuan backup independen disediakan dan restore terisolasi berhasil.
- [ ] Staging aman, data sintetis dan matriks uji tersedia.
- [ ] Pilot pertama dan acceptance criteria disepakati.
- [ ] Repo, lisensi, branch dan issue tracker disiapkan.
- [ ] BRD v1.0, access matrix dan data dictionary disetujui.

### Paket dokumen proyek berikutnya

1. Business Requirements Document (BRD) kedua lembaga.
2. SOP workflow dan diagram proses aktual.
3. Data Dictionary dan template data dummy.
4. Access Matrix / threat model.
5. Test Plan / UAT dan panduan backup-restore.
6. Deployment & Rollback Runbook setiap rilis.
7. Changelog dan catatan keputusan arsitektur (ADR).

### Master prompt portabel untuk melanjutkan proyek di percakapan baru

> PROYEK NC-ITMS — Nextcloud Integrated Training Management System untuk LPK Eka Mulya dan Multitek. Gunakan dokumen Blueprint dan Roadmap NC-ITMS v1.0.0-draft sebagai acuan. Kedua Nextcloud Snap berdiri sendiri; satu codebase, database dan file terpisah. Pertahankan hasil optimalisasi sebelumnya. Agent2 VM 300 tidak boleh disentuh; jangan mengubah Proxmox, VM lain, mount NFS, Docker yang tidak terkait, AppArmor atau layanan produksi tanpa persetujuan tersendiri. Mulai Fase 0 (Discovery & Readiness), bukan instalasi langsung. Audit aplikasi, hak akses, Auto Sharing dan Monitoring Anggota, backup/restore, kebutuhan bisnis serta kesiapan staging. Buat BRD dan matriks akses, identifikasi gap dan keputusan yang diperlukan. Prioritaskan MVP staff-only menggunakan Forms, Tables, Calendar, Deck, Team Folders dan aplikasi yang sudah tersedia. Training Manager, QR, sertifikat, Moodle dan AI hanya dikerjakan setelah gate fase sebelumnya lulus. Semua perubahan harus memiliki dry-run bila tersedia, backup, rollback, tes positif/negatif, dan dokumentasi Markdown GitHub. Jangan mengarang hasil audit, menyimpan kredensial di Git, atau menyatakan fitur berhasil sebelum output dan UAT membuktikannya.

### Status proyek pada penutupan blueprint

`PLANNED / NOT DEPLOYED` — dokumen ini bukan bukti aplikasi training telah terpasang. Langkah berikutnya adalah ITMS-001 sampai ITMS-006. Tidak ada perubahan server akibat pembuatan dokumen ini.

---

<a id="23-ref"></a>
## 23. Referensi teknis

Dokumentasi resmi dan App Store untuk mengecek dukungan fitur dan versi sebelum implementasi. Kompatibilitas produksi harus diverifikasi pada saat deployment; tautan `stable` dapat bergeser seiring rilis baru.

- [R1] Nextcloud App Store — [Team Folders](https://apps.nextcloud.com/apps/groupfolders): folder terkelola, izin, kuota dan advanced permissions.
- [R2] Nextcloud App Store — [Forms](https://apps.nextcloud.com/apps/forms), [Tables](https://apps.nextcloud.com/apps/tables), [Deck](https://apps.nextcloud.com/apps/deck), [Collectives](https://apps.nextcloud.com/apps/collectives), [Analytics](https://apps.nextcloud.com/apps/analytics): kandidat aplikasi; verifikasi rilis yang cocok.
- [R3] [Nextcloud Developer Manual — App development](https://docs.nextcloud.com/server/stable/developer_manual/app_development/index.html).
- [R4] [Nextcloud Developer Manual — Database access](https://docs.nextcloud.com/server/stable/developer_manual/basics/storage/database.html).
- [R5] [Nextcloud Developer Manual — Migrations](https://docs.nextcloud.com/server/stable/developer_manual/basics/storage/migrations.html).
- [R6] [Nextcloud Developer Manual — App metadata](https://docs.nextcloud.com/server/stable/developer_manual/app_development/info.html).
- [R7] [Nextcloud Server Administration Manual](https://docs.nextcloud.com/server/stable/admin_manual/).
- [R8] [MoodleDocs 5.1 — Nextcloud repository](https://docs.moodle.org/501/en/Nextcloud_repository): integrasi repository dengan layanan OAuth 2.
- [R9] [Nextcloud Snap](https://github.com/nextcloud-snap/nextcloud-snap): cek panduan operasi Snap dan batas confinement.

Referensi internal (simpan sesuai klasifikasi data): `optimalisasi dan audit nextcloud.md` — dokumentasi audit/optimalisasi sebelumnya; log audit dan pengujian thumbnail/PSI kedua server; paket skrip pendukung privat. Blueprint menggunakan hasil percakapan sebelumnya sebagai baseline, bukan sebagai verifikasi baru kondisi server.

---

**Akhir dokumen — NC-ITMS v1.0.0-draft**
