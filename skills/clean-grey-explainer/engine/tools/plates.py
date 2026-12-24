#!/usr/bin/env python3
"""The film inside the film. Cuts THIS film's own draft into the clips (vid) and stills (still) the scenes ask for,
so the browser, phone, flipbook or film strip in a scene plays real moving video.

    python3 tools/plates.py [--reuse]

1. reads work/events.json (tools/events.py): each clip's window and source second, and how many stills
2. renders renders/draft.mp4 from the current build (--reuse keeps an existing draft)
3. cuts each clip from stretches of the draft that show no clip or still themselves (those show grey boxes in the
   draft). A clip that starts at its o.from second runs on into the next clean stretch if it needs more time.
4. writes assets/plates/<id>.mp4, assets/stills/fNN.jpg and src/plates.json, then rebuilds

Run it after the real voice is in and the scenes are final: every later change to the scenes means running it again.
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import json, pathlib, subprocess, sys

root = pathlib.Path(__file__).resolve().parent.parent
cfg = json.load(open(root / "project.json"))
HF = cfg.get("hyperframes") or "hyperframes"
words = json.load(open(root / "work" / "words.json"))
DUR = round(words[-1][2] + cfg["tail"], 1)
evp = root / "work" / "events.json"
if not evp.exists(): sys.exit("run tools/events.py first (python3 reel.py build does it)")
ev = json.load(open(evp))
pjf = root / "src" / "plates.json"
keep = [q for q in json.load(open(pjf)) if q.get("keep")] if pjf.exists() else []     # footage placed by hand (docs/plates.md)
if not ev["plates"] and not ev["stills"]:
    print("plates: the scenes use no vid() or still(): nothing to cut")
    if keep: json.dump(keep, open(pjf, "w"), indent=1)
    else: pjf.unlink(missing_ok=True)
    sys.exit(0)

draft = root / "renders" / "draft.mp4"
if "--reuse" not in sys.argv or not draft.exists():
    (root / "renders").mkdir(exist_ok=True)
    print("plates: rendering the draft to cut from ...")
    r = subprocess.run([*hf_argv(HF), "render", "-q", "draft", "-o", str(draft)], cwd=root, capture_output=True, text=True)
    if r.returncode != 0 or not draft.exists(): print((r.stdout or "")[-2000:], (r.stderr or "")[-2000:]); sys.exit("!! draft render failed")

# stretches of the draft that show no clip or still
bad = sorted([(p["start"], p["end"]) for p in ev["plates"]] + [tuple(s) for s in ev.get("stillScenes", [])])
M = 0.25
free, pos = [], 0.15
for a, b in bad:
    a, b = a - M, b + M
    if a > pos + 0.6: free.append([pos, a])
    pos = max(pos, b)
if DUR - 0.1 > pos + 0.6: free.append([pos, DUR - 0.1])
if sum(b - a for a, b in free) < 2: sys.exit("!! almost the whole film is clips: there is nothing clean to cut them from")
print("plates: clean stretches of the draft:", ", ".join(f"{a:.1f}-{b:.1f}" for a, b in free))

def pieces(start, need):
    k = next((i for i, (a, b) in enumerate(free) if a <= start < b - 0.2), None)
    if k is None:
        k = next((i for i, (a, b) in enumerate(free) if a > start), 0)
        print(f"   from {start:.2f} s is not a clean stretch: starting at {free[k][0]:.2f} s instead"); start = free[k][0]
    out, p = [], start
    while need > 0.02:
        a, b = free[k]; take = min(need, b - p)
        if take > 0.05: out.append((p, take)); need -= take
        k = (k + 1) % len(free); p = free[k][0]
    return out

def ff(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)

pd = root / "assets" / "plates"; pd.mkdir(parents=True, exist_ok=True)
tmp = root / "work" / "cut"; tmp.mkdir(parents=True, exist_ok=True)
W2, H2 = cfg["size"]
seen, plates, auto = {}, [], 0
for p in ev["plates"]:
    if p["id"] in seen:
        q = seen[p["id"]]; q["start"] = min(q["start"], p["start"]); q["end"] = max(q["end"], p["end"]); q["w"] = max(q["w"], p["w"]); continue
    seen[p["id"]] = dict(p); plates.append(seen[p["id"]])
spec = []
for p in plates:
    need = p["end"] - p["start"] + 0.1
    src = p["from"] if p["from"] is not None else free[auto % len(free)][0] + 0.15
    if p["from"] is None: auto += 1
    parts = pieces(src, need)
    scale = (W2, H2) if p["w"] > W2 / 2 else (W2 // 2, H2 // 2)
    names = []
    for i, (a, t) in enumerate(parts):
        f = tmp / f"{p['id']}-{i}.mp4"; names.append(f.name)
        ff("-ss", f"{a:.3f}", "-t", f"{t:.3f}", "-i", draft, "-an", "-vf", f"scale={scale[0]}:{scale[1]},fps=30", "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-g", "15", "-pix_fmt", "yuv420p", f)
    (tmp / f"{p['id']}.txt").write_text("".join(f"file '{n}'\n" for n in names))
    ff("-f", "concat", "-safe", "0", "-i", tmp / f"{p['id']}.txt", "-c", "copy", pd / f"{p['id']}.mp4")
    spec.append({"id": p["id"], "src": f"assets/plates/{p['id']}.mp4", "start": round(p["start"], 3), "end": round(p["end"], 3), "media_start": 0, "length": round(need, 2)})
    print(f"   {p['id']}: film {p['start']:.2f}-{p['end']:.2f} s, cut from " + " + ".join(f"{a:.1f}-{a + t:.1f}" for a, t in parts))
ids = {q["id"] for q in spec}
json.dump(spec + [q for q in keep if q["id"] not in ids], open(pjf, "w"), indent=1)

N = ev["stills"]
if N:
    inside = lambda t: any(a + 0.05 <= t <= b - 0.05 for a, b in free)
    cand = [w[2] - 0.02 for w in words if w[0].rstrip("\"')").endswith((".", "?", "!")) and inside(w[2] - 0.02)]
    for a, b in free:
        t = a + 0.75
        while t < b - 0.3: cand.append(t); t += 1.5
    cand = sorted(set(round(t, 2) for t in cand))
    pick = [cand[round(k * (len(cand) - 1) / max(1, N - 1))] for k in range(N)] if len(cand) >= N else (cand * N)[:N]
    sd = root / "assets" / "stills"; sd.mkdir(parents=True, exist_ok=True)
    for k, t in enumerate(pick, 1):
        ff("-ss", f"{t:.2f}", "-i", draft, "-frames:v", "1", "-vf", f"scale={W2 // 2}:{H2 // 2}", "-q:v", "3", sd / f"f{k:02d}.jpg")
    print(f"   {N} stills from the draft at " + ", ".join(f"{t:.1f}" for t in pick))
subprocess.run([sys.executable, str(root / "src" / "build.py")], check=True)
