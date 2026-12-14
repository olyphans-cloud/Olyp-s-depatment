# OLYPHANTS — HTTPS Permanent Setup Report

Tanggal: 2026-11-22 (WIB)  
Checkpoint awal: `HTTPS_AUTO_RECOVERY_REPORT.md`  
Status akhir: **MEKANISME SIAP, NAMED TUNNEL BELUM AKTIF** — menunggu domain/token dari pengguna dan Termux:Boot.

## 1. Ringkasan hasil

| Target | Status | Keterangan |
|---|---|---|
| 1. Named Tunnel HTTPS permanen | **Belum selesai** | Tidak ada domain/token/kredensial yang diberikan. Tidak ada yang dibuat-buat. |
| 2. Domain & token via environment variable aman | **Selesai (mekanisme)** | Env file `600`, token tidak masuk log/cmdline, dipakai via `--token-file`. |
| 3. Integrasi Termux:Boot | **Skrip siap, aplikasi belum terpasang** | Boot script + helper Termux dibuat; `com.termux.boot` belum terdeteksi. |
| 4. Quick Tunnel fallback otomatis | **Selesai** | Dipakai jika Named tidak ada atau gagal 3 kali berturut-turut. |
| 5. Tidak ada proses ganda | **Tetap terjaga** | Hitungan akhir: server=1, tunnel=1, supervisor=1. |
| 6. Uji restart/recovery | **Tidak diulang** | Sudah lulus di checkpoint; hanya uji logika isolasi tanpa menghentikan layanan aktif. |

Layanan aktif **tidak dihentikan** selama pekerjaan ini. Tidak ada konfigurasi lama yang dihapus.

## 2. Alamat saat ini

- Lokal: `https://127.0.0.1:8443/`
- Publik fallback (Quick Tunnel, **tidak permanen**): `https://recently-lamp-usual-charleston.trycloudflare.com/`
- File alamat: `/home/ubuntu/OLYPHANTS/tunnel_url.txt`

Alamat permanen belum bisa ditetapkan karena Named Tunnel belum tersedia.

## 3. Perubahan menurut lingkungan

### Ubuntu1 — diubah

- `/home/ubuntu/OLYPHANTS/olypants-service.sh`
  - Loader env aman: `OLYPHANTS_TUNNEL_ENV_FILE` (default `/home/ubuntu/OLYPHANTS/.env.tunnel`).
  - Variabel dikenali: `OLYPHANTS_TUNNEL_TOKEN`, `OLYPHANTS_TUNNEL_HOSTNAME`, `OLYPHANTS_TUNNEL_CONFIG`.
  - File env ditolak jika izin bukan `600`.
  - Token dari env ditulis ke `/home/ubuntu/OLYPHANTS/.run/tunnel_token` dengan mode `600`, lalu cloudflared dijalankan dengan `--token-file`; token tidak muncul di `cmdline`, `service.log`, `tunnel.log`, maupun laporan ini.
  - Token dihapus saat `stop`.
  - Prioritas mode: env token → `tunnel/token.txt` → env config → `tunnel/config.yml` → Quick Tunnel.
  - Fallback: jika Named Tunnel keluar 3 kali, supervisor pindah ke Quick Tunnel. Jika konfigurasi berubah (fingerprint berubah), penghitung kegagalan di-reset.
  - Perintah baru: `config-check` (non-invasif, tidak menampilkan nilai token).
- `/home/ubuntu/OLYPHANTS/.env.tunnel.example` — template dengan kunci kosong, bukan token asli.
- `/home/ubuntu/OLYPHANTS/tunnel/` — direktori kosong untuk `config.yml`/`token.txt` milik pengguna.
- `/home/ubuntu/OLYPHANTS/HTTPS_PERMANENT_SETUP_REPORT.md` — laporan ini.

File lama yang tetap dipertahankan tanpa perubahan: `server.py`, `config.json`, `cert.pem`, `key.pem`, `HTTPS_AUTO_RECOVERY_REPORT.md`.

### Termux — diubah

- `/data/data/com.termux/files/home/.termux/boot/olypants-dashboard` — sudah ada dari checkpoint, tetap dipakai; hanya masuk ke `ubuntu1`.
- `/data/data/com.termux/files/home/bin/olypants-dashboard-status` — helper cek status dari Termux.
- `/data/data/com.termux/files/home/bin/olypants-dashboard-start` — helper start idempotent dari Termux.
- Tidak ada token/credential yang ditaruh di Termux.

### Ubuntu2

**Tidak ada perubahan.** Proses PRoot ubuntu2 tidak disentuh.

## 4. Backup

Backup sebelum perubahan:

`/home/ubuntu/OLYPHANTS/.backups/permanent_setup_20261122_210124/`

Berisi supervisor lama, laporan checkpoint sebelumnya, dan salinan boot script Termux. Penunjuk: `/home/ubuntu/OLYPHANTS/.backups/.permanent_setup_latest`.

## 5. Keamanan token

