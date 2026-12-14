# Laporan Migrasi Telegram Bridge Ubuntu2 → Ubuntu1

Tanggal: 2026-11-23 (WIB)
Status: BERHASIL — komunikasi dua arah Telegram ↔ OpenCode Ubuntu1 terverifikasi.

## Ringkasan

Telegram Bridge dipindahkan dari Ubuntu2 ke Ubuntu1 tanpa menghapus atau mengubah instalasi sumber. Satu listener aktif sekarang berjalan di Ubuntu1 dengan PID `18012`. Tidak ditemukan poller lain yang memakai token yang sama.

Dashboard OLYPHANTS tetap aktif dan tidak dihentikan:

- supervisor: RUNNING pid=23626
- server: RUNNING pid=23685 health=OK
- tunnel: RUNNING pid=24079 mode=quick
- URL: `https://recently-lamp-usual-charleston.trycloudflare.com`

## Catatan Penting

`OLYPHANTS_TELEGRAM_MIGRATION_AUDIT.md` tidak ditemukan di `/home/ubuntu`, `/root`, Termux home, `/tmp`, maupun Ubuntu2 rootfs. Migrasi dilakukan berdasarkan inspeksi langsung terhadap source Ubuntu2 dan verifikasi aktual di Ubuntu1.

## Sumber dan Destinasi

Sumber (dipertahankan, tidak dihapus):

- `/data/data/com.termux/files/usr/var/lib/proot-distro/containers/ubuntu2/rootfs/root/OLYPHANTS_VIDEO_STUDIO/.telegram_reporter/reporter.py`
- `/data/data/com.termux/files/usr/var/lib/proot-distro/containers/ubuntu2/rootfs/root/OLYPHANTS_VIDEO_STUDIO/.telegram_reporter/config.json`
- `/data/data/com.termux/files/usr/var/lib/proot-distro/containers/ubuntu2/rootfs/root/OLYPHANTS_VIDEO_STUDIO/.telegram_reporter/state.json`

Destinasi Ubuntu1:

- `/home/ubuntu/OLYPHANTS/.telegram_reporter/reporter.py`
- `/home/ubuntu/OLYPHANTS/.telegram_reporter/config.json`
- `/home/ubuntu/OLYPHANTS/.telegram_reporter/state.json`
- `/home/ubuntu/OLYPHANTS/.telegram_reporter/bridge.log`
- `/home/ubuntu/OLYPHANTS/.telegram_reporter/bridge_service.log`
- `/home/ubuntu/OLYPHANTS/.telegram_reporter/run/bridge.pid`
- `/home/ubuntu/OLYPHANTS/.telegram_reporter/run/bridge.lock`

File `config.json` dan `state.json` memiliki mode `600`; direktori bridge dan `reporter.py` memiliki mode `700`. Token tidak ditampilkan di log, laporan, atau output perintah. Sidik token untuk deteksi duplikasi: `8329b4bb6a10`.

## Perubahan yang Dilakukan

1. Backup Ubuntu1 dibuat sebelum perubahan:

   `/home/ubuntu/OLYPHANTS/.backups/telegram_migration_20261122_221936`

2. `reporter.py`, `config.json`, dan state awal disalin dari Ubuntu2 ke Ubuntu1. Log lama Ubuntu2 sengaja tidak disalin agar tidak membawa riwayat/offset lama.

3. `reporter.py` Ubuntu1 dipatch:

   - `OPENCODE_BIN = os.environ.get("OLYPHANTS_OPENCODE_BIN", "/home/ubuntu/.opencode/bin/opencode")`
   - `cmd = [OPENCODE_BIN, "run", "--format", "json"]`

4. `PROJECT_ROOT` tetap dihitung dari `BASE.parent`, sehingga menjadi `/home/ubuntu/OLYPHANTS`.

5. Service manager dibuat:

   `/home/ubuntu/OLYPHANTS/telegram-bridge-service.sh`

   Fungsi: `start`, `stop`, `restart`, `status`, `pollers`. Service manager menggunakan `flock`, PID file, pemeriksaan token/proses aktif, dan menolak start jika ada poller lain dengan token yang sama.

