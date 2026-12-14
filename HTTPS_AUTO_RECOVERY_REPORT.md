# OLYPHANTS — Permanent HTTPS Tunnel & Auto-Recovery Report

Tanggal: 2026-11-22 (WIB)  
Lingkungan: Ubuntu1 via PRoot (Termux), rootfs `.../proot-distro/containers/ubuntu1/rootfs`  
Status akhir: **SEBAGIAN — auto-start/auto-recovery aktif, alamat HTTPS permanen BELUM tercapai**.

## 1. Alamat HTTPS permanen

**Belum tersedia.** Tidak ditemukan domain pengguna, Named Tunnel, token, atau credentials file yang valid. Sesuai instruksi, tidak ada domain/hostname/token yang dibuat-buat.

Fallback yang sedang berjalan (Quick Tunnel, **bukan permanen**):

- Lokal: `https://127.0.0.1:8443/`
- Publik saat laporan dibuat: `https://recently-lamp-usual-charleston.trycloudflare.com/`
- File pendekatan alamat: `/home/ubuntu/OLYPHANTS/tunnel_url.txt`

Bukti bahwa fallback tidak permanen: saat proses tunnel diuji gagal dan dimulai ulang, alamat berubah (contoh: `...authorized-perfume-cow-brochures...` → `...recently-lamp-usual-charleston...`). Alamat lokal tetap `127.0.0.1:8443`.

## 2. Status Named Tunnel

| Item | Hasil pemeriksaan |
|---|---|
| `~/.cloudflared` (Ubuntu1) | tidak ada |
| `~/.cloudflared` (Termux) | direktori ada, kosong |
| `/etc/cloudflared` | tidak ada |
| `tunnel/config.yml` proyek | tidak ada |
| `tunnel/token.txt` proyek | tidak ada |
| Env `CF_*` / `TUNNEL_*` | tidak ada |
| Domain milik pengguna | tidak ditemukan di konfigurasi mana pun |
| Quick Tunnel lama di log (`cups-commerce-gras-lock...`) | tercatat, tetapi prosesnya tidak aktif |

Kesimpulan: Named Tunnel **belum dikonfigurasi**. Supervisor sudah mendukung Named Tunnel secara otomatis jika `tunnel/config.yml` atau `tunnel/token.txt` tersedia, tetapi belum bisa dipakai sampai prasyarat di bagian 8 dipenuhi.

## 3. Status auto-start dan auto-reconnect

- Supervisor `olypants-service.sh` berjalan sebagai PID dengan `PPID=1`, tidak menjadi anak OpenCode.
- `server.py` dan `cloudflared` berjalan di bawah supervisor, bukan di bawah sesi terminal/OpenCode.
- Supervisor melakukan lock via `flock` pada `.run/service.lock`, sehingga hanya satu instance supervisor yang aktif.
- Pemeriksaan kesehatan server memakai `curl -k https://127.0.0.1:8443/`; bila gagal, server dimulai ulang.
- `cloudflared` memiliki mekanisme reconnect internal saat jaringan pulih. Supervisor memantau proses dan memulai ulang bila proses benar-benar mati/zombie.
- Reconnect jaringan fisik **tidak disimulasikan** sesuai instruksi; perilaku reconnect mengandalkan mekanisme bawaan cloudflared.
- Termux:Boot **belum terpasang** (hanya paket `com.termux` yang terdeteksi). Skrip boot sudah disiapkan, tetapi memerlukan instalasi/aktivasi manual di Android.

## 4. File yang dibuat atau diubah

Dibuat:

- `/home/ubuntu/OLYPHANTS/olypants-service.sh` — supervisor server + tunnel.
- `/home/ubuntu/OLYPHANTS/.run/` — lock, PID, mode tunnel, URL aktif.
- `/home/ubuntu/OLYPHANTS/service.log` — log supervisor.
- `/home/ubuntu/OLYPHANTS/tunnel.log` — log tunnel (terpisah dari `server.log`).
- `/home/ubuntu/OLYPHANTS/tunnel_url.txt` — alamat publik yang terdeteksi.
- `/data/data/com.termux/files/home/.termux/boot/olypants-dashboard` — boot script Termux:Boot untuk Ubuntu1 saja.
- `/data/data/com.termux/files/home/olypants-dashboard-boot.log` — log boot (dibuat saat boot script dijalankan Termux:Boot).
- `/home/ubuntu/OLYPHANTS/HTTPS_AUTO_RECOVERY_REPORT.md` — laporan ini.

