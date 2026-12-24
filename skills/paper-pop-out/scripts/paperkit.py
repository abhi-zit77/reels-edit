"""paperkit: the paper pop-out reel style on the long-video-to-reels engine. The speaker sits in a band on warm
paper with their head breaking out over its top edge, full-screen b-roll cards slide through, and captions come in three
voices (black grotesk on the paper, two-tier serif + grotesk on the full shot, italic serif caps over footage).

    import sys, os; sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "paper-pop-out/scripts"))
    from paperkit import PaperReel
    r = PaperReel(RD, P, keywords=["bread", "morning", "orders"])
    at = r.at
    r.layout(0, "split"); r.layout(at("and by noon"), "full")
    r.serif(0, at("and by noon"))                                    # hook: the words in italic serif caps at the seam
    r.card("shots/inbox.png", 0, at("and by noon"))                  # a rounded card on the paper, above the head
    r.lockup(t0, t1, logo="google", count=(1, 5, "TOOLS"), grid=["google", "zoom", ...], grid_at=[...])
    r.chapter(t0, t1, "FIRST", logo="zoom", name="Zoom")             # cream card: FIRST + the real app tile
    r.broll("screens/zoom.png", t0, t1)                              # full screen: card up top, blurred blow-up behind
    r.build()

Canvas 1080x1920. Layouts are the engine's: "full" (the speaker fills the frame) and "split" (the speaker in a
full-width band from y 1092 down, rounded top corners, the paper above). The full-screen cards (lockup, chapter, broll)
cover the speaker while the voice carries on. The head pop needs fg_*.webm cut-outs (Apple Vision, from base.mp4);
build() makes them with reels-shared/tools/cutout.py, about a minute plus the encode.
The accent colour comes from the brand file (long-video-to-reels/reference/brand.md), orange by default.
"""
import json, os, re, shutil, subprocess, sys

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "long-video-to-reels/scripts"))
from reelkit import Reel, _esc, _norm  # noqa: E402
from reel_paths import FFMPEG, FFPROBE, PY, SHARED  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.expanduser("~/.cache/paper-pop-out")
CUTOUT = f"{SHARED}/tools/cutout.py"
# numpy, cv2 and Pillow live in the repo's Python (PY). Anything that needs them runs there.

PAPER, CREAM, INK, OR, OR2 = "#F2F1ED", "#E3DBCB", "#111111", "__ACC__", "__ACC2__"      # accents are brand tokens, filled in by build()
BAND = (0, 1092, 1080, 900, 64)            # the speaker in split: full width, rounded top corners, the bottom runs off frame
CARD = (108, 298, 864, 486, 34)            # the 16:9 card on the paper and in b-roll (x, y, w, h, radius)
CUT = 0.034                                # a "morph" one frame long: a true hard cut (morph=0)
MORPH = 0.5                                # full <-> split: a camera move (shorter than about 0.4 s reads as a snap)

# The motion layer. It runs through motion-toolkit (window.AE, which reelkit inlines): its curves, duration from distance,
# opacity that snaps on in a few frames, no blur-ins, exits quicker than entrances. It replaces the engine's entrance
# helpers and the caption animation for this style; the engine's figures pick it up through these helpers and _motionize().
MOTION_JS = r"""
(() => {
  const land = AE.ease("kit.land"), leave = AE.ease("kit.leave");
  const snapOn = (el, t, room = .07) => tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: Math.max(.03, Math.min(.07, room)), ease: "none" }, t);
  // travel in on kit.land, duration from distance; opacity snaps on in ~4 frames (no blur, no preset ease)
  inUp = function (el, t, o = {}) {
    const dx = o.x ?? 0, dy = o.y ?? 70, d = o.d ?? AE.dur(Math.hypot(dx, dy) + 60);
    snapOn(el, t);
    tl.fromTo(el, { x: dx, y: dy, scale: o.s ?? .97 }, { x: 0, y: 0, scale: 1, duration: d, ease: land, immediateRender: false }, t);
  };
  // exits: quicker than the entrance and accelerating out, opacity cut at the end
  outUp = function (el, t, d = .3) {
    const m = AE.dur(60, .65);
    tl.to(el, { y: -60, duration: m, ease: leave }, t);
    tl.to(el, { opacity: 0, duration: .05, ease: "none" }, t + m - .05);
  };
  pop = function (el, t, s = .6) {
    const sp = AE.spring({ response: .42, damping: .8 });
    snapOn(el, t);
    tl.fromTo(el, { scale: Math.max(s, .78) }, { scale: 1, duration: sp.duration, ease: sp.ease, immediateRender: false }, t);
  };
  enter = function (el, t, k) {
    if (k === "left") return inUp(el, t, { x: -150, y: 0 });
    if (k === "right") return inUp(el, t, { x: 150, y: 0 });
    if (k === "drop") return inUp(el, t, { y: -110 });
    if (k === "pop") return pop(el, t, .82);
    return inUp(el, t, { y: 100 });
  };
  // captions: each word cuts on at its onset (never ahead) with a small settle; the two-tier keyword lands with a
  // little more weight. No blur in, no blur out: the line cuts off.
  capIn = function (id, t0, t1, ws, k) {
    if (t0 > 0.001) tl.set(id, { opacity: 0 }, 0);
    tl.set(id, { opacity: 1 }, t0); tl.set(id, { opacity: 0 }, t1);
    ws.forEach((s, j) => {
      const w = id.replace("#cap", "#w") + "_" + j, a = Math.max(t0, s), room = Math.max(.05, t1 - a - .02);
      const el = q(w), key = !!(el && el.classList.contains("ck2")), two = !!(el && el.closest(".pz-two"));
      snapOn(w, a, room);
      tl.fromTo(w, { y: key && two ? 0 : 10, scale: key ? (two ? 1.14 : 1.06) : 1.03 },
        { y: 0, scale: 1, duration: Math.min(key ? .46 : .3, room), ease: land, immediateRender: false }, a);
    });
  };
})();
"""


REACT = [0, 4, 9, 15, 22, 30]


def react(i, scale=1.0):
    """uneven reaction offsets (frames at 60 fps) in seconds: a lead and followers that answer it quickly,
    then less so. Use for any row of things arriving together, never an even stagger."""
    f = REACT[i] if i < len(REACT) else REACT[-1] + 8 * (i - len(REACT) + 1)
    return round(f * scale / 60, 3)


def _motionize(js):
    """the engine figures' own tweens, moved onto the motion-toolkit rules: no blur-ins, kit curves instead of presets"""
    js = re.sub(r'filter: "blur\([\d.]+px\)",\s*', "", js)
    js = re.sub(r',\s*filter: "blur\([\d.]+px\)"', "", js)
    js = re.sub(r'ease: "(power[1-4]|expo|circ|sine)\.out"', 'ease: AE.ease("kit.land")', js)
    js = re.sub(r'ease: "back\.out\([\d.]*\)"', 'ease: AE.ease("kit.land")', js)
    js = re.sub(r'ease: "(power[1-4]|expo|circ|sine)\.in"', 'ease: AE.ease("kit.leave")', js)
    js = re.sub(r'ease: "(power[1-4]|expo|circ|sine)\.inOut"', 'ease: AE.ease("kit.heavy")', js)
    return js
