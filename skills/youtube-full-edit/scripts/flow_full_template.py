"""flow_full_template.py [work dir]: a whole long video in the flow style, rendered in chunks (reference/flow.md).

    python3 full.py                 plan and build every chunk (prints warnings, chunk bounds, the speaker's share of the frame)
    python3 full.py --slice         cut the graded base into one footage file per chunk (stream copy from a keyframe)
    python3 full.py --snap K t,t    snapshots of chunk K at GLOBAL edit times
    python3 full.py --render all    render every chunk (or --render 0,3)
    python3 full.py --join OUT      join the chunk renders with edit_audio.wav -> OUT

Copy it to <work>/full.py next to words.json and cuts.json (reel_cut.py), then rewrite STATES, PUSH and VISUALS to your words.
Run as it is, it builds the invented bike shop lines in example/ with two sample visuals; add --chunk 20 to see it split.

The edit is the speaker, cut tight: every hard jump cut hides in a 0.5 s camera move (wide <-> 1.09), soft cuts stay plain, a
slow push on a few points. Visuals only where a source is named or a system is explained.

Each chunk is its own composition with its own Flow, starting on the framing the last chunk ended on, and chunk bounds sit on
frames where nothing moves. The voice and SFX are one global track (render_reel audio), so no sound crosses a join.
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from ytkit import Comp, hf
from flowkit import Flow, Board, Words, ico, T
from paths import FFMPEG as FF, FFPROBE as FP, HOME

HERE = os.path.dirname(os.path.abspath(__file__))
opt = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else HERE if os.path.exists(f"{HERE}/words.json") else f"{HOME}/full-example"
RD = OUT if os.path.exists(f"{OUT}/words.json") else os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts/example")
P = f"{OUT}/gfx"                                      # base.mp4 (the graded base) and one c<k>/ folder per chunk
FPS = 30000 / 1001
CHUNK = float(opt("--chunk", 180))                    # about this long, seconds: a chunk of 3 minutes renders and re-renders comfortably
FIX = {}                                              # spellings for anything shown on screen, {"2nd": "second"}
ACC = ["data", "applicable"]                          # words set in the accent serif in the canvas captions

os.makedirs(P, exist_ok=True)
gw = Words(RD, fix=FIX)
D, C, gat = gw.D, gw.cuts, gw.at
SOFT = gw.soft
HARD = [x for x in C if not any(abs(x - s) < .01 for s in SOFT)]


def cut_near(t, within=.7, hard=False):
    pool = HARD if hard else C
    k = min(pool, key=lambda x: abs(x - t)); assert abs(k - t) <= within, (t, k); return k


# ============================== the states (global edit times) ==============================
STATES = [(0.0, "full")]
def st(t, s): STATES.append((round(t, 3), s))
def cs(c, s): st(c - T / 2, s)                        # centre the 0.5 s move on cut c
VT = {}                                               # where each visual's first scene lands

# a system named in passing: one line through two nodes, beside the speaker
VT["nodes"] = cut_near(gat("Right now an assistant"), hard=True); cs(VT["nodes"], "split")
cs(cut_near(gat("But that is slow"), hard=True), "full")
# a system explained: the scene fills the frame, the video blurs behind it, the words run under it
VT["query"] = cut_near(gat("To the assistant"), hard=True); cs(VT["query"], "canvas")
cs(cut_near(gat("So the list"), hard=True), "full")
STATES.sort()

PUSH = [gat(p) - .2 for p in ("bold",)]               # the sentences that are the point


def state_at(t):
    cur = "full"
    for tt, s in STATES:
        if tt <= t + 1e-6: cur = s
    return cur


# ============================== the speaker's camera (global pre-pass) ==============================
TRANS = [(t, t + T) for t, _ in STATES[1:]]
EV, WARN, frame = [], [], 1.0
FRAME_AT = [(0.0, 1.0)]                               # (time a framing is reached, scale)
for t, kind in sorted([(x, "cut") for x in HARD] + [(x, "push") for x in PUSH] + [(x, "state:" + s) for x, s in STATES[1:]]):
    if kind.startswith("state:"):
        if kind == "state:full": frame = 1.0; FRAME_AT.append((t + T, 1.0))
        continue
    inside = any(a + .06 <= t <= b - .06 for a, b in TRANS)
    near = any(a - .35 <= t <= b + .35 for a, b in TRANS)
    s_now = state_at(t)
    if kind == "cut":
        if inside or s_now == "canvas": continue      # hidden by a state move / covered by the focus pull
        if near: WARN.append(f"hard cut {t:.2f} too close to a state change"); continue
        if s_now == "split": WARN.append(f"hard cut {t:.2f} shows during split"); continue
        frame = 1.0 if frame > 1.04 else 1.09
        EV.append(("through", t, frame)); FRAME_AT.append((t + .25, frame))
    else:
        if s_now != "full" or any(t - .4 <= x <= t + 1.5 for x in HARD) or near:
            WARN.append(f"push {t:.2f} skipped (a cut or a state change is in the way)"); continue
        frame = round(min(frame + .08, 1.17), 3)
        EV.append(("push", t, frame)); FRAME_AT.append((t + 1.2, frame))
BUSY = ([(t - .25, t + .25) for k, t, _ in EV if k == "through"] + [(t, t + 1.2) for k, t, _ in EV if k == "push"] + TRANS)


def frame_at(t):
    s = 1.0
    for tt, v in FRAME_AT:
        if tt <= t: s = v
    return s


def pick(target):
    """a frame-aligned chunk bound near target where the speaker is full and nothing moves for a second either side"""
    for d in sorted(range(-50, 51), key=abs):         # keyframes every 12 frames in the graded base: a chunk starts on one
        n = (round(target * FPS / 12) + d) * 12; t = n / FPS
        if 2 < t < D - 2 and state_at(t) == "full" and all(not (a - 1.0 <= t <= b + 1.0) for a, b in BUSY) and min((abs(t - x) for x in C), default=9) > .5:
            return n
    raise SystemExit(f"no calm frame near {target:.0f} s: try another --chunk length")


NB = [0] + [pick(CHUNK * k) for k in range(1, max(1, round(D / CHUNK)))] + [round(D * FPS)]
BOUNDS = [n / FPS for n in NB]


# ============================== chunk words ==============================
class CW(Words):
    """the global words, shifted so chunk start = 0 (at() finds the first hit at or after the chunk start)"""
    def __init__(self, a, dur):
        self.fix, self.D = gw.fix, round(dur, 3)
        self.W = [dict(x, s=x["s"] - a, e=x["e"] - a) for x in gw.W]
        self.cuts = [round(c - a, 3) for c in C if a <= c < a + dur]
        self.soft = [round(c - a, 3) for c in SOFT if a <= c < a + dur]


SFX = []
BOT = '<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="8" width="14" height="11" rx="4"/><path d="M12 4v4M9 13h.01M15 13h.01"/></svg>'
LBL = "font-family:Montserrat;font-weight:700;color:#fff;letter-spacing:-.01em;text-shadow:0 2px 16px rgba(0,0,0,.6)"
SER = "font-family:'Helvetica Neue', Helvetica, Arial, sans-serif;font-style:italic;font-weight:400;color:#FF8A3D"
SHADOW = "box-shadow:0 30px 70px -20px rgba(0,0,0,.7),0 8px 22px rgba(0,0,0,.35)"


class X:
    """what a visual needs inside one chunk: local word times, the board, the timeline, sounds on the global track"""
    def __init__(self, a, w, fl, bd):
        self.a, self.w, self.fl, self.bd, self.ui, self.J = a, w, fl, bd, fl.ui, fl.js
        self.at = w.at

    def L(self, t): return round(t - self.a, 3)       # a global time on this chunk's clock
    def sound(self, t, kind, g): SFX.append(dict(t=round(t + self.a, 3), kind=kind, gain=g))

    def node(self, t0, nid, icon, label, bg="#fff"):
        """one node on the board's line: a circle with an icon, its label under it"""
        html = (f'<div style="position:absolute;left:390px;top:190px;width:420px;height:520px">'
                f'<div id="{nid}c" style="position:absolute;left:90px;top:0;width:240px;height:240px;border-radius:50%;background:{bg};'
                f'display:flex;align-items:center;justify-content:center;{SHADOW}">{icon}</div>'
                f'<div id="{nid}l" style="position:absolute;left:-40px;top:280px;width:500px;text-align:center">{label}</div></div>')
        i = self.bd.scene(t0, f'<div class="flwtx" style="inset:0">{html}</div>', rect=(250, 110, 700, 700))
        self.J(f'UIK.pop("#{nid}c", {t0 + .35:.3f}, .6);')
        self.sound(t0 + .35, "pop", -35)
        return i


