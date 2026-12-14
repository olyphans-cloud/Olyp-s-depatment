# Inventaris Alat — OLYPHANTS

Terakhir diperiksa: 9 Desember 2026. Periksa ulang bila lingkungan berubah, alat baru dipasang, atau ditemukan masalah (aturan amendemen inventaris alat, bagian 22).

| Alat | Status | Bukti / catatan |
|---|---|---|
| Node.js | Tersedia, v22.22.1 | `node --version` |
| Python | Tersedia, 3.14.4 | `python3 --version` |
| Git | Tersedia, 2.53.0 | `git --version` — tetapi folder proyek ini bukan git repo |
| FFmpeg | Tersedia, 8.0.1 | `ffmpeg -version` (system), plus cache `ffmpeg-1013` milik Playwright |
| Browser / Playwright | **Tersedia (dengan syarat env, sejak 9 Des 2026)** | CLI `npx playwright` 1.65.2 terpasang; binary Chromium tidak bisa jalan tanpa library NSS. Perbaikan 9 Des 2026: paket `libnss3` 3.120 + `libnspr4` 4.38.2 (arm64, total ±1,5MB) diunduh dan diekstrak ke `~/.local/lib/nssfix/` (tanpa root/sudo — tidak ada sudo di lingkungan ini). **Wajib awali perintah screenshot dengan** `LD_LIBRARY_PATH="$HOME/.local/lib/nssfix/usr/lib/aarch64-linux-gnu" npx playwright screenshot ...` — terverifikasi menghasilkan screenshot halaman uji dan dashboard asli (390×844). Modul Python Playwright tidak terpasang; pakai jalur npx di atas |

## Catatan sesi WP

- File di root proyek (mis. `TOOLS.md`, `ATURAN_DESAIN_VISUAL.md`) terbaca sesi WP sebagai external directory. Config sandbox WP sejak 9 Des 2026 mengizinkan `/home/ubuntu/OLYPHANTS/*` untuk external_directory (pola `*` tetap ask) — berlaku setelah serve WP dimulai ulang.
