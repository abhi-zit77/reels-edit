"""courseintro: the split-caption look (docs/style.md) as one HyperFrames composition over your cut.

    import sys, os; sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-split-captions/engine"))
    from courseintro import Intro, WIDE, TIGHT
    I = Intro(P, base="base.mp4", dur=28.2, words=words, faces=faces)   # words: edit-time [{w,s,e}], faces: tools/faces.py
    I.cam(0, WIDE, settle=1.13)                        # cold open settles in
    I.split(.1, 3.45, left=[("lead", "if they don't get a cup"), ("key", "from you,")],
                      right=[("lead", "they're going to get"), ("lead", "a cup from"), ("key", "someone else.")])
    I.burn(3.537, "burn-02")                           # film burn, peak on the cut
    I.scene(3.537, 7.94, I.shot("orders.png", (240, 170, 1440, 810)))   # b-roll: a capture on the dark ground
    I.cam(7.94, TIGHT, settle=1.09)                    # every return from b-roll settles
    ...
    I.write(sfx_plan="plan.json"); I.snapshot([...], out); I.render(out_mp4)

The same engine edits the body of the video (pace="body", docs/style.md "The body"): fewer captions, gentler
settles, quieter sounds, screen recordings framed in a window with the speaker's live picture-in-picture and slow zooms
(`screen`), and a progress chapter card at every chapter (`progress_card`):

    B = Intro(P, base="base.mp4", dur=83.6, words=words, faces=faces, base_dur=80.5, base_at=2.6, pace="body")
    B.progress_card(0, 2.6, chapters, idx=2)           # "03 <name>" over a rail of the video's chapters
    B.screen(2.6, 34.7, "screen.mp4", pip=(1420, 40, 424, 432), hide=(1500, 45, 1870, 422),
             zooms=[(10.6, 1.5, (1190, 520)), (24.4, 1.0, None)])

Times are seconds on the composition timeline (0 = first frame; the cut starts at base_at). Screen coordinates
are 1920x1080.
Every caption word lands on the frame it is spoken (matched against `words`); a word that isn't found is
printed so you can fix the line (write it "shown|spoken", e.g. "first|1st").
"""
import json, math, os, re, shutil, sys

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from ytkit import Comp  # noqa: E402
from paths import LOGOS, BURNS  # noqa: E402

FONTS = ("https://fonts.googleapis.com/css2?family=Inter+Tight:ital,wght@0,500;0,600;0,700;0,800;1,500;1,600"
         "&family=DM+Mono:wght@500&display=block")
OR = "#F26B1D"                                   # the one accent colour: change it here
SHADOW = "0 2px 18px rgba(0,0,0,.55)"
WIDE, TIGHT = 1.18, 1.34
FPS = 30000 / 1001

# The intro is the dense version; the body is the same grammar, calmer (docs/style.md).
PACE = {
    "intro": dict(settle=1.09, settle_dur=.45, sfx=0, min_caption_gap=0.0),
    "body": dict(settle=1.06, settle_dur=.5, sfx=-4, min_caption_gap=8.0),
}

CSS = f"""
#root{{font-family:"Inter Tight",sans-serif}}
.cap{{position:absolute;display:flex;flex-direction:column;align-items:flex-start;z-index:30;color:#fff;text-shadow:{SHADOW}}}
.cap .ln{{white-space:nowrap}}
.cap .lead{{font-style:italic;font-weight:500;letter-spacing:-.012em;line-height:1.12}}
.cap .key{{font-weight:800;letter-spacing:-.04em;line-height:.98}}
.cap .num{{font-weight:800;letter-spacing:-.035em;line-height:.98;color:{OR};font-variant-numeric:tabular-nums;position:relative}}
.cap .num .ghost{{visibility:hidden}} .cap .num .live{{position:absolute;left:0;top:0}}
.cap .tuck{{align-self:flex-end;font-style:italic;font-weight:500;letter-spacing:-.012em;line-height:1.12;margin-top:6px}}
.cap .w{{display:inline-block;opacity:0}}
.cap .logos{{display:flex;gap:14px;margin-top:16px}}
.tile{{width:66px;height:66px;border-radius:16px;background:#fff;display:flex;align-items:center;justify-content:center;
      box-shadow:0 10px 26px rgba(0,0,0,.38);opacity:0}}
.tile svg{{width:38px;height:38px}}
.scene{{position:absolute;inset:0;overflow:hidden;opacity:0;background:radial-gradient(ellipse 48% 30% at 50% 96%,rgba(116,66,38,.42),transparent),
       radial-gradient(ellipse 50% 40% at 50% 42%,rgba(84,70,62,.38),transparent),linear-gradient(#232427,#17181B 72%,#1C1816)}}
.scene .ground{{position:absolute;inset:-40px;background-size:cover;background-position:center;filter:brightness(.7)}}
.scene .stage,.scene .whip{{position:absolute;inset:0;transform-origin:50% 50%}}
.shot{{position:absolute;border-radius:18px;overflow:hidden;box-shadow:0 30px 90px rgba(0,0,0,.55);
      outline:1px solid rgba(255,255,255,.08)}}
.shot img{{width:100%;height:100%;display:block}}
.piece{{position:absolute;background-repeat:no-repeat;opacity:0;border-radius:14px}}
.label{{position:absolute;font-weight:700;font-size:40px;letter-spacing:-.02em;color:#fff;white-space:nowrap;text-shadow:{SHADOW}}}
.label .c{{display:none}}
.burn{{position:absolute;inset:0;mix-blend-mode:screen;pointer-events:none}}
.burn video{{width:100%;height:100%;object-fit:cover;display:block}}
.mono{{font-family:"DM Mono",monospace;font-weight:500}}
.win{{position:absolute;border-radius:18px;overflow:hidden;background:#111214;box-shadow:0 34px 100px rgba(0,0,0,.6);
     outline:1px solid rgba(255,255,255,.08)}}
.win .wc{{position:absolute;left:0;top:0;transform-origin:0 0}}
.win video,.win img{{width:100%;height:100%;display:block;object-fit:cover}}
.pip{{position:absolute;border-radius:30px;overflow:hidden;box-shadow:0 18px 50px rgba(0,0,0,.55);outline:1px solid rgba(255,255,255,.1)}}
.blk{{position:absolute;inset:0;background:#000;pointer-events:none}}
"""


