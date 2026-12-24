"""Word timings for a clip or a whole episode, with faster-whisper (CPU, Linux or macOS).

    transcribe.py <audio.wav> <out.json> [--model small.en] [--lang en]

Writes [{"w": word, "s": start, "e": end, "p": prob}, ...] in seconds from the start of the audio.
Words keep their punctuation ("cats.") so sentence ends can be found.
"""
import json, sys, argparse

if sys.platform == "win32":
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "reels-shared" / "windows"))
    from word_times import transcribe
    transcribe("podcast-words", sys.argv[1:])
    raise SystemExit(0)

ap = argparse.ArgumentParser()
ap.add_argument("audio"); ap.add_argument("out")
ap.add_argument("--model", default="small.en")
ap.add_argument("--lang", default="en")
a = ap.parse_args()

from faster_whisper import WhisperModel
model = WhisperModel(a.model, device="cpu", compute_type="int8")
segs, info = model.transcribe(a.audio, language=a.lang, word_timestamps=True, vad_filter=True,
                              vad_parameters={"min_silence_duration_ms": 300}, beam_size=5,
                              condition_on_previous_text=False)
out = []
for s in segs:
    for w in s.words or []:
        t = w.word.strip()
        if not t: continue
        out.append({"w": t, "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)})
# whisper sometimes gives a word zero length: give it 80 ms or up to the next word
for i, w in enumerate(out):
    if w["e"] - w["s"] < 0.08:
        nxt = out[i + 1]["s"] if i + 1 < len(out) else w["s"] + 0.2
        w["e"] = round(min(w["s"] + 0.08, max(nxt, w["s"] + 0.04)), 3)
json.dump(out, open(a.out, "w"), indent=0)
print(f"{len(out)} words, {out[-1]['e'] if out else 0:.1f} s -> {a.out}")
