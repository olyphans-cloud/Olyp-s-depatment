#!/usr/bin/env python3
"""Helper TTS Cartesia lokal untuk produksi pemantik.

Pakai: python3 cartesia_tts.py "<kalimat>" <kunci-suara> <file.mp3>
Kunci suara: siti intan anisa safira ratna risa citra galang
API key dibaca dari ~/.config/cartesia/api_key (Termux home) — tidak pernah dicetak.
"""
import json
import sys
import urllib.request
from pathlib import Path

VOICES = {
    "siti": "b441c4fd-4910-4c55-ae56-f0291057e2cc",
    "intan": "f3b7c445-d015-40f7-a665-9595e0bc0c90",
    "anisa": "8f703c45-8cb6-4e0c-8015-5e8a9e260a8a",
    "safira": "9076f14a-5602-48a7-bfd1-67ef9b40dd6d",
    "ratna": "e78f5fbd-2445-42a2-bddc-2dee624330eb",
    "risa": "6a3fe952-63f8-4c99-865a-44887175ea26",
    "citra": "74546efd-3ac5-4c41-ba59-4756227f429a",
    "galang": "04b567df-2923-4b0c-896b-4b7df0a07e1a",
}
KEY_FILES = [
    Path("/data/data/com.termux/files/home/.config/cartesia/api_key"),
    Path.home() / ".config" / "cartesia" / "api_key",
]
API_URL = "https://api.cartesia.ai/tts/bytes"


def main():
    if len(sys.argv) != 4:
        print("usage: cartesia_tts.py \"<kalimat>\" <kunci-suara> <file.mp3>", file=sys.stderr)
        return 2
    text, voice_key, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    voice_id = VOICES.get(voice_key)
    if not voice_id:
        print("kunci suara tidak dikenal: %s (pilihan: %s)" % (voice_key, ", ".join(sorted(VOICES))), file=sys.stderr)
        return 2
    key = ""
    for kf in KEY_FILES:
        if kf.is_file():
            key = kf.read_text(encoding="utf-8").strip()
            break
    if not key:
        print("API key Cartesia tidak ditemukan di file lokal", file=sys.stderr)
        return 1
    payload = {
        "model_id": "sonic-3.6",
        "transcript": text,
        "voice": voice_id,
        "language": "id",
        "output_format": {"container": "mp3", "sample_rate": 44100, "bit_rate": 128000},
        "generation_config": {"speed": 0.85},
    }
    req = urllib.request.Request(
        API_URL, data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Cartesia-Version": "2026-08-14",
                 "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            audio = resp.read()
    except Exception as exc:
        print("Cartesia API gagal: %s" % type(exc).__name__, file=sys.stderr)
        return 1
    if not audio:
        print("Cartesia API mengembalikan audio kosong", file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(audio)
    print("OK %s %d bytes" % (out, len(audio)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
