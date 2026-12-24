#!/usr/bin/env python3
"""new_reel.py <project> <cut folder> [--headline 3.2]

Starts a reel from a folder made by cutreel.py (cut_4k.mp4, voice.wav, words.json, joins.json).
It copies the engine, fonts, sounds and music in, then works out from the footage:
  build/words_aligned.json   the words, none earlier than the voice
  build/plan.py              the plan to edit: the framing for each layout, every jump in the footage, caption phrases for the whole reel
  assets/v/hook_matte.mp4    the speaker cut out for the first seconds (only the light uses it, to pass behind the head)
  words.txt, qa/faces.jpg    the words with index, second and frame; the framings to look at
Then edit build/plan.py (docs/plan.md) and run build/check.py."""
import argparse, json, os, shutil, statistics, subprocess, sys, tempfile, numpy as np, cv2
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FR = 1001 / 30000; FACE = 296.          # the face height these framings were tuned on, in 4K pixels: other framings are scaled to it
A = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
A.add_argument("project")
A.add_argument("cut")
A.add_argument("--headline", type=float, default=3.2)
track = A.add_mutually_exclusive_group()
track.add_argument("--music", default=os.path.join(S, "assets/music/bed-calm.wav"))
track.add_argument("--no-music", action="store_true")
A = A.parse_args()
P = os.path.abspath(A.project)
C = os.path.abspath(A.cut)
if os.path.exists(P + "/build/plan.py"): sys.exit("there is already a plan in " + P + ": pick another folder")
for d in ("build/ui", "assets/v", "assets/audio", "assets/ref", "qa/_w", "renders"): os.makedirs(P + "/" + d, exist_ok=True)
shutil.copytree(S + "/engine", P + "/build", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "render.log", "renders", ".hyperframes"))
for d in ("fonts", "sfx"): shutil.copytree(S + "/assets/" + d, P + "/assets/" + d, dirs_exist_ok=True)
if not A.no_music:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", A.music, "-vn", "-ar", "48000",
                    "-ac", "2", "-c:a", "pcm_s24le", P + "/assets/audio/music.wav"], check=True)
shutil.copy(C + "/voice.wav", P + "/assets/audio/")
shutil.copy(C + "/cut_4k.mp4", P + "/assets/v/")
for f in ("hyperframes.json", "package.json"): shutil.copy(S + "/engine/ui/" + f, P + "/")
cut = P + "/assets/v/cut_4k.mp4"; J = json.load(open(C + "/joins.json")); W = json.load(open(C + "/words.json"))
# ---- words: whisper's starts run early after a pause; a word waits until the voice is there
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", C + "/voice.wav", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32); n = len(x) // 80; e = 20 * np.log10(np.sqrt((x[:n * 80].reshape(n, 80) ** 2).mean(1)) + 1e-5); fl = np.percentile(e[e > -75], 8) + 9
for i, w in enumerate(W):
    a, b = int(w["s"] * 200), int(min(w["e"] - .05, W[i + 1]["s"] if i + 1 < len(W) else 1e9) * 200); w["asr"] = w["s"]; k = a
    while k < b and k < n and e[k:k + 3].mean() < fl: k += 1
    if a < k < b: w["s"] = round(k / 200, 3)