# ============================== the visuals ==============================
def v_nodes(x):
    """shop page -> assistant: one orange line through two nodes, the camera flying along it"""
    t0 = x.L(VT["nodes"])
    x.node(t0, "npage", ico("globe", 110, "#1F1E1C", 1.6), f'<span style="{LBL};font-size:56px">A shop page</span>')
    x.J(f'UIK.show("#npagel", {x.at("shop page", after=t0) - .05:.3f}, {{y: 16}});')
    t1 = x.at("simulating", after=t0)
    x.node(t1, "nbot", BOT.format(s=112, c="#fff"), f'<span style="{SER};font-size:76px">An assistant</span>', bg="#FF6A13")
    x.J(f'UIK.show("#nbotl", {t1 + .6:.3f}, {{y: 16}});')


def v_query(x):
    """one query, four results: rows landing on their words in a dark card"""
    t0 = x.L(VT["query"]); t_four, t_ok = x.at("four bikes", after=t0), x.at("applicable", after=t0)
    rows = "".join(f'<div id="qr{k}" style="display:flex;align-items:center;height:84px;padding:0 30px;margin-bottom:14px;border-radius:18px;background:rgba(255,255,255,.07);'
                   f'font-weight:700;font-size:32px;opacity:0">{n}<span id="qk{k}" style="margin-left:auto;opacity:0">{ico("check", 34, "#5BD08A", 3)}</span></div>'
                   for k, n in enumerate(["Harbor 2", "Commuter 4", "Bridge 3", "Canal 6"]))
    x.bd.card(t0, f'<div style="position:absolute;inset:0;padding:44px;color:#F2F1ED"><div id="qh" class="mono" style="font-size:28px;color:#E5A07E;margin-bottom:26px">'
                  f'search(rack, disc, step through)</div>{rows}</div>', w=960, h=560, dark=True)
    for k in range(4):
        x.J(f'UIK.show("#qr{k}", {t_four + k * .12:.3f}, {{y: 30, s: .96}}); UIK.setAt("#qk{k}", {t_ok + k * .1:.3f}, {{opacity: 1}}, {{opacity: 0}});')
        x.sound(t_four + k * .12, "tick", -36)
    x.sound(t_ok, "ding", -33)


