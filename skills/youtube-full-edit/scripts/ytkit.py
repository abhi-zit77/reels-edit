"""ytkit: builds one HyperFrames composition over your footage, with the effects in fx/.

Shared by youtube-simple-cuts, youtube-hook-intro and youtube-broll-edit (each style skill wraps it with its own presets).

    import sys, os; sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
    from ytkit import Comp, hf
    c = Comp(P, dur=12.0)                               # P: a folder for this composition (index.html + assets go here)
    c.footage("base.mp4", media_start=0)                # the base clip (camera moves already baked by render.swift)
    c.frost("base.mp4", t0=2.0, t1=6.0)                 # optional blurred copy behind full-frame cutaways
    c.fx("kinetic_type", 0.2, 2.6, text="Ship faster")  # full frame; box=(x, y, w, h) for a slot; z= stacking
    c.write()                                           # P/index.html, fx JS inlined, assets copied
    hf("snapshot", P, "--at", "1,2", "-o", "/tmp/s", "--no-end", "--describe", "false")

Times are seconds on THIS composition's clock (0 = first frame). Effects list: fx/README.md.
"""
import json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FXDIR = os.path.join(HERE, "fx")
if HERE not in sys.path: sys.path.insert(0, HERE)
from paths import FFMPEG, G, HYPERFRAMES  # noqa: E402,F401  (G is re-exported for the style kits)

# motion-toolkit (window.AE): the After Effects-style motion layer (~/.claude/skills/motion-toolkit). Inlined into each build so a
# render keeps the copy it was made with. Empty (with a note) when the skill isn't installed.
AE_MOTION = os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "motion-toolkit/ae-motion.js")
def ae_motion_js():
    try: return open(AE_MOTION).read()
    except OSError:
        print("note: the motion-toolkit skill is not installed; the flow, hook intro and split caption kits need it (window.AE)")
        return ""
FONTS = ("https://fonts.googleapis.com/css2?family=Montserrat:ital,wght@0,400;0,500;0,600;0,700;0,800;0,900;1,800;1,900"
         "&family=JetBrains+Mono:wght@500;700&family=Anton&display=block")


def hf(*args, log=None):
    """Run the HyperFrames CLI. Returns the exit code."""
    env = dict(os.environ)
    env.setdefault("NODE_OPTIONS", "--max-old-space-size=12288")   # 4K alpha (cutout) video blows node's default heap
    cmd = [*HYPERFRAMES, *map(str, args)]
    if log:
        with open(log, "w") as f: return subprocess.run(cmd, env=env, stdout=f, stderr=subprocess.STDOUT).returncode
    return subprocess.run(cmd, env=env).returncode