def norm(s):
    return re.sub(r"[^a-z0-9$'%.]", "", s.lower().replace("’", "'")).strip(".")


def est_width(text, size, heavy=False):
    """Rough rendered width of Inter Tight at `size` px (errs wide), for fitting a line beside the face."""
    t = 0.0
    for ch in text:
        if ch == " ": t += .25
        elif ch in "ijl.,;:'!|I": t += .27
        elif ch in "frt-": t += .36
        elif ch in "mwMW": t += .84
        elif ch.isupper(): t += .66
        elif ch.isdigit() or ch == "$": t += .58
        else: t += .54
    return t * size * (1.06 if heavy else 1.0)


def glyph_svg(name):
    p = f"{LOGOS}/{name}.svg"
    if not os.path.exists(p):
        sys.exit(f"no logo {name}.svg in {LOGOS}: run python3 ~/.claude/skills/long-video-to-reels/scripts/fetch_logo.py {name}")
    return re.sub(r"<title>.*?</title>", "", open(p).read())


class Intro:
    def __init__(self, P, base, dur, words, faces, base_dur=None, base_at=0.0, pace="intro"):
        """P: HyperFrames project dir. base: graded edit (4K is fine). faces: [(t0, t1, cx, cy, fw)] in 1920x1080 px.
        words and faces are in edit time; base_at shifts the whole cut later (a chapter card before it).
        pace: "intro" (dense) or "body" (the same grammar, calmer; see PACE)."""
        self.c = Comp(P, dur, fonts=FONTS, bg="#0b0c0e")
        self.P, self.D, self.base_at = P, dur, base_at
        self.words = [dict(w, s=w["s"] + base_at, e=w["e"] + base_at) for w in words]
        self.faces = [(f[0] + base_at, f[1] + base_at, *f[2:]) for f in faces]
        self.pace, self.p = pace, PACE[pace]
        self.base = base
        self.base_dur = base_dur or dur
        self.c.footage(base, media_start=0, t0=base_at, t1=min(dur, base_at + self.base_dur), cam_id="cam")
        self.c.css(CSS)
        self.cams, self.sfx, self.caps, self.n = [], [], [], 0
        self.js = self.c.js

    # ---- helpers ---------------------------------------------------------------------------------------------
    def id(self, p):
        self.n += 1
        return f"{p}{self.n}"

    def sound(self, t, kind, gain):
        self.sfx.append(dict(t=round(max(0, t), 3), kind=kind, gain=gain + self.p["sfx"]))

    def face_at(self, t):
        for f in self.faces:
            if f[0] <= t < f[1]: return f[2:]
        return self.faces[-1][2:]

    def onsets(self, spoken, t0, t1, after=None):
        """Spoken onset for each token, matched in order inside [t0-.3, t1] (from `after` if given)."""
        lo = t0 - .3 if after is None else after
        cand = [w for w in self.words if lo <= w["s"] <= t1]
        out, k, prev = [], 0, t0
        for tok in spoken:
            n, hit = norm(tok), None
            for j in range(k, len(cand)):
                if norm(cand[j]["w"]) == n: hit = j; break
            if hit is None:
                print(f"  word not found near {t0:.2f}-{t1:.2f}: {tok!r} (timed after the last word)")
                t = prev + .1
            else:
                t, k = cand[hit]["s"], hit + 1
            out.append(round(max(t, t0), 3)); prev = t
        return out

    # ---- camera ----------------------------------------------------------------------------------------------
    def _xy(self, s, cx, cy, face_y=505):
        x = -s * (cx - 960)
        y = face_y - (540 + s * (cy - 540))
        lx, ly = (s - 1) * 960, (s - 1) * 540
        return round(max(-lx, min(lx, x)), 1), round(max(-ly, min(ly, y)), 1)

    def cam(self, t, s, settle=None, dur=None, whoosh=True):
        """Frame the speaker centred on the face at scale s from time t. settle=1.09 zooms out into it (returns, cold open);
        settle=True uses the pace's settle (1.09 intro, 1.06 body)."""
        if settle is True: settle = self.p["settle"]
        dur = dur or self.p["settle_dur"]
        cx, cy, fw = self.face_at(t + .05)
        x, y = self._xy(s, cx, cy)
        self.cams.append((t, s, cx, cy, fw))
        if settle:
            s0 = s * settle
            x0, y0 = self._xy(s0, cx, cy)
            self.js(f'tl.fromTo("#cam",{{scale:{s0:.4f},x:{x0},y:{y0}}},{{scale:{s:.4f},x:{x},y:{y},duration:{dur},ease:"power3.out",immediateRender:false}},{t:.3f});')
            if whoosh and t > .1: self.sound(t - .04, "swish", -38)
            f = 1 / FPS        # the first two frames of a settle carry a little blur
            self.js(f'tl.set("#vcam",{{filter:"blur(5px)"}},{t:.3f});tl.set("#vcam",{{filter:"blur(2px)"}},{t + f:.3f});'
                    f'tl.set("#vcam",{{filter:"blur(0px)"}},{t + 2 * f:.3f});')
        else:
            self.js(f'tl.set("#cam",{{scale:{s:.4f},x:{x},y:{y}}},{t:.3f});')

    def cam_state(self, t):
        st = [c for c in self.cams if c[0] <= t + 1e-3]
        return st[-1] if st else (0, WIDE, *self.face_at(t))

    # ---- split captions --------------------------------------------------------------------------------------
    def split(self, t0, t1, left=(), right=(), top=372, gap=58, lead=46, key=104, fade=.2):
        """Two caption groups flanking the face at eye level. Each line: (style, text) with style in
        lead | key | num | tuck | logos. Words arrive on their spoken onset; both groups clear together at t1."""
        _, s, cx, cy, fw = self.cam_state(t0 + .02)
        hw = s * fw * .62
        edges = {"left": 960 - hw - gap, "right": 960 + hw + gap}
        maxw = min(edges["left"] - 96, 1824 - edges["right"])
        gid = self.id("g")
        self.caps.append((t0, t1))
        self._cur = None                      # words are matched in reading order: left group, then right
        for side, lines in (("left", left), ("right", right)):
            if not lines: continue
            pos = f"right:{1920 - edges['left']:.0f}px" if side == "left" else f"left:{edges['right']:.0f}px"
            parts = []
            for li, ln in enumerate(lines):
                style, text = ln[0], ln[1]
                opt = ln[2] if len(ln) > 2 else {}
                parts.append(self._line(gid, side, li, style, text, opt, t0, t1, maxw, lead, key))
            self.c.html(f'<div class="cap {gid}" id="{gid}{side}" style="{pos};top:{top}px">{"".join(parts)}</div>')
        self.js(f'tl.to(".{gid}",{{opacity:0,filter:"blur(6px)",duration:{fade},ease:"power2.in"}},{t1 - fade:.3f});'
                f'tl.set(".{gid}",{{display:"none"}},{t1:.3f});')

    def _line(self, gid, side, li, style, text, opt, t0, t1, maxw, lead, key):
        lid = f"{gid}{side[0]}{li}"
        if style == "logos":
            names = text.split()
            at = opt["t"] if "t" in opt else self.onsets([opt.get("at", names[0])], t0, t1)[0] + opt.get("delay", .05)
            tiles = "".join(f'<div class="tile" id="{lid}_{k}">{glyph_svg(n)}</div>' for k, n in enumerate(names))
            for k in range(len(names)):
                tt = at + .08 * k
                self.js(f'tl.fromTo("#{lid}_{k}",{{opacity:0,x:-40,filter:"blur(10px)"}},{{opacity:1,x:0,filter:"blur(0px)",duration:.25,ease:"power3.out"}},{tt:.3f});')
                self.sound(tt, "pop", -38)
            return f'<div class="logos">{tiles}</div>'
        toks = text.split()
        shown = [t.split("|")[0] for t in toks]
        spoken = [t.split("|")[-1] for t in toks]
        line = " ".join(shown)
        base = {"lead": lead, "tuck": lead - 6, "key": key, "num": key}[style]
        heavy = style in ("key", "num")
        size = min(base, int(maxw / max(1, est_width(line, 1, heavy))))
        if style == "num":
            m = re.match(r"^(\$?)([\d.]+)([A-Za-z%]*)$", shown[0])
            at = self.onsets(spoken, t0, t1, self._cur)[0]; self._cur = at + .01
            pre, val, suf = m.group(1), float(m.group(2)), m.group(3)
            dec = len(m.group(2).split(".")[1]) if "." in m.group(2) else 0
            self.js(f'(function(){{const e=document.getElementById("{lid}live");'
                    f'FX.driver(tl,{at:.3f},{at + .55:.3f},function(t){{const k=Math.min(1,Math.max(0,(t-{at:.3f})/.55));'
                    f'const v={val}*(1-Math.pow(1-k,3));e.textContent="{pre}"+v.toFixed({dec})+"{suf}";}});}})();')
            self.js(f'tl.fromTo("#{lid}",{{opacity:0,filter:"blur(8px)",y:10}},{{opacity:1,filter:"blur(0px)",y:0,duration:.12,ease:"power2.out"}},{at:.3f});')
            self.sound(at, "pop", -34); self.sound(at + .55, "ding", -36)
            col = f";color:{opt['color']}" if "color" in opt else ""        # e.g. white where the wall behind is orange
            return (f'<div class="ln num" id="{lid}" style="font-size:{size}px;opacity:0{col}">'
                    f'<span class="ghost">{shown[0]}</span><span class="live" id="{lid}live">{pre}0{suf}</span></div>')
        ons = self.onsets(spoken, t0, t1, self._cur); self._cur = ons[-1] + .01
        spans = []
        for k, (w, t) in enumerate(zip(shown, ons)):
            wid = f"{lid}w{k}"
            spans.append(f'<span class="w" id="{wid}">{w}</span>')
            self.js(f'tl.fromTo("#{wid}",{{opacity:0,filter:"blur(8px)",y:10}},{{opacity:1,filter:"blur(0px)",y:0,duration:.12,ease:"power2.out"}},{t:.3f});')
        if style == "key": self.sound(ons[0], "pop", -36)
        return f'<div class="ln {style}" style="font-size:{size}px">{" ".join(spans)}</div>'

    # ---- b-roll scenes ---------------------------------------------------------------------------------------
    def scene(self, t0, t1, inner, ground=None, push=(1.0, 1.05), whip=False, z=20):
        """A full-frame b-roll layer. push: (from, to) scale across the scene. whip: fast zoom-in with blur at t0."""
        sid = self.id("sc")
        gnd = f'<div class="ground" style="background-image:url({self.c.asset(ground)})"></div>' if ground else ""
        self.c.html(f'<div class="scene" id="{sid}" style="z-index:{z}">{gnd}<div class="stage" id="{sid}s">'
                    f'<div class="whip" id="{sid}w">{inner}</div></div></div>')
        self.js(f'tl.set("#{sid}",{{opacity:1}},{t0:.3f});tl.set("#{sid}",{{opacity:0}},{t1:.3f});')
        if push: self.js(f'tl.fromTo("#{sid}s",{{scale:{push[0]}}},{{scale:{push[1]},duration:{t1 - t0:.3f},ease:"none"}},{t0:.3f});')
        if whip:
            self.js(f'tl.fromTo("#{sid}w",{{scale:1.9,filter:"blur(16px)"}},{{scale:1,filter:"blur(0px)",duration:.3,ease:"power3.out",immediateRender:false}},{t0:.3f});')
            self.sound(t0 - .12, "whoosh", -28)
        return sid

    def shot(self, img, rect, wipe_at=None, wipe_dur=.7):
        """HTML for one capture at rect=(x, y, w, h); wipe_at reveals it left to right (lines drawing)."""
        x, y, w, h = rect
        sid = self.id("shot")
        if wipe_at is not None:
            self.js(f'tl.fromTo("#{sid}",{{clipPath:"inset(0% 100% 0% 0% round 18px)"}},{{clipPath:"inset(0% 0% 0% 0% round 18px)",duration:{wipe_dur},ease:"power2.inOut"}},{wipe_at:.3f});')
            self.sound(wipe_at, "swish", -34)
        return (f'<div class="shot" id="{sid}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
                f'<img src="{self.c.asset(img)}"></div>')

    def pieces(self, img, nat, rect, cells, times, pop=.36):
        """Cut a capture into pieces that pop in one by one. nat=(w,h) of the image, rect where the whole image sits,
        cells=[(x, y, w, h)] in image px, times=[t] per cell."""
        X, Y, Wd, Hd = rect
        k = Wd / nat[0]
        rel = self.c.asset(img)
        out = []
        for i, ((cx, cy, cw, ch), t) in enumerate(zip(cells, times)):
            pid = self.id("pc")
            out.append(f'<div class="piece" id="{pid}" style="left:{X + cx * k:.1f}px;top:{Y + cy * k:.1f}px;width:{cw * k:.1f}px;'
                       f'height:{ch * k:.1f}px;background-image:url({rel});background-size:{Wd:.1f}px {Hd:.1f}px;'
                       f'background-position:{-cx * k:.1f}px {-cy * k:.1f}px"></div>')
            self.js(f'tl.fromTo("#{pid}",{{opacity:0,scale:.9,y:16}},{{opacity:1,scale:1,y:0,duration:{pop},ease:"power3.out"}},{t:.3f});')
            self.sound(t, "tick", -36)
        return "".join(out)

    def arrow(self, t, start, end, label=None, label_at=None, label_pos=None, bend=-60, label_style=""):
        """An orange arrow drawn from start to end (screen px) with an optional typed label. Returns HTML.
        The label is white with a shadow; on a light screen pass label_style="color:#1d1b18;text-shadow:none"."""
        aid = self.id("ar")
        (x0, y0), (x1, y1) = start, end
        mx, my = (x0 + x1) / 2 + bend, (y0 + y1) / 2 - abs(bend) * .3
        ang = math.atan2(y1 - my, x1 - mx)
        hl = 22
        h1 = (x1 - hl * math.cos(ang - .5), y1 - hl * math.sin(ang - .5))
        h2 = (x1 - hl * math.cos(ang + .5), y1 - hl * math.sin(ang + .5))
        svg = (f'<svg style="position:absolute;inset:0;overflow:visible" width="1920" height="1080">'
               f'<path id="{aid}p" d="M{x0},{y0} Q{mx},{my} {x1},{y1}" pathLength="1" fill="none" stroke="{OR}" stroke-width="6" '
               f'stroke-linecap="round" stroke-dasharray="1" stroke-dashoffset="1"/>'
               f'<path id="{aid}h" d="M{h1[0]:.1f},{h1[1]:.1f} L{x1},{y1} L{h2[0]:.1f},{h2[1]:.1f}" fill="none" stroke="{OR}" '
               f'stroke-width="6" stroke-linecap="round" stroke-linejoin="round" opacity="0"/></svg>')
        self.js(f'tl.fromTo("#{aid}p",{{attr:{{"stroke-dashoffset":1}}}},{{attr:{{"stroke-dashoffset":0}},duration:.4,ease:"power2.inOut"}},{t:.3f});'
                f'tl.to("#{aid}h",{{attr:{{opacity:1}},duration:.08}},{t + .36:.3f});')
        self.sound(t, "marker", -34)
        html = svg
        if label:
            lx, ly = label_pos
            html += self.typed(label, label_at or t + .2, (lx, ly), cls="label", style=label_style)
        return html

    def typed(self, text, t, pos, cls="label", per=.035, style="", cursor=False, sound_every=0):
        """Text typed one character at a time from t. Returns HTML."""
        tid = self.id("ty")
        chars = "".join(f'<span class="c" id="{tid}c{i}">{"&nbsp;" if ch == " " else ch}</span>' for i, ch in enumerate(text))
        for i in range(len(text)):
            self.js(f'tl.set("#{tid}c{i}",{{display:"inline"}},{t + i * per:.3f});')   # the cursor follows the last typed letter
            if sound_every and i % sound_every == 0 and text[i] != " ": self.sound(t + i * per, "tick", -42)
        cur = ""
        if cursor:
            cur = f'<span id="{tid}cur" style="display:inline-block;width:.08em;height:.9em;background:#fff;margin-left:.06em;vertical-align:-.08em"></span>'
            end = t + len(text) * per
            for k in range(6):
                self.js(f'tl.set("#{tid}cur",{{opacity:{0 if k % 2 == 0 else 1}}},{end + .2 + k * .26:.3f});')
        return f'<div class="{cls}" style="left:{pos[0]}px;top:{pos[1]}px;{style}">{chars}{cur}</div>'

    # ---- the "what you'll get" card, the roadmap, the chapter card -------------------------------------------
    def show_card(self, t0, t1, title, items, screens, ground=None):
        """Rounded screen cycling your captures, the speaker's live picture-in-picture, and the promise list.
        title: lead text in their words, e.g. "I'm going to show you"; items: [(text, t)] with t the spoken onset;
        screens: [(img, t)] each shown from t. Words come from what is said."""
        S = (150, 236, 1180, 664)
        lay = [f'<div class="label" style="left:{S[0]}px;top:150px;font-style:italic;font-weight:500;font-size:46px">{title}</div>']
        scr = []
        for k, (img, t) in enumerate(screens):
            iid = self.id("cs")
            scr.append(f'<img id="{iid}" src="{self.c.asset(img)}" style="position:absolute;inset:0;width:100%;height:100%;'
                       f'object-fit:contain;opacity:{1 if k == 0 else 0}">')
            if k: self.js(f'tl.set("#{iid}",{{opacity:1}},{t:.3f});'); self.sound(t, "tick", -36)
            nxt = screens[k + 1][1] if k + 1 < len(screens) else None
            if nxt: self.js(f'tl.set("#{iid}",{{opacity:0}},{nxt:.3f});')
        lay.append(f'<div class="shot" style="left:{S[0]}px;top:{S[1]}px;width:{S[2]}px;height:{S[3]}px;background:#111214">{"".join(scr)}</div>')
        # PiP: the speaker, live, framed on the face
        cx, cy, fw = self.face_at(t0 + .1)
        k = .64
        px, py, pw, ph = 1430, 236, 340, 410
        tx, ty = pw / 2 - cx * k, ph * .42 - cy * k
        pid = self.id("pip")
        lay.append(f'<div class="shot" style="left:{px}px;top:{py}px;width:{pw}px;height:{ph}px">'
                   f'<div style="position:absolute;left:{tx:.0f}px;top:{ty:.0f}px;width:{1920 * k:.0f}px;height:{1080 * k:.0f}px">'
                   f'<video id="{pid}" src="{self.c.asset(self.base) if os.path.isabs(self.base) else self.base}" muted playsinline '
                   f'data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-media-start="{t0 - self.base_at:.3f}" data-track-index="3" '
                   f'style="width:100%;height:100%;object-fit:cover;display:block"></video></div></div>')
        # promise list under the PiP: the current item white with the orange rule, earlier ones grey
        prev = None
        rule = self.id("rule")
        lay.append(f'<div id="{rule}" style="position:absolute;left:{px}px;top:{py + ph + 34}px;width:5px;height:44px;'
                   f'border-radius:3px;background:{OR};opacity:0"></div>')
        for i, (text, word) in enumerate(items):
            iid = self.id("it")
            at = word
            y = py + ph + 30 + i * 62
            lay.append(f'<div id="{iid}" class="label" style="left:{px + 22}px;top:{y}px;font-size:36px;font-weight:600;opacity:0">{text}</div>')
            self.js(f'tl.fromTo("#{iid}",{{opacity:0,x:-16,filter:"blur(6px)"}},{{opacity:1,x:0,filter:"blur(0px)",duration:.22,ease:"power3.out"}},{at:.3f});'
                    f'tl.set("#{rule}",{{opacity:1,y:{i * 62}}},{at:.3f});')
            if prev is not None: self.js(f'tl.to("#{prev}",{{color:"rgba(255,255,255,.42)",duration:.2}},{at:.3f});')
            self.sound(at, "pop", -36)
            prev = iid
        return self.scene(t0, t1, "".join(lay), ground=ground, push=(1.0, 1.03))

    def roadmap(self, t0, t1, chapters, first_at=None, step=.24, ground=None):
        """The real chapter names stepping in, then the stage pulls back."""
        first_at = first_at or t0 + .15
        rows = []
        x, y0, gap = 300, 210, 112
        for i, name in enumerate(chapters):
            rid = self.id("rm")
            t = first_at + i * step
            rows.append(f'<div id="{rid}" style="position:absolute;left:{x}px;top:{y0 + i * gap}px;display:flex;align-items:baseline;gap:34px;opacity:0">'
                        f'<span class="mono" style="font-size:30px;color:rgba(255,255,255,.5)">{i + 1:02d}</span>'
                        f'<span style="font-weight:700;font-size:58px;letter-spacing:-.03em;color:#fff">{name}</span></div>')
            self.js(f'tl.fromTo("#{rid}",{{opacity:0,y:18,filter:"blur(8px)"}},{{opacity:1,y:0,filter:"blur(0px)",duration:.3,ease:"power3.out"}},{t:.3f});')
            self.sound(t, "tick", -38)
        line = (f'<div style="position:absolute;left:{x - 60}px;top:{y0 + 8}px;width:2px;height:{gap * (len(chapters) - 1) + 40}px;'
                f'background:rgba(255,255,255,.14)"></div>')
        dot = self.id("dot")
        dots = f'<div id="{dot}" style="position:absolute;left:{x - 67}px;top:{y0 + 20}px;width:16px;height:16px;border-radius:50%;background:{OR}"></div>'
        return self.scene(t0, t1, line + "".join(rows) + dots, ground=ground, push=(1.1, 1.0))

    def chapter_card(self, t0, t1, num, name, ground=None):
        """After the last line: "01" and the chapter name typed with a cursor over a drawn timeline rule."""
        rid = self.id("tl")
        rule = (f'<div id="{rid}" style="position:absolute;left:220px;top:640px;width:1480px;height:2px;background:rgba(255,255,255,.22);'
                f'transform-origin:0 50%"></div>'
                f'<div style="position:absolute;left:212px;top:632px;width:18px;height:18px;border-radius:50%;background:{OR}"></div>')
        self.js(f'tl.fromTo("#{rid}",{{scaleX:0}},{{scaleX:1,duration:.5,ease:"power3.out"}},{t0 + .05:.3f});')
        numh = f'<div class="mono" style="position:absolute;left:220px;top:420px;font-size:44px;color:rgba(255,255,255,.55)">{num}</div>'
        title = self.typed(name, t0 + .18, (214, 480), cls="label", per=.032, cursor=True, sound_every=2,
                           style="font-size:104px;font-weight:800;letter-spacing:-.04em;text-shadow:none")
        return self.scene(t0, t1, rule + numh + title, ground=ground, push=(1.0, 1.02))

    def progress_card(self, t0, t1, chapters, idx, ground=None, hold_from=None):
        """The body's chapter card, at every chapter: where we are in the video. A rail holds one segment per chapter
        (the roadmap's chapters); the done ones are white, the current one fills orange as the card opens (the
        playhead moving on, the one orange), then its number and name type in with a cursor."""
        n = len(chapters)
        X0, X1, Y, gap = 220, 1700, 690, 14
        segw = (X1 - X0 - gap * (n - 1)) / n
        h = []
        for i in range(n):
            x = X0 + i * (segw + gap)
            col = "rgba(255,255,255,.55)" if i < idx else "rgba(255,255,255,.14)"
            h.append(f'<div style="position:absolute;left:{x:.1f}px;top:{Y}px;width:{segw:.1f}px;height:6px;border-radius:3px;background:{col}"></div>')
            h.append(f'<div class="mono" style="position:absolute;left:{x:.1f}px;top:{Y + 24}px;font-size:22px;'
                     f'color:rgba(255,255,255,{.8 if i == idx else .32})">{i + 1:02d}</div>')
            if i == idx:
                fid = self.id("pf")
                h.append(f'<div id="{fid}" style="position:absolute;left:{x:.1f}px;top:{Y}px;width:{segw:.1f}px;height:6px;'
                         f'border-radius:3px;background:{OR};transform-origin:0 50%"></div>')
                self.js(f'tl.fromTo("#{fid}",{{scaleX:0}},{{scaleX:1,duration:.6,ease:"power2.inOut"}},{t0 + .12:.3f});')
        name = chapters[idx]
        size = min(104, int((X1 - X0) / est_width(name, 1, True)))
        h.append(f'<div class="mono" style="position:absolute;left:{X0}px;top:{Y - 300}px;font-size:44px;color:rgba(255,255,255,.55)">{idx + 1:02d}</div>')
        h.append(self.typed(name, t0 + .4, (X0 - 6, Y - 240), cls="label", per=.03, cursor=True, sound_every=2,
                            style=f"font-size:{size}px;font-weight:800;letter-spacing:-.04em;text-shadow:none"))
        self.sound(t0 + .12, "swish", -34)
        return self.scene(t0, t1, "".join(h), ground=ground, push=(1.0, 1.02))

    # ---- screen recordings (body) ------------------------------------------------------------------------------
    def _zoom(self, z, focus, rect, nat, hide=None):
        """Window-local (tx, ty) for zoom z centred on focus (recording px), clamped so no edge of the recording
        shows. If a recorder bubble (hide) would show at this zoom, the view slides until it is out of frame."""
        _, _, W, H = rect
        k = z * W / nat[0]
        if focus is None: tx, ty = 0.0, 0.0
        else: tx, ty = W / 2 - k * focus[0], H / 2 - k * focus[1]
        tx, ty = max(W - z * W, min(0.0, tx)), max(H - z * H, min(0.0, ty))
        if hide and z > 1.001:
            x0, y0, x1, y1 = hide
            if tx + k * x0 < W and tx + k * x1 > 0 and ty + k * y1 > 0 and ty + k * y0 < H:
                if W - k * x0 <= 0: tx = max(tx, W - k * x0)          # push it off the right edge
                elif -k * y1 >= H - z * H: ty = min(ty, -k * y1)       # or off the top
        return round(tx, 1), round(ty, 1), k

    def screen(self, t0, t1, src, zooms=(), rect=(96, 54, 1728, 972), nat=(1920, 1080), pip=None, hide=None,
               ground=None, media_at=None, zdur=.9, z=20):
        """A screen recording framed in a rounded window on the dark ground (the body's screen grammar).
        src: a video on the edit timeline (same cut as the base) or a still. zooms: [(t, z, (fx, fy) | None)], slow
        eased zooms toward what is named (recording px), z 1.0 = the whole window. pip=(x, y, w, h): the speaker live from
        the base, framed on the face, in a corner of the window, over the recorder's own camera bubble if it has one.
        hide=(x0, y0, x1, y1): that bubble in recording px; it must stay under the PiP or out of frame (checked)."""
        X, Y, W, H = rect
        wid = self.id("win")
        rel = self.c.asset(src) if os.path.isabs(src) else src
        if rel.endswith((".png", ".jpg", ".jpeg", ".webp")):
            inner = f'<img src="{rel}">'
        else:
            ms = (t0 - self.base_at) if media_at is None else media_at
            inner = (f'<video id="v{wid}" src="{rel}" muted playsinline data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" '
                     f'data-media-start="{ms:.3f}" data-track-index="2"></video>')
        h = [f'<div class="win" style="left:{X}px;top:{Y}px;width:{W}px;height:{H}px">'
             f'<div class="wc" id="{wid}" style="width:{W}px;height:{H}px">{inner}</div></div>']
        states = [(t0, 1.0, 0.0, 0.0)]
        for (t, zz, focus) in zooms:
            tx, ty, _ = self._zoom(zz, focus, rect, nat, hide)
            self.js(f'tl.to("#{wid}",{{scale:{zz},x:{tx},y:{ty},duration:{zdur},ease:"power2.inOut"}},{t:.3f});')
            self.sound(t, "swish", -40)
            states.append((t, zz, tx, ty))
        self._screens = getattr(self, "_screens", {})
        self._screens[wid] = (rect, nat, states, zdur)
        if pip:
            px, py, pw, ph = pip
            cx, cy, fw = self.face_at(t0 + .1)
            kk = .7
            tx, ty = pw / 2 - cx * kk, ph * .44 - cy * kk
            rel_b = self.c.asset(self.base) if os.path.isabs(self.base) else self.base
            h.append(f'<div class="pip" style="left:{px}px;top:{py}px;width:{pw}px;height:{ph}px">'
                     f'<div style="position:absolute;left:{tx:.0f}px;top:{ty:.0f}px;width:{1920 * kk:.0f}px;height:{1080 * kk:.0f}px">'
                     f'<video id="p{wid}" src="{rel_b}" muted playsinline data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" '
                     f'data-media-start="{t0 - self.base_at:.3f}" data-track-index="3" '
                     f'style="width:100%;height:100%;object-fit:cover;display:block"></video></div></div>')
        if hide: self._check_hide(states, rect, nat, hide, pip, zdur)
        self.last_screen = wid
        return self.scene(t0, t1, "".join(h), ground=ground, push=None, z=z)

    def _check_hide(self, states, rect, nat, hide, pip, zdur):
        """Sample every zoom (and the moves between) and report any frame where the recorder's bubble peeks out."""
        X, Y, W, H = rect
        x0, y0, x1, y1 = hide
        def ease(p): return 2 * p * p if p < .5 else 1 - (-2 * p + 2) ** 2 / 2        # power2.inOut
        bad = []
        for a, b in zip(states, states[1:]):
            for i in range(13):
                e = ease(i / 12)
                zz = a[1] + (b[1] - a[1]) * e; tx = a[2] + (b[2] - a[2]) * e; ty = a[3] + (b[3] - a[3]) * e
                k = zz * W / nat[0]
                bx0, bx1 = max(0, tx + k * x0) + X, min(W, tx + k * x1) + X
                by0, by1 = max(0, ty + k * y0) + Y, min(H, ty + k * y1) + Y
                if bx1 <= bx0 or by1 <= by0: continue                        # out of frame
                if pip and pip[0] <= bx0 and bx1 <= pip[0] + pip[2] and pip[1] <= by0 and by1 <= pip[1] + pip[3]: continue
                bad.append(round(b[0] + (i / 12) * zdur, 2))
        if bad: print(f"  WARNING: the recorder's bubble shows at {sorted(set(bad))[:6]}: move the zoom or the PiP")
        if not states[1:] and not (pip and pip[0] <= X + x0 * W / nat[0] and X + x1 * W / nat[0] <= pip[0] + pip[2]):
            print("  WARNING: the recorder's bubble is not under the PiP")

    def screen_pt(self, wid, t, x, y):
        """Where recording pixel (x, y) sits on screen at time t (after the zoom in progress lands)."""
        rect, nat, states, _ = self._screens[wid]
        st = [s_ for s_ in states if s_[0] <= t + 1e-3][-1]
        k = st[1] * rect[2] / nat[0]
        return round(rect[0] + st[2] + k * x), round(rect[1] + st[3] + k * y)

    def fade(self, t, dur=.35, out=False, z=60):
        """Black in at the start (out=False: from black to picture) or out at the end."""
        bid = self.id("blk")
        self.c.html(f'<div class="blk" id="{bid}" style="z-index:{z};opacity:{0 if out else 1}"></div>')
        self.js(f'tl.to("#{bid}",{{opacity:{1 if out else 0},duration:{dur},ease:"power1.inOut"}},{t:.3f});')

    # ---- transitions -----------------------------------------------------------------------------------------
    def burn(self, t, name, gain=-27):
        """A film burn with its white peak on the cut at t, screen blended over everything but captions. Names: burn-02, 20, 33,
        37, 40, 43, 44 (reels-shared/kit/burns/h, made in code; point REELS_BURNS at a folder of your own to swap them)."""
        b = json.load(open(f"{BURNS}/burns.json"))
        b = b.get(f"{name}.mp4") or sys.exit(f"no {name} in {BURNS}: there is {', '.join(sorted(k[:-4] for k in b))}")
        meta = dict(peak=b["peak_frame"] / FPS, dur=b["frames"] / FPS)
        dst_dir = os.path.join(self.P, "assets"); os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, f"{name}.mp4")
        if not os.path.exists(dst): shutil.copyfile(f"{BURNS}/{name}.mp4", dst)
        t0 = max(0, t - meta["peak"])
        ms = meta["peak"] - (t - t0)
        self.n += 1
        self.c.media += (f'<div class="burn" style="z-index:28"><video id="burn{self.n}" src="assets/{name}.mp4" muted playsinline '
                         f'data-start="{t0:.3f}" data-duration="{meta["dur"] - ms:.3f}" data-media-start="{ms:.3f}" '
                         f'data-track-index="{4 + self.n % 3}"></video></div>\n')
        self.sound(t - .18, "whoosh", gain)

    def dip(self, t, color="#F4EDE3", strength=.55):
        """A soft light dip between two b-roll scenes (the cut is at t)."""
        self.c.fx("white_flash", t - .1, t + .32, z=29, color=color, strength=strength, cut=t)
        self.sound(t - .1, "swish", -32)

    # ---- output ----------------------------------------------------------------------------------------------
    def write(self, sfx_plan=None):
        gap = self.p["min_caption_gap"]
        if gap:                                # the body keeps captions for the lines that matter: about one per 10-15 s
            cs = sorted(self.caps)
            for (a0, a1), (b0, b1) in zip(cs, cs[1:]):
                if b0 - a1 < gap: print(f"  pace: captions at {a0:.1f} and {b0:.1f} are {b0 - a1:.1f} s apart (body wants {gap:.0f}+)")
        self.c.write()
        if sfx_plan:
            json.dump({"fade": False, "sfx": sorted(self.sfx, key=lambda e: e["t"])}, open(sfx_plan, "w"), indent=1)
        return os.path.join(self.P, "index.html")

    def snapshot(self, times, out):
        self.c.snapshot(times, out)
        return os.path.join(out, "sheet.jpg")

    def render(self, out, resolution=None, quality="delivery"):
        return self.c.render(out, quality=quality, resolution=resolution)
