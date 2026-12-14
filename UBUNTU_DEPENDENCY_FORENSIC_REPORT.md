# FORENSIC AUDIT — PEMISAHAN TOTAL UBUNTU1 DAN UBUNTU2

Tanggal: 2026-11-23  
Mode: **READ-ONLY audit**. Satu-satunya penulisan yang dilakukan adalah pembuatan laporan ini.  
Status akhir: **AMAN SECARA TEKNIS UNTUK MELANJUTKAN UJI PENGHAPUSAN UBUNTU2**.

## 1. Identitas lingkungan yang diaudit

- OpenCode sesi ini: PID `26107`.
- Executable: `/home/ubuntu/.opencode/bin/opencode`.
- Working directory: `/home/ubuntu/OLYPHANTS`.
- Root proses: `/data/data/com.termux/files/usr/var/lib/proot-distro/containers/ubuntu1/rootfs`.
- User: `ubuntu`; OS: Ubuntu `26.04`; hostname: `localhost`.
- Karena OpenCode sesi ini berjalan di **Ubuntu1**, maka audit ini hanya mencakup Ubuntu1 dan komponen host Termux yang secara langsung menjalankan Ubuntu1.
- Proses PRoot milik Ubuntu2 terlihat di namespace PID bersama, tetapi **tidak dibuka, tidak diperiksa isinya, tidak dihentikan, dan tidak diaudit lebih lanjut**, sesuai aturan isolasi.
- File laporan: `/home/ubuntu/OLYPHANTS/UBUNTU_DEPENDENCY_FORENSIC_REPORT.md`.

## 2. Ringkasan eksekutif

Tidak ditemukan bukti teknis bahwa Ubuntu1 membutuhkan Ubuntu2 untuk:

- menjalankan backend/dashboard;
- menjalankan OpenCode;
- autentikasi PIN;
- workspace, state, dan database lokal;
- supervisor, boot script, cron, atau service;
- API internal maupun integrasi eksternal;
- tunnel Cloudflare maupun Telegram bridge.

Referensi ke Ubuntu2 yang ditemukan hanya berupa:

- dokumentasi/laporan lama;
- backup laporan;
- entri log historis dari pengujian workspace.

Semua referensi tersebut bersifat **REFERENSI TIDAK AKTIF** dan tidak dieksekusi oleh proses Ubuntu1 mana pun.

Resource bersama yang terdeteksi berasal dari host Termux/Android dan internet (Cloudflare, Telegram), **bukan dari Ubuntu2**. Tidak ada resource bersama wajib yang membuat Ubuntu1 gagal jika Ubuntu2 dihapus.

## 3. Temuan per kategori

### A. Ketergantungan proses

| ID | Klasifikasi | Bukti / lokasi | Arah hubungan | Dampak jika Ubuntu2 dihapus | Keyakinan |
|---|---|---|---|---|---|
| P-01 | TIDAK DITEMUKAN BUKTI DEPENDENSI | Backend `server.py`: PID `9209`, PPID `23626`, root Ubuntu1, cwd `/home/ubuntu/OLYPHANTS`, exe `/usr/bin/python3.14`, cmd `/usr/bin/python3 server.py`. `lsof -p 9209` menunjukkan 0 referensi `ubuntu2`. | Ubuntu1 → Ubuntu2: tidak ada. | Tidak ada dampak teridentifikasi. | Tinggi |
| P-02 | TIDAK DITEMUKAN BUKTI DEPENDENSI | Supervisor: PID `23626`, PPID `1`, root Ubuntu1, cwd `/home/ubuntu/OLYPHANTS`, cmd `bash ./olypants-service.sh supervisor`. Children: `9209` (server), `24079` (tunnel). 0 referensi `ubuntu2`. | Ubuntu1 → Ubuntu2: tidak ada. | Tidak ada dampak teridentifikasi. | Tinggi |
| P-03 | TIDAK DITEMUKAN BUKTI DEPENDENSI | Tunnel: PID `24079`, child supervisor, cmd `cloudflared tunnel --url https://127.0.0.1:8443 --no-autoupdate --no-tls-verify`. 0 referensi `ubuntu2`. | Ubuntu1 → Cloudflare, bukan Ubuntu2. | Tidak ada dampak teridentifikasi. | Tinggi |
| P-04 | TIDAK DITEMUKAN BUKTI DEPENDENSI | Telegram bridge: PID `9266`, PPID `1`, root Ubuntu1, cwd `/home/ubuntu/OLYPHANTS`, cmd `/usr/bin/python3 /home/ubuntu/OLYPHANTS/.telegram_reporter/reporter.py listen`. 0 referensi `ubuntu2`. | Ubuntu1 → Telegram API, bukan Ubuntu2. | Tidak ada dampak teridentifikasi. | Tinggi |
| P-05 | TIDAK DITEMUKAN BUKTI DEPENDENSI | OpenCode sesi ini: PID `26107`, root Ubuntu1, exe `/home/ubuntu/.opencode/bin/opencode`, cwd `/home/ubuntu/OLYPHANTS`. 0 referensi `ubuntu2` pada fd/executable/cmdline. | Ubuntu1 → Ubuntu2: tidak ada. | Tidak ada dampak teridentifikasi. | Tinggi |
| P-06 | BELUM DAPAT DIPASTIKAN | Proses PRoot Ubuntu2 terdeteksi di namespace PID bersama. Sesuai aturan, proses tersebut tidak diperiksa lebih lanjut. | Arah Ubuntu2 → Ubuntu1 tidak dapat dipastikan dari sisi Ubuntu1. | Tidak ada dampak Ubuntu1 yang teridentifikasi. | Menengah |

