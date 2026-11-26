# Analisa dan Troubleshooting Nextcloud Office (Collabora)

> Runbook administrator untuk kegagalan membuka Excel, Word, PowerPoint dan dokumen ODF pada Nextcloud Snap dengan Collabora Built-in CODE, Cloudflare Tunnel dan Proxmox.

| Metadata | Keterangan |
|---|---|
| Versi dokumen | 1.0.0 |
| Tanggal studi kasus | 26 November 2026 |
| Lingkup | Nextcloud Snap, bukan Docker/AIO |
| Versi saat insiden | Nextcloud 35.0.3 (35.0.3.2), richdocuments 12.0.2, richdocumentscode 26.4.603 |
| Status insiden | Pembukaan Excel berhasil kembali setelah timeout 60 detik; stabilitas jangka panjang belum terbukti |
| Perubahan terakhir | Movie Preview Provider dinonaktifkan sementara untuk pengujian A/B; hasil A/B belum tersedia |
| Keamanan publikasi | Domain, hostname, alamat jaringan, nama akun, nama file asli dan token produksi tidak disertakan |

Dokumen ini merupakan pendamping dokumentasi audit dan optimalisasi Nextcloud. Tujuannya bukan sekadar membuat Office berfungsi kembali, tetapi membedakan pemulihan sementara dari perbaikan akar masalah. Perintah contoh yang menggunakan `cloud.example.com` dan `nextcloud-vm` wajib disesuaikan secara lokal. Jangan mengunggah hasil audit mentah atau backup konfigurasi ke GitHub publik.

## Daftar isi

