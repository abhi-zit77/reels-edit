"""listicle.py: draws the "list over b-roll" reel. Run it through make.py; this is the part that moves things.

  * one locked-off b-roll shot plays the whole time;
  * a hook: a small caps line with an accent rule, then a big headline with one word in a tilted white bar;
  * numbered items on a steady count: small line ("01"), title, one plain line, and a horizontal card showing a web page
    (its phone layout, so the text is big) that scrolls gently;
  * items join with a quick push (about 0.36 s): the outgoing page slides out of the card's window as the next slides in,
    motion-blurred, and the words slide the same way. The card rises in after the hook and drops away into the last panel;
  * the closing line sits on a dark liquid-glass panel so it reads over a busy background.

spec.json (paths are relative to the project folder):
  broll, broll_start    the b-roll clip and where in it to start (it loops if it is short)
  cuts                  [hook end, item 2 start, ..., closing line start] in seconds
  end                   reel length
  hook_kicker, hook     small line; headline HTML (<b> = heavy, <span class=bar> = the tilted bar, <br> between lines)
  items                 [{kicker, title, desc, shot, from: [x, y, w], to: [x, y, w]}]  shot = a picture of a page 412 px wide;
                        from/to = the card's view of it in page px at the start and end of the item (height follows the card)
                        page (html to draw) or url (site to capture) tells make.py how to make the shot
  cta                   HTML; glass: {pad: [x, y], radius} for the panel behind it
  card                  {x, y, w, h} on the 1080x1920 frame
  layout                {hook_top, kick_top, cta_top, align: left|center, text_left}
  accent                colour of the rules and of <span class="bar o"> (default #ff6a1f)
  page_ground           [r, g, b] seen between two pages during a push (default the dark page colour)
  sizes                 optional {hook: 132, title: 92, desc: 46, cta: 58} px
  motion                optional {swipe: push length in s (0.36), gap: px between pages in the push (28),
                        text_slide: px the words travel (70)}
  narration, music, music_start, music_db     see sound() in make.py
  say (in each item), cta_say                 the first words you say for that part, used to set cuts from a narration
  cutout                optional, macOS: {crop: [x, y, w, h], pick: [px, py], keep: [x, y, w, h], feather}: lifts the
                        person or object in the b-roll and lays it over everything until the closing line
"""
from pathlib import Path
import json, math, os, pathlib, subprocess, sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FF = os.environ.get("FFMPEG", "ffmpeg")
FPS = 30
PAGE_W = 412                # css width the pages are captured at

CSS = """
@font-face{font-family:'Inter Tight';src:url('%(b)s/InterTight-Variable.ttf');font-weight:100 900}
@font-face{font-family:'Inter';src:url('%(b)s/Inter-Variable.ttf');font-weight:100 900}
html,body{margin:0;width:1080px;height:1920px;background:transparent;overflow:hidden}
.t{position:absolute;left:0;right:0;color:#fff;text-shadow:0 2px 18px rgba(0,0,0,.55)}
.kick{font-family:'Inter Tight';font-weight:700;font-size:26px;letter-spacing:.22em;text-transform:uppercase;
  color:rgba(255,255,255,.78);display:flex;align-items:center;gap:18px}
.kick i{display:block;width:44px;height:3px;border-radius:2px;background:%(o)s;box-shadow:none}
.head{font-family:'Inter Tight';font-size:%(hook)dpx;line-height:1.0;letter-spacing:-.045em;font-weight:500}
.head b,.ttl b{font-weight:800}
.bar{display:inline-block;font-weight:800;background:#fff;color:#0E0F12;border-radius:.2em;padding:.02em .2em .09em;
  transform:rotate(-2deg);text-shadow:none;box-shadow:0 14px 30px rgba(0,0,0,.28);margin:0 .04em}
.bar.o{background:%(o)s;color:#0E0F12}
.ttl{font-family:'Inter Tight';font-weight:800;font-size:%(title)dpx;line-height:1.0;letter-spacing:-.045em}
.desc{font-family:'Inter';font-weight:600;font-size:%(desc)dpx;line-height:1.2;letter-spacing:-.028em;color:rgba(255,255,255,.94)}
.cta{font-family:'Inter';font-weight:700;font-size:%(cta)dpx;line-height:1.3;letter-spacing:-.028em}
.c{text-align:center}.c .kick{justify-content:center}
.shadow{position:absolute;border-radius:14px;box-shadow:0 34px 80px -20px rgba(0,0,0,.8),0 10px 28px rgba(0,0,0,.4);background:#000}
.mask{position:absolute;border-radius:14px;background:#fff}
.frame{position:absolute;border-radius:14px;box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.14)}
.glass{position:absolute;background:linear-gradient(180deg,rgba(255,255,255,.10),rgba(14,15,18,.30) 42%%,rgba(14,15,18,.40));
  box-shadow:inset 0 1.5px 0 rgba(255,255,255,.34),inset 0 0 0 1.5px rgba(255,255,255,.13),inset 0 -1px 0 rgba(255,255,255,.05)}
"""