Pemeriksaan tambahan: seluruh proses yang root-nya Ubuntu1 atau host-Termux dan relevan dengan Ubuntu1 tidak memiliki environment variable dengan nama mengandung `ubuntu2`. Environment variables OLYPHANTS yang terlihat hanya `OLYPHANTS_DASHBOARD`, `OLYPHANTS_TUNNEL`, dan `OLYPHANTS_OPENCODE_BIN`.

### B. Ketergantungan jaringan

| ID | Klasifikasi | Bukti / lokasi | Arah hubungan | Dampak jika Ubuntu2 dihapus | Keyakinan |
|---|---|---|---|---|---|
| N-01 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `server.py`: `HOST = "127.0.0.1"`, `PORT = 8443`, `HTTP_PORT = 8766`. `lsof -p 9209` menunjukkan dua socket TCP milik proses server. Probes lokal sebelumnya: `127.0.0.1:8443` dan `127.0.0.1:8766` CONNECT_OK; IP non-loopback `:8766` ConnectionRefusedError. | Loopback Ubuntu1 only. | Tidak ada dampak teridentifikasi. | Tinggi |
| N-02 | TIDAK DITEMUKAN BUKTI DEPENDENSI | Cloudflared menggunakan origin `https://127.0.0.1:8443`. Tidak ada argumen, config, atau endpoint yang mengarah ke Ubuntu2. | Ubuntu1 → Cloudflare → publik. | Tidak ada dampak teridentifikasi. | Tinggi |
| N-03 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `.telegram_reporter/reporter.py` hanya memanggil `https://api.telegram.org/...` dan OpenCode lokal `/home/ubuntu/.opencode/bin/opencode`. | Ubuntu1 → Telegram API. | Tidak ada dampak teridentifikasi. | Tinggi |
| N-04 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `app.js` hanya memakai `fetch("/api/...")` relatif; `location.replace("/login")`; tidak ada hostname Ubuntu2. Tidak ada route WebSocket di `server.py` atau `app.js`. | Frontend → backend same-origin. | Tidak ada dampak teridentifikasi. | Tinggi |
| N-05 | BELUM DAPAT DIPASTIKAN | Tabel soket lengkap `/proc/net/tcp*`/`udp*` tidak dapat dibaca karena permission denied. Inventaris jaringan mengandalkan `lsof`, argumen proses, konfigurasi, dan probe konektivitas aktual. | Inventaris menyeluruh belum mungkin. | Tidak ada dampak spesifik yang teridentifikasi. | Menengah |

Tidak ditemukan reverse proxy, endpoint API, WebSocket, atau tunnel yang mengarah ke alamat IP/host Ubuntu2.

### C. Ketergantungan file