POP = 330                                  # how far above the band the head may break out
CAP_SEAM, CAP_FULL, CAP_BROLL, CAP_LOCK = 878, 1380, 1190, 1330
PASTEL = ["#DCD8F3", "#E8DAEF", "#D3E9DF", "#F2E1D3", "#D9E3EF", "#F2D9D6"]
FONTS = ('<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700;800'
         '&family=DM+Serif+Display:ital@0;1&display=block" rel="stylesheet">')
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")

CSS = f"""
/* ===== paper-pop-out ===== */
#pzpaper{{position:absolute;inset:0;background:{PAPER} url(assets/pz/paper.png) center/cover no-repeat}}
#frost,#slotbg,#capline,#camrim{{display:none}}
/* engine figures on the paper: near-solid dark cards not grey see-through glass */
.lg,.lg.dk{{--tint:.88;-webkit-backdrop-filter:none;backdrop-filter:none;box-shadow:0 30px 60px -26px rgba(30,26,20,.5),0 2px 8px rgba(30,26,20,.12)}}
#cam{{box-shadow:none}}
/* HyperFrames paints each video frame as an <img class="__render_frame__"> sized in px from the video when it's injected;
   on a layout morph that size could lag a frame behind (the full shot came out at the band's size in a corner).
   The frames always fill their camera box, exactly like the <video> they stand in for. */
#camv img.__render_frame__,#pzpopv img.__render_frame__{{left:0!important;top:0!important;width:100%!important;height:100%!important;object-fit:fill!important}}
#pzpop{{position:absolute;overflow:hidden;z-index:4;pointer-events:none;display:none}}
#pzpopv{{position:absolute}} #pzpopv video{{position:absolute;inset:0;width:100%;height:100%;display:block;object-fit:fill}}
#pzpopv .pzpc{{position:absolute;overflow:hidden}}
/* captions: grotesk on the speaker, black on the paper, two-tier on the full shot, italic serif caps over footage */
.cap{{font-family:"Inter Tight",sans-serif;font-weight:700;font-size:68px;letter-spacing:-.035em;line-height:1.02}}
.cap .ck2{{font-family:"Inter Tight",sans-serif;font-style:normal;font-weight:800;font-size:1em;line-height:inherit;color:inherit;letter-spacing:-.035em}}
.cap.pz-ink{{color:{INK};text-shadow:none}}
.cap.pz-two{{line-height:1}}
.cap.pz-two .cw{{font-family:"DM Serif Display",serif;font-style:italic;font-weight:400;font-size:56px;letter-spacing:-.01em}}
.cap.pz-two .cw.ck2{{display:block;width:fit-content;margin:2px auto 0;font-family:"Inter Tight",sans-serif;font-style:normal;
  font-weight:800;font-size:100px;letter-spacing:-.045em;line-height:.98}}
.cap.pz-serif{{font-family:"DM Serif Display",serif;font-style:italic;font-weight:400;font-size:96px;text-transform:uppercase;
  letter-spacing:-.03em;line-height:.96;text-shadow:0 4px 34px rgba(0,0,0,.42),0 1px 3px rgba(0,0,0,.3)}}
.cap.pz-serif .ck2{{font-family:inherit;font-style:inherit;font-weight:inherit;letter-spacing:inherit;color:{OR2}}}
.cap.pz-serif.pz-dark .ck2{{color:{OR}}}
.cap.pz-dark{{color:{INK};text-shadow:none}}
/* the card: on the paper in split, and up top in b-roll */
.pzcard{{position:absolute;overflow:hidden;background:#fff;opacity:0;z-index:6;
  box-shadow:0 34px 70px -28px rgba(30,26,20,.42),0 2px 8px rgba(30,26,20,.10)}}
.pzcard.dk{{background:#0E0E10}} .pzcard.pnl{{z-index:3}}
.pzm{{position:absolute;inset:0;width:100%;height:100%;display:block;transform-origin:50% 50%}}
.pzol{{position:absolute;inset:-9px;width:calc(100% + 18px);height:calc(100% + 18px);overflow:visible;pointer-events:none;z-index:7}}
.pzol rect{{fill:none;stroke:{OR2};stroke-width:7;stroke-linecap:round}}
/* full-screen cards */
.pzfs{{position:absolute;inset:0;overflow:hidden;opacity:0;z-index:25}}
.pzbg{{position:absolute;inset:-90px;filter:blur(46px) saturate(1.15) brightness(.78)}}
.pzbg .pzm{{object-fit:cover}}
.pzshade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.10),rgba(0,0,0,0) 35%,rgba(0,0,0,.22))}}
.pzfs.dkst{{background:#050505}}
.pzfs.lt{{background:#F6F6F4}} .pzfs.lt .pzcard{{box-shadow:0 26px 60px -30px rgba(30,26,20,.35),0 0 0 1.5px #E6E4DF}}
/* chapter card */
.pzchap{{background:{CREAM}}}
.pzord{{position:absolute;left:0;right:0;top:372px;text-align:center;font-family:"DM Serif Display",serif;font-style:italic;font-size:210px;
  line-height:1;letter-spacing:-.035em;text-transform:uppercase;background:linear-gradient(180deg,{OR} 10%,__ACCL__ 92%);
  -webkit-background-clip:text;background-clip:text;color:transparent;padding:0 40px}}
.pztile{{position:absolute;left:50%;top:930px;width:560px;height:560px;margin:-280px 0 0 -280px;border-radius:118px;background:#fff;
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:26px;
  box-shadow:0 40px 80px -36px rgba(60,40,20,.45),0 3px 10px rgba(60,40,20,.12)}}
.pztile .pzname{{font-family:"Inter Tight",sans-serif;font-weight:700;font-size:64px;letter-spacing:-.035em;color:{INK}}}
/* lockup (the listicle hook card) */
.pzlock{{background:#FFFFFF}}
.pzlogo{{position:absolute;left:0;right:0;top:220px;display:flex;justify-content:center}}
.pzcount{{position:absolute;left:0;right:0;top:572px;text-align:center;font-family:"JetBrains Mono",monospace;font-weight:700;font-size:46px;
  letter-spacing:.06em;color:{INK}}}
.pzcount.big{{top:430px;font-size:40px;letter-spacing:.08em;color:#55555C}}
.pzbig{{font-family:"DM Serif Display",serif;font-style:italic;font-weight:400;font-size:330px;line-height:1;letter-spacing:-.04em;
  color:{INK};margin-bottom:18px;font-variant-numeric:tabular-nums}}
.pzgrid{{position:absolute;left:90px;right:90px;top:690px;display:flex;flex-wrap:wrap;justify-content:center;gap:22px}}
.pzg{{width:150px;height:150px;border-radius:32px;display:flex;align-items:center;justify-content:center;opacity:0;
  font-family:"Inter Tight",sans-serif;font-weight:700;font-size:56px;color:#22222A;box-shadow:0 14px 26px -16px rgba(30,30,60,.4)}}
.pzg.lg{{background:#fff;box-shadow:0 16px 30px -16px rgba(30,30,60,.45),0 0 0 1.5px #ECEBF0}}
"""