VISUALS = [(VT["nodes"], v_nodes), (VT["query"], v_query)]        # (global time of the first scene, function)


# ============================== one chunk ==============================
def chunk(k):
    a, b = BOUNDS[k], BOUNDS[k + 1]
    dur = b - a
    w = CW(a, dur)
    c = Comp(f"{P}/c{k}", dur, bg="#010101")
    info = json.load(open(f"{OUT}/chunks.json")) if os.path.exists(f"{OUT}/chunks.json") else {}
    c.base("base.mp4", media_start=info.get(str(k), {}).get("media_start", 0.0))
    fl = Flow(c, cuts=[x - a for x in HARD if a <= x < b], start=(0.0, frame_at(a)))
    bd = Board(fl)
    for t, s in STATES:
        if a < t < b: fl.state(t - a, s)
    for kind, t, s in EV:
        if not a <= t < b: continue
        if kind == "through": fl.through(t - a, s=s)
        else: fl.push(t - a, s, 1.2)
    xx = X(a, w, fl, bd)
    for t0, fn in VISUALS:
        if a <= t0 < b: fn(xx)
    fl.captions(w.words(), size=46, accent=ACC)
    print(f"--- chunk {k}: {a:.3f}-{b:.3f} ({dur:.1f} s), starts at scale {frame_at(a)}")
    fl.build()
    c.write()
    return c