| ID | Klasifikasi | Bukti / lokasi | Arah hubungan | Dampak jika Ubuntu2 dihapus | Keyakinan |
|---|---|---|---|---|---|
| F-01 | TIDAK DITEMUKAN BUKTI DEPENDENSI | Seluruh source aktif berada di `/home/ubuntu/OLYPHANTS`: `server.py`, `app.js`, `index.html`, `login.html`, `olypants-service.sh`, `telegram-bridge-service.sh`, `.telegram_reporter/`. `lsof` proses Ubuntu1 menunjukkan 0 fd yang memuat `ubuntu2`. | Ubuntu1 → filesystem lokal Ubuntu1. | Tidak ada dampak teridentifikasi. | Tinggi |
| F-02 | TIDAK DITEMUKAN BUKTI DEPENDENSI | State aktif: `config.json`, `sessions.json`, `projects.json`, `users/user_001/workspace.json`, `sandbox_profile/user_001/.local/share/opencode/opencode.db`, `.telegram_reporter/state.json`. Semua berada di bawah `/home/ubuntu/OLYPHANTS`. | Ubuntu1 → state lokal. | Tidak ada dampak teridentifikasi. | Tinggi |
| F-03 | REFERENSI TIDAK AKTIF | Path Ubuntu2 hanya muncul di `UBUNTU1_TELEGRAM_MIGRATION_REPORT.md`, `HTTPS_AUTO_RECOVERY_REPORT.md`, `HTTPS_PERMANENT_SETUP_REPORT.md`, dan backup laporan terkait. | Dokumentasi historis, bukan runtime. | Tidak ada dampak. | Tinggi |
| F-04 | REFERENSI TIDAK AKTIF | Entri historis `OLYPHANTS_VIDEO_STUDIO_TEST_001_PROMPT.md` muncul di `server.log` dan `users/user_001/audit.log`. Ini adalah nama item hasil pengujian, bukan path yang dibuka/dieksekusi. | Log audit historis. | Tidak ada dampak. | Tinggi |
| F-05 | TIDAK DITEMUKAN BUKTI DEPENDENSI | Pemindaian symlink pada 662 entri di `/home/ubuntu/OLYPHANTS` hanya menemukan 3 symlink relatif internal di `.miniroot_smoke` (`bin -> usr/bin`, `lib -> usr/lib`, `lib64 -> usr/lib`). Tidak ada symlink ke Ubuntu2. | Internal project only. | Tidak ada dampak teridentifikasi. | Tinggi |
| F-06 | BELUM DAPAT DIPASTIKAN | `/proc/mounts` tidak menampilkan entri `ubuntu1` maupun `ubuntu2`. Visibilitas mount di dalam PRoot terbatas. | Mount table lengkap belum dapat diverifikasi. | Tidak ada dampak spesifik yang teridentifikasi. | Menengah |
| F-07 | RESOURCE BERSAMA | File CA lokal berada di `/data/data/com.termux/files/home/olyphants-local-ca.crt` dan `/storage/emulated/0/Download/`. Shared Download juga berisi `UBUNTU2_HTTPS_IMPLEMENTATION_AUDIT.md`. Tidak ada proses Ubuntu1 yang membaca file-file tersebut; grep tidak menemukan referensi aktif. | Host/Android shared storage, bukan Ubuntu2. | Tidak ada dampak; tidak blockers. | Tinggi |

Tidak ditemukan database bersama, shared storage wajib, atau file konfigurasi bersama yang dipakai Ubuntu1 dari Ubuntu2.

### D. Ketergantungan startup

| ID | Klasifikasi | Bukti / lokasi | Arah hubungan | Dampak jika Ubuntu2 dihapus | Keyakinan |
|---|---|---|---|---|---|
| S-01 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `/data/data/com.termux/files/home/.termux/boot/olypants-dashboard` hanya menjalankan `proot-distro login ubuntu1`, lalu `olypants-service.sh` dan `telegram-bridge-service.sh`. Tidak ada `ubuntu2`. | Host Termux → Ubuntu1. | Tidak ada dampak teridentifikasi. | Tinggi |
| S-02 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `/home/ubuntu/.bashrc` hanya menambahkan PATH `/home/ubuntu/.opencode/bin`. `/home/ubuntu/.profile` hanya source `.bashrc` dan PATH standar. Tidak ada alias/fungsi Ubuntu2. | Ubuntu1 shell startup lokal. | Tidak ada dampak. | Tinggi |
| S-03 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `/data/data/com.termux/files/home/.bashrc` memiliki alias `ubuntu1` dan autostart unrelated; tidak ada alias atau perintah `ubuntu2`. | Host Termux → Ubuntu1. | Tidak ada dampak. | Tinggi |
| S-04 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `crontab` tidak ada untuk user audit. `/etc/crontab` tidak ada. `/etc/cron.d` hanya `e2scrub_all`; cron harian hanya `apt-compat`, `dpkg`. Tidak ada unit systemd kustom OLYPHANTS. `/etc/rc.local` tidak ada. | Tidak ada startup lintas lingkungan. | Tidak ada dampak. | Tinggi |