Tidak diubah:

- `server.py`, `config.json`, `cert.pem`, `key.pem` — diverifikasi `cmp` terhadap backup: **unchanged**.
- Workspace `users/user_001`, `sandbox_profile/user_001/view`, dan `projects` tidak dihapus/diubah strukturnya.
- Ubuntu2 tidak disentuh. Proses PRoot ubuntu2 tetap terdeteksi terpisah dan tidak dimodifikasi.
- `/home/ubuntu/tunnel.log` lama dipertahankan sebagai arsip.

## 5. Lokasi backup

Backup dibuat sebelum perubahan:

`/home/ubuntu/OLYPHANTS/.backups/https_auto_recovery_20261122_173942/`

Isi: `server.py`, `config.json`, `cert.pem`, `key.pem`, `server.log`, `sessions.json`, `projects.json`, `.bashrc` Ubuntu1, `/home/ubuntu/tunnel.log`, dan boot script lama Termux.

Penunjuk backup terakhir: `/home/ubuntu/OLYPHANTS/.backups/.https_auto_recovery_latest`.

## 6. Hasil pengujian

| No | Pengujian | Hasil | Catatan |
|---|---|---|---|
| 1 | Server lokal HTTPS dapat diakses | **LULUS** | `https://127.0.0.1:8443/` → 302 ke `/login`, health supervisor `OK`. |
| 2 | Tunnel mengarah ke server benar | **LULUS** | URL publik → halaman login Olyphants; POST PIN → 200; `/api/projects` → 200, `WORKSPACE` dengan 1 item. Token sesi tidak ditampilkan. |
| 3 | Alamat tetap sama setelah tunnel reconnect | **GAGAL (karena Quick Tunnel)** | Alamat berubah saat proses tunnel dimulai ulang. Ini bukan kegagalan supervisor, melainkan keterbatasan Quick Tunnel. Named Tunnel diperlukan. |
| 4 | OpenCode terbuka tidak membuat tunnel kedua | **LULUS (sebagian)** | Sesi OpenCode aktif selama pengujian; hitungan proses ubuntu1 tetap 1 server, 1 tunnel, 1 supervisor. Tidak dibuka instance OpenCode kedua. |
| 5 | Menutup OpenCode tidak mematikan dashboard | **Terverifikasi struktural** | `PPID` supervisor = 1; server dan tunnel tidak bergantung pada sesi OpenCode. Penutupan OpenCode secara aktif tidak dilakukan agar sesi kerja tidak terputus. |
| 6 | Proses gagal dipulihkan otomatis | **LULUS** | Server di-TERM → supervisor start PID baru, health OK, tunnel tidak berubah. Tunnel di-TERM → supervisor start PID baru, publik kembali 200. Zombie process juga sudah ditangani. |
| 7 | Tidak ada proses ganda | **LULUS** | Hitungan akhir di rootfs ubuntu1: `server=1`, `tunnel=1`, `supervisor=1`. Perintah `start` kedua kali menolak dengan `already running`. |

Pengujian tambahan: `stop` + `start` berhasil; `server.py`, `config.json`, `cert.pem`, `key.pem` masih identik dengan backup; workspace masih terbaca.

## 7. Perintah operasional

Di dalam Ubuntu1 (`proot-distro login ubuntu1`):

```bash
cd /home/ubuntu/OLYPHANTS

# Cek status
./olypants-service.sh status

# Mulai / pastikan berjalan (aman dijalankan berulang)
./olypants-service.sh start

# Hentikan server + tunnel + supervisor dengan aman
./olypants-service.sh stop

# Restart layanan
./olypants-service.sh restart
```

Dari Termux (di luar Ubuntu1), jalankan boot script secara manual jika perlu:

