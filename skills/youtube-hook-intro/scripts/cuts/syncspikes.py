#!/usr/bin/env python3
"""syncspikes.py VIDEO EDL.json START_FRAME [--fps 29.97]
Checks picture timing against the cut list: every hard cut in the EDL makes a jump in the picture. For each EDL cut,
find the frame offset (within +-20) of the largest frame-to-frame change and report the spread of offsets.
In sync -> the clear spikes sit at offset 0."""
import json, os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import FFMPEG as FF
video, edl_p, start = sys.argv[1], sys.argv[2], int(sys.argv[3])
FPS = 30000 / 1001
segs = json.load(open(edl_p))["segments"]
cuts, c = [], 0
for s, e in segs:
    if c: cuts.append(c)
    c += e - s
total = c
W, H = 96, 54
cmd = [FF, "-v", "error", "-ss", f"{start / FPS:.6f}", "-i", video, "-frames:v", str(total), "-vf", f"scale={W}:{H},format=gray",
       "-f", "rawvideo", "-"]
raw = subprocess.run(cmd, capture_output=True).stdout
n = len(raw) // (W * H)
fr = np.frombuffer(raw[: n * W * H], np.uint8).reshape(n, H, W).astype(np.float32)
d = np.zeros(n)
d[1:] = np.abs(fr[1:] - fr[:-1]).mean(axis=(1, 2))
print(f"frames read {n} of {total}")
lags, clear = [], 0
for c in cuts:
    if c - 25 < 1 or c + 25 >= n: continue
    win = d[c - 20: c + 21]
    k = int(np.argmax(win)); lag = k - 20
    base = np.median(np.concatenate([d[c - 25: c - 3], d[c + 4: c + 25]])) + 0.05
    if win[k] / base >= 3:
        clear += 1; lags.append(lag)
hist = {}
for l in lags: hist[l] = hist.get(l, 0) + 1
at0 = hist.get(0, 0)
print(f"cuts {len(cuts)}, clear spikes {clear}, at offset 0: {at0} ({at0 / max(clear, 1) * 100:.0f}%)")
print("offset histogram:", dict(sorted(hist.items())))