def slice_chunks():
    """stream-copy each chunk's footage from the keyframe at or before its start; media_start covers the rest"""
    src = f"{P}/base.mp4"
    out = subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", src],
                         capture_output=True, text=True).stdout.split()
    kfs = sorted(float(v.split(",")[0]) for v in out if "K" in v and v.split(",")[0] not in ("", "N/A"))
    info = {}
    for k in range(len(BOUNDS) - 1):
        a, b = BOUNDS[k], BOUNDS[k + 1]
        kf = max(v for v in kfs if v <= a + 1e-3)
        d = f"{P}/c{k}"; os.makedirs(d, exist_ok=True)
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", f"{kf:.6f}", "-i", src, "-t", f"{b - kf + 1.5:.3f}", "-map", "0:v:0", "-c", "copy",
                        "-avoid_negative_ts", "make_zero", "-tag:v", "hvc1", f"{d}/base.mp4"], check=True)
        ms = round(a - kf, 4)
        if ms > .005: raise SystemExit(f"chunk {k} does not start on a keyframe ({ms:.3f} s after {kf:.3f})")
        info[str(k)] = dict(a=a, b=b, keyframe=kf, media_start=0.0)
        print(f"chunk {k}: keyframe {kf:.3f} for start {a:.3f} (media_start {a - kf:.3f})")
    json.dump(info, open(f"{OUT}/chunks.json", "w"), indent=1)


if __name__ == "__main__":
    print("chunk bounds:", [f"{t:.3f}" for t in BOUNDS])
    for m in WARN: print("WARN", m)
    canvas = sum((STATES[i + 1][0] if i + 1 < len(STATES) else D) - t for i, (t, s) in enumerate(STATES) if s == "canvas")
    split = sum((STATES[i + 1][0] if i + 1 < len(STATES) else D) - t for i, (t, s) in enumerate(STATES) if s == "split")
    print(f"throughs {sum(1 for e in EV if e[0] == 'through')}, pushes {sum(1 for e in EV if e[0] == 'push')}; split {split:.0f} s, canvas {canvas:.0f} s "
          f"(speaker full frame {(D - split - canvas) / D * 100:.0f}%, on screen {(D - canvas) / D * 100:.0f}%)")
    if "--slice" in sys.argv: slice_chunks(); sys.exit()
    if "--join" in sys.argv:
        out = sys.argv[sys.argv.index("--join") + 1]
        lst = f"{P}/chunks.txt"
        # HyperFrames can render one frame past a chunk's end (it rounds the frame count up): cut each at its own frame count
        # (the chunk renders have no B-frames, so a stream-copy outpoint is frame exact; the outpoint is also where the next
        # chunk's timestamps start, so it sits 0.1 ms before the extra frame, not half a frame)
        open(lst, "w").write("".join(f"file 'c{k}/video.mp4'\noutpoint {(NB[k + 1] - NB[k]) / FPS - .0001:.6f}\n" for k in range(len(BOUNDS) - 1)))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", f"{OUT}/edit_audio.wav", "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-af", "afade=t=in:st=0:d=0.05", "-shortest", "-movflags", "+faststart", out], check=True)
        print("joined ->", out); sys.exit()
    ks = range(len(BOUNDS) - 1)
    if "--snap" in sys.argv:
        k = int(sys.argv[sys.argv.index("--snap") + 1]); ts = [float(v) for v in sys.argv[sys.argv.index("--snap") + 2].split(",")]
        c = chunk(k); c.snapshot([t - BOUNDS[k] for t in ts], f"{P}/c{k}/snaps"); print("sheet:", f"{P}/c{k}/snaps/sheet.jpg"); sys.exit()
    comps = {k: chunk(k) for k in ks}
    json.dump(dict(total=D, sections=[], zooms=[], fade=False, sfx=sorted(SFX, key=lambda e: e["t"])), open(f"{OUT}/plan.json", "w"), indent=1)
    print(f"plan.json: {len(SFX)} sounds")
    if "--render" in sys.argv:
        arg = sys.argv[sys.argv.index("--render") + 1]
        todo = list(ks) if arg == "all" else [int(v) for v in arg.split(",")]
        os.environ["HF_CAPTURE_PARALLEL_STREAM"] = "true"
        for k in todo:
            d = f"{P}/c{k}"
            rc = hf("render", d, "--format", "mp4", "--quality", "delivery", "--fps", "30000/1001", "--resolution", "4k", "-w", "3",
                    "-o", f"{d}/video.mp4", log=f"{d}/render.log")
            print(f"chunk {k} render rc {rc}", flush=True)