```bash
bash ~/.termux/boot/olypants-dashboard
```

Log:

```bash
tail -f /home/ubuntu/OLYPHANTS/service.log
tail -f /home/ubuntu/OLYPHANTS/server.log
tail -f /home/ubuntu/OLYPHANTS/tunnel.log
cat /home/ubuntu/OLYPHANTS/tunnel_url.txt
```

Status akhir saat laporan dibuat:

```text
supervisor: RUNNING pid=23626
server:     RUNNING pid=23685 health=OK
tunnel:     RUNNING pid=24079 mode=quick
url:        https://recently-lamp-usual-charleston.trycloudflare.com
```

PID bersifat sementara; gunakan `status` untuk nilai terkini.

## 8. Langkah manual yang masih diperlukan

### Android / Termux

1. Pasang **Termux:Boot** (`com.termux.boot`) dari sumber resmi/F-Droid; saat ini hanya `com.termux` yang terpasang.
2. Buka aplikasi Termux:Boot sekali setelah instalasi agar terdaftar.
3. Berikan izin autostart / pengecualian battery optimization untuk Termux dan Termux:Boot (nama menu berbeda tiap OEM).
4. Biarkan skrip `/data/data/com.termux/files/home/.termux/boot/olypants-dashboard` tetap ada dan executable. Skrip ini hanya masuk ke `ubuntu1`, tidak ke `ubuntu2`.
5. Setelah HP restart, verifikasi dari Ubuntu1: `cd /home/ubuntu/OLYPHANTS && ./olypants-service.sh status`.

Termux:Boot tidak tersedia, sehingga target "hidup otomatis setelah HP restart" **belum terverifikasi** sampai langkah di atas dilakukan.

### Cloudflare (untuk alamat permanen)

Dibutuhkan: akun Cloudflare + domain yang nameserver-nya aktif di Cloudflare. Tidak ada domain/token yang boleh diasumsikan.

Pilih salah satu:

**Opsi A — token dari Cloudflare Zero Trust Dashboard**

1. Buat Remote Tunnel / Named Tunnel di dashboard Cloudflare dan salin token tunnel.
2. Simpan token ke `/home/ubuntu/OLYPHANTS/tunnel/token.txt` dengan izin `600`. Jangan tampilkan isinya.
3. Tambahkan hostname tetap (misalnya `dashboard.<DOMAIN_PENGGUNA>`) pada konfigurasi tunnel di dashboard, arahkan ke `https://127.0.0.1:8443` dengan TLS origin dinonaktifkan/verify dimatikan untuk sertifikat self-signed.
4. Jalankan `cd /home/ubuntu/OLYPHANTS && ./olypants-service.sh restart`.

**Opsi B — config file**

1. Di Termux jalankan `cloudflared tunnel login`, lalu `cloudflared tunnel create olyphants-dashboard`, lalu `cloudflared tunnel route dns olyphants-dashboard dashboard.<DOMAIN_PENGGUNA>`.
2. Buat `/home/ubuntu/OLYPHANTS/tunnel/config.yml` berisi `tunnel: <UUID_TUNNEL>`, `credentials-file: <PATH_CREDENTIALS_JSON>`, dan ingress rules ke `https://127.0.0.1:8443` dengan `noTLSVerify: true`.
3. Jalankan `cd /home/ubuntu/OLYPHANTS && ./olypants-service.sh restart`.

Supervisor akan otomatis memakai Named Tunnel ketika `token.txt` atau `config.yml` valid; Quick Tunnel hanya dipakai sebagai fallback sementara.

## 9. Kesimpulan

- Auto-start supervisor, pemisahan log, lock/PID, health check server, recovery proses gagal, dan shutdown aman: **sudah berfungsi dan teruji**.
- Dashboard dan workspace tetap bekerja; Ubuntu2 tidak diubah.
- **Belum selesai** untuk target alamat HTTPS permanen dan auto-start setelah HP restart karena Named Tunnel credentials/domain serta Termux:Boot belum tersedia. Tidak ada klaim alamat permanen dibuat sebelum prasyarat tersebut terpenuhi.
