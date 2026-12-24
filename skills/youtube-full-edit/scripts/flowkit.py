"""flowkit: the demo-board-shorts board in 16:9, for the YouTube edits (youtube-full-edit, youtube-hook-intro, youtube-broll-edit).

  - ONE board beside the speaker instead of figures popping in and out one by one. Scenes (recreated product UI from uikit,
    receipts, diagrams, lines of the script) float in the video with drop shadows and no backing panel; the board's camera
    flies scene to scene along an orange line, so each idea leads into the next. A thread element comes back.
  - Three states. full: the speaker full frame. split: the speaker slides to one side and the scenes float on the other,
    over the empty side of the room. canvas: a scene takes the middle while the video behind it blurs and dims (a focus
    pull), and the words run under it as blur lines.
  - Every jump cut hides inside a move: a state change, or a move-through (a 0.5 s camera move centred on the cut).
    No hard punch-ins.
  - Smooth S-curves over 12-20 frames with soft motion blur from real velocity (motion-toolkit smear). No whips.
  - Text keeps the house blur: words rise out of a blur on their spoken time (fx/blur_line). Objects travel in on kit.land.

    sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
    from ytkit import Comp
    from flowkit import Flow, Board, ico, app_icon, claude_mark, phone, lock, ios, chat, site
    c = Comp(P, D); c.footage("base.mp4")
    fl = Flow(c, cuts=CUTS)              # side="right": the board comes in on the right
    ui, J = fl.ui, fl.js                 # uikit pieces (ui.win, ui.claude, ui.cursor + ui.move) and timeline js (UIK.*)
    bd = Board(fl)
    fl.state(0, "full"); fl.cut(CUTS[2], "split"); fl.through(CUTS[0])
    i = bd.scene(t0, ui.win(100, 120, 1000, 660, "Assistant", body), rect=(100, 120, 1000, 660))
    bd.zoom(t, i, (x, y, w, h))          # push in on the part being named
    fl.captions(words)                   # the words under the board while it fills the frame (canvas)
    fl.build(); c.write()

Times are seconds on the composition's clock. Board px: each scene is a 1200 x 900 box on a snake, content usually in
(100, 80, 1000, 740). Reference: youtube-full-edit/reference/flow.md. Needs the demo-board-shorts and motion-toolkit skills.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "demo-board-shorts/scripts"))
import uikit                                                    # noqa: E402
from uikit import (E, ico, app_icon, claude_mark, phone, lock, ios, chat, site,   # noqa: E402,F401
                   quote_calc, planner, agents, dashboard)

from paths import LOGOS                                         # noqa: E402

W, H = 1920, 1080
T = 0.5                                  # every state change 
E_STATE = [.55, 0, .25, 1]               # state changes and move-throughs
E_FLY = [.45, 0, .2, 1]                  # board camera flights 
E_PUSH = [.74, 0, .16, 1.12]             # push-ins on the speaker: slow, very fast, slow, small settle
SLIDE = 470                              # px the speaker slides for split (a centred face lands ~27% across)
PW = W + 300                             # panel width (wider than the frame so canvas hides its soft edge)
PANEL = {"full": W + 60, "split": 860, "canvas": -260}     # panel left edge (side right)
VIEW = {"split": (1100, 90, 770, 900), "canvas": (190, 66, 1540, 800)}   # split starts right of the soft edge   # where a framed rect lands (screen px)
CAP_BOX = (240, 900, 1440, 130)          # canvas captions
VIEW_IN = 40                             # the view (and its 150 px soft clip edge) starts this far inside the panel, left of every framed rect
SCALE_MAX = 1.6                         # board camera never magnifies past this (small rects get padded)

FLOW16_CSS = r"""
/* ===== flowkit (16:9 board) ===== */
#flw{position:absolute;top:0;height:1080px;z-index:17;pointer-events:none;will-change:transform}
#flwview{position:absolute;top:0;bottom:0;overflow:hidden}
#cam{background:#010101}   /* the strip the slide uncovers: match it to your room's edge colour */
#flwc{position:absolute;left:0;top:0;transform-origin:0 0}
/* the focus pull sits ABOVE the speaker's cutout (#fg, z 15). Under it, the blur lands on the room but not the person for
   a second and they look pasted on. The board floats above both. */
#flwfocus{position:absolute;inset:0;z-index:16;pointer-events:none;opacity:0;
  backdrop-filter:blur(20px) brightness(.6) saturate(1.1);-webkit-backdrop-filter:blur(20px) brightness(.6) saturate(1.1)}
