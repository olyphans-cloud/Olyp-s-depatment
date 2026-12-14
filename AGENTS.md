# OLYPHANTS — Instruksi Agent

## Konfirmasi Owner: jembatan terminal OlypHANTS (WAJIB)

Bila pekerjaan membutuhkan konfirmasi Owner, target utama prompt adalah
**terminal OlypHANTS di dashboard** (WT), bukan terminal opencode ini.
Mekanisme: file status `.confirm/bridge.json` dibaca endpoint
`GET /api/confirm/pending` oleh halaman terminal OlypHANTS; jawaban Owner
dikirim lewat `POST /api/confirm/answer` dan tercatat di file yang sama.

### Kapan wajib konfirmasi

1. Tindakan tidak bisa dibatalkan/destruktif (hapus permanen, timpa, kosongkan trash, force-push).
2. Di luar cakupan yang disetujui (area sensitif: server.py, config, auth, database, service berjalan; perluasan scope).
3. Instruksi ambigu dengan dampak berbeda.
4. Aksi eksternal/publik (push, deploy, kirim pesan, integrasi eksternal, layanan berbayar).
5. Keamanan & data sensitif (kredensial, akses, data pribadi keluar perangkat).
6. Gangguan layanan/biaya besar (restart/stop service, proses berat).
7. Risiko baru ditemukan di tengah jalan (cek bertentangan dengan asumsi, error berulang).

Di luar pemicu di atas dan masih dalam cakupan yang disetujui + bisa dibatalkan
(backup dulu): kerjakan langsung tanpa konfirmasi.

### Alur meminta konfirmasi (urutan wajib)

1. Buat permintaan (satu aktif dalam satu waktu; jangan menimpa yang belum selesai):

   ```bash
   bash confirm_bridge.sh ask <id-unik> "<pertanyaan>" "<opsi 1>" "<opsi 2>" ...
   ```

   ID unik singkat, mis. `20261207-kosongkan-trash`.
   Prompt akan tampil di terminal OlypHANTS; pekerjaan berhenti di titik ini.

2. Tunggu jawaban (default timeout 600 detik, sama dengan masa berlaku prompt):

   ```bash
   bash confirm_bridge.sh wait <id-unik> 600
   ```

   Exit 0 → stdout berisi teks opsi yang dipilih Owner. Lanjutkan sesuai pilihan itu.
   Exit 1 → timeout (tidak ada jawaban). Exit 2 → dibatalkan/kedaluwarsa/digantikan.

3. Bila timeout/cancel: batalkan prompt yang menggantung, lalu tanya lewat tool
   `question` di terminal opencode sebagai fallback. Jangan pernah lanjut
   tanpa jawaban untuk aksi yang memicu konfirmasi.

4. Catat pilihan Owner di laporan akhir (file diubah, keputusan, hasil).

### Catatan operasional

- State file: `.confirm/bridge.json` (ditulis atomik oleh helper; jangan edit manual).
- Helper: `confirm_bridge.sh` — subcommand `ask|wait|cancel|status`.
- `CONFIRM_DIR` hanya untuk pengujian; jangan dipakai pada server live.
- Endpoint server: `GET /api/confirm/pending` (auth), `POST /api/confirm/answer` (auth+CSRF).
- UI: kotak prompt di `wp_terminal.html`, polling tiap 2 detik.

---

OLYPHANTS DESIGN RULES — CRS v4

SOURCE: 30 Aturan Kerja Visual + CRS v1/v3
AUTHORITY: Owner
SCOPE: SVG, animasi, gambar, HTML/CSS/JS, UI, dashboard, 3D/canvas, maskot, karakter, video.

PRIORITY: R29 overrides conflicting rules. All rules mandatory unless conditional. Never silently omit, weaken, or reinterpret. Full source rules prevail if meaning is uncertain.

30 CORE RULES

R01 — DESIGN DIRECTION
Before coding define goal/audience, mood, one signature idea, aesthetic. Commit to one direction; vary themes/fonts/palettes across works unless consistency requested. First output is draft; iterate and polish hierarchy, spacing, details, interaction states. Inspect "referensi/"; reject generic templates.

R02 — COLOR
1 dominant + 1–2 sharp accents + tinted neutrals; centralized variables and 5–7 tone levels. Avoid pure black/white, raw defaults, random gradients. Accents ~10%, reserved for focus. Maintain semantic colors, text contrast ≥4.5:1, and grayscale legibility.

R03 — DEPTH/DETAIL
One coherent light direction; background/midground/foreground; ambient + contact shadows, highlights, thin translucent edges, restrained focal glow, layered gradients/soft texture. Vary shapes/line weights; details support focus, not uniform decoration.

R04 — COMPOSITION
One primary focal point; grid/alignment, hierarchy, breathing room, balance. Spacing scale: 4/8/16/24/32.

