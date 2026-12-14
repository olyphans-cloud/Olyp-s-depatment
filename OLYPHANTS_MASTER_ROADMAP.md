# OLYPHANTS — MASTER ROADMAP (FINAL)

**Dokumen:** `/home/ubuntu/OLYPHANTS/OLYPHANTS_MASTER_ROADMAP.md`  
**Tanggal audit awal:** 2026-11-26 21:35 WIB  
**Revisi verifikasi:** 2026-11-26 21:50 WIB  
**Finalisasi:** 2026-11-26 22:05 WIB  
**Lingkungan:** Ubuntu1 (`/home/ubuntu/OLYPHANTS`)  
**Mode:** Audit READ-ONLY; **hanya file ini yang diubah**. Tidak ada perubahan source/config/DB/credential/backup, tidak ada start/stop/restart layanan, tidak ada akses Ubuntu2, tidak ada instalasi dependency/integrasi/otomasi, tidak ada wiring/aktivasi AI Orchestrator, tidak ada Phase 4.

## Legenda Status Komponen (wajib)
1. Belum dibuat | 2. Source sudah dibuat | 3. Sudah terpasang | 4. Sudah dikonfigurasi | 5. Sudah diuji | 6. Siap diaktifkan | 7. Aktif di runtime | 8. Menunggu keputusan/instruksi Owner

## Legenda Kelas Informasi
- **FAKTA TERVERIFIKASI** — bukti langsung file/config/DB/log/proses/command/artefak.
- **ANALISIS** — interpretasi teknis dari fakta; bukan klaim resmi.
- **REKOMENDASI** — usulan; butuh persetujuan Owner.
- **KEPUTUSAN OWNER** — keputusan Owner yang sudah diberikan.
- **MENUNGGU INSTRUKSI OWNER** — butuh arahan Owner.
- **BELUM TERVERIFIKASI** — bukti belum cukup.

---

## 1. Kronologi Runtime Dashboard (Akurat)

| Waktu (WIB) | Temuan | Klasifikasi |
|---|---|---|
| 2026-11-26 21:35 | Server/supervisor/tunnel/orchestrator/telegram PID DEAD; `ps` tidak menunjukkan layanan utama. | **FAKTA TERVERIFIKASI**: layanan belum diaktifkan Owner; **bukan kerusakan**. |
| 2026-11-26 21:50 | Supervisor RUNNING pid 15517, server RUNNING pid 15576 health OK, tunnel RUNNING pid 15642 mode quick; orchestrator STOPPED; telegram STOPPED. URL quick: `https://suits-losing-stations-bonus.trycloudflare.com`. | **FAKTA TERVERIFIKASI**: dashboard RUNNING setelah Owner menyalakannya. |
| 2026-11-26 22:05 (cek read-only) | Status proses sama: 15576/15517/15642 ALIVE; orchestrator/telegram DEAD. | **FAKTA TERVERIFIKASI**: kondisi runtime terkini saat finalisasi. |

**ANALISIS**: Status runtime harus selalu bertimestamp; STOPPED sebelum aktivasi Owner tidak disamakan dengan kegagalan.  
**BELUM TERVERIFIKASI**: Penyebab pasti layanan mati sebelum 21:35 WIB.

---

## 2. Identitas AI (Tetap, Tidak Perlu Konfirmasi Ulang)

**FAKTA TERVERIFIKASI / KEPUTUSAN TETAP**
- **Groq** = provider/API.
- **Qwen** = model AI (`qwen/qwen3.8-27b`).
- **xAI Grok** = produk/model berbeda, **bukan** provider konfigurasi migrasi ini.
- Konfigurasi migrasi: `provider=groq`, `base_url=https://api.groq.com/openai/v1`, `model=qwen/qwen3.8-27b`, failover 3 key (`GROQ_API_KEY`, `GROQ_API_KEY_2`, `GROQ_API_KEY_3`).
- AI Orchestrator **belum terhubung ke runtime dan belum aktif**. Tidak ada wiring di `server.py`, `orchestrator.py`, `permission_gate.py`, `app.js`.

---

## 3. Gambaran Proyek & Tujuan Akhir

**FAKTA TERVERIFIKASI**
- OLYPHANTS: dashboard lokal Python stdlib `server.py` (HTTPS 8443/HTTP 8766), UI `index.html/app.js/style.css/login.html`.
- Komponen: Orchestrator (`orchestrator.py`, `.orchestrator/orchestrator.db`), Permission Gate (`permission_gate.py`), Telegram bridge (`.telegram_reporter/*`, ditunda), DANA sandbox endpoint/code (`server.py`, `dana_enterprise_setup.py`), Workspace/project, OpenCode sandbox bwrap.
- OpenCode: `/home/ubuntu/.opencode/bin/opencode` v1.19.6, `DEFAULT_MODEL=opencode/big-pickle`.