### E. Ketergantungan aplikasi

| ID | Klasifikasi | Bukti / lokasi | Arah hubungan | Dampak jika Ubuntu2 dihapus | Keyakinan |
|---|---|---|---|---|---|
| A-01 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `app.js` memakai API relatif `/api/...`, tidak ada URL absolut ke dashboard/API lain. | Frontend → backend same-origin. | Tidak ada dampak. | Tinggi |
| A-02 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `server.py`: `OLYPHANTS_CODE_BIN = "/home/ubuntu/.opencode/bin/opencode"`. `build_sandbox_argv()` memakai `bwrap --ro-bind / /`, bind profile/workspace lokal, dan env lokal. Tidak ada path Ubuntu2. | Ubuntu1 dashboard → OpenCode Ubuntu1. | Tidak ada dampak teridentifikasi. | Tinggi |
| A-03 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `.telegram_reporter/reporter.py`: `OPENCODE_BIN = os.environ.get("OLYPHANTS_OPENCODE_BIN", "/home/ubuntu/.opencode/bin/opencode")`; endpoint Telegram publik. Token tidak ditampilkan dalam audit ini. | Telegram → Ubuntu1 reporter → OpenCode Ubuntu1. | Tidak ada dampak teridentifikasi. | Tinggi |
| A-04 | TIDAK DITEMUKAN BUKTI DEPENDENSI | Environment variable aktif pada PID Ubuntu1 tidak mengandung nama `ubuntu2`; hanya flag OLYPHANTS lokal seperti `OLYPHANTS_DASHBOARD`, `OLYPHANTS_TUNNEL`, `OLYPHANTS_OPENCODE_BIN`. | Konfigurasi runtime lokal. | Tidak ada dampak. | Tinggi |
| A-05 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `/home/ubuntu/OLYPHANTS` bukan Git worktree; tidak ada remote, submodule, atau dependency Git lokal. | Tidak ada hubungan repository. | Tidak ada dampak. | Tinggi |
| A-06 | TIDAK DITEMUKAN BUKTI DEPENDENSI | `server.py` memiliki konstanta Google OAuth eksternal (`accounts.google.com`, `oauth2.googleapis.com`, `openidconnect.googleapis.com`). Itu adalah integrasi internet, bukan Ubuntu2. | Ubuntu1 → Google/Internet. | Tidak ada dampak dari penghapusan Ubuntu2. | Tinggi |

## 4. Pemeriksaan khusus arah ketergantungan

1. **Apakah Ubuntu1 membutuhkan Ubuntu2?**  
   **TIDAK DITEMUKAN BUKTI DEPENDENSI.** Seluruh runtime, state, API, OpenCode, startup, dan tunnel Ubuntu1 berada di Ubuntu1/host Termux/internet publik.

2. **Apakah Ubuntu2 membutuhkan Ubuntu1?**  
   **BELUM DAPAT DIPASTIKAN.** Arah ini tidak diaudit karena aturan memerintahkan audit Ubuntu1 saja ketika OpenCode berjalan di Ubuntu1.

3. **Apakah keduanya menggunakan resource bersama?**  
   Ada resource bersama di level host Termux/Android (boot script, binary cloudflared, shared Download, koneksi internet), tetapi **tidak ditemukan resource bersama Ubuntu2 yang dibutuhkan Ubuntu1**.

4. **Apakah terdapat proses yang berjalan di satu lingkungan tetapi mengendalikan lingkungan lainnya?**  
   Dari sisi Ubuntu1: **TIDAK DITEMUKAN BUKTI**. Proses Ubuntu1 tidak memiliki fd, cmdline, environment variable, atau argumen yang mengarah ke Ubuntu2. Proses PRoot Ubuntu2 di namespace PID bersama tidak diperiksa lebih lanjut sesuai aturan.