class Comp:
    def __init__(self, P, dur, w=1920, h=1080, comp_id="main", bg="#000", fonts=FONTS):
        self.P, self.D, self.W, self.H, self.id, self.bg, self.fonts = P, round(dur, 3), w, h, comp_id, bg, fonts
        self.layers, self.calls, self.used, self.extra_css, self.extra_js, self.assets = [], [], [], [], [], {}
        self.n = 0
        self.media = ""

    # ---- footage -------------------------------------------------------------------------------------------
    def asset(self, src, sub="assets"):
        """Copy a file into the project once; returns its project-relative path."""
        if not os.path.isabs(src) and os.path.exists(os.path.join(self.P, src)): return src
        rel = f"{sub}/{os.path.basename(src)}"
        self.assets[rel] = src
        return rel

    def footage(self, src, media_start=0.0, t0=0.0, t1=None, cam_id="cam"):
        """The main camera layer. Effects can move it through the #cam selector (punches, shake, zoom-through)."""
        t1 = self.D if t1 is None else t1
        rel = self.asset(src) if os.path.isabs(src) else src
        self.media += (f'<div id="{cam_id}" class="cam"><video id="v{cam_id}" src="{rel}" muted playsinline data-start="{t0:.3f}" '
                       f'data-duration="{t1 - t0:.3f}" data-media-start="{media_start:.3f}" data-track-index="1"></video></div>\n')

    def base(self, src, **kw):
        """footage(src), or a flat stand-in with a head-and-shoulders shape while the file doesn't exist yet, so a template
        runs before you have footage."""
        if os.path.exists(src if os.path.isabs(src) else os.path.join(self.P, src)): return self.footage(src, **kw)
        print(f"note: no {src} yet, drawing a stand-in for the speaker")
        self.media += ('<div id="cam" class="cam"><svg id="vcam" viewBox="0 0 1920 1080" width="100%" height="100%"><rect width="1920" height="1080" fill="#1B1D22"/>'
                       '<circle cx="960" cy="430" r="150" fill="#3A3E47"/><path d="M560 1080 C580 780 760 660 960 660 S1340 780 1360 1080Z" fill="#3A3E47"/></svg></div>\n')

    def frost(self, src, t0, t1, media_start=None, blur=46, bright=.48):
        """A blurred, darkened copy of the footage behind full-frame cutaways (fades in/out with the cutaway)."""
        ms = t0 if media_start is None else media_start
        rel = self.asset(src) if os.path.isabs(src) else src
        fid = f"frost{self.n}"; self.n += 1
        self.media += (f'<div id="{fid}" class="frost" style="filter:blur({blur}px) saturate(1.3) brightness({bright})">'
                       f'<video id="v{fid}" src="{rel}" muted playsinline data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" '
                       f'data-media-start="{ms:.3f}" data-track-index="0"></video></div>\n')
        self.extra_js.append(f'tl.fromTo("#{fid}",{{opacity:0}},{{opacity:1,duration:.3}},{t0:.3f});'
                             f'tl.to("#{fid}",{{opacity:0,duration:.3}},{max(t0, t1 - .3):.3f});')
        return f"#{fid}"

    def image_bg(self, src):
        rel = self.asset(src)
        self.media += f'<img class="cam" src="{rel}" style="width:100%;height:100%;object-fit:cover">\n'

    # ---- effects -------------------------------------------------------------------------------------------
    def fx(self, name, t0, t1, box=None, z=20, **opts):
        """Add one effect. box=(x, y, w, h) in composition px, or None for the full frame. Returns the layer selector."""
        path = os.path.join(FXDIR, f"{name}.js")
        if not os.path.exists(path): raise SystemExit(f"no effect fx/{name}.js (see fx/README.md)")
        if name not in self.used: self.used.append(name)
        lid = f"fx{self.n}_{name}"; self.n += 1
        x, y, w, h = box or (0, 0, self.W, self.H)
        self.layers.append(f'<div id="{lid}" class="fxl" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;z-index:{z}"></div>')
        for k, v in list(opts.items()):                    # local file paths in opts become project assets
            if isinstance(v, str) and os.path.isabs(v) and os.path.exists(v): opts[k] = self.asset(v)
        opts.update(t0=round(t0, 3), t1=round(t1, 3), w=w, h=h)
        self.calls.append(f'FX.{name}(tl, document.getElementById("{lid}"), {json.dumps(opts)});')
        return f"#{lid}"

    def screen(self, s, cx, cy, z=18):
        """Place a screenkit.Screen (youtube-full-edit/reference/screens.md) centred at (cx, cy). Times on s are local."""
        if not getattr(self, "_sk", False):
            sys.path.insert(0, HERE)
            from screenkit import kit
            sk_css, sk_js = kit()
            self.extra_css.append(sk_css); self.sk_js = sk_js; self._sk = True
        self.assets[s.rel] = s.src
        self.layers.append(f'<div style="position:absolute;inset:0;z-index:{z}">{s.html(cx, cy)}</div>')
        self.calls.append(s.js())
        return s

    def html(self, s): self.layers.append(s)
    def css(self, s): self.extra_css.append(s)
    def js(self, s): self.extra_js.append(s)

    # ---- output --------------------------------------------------------------------------------------------
    def write(self):
        os.makedirs(self.P, exist_ok=True)
        for rel, src in self.assets.items():
            dst = os.path.join(self.P, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
            if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src): shutil.copyfile(src, dst)
        lib = "\n".join(open(os.path.join(FXDIR, f)).read() for f in ["_base.js"] + [f"{n}.js" for n in self.used])
        lib = ae_motion_js() + "\n" + lib
        html = f'''<!doctype html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width={self.W}, height={self.H}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="{self.fonts}" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:100%;height:100%;overflow:hidden;background:{self.bg}}}
#root{{position:relative;width:100%;height:100%;overflow:hidden;font-family:"Montserrat",sans-serif;color:#fff;-webkit-font-smoothing:antialiased}}
.cam,.frost{{position:absolute;inset:0;overflow:hidden}} .frost{{inset:-60px;opacity:0}}
.cam video,.frost video{{width:100%;height:100%;object-fit:cover;display:block}}
.fxl{{position:absolute;pointer-events:none}}
{"".join(self.extra_css)}
</style></head>
<body><div id="root" data-composition-id="{self.id}" data-start="0" data-duration="{self.D}" data-width="{self.W}" data-height="{self.H}">
{self.media}{chr(10).join(self.layers)}
</div>
<script>{lib}</script>
{f"<script>{self.sk_js}</script>" if getattr(self, "_sk", False) else ""}
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(self.calls)}
{chr(10).join(self.extra_js)}
tl.set({{}}, {{}}, {self.D});
window.__timelines["{self.id}"] = tl;
</script></body></html>
'''
        open(os.path.join(self.P, "index.html"), "w").write(html)
        return os.path.join(self.P, "index.html")

    def snapshot(self, times, out, sheet=True):
        """PNG per time plus (optionally) a contact sheet at out/sheet.jpg. Frames stay on this Mac (--describe false)."""
        os.makedirs(out, exist_ok=True)
        for f in os.listdir(out):
            if f.endswith(".png"): os.remove(os.path.join(out, f))
        hf("snapshot", self.P, "--at", ",".join(f"{t:.2f}" for t in times), "-o", out, "--no-end", "--describe", "false")
        if sheet: contact_sheet(out)

    def render(self, out, quality="delivery", resolution=None, fps="30000/1001", fmt="mp4", log=None):
        args = ["render", self.P, "--format", fmt, "--quality", quality, "--fps", fps, "-o", out]
        if resolution: args += ["--resolution", resolution]
        os.environ["HF_CAPTURE_PARALLEL_STREAM"] = "true"
        return hf(*args, log=log or out + ".log")