def run(cmd, **kw):
    r = subprocess.run(cmd, **kw)
    if r.returncode:
        raise SystemExit(f"failed: {' '.join(map(str, cmd))[:300]}")
    return r


def frame(t):
    """snap a time to the frame at or just before it, so a cut lands on (not after) its beat"""
    return math.floor(t * FPS + 1e-6) / FPS


def stage_text(S, W):
    """the text layers as transparent pictures. Spec text is HTML (b = heavy, span.bar = the tilted bar)."""
    sz = S.get("sizes", {})
    css = CSS % dict(b=pathlib.Path(ROOT, "assets", "fonts").as_uri(), o=S.get("accent", "#ff6a1f"), hook=sz.get("hook", 132), title=sz.get("title", 92), desc=sz.get("desc", 46),
                     cta=sz.get("cta", 58))
    c, lay = S["card"], S.get("layout", {})
    jobs = []

    def page(name, body, bg="transparent"):
        p = f"{W}/text/{name}.html"
        open(p, "w").write(f"<html><head><meta charset='utf-8'><style>{css}body{{background:{bg}}}</style></head>"
                           f"<body>{body}</body></html>")
        jobs.append({"html": p, "out": f"{W}/text/{name}.png"})

    os.makedirs(f"{W}/text", exist_ok=True)
    k = lambda txt, right=False: (f"<div class='kick'>{'' if right else '<i></i>'}<span>{txt}</span>{'<i></i>' if right else ''}</div>")
    page("hook", f"<div class='t' style='left:{lay.get('text_left', 100)}px;top:{lay.get('hook_top', 330)}px'>{k(S['hook_kicker'], True)}"
                 f"<div class='head' style='margin-top:26px'>{S['hook']}</div></div>")
    left = lay.get("align") == "left"                       # left-aligned items sit on the card's left edge, rule on the right
    pos = f"left:{lay.get('text_left', c['x'])}px;" if left else ""
    for i, it in enumerate(S["items"]):
        page(f"item{i + 1}", f"<div class='t{'' if left else ' c'}' style='{pos}top:{lay.get('kick_top', 236)}px'>{k(it['kicker'], left)}"
                             f"<div class='ttl' style='margin-top:22px'>{it['title']}</div>"
                             f"<div class='desc' style='margin-top:20px'>{it['desc']}</div></div>")
    page("cta", f"<div class='t c cta' style='top:{lay.get('cta_top', 480)}px'>{S['cta']}</div>")
    page("shadow", f"<div class='shadow' style='left:{c['x']}px;top:{c['y']}px;width:{c['w']}px;height:{c['h']}px'></div>")
    page("mask", f"<div class='mask' style='left:0;top:0;width:{c['w']}px;height:{c['h']}px'></div>", bg="#000")
    jobs[-1].update(w=c["w"], h=c["h"])
    page("frame", f"<div class='frame' style='left:{c['x']}px;top:{c['y']}px;width:{c['w']}px;height:{c['h']}px'></div>")
    json.dump(jobs, open(f"{W}/text/jobs.json", "w"))
    run(["node", f"{HERE}/shots.mjs", f"{W}/text/jobs.json"])
    # the glass panel hugs the CTA's real ink box
    gl = S.get("glass", {})
    px, py = gl.get("pad", [64, 50])
    x0, y0, x1, y1 = Image.open(f"{W}/text/cta.png").getchannel("A").point(lambda a: 255 if a > 140 else 0).getbbox()
    g = dict(x=max(x0 - px, 40), y=y0 - py, r=gl.get("radius", 44))
    g["w"] = (min(x1 + px, 1040) - g["x"]) // 2 * 2
    g["h"] = (y1 + py - g["y"]) // 2 * 2
    json.dump(g, open(f"{W}/text/glass.json", "w"))
    jobs.clear()
    st = f"border-radius:{g['r']}px;width:{g['w']}px;height:{g['h']}px"
    page("glassedge", f"<div class='glass' style='left:{g['x']}px;top:{g['y']}px;{st}'></div>")
    page("glassmask", f"<div class='mask' style='left:0;top:0;{st}'></div>", bg="#000")
    jobs[-1].update(w=g["w"], h=g["h"])
    json.dump(jobs, open(f"{W}/text/jobs2.json", "w"))
    run(["node", f"{HERE}/shots.mjs", f"{W}/text/jobs2.json"])
    print("glass", g)