5. **Apakah penghapusan seluruh proyek Ubuntu2 dapat menyebabkan Ubuntu1 gagal berjalan?**  
   Berdasarkan bukti sisi Ubuntu1: **TIDAK ADA komponen Ubuntu1 yang teridentifikasi akan gagal**. Keyakinan tinggi untuk Ubuntu1; keyakinan keseluruhan menengah karena arah Ubuntu2 → Ubuntu1 tidak dapat diaudit.

Kesamaan localhost/port tidak dijadikan bukti ketergantungan. Bukti yang dipakai adalah path executable, root/cwd proses, fd, argumen proses, environment variable nama-saja, isi source/config aktif, dan boot script.

## 5. Analisis dampak penghapusan Ubuntu2 terhadap Ubuntu1

| Komponen Ubuntu1 | Dampak teridentifikasi | Alasan |
|---|---|---|
| Backend/dashboard `server.py` | Tidak ada | Bind `127.0.0.1:8443` + `127.0.0.1:8766`; source dan state lokal. |
| API `/api/...` | Tidak ada | Semua endpoint dilayani oleh server Ubuntu1 yang sama. |
| Workspace | Tidak ada | Disimpan di `users/user_001/workspace.json` dan direktori lokal Ubuntu1. |
| OpenCode dashboard | Tidak ada | Binary dan sandbox profile berada di `/home/ubuntu/.opencode` dan `/home/ubuntu/OLYPHANTS/sandbox_profile`. |
| Database/state | Tidak ada | `opencode.db`, `sessions.json`, `projects.json`, `state.json` lokal. |
| Supervisor | Tidak ada | `olypants-service.sh` hanya mengelola server + tunnel Ubuntu1. |
| Startup | Tidak ada | Boot script hanya `proot-distro login ubuntu1`. |
| Tunnel publik | Tidak ada | Cloudflared mengarah ke `https://127.0.0.1:8443`, bukan ke Ubuntu2. |
| Telegram bridge | Tidak ada | Reporter dan OpenCode path lokal Ubuntu1; Telegram API eksternal. |
| Integrasi eksternal | Tidak ada | Cloudflare/Telegram/Google bukan Ubuntu2. |

## 6. Komponen Ubuntu1 yang harus dipisahkan terlebih dahulu

**Tidak ada.** Tidak ditemukan tautan aktif, mount, proses, atau konfigurasi Ubuntu1 yang masih mengarah ke Ubuntu2 dan perlu diputus sebelum uji penghapusan Ubuntu2.

Catatan opsional, bukan blocker: laporan lama dan file audit Ubuntu2 di shared Download dapat dibersihkan atau diarsipkan kemudian untuk kerapian, tetapi tidak memengaruhi fungsi Ubuntu1.

## 7. Pemeriksaan yang belum dapat dipastikan

- Arah ketergantungan **Ubuntu2 → Ubuntu1** tidak dapat dipastikan tanpa audit di Ubuntu2, yang dilarang oleh aturan sesi ini.
- Inventaris soket TCP/UDP lengkap tidak dapat dibaca karena `/proc/net/tcp*`/`udp*` permission denied; sudah disubstitusi dengan `lsof`, argumen proses, konfigurasi, dan probe aktif.
- Tabel mount lengkap tidak terlihat di dalam PRoot; tidak ada bukti mount Ubuntu2, tetapi inventory menyeluruh belum mungkin.
- Simulasi nyata reboot dengan Ubuntu2 sudah dihapus tidak dilakukan; boot script hanya diperiksa secara statis.
- Proses host Termux di luar boot script Ubuntu1 dan `.bashrc` tidak diaudit secara menyeluruh karena fokus audit adalah Ubuntu1.

## 8. Status wajib

**AMAN SECARA TEKNIS UNTUK MELANJUTKAN UJI PENGHAPUSAN UBUNTU2**

Status ini berdasarkan tidak adanya bukti dependensi aktif Ubuntu1 → Ubuntu2. Status ini **bukan izin untuk langsung menghapus Ubuntu2**; tetap disarankan uji penghapusan dengan backup dan verifikasi Ubuntu1 setelahnya.

## 9. Larangan akhir

Audit ini tidak mengubah, memperbaiki, menghapus, memindahkan, menyalin, menghentikan, atau memulai ulang proses/config/port/service/database/tunnel/supervisor apa pun. Ubuntu2 tidak dihapus dan tidak diakses. Satu-satunya file yang dibuat adalah laporan ini.