**ANALISIS**: Tujuan akhir: OLYPHANTS stabil, aman, dikendalikan Owner; OpenCode execution engine tetap; AI Groq/Qwen hanya diaktifkan lewat desain/batas izin/pengamanan yang disetujui Owner.

**MENUNGGU INSTRUKSI OWNER**: Prioritas aktivasi orchestrator, desain AI wiring, ruang lingkup DANA/OAuth/tunnel permanen.

---

## 4. Arsitektur & Struktur Aktual (Ringkas)

**FAKTA TERVERIFIKASI**

| Jalur | Fungsi | Status (1-8) |
|---|---|---|
| `server.py` | Backend API/auth/sandbox/preview | 3,4,5 historis,7 aktif 22:05 |
| `orchestrator.py` | Task lifecycle/scheduler/DB/emergency stop | 3,4,5 historis,6 siap,7 tidak aktif |
| `permission_gate.py` | Risk classify, approval/grant, PIN guard, vault/redaction | 3,4,5 diuji Phase 3/3A/3B |
| `app.js/index.html/style.css/login.html` | UI dashboard/approval/workspace | 3,4,5 parsial; E2E terbaru BELUM TERVERIFIKASI |
| `config.json` | `workspace_chat_bubble_enabled`, `pin_sha256`, `google_client_id` placeholder | 3,4 parsial |
| `.orchestrator/orchestrator.db` | tasks/events/progress/telegram_log/workspace_locks/meta/artifacts | 3,4 |
| `.orchestrator/ai_provider.env` | 3 Groq keys, chmod 600 | 3,4,5 verifikasi migrasi |
| `.telegram_reporter/*` | Telegram bridge/listener/config SET/SET | 3,4,6 siap,7 tidak aktif,8 ditunda |
| `ai_orchestrator/*` | Fondasi Groq/Qwen, loader/verify/providers | 3,4,5 dasar,6 evaluasi desain,7 tidak wired |
| `olypants-service.sh` | Supervisor server+tunnel | 3,4,7 aktif |
| `orchestrator-service.sh` | Orchestrator service | 3,4,6 siap |
| `telegram-bridge-service.sh` | Telegram listener service | 3,4,6 siap,8 ditunda |
| `dana_enterprise_setup.py` | Setup DANA enterprise | 2,3; operasional BELUM TERVERIFIKASI |
| `.env.tunnel.example` / `tunnel/` | Template tunnel; dir kosong; `.env.tunnel` tidak ada | 2,3,4 belum konfigurasi named |
| `.backups/*` | Backup ber-timestamp | 3,5 diverifikasi pada laporan terkait |

---

## 5. Status Keamanan / Phase 3A

**FAKTA TERVERIFIKASI**
- **Source diperbaiki**: patch Phase 3/3A pada `permission_gate.py`, `server.py`, `orchestrator.py`, `phase3_security_tests.py`.
- **Pengujian historis lulus**: Phase 3A independent report - 48/48 PASS, concurrency PASS, secret exposure PASS. Phase 3B report - pre-exec 48/48, smoke PIN guard 16/16, post-activation 48/48.
- **Aktivasi runtime pernah dilakukan**: Phase 3B controlled activation 2026-11-26 17:20 WIB, server pid 23755 saat itu, health 302/302.
- **Kondisi runtime terkini**: 22:05 WIB server/supervisor/tunnel aktif (pid baru 15576/15517/15642) memuat source disk saat ini; verifikasi runtime penuh pasca start terbaru **BELUM TERVERIFIKASI**. Orchestrator/telegram tidak aktif.
- **Tidak ada perubahan PIN/credential/config keamanan** selama finalisasi ini.

**ANALISIS**: Hasil uji historis tetap bukti artefak; status runtime aktif harus dibuktikan per timestamp. Dashboard belum aktif di audit awal bukan kegagalan keamanan.

---

## 6. Status DANA (Dibedakan Jelas)

| Aspek | Status | Bukti/Kelas |
|---|---|---|
| Source/endpoint code | 2. Source dibuat, 3. Terpasang | **FAKTA**: `server.py` punya endpoint `/api/integration/dana/status`, `/api/integration/dana/callback`, `/api/integration/dana/connect`; `dana_enterprise_setup.py` ada. |
| Konfigurasi file/runtime | 4. Belum terverifikasi / kemungkinan belum dikonfigurasi | **FAKTA**: `.dana_enterprise/` tidak ada; tidak ditemukan `*dana*config*` di root maxdepth 2. **BELUM TERVERIFIKASI**: konfigurasi di luar pola pencarian. |
| Kredensial | BELUM TERVERIFIKASI | **FAKTA**: tidak ada bukti kredensial aktif diverifikasi; tidak ada pembacaan secret. |
| Pengujian operasional | BELUM TERVERIFIKASI | **FAKTA**: tidak ada tes operasional DANA dijalankan pada finalisasi ini. |

