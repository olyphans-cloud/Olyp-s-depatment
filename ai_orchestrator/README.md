# AI Orchestrator Foundation (OLYPHANTS)

Komponen ini dipindahkan dari OLYPHANTS_VIDEO_STUDIO (backup ubuntu2 proot) sebagai **fondasi AI Orchestrator**.
Status: **TERPASANG, BELUM DIAKTIFKAN** sebagai orchestrator penuh.

## Isi
- `config.json` - konfigurasi non-rahasia (provider, model, base URL, role kandidat)
- `loader.py` - memuat env/config tanpa mengaktifkan alur kerja
- `verify.py` - verifikasi konektivitas 3 API key (tanpa mencetak secret)
- `providers/yomi.py` - rotasi/failover 3 key Groq
- `providers/qwen.py` - client Qwen via Groq OpenAI-compatible API
- `providers/engines.py` - registry engine (sumber lama, referensi)
- `adapters_kaktus_agents.py` - adapter capability read-only (referensi dari sumber)

## Rahasia
Kunci API disimpan di `.orchestrator/ai_provider.env` (chmod 600), **bukan** di source code.
Jangan commit/print/log nilai kunci.

## Batasan tahap ini
- Tidak ada alur kerja orchestrator otomatis.
- Tidak ada delegasi tugas otomatis.
- Tidak ada restart layanan produksi.
- OpenCode tetap execution engine existing.
