# SOP: Konfigurasi IPv6 Permanen — Ubuntu Server dan Windows CMD

**Lingkup:** Ubuntu/Debian (`sysctl`) dan Windows 10/11/Windows Server (CMD Administrator, Registry). Bagian Ubuntu didasarkan pada hasil manual di Ubuntu 26.04; petunjuk Windows mengikuti dokumentasi Microsoft dan belum diuji pada komputer pengguna.

**Pilihan aman:** Untuk Windows, Microsoft menyarankan **prioritaskan IPv4** (`0x20`) alih-alih mematikan IPv6 (`0xFF`) karena sebagian komponen Windows bergantung pada IPv6.

## A. Ubuntu / Debian — menonaktifkan IPv6 permanen

### Sebelum mulai

- Siapkan console VPS/hypervisor atau jalur pemulihan apabila SSH terputus.
- Pastikan koneksi SSH **melalui IPv4** sudah berhasil dari terminal lain.
- Periksa layanan yang bergantung pada IPv6, khususnya VPN, Tailscale, Docker, Cloudflare Tunnel, dan perangkat di jaringan.
- Jangan menganggap IPv6 menyebabkan aplikasi lambat tanpa pengujian terpisah.

### Metode A — jalankan skrip siap pakai

1. Salin `disable-ipv6-permanent.sh` ke server, misalnya ke `/root/`.
2. Jalankan:

```bash
sudo bash /root/disable-ipv6-permanent.sh
```

Skrip menyalin konfigurasi lama `99-disable-ipv6.conf` (jika ada) menjadi berkas `.bak.<timestamp>.<pid>`, kemudian menyimpan konfigurasi baru dan menerapkannya langsung. Skrip tidak melakukan reboot, tidak mengubah GRUB, dan tidak mengubah firewall.

### Metode B — tanpa mengunggah skrip

```bash
sudo tee /etc/sysctl.d/99-disable-ipv6.conf >/dev/null <<'EOF'
net.ipv6.conf.all.disable_ipv6 = 1
net.ipv6.conf.default.disable_ipv6 = 1
EOF
sudo sysctl -w net.ipv6.conf.all.disable_ipv6=1
sudo sysctl -w net.ipv6.conf.default.disable_ipv6=1
```

**Catatan:** Metode B menimpa file tersebut bila sudah ada; bila file lama perlu disimpan, buat backup dahulu. Untuk server dengan konfigurasi lama, lebih aman memakai Metode A.

### Verifikasi

```bash
sysctl net.ipv6.conf.all.disable_ipv6
sysctl net.ipv6.conf.default.disable_ipv6
ip -6 addr
ip -4 route
```

Kedua nilai `disable_ipv6` seharusnya `1`. Uji koneksi **dari luar** melalui IPv4, bukan sekadar memeriksa layanan `active`:

```bash
curl -4 -I --max-time 15 https://example.com
systemctl is-active ssh
```

Untuk sistem dengan Cloudflare/Tailscale/Docker, periksa status layanan yang dipakai dan uji koneksi nyata. Beberapa platform memakai nama layanan `sshd` alih-alih `ssh`.

### Rollback (mengaktifkan kembali IPv6)

> Jalankan dari console atau melalui SSH IPv4, dan pastikan file konfigurasi ini dibuat oleh prosedur di atas.

```bash
sudo rm -f /etc/sysctl.d/99-disable-ipv6.conf
sudo sysctl -w net.ipv6.conf.all.disable_ipv6=0
sudo sysctl -w net.ipv6.conf.default.disable_ipv6=0
sysctl net.ipv6.conf.all.disable_ipv6 net.ipv6.conf.default.disable_ipv6
```

Jika sebelumnya ada konfigurasi lain atau parameter boot seperti `ipv6.disable=1`, perintah rollback di atas **belum tentu cukup**. Audit file `/etc/sysctl.conf`, `/etc/sysctl.d/` serta parameter kernel dan lakukan reboot terencana bila perlu.

### Menguji persistensi setelah reboot (opsional, dengan akses pemulihan)

```bash
sudo reboot
```

Sesudah tersambung kembali:

```bash
sysctl net.ipv6.conf.all.disable_ipv6 net.ipv6.conf.default.disable_ipv6
ip -6 addr
```

Jika nilai berubah menjadi `0`, periksa konfigurasi yang menimpa, misalnya pengaturan jaringan lainnya dan urutan file `sysctl.d`.

### Referensi teknis

- Linux kernel `disable_ipv6`: https://www.kernel.org/doc/html/latest/networking/ip-sysctl.html
- Ubuntu `sysctl.d(5)`: https://manpages.ubuntu.com/manpages/resolute/man5/sysctl.d.5.html

**Catatan:** menonaktifkan IPv6 pada host Linux tidak otomatis memaksa browser pengguna atau layanan Cloudflare publik menggunakan IPv4. Gunakan pengujian terpisah untuk hal tersebut.

---

## B. Windows CMD — IPv6 nonaktif permanen atau IPv4 diprioritaskan

**Berlaku untuk:** Windows 10, Windows 11, dan Windows Server modern. Semua perintah di bawah harus dijalankan melalui **Command Prompt → Run as Administrator**.

### Skrip otomatis Windows (opsional)

File `disable-ipv6-windows.cmd` bisa dijalankan dari Windows melalui **Run as Administrator**. Skrip membuat backup key Registry (jika belum ada), meminta konfirmasi `YA`, mengubah `DisabledComponents` menjadi `0xFF`, dan **tidak langsung me-restart** Windows. Bila hanya ingin memprioritaskan IPv4, **jangan jalankan skrip ini**; gunakan Metode B1.