**MENUNGGU INSTRUKSI OWNER**: Apakah DANA sandbox akan dikonfigurasi/diuji; kredensial & ruang lingkup.

---

## 7. Migrasi AI Orchestrator

**FAKTA TERVERIFIKASI**
- Sumber: arsip backup di path proot ubuntu2 (filesystem lokal Ubuntu1), bukan akses Ubuntu2 aktif: `OLYPHANTS_VIDEO_STUDIO_BACKUP_20261117_175655.tar.gz`, `OLYPHANTS_VIDEO_STUDIO_SEBELUM_PEMULIHAN.tar.gz`.
- `MIGRATION_REPORT.json`: `MIGRATION_INSTALL_VERIFY_ONLY`, `completed_with_verification`, `active_dir_present=false`, `source_not_deleted=true`, `no_production_restart=true`, `no_phase3a_security_change=true`.
- Terpasang: `ai_orchestrator/config.json, loader.py, verify.py, .env.example, README.md, providers/yomi.py,qwen.py,engines.py, adapters_kaktus_agents.py`.
- Secret: `.orchestrator/ai_provider.env` chmod 600.
- Verifikasi migrasi (historis): 3/3 Groq key OK, `qwen/qwen3.8-27b` respons OK, `py_compile` OK. Tidak dijalankan ulang.
- Belum: wiring runtime, task delegation, autonomy/model strategy, restart/aktivasi, penghapusan sumber/backup.

**KEPUTUSAN OWNER**: AI Orchestrator belum terhubung ke runtime dan belum aktif. Groq/Qwen identitas tetap.

---

## 8. Status Komponen Utama (Konsisten)

| Komponen | Status 1-8 | Kelas | Catatan |
|---|---|---|---|
| Dashboard UI | 3,4,5 parsial | Fakta/Belum terverifikasi | E2E terbaru BELUM TERVERIFIKASI |
| Server backend | 3,4,5 historis,7 aktif 22:05 | Fakta | health OK |
| Supervisor/tunnel quick | 3,4,7 aktif 22:05 | Fakta | named tunnel belum konfigurasi |
| Orchestrator | 3,4,5 historis,6 siap,7 tidak aktif | Fakta | STOPPED 22:05 |
| Permission Gate | 3,4,5 diuji | Fakta | Phase 3A/3B PASS historis |
| Telegram bridge | 3,4,6 siap,7 tidak aktif,8 ditunda | Fakta/Keputusan | **Telegram ditunda** |
| DANA Enterprise (E7A) | 2,3 source; 4 config belum terverifikasi; kredensial/tes BELUM TERVERIFIKASI | Fakta | `.dana_enterprise` tidak ada |
| Named tunnel permanen (E7C) | 2,3,4 belum; 8 menunggu Owner | Fakta | `.env.tunnel` missing |
| Google OAuth (E7B) | 2,4 placeholder | Fakta | `google_client_id` placeholder |
| OpenCode | 3,4,5 historis | Fakta | v1.19.6 |
| AI foundation Groq/Qwen | 3,4,5 dasar,6 evaluasi,7 tidak wired,8 menunggu Owner | Fakta | belum runtime |
| AI wiring runtime | 1 belum dibuat | Fakta | dilarang sebelum persetujuan |
| Autonomy/delegation AI | 1 belum dibuat | Fakta | dilarang |
| Phase 4 | 1 belum dimulai | Fakta/Keputusan | dilarang |

---

## 9. Pekerjaan Selesai / Terbuka / Belum Dibuat

**Selesai (FAKTA)**: Core UI/backend; orchestrator+DB; permission gate+Phase 3/3A patch & tes; Phase 3B controlled activation historis; telegram bridge terpasang (ditunda); tunnel quick/named mechanism; AI foundation Groq/Qwen terpasang+verifikasi dasar; backup tersedia.

**Terbuka (FAKTA/ANALISIS)**: Orchestrator STOPPED; E1A analisis 15 task belum dilakukan; E2 gate runtime terbaru belum dibuktikan; Telegram STOPPED & ditunda; E7A DANA config/kredensial/tes BELUM TERVERIFIKASI; E7B Google OAuth placeholder; E7C named tunnel belum konfigurasi; AI wiring belum dibuat; scheduler tick terakhir 2026-11-25 12:41:00 WIB; retensi log/session belum diputuskan.

**Belum dibuat (FAKTA)**: AI runtime wiring, AI delegation/autonomy/automation, Phase 4, integrasi Telegram baru.

---

## 10. Keputusan Owner / Menunggu / Belum Terverifikasi

**KEPUTUSAN OWNER**
- Dashboard belum aktif di 21:35 WIB bukan kerusakan; 21:50 WIB dinyalakan atas permintaan Owner.
- Groq provider/API, Qwen model, xAI Grok berbeda - tetap.
- OpenCode tetap execution engine.
- AI bebas dalam batas izin sistem; tindakan sensitif lewat pengamanan otomatis.
- Telegram ditunda.
- AI Orchestrator belum terhubung/runtime dan belum aktif.
- Phase 4 belum dimulai.
- Phase 3A pernah diaktivasi controlled (historis).

