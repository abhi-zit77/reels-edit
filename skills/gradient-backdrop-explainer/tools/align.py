#!/usr/bin/env python3
"""align.py VOICE.wav WORDS.json [language]: refine English word times with wav2vec2 forced alignment.
WORDS.json is [[word, start, end], ...] and is rewritten in place. Whisper alone can be half a second out, which shows
when every graphic lands on a word. Re-runs itself in a Python that has torchaudio; without one it keeps the times and says so."""
import glob, json, os, re, subprocess, sys, tempfile
language = sys.argv[3] if len(sys.argv) > 3 else os.environ.get("REELS_LANG", "en")
if language.lower().replace("_", "-").split("-")[0] != "en":
    print(f"Keeping the transcribed word times for {language}. This CTC model aligns English.")
    sys.exit(0)
try:
    import torch, torchaudio
    from torchaudio.functional import forced_align, merge_tokens
except ImportError:
    if alternate := os.environ.get("REELS_ALIGN_PYTHON"):
        if not os.environ.get("BD_ALIGN"):
            sys.exit(subprocess.call([alternate, os.path.abspath(__file__), *sys.argv[1:]], env={**os.environ, "BD_ALIGN": "1"}))
    for py in sorted(glob.glob(os.path.expanduser("~/.cache/*/bin/python3")) + glob.glob(os.path.expanduser("~/.cache/*/*/bin/python3"))):
        if not os.environ.get("BD_ALIGN") and subprocess.run([py, "-c", "import torch, torchaudio, numpy"], capture_output=True).returncode == 0:
            sys.exit(subprocess.run([py, "-W", "ignore", os.path.abspath(__file__), *sys.argv[1:]], env={**os.environ, "BD_ALIGN": "1"}).returncode)
    print("no Python with torchaudio found: the word times are Whisper's and can be off. Check them against the sound."); sys.exit(0)
import numpy as np
G = json.load(open(sys.argv[2])); raw = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
if not G:
    print("No words to align."); sys.exit(0)
clean = [re.sub(r"[^A-Z']", "", w[0].upper().replace("’", "'")) for w in G]; ids = [i for i, c in enumerate(clean) if c]
if not ids:
    print("Keeping the existing times. The segment contains no English letters."); sys.exit(0)
x = torch.tensor(np.frombuffer(raw, np.float32).copy())[None]; b = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H; m = b.get_model().eval(); L = b.get_labels()
with torch.inference_mode(): e = torch.log_softmax(m(x)[0], -1)
a, s = forced_align(e, torch.tensor([[L.index(c) for c in "|".join(clean[i] for i in ids)]]), blank=0); r = x.shape[1] / e.shape[1] / 16000; groups, cur = [], []
for t in merge_tokens(a[0], s[0].exp()):
    if L[t.token] == "|": groups.append(cur); cur = []
    else: cur.append((t.start * r, t.end * r, float(t.score)))
groups.append(cur); out = [list(w) for w in G]; low = []
for i, c in zip(ids, groups):
    out[i][1:] = [round(c[0][0], 3), round(c[-1][1], 3)]; p = sum(q[2] for q in c) / len(c)
    if p < .5: low.append(f"{G[i][0]}@{c[0][0]:.2f}")
for i in range(len(out)):                                     # words written in digits: keep them between their neighbours
    if i not in ids:
        lo = out[i - 1][2] if i else 0; hi = out[i + 1][1] if i + 1 < len(out) else out[i][2]
        out[i][1] = round(min(max(out[i][1], lo + .02), max(lo + .02, hi - .1)), 3); out[i][2] = round(max(out[i][1] + .1, hi - .02), 3)
with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=os.path.dirname(os.path.abspath(sys.argv[2])), delete=False) as result:
    json.dump(out, result)
os.replace(result.name, sys.argv[2])
mv = [f"{o[0]} {g[1]:.2f}>{o[1]:.2f}" for o, g in zip(out, G) if abs(o[1] - g[1]) > .15]
print(f"aligned {len(out)} words; moved: {', '.join(mv) or 'none'}" + (f"\nnot sure about: {', '.join(low)}" if low else ""))