.flws{position:absolute;width:1200px;height:900px}
.flwtx{position:absolute;color:#fff}
.flwcard{position:absolute;background:#fff;border-radius:30px;overflow:hidden;
  box-shadow:0 34px 80px -18px rgba(0,0,0,.72),0 10px 26px rgba(0,0,0,.35),0 0 0 1.5px rgba(255,255,255,.06)}
.flwcard.dk{background:#17181B;color:#F2F1ED;box-shadow:0 40px 90px -30px rgba(0,0,0,.8),0 0 0 1.5px rgba(255,255,255,.08)}
.flwlink{fill:none;stroke:#FF6A13;stroke-width:3;stroke-linecap:round;opacity:.6}
.flwdot{fill:#FF6A13}
.ui .uiwin{box-shadow:0 34px 80px -18px rgba(0,0,0,.72),0 10px 26px rgba(0,0,0,.35),0 0 0 1.5px rgba(255,255,255,.06)}
.ui .ph{box-shadow:0 34px 80px -18px rgba(0,0,0,.75),0 10px 26px rgba(0,0,0,.4),0 0 0 2px rgba(255,255,255,.08)}
.flwtx .fx-kt .ln{text-shadow:0 8px 40px rgba(0,0,0,.6),0 2px 8px rgba(0,0,0,.45)}
.flwlink{filter:drop-shadow(0 2px 4px rgba(0,0,0,.5))}
/* Montserrat for the main text, an italic serif for highlight words. The recreated UI uses the house type too, so it
   matches the lines beside it (uikit's own Inter and DM Serif Display do not). */
.ui,.ui *{font-family:"Montserrat",sans-serif}
.ui .clbrand,.ui .galh,.ui .qctot .v,.ui .serif{font-family:"Helvetica Neue", Helvetica, Arial, sans-serif !important;font-style:italic;font-weight:400}
.ui .clcode,.ui .clcode *,.ui .mono,.ui .mono *{font-family:"JetBrains Mono",monospace !important}
"""

# uikit's JS expects the helpers q, driver and bez; ytkit has the same ones under FX
SHIM_JS = ("const q = (s) => document.querySelector(s);\n"
           "const driver = (t0, t1, fn) => FX.driver(tl, t0, t1, fn);\n"
           "const bez = (a, b, c, d) => FX.bezier(a, b, c, d);\n")


class Words:
    """words.json + cuts.json from long-video-to-reels/scripts/reel_cut.py (the cut both youtube-hook-intro and flow samples use).
    fix: display spellings for anything shown on screen, e.g. {"adds": "ads", "2nd": "second"}."""
    def __init__(self, rd, fix=None):
        self.W = json.load(open(f"{rd}/words.json"))
        cj = json.load(open(f"{rd}/cuts.json"))
        self.D, self.cuts, self.soft = round(cj["total"], 3), [round(c, 3) for c in cj.get("cuts", [])], cj.get("soft", [])
        self.fix = {k.lower(): v for k, v in (fix or {}).items()}

    @staticmethod
    def _n(w): return re.sub(r"[^a-z0-9%$']", "", w.lower())

    def at(self, phrase, after=0.0, end=False):
        p = [self._n(x) for x in phrase.split()]
        kw = [self.fix.get(self._n(x["w"]), self._n(x["w"])).lower() for x in self.W]
        hits = [k for k in range(len(kw) - len(p) + 1) if kw[k:k + len(p)] == p and self.W[k]["s"] >= after]
        if not hits: raise SystemExit(f"phrase not found after {after:.2f}s: {phrase!r}")
        k = hits[0] + (len(p) - 1 if end else 0)
        return round(self.W[k]["e" if end else "s"], 3)

    def words(self, t0=0.0, t1=1e9):
        out = []
        for x in self.W:
            if not (t0 <= x["s"] < t1): continue
            w = x["w"].strip()
            core = re.sub(r"[^\w']", "", w).lower()
            if core in self.fix: w = w.replace(re.sub(r"[^\w']", "", w), self.fix[core])
            out.append((w, round(x["s"], 3)))
        return out


class _Host:
    """the bits of a reel builder that uikit.UI touches"""
    def __init__(self, c):
        self.c, self.css, self.head, self.js = c, [], [], []

    def logo_svg(self, name, size=84):
        for ext in ("svg", "png"):
            f = f"{LOGOS}/{name.lower()}.{ext}"
            if os.path.exists(f):
                rel = self.c.asset(f, "assets/logos")
                return f'<img src="{rel}" style="width:{size}px;height:{size}px;object-fit:contain">'
        raise SystemExit(f"no logo {name!r} in {LOGOS} (fetch it with long-video-to-reels/scripts/fetch_logo.py)")


class _Cam:
    """The speaker's camera: x (px) and scale keys on the footage (and the cutout), built into one AE.keys track."""
    def __init__(self):
        self.ev = []                     # (t, d, x, s, ease); d == 0 is a hard set

    def set(self, t, x=0.0, s=1.0): self.ev.append((round(t, 3), 0.0, x, s, None))
    def move(self, t, d, x=0.0, s=1.0, ease=E_STATE): self.ev.append((round(t, 3), d, x, s, ease))

    def tracks(self):
        xs, ss = [[0, 0.0]], [[0, 1.0]]
        cur_x, cur_s, busy = 0.0, 1.0, 0.0
        ev = sorted(self.ev, key=lambda e: e[0])
        if ev and ev[0][0] <= 5e-4 and ev[0][1] == 0:     # a hard set at 0 is the opening framing (no 1 ms jump)
            _, _, cur_x, cur_s, _ = ev.pop(0); xs, ss = [[0, cur_x]], [[0, cur_s]]
        for t, d, x, s, ease in ev:
            t = max(t, busy)             # never start a move before the last one landed
            if d == 0:
                xs += [[t, cur_x], [t + .001, x, "linear"]]; ss += [[t, cur_s], [t + .001, s, "linear"]]
                busy = t + .001
            else:
                xs += [[t, cur_x], [t + d, x, ease]]; ss += [[t, cur_s], [t + d, s, ease]]
                busy = t + d
            cur_x, cur_s = x, s
        return _mono(xs), _mono(ss), busy


def _mono(keys):
    """AE.keys wants strictly increasing times: a key at the same time as the last replaces it"""
    out = []
    for k in keys:
        k = [round(k[0], 4)] + list(k[1:])
        if out and k[0] <= out[-1][0] + 1e-4:
            if len(k) > 2: out[-1] = [out[-1][0]] + list(k[1:]) if len(out) > 1 else [out[-1][0], k[1]]
        else:
            out.append(k)
    return out


class Flow:
    def __init__(self, c, cuts=(), side="right", cam="#cam > *", face="51% 40%", captions=True, start=(0.0, 1.0)):
        """start: the speaker's framing (x px, scale) at t=0, for a long edit rendered in chunks (each chunk picks up the
        framing the last one ended on)."""
        self.c, self.side, self.cam_sel, self.face = c, side, cam, face
        self.cuts = [round(x, 3) for x in cuts]
        self.parts, self.links, self.states, self.looks, self.caps = [], [], [], [], []
        self.moves = []                  # (t0, t1) windows that hide a cut
        self.cam = _Cam()
        self.wide = {}                   # zoom rect -> its scene's rect (a split view reframes to the whole scene)
        self.start = tuple(start)
        self.full_frame = tuple(start)   # the speaker's framing in full: (x px, scale)
        self.auto_captions = captions
        self.host = _Host(c)
        self.ui = uikit.UI(self.host)
        self.k = 0
        # Inter and DM Serif Display for the recreated product UI
        if "family=Inter" not in c.fonts:
            c.fonts = c.fonts.replace("&display=block", "&family=Inter:wght@400;500;600;700;800&display=block")

    def js(self, s): self.host.js.append(s)

    # ----- the board -----
    def add(self, html, x, y, w=1200, h=900, cls="flws ui"):
        o, cl = len(re.findall(r"<div[\s>]", html)), html.count("</div>")
        if o != cl:   # one unclosed div nests every later scene inside this one (they land off camera)
            raise SystemExit(f"flow: scene {len(self.parts)} has {o} <div> but {cl} </div>")
        self.parts.append(f'<div class="{cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{html}</div>')
        self.ext = (max(getattr(self, "ext", (0, 0))[0], x + w + 400), max(getattr(self, "ext", (0, 0))[1], y + h + 400))

    def fx(self, name, t0, t1, box, **opts):
        """an fx effect (fx/README.md) as html for a board scene: box is scene-local px. Text fx get white type."""
        self.c.fx(name, t0, t1, box=box, **opts)
        return self.c.layers.pop()      # the effect's root div, embedded in the scene instead of the frame

    def link(self, p, q, t, dur=0.6, bend="h"):
        """an orange curve from p to q (board px), drawn at t. bend "h" leaves and lands horizontally, "v" vertically."""
        lid = f"fll{len(self.links)}"
        (x1, y1), (x2, y2) = p, q
        if bend == "h":
            m = (x2 - x1) * .5
            d = f"M{x1:.0f},{y1:.0f} C{x1 + m:.0f},{y1:.0f} {x2 - m:.0f},{y2:.0f} {x2:.0f},{y2:.0f}"
        else:
            m = (y2 - y1) * .5
            d = f"M{x1:.0f},{y1:.0f} C{x1:.0f},{y1 + m:.0f} {x2:.0f},{y2 - m:.0f} {x2:.0f},{y2:.0f}"
        self.links.append(f'<path class="flwlink" id="{lid}" d="{d}" pathLength="1"/>'
                          f'<circle class="flwdot" id="{lid}a" cx="{x1:.0f}" cy="{y1:.0f}" r="9"/>'
                          f'<circle class="flwdot" id="{lid}b" cx="{x2:.0f}" cy="{y2:.0f}" r="9"/>')
        self.js(f'tl.set("#{lid}", {{strokeDasharray: "0 1"}}, 0); tl.set(["#{lid}a", "#{lid}b"], {{scale: 0, transformOrigin: "50% 50%"}}, 0);'
                f'tl.fromTo("#{lid}a", {{scale: 0}}, {{scale: 1, duration: .2, ease: UIK.land, immediateRender: false}}, {t:.3f});'
                f'tl.fromTo("#{lid}", {{strokeDasharray: "0 1"}}, {{strokeDasharray: "1 0", duration: {dur:.3f}, ease: UIK.heavy, immediateRender: false}}, {t:.3f});'
                f'tl.fromTo("#{lid}b", {{scale: 0}}, {{scale: 1, duration: .25, ease: UIK.land, immediateRender: false}}, {t + dur - .08:.3f});')
        return lid

    # ----- the timeline -----
    def state(self, t, s):
        """switch to full | split | canvas starting at t (T seconds)"""
        assert s in ("full", "split", "canvas"), s
        self.states.append((round(max(0.0, t), 3), s))

    def cut(self, c, s):
        """switch state so jump cut c lands in the middle of the move"""
        self.state(c - T / 2, s)

    def look(self, t, rect, d=0.75):
        """fly the board camera so rect (x, y, w, h board px) fills the view, starting at t, arriving at t + d"""
        self.looks.append((round(t, 3), tuple(rect), d))

    def state_at(self, t):
        cur = "full"
        for tt, s in sorted(self.states):
            if tt <= t + 1e-6: cur = s
        return cur

    def push(self, t, s=1.08, d=1.2, x=0.0, ease=E_PUSH):
        """a slow push-in on the speaker in full (the sentence that is the point). x slides them sideways (fraction of the
        width, clamped to the push margin)."""
        xm = max(0.0, (s - 1) / 2 * W - 2)
        xp = max(-xm, min(xm, x * W))
        self.cam.move(t, d, xp, s, ease)
        self.full_frame = (xp, s)

    def through(self, c, s=None, x=0.0, d=0.5):
        """hide jump cut c inside a camera move on the speaker (full state): wide <-> close, centred on the cut, with motion blur"""
        if s is None: s = 1.0 if self.full_frame[1] > 1.04 else 1.09
        xm = max(0.0, (s - 1) / 2 * W - 2)
        xp = max(-xm, min(xm, x * W))
        self.cam.move(c - d / 2, d, xp, s, E_STATE)
        self.full_frame = (xp, s)
        self.moves.append((c - d / 2, c + d / 2))

    def hide(self, c, d=0.3):
        """mark jump cut c as hidden by something else (a full-frame card cut, a whole-frame change)"""
        self.moves.append((c - d / 2, c + d / 2))

    def captions(self, words, states=("canvas",), size=46, accent=(), maxc=40):
        """the words as blur lines under the board while it fills the frame. words: [(w, t)] (composition times)"""
        self.caps.append((list(words), states, size, list(accent), maxc))

    # ----- geometry -----
    def _panel_x(self, s):
        x = PANEL[s]
        return x if self.side == "right" else W - x - PW

    def _slide(self, s):
        v = {"full": 0, "split": -SLIDE, "canvas": 0}[s]          # canvas: the speaker is back in the middle, behind the focus pull
        return v if self.side == "right" else -v

    def _view(self, s):
        vx, vy, vw, vh = getattr(self, "view_canvas", None) or VIEW["canvas"] if s == "canvas" else VIEW["split"]
        if self.side == "left": vx = W - vx - vw
        off = VIEW_IN if self.side == "right" else 0
        return vx - self._panel_x("canvas" if s == "canvas" else "split") - off, vy, vw, vh   # view-local

    def _target(self, rect, s):
        vx, vy, vw, vh = self._view(s)
        x, y, w, h = rect
        k = min(vw / w, vh / h, SCALE_MAX)
        cx, cy = x + w / 2, y + h / 2
        return [round(vx + vw / 2 - k * cx, 1), round(vy + vh / 2 - k * cy, 1), round(k, 4)]

    # ----- build -----
    def _caption_lines(self, words, maxc):
        lines, cur = [], []
        for w, t in words:
            cur.append((w, t))
            txt = " ".join(x for x, _ in cur)
            if len(txt) >= maxc or re.search(r"[.?!]$", w) or (len(txt) > maxc * .6 and w.endswith(",")):
                lines.append(cur); cur = []
        if cur: lines.append(cur)
        return lines

    def build(self, check=True):
        c, st = self.c, sorted(self.states) or [(0.0, "full")]
        if st[0][0] > 0.01: st.insert(0, (0.0, "full"))
        D = c.D
        # 1) the speaker's camera follows the states: slide for split, off for canvas, back to the framing for full
        frame = (0.0, 1.0)
        for k, (t, s) in enumerate(st):
            if s == "full":
                x, sc = frame
            else:
                x, sc = self._slide(s), 1.0
            if k == 0: self.cam.set(0, *(self.start if s == "full" else (x, sc)))
            else:
                self.cam.move(t, T, x, sc, E_STATE)
                self.moves.append((t, t + T))
        cx, cs, _ = self.cam.tracks()
        sel = json.dumps([self.cam_sel] + (["#fgv"] if "fgv" in "".join(c.layers) else []))
        self.js(f'gsap.set({sel}, {{transformOrigin: "{self.face}"}});'
                f'AE.keys(tl, {sel}, {{ x: {json.dumps(cx)}, scale: {json.dumps(cs)} }}, {{ smear: {{ shutter: 120, max: 14, strength: .4 }} }});')
        # 2) the panel slides with the states
        pk, last = [], None
        for t, s in st:
            px = self._panel_x(s)
            if last is None: pk.append([0, px])
            else: pk += [[t, last], [t + T, px, E_STATE]]
            last = px
        self.js(f'AE.keys(tl, "#flw", {{ x: {json.dumps(_mono(pk))} }}, {{ smear: {{ shutter: 120, max: 16, strength: .4 }} }});')
        # 3) the board camera: user looks, plus a reframe at every split <-> canvas change (the view moves with the panel)
        looks = sorted(self.looks, key=lambda z: z[0])
        extra = []
        for t, s in st:
            if s == "full": continue
            prev = [lk for lk in looks if lk[0] <= t + 1e-6]
            if prev and not any(abs(lk[0] - t) < .35 for lk in looks):
                r = prev[-1][1]
                extra.append((t, self.wide.get(r, r) if s == "split" else r, T))
        looks = sorted(looks + extra, key=lambda z: z[0])
        keys = {"x": [], "y": [], "scale": []}
        prevT = None
        for t, rect, d in looks:
            s_arr = self.state_at(t + d)
            tgt = self._target(rect, "canvas" if s_arr == "canvas" else "split")
            if prevT is None:
                for kk, v in zip(("x", "y", "scale"), tgt): keys[kk].append([0, v])
            else:
                for kk, a, b in zip(("x", "y", "scale"), prevT, tgt):
                    keys[kk] += [[t, a], [t + d, b, E_FLY]]
            prevT = tgt
        if prevT is not None:
            keys = {kk: _mono(v) for kk, v in keys.items()}
            self.js(f'AE.keys(tl, "#flwc", {json.dumps(keys)}, {{ smear: {{ shutter: 120, max: 14, strength: .4 }} }});')
        # 3b) the focus pull: while a scene fills the frame, the video behind it blurs and dims (no
        #     panel behind the scenes: they float in the video with a drop shadow)
        fk, lastf = [], None
        for t, s_ in st:
            o = 1 if s_ == "canvas" else 0
            if lastf is None: fk.append([0, o])
            elif o != lastf: fk += [[t, lastf], [t + T, o, E_STATE]]
            lastf = o
        self.js(f'AE.keys(tl, "#flwfocus", {{ opacity: {json.dumps(_mono(fk))} }});')
        # 4) captions under the full board (blur lines: the words rise out of a blur)
        for words, states, size, accent, maxc in self.caps:
            wins = []
            for k, (t, s) in enumerate(st):
                if s not in states: continue
                t1 = st[k + 1][0] if k + 1 < len(st) else D
                wins.append((t + .15, t1 + T * .5))
            for a, b in wins:
                ws = [(w, t) for w, t in words if a - .05 <= t < b - .25]
                lines = self._caption_lines(ws, maxc)
                for j, ln in enumerate(lines):
                    l0 = max(a, ln[0][1] - .15)
                    l1 = min(b, lines[j + 1][0][1] - .15) if j + 1 < len(lines) else b
                    if l1 - l0 < .45: continue
                    c.fx("blur_line", l0, l1, box=CAP_BOX, z=40, words=[[w.strip(), round(t, 3)] for w, t in ln],
                         accent=accent, size=size, shade=False)
        # 5) every jump cut inside a move (or while the board covers the speaker); the speaker's share of the screen
        if check:
            covered = [(t + T, (st[k + 1][0] if k + 1 < len(st) else D)) for k, (t, s) in enumerate(st) if s == "canvas"]
            bad = [x for x in self.cuts if not any(a + .06 <= x <= b - .06 for a, b in self.moves + covered)]
            print("flow: every jump cut is inside a move" if not bad else f"flow: JUMP CUTS SHOWING at {[round(x, 2) for x in bad]}")
            vis = sum(((st[k + 1][0] if k + 1 < len(st) else D) - t) for k, (t, s) in enumerate(st) if s != "canvas")
            print(f"flow: speaker on screen {vis / D * 100:.0f}% ({len(self.parts)} board scenes)")
        # 6) the html: the focus layer, then the panel holding the floating board (no background: scenes float in the video)
        bw, bh = getattr(self, "ext", (3000, 2000))
        svg = f'<svg style="position:absolute;left:0;top:0;width:{bw}px;height:{bh}px;overflow:visible">{"".join(self.links)}</svg>'
        # the view clips the board (a scene to the left must never slide over the speaker as the panel leaves) with a soft edge
        g = "90deg" if self.side == "right" else "270deg"
        mask = f"mask-image:linear-gradient({g},rgba(0,0,0,0),#000 150px);-webkit-mask-image:linear-gradient({g},rgba(0,0,0,0),#000 150px)"
        side_css = (f"left:{VIEW_IN}px;right:0;" if self.side == "right" else f"left:0;right:{VIEW_IN}px;") + mask
        c.html('<div id="flwfocus"></div>')
        c.html(f'<div id="flw" style="left:0;width:{PW}px;transform:translateX({self._panel_x(st[0][1])}px)">'
               f'<div id="flwview" style="{side_css}"><div id="flwc" style="width:{bw}px;height:{bh}px">{svg}{"".join(self.parts)}</div></div></div>')
        css = re.sub(r"""["']?DM Serif Display["']?""", '"Helvetica Neue", Helvetica, Arial, sans-serif', "".join(self.host.css))     # one serif, already loaded
        c.css(css + FLOW16_CSS)
        c.js(SHIM_JS + "\n".join(self.host.js))


class Board:
    """Scenes along a snake on the Flow board (4 per row, 2600 x 1700 px apart, so a neighbour never shows: the board has no
    background and nothing clips it). place() adds the next scene, draws an
    orange curve from the last scene's content to this one and flies the camera to it, so consecutive scenes read as one
    path. Scene html uses scene-local px in a 1200 x 900 box; rect is the part to frame (the content box)."""
    SW, SH = 1200, 900
    CONTENT = (100, 80, 1000, 740)

    def __init__(self, fl, cols=4, dx=2600, dy=1700):
        self.fl, self.cols, self.dx, self.dy = fl, cols, dx, dy
        self.n = 0
        self.rects = []                  # each scene's framing rect (board px)

    def pos(self, i):
        row, col = divmod(i, self.cols)
        col = col if row % 2 == 0 else self.cols - 1 - col
        return 200 + col * self.dx, 200 + row * self.dy

    def rect(self, i, x, y, w, h):
        X, Y = self.pos(i)
        return (X + x, Y + y, w, h)

    def link(self, i, j, t, dur=0.6):
        (x1, y1, w1, h1), (x2, y2, w2, h2) = self.rects[i], self.rects[j]
        (X1, Y1), (X2, Y2) = self.pos(i), self.pos(j)
        if abs(Y1 - Y2) < 1:
            if X2 > X1: p, q = (x1 + w1 + 14, y1 + h1 / 2), (x2 - 14, y2 + h2 / 2)
            else: p, q = (x1 - 14, y1 + h1 / 2), (x2 + w2 + 14, y2 + h2 / 2)
            return self.fl.link(p, q, t, dur, "h")
        return self.fl.link((x1 + w1 / 2, y1 + h1 + 14), (x2 + w2 / 2, y2 - 14), t, dur, "v")

    def place(self, html, rect, t0, d=0.75, line=True):
        """the next scene; the camera leaves at t0 - 0.3 and lands at t0 + 0.45 (the line draws from t0 - 0.45)"""
        i = self.n
        self.n += 1
        self.fl.add(html, *self.pos(i))
        self.rects.append(self.rect(i, *rect))
        if i and line: self.link(i - 1, i, max(0.0, t0 - 0.45))
        self.fl.look(max(0.0, t0 - 0.3) if t0 > 0.05 else 0, self.rects[i], d if t0 > 0.05 else 0.1)
        return i

    def scene(self, t0, html, rect=None, **kw):
        return self.place(html, rect or self.CONTENT, t0, **kw)

    def card(self, t0, inner, w=960, h=600, dark=False, **kw):
        """a rounded card centred in the scene (a stat, a list, a receipt crop, a custom figure)"""
        x, y = (self.SW - w) // 2, (self.SH - h) // 2
        html = (f'<div class="flwcard{" dk" if dark else ""}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
                f'<div class="ui" style="position:absolute;inset:0">{inner}</div></div>')
        return self.place(html, (x - 20, y - 20, w + 40, h + 40), t0, **kw)

    def image(self, t0, src, w=1000, h=620, pos="50% 0%", **kw):
        """a capture (news headline, a page, your own screen) in a card. src: a local path"""
        rel = self.fl.c.asset(src)
        return self.card(t0, f'<img src="{rel}" style="width:100%;height:100%;object-fit:cover;object-position:{pos}">', w, h, **kw)

    def text(self, t0, words, t1=None, accent=(), size=72, w=1000, h=420, align="center", **kw):
        """a spoken line on the board itself, white, words rising out of a blur on their spoken times (kept on the board
        after the camera leaves, so a return still shows it). words: [(w, t)]"""
        t1 = t1 or self.fl.c.D
        x, y = (self.SW - w) // 2, (self.SH - h) // 2
        fxh = self.fl.fx("blur_line", max(0.0, t0 - .1), t1, box=(x, y, w, h), words=[[a.strip(), b] for a, b in words],
                         accent=list(accent), size=size, align=align, shade=True)
        return self.place(f'<div class="flwtx" style="inset:0">{fxh}</div>', (x - 40, y - 40, w + 80, h + 80), t0, **kw)

    def fxscene(self, t0, name, t1=None, w=1000, h=640, rect=None, **opts):
        """any fx effect (fx/README.md) as a board scene, e.g. stat_line, versus, check_list, kinetic_type"""
        t1 = t1 or self.fl.c.D
        x, y = (self.SW - w) // 2, (self.SH - h) // 2
        fxh = self.fl.fx(name, max(0.0, t0 - .1), t1, box=(x, y, w, h), **opts)
        return self.place(f'<div class="flwtx" style="inset:0">{fxh}</div>', rect or (x - 30, y - 30, w + 60, h + 60), t0)

    def zoom(self, t, i, rect, d=0.55):
        """push the camera in on part of scene i (scene-local px), e.g. a menu, a field, a number"""
        r = self.rect(i, *rect)
        self.fl.wide[r] = self.rects[i]
        self.fl.look(t, r, d)

    def back(self, t, i, rect=None, d=0.75):
        """fly back to an earlier scene (the thread): it still holds the state it was left in"""
        self.fl.look(t, self.rect(i, *rect) if rect else self.rects[i], d)