SWIPE = 0.36      # item to item: the page pushes sideways inside the card's window (s)
GAP = 28          # px between the outgoing and incoming pages during the push
SLIDE = 70        # px the words travel in and out
SHUTTER = 0.45    # motion blur length during a push, in frames of travel


def clamp01(u):
    return min(max(u, 0.0), 1.0)


def ease(u):
    return 0.5 - 0.5 * math.cos(math.pi * clamp01(u))


def io3(u):
    u = clamp01(u)
    return 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2


def out3(u):
    return 1 - (1 - clamp01(u)) ** 3


def in3(u):
    return clamp01(u) ** 3


def seg(t, a, b):
    return (t - a) / (b - a)


def put(canvas, arr, x, y, alpha=1.0):
    """alpha-composite an RGBA array onto the canvas at (x, y), cropping whatever falls off the frame"""
    if alpha <= 0.003:
        return
    h, w = arr.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, -x), max(0, -y), min(w, canvas.width - x), min(h, canvas.height - y)
    if x1 <= x0 or y1 <= y0:
        return
    a = arr[y0:y1, x0:x1]
    if alpha < 0.997:
        a = a.copy()
        a[..., 3] = (a[..., 3] * alpha).astype(np.uint8)
    canvas.alpha_composite(Image.fromarray(a), (x + x0, y + y0))