**MENUNGGU INSTRUKSI OWNER**
- Aktifkan orchestrator service? kapan/kondisi.
- Cabut penundaan Telegram?
- Named tunnel permanen: domain/token/Termux:Boot.
- Desain+batas izin+pengamanan AI wiring sebelum implementasi.
- DANA: konfigurasi/kredensial/tes/scope.
- Google OAuth: kredensial/scope.
- Kebijakan retensi log/session/state.
- Scope/prioritas Phase 4 (tetap belum dimulai).

**BELUM TERVERIFIKASI**
- Penyebab layanan mati sebelum 21:35 WIB.
- E2E UI terbaru.
- DANA kredensial/config operasional/tes.
- Runtime security smoke pasca start 21:50 WIB.
- Python environment lain selain Ubuntu1 3.14.4.
- Telegram polling error historis root cause.

---

## 11. Audit Kelayakan Pelaksanaan

**FAKTA TERVERIFIKASI**: Audit ini dokumen-only; tidak ada perubahan runtime.

| Cek | Hasil | Catatan |
|---|---|---|
| Urutan kerja tidak melompati dependensi | **PASS dengan syarat** | E1A wajib sebelum aktivasi produksi orchestrator; E2 wajib sebelum E4/E5; E7A/E7B/E7C independen; Telegram setelah penundaan dicabut. |
| Setiap fase punya tujuan/ruang lingkup/prasyarat/kriteria berhasil | **PASS** | Lihat Bagian 12. |
| Keamanan, permission gate, PIN Guard, backup, rollback, persetujuan Owner tercakup | **PASS** | E2 gate, permission gate/PIN, backup, rollback, Owner approval dicantumkan. |
| Tidak ada pekerjaan saling bertentangan | **PASS** | Telegram ditunda; AI wiring/Phase 4 dilarang; E7A/E7B/E7C tidak saling blokir. |
| Tidak ada langkah berpotensi merusak data/layanan tanpa pengamanan | **PASS dengan syarat** | Aksi runtime/config hanya setelah Owner approval + backup + rollback; E1A read-only. |
| Pekerjaan butuh persetujuan Owner ditandai jelas | **PASS** | Ditandai "PERLU PERSETUJUAN OWNER". |

**ANALISIS**: Roadmap layak sebagai pedoman eksekusi **setelah Owner menyetujui**; belum layak untuk eksekusi otomatis.

---

## 12. Urutan Implementasi Lengkap (Persiapan, Belum Dieksekusi)

> Semua item di bawah **BELUM DIEKSEKUSI**. Item bertanda **PERLU PERSETUJUAN OWNER** tidak boleh dimulai tanpa persetujuan eksplisit.

### Fase E0 - Baseline & Kontrol Perubahan (PERLU PERSETUJUAN OWNER untuk aksi runtime)
- **Tujuan**: Tetapkan baseline fakta sebelum perubahan.
- **File/komponen**: `OLYPHANTS_MASTER_ROADMAP.md`, `.backups/*`, `service.log`, `server.log`, `.orchestrator/*`, `.telegram_reporter/*`, status proses.
- **Dependensi**: Tidak ada.
- **Risiko**: Salah baca status; kebocoran secret saat inspeksi.
- **Pengamanan**: Read-only; redaksi secret; jangan ubah config/DB; backup sebelum perubahan apa pun.
- **Metode uji**: Cek proses, log tail, checksum/hash artefak relevan, DB meta read-only.
- **Kriteria selesai**: Baseline timestamped terdokumentasi; tidak ada secret terekspos.

### Fase E1 - Stabilisasi Runtime Terpilih (PERLU PERSETUJUAN OWNER)
- **Tujuan**: Pastikan layanan yang dipilih Owner stabil (server/tunnel/orchestrator sesuai keputusan).
- **Ruang lingkup**: Start/stop/status terkontrol hanya untuk layanan yang disetujui Owner; **bukan** aktivasi produksi orchestrator otomatis.
- **File/komponen**: `olypants-service.sh`, `orchestrator-service.sh`, `.run/*`, `service.log`, `server.log`, `.orchestrator/service.log`.
- **Dependensi**: E0; keputusan Owner layanan mana yang dinyalakan. Keputusan aktivasi produksi orchestrator juga bergantung pada E1A + E2.
- **Risiko**: Gangguan layanan, konflik PID, config drift.
- **Pengamanan**: Backup state/PID map; start/stop terkontrol; satu layanan per langkah; rollback via script stop/restore backup; tidak ubah config/DB.
- **Metode uji**: `status`, health HTTP/HTTPS, cek PID alive, log error.
- **Kriteria selesai**: Layanan yang disetujui RUNNING/healthy; yang tidak disetujui tetap STOPPED; tidak ada perubahan config/DB.

