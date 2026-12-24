"""mksrt.py VIDEO OUT.srt [fix.json]: captions from what the recogniser hears in the FINAL audio, not from mapped source words.
fix.json corrects names and brands it mishears: [["regular expression", "right spelling"], ...], case ignored.
It also writes OUT.words.json, to compare with the words the cut list expects."""
import sys, json, subprocess, os, re, tempfile
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import FFMPEG as FF, tool_command
STT = tool_command("stt2")
if len(sys.argv) < 3: sys.exit(__doc__)
FIX = [(r"\b1st\b", "first"), (r"\b2nd\b", "second"), (r"\b3rd\b", "third")] + (json.load(open(sys.argv[3])) if len(sys.argv) > 3 else [])
vid, out = sys.argv[1:3]
tmp = tempfile.mkdtemp(); wav, jl = f"{tmp}/a.wav", f"{tmp}/a.jsonl"
subprocess.run([FF, "-v", "error", "-y", "-i", vid, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
subprocess.run([*STT, wav, jl], capture_output=True)
Wd = [json.loads(l) for l in open(jl)]
json.dump(Wd, open(out.replace(".srt", ".words.json"), "w"))
caps, cur = [], []
def flush():
    global cur
    if cur: caps.append(cur); cur = []
for i, x in enumerate(Wd):
    w = x["w"].strip()
    if not w: continue
    if cur and (x["s"] - cur[-1]["e"] > 0.9 or x["s"] - cur[0]["s"] > 5.5 or len(" ".join(c["w"].strip() for c in cur) + " " + w) > 74): flush()
    cur.append(x)
    txt = " ".join(c["w"].strip() for c in cur)
    if re.search(r"[.?!]$", w) and len(txt) > 28: flush()
    elif w.endswith(",") and len(txt) > 56: flush()
flush()
def ts(t):
    ms = int(round(t * 1000)); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
def wrap(t):
    if len(t) <= 42: return t
    ws = t.split(); best = None
    for k in range(1, len(ws)):
        a, b = " ".join(ws[:k]), " ".join(ws[k:])
        sc = abs(len(a) - len(b)) + (0 if max(len(a), len(b)) <= 42 else 50)
        if best is None or sc < best[0]: best = (sc, a + "\n" + b)
    return best[1]
with open(out, "w") as f:
    for n, c in enumerate(caps):
        t = " ".join(x["w"].strip() for x in c)
        for a, b in FIX: t = re.sub(a, b, t, flags=re.I)
        s = c[0]["s"]; e = max(c[-1]["e"] + .25, s + .9)
        if n + 1 < len(caps): e = min(e, caps[n + 1][0]["s"] - .02)
        f.write(f"{n + 1}\n{ts(s)} --> {ts(e)}\n{wrap(t)}\n\n")
print(len(caps), "captions ->", out)