- Env file harus `chmod 600`; supervisor menolak file yang bisa dibaca grup/other.
- Token tidak pernah di-`echo`, tidak masuk argumen perintah, dan tidak dicatat di log.
- Token hanya ditulis ke `.run/tunnel_token` (mode `600`) dan dihapus saat layanan dihentikan.
- Catatan keterbatasan: environment variable masih dapat dibaca oleh UID yang sama via `/proc/<pid>/environ`; karena itu token tidak dibiarkan sebagai env pada proses cloudflared, melainkan dikonversi ke file `600` + `--token-file`.
- `config-check` hanya menampilkan sumber token (`env`/`file`/`none`), bukan nilainya.

## 6. Pengujian yang dilakukan

Tidak ada pengujian lama yang diulang. Tidak ada layanan aktif yang dihentikan.

| Pengujian | Hasil |
|---|---|
| `bash -n olypants-service.sh` | LULUS |
| `./olypants-service.sh config-check` tanpa config | LULUS — `desired_mode: quick`, `current_mode: quick` tidak berubah |
| Uji isolasi: env token (sentinel non-kredensial) | LULUS — mode `token`, sentinel tidak bocor ke output |
| Uji isolasi: env file izin `644` | LULUS — ditolak |
| Uji isolasi: env config path | LULUS — mode `named` |
| Uji isolasi: 3 kegagalan Named | LULUS — mode turun ke `quick` |
| Uji isolasi: perubahan config | LULUS — penghitung kegagalan di-reset |
| Status layanan aktif setelah perubahan | LULUS — PID dan mode sama seperti checkpoint |
| Hitungan proses di rootfs ubuntu1 | LULUS — `server=1`, `tunnel=1`, `supervisor=1` |
| Sintaks helper Termux | LULUS |

Semua uji isolasi memakai salinan skrip di `/tmp/opencode/olyphants_logic_test`, bukan layanan produksi.

## 7. Perintah operasional

Di Ubuntu1:

```bash
cd /home/ubuntu/OLYPHANTS
./olypants-service.sh status
./olypants-service.sh config-check
./olypants-service.sh start
./olypants-service.sh stop
./olypants-service.sh restart
```

Dari Termux:

```bash
~/bin/olypants-dashboard-status
~/bin/olypants-dashboard-start
bash ~/.termux/boot/olypants-dashboard
```

## 8. Tindakan yang masih diperlukan pengguna

### A. Named Tunnel / alamat permanen

Tidak bisa diselesaikan tanpa data dari pengguna. Pilih salah satu:

**Opsi token (paling sederhana)**

1. Di Cloudflare Zero Trust, buat Named Tunnel dan salin token tunnel.
2. Tambahkan hostname tetap di pengaturan tunnel tersebut, arahkan ke `https://127.0.0.1:8443` dengan origin TLS verification dimatikan (sertifikat lokal self-signed).
3. Di Ubuntu1:

```bash
cd /home/ubuntu/OLYPHANTS
cp .env.tunnel.example .env.tunnel
chmod 600 .env.tunnel
```

4. Isi `.env.tunnel` dengan editor (jangan lewat `echo`, agar tidak masuk history):

```text
OLYPHANTS_TUNNEL_TOKEN=<TOKEN_ASLI_ANDA>
OLYPHANTS_TUNNEL_HOSTNAME=dashboard.<DOMAIN_ANDA>
```

`<TOKEN_ASLI_ANDA>` dan `<DOMAIN_ANDA>` adalah placeholder, bukan nilai yang dibuat oleh saya.

**Opsi config file**

1. Siapkan Named Tunnel milik pengguna dan file `config.yml` dengan `tunnel:`, `credentials-file:`, hostname, dan ingress ke `https://127.0.0.1:8443` (`noTLSVerify: true`).
2. Isi `.env.tunnel`:

```text
OLYPHANTS_TUNNEL_CONFIG=/home/ubuntu/OLYPHANTS/tunnel/config.yml
OLYPHANTS_TUNNEL_HOSTNAME=dashboard.<DOMAIN_ANDA>
```

3. Pastikan `.env.tunnel` dan file credentials berizin `600`.

Setelah itu jalankan `./olypants-service.sh config-check`. Jika `desired_mode` sudah `token`/`named`, berikan persetujuan untuk menjalankan `./olypants-service.sh restart` agar tunnel aktif beralih. Saya tidak melakukan restart otomatis karena layanan sedang sehat.

### B. Termux:Boot / HP restart

1. Pasang aplikasi **Termux:Boot** (`com.termux.boot`) dari sumber resmi/F-Droid. Saat ini hanya `com.termux` yang terpasang.
2. Buka Termux:Boot sekali setelah instalasi.
3. Aktifkan autostart dan pengecualian battery optimization untuk Termux + Termux:Boot di pengaturan Android (menu berbeda per OEM).
4. Pastikan file `/data/data/com.termux/files/home/.termux/boot/olypants-dashboard` tetap ada dan executable.
5. Setelah HP restart, cek dari Termux: `~/bin/olypants-dashboard-status`.

Belum ada simulasi restart HP/matikan jaringan karena memerlukan tindakan pengguna.

## 9. Kesimpulan

Mekanisme env aman, fallback Quick Tunnel, lock/PID, dan integrasi boot script sudah siap tanpa mengganggu layanan yang berjalan. Named Tunnel dan alamat HTTPS permanen **belum aktif** sampai pengguna memberikan domain/token milik sendiri dan Termux:Boot dipasang. Setelah itu, satu restart yang disetujui diperlukan untuk mengaktifkan mode permanen.