### Fase E1A - Analisis Riwayat Task Orchestrator (WAJIB sebelum aktivasi produksi Orchestrator, PERLU PERSETUJUAN OWNER untuk akses log/DB read-only mendalam)
- **Tujuan**: Analisis riwayat 15 task orchestrator sebelum penggunaan produksi: **6 COMPLETED, 8 FAILED, 1 CANCELLED**.
- **Ruang lingkup**: Read-only terhadap `.orchestrator/orchestrator.db`, `.orchestrator/orchestrator.log`, `service.log`, artefak task terkait. **Tidak mengubah DB, task, config, atau layanan**.
- **File/komponen**: `.orchestrator/orchestrator.db` (tasks/events/progress/artifacts/meta), `.orchestrator/orchestrator.log`, `.orchestrator/audit.jsonl`, `service.log`, `server.log`, artefak project terkait bila ada.
- **Dependensi**: E0. Wajib selesai sebelum keputusan aktivasi produksi orchestrator; dapat berjalan paralel dengan E1 non-produksi jika Owner setuju.
- **Risiko**: Kesimpulan salah jika bukti tidak cukup; kebocoran data sensitif dari log.
- **Pengamanan**: Read-only; salin DB ke temp read-only untuk query bila perlu; redaksi secret/token; tidak menulis ke DB produksi; tidak menghapus task.
- **Metode uji/analisis**: Query read-only per task; korelasi status/end_reason/timestamp/event/progress/log; klasifikasi penyebab; tandai `BELUM TERVERIFIKASI` bila bukti kurang.
- **Kriteria selesai**: Tabel 15 task dengan bukti, klasifikasi penyebab (sistem/konfigurasi/dependensi/kesalahan eksekusi/hentian Owner/belum terbukti), risiko pengulangan, dan rekomendasi perbaikan. Tidak ada perubahan DB/task/config.

**Daftar task historis (FAKTA TERVERIFIKASI, DB read-only 2026-11-26):**
| Task ID | Status | Workspace | End reason / catatan |
|---|---|---|---|
| ORCH-20261125-153400-38D85E | CANCELLED | OLYP-001 | hentikan proyek terbaru oleh pemilik |
| ORCH-20261125-120105-D43EBD | FAILED | WP-001 | END terlampaui |
| ORCH-20261125-112325-AFC4E1 | FAILED | WP-001 | Batas waktu eksekusi sandbox tercapai sebelum END |
| ORCH-20261125-103521-25DCBE | FAILED | WP-001 | (kosong) |
| ORCH-20261125-102949-CCB792 | COMPLETED | WP-001 | - |
| ORCH-20261125-070343-EDC2C4 | FAILED | WP-022 | (kosong) |
| ORCH-20261125-063726-19769F | COMPLETED | WP-021 | - |
| ORCH-20261124-225321-7E3B25 | FAILED | WP-020 | END terlampaui |
| ORCH-20261124-223709-773DB9 | COMPLETED | WP-019 | - |
| ORCH-20261124-221429-C4BB46 | COMPLETED | WP-018 | - |
| ORCH-20261124-210332-8EF0DB | COMPLETED | WP-017 | - |
| ORCH-20261124-183112-F3653E | COMPLETED | WP-016 | - |
| ORCH-20261124-181837-3130B5 | FAILED | WP-015 | END terlampaui |
| ORCH-20261124-153153-0DB22F | FAILED | WP-014 | (kosong) |
| ORCH-20261124-151404-BDE94D | FAILED | WP-014 | (kosong) |

**ANALISIS awal terbatas**: Ada pola `END terlampaui`/timeout sandbox pada beberapa FAILED; beberapa FAILED tanpa end_reason. Penyebab akar final **BELUM TERVERIFIKASI** sampai korelasi event/progress/log per task dilakukan di E1A.