def contact_sheet(d, cols=3, w=640):
    """Tile every PNG in d into d/sheet.jpg, each labelled with its file name."""
    pngs = sorted(f for f in os.listdir(d) if f.endswith(".png"))
    if not pngs: return None
    ff = FFMPEG; h = w * 9 // 16
    ins = sum((["-i", os.path.join(d, p)] for p in pngs), [])
    fl = "".join(f"[{i}:v]scale={w}:{h}[v{i}];" for i in range(len(pngs)))
    lay = "|".join(f"{(i % cols) * w}_{(i // cols) * h}" for i in range(len(pngs)))
    flt = fl + "".join(f"[v{i}]" for i in range(len(pngs))) + (f"xstack=inputs={len(pngs)}:layout={lay}:fill=black" if len(pngs) > 1 else "null")
    subprocess.run([ff, "-y", "-loglevel", "error", *ins, "-filter_complex", flt, "-frames:v", "1", os.path.join(d, "sheet.jpg")], check=False)
    return os.path.join(d, "sheet.jpg")


class Words:
    """Anchor beats to spoken words on the edited timeline (wraps youtube-full-edit's timeline.load).

    w = Words(WORK); t = w.at("this changes everything") - T0   # T0: where this composition starts in the edit
    """
    def __init__(self, work):
        sys.path.insert(0, HERE)
        from timeline import load
        self.tm = load(work)

    def at(self, phrase, after=0.0, end=False):
        """Edited time of the first word of `phrase` (or the last word's start if end=True), first match after `after`."""
        tm = self.tm
        norm = lambda w: re.sub(r"[^a-z0-9%$']", "", w.lower())
        p = [norm(x) for x in phrase.split()]
        kw = [norm(tm.W[i]["w"]) for i in tm.kept]
        hits = [k for k in range(len(kw) - len(p) + 1) if kw[k:k + len(p)] == p and tm.heard(tm.kept[k]) >= after]
        if not hits: raise SystemExit(f"phrase not found after {after:.2f}s: {phrase!r}")
        if len(hits) > 1: print(f"  note: {phrase!r} occurs {len(hits)}x after {after:.2f}s; using the first (pass after=)")
        k = hits[0] + (len(p) - 1 if end else 0)
        return round(tm.heard(tm.kept[k]), 3)

    def words(self, t0, t1):
        """[(word, edited_time)] for every kept word heard between t0 and t1, for captions and kinetic type."""
        return [(self.tm.W[i]["w"].strip(), round(self.tm.heard(i), 3)) for i in self.tm.kept if t0 - .001 <= self.tm.heard(i) <= t1 + .001]

    def cuts(self, t0=0, t1=1e9):
        return [round(c, 3) for c in self.tm.cut_times if t0 <= c <= t1]