def stage_fg(S, W):
    """everything that moves over the footage, drawn frame by frame into one RGBA layer (fg.mov): the card (shadow,
    page, hairline frame) and the words. See the docstring for the moves."""
    c, end, n = S["card"], S["end"], len(S["items"])
    cuts = [frame(t) for t in S["cuts"]]
    c0, cn = cuts[0], cuts[n]
    mo = S.get("motion", {})
    D, gap, SL = mo.get("swipe", SWIPE), mo.get("gap", GAP), mo.get("text_slide", SLIDE)
    cw, ch = c["w"], c["h"]
    ml, mt, mr, mb = 110, 90, 110, 170                       # room around the card for its shadow
    R = (c["x"] - ml, c["y"] - mt, c["x"] + cw + mr, c["y"] + ch + mb)
    shadow = Image.open(f"{W}/text/shadow.png").convert("RGBA").crop(R)
    hair = Image.open(f"{W}/text/frame.png").convert("RGBA").crop(R)
    mask = np.array(Image.open(f"{W}/text/mask.png").convert("L"))
    under = np.array(S.get("page_ground", [13, 17, 23]), np.float32)     # seen in the gap during a push
    shots = [Image.open(it["shot"]).convert("RGB") for it in S["items"]]
    ks = [im.width / PAGE_W for im, it in zip(shots, S["items"])]
    cache = {}

    def page(i, t):
        """item i's page as the card shows it at time t (its gentle scroll runs over the item, held at both ends)"""
        e = ease(seg(t, cuts[i], cuts[i + 1]))
        key = (i, round(e * 2000))
        if key not in cache:
            a, b = S["items"][i]["from"], S["items"][i]["to"]
            x, y, w = (a[j] + (b[j] - a[j]) * e for j in range(3))
            h, k = w * ch / cw, ks[i]
            cache[key] = np.asarray(shots[i].resize((cw, ch), Image.LANCZOS, box=(x * k, y * k, (x + w) * k, (y + h) * k)),
                                    np.float32)
            if len(cache) > 48:
                cache.pop(next(iter(cache)))
        return cache[key]

    def pages(t):
        """[(item, x offset)] in the card's window at time t"""
        for j in range(1, n):
            if cuts[j] - D / 2 <= t < cuts[j] + D / 2:
                u = io3(seg(t, cuts[j] - D / 2, cuts[j] + D / 2))
                return [(j - 1, -u * (cw + gap)), (j, (1 - u) * (cw + gap))]
        return [(next((i for i in range(n) if t < cuts[i + 1]), n - 1), 0.0)]

    def window(t):
        """the card's contents; while a push moves, a horizontal motion blur as long as the travel over half a frame"""
        buf = np.empty((ch, cw, 3), np.float32)
        buf[:] = under
        pg = pages(t)
        for i, ox in pg:
            ox = int(round(ox))
            a0, a1 = max(0, ox), min(cw, cw + ox)
            if a1 > a0:
                buf[:, a0:a1] = page(i, t)[:, a0 - ox:a1 - ox]
        if len(pg) > 1:
            j = pg[1][0]
            u = clamp01(seg(t, cuts[j] - D / 2, cuts[j] + D / 2))
            speed = (cw + gap) * (12 * u * u if u < .5 else 3 * (2 - 2 * u) ** 2) / D     # px/s, d(io3)/dt
            L = int(round(speed / FPS * SHUTTER))
            if L >= 2:
                pad = L // 2
                q = np.pad(buf, ((0, 0), (pad, L - pad), (0, 0)), mode="edge")
                cs = np.concatenate([np.zeros((ch, 1, 3)), np.cumsum(q, axis=1, dtype=np.float64)], axis=1)
                buf = ((cs[:, L:L + cw] - cs[:, :cw]) / L).astype(np.float32)
        return np.dstack([buf.clip(0, 255).astype(np.uint8), mask])

    def card(t):
        """(dy, alpha, scale) of the whole card, or None while it's off"""
        if t < c0 - 0.02 or t > cn + 0.12:
            return None
        u = seg(t, c0 - 0.02, c0 + 0.40)                     # rises in after the hook
        dy, sc, al = 150 * (1 - out3(u)), 0.94 + 0.06 * out3(u), out3(seg(t, c0 - 0.02, c0 + 0.16))
        v = seg(t, cn - 0.22, cn + 0.12)                     # drops away into the CTA
        if v > 0:
            dy, al = dy + 170 * in3(v), al * (1 - in3(v))
        return dy, al, sc

    def layer(name):
        im = Image.open(f"{W}/text/{name}.png").convert("RGBA")
        bb = im.getchannel("A").getbbox()
        return np.array(im.crop(bb)), bb[0], bb[1]

    T = {k: layer(k) for k in ["hook", "cta"] + [f"item{i + 1}" for i in range(n)]}

    def words(t):
        """[(layer, dx, dy, alpha)]: each set leaves just before its cut and the next arrives just after it"""
        out = []
        if t < c0 + 0.04:
            v = seg(t, c0 - 0.16, c0 + 0.04)
            out.append(("hook", 0, -36 * in3(v), 1 - ease(v)))
        for i in range(n):
            a, b = cuts[i], cuts[i + 1]
            if not a <= t < b + 0.04:
                continue
            u = out3(seg(t, a, a + 0.26))
            dx, dy = (0, 40 * (1 - u)) if i == 0 else (SL * (1 - u), 0)
            al = out3(seg(t, a, a + 0.18))
            v = seg(t, b - 0.16, b + 0.04)
            if v > 0:
                dx, al = dx - SL * in3(v), al * (1 - ease(v))
            out.append((f"item{i + 1}", dx, dy, al))
        if t >= cn + 0.04:
            out.append(("cta", 0, 40 * (1 - out3(seg(t, cn + 0.04, cn + 0.36))), out3(seg(t, cn + 0.04, cn + 0.24))))
        return out

    p = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "1080x1920", "-r", str(FPS),
                          "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", f"{W}/fg.mov"], stdin=subprocess.PIPE)
    N = round(end * FPS)
    for f in range(N):
        t = f / FPS
        cv = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        g = card(t)
        if g:
            dy, al, sc = g
            grp = shadow.copy()
            grp.alpha_composite(Image.fromarray(window(t)), (ml, mt))
            grp.alpha_composite(hair)
            ox = oy = 0
            if sc < 0.999:
                w2, h2 = round(grp.width * sc), round(grp.height * sc)
                ox, oy = (grp.width - w2) / 2, (grp.height - h2) / 2
                grp = grp.resize((w2, h2), Image.BICUBIC)
            put(cv, np.asarray(grp), R[0] + ox, R[1] + oy + dy, al)
        for k, dx, dy, al in words(t):
            arr, x, y = T[k]
            put(cv, arr, x + dx, y + dy, al)
        p.stdin.write(cv.tobytes())
    p.stdin.close(); p.wait()
    print(f"fg: {N} frames")