6. Boot script Termux diperbarui:

   `/data/data/com.termux/files/home/.termux/boot/olypants-dashboard`

   Sekarang menjalankan dashboard supervisor dan Telegram bridge saat boot Ubuntu1, dengan lock boot yang sudah ada tetap dipakai.

7. `AGENTS.md` tidak dibuat karena `opencode run` berhasil tanpa file tersebut di `/home/ubuntu/OLYPHANTS`.

## Lingkungan

- Python: `3.14.4` (`/usr/bin/python3`)
- OpenCode: `1.19.6` (`/home/ubuntu/.opencode/bin/opencode`)
- PATH Ubuntu1 sudah memuat `/home/ubuntu/.opencode/bin`; patch absolute path ditambahkan sebagai perlindungan.

## Verifikasi

### Keamanan dan duplikasi

- Sebelum start: `pollers` kosong.
- Sesudah start: `listener: RUNNING pid=18012`, `other_pollers: none`.
- Tidak ada listener aktif di Ubuntu2.
- Token hanya ditemukan di `/home/ubuntu/OLYPHANTS/.telegram_reporter/config.json` dengan mode `600`.
- Tidak ada token yang terbocorkan ke log atau laporan ini.

### OpenCode lokal

Perintah uji melalui fungsi `run_opencode()` menghasilkan:

- output: `PING_MIGRASI_OK`
- session ID: valid, panjang 30 karakter

### Telegram → Ubuntu1 → OpenCode → Telegram

1. Bot mengirim prompt uji: message ID `184`.
2. User membalas persis: `MIGRASI_UBUNTU1_OK`.
3. Listener Ubuntu1 menerima update_id `60159747`, message_id `185`.
4. Worker mencatat `qid=Qc04e07ca` dengan status `SELESAI`.
5. Balasan OpenCode dikirim kembali ke Telegram; tidak ada `send reply error` di log.

Ini memenuhi syarat uji dua arah Telegram ↔ OpenCode Ubuntu1.

### Stabilitas

- `python3 -m py_compile` pada `reporter.py` berhasil.
- `bash -n` pada service manager dan boot script berhasil.
- Dashboard health tetap `OK`.
- Beberapa `poll error` sementara (`Errno 103` / DNS) tercatat di `bridge.log`, tetapi listener tetap berjalan dan transaksi uji berhasil. Tidak ada tindakan tambahan yang diperlukan.

## Cara Operasional

```bash
/home/ubuntu/OLYPHANTS/telegram-bridge-service.sh status
/home/ubuntu/OLYPHANTS/telegram-bridge-service.sh pollers
/home/ubuntu/OLYPHANTS/telegram-bridge-service.sh restart
/home/ubuntu/OLYPHANTS/telegram-bridge-service.sh stop
/home/ubuntu/OLYPHANTS/telegram-bridge-service.sh start
```

Kirim pesan manual:

```bash
python3 /home/ubuntu/OLYPHANTS/.telegram_reporter/reporter.py send "PESAN"
python3 /home/ubuntu/OLYPHANTS/.telegram_reporter/reporter.py test
```

## Rollback

Rollback aman dilakukan dengan menghentikan listener Ubuntu1 dan memulihkan boot script lama:

```bash
/home/ubuntu/OLYPHANTS/telegram-bridge-service.sh stop
mv /home/ubuntu/OLYPHANTS/.telegram_reporter /home/ubuntu/OLYPHANTS/.telegram_reporter.disabled
cp /home/ubuntu/OLYPHANTS/.backups/telegram_migration_20261122_221936/termux-boot-olypants-dashboard \
  /data/data/com.termux/files/home/.termux/boot/olypants-dashboard
```

Instalasi Ubuntu2 tidak diubah, sehingga sumber lama masih tersedia jika diperlukan. Jangan mengaktifkan Ubuntu2 dan Ubuntu1 secara bersamaan dengan token yang sama.