### Sebelum mengubah pengaturan

1. Pastikan komputer masih dapat diakses melalui **IPv4**; jika melalui Remote Desktop/Tailscale/VPN, sediakan akses console atau cara pemulihan alternatif.
2. Jangan mengubah perangkat yang menggunakan Active Directory, failover cluster, Exchange, atau kebutuhan IPv6 khusus tanpa evaluasi lebih dahulu.
3. **Backup Registry lebih dulu:**

```bat
reg export "HKLM\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters" "%USERPROFILE%\Tcpip6-Parameters-backup.reg" /y
```

Simpan berkas `Tcpip6-Parameters-backup.reg` di lokasi aman. Jika sebelumnya ada nilai `DisabledComponents` khusus, catat nilai awal dengan `reg query` sebelum mengubahnya.

### Metode B1 — direkomendasikan: utamakan IPv4, pertahankan IPv6

```bat
reg add "HKLM\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters" /v DisabledComponents /t REG_DWORD /d 0x20 /f
```

**Arti:** Windows mengutamakan alamat IPv4 pada pemilihan alamat, tetapi IPv6 tetap tersedia. Ini adalah rekomendasi Microsoft untuk sebagian besar lingkungan.

### Metode B2 — IPv6 dinonaktifkan, kecuali loopback internal

```bat
reg add "HKLM\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters" /v DisabledComponents /t REG_DWORD /d 0xFF /f
```

**Arti:** menonaktifkan komponen IPv6 pada antarmuka Windows, kecuali penggunaan internal seperti `::1`. Jangan menggunakan `0xFFFFFFFF`; nilai yang didokumentasikan adalah **`0xFF`**. Microsoft memperingatkan bahwa menonaktifkan IPv6 dapat mengganggu komponen Windows, khususnya layanan jaringan tertentu.

### Verifikasi dan aktivasi

```bat
reg query "HKLM\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters" /v DisabledComponents
```

Target: `REG_DWORD 0x20` (prioritaskan IPv4) atau `REG_DWORD 0xff` (nonaktifkan IPv6).

**Perubahan belum aktif sampai Windows direstart.** Setelah menyimpan pekerjaan, jalankan:

```bat
shutdown /r /t 0
```

Sesudah restart, uji koneksi nyata:

```bat
ipconfig /all
ping -4 example.com
netsh interface ipv6 show prefixpolicies
```

Untuk mode `0x20`, awalan `::ffff:0:0/96` perlu memiliki prioritas lebih tinggi daripada `::/0`. Untuk mode `0xFF`, tampilan adapter masih bisa menandai IPv6 sebagai tercentang dan loopback `::1` tetap bekerja; keduanya **bukan bukti perintah gagal**.

### Mengaktifkan IPv6 kembali / rollback

Jika nilai tersebut **baru dibuat** oleh prosedur ini dan tidak ada nilai khusus sebelumnya, hapus nilai Registry:

```bat
reg delete "HKLM\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters" /v DisabledComponents /f
shutdown /r /t 0
```

**Jika sebelumnya sudah ada nilai `DisabledComponents` khusus**, jangan menghapus nilai itu sebagai pemulihan akhir. Kembalikan nilai semula (misalnya dengan mengubah `/d` ke nilai sebelumnya), atau gunakan backup. Pemulihan backup keseluruhan key dapat mengembalikan pengaturan lain yang berubah sesudah backup; lakukan secara berhati-hati. Contoh mengembalikan backup setelah evaluasi:

```bat
reg import "%USERPROFILE%\Tcpip6-Parameters-backup.reg"
shutdown /r /t 0
```

> Catatan: `reg import` tidak menghapus entri baru yang tidak ada di backup. Jika sebelumnya `DisabledComponents` tidak ada, hapus dulu nilai buatan prosedur ini sebelum mengimpor backup.

### Penyebab masalah umum

| Gejala | Pemeriksaan |
| --- | --- |
| CMD mengatakan `Access is denied` | Pastikan dibuka dengan **Run as Administrator** |
| IPv6 tampak masih tercentang di Properties adapter | Normal; registry tidak mengubah tanda centang |
| `ping ::1` masih berhasil | Normal; loopback internal IPv6 tidak dinonaktifkan sepenuhnya |
| VPN/Tailscale/RDP gagal setelah restart | Pulihkan pengaturan melalui console/akses pemulihan |
| Hanya ingin koneksi IPv4 lebih stabil | Gunakan **`0x20`**, bukan `0xFF` |

### Referensi Windows (resmi)

Microsoft Learn — Guidance for configuring IPv6 in Windows for advanced users:
https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/configure-ipv6-in-windows

---

## Ringkasan pilihan platform

| Platform | Prioritaskan IPv4 | Nonaktifkan IPv6 permanen | Butuh restart? |
| --- | --- | --- | --- |
| Ubuntu/Debian | Pilihan aplikasi / pengaturan `gai.conf` bila diperlukan | `/etc/sysctl.d/99-disable-ipv6.conf` + `sysctl -w` | Tidak untuk efek langsung; verifikasi kembali setelah reboot |
| Windows 10/11/Server | `DisabledComponents=0x20` | `DisabledComponents=0xFF` | **Ya** |

**Prinsip pengoperasian:** Jangan menganggap IPv6 penyebab masalah kinerja tanpa tes. Pastikan akses SSH/RDP/VPN melalui IPv4 dan akses pemulihan tersedia sebelum menerapkan perubahan jaringan permanen.