### Fase E2 - Verifikasi Keamanan Runtime Pasca-Start (GERBANG WAJIB, PERLU PERSETUJUAN OWNER)
- **Tujuan**: Konfirmasi kontrol Phase 3A aktif di runtime terkini sebelum implementasi AI Wiring E4.
- **Ruang lingkup**: Verifikasi read-only/smoke aman; regresi pada salinan terisolasi; **tidak ada perubahan PIN/credential/config keamanan**.
- **File/komponen**: `permission_gate.py`, `server.py`, `orchestrator.py`, `phase3_security_tests.py`, endpoint approval.
- **Dependensi**: E1 (runtime yang akan diverifikasi harus jelas/aktif sesuai Owner). **E2 wajib lulus/terbukti sebelum E3 lanjut ke implementasi dan sebelum E4 dimulai.**
- **Risiko**: Tes salah jalur memicu lockout/counter; eksposur secret; false confidence dari tes historis.
- **Pengamanan**: Regresi di salinan terisolasi; smoke runtime hanya setelah persetujuan Owner; endpoint aman tanpa secret; jangan ubah PIN/credential/config keamanan; batasi percobaan; catat timestamp.
- **Metode uji**: (1) Jalankan suite 48/48 pada salinan terisolasi; (2) smoke PIN Guard 16/16 pada salinan terisolasi; (3) smoke runtime terbatas setelah Owner setuju (401/CSRF/approval gate sesuai desain, tanpa secret); (4) verifikasi log tidak bocor secret.
- **Kriteria selesai**: Ada bukti terbaru bertimestamp bahwa kontrol Phase 3A aktif di runtime target. **Jika E2 gagal atau belum terbukti, E3/E4/E5 tidak boleh lanjut ke implementasi/aktivasi.**
- **Peringatan bukti**: Pengujian 48/48 historis dan PIN Guard 16/16 historis **bukan** bukti runtime terbaru.

### Fase E3 - Keputusan & Desain AI Orchestrator Wiring (PERLU PERSETUJUAN OWNER)
- **Tujuan**: Desain wiring Groq/Qwen yang aman, feature-flagged, default OFF.
- **File/komponen**: `ai_orchestrator/*`, `.orchestrator/ai_provider.env`, desain perubahan untuk `server.py/orchestrator.py` (dokumen/desain dulu).
- **Dependensi**: E0,E2; keputusan Owner.
- **Risiko**: AI mendapat otoritas berlebih; kebocoran key; bypass permission gate.
- **Pengamanan**: Default OFF; tidak ada autonomy/delegation; OpenCode tetap executor; semua aksi sensitif lewat permission gate/PIN; redaksi log; backup sebelum implementasi.
- **Metode uji**: Design review checklist keamanan; threat model; dry-run tanpa aktivasi.
- **Kriteria selesai**: Desain disetujui Owner; batas izin/mode gagal/rollback tertulis.

### Fase E4 - Implementasi AI Wiring Terbatas (PERLU PERSETUJUAN OWNER)
- **Tujuan**: Implementasi wiring minimal sesuai desain, belum aktif default.
- **File/komponen**: `server.py`, `orchestrator.py`, mungkin `app.js`/config UI, `ai_orchestrator/*`, test baru.
- **Dependensi**: E3 disetujui **dan E2 lulus/terbukti pada runtime target**.
- **Risiko**: Regresi runtime, bypass security, secret leak.
- **Pengamanan**: Backup penuh sebelum ubah; feature flag OFF; permission gate tetap; secret hanya dari env chmod 600; code review; rollback file; **E2 gate wajib**.
- **Metode uji**: py_compile, unit/integration tests terisolasi, smoke dengan flag OFF, verifikasi tidak ada wiring aktif.
- **Kriteria selesai**: Kode terpasang, flag OFF, tes lulus, tidak ada aktivasi runtime; bukti E2 terbaru tersedia.

### Fase E5 - Aktivasi Terbatas AI (PERLU PERSETUJUAN OWNER)
- **Tujuan**: Uji Groq/Qwen terbatas dalam batas yang disetujui.
- **File/komponen**: config flag/env yang disetujui, `ai_orchestrator/verify.py`, log audit.
- **Dependensi**: E4 lulus; **E2 masih valid/terbukti**; Owner approval aktivasi terbatas.
- **Risiko**: Biaya/API abuse, perilaku tak terduga, data sensitif keluar.
- **Pengamanan**: Scope terbatas; rate limit; redaksi log; failover 3 key; kill switch; rollback ke OFF; permission gate/PIN tetap aktif.
- **Metode uji**: verify 3 key/model, uji failover, uji permission gate tetap memblokir aksi sensitif.
- **Kriteria selesai**: Aktivasi terbatas sukses sesuai scope; rollback terbukti; E2 gate tidak dilanggar.

### Fase E6 - Telegram (DITUNDA, PERLU PERSETUJUAN OWNER setelah penundaan dicabut)
- **Tujuan**: Aktifkan/validasi Telegram bridge hanya saat diminta.
- **File/komponen**: `.telegram_reporter/*`, `telegram-bridge-service.sh`.
- **Dependensi**: E0,E2; keputusan Owner mencabut penundaan.
- **Risiko**: Polling conflict, token exposure, spam/perintah tak sah.
- **Pengamanan**: Token tetap secret; single poller lock; allowlist chat; audit log; rollback stop service.
- **Metode uji**: `status/pollers`, send test terbatas, verifikasi no duplicate poller.
- **Kriteria selesai**: Bridge aktif stabil sesuai scope Owner.