class PaperReel(Reel):
    def __init__(self, reel_dir, project_dir, pop=True, paper="leaf", morph=MORPH, **kw):
        """pop: the head breaks out over the top of the band in split (build() cuts the speaker out of base.mp4).
        paper: "leaf" (warm paper with grain and a soft palm shadow) or "plain".
        morph: seconds for full <-> split, a fast camera move (0 = a hard cut)."""
        kw.setdefault("face_y_band", 0.20)       # the face sits near the band's top so the head can rise past it
        kw.setdefault("band_zoom", 2.30)         # a close-up (a 4K source shows at ~2070 px tall, no upscale; use ~1.8 for 1080p)
        super().__init__(reel_dir, project_dir, **kw)
        self.brand = {**self.brand, "captions": {**self.brand.get("captions", {}), "style": "soft"}}     # captions are this style's own
        self.band = list(BAND)
        self.morph = morph if morph > 0 else CUT
        self.cap_y = {"full": CAP_FULL, "split": CAP_SEAM}
        cx, cy = CARD[0] + CARD[2] / 2, CARD[1] + CARD[3] / 2
        self.zones = {"slot": (cx, cy), "card": (cx, cy), "top": (540, 300), "low": (540, 1450)}
        self.cap_rule.update(words=2, chars=13)
        self.css.append(CSS)
        self.head.append(FONTS)
        # the paper is its own layer under the camera, like the engine's #slotbg. On #root's background it broke
        # HyperFrames' video layering: the full shot painted at the band's size in a corner.
        self.under.append('<div id="pzpaper"></div>')
        self.pop, self.paper = pop and not os.environ.get("PAPER_NOPOP"), paper     # PAPER_NOPOP=1: quick build, no matte
        self.pop_h = POP          # how far above the band the cut-out may reach (demo-board-shorts's breakout sets its own)
        self.pop_crop = None      # (x, y, w, h) in base.mp4 px: cut out only that part (just the head), much faster
        self.pop_kind = "person"  # cutout.py --kind: "lift" = Vision's subject mask, crisp hair and hat edges (needs pop_crop)
        self.pop_skip = []        # (t0, t1) where the band is off screen (demo-board-shorts canvas): no cut-out needed there
        self.styles = []          # (t0, t1, css classes, y): explicit caption looks (serif, b-roll, lockup)
        self.fs = []              # (t0, t1) of full-screen cards: the speaker is covered, so no head pop is cut out there
        self.shots = []           # extra shot starts (a new card on the paper) for the pacing report
        self._cards = []          # (id, t0, t1, sfx): card motion is decided at build, once every cut is known
        # full-screen cards sit outside #fx: the engine's shake puts a transform on #fx, which makes it its own
        # stacking context, so the head pop (after #fx) would draw over b-roll cards inside it
        self.fs_html = []
        self.fs_cards = []        # (t0, t1, id): build() wires their transitions (whip in/out, push between)
        self.k = 0

    # ---------- helpers ----------
    def _nid(self, kind):
        self.k += 1
        return f"pz{kind}{self.k}"

    def _asset(self, src):
        """copy a media file into the project (assets/pz/) and return its relative path"""
        if not os.path.isabs(src):
            for base in (self.P, os.path.dirname(os.path.dirname(self.RD)), self.RD):
                if os.path.exists(os.path.join(base, src)):
                    src = os.path.join(base, src); break
        if not os.path.exists(src): raise SystemExit(f"no such media: {src}")
        name = re.sub(r"[^A-Za-z0-9._-]", "-", os.path.basename(src))
        out = f"assets/pz/{name}"
        dst = f"{self.P}/{out}"
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src): shutil.copyfile(src, dst)
        return out

    def _media(self, src, t0, t1, fit="cover", pos="50% 50%", media_start=0.0, track=None):
        rel = self._asset(src)
        st = f"object-fit:{fit};object-position:{pos}"
        if rel.lower().endswith(VIDEO_EXT):
            self.k += 1
            tr = track if track is not None else 60 + self.k
            return (f'<video class="pzm" id="pzm{self.k}" src="{rel}" muted playsinline data-start="{max(0, t0):.3f}" '
                    f'data-duration="{max(0.1, (t1 if t1 is not None else self.D) - max(0, t0)):.3f}" '
                    f'data-media-start="{media_start:.3f}" data-track-index="{tr}" style="{st}"></video>')
        return f'<img class="pzm" src="{rel}" style="{st}">'

    def _outline(self, cid, t, dur=0.9):
        """a rounded accent outline that draws itself around a card"""
        r = CARD[4] + 9
        self.js.append(f'(() => {{ const e = q("#{cid}_ol rect"); gsap.set(e, {{strokeDasharray: "1 1", strokeDashoffset: 1}}); '
                       f'tl.to(e, {{strokeDashoffset: 0, duration: {dur}, ease: AE.ease("kit.heavy")}}, {t:.3f}); }})();')
        return (f'<svg class="pzol" id="{cid}_ol" viewBox="0 0 {CARD[2] + 18} {CARD[3] + 18}" preserveAspectRatio="none">'
                f'<rect x="3.5" y="3.5" width="{CARD[2] + 11}" height="{CARD[3] + 11}" rx="{r}" pathLength="1"/></svg>')

    def _fs_in(self, fid, t0, t1, sfx=None):
        """a full-screen card. build() wires its transitions: it slides in over the speaker's shot (with motion blur)
        or pushes in with the card before it as one strip, and slides off to reveal the shot again"""
        self.fs.append((t0, t1))
        self.fs_cards.append((t0, t1, fid))
        if sfx and t0 > 0.05: self.sfx(t0, *sfx)
        self.snaps.append(round(min(t1 - 0.05, max(0.0, t0) + 0.6), 2))

    def _fs_motion(self):
        """transitions between the speaker's shot and the full-screen cards: smooth slides with motion blur.
        shot -> card: the card slides in from the right; card -> card: both travel as one strip; card -> shot: the card
        slides off to the left. Content always travels left, like flipping forward. A whip that covers ~1000 px in one
        frame over a still shot reads as a glitch, so each slide spreads its travel over 14-17 frames on an even S-curve
        (peak ~130 px a frame) with a velocity smear."""
        W = 1080
        e_in, e_push, e_out = [.42, 0, .2, 1], [.62, 0, .32, 1], [.55, 0, .75, .6]
        SM = '{ shutter: 180, max: 34, strength: .6 }'
        cards = sorted(self.fs_cards)
        for i, (t0, t1, fid) in enumerate(cards):
            prev = cards[i - 1] if i and abs(cards[i - 1][1] - t0) < 0.12 else None
            nxt = cards[i + 1] if i + 1 < len(cards) and abs(cards[i + 1][0] - t1) < 0.12 else None
            sel = f"#{fid}"
            k, show, hide = [], None, None
            if t0 <= 0.02:
                show = 0.0
            elif prev:                                    # pushed in with the card before it
                d = min(0.56, (t1 - t0) * 0.6, (prev[1] - prev[0]) * 0.6)
                k += [[t0 - d / 2, W], [t0 + d / 2, 0, e_push]]; show = t0 - d / 2
            else:                                         # slides in over the speaker's shot
                d = min(0.5, (t1 - t0) * 0.5)
                k += [[t0 - d * 0.45, W], [t0 + d * 0.55, 0, e_in]]; show = t0 - d * 0.45
            if t1 < self.D - 0.05:
                if nxt:                                   # pushed out by the next card
                    d = min(0.56, (t1 - t0) * 0.6, (nxt[1] - nxt[0]) * 0.6)
                    k += [[t1 - d / 2, 0], [t1 + d / 2, -W, e_push]]; hide = t1 + d / 2 + 0.02
                else:                                     # slides off, revealing the shot
                    d = min(0.46, (t1 - t0) * 0.45)
                    k += [[t1 - d * 0.5, 0], [t1 + d * 0.5, -W, e_out]]; hide = t1 + d * 0.5 + 0.02
            if show is not None:
                self.js.append(f'tl.set("{sel}", {{autoAlpha: 0}}, 0); tl.set("{sel}", {{autoAlpha: 1}}, {max(0.0, show):.3f});' if show > 0
                               else f'tl.set("{sel}", {{autoAlpha: 1}}, 0);')
            if hide is not None:
                self.js.append(f'tl.set("{sel}", {{autoAlpha: 0}}, {hide:.3f});')
            if k:
                self.js.append(f'AE.keys(tl, "{sel}", {{ x: {json.dumps(k)} }}, {{ smear: {SM} }});')
            # the card inside lags its frame a little and settles last (follow-through)
            self.js.append(f'if (q("{sel} .pzcard")) AE.drag(tl, "{sel} .pzcard", "x", 70, {max(0.0, t0):.3f}, 0.3);')

    def cap_style(self, t0, t1, cls, y=None):
        """give the captions in [t0, t1) a look (css classes) and optionally a centre line y"""
        self.styles.append((round(t0, 3), round(t1, 3), cls, y))

    # ================= components =================
    def serif(self, t0, t1, dark=None, y=None):
        """the spoken words in italic serif caps for a stretch: the hook title at the seam (black on the paper) or over
        footage (white). The words still land one by one on the voice, as captions."""
        if dark is None: dark = self.layout_at(t0 + 0.01) == "split"
        self.cap_style(t0, t1, "pz-serif" + (" pz-dark" if dark else ""), y)

    def card(self, src=None, t0=0.0, t1=None, inner=None, dark=False, fit="cover", pos="50% 0%", push=1.05,
             outline=None, media_start=0.0, sfx=True):
        """a rounded 16:9 card on the paper in split (a screenshot, capture, still or clip), above the head.
        inner= html instead of media (a figure). push: a slow push-in over its time. outline=t draws the accent trace."""
        t1 = t1 if t1 is not None else self._next_layout(t0)
        x, y, w, h, rad = CARD
        cid = self._nid("c")
        body = inner if inner is not None else self._media(src, t0, t1, fit, pos, media_start)
        ol = self._outline(cid, outline) if outline is not None else ""
        self.html.append(f'<div class="pzcard{" dk" if dark else ""}" id="{cid}" style="left:{x}px;top:{y}px;width:{w}px;'
                         f'height:{h}px;border-radius:{rad}px;overflow:visible"><div style="position:absolute;inset:0;'
                         f'border-radius:{rad}px;overflow:hidden">{body}</div>{ol}</div>')
        self._cards.append((cid, t0, t1, sfx))
        if push and inner is None:
            self.js.append(f'tl.fromTo("#{cid} .pzm", {{scale: 1}}, {{scale: {push}, duration: {max(0.1, t1 - t0):.3f}, ease: AE.ease("kit.drift"), immediateRender: false}}, {max(0, t0):.3f});')
        self.snaps.append(round(t0 + 0.7, 2))
        self.shots.append(round(max(0.0, t0), 3))
        return cid

    def _card_motion(self, cid, t0, t1, sfx):
        """called by build(), once every cut is known. A card travels up into place on kit.land (duration from
        distance, opacity snapping on in ~4 frames), riding in with the camera move when its shot starts. It leaves
        quicker, accelerating up; under a card that slides in over it, it simply stays until it's covered."""
        a = max(0.0, t0)
        if a <= 0.02:
            self.js.append(f'tl.set("#{cid}", {{opacity: 1}}, 0);')
        else:
            a = self._settled(a)                                    # after the band has moved
            self.js.append(f'inUp("#{cid}", {a:.3f}, {{ y: 150, s: .965 }});')
            if sfx and not self._at_cut(t0): self.sfx(t0, "pop", -34)
        if t1 < self.D - 0.05:
            if any(abs(x0 - t1) < 0.12 for x0, _ in self.fs):          # a full-screen card slides in over it
                self.js.append(f'tl.set("#{cid}", {{opacity: 0}}, {t1 + 0.4:.3f});')
            else:
                self.js.append(f'outUp("#{cid}", {self._leaving(t1) if self._leaving(t1) != t1 else t1 - 0.22:.3f});')

    def _settled(self, t):
        """a piece that arrives with a camera move waits until the band has mostly moved. Otherwise it sits on the
        face for a few frames before the band gets out of the way"""
        for tt, _ in self.lay:
            if tt > 0 and -0.15 <= t - tt < self.morph: return round(tt + self.morph * 0.7, 3)
        return t

    def _leaving(self, t):
        """a piece whose shot ends in a camera move is gone before the move starts"""
        if t is not None and any(abs(tt - t) < 0.15 for tt, _ in self.lay if tt > 0): return round(t - 0.22, 3)
        return t

    def _enter(self, cid, t, kind=None):          # engine figures (rows, checklist, logos...)
        super()._enter(cid, self._settled(t), kind)

    def _exit(self, cid, t):
        super()._exit(cid, self._leaving(t))

    def _at_cut(self, t):
        """a layout change or a full-screen card edge within 0.12 s of t"""
        return (any(abs(tt - t) < 0.12 for tt, _ in self.lay if tt > 0)
                or any(abs(x - t) < 0.12 for a, b in self.fs for x in (a, b)))

    def panel(self, t0, t1=None, dark=True, sfx=False):
        """an empty card on the paper for an engine figure to sit in (counter, notifs, rows, hub...). Place the figure
        with zone="card" and keep it inside 820 x 450 (pass w=/scale=)."""
        bg = ('<div class="pzm" style="background:radial-gradient(120% 90% at 30% 0%,#2A2A30,#0E0E10 70%)"></div>' if dark
              else '<div class="pzm" style="background:#fff"></div>')
        cid = self.card(None, t0, t1, inner=bg, dark=dark, sfx=sfx)
        self.html[-1] = self.html[-1].replace('class="pzcard', 'class="pzcard pnl', 1)      # under the figure (z 5)
        return cid

    def broll(self, src, t0, t1, stage="auto", outline=True, fit="cover", pos="50% 50%", media_start=0.0, y=None,
              push=1.06, sfx=True):
        """full screen b-roll: the clip or capture in the card up top, the words in italic serif caps under it. The
        speaker is off screen, the voice carries on. stage: "blur" (a blurred blow-up of the same thing fills the frame, white
        caps), "light" (a white UI on a plain light page, black caps) or "dark" (black, for code editors and
        dark apps, white caps)."""
        if stage == "auto": stage = self._auto_stage(src)
        light = stage == "light"
        bid = self._nid("b")
        x, yy, w, h, rad = CARD
        bg = (f'<div class="pzbg">{self._media(src, t0, t1, "cover", pos, media_start)}</div><div class="pzshade"></div>'
              if stage == "blur" else "")
        card = (f'<div class="pzcard" id="{bid}_c" style="left:{x}px;top:{yy}px;width:{w}px;height:{h}px;border-radius:{rad}px;'
                f'opacity:1;overflow:visible"><div style="position:absolute;inset:0;border-radius:{rad}px;overflow:hidden">'
                f'{self._media(src, t0, t1, fit, pos, media_start)}</div>{self._outline(bid, t0 + 0.4) if outline else ""}</div>')
        self.fs_html.append(f'<div class="pzfs{" lt" if light else ""}{" dkst" if stage == "dark" else ""}" id="{bid}">{bg}{card}</div>')
        if push:
            self.js.append(f'tl.fromTo("#{bid}_c .pzm", {{scale: 1}}, {{scale: {push}, duration: {max(0.1, t1 - t0):.3f}, ease: "none", immediateRender: false}}, {max(0, t0):.3f});')
        self._fs_in(bid, t0, t1, ("tick", -38) if sfx else None)
        self.cap_style(t0, t1, "pz-serif" + (" pz-dark" if light else ""), y or CAP_BROLL)
        return bid

    def _auto_stage(self, src):
        """a bright page (a white UI) gets the light stage: on the blur its blow-up turns pale grey and white caps
        wash out. Dark or colourful pages and clips get the blur."""
        path = src if os.path.isabs(src) else os.path.join(self.P, self._asset(src))
        if path.lower().endswith(VIDEO_EXT): return "blur"
        try:
            from PIL import Image
            im = Image.open(path).convert("L").resize((64, 36))
            return "light" if sum(im.getdata()) / (64 * 36) > 150 else "blur"
        except Exception:
            return "blur"

    def number(self, t0, t1, to, frm=None, label="", land=None, start=None, dark=False, sfx=True):
        """a spoken number as the card on the paper (split): a big italic serif number that counts from frm to `to`
        (land = when it lands, on the word), the label in mono under it. frm=None shows `to` straight away."""
        n = self._nid("n")
        frm = to if frm is None else frm
        ink, sub, bg = ("#F4F2EE", "rgba(255,255,255,.6)", "#111114") if dark else (INK, "#66666C", "#FFFFFF")
        inner = (f'<div class="pzm" style="background:{bg};display:flex;flex-direction:column;align-items:center;justify-content:center">'
                 f'<div id="{n}_v" style="font-family:\'DM Serif Display\',serif;font-style:italic;font-size:250px;line-height:1;'
                 f'letter-spacing:-.04em;color:{ink};font-variant-numeric:tabular-nums">{frm}</div>'
                 f'<div style="font-family:\'JetBrains Mono\',monospace;font-weight:700;font-size:34px;letter-spacing:.08em;color:{sub};'
                 f'margin-top:10px">{_esc(label)}</div></div>')
        cid = self.card(None, t0, t1, inner=inner, dark=dark, sfx=sfx)
        if frm != to:
            land = land if land is not None else min(t1 - 0.2, t0 + 1.0)
            start = start if start is not None else max(0.0, land - 0.9)
            self.js.append(f'(() => {{ const el = q("#{n}_v"), E = bez(.45, 0, .2, 1); driver({start:.3f}, {land:.3f}, t => {{ '
                           f'const u = Math.max(0, Math.min(1, (t - {start:.3f}) / {max(0.1, land - start):.3f})); '
                           f'el.textContent = Math.round({frm} + ({to} - {frm}) * E(u)); }}); }})();')
            if sfx: self.sfx(land, "ding", -36)
        return cid

    def chapter(self, t0, t1, word, logo=None, img=None, name=None, sfx=True):
        """a cream chapter card for a list beat: the ordinal (FIRST, SECOND, #3, TOOL 4...) in accent-coloured italic serif caps,
        the thing's real app tile unblurring in under it (logo= from the logo library, or img=). Cover exactly the
        words that name the beat ("the first one is Zoom", 1.2-2 s); the captions pause under it."""
        cid = self._nid("h")
        if logo: mark = self.logo_svg(logo, 300 if not name else 250)
        elif img: mark = f'<img src="{self._asset(img)}" style="width:300px;height:300px;object-fit:contain">'
        else: mark = ""
        lab = f'<div class="pzname">{_esc(name)}</div>' if name else ""
        self.fs_html.append(f'<div class="pzfs pzchap" id="{cid}"><div class="pzord" id="{cid}_o">{_esc(word)}</div>'
                         f'<div class="pztile" id="{cid}_t">{mark}{lab}</div></div>')
        self._fs_in(cid, t0, t1, ("swish", -32) if sfx else None)
        a = max(0.0, t0)
        self.js.append(f'tl.fromTo("#{cid}_o", {{opacity: 0, y: 40, filter: "blur(16px)"}}, {{opacity: 1, y: 0, filter: "blur(0px)", duration: .5, ease: "power3.out", immediateRender: false}}, {a:.3f});')
        self.js.append(f'tl.fromTo("#{cid}_t", {{opacity: 0, scale: .86, filter: "blur(18px)"}}, {{opacity: 1, scale: 1, filter: "blur(0px)", duration: .62, ease: "back.out(1.5)", immediateRender: false}}, {a + 0.12:.3f});')
        if sfx: self.sfx(a + 0.14, "pop", -33)
        self.cap_mute.append((t0, t1))
        return cid

    def lockup(self, t0, t1, logo=None, count=None, grid=0, grid_at=None, big=False, words_y=None, sfx=True):
        """the listicle hook card, white: the brand's real logo, a mono counter rolling up to the number
        (count=(from, to, "NEW TOOLS"[, land_time[, start_time]]); land_time "tiles" steps it as each tile lands), and a
        grid of tiles filling in one by one: grid=15 gives pastel ? tiles, grid=["zoom", "quickbooks", ...] gives real
        logo tiles (grid_at = a time per tile, else they fill in evenly). big=True makes the number itself the figure
        (a big italic serif number, the label in mono under it), for a lockup with no logo or grid.
        The words run under it in black italic serif caps."""
        lid = self._nid("l")
        parts = []
        if logo: parts.append(f'<div class="pzlogo" id="{lid}_g">{self.logo_svg(logo, 230)}</div>')
        if count and big:       # the number is the figure: big italic serif, the label in mono under it
            frm, to, label = count[:3]
            parts.append(f'<div class="pzcount big" id="{lid}_k"><div class="pzbig" id="{lid}_n">{frm}</div>{_esc(label)}</div>')
        elif count:
            frm, to, label = count[:3]
            parts.append(f'<div class="pzcount" id="{lid}_k"><span id="{lid}_n">{frm}</span> {_esc(label)}</div>')
        tiles = list(range(grid)) if isinstance(grid, int) else list(grid)
        if tiles:
            cells = []
            for j, g in enumerate(tiles):
                if isinstance(g, int):
                    cells.append(f'<div class="pzg" id="{lid}_t{j}" style="background:{PASTEL[j % len(PASTEL)]}">?</div>')
                else:
                    cells.append(f'<div class="pzg lg" id="{lid}_t{j}">{self.logo_svg(g, 92)}</div>')
            parts.append(f'<div class="pzgrid">{"".join(cells)}</div>')
        self.fs_html.append(f'<div class="pzfs pzlock" id="{lid}">{"".join(parts)}</div>')
        self._fs_in(lid, t0, t1, ("swish", -34) if sfx else None)
        a = max(0.0, t0)
        if logo:
            self.js.append(f'tl.fromTo("#{lid}_g", {{opacity: 0, scale: .7, filter: "blur(14px)"}}, {{opacity: 1, scale: 1, filter: "blur(0px)", duration: .6, ease: "back.out(1.7)", immediateRender: false}}, {a + 0.05:.3f});')
        if tiles:
            n = len(tiles)
            if grid_at is None:
                g0 = a + (0.9 if count else 0.4)
                step = min(0.14, max(0.05, (t1 - 0.5 - g0) / max(1, n)))
                grid_at = [g0 + j * step for j in range(n)]
        if count:
            frm, to = count[0], count[1]
            land = count[3] if len(count) > 3 and count[3] is not None else min(t1 - 0.3, a + 1.2)
            start = count[4] if len(count) > 4 and count[4] is not None else a + 0.2
            self.js.append(f'tl.fromTo("#{lid}_k", {{opacity: 0, y: 14}}, {{opacity: 1, y: 0, duration: .4, ease: "power3.out", immediateRender: false}}, {a + 0.15:.3f});')
            if land == "tiles":       # the number steps up as each tile lands (1, 2, 3 ... as they are named)
                for j, gt in enumerate(grid_at):
                    self.js.append(f'tl.set("#{lid}_n", {{textContent: "{frm + j + 1}"}}, {gt:.3f});')
                self.js.append(f'tl.set("#{lid}_n", {{textContent: "{frm}"}}, 0);')
            else:
                self.js.append(f'(() => {{ const el = q("#{lid}_n"), E = bez(.45, 0, .2, 1); driver({start:.3f}, {land:.3f}, t => {{ '
                               f'const u = Math.max(0, Math.min(1, (t - {start:.3f}) / {max(0.1, land - start):.3f})); '
                               f'el.textContent = Math.round({frm} + ({to} - {frm}) * E(u)); }}); }})();')
                if sfx: self.sfx(land, "ding", -36)
        if tiles:
            for j, gt in enumerate(grid_at):
                self.js.append(f'tl.fromTo("#{lid}_t{j}", {{opacity: 0, scale: .6, y: 10}}, {{opacity: 1, scale: 1, y: 0, duration: .42, ease: "back.out(2.2)", immediateRender: false}}, {gt:.3f});')
                if sfx and (j < 6 or not isinstance(tiles[j], int)): self.sfx(gt, "tick", -36)
        self.cap_style(t0, t1, "pz-serif pz-dark", words_y or CAP_LOCK)
        return lid

    # ---------- captions ----------
    def _next_layout(self, t):
        later = [tt for tt, _ in sorted(self.lay) if tt > t + 0.05]
        return later[0] if later else self.D

    def _styled(self, t):
        return any(a - 1e-6 <= t < b for a, b, _, _ in self.styles)

    def _key(self, w):
        return _norm(w["w"]) in self.keywords or bool(re.match(r"^\$?\d", w["w"]))

    def _plain_full(self, t):
        return self.layout_at(t) == "full" and not self._styled(t) and not any(a - 0.05 <= t < b for a, b in self.cap_mute)

    def _chunks(self):
        """on the full shot a keyword ends its line, and the one or two words before it ride with it (the two-tier
        look: small serif words over the big grotesk word). Everywhere else the engine's chunks stand."""
        split = []
        for c in super()._chunks():
            if not self._plain_full(c[0]["s"]): split.append(c); continue
            cur = []
            for w in c:
                cur.append(w)
                if self._key(w) and w is not c[-1]: split.append(cur); cur = []
            if cur: split.append(cur)
        out, k, morphs = [], 0, self._morphs()
        while k < len(split):
            c = split[k]
            if (k + 1 < len(split) and self._plain_full(c[0]["s"]) and len(c) <= 2 and not any(self._key(w) for w in c)
                    and len(split[k + 1]) == 1 and self._key(split[k + 1][0]) and self._plain_full(split[k + 1][0]["s"])
                    and split[k + 1][0]["s"] - c[-1]["e"] < 0.35
                    and not any(c[-1]["s"] < m <= split[k + 1][0]["s"] for m in morphs)):
                out.append(c + split[k + 1]); k += 2; continue
            out.append(c); k += 1
        return out

    def _caption_html(self):
        html, js = super()._caption_html()
        html = re.sub(r'<div class="cap pz-full([^"]*)"([^>]*)>(.*?)</div>',
                      lambda m: (f'<div class="cap pz-full pz-two{m.group(1)}"{m.group(2)}>{m.group(3)}</div>'
                                 if "ck2" in m.group(3) else m.group(0)), html)
        return html, js

    def _apply_styles(self):
        """explicit caption looks win; the rest of the reel takes its layout's look (black on the paper, white on the speaker)"""
        lay = sorted(self.lay)
        wins = []
        for i, (t, l) in enumerate(lay):
            a, b = max(0.0, t), (lay[i + 1][0] if i + 1 < len(lay) else self.D)
            if b > a: wins.append((a, b, "pz-ink" if l == "split" else "pz-full"))
        expl = sorted(self.styles)
        out = []
        for a, b, c in wins:
            segs = [(a, b)]
            for x0, x1, _, _ in expl:
                segs = [s for p, q in segs for s in ((p, min(q, x0)), (max(p, x1), q)) if s[1] - s[0] > 0.01]
            out += [(p, q, c) for p, q in segs]
        for j, (a, b, c, y) in enumerate(expl):
            cls = c
            if y is not None:
                cls += f" pzy{j}"
                self.css.append(f".cap.pzy{j}{{top:{y - 39}px !important}}")
            out.append((a, b, cls))
        self.cap_classes = sorted(out)

    # ---------- paper + head pop ----------
    def _paper(self):
        key = "paper-leaf.png" if self.paper == "leaf" else "paper-plain.png"
        f = f"{CACHE}/{key}"
        if not os.path.exists(f):
            subprocess.run([PY, f"{HERE}/paper.py", f, "--leaf" if self.paper == "leaf" else "--plain"], check=True)
        self.assets.add(("assets/pz/paper.png", open(f, "rb").read()))

    def _fs_merged(self):
        out = []
        for a, b in sorted(self.fs):
            if out and a <= out[-1][1] + 0.1: out[-1] = (out[-1][0], max(out[-1][1], b))
            else: out.append((a, b))
        return out

    def _pop_windows(self):
        """where the head pop can be seen: split stretches (with their morphs) that no full-screen card covers"""
        lay = sorted(self.lay)
        wins = []
        for i, (t, l) in enumerate(lay):
            if l != "split": continue
            a = max(0.0, t)
            b = min(self.D, (lay[i + 1][0] + self.morph) if i + 1 < len(lay) else self.D)
            segs = [(a, b)]
            for x0, x1 in self._fs_merged() + sorted(self.pop_skip):
                segs = [s for p, q in segs for s in ((p, min(q, x0)), (max(p, x1), q)) if s[1] - s[0] > 0.01]
            wins += [s for s in segs if s[1] - s[0] > 0.25]      # a sliver between two cards isn't worth a cut-out
        out = []
        for a, b in sorted(wins):
            a, b = max(0.0, a - 0.2), min(self.D, b + 0.2)
            if out and a <= out[-1][1] + 0.5: out[-1] = (out[-1][0], max(out[-1][1], b))
            elif b - a > 0.3: out.append((a, b))
        return [(round(a, 2), round(b, 2)) for a, b in out]

    def _matte(self):
        """the speaker cut out of base.mp4 (Apple Vision person matte), one VP9-alpha clip per window where the pop shows.
        Only those windows: a full-length 4K cutout makes HyperFrames' frame extraction time out."""
        base = f"{self.P}/base.mp4"
        if not os.path.exists(base):
            print("  note: no base.mp4 yet, so no head pop this build (render_reel, then build again)"); return []
        wins = self._pop_windows()
        man_f = f"{self.P}/fg.json"
        man = json.load(open(man_f)) if os.path.exists(man_f) else {}
        clips, todo = [], []
        for k, (a, b) in enumerate(wins):
            name = f"fg_{round(a * 100):05d}_{round(b * 100):05d}.webm"
            out = f"{self.P}/{name}"
            ok = (os.path.exists(out) and os.path.getsize(out) > 0 and os.path.getmtime(out) >= os.path.getmtime(base)
                  and name in man and man[name].get("crop") == (list(self.pop_crop) if self.pop_crop else None)
                  and man[name].get("kind", "person") == self.pop_kind)
            if not ok: todo.append((a, b, name))
            clips.append((a, b, name))
        if todo and not os.path.exists(CUTOUT):
            print("  note: reels-shared/tools/cutout.py is missing, so no head pop. Install the reels-shared skill."); return []
        for a, b, name in todo:
            print(f"  building {name} (cut out of base.mp4 for the head pop, {b - a:.1f} s) ...")
            crop = ["--crop", ",".join(str(int(v)) for v in self.pop_crop)] if self.pop_crop else []
            r = subprocess.run([PY, CUTOUT, base, f"{a:.3f}", f"{b:.3f}", f"{self.P}/{name}", "--kind", self.pop_kind, *crop],
                               check=True, capture_output=True, text=True)
            info = json.loads([ln for ln in r.stdout.splitlines() if ln.startswith("{")][-1])
            man[name] = {"start": info["start"], "dur": info["dur"], "crop": list(self.pop_crop) if self.pop_crop else None,
                         "kind": self.pop_kind}
            json.dump(man, open(man_f, "w"), indent=1)
        keep = {n for _, _, n in clips}
        for n in list(man):                      # cut-outs the shot list no longer uses
            if n not in keep:
                for p in (n, n.replace(".webm", "_mask.mp4")):
                    for q in (f"{self.P}/{p}", f"{self.P}/._{p}"):
                        if os.path.exists(q): os.remove(q)
                del man[n]
        json.dump(man, open(man_f, "w"), indent=1)
        return [(man[n]["start"], man[n]["dur"], n) for a, b, n in clips]

    def _base_h(self):
        """pixel height of base.mp4 (the source's own size)"""
        r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height", "-of", "json",
                            f"{self.P}/base.mp4"], capture_output=True, text=True, check=True)
        return int(json.loads(r.stdout)["streams"][0]["height"])

    def _head_tops(self, clips):
        """(t, screen y of the top of the head in split) for every frame of the head cut-outs (lift masks only)"""
        try: import numpy as np
        except ImportError:
            print("  note: run reel.py with ~/.cache/reels-edit/venv/bin/python to check caption clearance above the head"); return []
        bh = self._base_h()
        _, BYp, _, BHp, _ = self.band
        vh = BHp * self.band_zoom
        man = json.load(open(f"{self.P}/fg.json")) if os.path.exists(f"{self.P}/fg.json") else {}
        out = []
        for s, d, n in clips:
            m = man.get(n, {})
            crop = m.get("crop")
            mk = f"{self.P}/{n.replace('.webm', '_mask.mp4')}"
            if not crop or m.get("kind") != "lift" or not os.path.exists(mk): continue
            cw, ch = crop[2] // 2 * 2, crop[3] // 2 * 2
            a = np.frombuffer(subprocess.run([FFMPEG, "-v", "error", "-i", mk, "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                             capture_output=True).stdout, np.uint8)
            if not a.size or a.size % (cw * ch): continue
            rows = (a.reshape(-1, ch, cw) > 128).sum(2) >= 8
            top = np.where(rows.any(1), rows.argmax(1), ch)
            out += [(s + k * 1001 / 30000, BYp + BHp * self.fyb + ((crop[1] + r) / bh - self.face[1]) * vh) for k, r in enumerate(top)]
        return sorted(out)

    def _clear_head(self, clips, margin=26):
        """captions never touch the head. A split caption line that the head would come within `margin` px of (it rises
        when the speaker leans in) moves up for that line only."""
        import bisect
        tops = self._head_tops(clips)
        if not tops: return
        ts = [t for t, _ in tops]
        ch, expl, raised = self._chunks(), sorted(self.styles), []
        for k, c in enumerate(ch):
            t0 = c[0]["s"]
            t1 = min(ch[k + 1][0]["s"] if k + 1 < len(ch) else self.D, c[-1]["e"] + 0.7)
            if self.layout_at(t0 + 0.01) != "split" or any(a - 0.05 <= t0 < b for a, b, _, _ in expl): continue
            i0, i1 = bisect.bisect_left(ts, t0 - 0.05), bisect.bisect_right(ts, t1 + 0.05)
            if i1 <= i0: continue
            top = min(y for _, y in tops[i0:i1])
            if self.cap_y["split"] + 36 + margin > top:
                ny = int(top - 36 - margin)
                self.styles.append((round(t0 - 0.03, 3), round(t1, 3), "pz-ink", ny))
                raised.append(f"{t0:.1f}s to y {ny}")
        if raised:
            print("  captions raised clear of the head: " + ", ".join(raised))
            self._apply_styles()
        print(f"  head clearance: the head tops out at y {min(y for _, y in tops):.0f}; split captions sit at y {self.cap_y['split']}")
        lim = self.band[1] - self.pop_h            # the cut-out box stops here: hair above it is sliced flat
        if min(y for _, y in tops) < lim + 4:
            print(f"  HAIR CUT: the head reaches y {min(y for _, y in tops):.0f} but the cut-out stops at y {lim}: raise pop or lower zoom")

    def layout(self, t, name, sfx=False):
        """switch to "full" or "split" at t (no whoosh in this style)"""
        super().layout(t, name, sfx=sfx)

    def pacing(self):
        """this style changes what you see every 1-3 s. Prints the average hold and flags long ones."""
        edges = {0.0, round(self.D, 3)}
        edges |= {round(t, 3) for t, _ in self.lay if t > 0}
        edges |= {round(x, 3) for a, b in self.fs for x in (max(0.0, a), min(self.D, b))}
        edges |= set(self.shots)
        edges |= {round(c, 3) for c in self.cuts if round(c, 2) not in self.soft_cuts}     # jump cuts (punched) count too
        e = sorted(x for x in edges if 0 <= x <= self.D)
        holds = [(a, b - a) for a, b in zip(e, e[1:]) if b - a > 0.05]
        if not holds: return
        mean = sum(d for _, d in holds) / len(holds)
        long = [(a, d) for a, d in holds if d > 3.5]
        print(f"pacing: {len(holds)} shots, a new one every {mean:.1f} s on average (aim for 1.8-2.5 s)"
              + ("" if not long else " | holds over 3.5 s: " + ", ".join(f"{d:.1f} s at {a:.1f}" for a, d in long)
                 + " -> cut to the speaker, the paper or b-roll in the middle"))

    def build(self):
        if not self.lay or self.lay[0][0] > 0: self.lay.insert(0, (-1.0, "full"))
        for c in self._cards: self._card_motion(*c)
        self._fs_motion()
        self.js = [MOTION_JS] + [_motionize(j) for j in self.js]
        self.pacing()
        self._apply_styles()
        self._paper()
        clips = self._matte() if self.pop and any(l == "split" for _, l in self.lay) else []
        if clips and self.pop_crop: self._clear_head(clips)
        if clips:
            # data-media-start 0.045 (one frame + a third): HyperFrames shows an alpha WebM one frame behind the camera
            # video, which leaves the old head up for a frame after every jump cut. 0.045 lines them up. If you move to
            # another HyperFrames version, check a jump cut inside a cut-out stretch frame by frame on the render.
            vids = "".join(f'<video id="vpop{k}" src="{n}" muted playsinline data-start="{s:.3f}" data-duration="{d:.3f}" '
                           f'data-media-start="0.045" data-track-index="{3 + k}"></video>' for k, (s, d, n) in enumerate(clips))
            if self.pop_crop:          # each cropped clip sits at its place in the full frame (percent of base.mp4)
                probe = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "json", f"{self.P}/base.mp4"], capture_output=True, text=True, check=True)
                stream = json.loads(probe.stdout)["streams"][0]
                bw, bh = stream["width"], stream["height"]
                x, y, w, h = self.pop_crop
                box = f"left:{x / bw * 100:.4f}%;top:{y / bh * 100:.4f}%;width:{(w // 2 * 2) / bw * 100:.4f}%;height:{(h // 2 * 2) / bh * 100:.4f}%"
                vids = re.sub(r'(<video [^>]*></video>)', lambda m: f'<div class="pzpc" style="{box}">{m.group(1)}</div>', vids)
            self.over.append(f'<div id="pzpop"><div id="pzpopv">{vids}</div></div>')
            # the cut-out rides the same camera as the band (same morph, zoom and face anchor) in a box that
            # reaches POP px above the band, so in split the head and hair rise over the band's top edge
            self.js.append(f"""(() => {{ const pop = q("#pzpop"), pv = q("#pzpopv"), P = {self.pop_h};
  driver(0, C.D, t => {{ const m = layAt(t), [zs, zx] = zoomAt(t);
    if (m < .02) {{ pop.style.display = "none"; return; }} pop.style.display = "block"; pop.style.opacity = Math.min(1, m * 1.4);
    const L = BX * m, T = BY * m, Wd = 1080 + (BW - 1080) * m, Ht = 1920 + (BH - 1920) * m;
    const vh = (1920 + (BH * C.bz - 1920) * m) * zs, vw = vh * C.ar, fy = C.fyf + (C.fyb - C.fyf) * m;
    let lx = Wd * (.5 + zx) - vw * C.face[0], ty = Ht * fy - vh * C.face[1];
    lx = Math.min(0, Math.max(Wd - vw, lx)); ty = Math.min(0, Math.max(Ht - vh, ty));
    pop.style.left = L + "px"; pop.style.top = (T - P) + "px"; pop.style.width = Wd + "px"; pop.style.height = (Ht + P) + "px";
    pv.style.left = lx + "px"; pv.style.top = (ty + P) + "px"; pv.style.width = vw + "px"; pv.style.height = vh + "px"; }});
}})();""")
        self.over.extend(self.fs_html)          # full-screen cards above the head pop (z 25 over z 4)
        super().build()
        # the engine's frosted copy of the footage is never seen on the paper: drop its <video> outright. Hiding it with
        # display:none broke HyperFrames' frame injection for the camera video (same src): the full shot rendered at
        # the band's size in a corner. Dropping it also saves a 4K decode per frame.
        f = f"{self.P}/index.html"
        html = open(f).read()
        html = re.sub(r'<video id="vfrost"[^>]*></video>', "", html, count=1)
        open(f, "w").write(html)