def stage_bg(S, W):
    run([FF, "-v", "error", "-y", "-stream_loop", "-1", "-ss", str(S.get("broll_start", 0)), "-i", S["broll"], "-t", f"{S['end'] + 0.2:.3f}", "-an",
         "-vf", f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,setsar=1,fps={FPS},format=yuv420p",
         "-c:v", "libx264", "-crf", "12", "-preset", "slow", f"{W}/bg.mp4"])


def stage_cutout(S, W):
    cx, cy, cw, ch = S["cutout"]["crop"]
    px, py = S["cutout"].get("pick", [0.5, 0.45])
    run([sys.executable, S["shared"] + "/tools/cutout.py", f"{W}/bg.mp4", "0", f"{S['end'] + 0.1:.3f}", f"{W}/cut.webm", "--kind", "lift",
         "--crop", f"{cx},{cy},{cw},{ch}", "--pick", f"{px},{py}", "--fps", f"{FPS}/1"])


def stage_compose(S, W, out):
    end, n = S["end"], len(S["items"])
    cn = frame(S["cuts"][n])
    cut = S.get("cutout")
    ins, idx = [], {}

    def add(name, *args):
        idx[name] = len(idx)
        ins.extend(args)

    add("bg", "-i", f"{W}/bg.mp4")
    add("fg", "-i", f"{W}/fg.mov")
    for t in ("glassedge", "glassmask"):
        add(t, "-loop", "1", "-framerate", str(FPS), "-i", f"{W}/text/{t}.png")
    if cut:
        add("cut", "-c:v", "libvpx-vp9", "-i", f"{W}/cut.webm")
    add("audio", "-i", f"{W}/mix.wav")
    gj = json.load(open(f"{W}/text/glass.json"))
    cta_on = f"gte(t\\,{cn:.4f})"
    fade = f"fade=t=in:st={cn:.4f}:d=0.3:alpha=1"
    g = [f"[{idx['bg']}:v]fps={FPS},setpts=PTS-STARTPTS,split[v0][vb]"]
    # liquid glass behind the CTA: the footage under it, blurred, through a rounded mask, then the edge and tint
    g.append(f"[vb]crop={gj['w']}:{gj['h']}:{gj['x']}:{gj['y']},gblur=sigma=26:steps=3,format=yuva420p[gb]")
    g.append(f"[{idx['glassmask']}:v]format=gray[gm];[gb][gm]alphamerge,{fade}[ga]")
    g.append(f"[v0][ga]overlay={gj['x']}:{gj['y']}:enable='{cta_on}'[vg]")
    g.append(f"[{idx['glassedge']}:v]format=rgba,{fade}[ge];[vg][ge]overlay=0:0:enable='{cta_on}'[ve]")
    g.append(f"[{idx['fg']}:v]setpts=PTS-STARTPTS,format=rgba[fg];[ve][fg]overlay=0:0:eof_action=pass[vf]")
    cur = "vf"
    if cut:
        # keep = the part of the cut-out that goes in front (frame coords), feather = soft bottom edge in px
        cx, cy = cut["crop"][:2]
        kx, ky, kw, kh = cut.get("keep", cut["crop"])
        fe = cut.get("feather", 0)
        soft = (f",format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*clip((H-1-Y)/{fe},0,1)'" if fe else "")
        g.append(f"[{idx['cut']}:v]setpts=PTS-STARTPTS,format=yuva420p,crop={kw}:{kh}:{kx - cx}:{ky - cy}{soft}[cut]")
        g.append(f"[{cur}][cut]overlay={kx}:{ky}:eof_action=pass:enable='lt(t\\,{cn:.4f})'[vp]"); cur = "vp"
    g.append(f"[{cur}]format=yuv420p[vout]")
    run([FF, "-v", "error", "-y", *ins, "-filter_complex", ";".join(g), "-map", "[vout]", "-map", f"{idx['audio']}:a",
         "-t", f"{end:.3f}", "-r", str(FPS), "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-profile:v", "high",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    print("wrote", out)


def draw(S, W, out):
    os.makedirs(W, exist_ok=True)
    stage_text(S, W); stage_fg(S, W); stage_bg(S, W)
    if S.get("cutout"):
        stage_cutout(S, W)
    stage_compose(S, W, out)
