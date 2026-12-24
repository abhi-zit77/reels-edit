#!/usr/bin/env python3
"""stt_whisper.py <in.wav> <out.jsonl>: the same job as stt2.swift for Macs older than macOS 26, with faster-whisper.
One JSON line per word: {"s", "e", "w"}. REELS_LANG picks the language (en-US default); English uses the small.en
model, anything else the multilingual small model. setup.sh puts it in place as $REELS_HOME/_tools/stt2."""
import json, os, sys

if sys.platform == "win32":
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "reels-shared" / "windows"))
    from word_times import transcribe
    transcribe("stt2", sys.argv[1:])
    raise SystemExit(0)

from faster_whisper import WhisperModel

src, out = sys.argv[1], sys.argv[2]
lang = os.environ.get("REELS_LANG", "en-US").split("-")[0].lower()
model = WhisperModel(os.environ.get("REELS_WHISPER") or ("small.en" if lang == "en" else "small"), device="cpu", compute_type="int8")
segs, _ = model.transcribe(src, language=lang, word_timestamps=True, vad_filter=False, beam_size=5)
with open(out, "w") as f:
    n = 0
    for s in segs:
        for w in s.words or []:
            if w.word.strip():
                f.write(json.dumps({"s": round(w.start, 3), "e": round(w.end, 3), "w": w.word}) + "\n"); n += 1
print("words:", n)