### Fase E7A - DANA Enterprise (PERLU PERSETUJUAN OWNER, independen)
- **Tujuan & ruang lingkup**: Konfigurasi/validasi integrasi DANA sandbox/enterprise hanya jika Owner menyetujui; tidak termasuk OAuth Google atau Cloudflare tunnel.
- **File/komponen**: `server.py` endpoint `/api/integration/dana/*`, `dana_enterprise_setup.py`, `.dana_enterprise/*` (jika dibuat), env/config secret terkait DANA.
- **Dependensi**: E0, E1 (runtime stabil), E2 (keamanan runtime terbukti) bila menyentuh endpoint live; kredensial/scope Owner. **Tidak bergantung pada E7B/E7C.**
- **Kebutuhan konfigurasi/kredensial**: Kredensial DANA sandbox/production sesuai scope Owner, callback URL, env/file chmod 600; **BELUM TERVERIFIKASI** tersedia.
- **Risiko keamanan**: Kebocoran kredensial, transaksi/scope salah, callback spoofing, logging secret.
- **Pengamanan & rollback**: Secret di env/file chmod 600; sandbox dulu; least privilege; backup config sebelum ubah; rollback hapus/restore config; tidak aktifkan production tanpa persetujuan eksplisit.
- **Metode uji**: status endpoint, OAuth/callback sandbox, verifikasi tidak ada secret di log, tes negatif invalid callback/credential.
- **Kriteria selesai**: Integrasi DANA yang disetujui lulus tes sandbox/scope; kredensial aman; rollback terbukti.

### Fase E7B - Google OAuth (PERLU PERSETUJUAN OWNER, independen)
- **Tujuan & ruang lingkup**: Konfigurasi Google OAuth untuk login/integrasi yang disetujui Owner; tidak termasuk DANA/tunnel.
- **File/komponen**: `config.json` (`google_client_id`, secret terkait bila ada), `server.py` auth/OAuth flow, env/config secret.
- **Dependensi**: E0, E1, E2 bila endpoint live; kredensial Google OAuth & scope Owner. **Tidak bergantung pada E7A/E7C.**
- **Kebutuhan konfigurasi/kredensial**: Google Client ID/Secret, redirect URI, consent/scope; saat ini `google_client_id` placeholder (**FAKTA**).
- **Risiko keamanan**: Kebocoran client secret, redirect URI salah, account takeover, scope berlebih.
- **Pengamanan & rollback**: Secret di env/file aman; least privilege scope; backup config; rollback ke placeholder/restore; audit login.
- **Metode uji**: OAuth flow di environment uji, verifikasi redirect URI/callback, tes negatif state/token invalid, cek log tanpa secret.
- **Kriteria selesai**: OAuth berfungsi pada scope disetujui; config aman; rollback terbukti.

### Fase E7C - Named Tunnel Permanen (PERLU PERSETUJUAN OWNER, independen)
- **Tujuan & ruang lingkup**: Konfigurasi Cloudflare named tunnel permanen; tidak termasuk DANA/OAuth.
- **File/komponen**: `olypants-service.sh`, `.env.tunnel`, `tunnel/`, `tunnel_url.txt`, cloudflared binary.
- **Dependensi**: E0, E1; token/domain/Termux:Boot instruksi Owner. **Tidak bergantung pada E7A/E7B.**
- **Kebutuhan konfigurasi/kredensial**: `OLYPHANTS_TUNNEL_TOKEN`/config named tunnel, hostname/domain, Termux:Boot bila diminta; `.env.tunnel` saat ini tidak ada (**FAKTA**).
- **Risiko keamanan**: Token tunnel bocor, exposure layanan publik, hostname salah, konflik quick/named.
- **Pengamanan & rollback**: Token via env/file chmod 600; config-check; backup config; rollback ke quick/no tunnel sesuai persetujuan; jangan expose service tanpa auth.
- **Metode uji**: `config-check`, start terkontrol, health check lokal/public, verifikasi token tidak muncul di log/cmdline.
- **Kriteria selesai**: Named tunnel aktif sesuai domain Owner; health OK; rollback ke mode aman terbukti.

### Fase E8 - Phase 4 (BELUM DIMULAI, PERLU PERSETUJUAN OWNER)
- **Tujuan**: Hardening/optimasi lanjutan setelah fase sebelumnya stabil.
- **Dependensi**: E0-E7 sesuai scope.
- **Risiko**: Scope creep/regresi.
- **Pengamanan**: Rencana terpisah, backup, regression suite, rollback.
- **Kriteria selesai**: Didefinisikan saat Owner membuka Phase 4.

---

## 13. Dependensi & Risiko Terbuka

