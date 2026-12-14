# Skill di OpenCode — gunanya apa?

Sumber: https://opencode.ai/docs/skills/ (dicek 2026-12-12, OpenCode v1.19.6)

## Inti
Skill = paket instruksi reusable untuk tugas tertentu, berisi `SKILL.md`
plus skrip/referensi pendukung. Tujuannya: agent tidak perlu menjejalkan semua
instruksi ke setiap prompt — instruksi hanya dimuat saat relevan.

## Cara kerja
- OpenCode hanya mengiklankan **ID + nama + deskripsi** skill ke model.
- Saat tugas cocok, agent memanggil tool `skill` dan baru isi Markdown-nya
  dimasukkan ke konteks. Ini menghemat token/konteks.
- Bisa dipanggil manual dengan menulis `@skill-id` di prompt.

## Lokasi penemuan
- Global: `~/.config/opencode/skills`
- Proyek: `.opencode/skills`
- Kompatibilitas: `.claude/skills`, `.agents/skills`
- Bisa ditambah lewat array `skills` di `opencode.jsonc`

## Struktur
```
.opencode/skills/
└── git-release/
    ├── SKILL.md          (wajib, ada frontmatter name/description)
    ├── scripts/
    └── references/
```

## Di sesi ini
Skill yang tersedia: `customize-opencode` (bawaan) — khusus mengedit
konfigurasi OpenCode sendiri (opencode.json, agent, plugin, permission).
Belum ada skill khusus proyek WP ini.

## Catatan
- `metadata.opencode/autoinvoke: false` → skill disembunyikan dari model
  tapi masih bisa dipanggil manual.
- ID skill ditentukan dari nama file/folder (case-sensitive), bukan `name`.