- [1. Ringkasan dan pertolongan pertama](#1-ringkasan-dan-pertolongan-pertama)
- [2. Arsitektur dan alur pemuatan dokumen](#2-arsitektur-dan-alur-pemuatan-dokumen)
- [3. Gejala dan klasifikasi gangguan](#3-gejala-dan-klasifikasi-gangguan)
- [4. Aturan keselamatan](#4-aturan-keselamatan)
- [5. Audit dasar dan konektivitas](#5-audit-dasar-dan-konektivitas)
- [6. Audit log dan browser](#6-audit-log-dan-browser)
- [7. Audit CPU RAM dan penyimpanan](#7-audit-cpu-ram-dan-penyimpanan)
- [8. Pohon keputusan troubleshooting](#8-pohon-keputusan-troubleshooting)
- [9. Mitigasi timeout Office](#9-mitigasi-timeout-office)
- [10. Pengujian AB thumbnail video](#10-pengujian-ab-thumbnail-video)
- [11. Troubleshooting WOPI dan Cloudflare](#11-troubleshooting-wopi-dan-cloudflare)
- [12. Troubleshooting file dan hak akses](#12-troubleshooting-file-dan-hak-akses)
- [13. Pemulihan CODE dan PHP-FPM](#13-pemulihan-code-dan-php-fpm)
- [14. Studi kasus insiden 26 November 2026](#14-studi-kasus-insiden-26-november-2026)
- [15. Validasi pemulihan dan kriteria selesai](#15-validasi-pemulihan-dan-kriteria-selesai)
- [16. Pencegahan dan solusi jangka panjang](#16-pencegahan-dan-solusi-jangka-panjang)
- [17. Backup rollback dan catatan insiden](#17-backup-rollback-dan-catatan-insiden)
- [18. Referensi teknis](#18-referensi-teknis)

## 1. Ringkasan dan pertolongan pertama

Saat pengguna mendapatkan pesan **Pemuatan dokumen gagal / Gagal memuat Nextcloud Office (Collabora)**, jangan langsung menyimpulkan bahwa file rusak, aplikasi harus diinstal ulang atau WOPI harus direset.

| Urutan | Tindakan | Jenis |
|---|---|---|
| 1 | Catat waktu kejadian (UTC dan lokal), tipe dokumen dan pengguna terdampak | Observasi |
| 2 | Uji satu XLSX baru dan satu DOCX baru berukuran kecil, bukan dokumen penting | Observasi |
| 3 | Periksa Nextcloud, CODE, discovery internal/lokal/publik dan capabilities | Audit |
| 4 | Periksa PSI, disk, RAM, swap, log dan DevTools selama error | Audit |
| 5 | Pilih satu perubahan berdasarkan bukti | Mitigasi |
| 6 | Jika timeout frontend relevan, backup dan uji nilai 60 detik | Perubahan terbatas |
| 7 | Uji buka, edit, simpan dan buka ulang | Validasi |
| 8 | Jika gangguan berulang, lakukan A/B atau eskalasi storage/WOPI | Investigasi |

Jika pengguna memiliki perubahan yang belum tersimpan, jangan menutup sesi aktif, melakukan refresh paksa atau restart sebelum mencoba menyimpan dan memastikan salinan aman. Jika perlu bekerja sementara secara lokal, unduh salinan dokumen dan koordinasikan versi dengan rekan kerja agar tidak saling menimpa.

**Kasus yang terdokumentasi:** semua endpoint discovery menghasilkan 200, tetapi disk virtual sibuk dan PSI I/O Full mencapai 41,46%. Excel dapat dibuka kembali setelah timeout frontend 60 detik. Ini membuktikan pemulihan akses pada uji tersebut, bukan membuktikan satu akar masalah tunggal.

## 2. Arsitektur dan alur pemuatan dokumen

```mermaid
flowchart TD
    B[Browser pengguna] --> CF[Cloudflare Tunnel]
    CF --> A[Apache Nextcloud Snap]
    A --> P[PHP-FPM / richdocuments]
    P --> X[Built-in CODE proxy PHP]
    X --> C[Collabora coolwsd loopback]
    C --> W[WOPI callback ke Nextcloud]
    W --> DB[(Database dan cache)]
    W --> F[(Penyimpanan dokumen)]
```

Diagram bersifat logis; jalur WOPI aktual bergantung pada URL, DNS, proxy, dan konfigurasi instance. Pada Built-in CODE studi kasus, `coolwsd` mendengarkan `127.0.0.1:9983` dan frontend CODE diproksikan melalui `extra-apps/richdocumentscode/proxy.php`. Jangan menganggap port/path ini universal untuk Collabora mandiri atau semua versi Snap.

| Komponen | Fungsi | Indikasi jika gagal |
|---|---|---|
| richdocuments | Integrasi Office, token dan endpoint WOPI | Error token, izin, konfigurasi, loading |
| richdocumentscode | Menyediakan mesin CODE bawaan | Proxy gagal, CODE tidak mulai |
| coolwsd / kit | Sesi editing dan rendering | Dokumen macet, crash atau gagal konversi |
| WOPI | Akses metadata, isi file dan penyimpanan perubahan | CheckFileInfo/GetFile/PutFile gagal |
| Apache/PHP-FPM | Menangani request Nextcloud dan proxy CODE | 500, 502, worker gagal atau antrean |
| Cloudflare Tunnel | Jalur publik ke origin | Gangguan DNS, TLS, transport atau koneksi sesi |
| Database / disk | Metadata, isi file, cache dan proses sementara | Latensi tinggi, antrean I/O, timeout |

Discovery (`/hosting/discovery`) memberikan daftar kemampuan/aksi editor; capabilities (`/hosting/capabilities`) memberikan informasi kemampuan layanan. Respons HTTP 200 adalah indikator keterjangkauan endpoint, bukan bukti bahwa dokumen dapat dibuka dan disimpan. Isi respons juga harus benar (XML discovery/JSON capabilities), bukan halaman login atau error HTML yang berstatus 200.

## 3. Gejala dan klasifikasi gangguan

| Gejala | Cabang investigasi |
|---|---|
| Seluruh XLSX dan DOCX gagal | CODE, proxy, WOPI, resource, jaringan |
| Satu file gagal, file baru normal | Ukuran, format, file rusak/terenkripsi, izin atau kompleksitas |
| Admin bisa, staff gagal | Restriksi grup, izin edit/share, akses folder, sesi akun |
| LAN bisa, domain publik gagal | Tunnel, DNS, TLS, aturan akses, transport sesi |
| Semua discovery 200, editor gagal | WOPI, request editor, transport sesi, timeout frontend, I/O |
| Dokumen terbuka tetapi tidak tersimpan | PutFile, lock, izin edit, kuota, storage read-only/penuh |
| Error saat membuka galeri dan Office bersamaan | Kompetisi resource; uji A/B yang terkontrol |

Jangan menyamakan semua kegagalan dengan timeout. Pesan frontend dapat menutupi beberapa sebab berbeda. Rekam status request dan waktu sebelum membuat perubahan.

## 4. Aturan keselamatan

- Jalankan perintah di **VM Nextcloud yang dituju**, bukan host Proxmox, VM agent atau server Nextcloud lain. VM Agent2 berada di luar lingkup perubahan dan tidak boleh dihentikan, direstart, diubah resource-nya atau disentuh.
- Gunakan shell administratif yang sah. Skrip perubahan di bawah memerlukan root dan guard hostname yang diisi manual. Guard tidak menggantikan pemeriksaan identitas server.
- Audit dahulu; jangan menjalankan `fio`, `dd` benchmark, scan seluruh file, regenerasi preview massal, `swapoff`, `drop_caches`, reset database, penghapusan file lock atau penghapusan cache sebagai tindakan pertama.
- Jangan menonaktifkan AppArmor, TLS verification, autentikasi Cloudflare atau memperluas WOPI allowlist ke semua alamat. Jangan membuka port 9983 ke Internet.
- Backup konfigurasi disimpan dengan izin root saja. Backup kecil bukan backup database dan file pengguna. Sebelum perubahan struktural, siapkan backup independen serta uji restore.
- Hindari perubahan paralel (misalnya timeout dan thumbnail sekaligus) agar hasil dapat diinterpretasikan.

## 5. Audit dasar dan konektivitas

### 5.1 Persiapan

Jalankan pada VM Nextcloud Snap. Ganti hostname dan domain sesuai inventaris privat. Jika instance memakai Collabora terpisah, sesuaikan endpoint menurut dokumentasi deployment tersebut.

```bash
hostname -s
date -u
date
snap list nextcloud
nextcloud.occ status
nextcloud.occ app:list | grep -E 'richdocuments(code|code_arm64)?:'
```

Periksa `installed: true`, `maintenance: false`, `needsDbUpgrade: false`. `app:list` memuat bagian enabled dan disabled; keberadaan nama saja tidak cukup. Periksa heading bagian terkait di output lengkap secara lokal.

### 5.2 Konfigurasi Office dan tiga jalur discovery

Skrip audit berikut tidak mengubah konfigurasi. Request discovery dapat memicu startup CODE otomatis. Output domain/config hanya untuk penggunaan internal; jangan publikasikan mentah.

```bash
(
set -u
EXPECTED_HOST='nextcloud-vm' # GANTI sesuai VM yang benar
DOMAIN='cloud.example.com' # GANTI sesuai domain Nextcloud
[[ $(hostname -s) == "$EXPECTED_HOST" && "$EXPECTED_HOST" != nextcloud-vm ]] || {
    echo 'STOP: sesuaikan hostname terlebih dahulu'; exit 1;
}
[[ "$DOMAIN" != cloud.example.com ]] || { echo 'STOP: isi domain'; exit 1; }
PROXY='/extra-apps/richdocumentscode/proxy.php'

printf '\n===== CONFIG OFFICE =====\n'
for key in timeout wopi_url public_wopi_url wopi_callback_url wopi_allowlist; do
    printf '%s: ' "$key"
    nextcloud.occ config:app:get richdocuments "$key" || true
done
printf '\n===== PROCESS DAN PORT =====\n'
ps -eo pid,ppid,stat,pcpu,pmem,etime,comm | grep -Ei 'coolwsd|forkit|kitbroker|soffice|php-fpm' || true
ss -lntp | grep ':9983' || true

probe() {
    local label=$1; shift
    printf '\n%s\n' "$label"
    curl -sS --connect-timeout 5 --max-time 20 -o /dev/null \
      -w 'HTTP=%{http_code} TYPE=%{content_type} TTFB=%{time_starttransfer}s TOTAL=%{time_total}s\n' "$@" || true
}
probe 'Internal CODE' 'http://127.0.0.1:9983/hosting/discovery'
probe 'Apache lokal' -H "Host: $DOMAIN" -H 'X-Forwarded-Proto: https' \
  "http://127.0.0.1$PROXY?req=/hosting/discovery"
probe 'Discovery publik' "https://$DOMAIN$PROXY?req=/hosting/discovery"
probe 'Capabilities publik' "https://$DOMAIN$PROXY?req=/hosting/capabilities"
)
```

Jika loopback Apache memakai port lain atau HTTPS, sesuaikan dengan konfigurasi nyata. Jangan menambahkan `-k` untuk memaksakan koneksi. `curl` tidak mengikuti redirect secara otomatis di skrip ini, sehingga 301/302 terlihat. `HTTP=000` menandakan tidak ada respons HTTP yang diterima (misalnya timeout, TLS atau koneksi gagal), bukan kode dari server.

### 5.3 Validasi tipe isi respons

Untuk memastikan endpoint publik benar-benar mengembalikan discovery/capabilities, bukan halaman HTML, gunakan Python berikut. Tidak ada token pengguna yang dibutuhkan.

```bash
DOMAIN='cloud.example.com' # GANTI
DOMAIN="$DOMAIN" python3 - <<'PY'
import os, json, urllib.request, xml.etree.ElementTree as ET
from urllib.parse import urlparse
host=os.environ['DOMAIN']
if host=='cloud.example.com': raise SystemExit('STOP: isi domain')
base=f'https://{host}/extra-apps/richdocumentscode/proxy.php?req='
for kind in ('discovery','capabilities'):
    try:
        with urllib.request.urlopen(base+'/hosting/'+kind, timeout=20) as r:
            body=r.read(2*1024*1024+1)
            if len(body)>2*1024*1024: raise ValueError('respons terlalu besar')
            if urlparse(r.geturl()).hostname != host: raise ValueError('redirect ke host berbeda')
            if kind=='discovery':
                root=ET.fromstring(body)
                assert root.tag.split('}')[-1]=='wopi-discovery', 'bukan XML discovery'
            else:
                assert isinstance(json.loads(body), dict), 'bukan objek JSON'
            print(kind, r.status, 'format OK')
    except Exception as e:
        print(kind, 'GAGAL:', type(e).__name__)
PY
```

| Hasil | Interpretasi |
|---|---|
| Internal gagal sebelum proxy diuji | CODE belum start atau bermasalah; periksa ulang setelah request proxy |
| Internal OK, proxy lokal gagal | Fokus PHP proxy, path aplikasi, origin dan PHP-FPM |
| Lokal OK, publik gagal | Fokus DNS, tunnel, TLS, rules, origin |
| Semua OK, Office gagal | Lanjutkan audit log, sesi editor, WOPI dan resource |

## 6. Audit log dan browser

### 6.1 Hitung kategori error tanpa membocorkan token

Contoh membaca maksimal 4 MiB terakhir dari log standar Snap. Jika file berbeda, gunakan lokasi log aktual (`nextcloud.occ config:system:get logfile`). Hasil hanya menghitung kategori, bukan menampilkan nama file, URL, user, IP atau token. Log yang terotasi atau berada di luar batas 4 MiB tidak ikut dihitung; angka nol tidak menjamin tidak ada error.

```bash
python3 - <<'PY'
import json, re
from collections import Counter
from pathlib import Path
from datetime import datetime, timedelta, timezone
p=Path('/var/snap/nextcloud/current/logs/nextcloud.log')
cutoff=datetime.now(timezone.utc)-timedelta(minutes=30)
patterns={
    'Timeout':r'timeout|timed out|curl error 28',
    'WOPI CheckFileInfo':r'checkfileinfo',
    'WOPI GetFile':r'getfile', 'WOPI PutFile':r'putfile',
    'WebSocket/socket':r'websocket|socket proxy|socket connection',
    'Connection refused':r'connection refused',
    'No content':r'no content in reply',
    'Permission denied':r'permission denied',
    'HTTP 4xx/5xx':r'\b(?:400|401|403|404|429|500|502|503|504)\b',
    'Memory/fatal':r'out of memory|allowed memory size|fatal error|sigkill',
    'WOPI allowlist mention':r'allowlist|acceptable wopi host',
}
if not p.is_file(): raise SystemExit('Log standar tidak ditemukan')
counts=Counter(); parsed=0
with p.open('rb') as f:
    f.seek(max(0,p.stat().st_size-4*1024*1024))
    if f.tell(): f.readline()
    for line in f:
        try:
            obj=json.loads(line)
            t=datetime.fromisoformat(obj['time'].replace('Z','+00:00'))
            if t.tzinfo is None or t<cutoff: continue
        except (ValueError,TypeError,KeyError): continue
        parsed+=1
        s=json.dumps(obj).lower()
        if not any(x in s for x in ('richdocuments','collabora','wopi','coolwsd','php-fpm')): continue
        counts['Total terkait Office']+=1
        for k,v in patterns.items():
            if re.search(v,s): counts[k]+=1
print('Log semua aplikasi yang terurai dalam 30 menit:',parsed)
for k,v in counts.most_common(): print(k,v)
if not counts: print('Tidak ada kecocokan pada sampel; bukan jaminan bebas error.')
PY
```

Kategori dapat tumpang tindih; hit WOPI allowlist bukan bukti request ditolak. Untuk memastikan akar masalah, baca pesan spesifik secara privat dan cocokkan waktunya dengan percobaan membuka dokumen. Jangan menempelkan log mentah ke issue publik.

### 6.2 Journal layanan

```bash
# Jumlah baris yang cocok, bukan jumlah insiden unik.
journalctl -u snap.nextcloud.php-fpm.service --since '30 minutes ago' --no-pager \
  | grep -Eic 'SIGKILL|signal 9|fatal|out of memory|timeout' || true
journalctl -k --since '30 minutes ago' --no-pager \
  | grep -Eic 'out of memory|oom-kill|killed process' || true
journalctl -u cloudflared --since '30 minutes ago' --no-pager \
  | grep -Eic 'error|timeout|failed' || true
```

Periksa nama unit yang benar; beberapa instalasi Tunnel menggunakan unit lain. Cari log CODE melalui dokumentasi [1] dan lokasi aplikasi aktual. Built-in CODE tidak selalu mempunyai unit systemd `coolwsd.service` mandiri. Jika diperlukan, administrator dapat membaca log privat di server, bukan mengunggah seluruh log.

### 6.3 Browser DevTools

1. Buka file uji, tekan F12 dan pilih **Network**. Aktifkan Preserve log jika diperlukan.
2. Amati request editor, token, proxy CODE dan koneksi sesi; catat waktu, metode, kategori endpoint, HTTP status dan durasi tanpa query string.
3. Pada tab Console, cari pesan loading timeout, socket, CSP, mixed content atau frame blocked.
4. Untuk deployment yang menggunakan WebSocket langsung, periksa keberhasilan upgrade (HTTP 101). Built-in CODE juga dapat memakai transport proxy berbasis HTTP, jadi tidak adanya 101 saja bukan bukti kegagalan.
5. Jangan mengirim cookie, Authorization, access_token, request body atau file HAR mentah. Bahkan screenshot DevTools bisa memperlihatkan token di URL.

Jika Console mengindikasikan document loading timeout, pertimbangkan bagian 9. Jika 401/403, telusuri identitas dan kebijakan; jika 502/504, telusuri origin/proxy; jika CSP, cek sumber frame dan header yang sah, jangan menonaktifkan CSP global.

## 7. Audit CPU RAM dan penyimpanan

### 7.1 Memahami PSI

Linux Pressure Stall Information (PSI) mengukur waktu workload terhambat karena resource. `some` berarti setidaknya sebagian task mengalami stall; `full` berarti semua task non-idle mengalami stall secara bersamaan pada resource terkait. `avg10`, `avg60`, `avg300` merupakan rata-rata bergerak dalam persen, bukan persentase kapasitas disk atau RAM. Lihat dokumentasi kernel [4].

Untuk operasi ringan pada VM dengan HDD, batas berikut merupakan **heuristik lokal**, bukan standar universal:

| PSI I/O full avg10 | Interpretasi praktis |
|---:|---|
| < 5% | Biasanya relatif longgar; ambang lokal Auto Sharing pada VM HDD |
| 5–10% | Perlu mengamati tren dan respons pengguna |
| 10–20% | Tekanan nyata bila berulang/berkelanjutan |
| > 20% | Prioritaskan investigasi; tunda pekerjaan berat non-esensial |

CPU idle tinggi tidak berarti storage cepat. Disk virtual dapat mengalami antrean meski penggunaan CPU rendah. `MemAvailable` yang besar juga tidak menyingkirkan tekanan memory sebelumnya; cek swap-in/out dan PSI memory, bukan hanya jumlah swap terpakai.

### 7.2 Audit satu kali

```bash
free -h
swapon --show
for r in io memory cpu; do echo "===== PSI $r ====="; cat "/proc/pressure/$r"; done
df -h / /var/snap/nextcloud/common
df -i / /var/snap/nextcloud/common
DATA=$(nextcloud.occ config:system:get datadirectory)
[ -n "$DATA" ] && findmnt -T "$DATA"
vmstat 1 5
systemctl show snap.nextcloud.php-fpm.service \
  -p ActiveState -p NRestarts -p Result -p TasksCurrent -p MemoryCurrent -p MemoryPeak
CG=$(systemctl show snap.nextcloud.php-fpm.service -p ControlGroup --value)
if [ -n "$CG" ] && [ -r "/sys/fs/cgroup$CG/memory.events" ]; then
    cat "/sys/fs/cgroup$CG/memory.events"
fi
```

`memory.events` adalah counter cgroup, bukan seluruh histori kernel. Cocokkan dengan journal OOM dan waktu insiden. `MemoryCurrent` cgroup dapat mencakup cache/descendant, jangan dijumlahkan sembarangan dengan RSS proses.

### 7.3 Audit bersamaan dengan reproduksi

Gunakan terminal SSH terpisah. Jika `iostat` dan `pidstat` tersedia (paket sysstat), simpan masing-masing output terpisah agar tidak tercampur. Bila tidak tersedia, gunakan `vmstat` dan PSI; jangan memasang paket pada saat storage sedang jenuh hanya untuk audit.

```bash
(
set -u
umask 077
OUT=$(mktemp -d /root/office-audit-XXXXXXXX)
echo "Hasil privat: $OUT"
if command -v iostat >/dev/null; then
    iostat -xz -y 2 30 > "$OUT/iostat.txt" &
else
    vmstat 2 31 > "$OUT/vmstat.txt" &
fi
P1=$!
P2=''
if command -v pidstat >/dev/null; then
    pidstat -d -r -u 2 30 > "$OUT/pidstat.txt" & P2=$!
fi
for i in $(seq 1 30); do
    date -u '+%FT%TZ'
    cat /proc/pressure/io
    cat /proc/pressure/memory
    grep MemAvailable /proc/meminfo
    ps -C ffmpeg,ffprobe,coolwsd -o pid,stat,pcpu,pmem,etime || true
    sleep 2
done > "$OUT/psi.txt"
wait "$P1" || true
[ -z "$P2" ] || wait "$P2" || true
echo "Audit selesai: $OUT"
)
```

Selama 60 detik, buka satu dokumen uji dan catat detik pembukaan, waktu siap diedit, hasil penyimpanan. Tidak perlu membuka banyak dokumen sekaligus. File log hanya beberapa sampel, namun tetap harus disamarkan sebelum publikasi. `ps` adalah snapshot sehingga proses FFmpeg yang sangat singkat bisa tidak tertangkap.

| Metrik | Arti |
|---|---|
| `r_await`, `w_await` | Rata-rata waktu penyelesaian I/O termasuk antrean, ms |
| `aqu-sz` | Rata-rata panjang antrean I/O |
| `%util` | Waktu perangkat virtual/physical memiliki I/O; bukan ukuran saturasi universal untuk perangkat paralel |
| `rkB/s`, `wkB/s` | Throughput baca/tulis |
| `si`, `so` | Aktivitas swap-in/swap-out |
| `pidstat -d` | Perkiraan I/O proses yang terlihat saat sampel; writeback kernel dan I/O VM lain tidak selalu teratribusi |

Gunakan `iostat -y` untuk melewatkan laporan rata-rata sejak boot. Jangan membandingkan angka sejak boot langsung dengan sampel 1–2 detik sebagai kondisi identik. Throughput rendah dengan latensi tinggi dapat terjadi pada random I/O HDD.

### 7.4 Eskalasi ke storage fisik

Audit guest tidak membuktikan apakah disk fisik rusak atau VM lain membebani storage. Jika perlu, minta administrator Proxmox melakukan audit read-only atas storage fisik, latensi, status RAID/SMART, kapasitas thin pool, beban host, jadwal backup dan tekanan memory host. Jangan melakukan perubahan host atau VM lain dari runbook ini, khususnya Agent2. Jika perangkat memakai RAID controller, interpretasikan SMART melalui alat yang sesuai controller.

## 8. Pohon keputusan troubleshooting

```mermaid
flowchart TD
    A[Office gagal membuka dokumen] --> B{File uji lain juga gagal?}
    B -->|Tidak| F[Periksa file dan izin]
    B -->|Ya| C{Discovery internal dan proxy lokal OK?}
    C -->|Tidak| D[Audit CODE dan PHP proxy]
    C -->|Ya| E{Discovery publik OK?}
    E -->|Tidak| G[Audit tunnel DNS TLS]
    E -->|Ya| H[Audit sesi editor WOPI dan PSI]
    H --> I{Timeout frontend terindikasi?}
    I -->|Ya| J[Backup dan uji timeout 60 detik]
    I -->|Tidak| K[Periksa error spesifik sesi]
    J --> L{Buka edit simpan ulang berhasil?}
    K --> L
    L -->|Ya| M[Pulih sementara dan monitoring]
    L -->|Tidak| N[Uji AB dan eskalasi berbasis bukti]
    N --> O[Evaluasi storage dan arsitektur Office]
```

Jika terjadi korupsi data, filesystem read-only, error I/O kernel atau storage hampir penuh, hentikan pengujian yang menulis dan eskalasi pemulihan data terlebih dahulu. Jika error adalah autentikasi/otorisasi, jangan mencoba mengatasi dengan timeout lebih tinggi atau menghapus pembatasan.

## 9. Mitigasi timeout Office

### 9.1 Mengapa 60 detik dapat membantu

Pada richdocuments **v12.0.2**, `lib/AppConfig.php` menetapkan `timeout` default 15 detik. `src/view/Office.vue` menggunakan nilai timeout capabilities untuk timer pemuatan editor, dengan fallback 15.000 ms. Lihat sumber versi tepat [2] dan [3]. Ini berbeda dari timeout koneksi discovery, timeout proxy Cloudflare, TTL token, timeout konversi preview dan PHP `max_execution_time`.

Ketika I/O atau sesi dokumen lambat, waktu ekstra dapat memberi kesempatan editor selesai memuat. Ini tidak mempercepat storage, tidak mengubah batas waktu upstream, dan tidak menyelesaikan error permission, crash, DNS, WOPI atau WebSocket. Pada versi lain, verifikasi kode dan dokumentasi sebelum menerapkan.

### 9.2 Backup dan penerapan

Pastikan identitas VM, dan jalankan hanya bila gejala sesuai. Skrip menyimpan konfigurasi app secara privat serta nilai timeout sebelumnya dalam JSON terpisah, termasuk informasi apakah key sebelumnya ada.

```bash
(
set -Eeuo pipefail
umask 077
EXPECTED_HOST='nextcloud-vm' # GANTI
[[ $EUID -eq 0 && "$EXPECTED_HOST" != nextcloud-vm && $(hostname -s) == "$EXPECTED_HOST" ]] || exit 1
exec 9>/run/lock/nextcloud-office-runbook.lock
flock -n 9 || { echo 'STOP: ada operasi runbook lain'; exit 1; }
B=$(mktemp -d /root/backup-office-timeout-XXXXXXXX)
nextcloud.occ config:list richdocuments > "$B/richdocuments.json"
python3 - "$B" <<'PY'
import json,sys
from pathlib import Path
b=Path(sys.argv[1]); a=json.loads((b/'richdocuments.json').read_text())['apps']['richdocuments']
(b/'timeout.json').write_text(json.dumps({'present':'timeout' in a,'value':a.get('timeout')}))
PY
printf 'Backup: %s\n' "$B"
printf 'Timeout sebelumnya: '
nextcloud.occ config:app:get richdocuments timeout || true
if [ "$(nextcloud.occ config:app:get richdocuments timeout || true)" = 60 ]; then
    echo 'Timeout sudah 60, tidak perlu diubah'
else
    nextcloud.occ config:app:set richdocuments timeout --value=60
fi
[ "$(nextcloud.occ config:app:get richdocuments timeout)" = 60 ]
nextcloud.occ status
echo 'Timeout 60 terverifikasi. Uji dokumen baru di browser.'
)
```

Untuk insiden asli, perintah utama yang berhasil adalah:

```bash
nextcloud.occ config:app:set richdocuments timeout --value=60
nextcloud.occ config:app:get richdocuments timeout
```

Output `Config value were not updated` pada pengulangan tidak otomatis berarti error: nilai mungkin identik. Jalankan `config:app:get` untuk memastikan. Jangan mengulang perubahan bila sudah 60.

Setelah perubahan, refresh halaman Files setelah menyimpan sesi lain, lalu buka file uji. Tidak diperlukan restart berdasarkan insiden ini.

### 9.3 Rollback timeout

Jika sebelum perubahan key memang tidak ada (seperti insiden ini), hapus hanya key tersebut. Jika sebelumnya ada nilai eksplisit, kembalikan nilai itu. Jangan memulihkan seluruh JSON konfigurasi app secara membabi buta karena dapat menimpa perubahan lain.

```bash
(
set -e
EXPECTED_HOST='nextcloud-vm' # GANTI
B='/root/backup-office-timeout-XXXXXXXX' # GANTI dengan backup yang benar
[[ $EUID -eq 0 && "$EXPECTED_HOST" != nextcloud-vm && $(hostname -s) == "$EXPECTED_HOST" ]] || exit 1
[[ -s "$B/timeout.json" ]] || { echo 'STOP: backup tidak sesuai'; exit 1; }
[ "$(nextcloud.occ config:app:get richdocuments timeout || true)" = 60 ] || { echo 'STOP: timeout berubah sejak penerapan'; exit 1; }
python3 - "$B/timeout.json" <<'PY'
import json,sys,subprocess
s=json.load(open(sys.argv[1])); cmd=['nextcloud.occ']
if s['present']:
    v=s['value']
    if not isinstance(v,(int,str)): raise SystemExit('STOP: tipe timeout tidak dikenali')
    subprocess.run(cmd+['config:app:set','richdocuments','timeout','--value='+str(v)],check=True)
else:
    subprocess.run(cmd+['config:app:delete','richdocuments','timeout'],check=True)
PY
nextcloud.occ config:app:get richdocuments timeout || true
)
```

Backup historis yang hanya memiliki `richdocuments.json` tidak memiliki `timeout.json`; verifikasi keadaan awal dari JSON asli secara lokal. Untuk kasus historis dengan key sebelumnya kosong/tidak dikonfigurasi, perintah `nextcloud.occ config:app:delete richdocuments timeout` dapat mengembalikan default setelah dipastikan key memang tidak ada.

## 10. Pengujian AB thumbnail video

### 10.1 Tujuan dan batasan

Thumbnail Movie menggunakan FFmpeg. Meskipun concurrency preview sudah dibatasi, pembuatan preview dan Office dapat bersaing untuk I/O. Karena kenaikan PSI terjadi juga tanpa proses FFmpeg yang terlihat, jangan menetapkan thumbnail sebagai penyebab sebelum uji.

- A = Movie Provider aktif, timeout 60 detik.
- B = Movie Provider nonaktif, timeout tetap 60 detik.
- Uji file XLSX yang sama, akun dan jaringan yang sama, jam penggunaan sebanding, minimal tiga kali tiap kondisi bila beban aman.
- Catat waktu pemuatan, berhasil/gagal, PSI avg10/avg60, disk await, status request, dan jumlah sesi Office. Pertimbangkan cache hangat/dingin. Jangan menghapus cache lama untuk memaksa kondisi dingin.
- Jangan mengubah konfigurasi lain di tengah pengujian. Uji A/B observasional tidak sepenuhnya mengontrol beban VM atau pengguna lain.

### 10.2 Nonaktifkan hanya Movie Provider

Gunakan jika konfigurasi `enabledPreviewProviders` sudah ada sebagai array dan berisi Movie. Jangan menerapkan daftar provider generik yang menghilangkan provider kustom. Skrip berikut menyimpan daftar asli dan daftar B, tidak menyentuh FFmpeg atau file asli.

```bash
(
set -Eeuo pipefail
umask 077
EXPECTED_HOST='nextcloud-vm' # GANTI
[[ $EUID -eq 0 && "$EXPECTED_HOST" != nextcloud-vm && $(hostname -s) == "$EXPECTED_HOST" ]] || exit 1
exec 9>/run/lock/nextcloud-office-runbook.lock
flock -n 9 || exit 1
B=$(mktemp -d /root/backup-office-ab-XXXXXXXX)
nextcloud.occ config:list system | python3 -c '
import json,sys
p=json.load(sys.stdin)["system"].get("enabledPreviewProviders")
if not isinstance(p,list) or not all(isinstance(x,str) for x in p): sys.exit("STOP: provider bukan array eksplisit")
if "OC\\Preview\\Movie" not in p: sys.exit("STOP: Movie sudah nonaktif; jangan buat backup baru sebagai baseline")
print(json.dumps(p))
' > "$B/providers.json"
python3 - "$B/providers.json" <<'PY' > "$B/providers-ab.json"
import json,sys
p=json.load(open(sys.argv[1]))
print(json.dumps([x for x in p if x!='OC\\Preview\\Movie']))
PY
printf 'Backup: %s\n' "$B"
nextcloud.occ config:system:set enabledPreviewProviders --type=json --value="$(cat "$B/providers-ab.json")"
nextcloud.occ config:system:get enabledPreviewProviders
)
```

Dampak: pembuatan thumbnail baru melalui Movie Provider dihentikan. Thumbnail lama yang telah tersimpan dapat tetap terlihat atau perilakunya bergantung pada endpoint. Streaming video asli berbeda dari thumbnail, sehingga tidak sengaja dinonaktifkan oleh perubahan ini; tetap uji pemutaran video setelah perubahan.

### 10.3 Kembalikan provider asli setelah pengujian

Dapat digunakan baik untuk backup skrip di atas maupun backup historis yang hanya memiliki `providers.json`. Skrip menolak restore jika daftar sekarang tidak sama dengan baseline B, agar tidak menimpa perubahan lain.

```bash
(
set -Eeuo pipefail
EXPECTED_HOST='nextcloud-vm' # GANTI
B='/root/backup-office-ab-XXXXXXXX' # GANTI lokasi sebenarnya
[[ $EUID -eq 0 && "$EXPECTED_HOST" != nextcloud-vm && $(hostname -s) == "$EXPECTED_HOST" ]] || exit 1
exec 9>/run/lock/nextcloud-office-runbook.lock
flock -n 9 || exit 1
[[ -s "$B/providers.json" ]] || exit 1
nextcloud.occ config:list system | python3 -c '
import json,sys
old=json.load(open(sys.argv[1])); now=json.load(sys.stdin)["system"].get("enabledPreviewProviders")
if not isinstance(old,list) or not all(isinstance(x,str) for x in old) or "OC\\Preview\\Movie" not in old: sys.exit("STOP: backup bukan baseline A")
if now!=[x for x in old if x!="OC\\Preview\\Movie"]: sys.exit("STOP: daftar provider berubah, review manual")
print("Baseline B sesuai")
' "$B/providers.json"
nextcloud.occ config:system:set enabledPreviewProviders --type=json --value="$(cat "$B/providers.json")"
nextcloud.occ config:system:get enabledPreviewProviders
)
```

### 10.4 Lembar hasil A/B

| Kondisi | Percobaan | XLSX buka/edit/simpan | Waktu buka | PSI full avg10 puncak | Catatan |
|---|---:|---|---|---|---|
| A: Movie aktif | 1 | | | | |
| A | 2 | | | | |
| A | 3 | | | | |
| B: Movie nonaktif | 1 | | | | |
| B | 2 | | | | |
| B | 3 | | | | |

**Status terakhir studi kasus:** daftar provider B telah diterapkan dan Movie tidak terlihat dalam daftar hasil OCC. Timeout di-set ulang dan OCC melaporkan nilai tidak diperbarui karena sebelumnya telah bernilai 60 (verifikasi ulang dianjurkan). Belum ada hasil uji Office setelah perubahan B; belum dapat menyimpulkan bahwa thumbnail menyebabkan Office gagal. Setelah evaluasi, kembalikan provider jika tidak ada bukti manfaat penonaktifan atau kebutuhan stabilitas yang membenarkannya.

## 11. Troubleshooting WOPI dan Cloudflare

### 11.1 WOPI

WOPI adalah protokol yang memungkinkan editor mengambil metadata, membaca isi dokumen dan mengirim perubahan. Untuk satu sesi yang gagal, periksa keberhasilan CheckFileInfo, GetFile, operasi lock dan PutFile jika relevan. Jangan membuat ulang token secara manual atau menyalin URL bertoken ke terminal chat. Lakukan inspeksi di browser/server secara privat.

| Gejala | Pemeriksaan |
|---|---|
| 401/403 | Token kadaluarsa, izin file, pembatasan grup, allowlist WOPI dan sumber koneksi yang sah |
| 404 | Path endpoint, URL file/version, file pindah/hilang atau routing salah |
| 409 | Konflik lock atau versi; periksa sesi editor lain |
| 502/504 atau timeout | Keterjangkauan callback, proxy, beban server dan storage |
| Error acceptable WOPI host | Cocokkan host Nextcloud dengan konfigurasi host yang diizinkan di Collabora |

WOPI allowlist pada Nextcloud dan daftar host WOPI pada Collabora adalah pengamanan berbeda arah. Jangan menonaktifkan atau memperluas keduanya untuk mengatasi error tanpa memahami topologi jaringan. Nilai kosong pada audit historis bukan rekomendasi keamanan. Rujuk [1] dan [5].

### 11.2 URL yang sebelumnya berhasil

Untuk deployment Built-in CODE historis, pola URL yang telah digunakan adalah:

```text
wopi_url        = https://cloud.example.com/extra-apps/richdocumentscode/proxy.php?req=
public_wopi_url = https://cloud.example.com
```

`wopi_callback_url` tidak diisi secara eksplisit pada pemeriksaan terakhir. Pola ini hanya catatan konfigurasi instance studi kasus, **bukan template wajib**. Pada instalasi lain `public_wopi_url` dan URL callback dapat berbeda. Utamakan konfigurasi melalui panel Administration > Office, periksa tipe deployment dan dokumentasi versi, serta simpan nilai asli sebelum perubahan.

Percobaan callback loopback pada insiden sebelumnya tidak memberi solusi yang terbukti dan dikembalikan. Reset Office pernah mengosongkan URL sehingga layanan tidak dapat digunakan sampai konfigurasi yang sudah berfungsi dipulihkan. Jangan mengulang reset sebagai prosedur rutin.

Jika perubahan WOPI benar-benar diperlukan, gunakan change window, simpan `nextcloud.occ config:list richdocuments` ke direktori root privat, lalu catat nilai tiap key yang akan diubah. Gunakan `nextcloud.occ list richdocuments` dan `nextcloud.occ help richdocuments:activate-config` untuk memeriksa apakah perintah tersedia pada versi terpasang. `richdocuments:activate-config` digunakan dalam pemulihan historis setelah URL dikembalikan, bukan perintah yang perlu dijalankan untuk setiap kegagalan. Verifikasi discovery dan operasi dokumen. Rollback hanya key yang diubah, termasuk menghapus key bila sebelumnya tidak ada.

### 11.3 Cloudflare Tunnel

Jika internal/lokal sehat tetapi publik gagal, periksa hal berikut sebelum mengubah Tunnel:

- Domain benar, DNS mengarah ke Tunnel yang dimaksud, origin URL dan port sesuai.
- Sertifikat TLS, waktu sistem, aturan akses dan firewall tidak memblokir alur yang sah.
- Tidak ada aturan caching yang menyimpan endpoint editing, token, atau WOPI dinamis. Jangan membuat cache publik untuk dokumen privat.
- Jalur koneksi sesi editor sesuai mode Built-in CODE atau Collabora mandiri. Periksa status HTTP dan durasi pada DevTools.
- Cocokkan error cloudflared dengan timestamp request; log `context canceled` atau klien menutup koneksi tidak otomatis berarti Tunnel rusak.

```bash
systemctl is-active cloudflared
# Hanya jumlah baris error, untuk triage awal.
journalctl -u cloudflared --since '30 minutes ago' --no-pager \
  | grep -Eic 'error|failed|timeout' || true
# DNS domain yang benar, bukan domain contoh:
getent ahosts cloud.example.com
```

Jika perlu melihat konfigurasi Tunnel atau journal lengkap, lakukan privat. Jangan membagikan token Tunnel, file credentials JSON, konfigurasi ingress internal atau command line service yang memuat token. Jangan mematikan Cloudflare Access/WAF secara global. Referensi [6] dan [7].

## 12. Troubleshooting file dan hak akses

Jika satu dokumen gagal sementara file uji baru berhasil:

1. Unduh salinan dan buka dengan editor lokal yang kompatibel. Jangan mengunggah dokumen ke situs konversi eksternal tanpa izin.
2. Periksa jenis dan ukuran file, enkripsi/password, formula eksternal, macro, objek tertanam, banyak sheet dan kompatibilitas format. XLSX yang terbuka lokal belum tentu seluruh fiturnya didukung CODE.
3. Uji salinan dengan nama baru di folder milik akun yang sama. Jangan menimpa file asli.
4. Periksa apakah akun diberi izin lihat/edit, file berada dalam share read-only, dan apakah pengguna termasuk grup yang boleh menggunakan atau mengedit Office.
5. Jika file tidak bisa diunduh, periksa akses storage, quota, mount dan log Files sebelum menyalahkan Office.
6. Jika tidak dapat menyimpan, cek lock/sesi lain, quota, izin dan request PutFile. Jangan hapus lock dari database secara manual.

Untuk XLSX/DOCX/ODT yang tidak terenkripsi dan disimpan sebagai salinan lokal, `file` dan `unzip -t` dapat membantu mendeteksi format atau kerusakan struktur arsip. Jalankan pada salinan kecil di workstation, bukan seluruh data server. Jangan membuka macro tak dikenal.

## 13. Pemulihan CODE dan PHP-FPM

### 13.1 CODE tidak berjalan atau gagal start

- Pastikan richdocuments dan richdocumentscode benar-benar enabled dan versinya kompatibel dengan Nextcloud yang terpasang. Periksa arsitektur dan jenis paket CODE.
- Cek proses `coolwsd`, port internal, log startup, ruang temporary, izin dan error AppArmor. Built-in CODE dapat mulai sesuai permintaan proxy, sehingga proses yang belum ada sebelum request bukan otomatis kerusakan.
- Jangan `pkill -9 coolwsd`, hapus file temporary massal, atau menjalankan CODE sebagai daemon publik. Jika restart akhirnya diperlukan, pastikan sesi editing telah disimpan dan ditutup, backup tersedia, dan ikuti prosedur yang sesuai versi paket.
- Update aplikasi dilakukan terjadwal dengan pemeriksaan kompatibilitas dan backup, bukan sekadar karena ada versi terbaru. Pada kejadian historis, CODE pernah diperbarui dari 26.4.602 ke 26.4.603; masalah kemudian muncul lagi, sehingga update saja bukan bukti perbaikan permanen.

### 13.2 PHP-FPM mengalami SIGKILL atau restart

Periksa journal PHP-FPM, kernel OOM, cgroup memory.events, PSI memory, penggunaan swap serta proses selama kejadian. SIGKILL dapat berasal dari beberapa penyebab dan tidak otomatis merupakan OOM. Counter OOM nol pada cgroup tidak membuktikan tidak pernah ada kill dari luar cgroup atau di host.

Jangan menaikkan `pm.max_children` atau memory limit global tanpa analisis; banyak worker dapat memperberat RAM dan I/O. File konfigurasi dalam `/snap/nextcloud/<revision>/` bersifat read-only dan bukan lokasi yang tepat untuk patch permanen. Gunakan opsi Snap yang benar-benar tersedia dan terdokumentasi pada versi itu.

Jika ada kebutuhan restart PHP-FPM yang telah disetujui, terlebih dahulu verifikasi nama unit dan pastikan tidak ada sesi edit/upload aktif. Restart layanan tersebut dapat mengganggu semua request Nextcloud; runbook ini sengaja tidak mengotomatisasi restart. Tidak ada restart yang diperlukan untuk mitigasi timeout historis.

### 13.3 Jangan lakukan operasi pemulihan destruktif

Jangan uninstall Office, reset DB, hapus cache/appdata, `snap revert`, repair atau upgrade database secara spekulatif. Operasi semacam ini membutuhkan analisis terpisah, backup independen, pengujian restore dan change window. Jika terdapat indikasi kerusakan disk, utamakan keselamatan data daripada mencoba berulang kali membuka dokumen.

## 14. Studi kasus insiden 26 November 2026

### 14.1 Lingkungan dan kronologi

Contoh diambil dari VM Nextcloud organisasi pelatihan (server B). Nama perusahaan, akun, domain produksi, IP dan PID tidak dicantumkan. Server B menggunakan Nextcloud Snap 35.0.3 pada Linux guest 12 vCPU, RAM 7,2 GiB dan swap 3,8 GiB, dengan storage virtual di Proxmox berbasis HDD. Server A yang terpisah telah memiliki konfigurasi thumbnail serupa dan bukan sasaran tindakan insiden ini.

| Waktu UTC | WIB (UTC+7) | Kejadian |
|---|---|---|
| Sebelumnya | Sebelumnya | Office pernah gagal intermiten; CODE diperbarui, percobaan callback/reset dipulihkan dan dokumen kembali bisa dibuka |
| 12:14–12:17 | 19:14–19:17 | FFmpeg static berhasil diuji, provider Movie kemudian diaktifkan dengan concurrency 1/2 |
| 12:18 | 19:18 | PSI I/O Full sempat mencapai 15,31%; FFmpeg tidak terlihat pada snapshot lima detik |
| 12:19–12:20 | 19:19–19:20 | PSI mereda sekitar 1,92%; sampling disk tidak menangkap sumber lonjakan |
| Sekitar 13:04 | Sekitar 20:04 | Pengguna melaporkan Excel tidak dapat dibuka; pesan pemuatan dokumen gagal |
| 13:06 | 20:06 | Audit menunjukkan seluruh discovery/capabilities HTTP 200, PSI Full tinggi dan disk virtual sibuk |
| Sekitar 13:08 | Sekitar 20:08 | Timeout disetel menjadi 60 detik, pengguna menyatakan Excel berhasil dibuka kembali |
| Setelah itu | Setelah itu | Movie Provider dinonaktifkan untuk uji A/B, timeout tetap 60; belum ada hasil perbandingan A/B |

Waktu sebagian merupakan perkiraan dari log dan urutan laporan; bukan waktu presisi perubahan konfigurasi yang tidak tercatat. Waktu server menggunakan UTC, sedangkan pengguna menggunakan WIB.

### 14.2 Bukti saat gagal

| Pengukuran | Nilai |
|---|---:|
| Discovery internal | HTTP 200; total 0,001942 s |
| Discovery melalui Apache lokal | HTTP 200; total 0,007000 s |
| Discovery melalui domain publik | HTTP 200; total 0,215748 s |
| Capabilities publik | HTTP 200; total 0,127980 s |
| PSI I/O full avg10 / avg60 | 41,46% / 47,32% |
| PSI memory full avg10 | 3,41% |
| RAM tersedia / swap terpakai | 4,4 GiB / 1,8 GiB |
| Utilisasi disk virtual sda | 92,00–96,90% (5 sampel) |
| Utilisasi dm-0 | 93,56–99,00% (5 sampel) |
| w_await sda tertinggi | 111,93 ms |
| aqu-sz sda tertinggi | 28,28 |
| PHP-FPM | Aktif, NRestarts 0 |
| cgroup oom/oom_kill | 0 / 0 |
| Pencocokan journal kernel OOM 30 menit | 0 |
| Log terkait Office dalam sampel | 23 |
| Log menyebut allowlist WOPI | 1 |
| Baris cloudflared cocok kategori error | 6 |

Data disk virtual `sda`:

| Sampel | r/s | w/s | r_await (ms) | w_await (ms) | aqu-sz | %util |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 231,00 | 6,00 | 4,29 | 24,83 | 1,14 | 95,00 |
| 2 | 216,83 | 3,96 | 4,41 | 51,75 | 1,16 | 92,87 |
| 3 | 127,00 | 244,00 | 7,64 | 111,93 | 28,28 | 96,00 |
| 4 | 176,00 | 10,00 | 5,74 | 15,00 | 1,16 | 96,90 |
| 5 | 181,00 | 14,00 | 5,34 | 25,71 | 1,33 | 92,00 |

### 14.3 Bukti setelah timeout disetel 60 detik

- OCC mengonfirmasi nilai `60` dan status Nextcloud sehat secara administratif (`maintenance: false`, `needsDbUpgrade: false`). Pengguna mengonfirmasi Excel dapat dibuka kembali.
- Pengukuran PSI full avg10 yang terlihat dalam log pascaperubahan: 3,17; 3,50; 3,41; 5,15; 7,11; 5,82; 4,77; 4,08; 3,89; 3,54; 5,44; 9,20; 7,53 persen. Ini adalah 13 nilai yang dapat dibaca dari log, bukan jaminan seluruh puncak periode.
- RAM tersedia pada sampel tersebut sekitar 4,3–4,4 GiB. Proses CODE terlihat berjalan. FFmpeg tidak terlihat pada snapshot, tetapi proses singkat dapat luput.
- Disk masih mengalami lonjakan sesaat. Salah satu sampel menunjukkan w_await 86,18 ms walaupun utilisasi pada sampel tersebut lebih rendah. Karena itu, keberhasilan sekali tidak berarti storage sudah optimal.

### 14.4 Root Cause Analysis (RCA)

| Hipotesis | Bukti yang mendukung | Bukti yang membatasi | Kesimpulan |
|---|---|---|---|
| Timeout frontend terlalu singkat terhadap kondisi saat gagal | Pesan sesuai mekanisme loading timeout; 60 detik diikuti pembukaan berhasil | Console error spesifik dan durasi aktual belum disimpan | Mitigasi berhasil pada uji, kontribusi timeout kuat tetapi tidak eksklusif |
| Kompetisi I/O / latensi HDD | PSI Full 41,46%, avg60 47,32%, disk sibuk dan antrean tinggi | Beban fisik host belum diukur bersamaan; PSI mereda saat perbaikan | Faktor risiko utama, penyebab spesifik belum diisolasi |
| Thumbnail video | Perubahan baru, berbagi storage dengan Office | Lonjakan terjadi juga tanpa FFmpeg terlihat; A/B belum selesai | Belum terbukti |
| WOPI atau transport sesi | Ada sebutan allowlist dan baris error cloudflared | Discovery sehat; tidak ada detail error sesi yang dikorelasikan | Masih terbuka |
| OOM pada guest/PHP-FPM | Swap terpakai meningkat | Tidak ada OOM kill tercatat pada window audit/cgroup | Tidak didukung sebagai penyebab langsung pada sampel |
| CODE mati | Pesan gagal loading | Proses dan port aktif, discovery/capabilities sukses | Tidak didukung sebagai penyebab langsung pada sampel |

**Kesimpulan RCA:** Office berhasil pulih setelah perubahan timeout, bersamaan dengan penurunan beban I/O. Belum dapat membedakan secara kausal efek timeout dari perbaikan kondisi storage atau faktor lain. Timeout tidak mengurangi latensi disk. Hindari menulis bahwa akar masalah telah selesai secara permanen.

### 14.5 Status konfigurasi terakhir

| Parameter | Status |
|---|---|
| `richdocuments timeout` | 60 detik terverifikasi sebelum perubahan A/B; set ulang melaporkan tidak diperbarui |
| `wopi_url` / `public_wopi_url` | Dipertahankan selama insiden terbaru |
| CODE | 26.4.603 |
| FFmpeg / FFprobe static | Tetap terpasang |
| `OC\\Preview\\Movie` | Dihapus sementara dari daftar provider untuk A/B |
| Provider foto / dokumen lain | Daftar non-Movie dipertahankan |
| Preview concurrency new/all | 1/2 (tidak diubah oleh A/B) |
| Preview maksimal | 1024 x 1024 (tidak diubah oleh A/B) |
| Backup timeout dan daftar provider | Dibuat; lokasi spesifik simpan di catatan privat |
| Auto Sharing / Monitoring Anggota | Tidak diubah pada insiden Office |
| Agent2 / Proxmox / server A | Tidak ada perubahan yang diperintahkan |

## 15. Validasi pemulihan dan kriteria selesai

| Uji | Target | Status studi kasus |
|---|---|---|
| Discovery internal/lokal/publik | HTTP 200 dengan payload yang sesuai | Status HTTP teruji; payload lengkap belum diperiksa pada log asli |
| Buka XLSX terdampak | Editor tampil dan dapat dibaca | Berhasil sebelum A/B |
| Buka XLSX baru dan DOCX baru | Kedua tipe berfungsi | Belum tercatat |
| Edit satu cell/kalimat, simpan, tutup, buka ulang | Perubahan tersimpan | Belum tercatat |
| Akun staff dan akun dengan akses baca saja | Izin sesuai | Belum tercatat |
| Jaringan lokal dan publik | Sesi berfungsi sesuai arsitektur | Belum tercatat |
| Uji A/B Movie | Perbandingan terkontrol dan keputusan restore | Belum selesai |
| Thumbnail/video setelah restore | Thumbnail dan streaming berfungsi | Berhasil sebelum A/B; perlu uji ulang setelah restore |
| Monitoring penggunaan normal | Tidak ada kegagalan berulang atau latensi di luar SLO lokal | Belum terbukti |
| Restore backup independen | Data dan konfigurasi dapat dipulihkan | Belum diverifikasi |

Contoh kriteria penerimaan lokal: lakukan 3 kali buka/edit/simpan ulang file uji kecil dengan akun yang berwenang; catat waktu buka aktual; observasi penggunaan normal selama satu hingga dua hari kerja; eskalasi jika timeout, kehilangan perubahan, atau lonjakan tekanan berulang. Nilai waktu respons harus disepakati dengan pengguna berdasarkan ukuran file dan kapasitas server, bukan diklaim universal.

## 16. Pencegahan dan solusi jangka panjang

| Prioritas | Tindakan | Alasan |
|---|---|---|
| P0 | Backup data dan database ke media independen; uji restore | Mengurangi risiko kehilangan data sebelum migrasi |
| P1 | Pertahankan timeout 60 selama relevan dan pantau hasil nyata | Mitigasi yang sudah membantu |
| P1 | Monitoring historis PSI, latency, swap-in/out, error Office | Menangkap gangguan intermiten |
| P1 | Selesaikan A/B Movie; pertahankan concurrency konservatif | Menguji kompetisi resource |
| P2 | Audit host dan storage fisik secara read-only oleh admin berwenang | Memisahkan guest dan masalah shared storage |
| P2 | Evaluasi SSD untuk database, OS, cache/temporary | Potensi perbaikan random I/O; perlu desain dan uji |
| P2 | Evaluasi RAM fisik dan kebijakan alokasi VM | Mengurangi tekanan memory jika memang terbukti |
| P3 | Evaluasi Collabora mandiri native pada resource terpisah | Isolasi layanan dan pengurangan ketergantungan proxy PHP |

Untuk SSD/HDD, pertimbangkan pemisahan database, sistem, cache dan temporary dari data kapasitas besar, dengan mount yang benar dan backup konsisten. Memindahkan directory Nextcloud atau appdata tidak boleh dilakukan dengan sekadar `mv` saat server aktif. Rencana migrasi harus menghitung kebutuhan kapasitas, IOPS, downtime, ketahanan data, kompatibilitas Snap dan restore. Penambahan SSD atau RAM belum dilakukan pada kasus ini. Jangan mengubah Proxmox atau VM Agent2 dari panduan ini.

Untuk Collabora mandiri, evaluasi paket native yang didukung, VM terpisah, HTTPS, WOPI allowlist yang ketat, reverse proxy, transport WebSocket, resource dan uji edit/simpan sebelum switch. Jangan membuka server Office internal langsung ke Internet tanpa desain keamanan. Mengganti deployment dapat membantu isolasi, tetapi bukan jaminan penyelesaian bottleneck bila storage fisik tetap sama.

Gunakan indikator monitoring sebagai sinyal, bukan auto-restart. Pengingat saat PSI tinggi atau Office gagal harus dibatasi frekuensinya dan tidak menyimpan isi dokumen maupun token. Jangan menjalankan probe berat atau membuka banyak sesi buatan pada storage yang sedang jenuh.

## 17. Backup rollback dan catatan insiden

### 17.1 Standar backup perubahan

| Perubahan | Backup minimal | Rollback |
|---|---|---|
| Timeout | JSON konfigurasi app dan keadaan key sebelumnya | Set nilai awal atau hapus key bila awalnya tidak ada |
| Movie Provider | Daftar JSON lengkap provider sebelum A/B | Restore array asli setelah validasi tidak ada drift |
| WOPI | Nilai individual tiap key dan konfigurasi app privat | Restore key yang diubah, verifikasi sesi |
| Update CODE/Nextcloud | Backup konsisten data, database, konfigurasi dan prosedur restore yang diuji | Rencana khusus versi; jangan menganggap downgrade aman |

Direktori backup `/root/backup-office-*` adalah cadangan konfigurasi lokal, bukan cadangan independen. Buat salinan aman sesuai kebijakan internal dan jangan commit ke GitHub. Jangan mengeksekusi rollback jika ada perubahan konfigurasi lain setelah backup tanpa meninjau perbedaan.

### 17.2 Template laporan insiden

```markdown
# Incident report: Nextcloud Office
- Incident ID:
- Tanggal/waktu UTC dan lokal:
- Alias server (tanpa IP/domain publik internal):
- Versi Nextcloud / richdocuments / richdocumentscode:
- Gejala dan ruang lingkup pengguna terdampak:
- Format dan ukuran file uji (tanpa nama asli):
- Discovery internal / lokal / publik (status, TTFB, total):
- Kategori error WOPI / proxy / browser:
- PSI I/O/memory, disk await dan utilisasi:
- RAM tersedia dan swap-in/out:
- Hipotesis dan bukti yang bertentangan:
- Perubahan yang dilakukan (nilai sebelum/sesudah):
- Lokasi backup (catatan privat):
- Hasil buka/edit/simpan/buka ulang:
- Hasil A/B dan status restore:
- Status: investigasi / mitigasi / pulih sementara / selesai:
- Risiko tersisa dan tindak lanjut:
```

### 17.3 Checklist publikasi GitHub

- [ ] Tidak ada domain atau IP produksi, username, file ID, nama dokumen atau direktori backup spesifik yang sensitif.
- [ ] Tidak ada WOPI access_token, cookie, Authorization, credentials Cloudflare, password database atau secret dari config.php.
- [ ] Tidak ada file HAR, dump database, journal mentah atau screenshot yang belum diperiksa.
- [ ] Semua perintah mutasi menggunakan placeholder dan guard host.
- [ ] Bedakan hasil pengujian nyata dan rekomendasi yang belum diterapkan.
- [ ] Jika token pernah terunggah, hapus dari histori publik dan rotasi/revoke sesuai jenis token; penghapusan commit saja tidak cukup.

## 18. Referensi teknis

Referensi di bawah digunakan untuk interpretasi teknis. Studi kasus berasal dari log terminal dan konfirmasi administrator tanggal 26 November 2026; log mentah tidak dilampirkan demi privasi.

1. Nextcloud Administration Manual — [Office troubleshooting](https://docs.nextcloud.com/server/stable/admin_manual/office/troubleshooting.html).
2. Nextcloud Richdocuments v12.0.2 — [AppConfig.php](https://github.com/nextcloud/richdocuments/blob/v12.0.2/lib/AppConfig.php), default timeout dan konfigurasi aplikasi.
3. Nextcloud Richdocuments v12.0.2 — [Office.vue](https://github.com/nextcloud/richdocuments/blob/v12.0.2/src/view/Office.vue), implementasi timer frontend dan status pemuatan dokumen.
4. Linux Kernel Documentation — [Pressure Stall Information](https://kernel.org/doc/html/v6.0/accounting/psi.html).
5. Nextcloud Administration Manual — [Office configuration](https://docs.nextcloud.com/server/stable/admin_manual/office/configuration.html).
6. Cloudflare — [Cloudflare Tunnel documentation](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/).
7. Cloudflare — [WebSockets](https://developers.cloudflare.com/network/websockets/).
8. Nextcloud — [OCC command documentation](https://docs.nextcloud.com/server/stable/admin_manual/occ_command.html).
9. Nextcloud Snap — [Repository dan dokumentasi](https://github.com/nextcloud-snap/nextcloud-snap).
10. Collabora Online — [Installation and configuration documentation](https://sdk.collaboraonline.com/docs/installation/).
11. Sysstat — dokumentasi `man iostat`, `man pidstat` dan [repository](https://github.com/sysstat/sysstat).

---

**Catatan pemeliharaan:** Perintah audit dan mitigasi disusun dari lingkungan kasus asli, kemudian digeneralisasi. Skrip baru yang memakai placeholder, backup terstruktur, guard tambahan dan audit terpisah harus ditinjau serta diuji pada staging sebelum digunakan pada produksi. Runbook bukan bukti bahwa seluruh cabang pemulihan telah diuji. Status terakhir: Office pulih pada uji pembukaan, Movie Provider sementara nonaktif, hasil A/B dan stabilitas jangka panjang masih terbuka.
