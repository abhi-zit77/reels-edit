"""sc_words.py <part>: words.json (edit times, re-timed from the audio) and cuts.json for the edl safecut wrote"""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "long-video-to-reels/scripts"))
from sc_lib import *
import retime
part = sys.argv[1]; RD = f"{W}/{part}"
seg = json.load(open(f"{RD}/edl.json"))["segments"]
cum, c = [], 0
for s, e in seg: cum.append(c); c += e - s
total = c * FR
words, used = [], set()
for (s, e), c0 in zip(seg, cum):
    a, b = s * FR, e * FR
    for i, w in enumerate(WORDS):
        if w["e"] < a - 1 or w["s"] > b: continue
        mid = (w["s"] + w["e"]) / 2
        if a - 0.02 <= w["s"] < b - 0.05 or (w["s"] < a < w["e"] - 0.08 and mid > a):
            hit = c0 * FR + max(0.0, w["s"] - a)
            words.append(dict(i=i, w=w["w"].strip(), s=round(hit, 3), e=round(min(c0 * FR + (b - a), hit + (w["e"] - w["s"])), 3)))
cuts = [round(c0 * FR, 3) for c0 in cum[1:]]
soft = []
for k in range(1, len(seg)):
    gap = (seg[k][0] - seg[k - 1][1]) * FR
    before = [w for w in words if w["s"] < cuts[k - 1] - 0.02]
    if 0 <= gap < 2.5 and before and before[-1]["w"][-1:] not in ".?!": soft.append(cuts[k - 1])
json.dump({"total": round(total, 3), "cuts": cuts, "soft": soft}, open(f"{RD}/cuts.json", "w"))
class Src: pass
src = Src(); src.work = W; src.RAW = RAW; src.n = len(RAW)
out = retime.run(RD, [(s, e, src) for s, e in seg], words)
json.dump(words, open(f"{RD}/words.json", "w"), indent=0)
print(f"{part}: {len(seg)} segments, {total:.2f} s, {len(cuts)} cuts ({len(soft)} soft), {len(words)} words")
print(" ".join(w["w"] for w in words)[:1500])