**FAKTA/ANALISIS**
- **Runtime berubah-ubah**: layanan bisa STOPPED/RUNNING tergantung aksi Owner; bukti harus bertimestamp.
- **E2 gate**: 48/48 dan PIN Guard 16/16 historis bukan bukti runtime terbaru; E4/E5 terblokir jika E2 gagal/belum terbukti.
- **Riwayat orchestrator**: 15 task (6 COMPLETED,8 FAILED,1 CANCELLED) wajib dianalisis E1A sebelum aktivasi produksi; penyebab akar belum terbukti.
- **AI wiring prematur**: risiko bypass permission/scope creep jika tanpa desain+flag+gate.
- **DANA (E7A)**: source ada; config/kredensial/tes BELUM TERVERIFIKASI.
- **Google OAuth (E7B)**: placeholder; kredensial/scope BELUM TERVERIFIKASI.
- **Named tunnel (E7C)**: `.env.tunnel` missing; token/domain BELUM TERVERIFIKASI.
- **Telegram ditunda**: jangan aktifkan sebelum Owner cabut penundaan.
- **Log/session besar**: `server.log` ~445KB, 112 sesi; retensi belum diputuskan.

---

## 14. Keputusan yang Masih Membutuhkan Persetujuan Owner

1. Mulai E1: layanan mana yang dinyalakan/dijaga aktif (orchestrator non-produksi ya/tidak; telegram tetap ditunda).
2. Mulai E1A: analisis read-only 15 task orchestrator sebelum keputusan aktivasi produksi.
3. Mulai E2: smoke keamanan runtime (regresi terisolasi + smoke live aman) sebagai gate E4/E5.
4. Keputusan aktivasi produksi orchestrator setelah E1A+E2.
5. Mulai E3: setujui desain AI wiring (scope, flag default OFF, Groq/Qwen, batas aksi sensitif, kill switch).
6. Mulai E4/E5: implementasi/aktivasi terbatas AI setelah E3 disetujui dan E2 lulus.
7. Cabut penundaan Telegram untuk E6.
8. Berikan kredensial/scope untuk E7A DANA, E7B Google OAuth, E7C Named Tunnel (independen).
9. Kebijakan retensi log/session/state.
10. Membuka Phase 4 (saat ini belum dimulai).

---

## 15. Bukti Verifikasi Kunci

**FAKTA TERVERIFIKASI**
- Scheduler DB: `last_scheduler_tick_ts=1795585260.7996151`, `last_scheduler_tick_at=2026-11-25 12:41:00 WIB`, `last_scheduler_ok_at=2026-11-25 12:41:00 WIB` (epoch = 2026-11-25 12:41:00 WIB).
- Python: 3.14.4 (`python3`, `/usr/bin/python3`). OpenCode: 1.19.6.
- Arsip migrasi AI: 2 tar.gz di path proot ubuntu2; `active_dir_present=false`.
- Runtime 22:05 WIB: server/supervisor/tunnel ALIVE; orchestrator/telegram DEAD.
- AI foundation: `ai_orchestrator/*` ada; `.orchestrator/ai_provider.env` chmod 600; tidak ada referensi wiring di source runtime.
- DANA E7A: endpoint code ada; `.dana_enterprise/` tidak ada; kredensial/tes BELUM TERVERIFIKASI.
- Google OAuth E7B: `google_client_id` placeholder.
- Named Tunnel E7C: `.env.tunnel` tidak ada; `tunnel/` kosong.
- Riwayat orchestrator: 15 task (6 COMPLETED,8 FAILED,1 CANCELLED) terverifikasi dari DB read-only.

---

## 16. Struktur Fase Final & Dependensi

| Fase | Tujuan singkat | Dependensi | Gate Owner |
|---|---|---|---|
| E0 | Baseline & kontrol perubahan | - | Ya |
| E1 | Stabilisasi runtime terpilih | E0 | Ya |
| E1A | Analisis riwayat 15 task orchestrator (read-only) | E0; sebelum aktivasi produksi orchestrator | Ya |
| E2 | Verifikasi keamanan runtime (gate wajib) | E1; gate untuk E4/E5 | Ya |
| E3 | Desain AI wiring | E0,E2 | Ya |
| E4 | Implementasi AI wiring terbatas | E3 + E2 lulus | Ya |
| E5 | Aktivasi terbatas AI | E4 + E2 valid + Owner | Ya |
| E6 | Telegram (ditunda) | E0,E2; penundaan dicabut | Ya |
| E7A | DANA Enterprise | E0,E1,E2 live; kredensial/scope | Ya |
| E7B | Google OAuth | E0,E1,E2 live; kredensial/scope | Ya |
| E7C | Named Tunnel Permanen | E0,E1; token/domain | Ya |
| E8 | Phase 4 | E0-E7 sesuai scope | Ya, belum dimulai |

**Independensi E7**: E7A, E7B, E7C **tidak saling bergantung**; masing-masing hanya butuh prasyarat umumnya sendiri dan persetujuan Owner.

---

## 17. Status Final Dokumen

**FAKTA TERVERIFIKASI**: Dokumen ini adalah roadmap final yang disiapkan untuk persetujuan Owner. **Tidak ada implementasi dimulai**. Setelah Owner menyetujui, roadmap ini menjadi pedoman resmi pelaksanaan pembangunan OLYPHANTS.
