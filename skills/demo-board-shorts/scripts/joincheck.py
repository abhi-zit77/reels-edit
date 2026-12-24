"""joincheck.py RD [threshold dB]: the silence at every cut and every long pause inside a take, on edit_audio_voice.wav.

Targets: a sentence change 0.17-0.30 s (under ~0.15 reads rushed, over ~0.31 drags); a join in the middle of a sentence
0.05-0.15 s. Pins that land there (read both in $WORK/env.txt, 10 ms frames): end = where the last word decays under
the quiet level + 0.06 s (a final plosive like the "d" in "around" bursts after a short closure: keep it), start = 0.06 s
before the frame the next word first goes over it (0.08-0.10 s before a soft S or F). Breaths between sentences sit just
above the room tone, so cut through them rather than around them. Speech is anything 6 dB over the room's noise floor,
measured per clip, because a fixed threshold sees no silence at all in a noisy room.
"""
import json, os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "long-video-to-reels/scripts"))
from reel_paths import FFMPEG as FF  # noqa: E402

RD = sys.argv[1]
SRC = f"{RD}/edit_audio_voice.wav" if os.path.exists(f"{RD}/edit_audio_voice.wav") else f"{RD}/edit_audio.wav"
raw = subprocess.run([FF, "-v", "error", "-i", SRC, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32)
hop = 160
n = len(x) // hop
e = 10 * np.log10((x[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-10)
e = np.convolve(e, np.ones(3) / 3, mode="same")              # a stop consonant isn't a pause
floor = float(np.percentile(e, 10))
thr = float(sys.argv[2]) if len(sys.argv) > 2 else floor + 6
speech = e > thr
cuts = json.load(open(f"{RD}/cuts.json"))["cuts"]
W = json.load(open(f"{RD}/words.json"))
word = lambda w: w["w"].strip()


def gap(t):
    i = a = b = int(t * 100)
    while a > 0 and not speech[a]: a -= 1
    while b < n - 1 and not speech[b]: b += 1
    return (b - a) / 100


print(f"noise floor {floor:.0f} dB, speech over {thr:.0f} dB")
bad = 0
for c in cuts:
    prev = [w for w in W if w["s"] < c - 0.03][-1]
    nxt = [w for w in W if w["s"] >= c - 0.02][0]
    g = gap(c)
    sentence = word(prev)[-1:] in ".?!" and word(nxt)[:1].isupper()     # "website. | to make..." is mid-sentence
    lo, hi = (0.17, 0.30) if sentence else (0.0, 0.25)            # mid-sentence: run on, or a short beat (beat.py)
    flag = "" if lo <= g <= hi else ("  <- rushed" if g < lo else "  <- too long")
    bad += bool(flag)
    print(f"  cut {c:6.2f}: {g:4.2f} s  ...{word(prev)} | {word(nxt)}...{flag}")
print("pauses inside takes over 0.4 s:")
i = 0
while i < n:
    if speech[i]: i += 1; continue
    j = i
    while j < n and not speech[j]: j += 1
    d, mid = (j - i) / 100, (i + j) / 200
    if d > 0.4 and 0.2 < mid < n / 100 - 0.2 and not any(abs(mid - c) < 0.3 for c in cuts):
        prev = [w for w in W if w["s"] < mid]
        nxt = [w for w in W if w["s"] >= mid]
        print(f"  {i / 100:6.2f}-{j / 100:6.2f} {d:4.2f} s  ...{word(prev[-1]) if prev else ''} | {word(nxt[0]) if nxt else ''}...")
    i = j
print("joins: all natural" if not bad else f"joins: {bad} to fix")