json.dump(W, open(P + "/build/words_aligned.json", "w"), indent=0); open(P + "/words.txt", "w").write("\n".join("%4d  %7.2f  f%-5d %s" % (i, w["s"], round(w["s"] / FR), w["w"]) for i, w in enumerate(W)) + "\n")
# ---- every jump: the joins, and any the footage already had
c = cv2.VideoCapture(cut); prev = None; D = [0.]; G = {}; NF = 0
while True:
    o, f = c.read()
    if not o: break
    if NF % 4 == 0: G[NF] = cv2.cvtColor(cv2.resize(f, (960, 540), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    g = cv2.GaussianBlur(cv2.resize(f, (480, 270), interpolation=cv2.INTER_AREA), (0, 0), 1.2)
    if prev is not None: D.append(float(np.abs(g.astype(np.float32) - prev).mean()))
    prev = g.astype(np.float32); NF += 1
D = np.array(D); jn = {round(t / FR) for t in J["joins"]}; found = {i for i in range(2, NF - 2) if D[i] > 1.1 and D[i] > 2.3 * (np.median(np.r_[D[max(1, i - 6):i], D[i + 1:i + 7]]) + .15)}
jumps = sorted(jn | {i for i in found if not any(abs(i - j) < 3 for j in jn)})
# ---- where the speaker is
GK = os.path.join(os.path.dirname(S), "glowing-keywords", "tools")          # the person cutout and the face finder live in that skill
def swift(name, src, *a):
    if os.name == "nt":
        from reels_runtime import native_command
        cmd = native_command("face-normalized" if name == "face" else name)
        return subprocess.run([*cmd, *a], check=True, stdout=subprocess.PIPE, text=True).stdout
    out = os.path.expanduser("~/.cache/glowing-keywords/" + name); os.makedirs(os.path.dirname(out), exist_ok=True)
    if not os.path.exists(out): subprocess.run(["swiftc", "-O", src, "-o", out], check=True, stderr=subprocess.DEVNULL)
    return subprocess.run([out, *a], capture_output=True, text=True).stdout
T = tempfile.mkdtemp(); sys.path.insert(0, GK); import prep as gp; open(T + "/face.swift", "w").write(gp.FACE_SWIFT); shots = []
for k in range(12): c.set(1, int((k + .5) * NF / 12)); o, f = c.read(); p = "%s/f%02d.jpg" % (T, k); cv2.imwrite(p, cv2.resize(f, (1920, 1080))); shots.append(p)
F = [list(map(float, l.split())) for l in swift("face", T + "/face.swift", *shots).splitlines() if l.strip()]
if not F: sys.exit("no face found in the cut: this style needs a person on camera")
cx, cy, fw, fh = (statistics.median(q[i] for q in F) for i in range(4)); cx *= 3840; cy *= 2160; fh *= 2160; EYE = (round(cx), round(cy - .24 * fh)); z = FACE / fh
LAY = {}; warn = []
for L, (s, X, Y, q) in {"W": (.81, 570, 972, 0), "F": (1.06, 540, 722, 0), "S": (.875, 540, 1322, 1), "P": (1.25, 540, 832, 0)}.items():
    s2 = s * z; need = max(X / EYE[0], (1080 - X) / (3840 - EYE[0]), (1920 - Y) / (2160 - EYE[1])); top = (Y - (960 if q else 0)) / EYE[1]
    if s2 < need: warn.append("%s: the frame would run out at %.2f, so the speaker is shown larger (%.2f)" % (L, s2, need + .005)); s2 = need + .005
    if s2 < top * .8: warn.append("%s: %d px above the picture will be stretched wall; lower Y or raise the scale if it shows" % (L, (top - s2) * EYE[1]))
    if s2 > 1.45: warn.append("%s: %.2fx the 4K pixels, it will look soft" % (L, s2))
    if L == "P" and s2 < LAY["F"][0] * 1.16: s2 = min(1.45, LAY["F"][0] * 1.18)          # a punch has to read as one
    LAY[L] = (round(s2, 3), X, Y, q)
l = min(EYE[0] - X / s for s, X, _, _ in LAY.values()); r = max(EYE[0] + (1080 - X) / s for s, X, _, _ in LAY.values()); x0 = max(0, int(l - 90) // 2 * 2); CROP = (x0, min(3840 - x0, int(r + 90 - x0) // 2 * 2))
# ---- small nudges of the camera between recordings: each shot's still picture of the room is slid over the longest shot's until they match best. Only a clear win counts
seg = [0] + jumps + [NF]; best = max(range(len(seg) - 1), key=lambda i: seg[i + 1] - seg[i])
def still(i):                                                           # the shot's median picture with its light taken out: edges only, all equally strong, so a screen or lamp that changed doesn't count
    k = [G[k] for k in sorted(G) if seg[i] <= k < seg[i + 1]]
    if not k: return None
    a = np.median(np.stack(k[::max(1, len(k) // 12)]), 0).astype(np.float32); b = cv2.GaussianBlur(a, (0, 0), 1.2) - cv2.GaussianBlur(a, (0, 0), 8); return b / (np.sqrt(cv2.GaussianBlur(b * b, (0, 0), 12)) + 1.5)
m = np.ones((540, 960), np.float32); bx = int(cx / 4); bw = int(fh / 4 * 2.4); m[:, max(0, bx - bw):bx + bw] = 0; m[380:] = 0; m[:12] = m[:, :12] = m[:, -12:] = 0; m = m > 0; ref = still(best); shift = []; found_ = False
for i in range(len(seg) - 1):
    a = still(i); d = (0., 0.)
    if a is not None and i != best:
        cost = lambda dx, dy: float(np.abs(cv2.warpAffine(a, np.float32([[1, 0, -dx], [0, 1, -dy]]), (960, 540)) - ref)[m].mean()); c0 = cost(0, 0); g = min((cost(x_, y_), x_, y_) for x_ in np.arange(-3, 3.1, .5) for y_ in np.arange(-3, 3.1, .5)); g = min((cost(g[1] + x_, g[2] + y_), g[1] + x_, g[2] + y_) for x_ in np.arange(-.4, .41, .1) for y_ in np.arange(-.4, .41, .1))
        if g[0] < c0 * .9 and np.hypot(g[1], g[2]) >= .25: d = (round(g[1] * 4, 1), round(g[2] * 4, 1)); found_ = True
    shift.append((seg[i + 1], *d))
if not found_: shift = []
# ---- captions: 2 to 5 words, broken at pauses and sentence ends, narrow enough to stay on one line
from PIL import ImageFont
ft = ImageFont.truetype(S + "/assets/fonts/InterTight-Variable.ttf", 58); ft.set_variation_by_axes([640]); CAP = []; wide = lambda a, b: ft.getlength(" ".join(q["w"] for q in W[a:b + 1])) * .97
SMALL = set("a an the to of in on and or but so is it's that this we i you my our with for at as if be kind their your i'm can will would".split()); a = 0
while a < len(W):                                                       # one sentence, or one breath, at a time: the split that costs least. Never over 760 px or five words; one-word lines and lines ending on a small word cost
    z = a
    while z + 1 < len(W) and W[z]["w"][-1:] not in ".?!" and W[z + 1]["s"] - W[z]["e"] <= .35: z += 1
    best = {a: (0., [])}
    for b in range(a, z + 1):
        for k in range(max(a, b - 4), b + 1):
            if k not in best or wide(k, b) > 760 and k < b: continue
            cost = best[k][0] + 1 + (1.2 if k == b else 0) + abs(b - k - 2.5) * .15 + (.9 if b < z and W[b]["w"].lower().strip(".,") in SMALL else 0) - (.6 if W[b]["w"][-1:] == "," else 0)
            if b + 1 not in best or cost < best[b + 1][0]: best[b + 1] = (cost, best[k][1] + [(k, b)])
    CAP += best[z + 1][1]; a = z + 1
cap = "\n".join(" (%d, %d, \"F\")," % q + " " * max(1, 22 - len("(%d, %d)" % q)) + "# %6.2f  %s" % (W[q[0]]["s"], " ".join(w["w"] for w in W[q[0]:q[1] + 1])) for q in CAP)
# ---- the speaker, cut out, for the headline
hm = min(NF, int(A.headline / FR) + 12); subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", cut, "-frames:v", str(hm), "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", T + "/h.mp4"], check=True); swift("pmatte", GK + "/pmatte.swift", T + "/h.mp4", P + "/assets/v/hook_matte.mp4", "--smooth", "0.12")
t = open(S + "/tools/plan_template.txt").read()
if A.no_music:
    t = t.replace("MUSIC = {}", "MUSIC = {'enabled': False}")
for k, v in dict(TITLE=os.path.basename(P), NF=NF, JUMPS="\n".join(" (%d, \"\"),%s# %.2f s, %s" % (j, " " * (8 - len(str(j))), j * FR, "a join of ours" if j in jn else "already in the footage") for j in jumps), EYE=EYE, SHIFT=shift, CROP=CROP, LAY=LAY, CAP=cap).items(): t = t.replace("@@%s@@" % k, str(v))
open(P + "/build/plan.py", "w").write(t)
I = []
for L, (s, X, Y, q) in LAY.items():
    c.set(1, NF // 3); o, f = c.read(); im = cv2.warpAffine(f, np.float32([[s, 0, X - EYE[0] * s], [0, s, Y - EYE[1] * s]]), (1080, 1920), borderMode=cv2.BORDER_REPLICATE)
    if q: im[:960] = 40
    cv2.putText(im, L, (30, 80), 0, 2.4, (80, 240, 255), 5); I.append(cv2.resize(im, (360, 640), interpolation=cv2.INTER_AREA))
cv2.imwrite(P + "/qa/faces.jpg", np.hstack(I))
print("%s: %.2f s, %d frames, %d words, %d jumps (%d ours)" % (P, NF * FR, NF, len(W), len(jumps), len(jn))); print("the face is %.2f of the size these framings were tuned on; layouts:" % (fh / FACE), {k: v[0] for k, v in LAY.items()}); print("camera nudges:", shift or "none"); print("\n".join("LOOK: " + q for q in warn)); print("next: look at qa/faces.jpg, read words.txt, edit build/plan.py")