R05 — TYPOGRAPHY
Maximum 2 font families with roles/fallbacks; consistent type scale; body line length ~45–75 characters; line-height 1.4–1.7; dashboard numbers "tabular-nums". Avoid plain black-on-white.

R06 — MOTION
Use easing, not linear except continuous rotation. Apply anticipation, follow-through, staggered body/limb timing; consistent motion language, no abrupt stops. UI 150–300ms; decorative 1–6s; background loops ≥8s. Prefer transform/opacity; respect reduced-motion; motion purposeful and unobtrusive.

R07 — SVG
Measured "viewBox", grid coordinates, semantic animatable "<g>", reusable "<defs>/<use>". Mirror symmetry; smooth Beziers; consistent strokes and suitable round caps/joins. Adequate filter regions; "clipPath"/mask as needed. Palette variables/"currentColor"; test logo/icon ~32px and light/dark; convert critical logo text to paths. Add "<title>/<desc>", "aria-hidden" for decoration. Clean code, 1–2 decimal coordinates, meaningful comments.

R08 — ANIMATED SVG
CSS by default; SMIL when path morph/motion requires it. Correct "transform-box"/origin; organic layers with varied durations/delays; "stroke-dasharray"/"stroke-dashoffset"; seamless loops; reusable duration/color variables. Animate groups, not entire artwork.

R09 — CHARACTERS/MASCOTS
Distinct silhouette, including black-shadow test; retain one signature feature in every pose/version. Consistent proportions, shapes, palette. Emotion through eyes/eyelids/brows/gaze; subtle blink, head tilt, breathing.

R10 — IMAGES
Use code-generated SVG/canvas/CSS unless image-generation tool is verified. Disclose code-generated visuals; never overpromise photorealism. Inspect folders before using assets; descriptive filenames and organized folders. Verify PNG/JPG export tools; specify dimensions and method.

R11 — HTML/WEB
Standalone single file when requested; no external libraries unless requested. Semantic structure, responsive flex/grid, relative units, CSS variables in ":root". Implement hover/focus/active/disabled. No lorem ipsum/placeholders.

R12 — DASHBOARD/UI
Prioritize key figures/elements; consistent card/panel/chart radius, shadows, borders, colors; smooth data transitions; complete empty/loading/error states; deliberate density and grouping.

R13 — 3D/CANVAS/REALTIME
Use "requestAnimationFrame", never "setInterval" for rendering; stop hidden-tab loops. Limit/reuse objects and particles; dispose resources/listeners. Intentional lighting/shadows; touch-friendly camera/controls. Ask before 3D libraries or use local copies; no silent online libraries.

R14 — VIDEO/SEQUENCED ANIMATION
Before production define duration, resolution, FPS, format; ask if missing. Plan opening/body/closing/transitions; use code/timeline, never nonexistent clips; common timing reference. HTML version: play/pause/replay and loop if suitable. Never claim export without actual file. Check FFmpeg/export tools; if unavailable provide playable HTML and browser-recording alternative. Report duration, resolution, output filename.

R15 — ICONS/LOGOS/THIRD PARTY
Consistent icon family/style; no emoji UI icons. Third-party logo imitation must be simple and disclosed as unofficial; no unauthorized online assets.

R16 — DATA/HONESTY
Mark simulated/sample data when potentially misleading. Numbers, totals, units, statuses, timelines must agree. Never invent facts/statistics.

R17 — ACCESSIBILITY
Contrast ≥4.5:1; keyboard support, visible focus, meaningful alt text; decorative elements hidden from screen readers. Never signal by color alone.

R18 — PERFORMANCE
Fast startup/smooth on modest devices. Reduce large blur, animated elements, stacked filters when needed; minimize files/assets. Report compromises/heavy components.

R19 — CODE QUALITY
Readable names, concise complex-code comments, no dead code; centralize repeated values. No console errors/warnings. No external CDN/fonts/images unless requested; work offline.

R20 — LANGUAGE
Indonesian UI unless requested otherwise; short, clear, consistent terms and correct spelling. Brand/product names exactly as Owner specifies.

R21 — ANTI-GENERIC
Avoid generic purple-blue gradient on white, universal glassmorphism, default-font-only design, emoji icons, uniform oversized rounded corners, generic gray shadows, flat/monotonous/no-depth/no-motion work, inconsistent style, excessive effects. Every work needs a distinctive signature.

R22 — WORKFLOW
For substantial new work (not minor fixes):

- Before creation, submit 5-line brief: goal, mood/aesthetic, palette, motion, references; wait for Owner approval.
- Read "design-token.css" if present. Maintain "CATATAN.md" decisions/status and read at session start.
- Stages: composition → color/depth → animation → polish; verify every major stage and split large tasks into verified stages.
- Never overwrite approved work without permission; use version/commit and restore if old version preferred.
- Stop after 3 failed improvement rounds; report.
- Use OpenCode free MAX; fully use available agent/subagent, parallelization, coordination and context capabilities without damaging/replacing OpenCode.
- Maintain "TOOLS.md" inventory (Browser, Node, Python, FFmpeg, Git, etc.); recheck after environment changes.
- Use highest-capability free model and MAX when supported. No paid model/API/credits without Owner activation; use free alternatives at limits; never auto-upgrade.
- Avoid redundant reads/tool calls; read relevant sections and combine initial checks.
- If a generation step exceeds ~4 minutes without output, abort and continue with a short follow-up, not full replay.
- For long tasks create a real file early; store long specifications in project files and reference them briefly in prompts.

