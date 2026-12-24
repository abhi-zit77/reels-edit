#!/usr/bin/env python3
"""Word timings for a clip, in the shape every style here reads:  [{"w": "word", "s": 1.23, "e": 1.51}, ...]

    python3 ~/.claude/skills/reels-shared/tools/transcribe.py clip.mp4 [-o words.json] [--model small.en] [--from S --dur D]

Uses faster-whisper on the CPU. Check the words by eye afterwards: names and numbers are where it slips, and the
styles put every word on the frame it is spoken.
"""
import argparse, json, os, subprocess, sys, tempfile

if sys.platform == "win32":
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "reels-shared" / "windows"))
    from word_times import transcribe
    transcribe("transcribe", sys.argv[1:])
    raise SystemExit(0)

ap = argparse.ArgumentParser()
ap.add_argument("clip"); ap.add_argument("-o", "--out"); ap.add_argument("--model", default="small.en")
ap.add_argument("--from", dest="start", type=float, default=0.0); ap.add_argument("--dur", type=float)
A = ap.parse_args()
from faster_whisper import WhisperModel

wav = tempfile.mktemp(suffix=".wav")
cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(A.start)] + (["-t", str(A.dur)] if A.dur else []) + \
      ["-i", A.clip, "-vn", "-ac", "1", "-ar", "16000", wav]
subprocess.run(cmd, check=True)
model = WhisperModel(A.model, device="cpu", compute_type="int8")
segs, _ = model.transcribe(wav, word_timestamps=True, vad_filter=False, beam_size=5)
words = []
for s in segs:
    for w in s.words or []:
        t = w.word.strip()
        if t:
            words.append({"w": t, "s": round(w.start, 3), "e": round(w.end, 3)})
os.remove(wav)
out = A.out or os.path.splitext(A.clip)[0] + ".words.json"
json.dump(words, open(out, "w"), indent=0)
print("%d words -> %s" % (len(words), out))
print(" ".join(w["w"] for w in words))