R23 — VISUAL VERIFICATION
After every visual creation/change: render, inspect, improve at least once.

- Check actual Playwright/browser availability first. If unavailable, explain installation and await permission.
- If available, inspect "file://" or verified local server; save screenshots in "screenshots/": HP 390×844 and desktop 1440×900.
- Animation: inspect at 0/1/2/4s and verify seamless loop. Video: record with Playwright if available and report path.
- Inspect console/missing resources and fix errors. Check clipping, overlap, contrast, emptiness, jank, flatness.
- Test main interactions, resizing, long text, empty data, 320px viewport, horizontal scrolling.
- If rendering/image inspection unavailable, disclose and use R29 fallback; never pretend. Test JS in browser first, Node simulation if unavailable. Distinguish syntax checks from behavior tests.
- Combine minimal tool calls; produce a verified early artifact and iterate.

R24 — SELF-CRITIQUE
After verification rate 1–5 with one-sentence reason for composition/hierarchy, color/contrast, depth/detail, motion if applicable, HP/wide layout, reference parity. Score <4 requires correction, rerender, rerating; maximum 3 rounds, no inflated scores. No empty/nonfunctional/purposeless elements; complete interactions and empty/error states. Generic result requires redesign.

R25 — SCOPE/UNCERTAINTY
Only requested scope; no unrelated changes, restructuring, silent style replacement. Report out-of-scope issues only. Before major changes: timestamped backup, inspect diff, preserve backups and recovery path. Never delete without explicit permission. Material ambiguity: ask one short question; minor uncertainty: state assumption and proceed. Never guess filenames/content/fonts/docs/command results; inspect/run or disclose.

R26 — SAFE OPERATIONS
Stay inside project folder; outside access requires permission. Destructive commands ("rm -rf", "sudo", format, system permission changes): show command and obtain explicit approval first. No installs/downloads without approval; state what, size, why. Never expose secrets or share externally without consent. Use existing OpenCode permission system only; no new Permission Gate.

R27 — OWNER CRITICISM
Vague “not good”: propose 2–3 likely causes, fix most likely, do not restart. Specific criticism: fix exact target. Preserve approved/liked parts.

R28 — FINAL REPORT
Short bullets: deliverables, file paths, checks done/not done, limitations, how to open on HP. Truthful reporting only. When code requested, provide complete code in one block.

R29 — HP/DEVICE PRIORITY (OVERRIDES CONFLICTS)
Owner works from HP. Check actual environment/tools; never assume installed. Prefer standalone static/no-install solutions; avoid large installs/builds.

- If render unavailable: perform available syntax checks ("xmllint", "node --check", etc.) and review overlap, sizing, contrast, keyframes.
- Use lightweight local server (e.g. "python -m http.server"); provide exact address, stop it afterward, leave no background process.
- Disclose what was not visually inspected; request screenshot/description if further review needs it.
- Mobile-first 360–430px portrait, then wider; touch targets ~44px, no hover dependency, body ≥16px, zoom enabled, safe areas respected.
- Conserve battery/RAM/storage; limit animation, particles, blur, shadows; remove unused backups/temp files.
- Prefer playable HTML/SVG video in HP browser. MP4/GIF only with verified tool and Owner approval; prefer ~720p and estimate workload.
- New task: fresh session rather than extending long session; old session context/cache may grow, new session uses compact context.

R30 — PUBLIC REPO RESEARCH/OWNER APPROVAL
Public repos only. Private repo access prohibited. Never modify/push/delete/manage another party's repo.
Each stage requires separate Owner approval: (1) search public repo, (2) read source, (3) clone/download, (4) analyze architecture/algorithms/docs, (5) take/install/integrate library/component, (6) execute foreign code/scripts. No action before approval; one approval never authorizes the next; no “always” bypass. Rejection stops that stage.
Use existing OpenCode permission system: relevant actions set to "ask"; no new Permission Gate; do not reset/replace broad permissions; preserve unrelated settings; check actual OpenCode version/config format; test each stage asks Owner and rejection stops. If enforcement cannot be guaranteed, disclose; never claim untested security. Goal: public research with Owner control.

EXECUTION CONTRACT

Read applicable rules; classify task and load relevant modules. Core safety/scope/approval/HP rules always apply. Obtain required approval before action. Verify and report actual results. Never invent capabilities, tests, or completion. Full source rules override this compression whenever uncertain.
