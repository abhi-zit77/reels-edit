"""hook_template.py [part folder]: a fast opening hook, 1920x1080, with the speaker's words landing beside them.

The speaker is pushed in and slid left. Their words sit in a column on the right in Inter Tight, one word per block in a tilted
white bar, each word on the moment it is said. Spoken numbers count up in the same column. Two or three b-roll cards show
real screens, with the line under the card. Every hard cut sits inside a 0.5 s camera move or under a card.

Copy it to <work>/hook/hook.py next to words.json and cuts.json (scripts/cuts/sc_words.py or long-video-to-reels/scripts/reel_cut.py),
then rewrite the block marked YOUR HOOK. Run as it is, it builds the invented bakery lines in example/ into ~/reels/hook-example.

    python3 hook.py --dump-onsets    write hook_onsets.json from the transcript stamps, then correct it with wordcheck.py
    python3 hook.py                  build gfx/index.html and plan.json (the sounds)
    python3 hook.py --snap 1,3.5,9   stills and a contact sheet
    python3 hook.py --render         gfx/video.mp4 in 4K, no sound (SKILL.md, step 8 adds it)
"""
from pathlib import Path
import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from ytkit import Comp
from flowkit import Flow, Words
from paths import HOME

HERE = os.path.dirname(os.path.abspath(__file__))
opt = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] != "--snap"]
RD = os.path.abspath(args[0]) if args else HERE if os.path.exists(f"{HERE}/words.json") else f"{HOME}/hook-example"
SRC = RD if os.path.exists(f"{RD}/words.json") else os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-hook-intro/scripts/example")
P = f"{RD}/gfx"                                       # index.html goes here, next to the base clip base.mp4
SHOTS = f"{RD}/screens"                               # the b-roll captures, 16:9 PNGs
os.makedirs(P, exist_ok=True); os.makedirs(SHOTS, exist_ok=True)
if SRC != RD and not os.path.exists(f"{SHOTS}/list.png"):          # the example's sample screens
    for name in ("orders", "board", "list"):
        subprocess.run(["node", os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts/capture.mjs"), (Path(SRC) / "screens.html").resolve().as_uri(), f"{SHOTS}/{name}.png",
                        "--w", "1600", "--h", "900", "--clip", f"#{name}"], check=True, stdout=subprocess.DEVNULL)

FIX = {"1200": "1,200"}                               # spellings for the screen, heard -> shown
w = Words(SRC, fix=FIX)
at, D = w.at, w.D
HARD = [x for x in w.cuts if not any(abs(x - s) < .01 for s in w.soft)]
cut = lambda phrase: min(HARD, key=lambda x: abs(x - at(phrase)))    # the hard cut a line starts on

# ============================== YOUR HOOK ==============================
OR = "#F26B1D"                                        # the one accent colour
HOOK_END = cut("Hey everyone")                        # the cut out of the hook; D if the file is only the hook
# The speaker's framing in each shot of the hook, then after it: (scale, slide as a fraction of the width). People sit a little
# differently in each take, so look at a still of each one. Slide is limited by the scale: 1.16 leaves room for 0.08.
FRAMES = [(1.16, -.079), (1.10, -.049), (1.20, -.10), (1.12, -.059), (1.14, -.07), (1.0, 0.0)]
# b-roll cards: name -> (in, out, image). A card slides in over 0.5 s; two cards that touch push as one strip.
BROLL = {
    "orders": (cut("So what happens") - .25, at("they get an answer") - .16, "orders.png"),
    "board": (cut("I'm going to show") - .25, at("the exact list") - .2, "board.png"),
    "list": (at("the exact list") - .2, at("and exactly how") - .14, "list.png"),
}
# ("t", lines) words beside the speaker | ("n", lead-in, number) a spoken number | ("c", card, lines) words under a card.
# In a line *word* is bold, [word] is the barred word, shown|spoken shows another spelling, ~ is a space inside one token.
HOOK = [
    ("t", ["If you *don't*", "call people [back,]"]),
    ("t", ["they're going to", "call *someone* [else.]"]),
    ("c", "orders", ["So what happens when", "a new [order] comes in,"]),
    ("t", ["they get an *answer*", "within [seconds]"]),
    ("t", ["of sending", "the *form.*"]),
    ("n", "We answer about", dict(word="40", to=40, frm=0, size=250, label="orders a day", land=.3)),
    ("t", ["which is", "very very [busy.]"]),
    ("t", ["Today, by the end", "of this [video,]"]),
    ("t", ["you will *understand*", "how we use these", "three [tools]"]),
    ("t", ["to plan the", "whole [week]"]),
    ("n", "with", dict(word="1200", to=1200, frm=0, size=230, label="loaves", land=.5)),
    ("t", ["made for our", "[regulars.]"]),
    ("c", "board", ["I'm going to show you", "the exact [board,]"]),
    ("c", "list", ["the exact [list]", "that we use,"]),
    ("t", ["and exactly how", "we *set* it [up.]"]),
]

# ============================== word times ==============================
# Transcript stamps run up to 0.45 s early, so a word would show before it is said. --dump-onsets writes the stamps; wordcheck.py
# moves the early ones later. Never move a word earlier.
ON = f"{RD}/hook_onsets.json"
hw = [x for x in w.W if x["s"] < HOOK_END]
if "--dump-onsets" in sys.argv:
    json.dump([dict(w=x["w"], s0=x["s"], s=x["s"]) for x in hw], open(ON, "w")); print(f"{ON} written from the stamps"); sys.exit()
if os.path.exists(ON) and "--stamps" not in sys.argv:
    on = json.load(open(ON))
    if len(on) != len(hw) or any(a["w"] != b["w"] for a, b in zip(on, hw)): sys.exit(f"{ON} is from another cut: run --dump-onsets again")
    for a, b in zip(on, hw): b["s"] = a["s"]

# ============================== the engine ==============================
CSS = """
.hkshade{position:absolute;left:880px;top:40px;width:1160px;height:860px;z-index:20;pointer-events:none;
  background:radial-gradient(ellipse 50% 50% at 54% 50%, rgba(6,6,8,.7) 0%, rgba(6,6,8,.52) 46%, rgba(6,6,8,0) 100%)}
.hk{position:absolute;left:1040px;top:180px;width:860px;height:580px;z-index:22;display:flex;flex-direction:column;justify-content:center;
  align-items:flex-start;pointer-events:none;visibility:hidden;font-family:"Inter Tight",Inter,sans-serif;color:#fff;letter-spacing:-.045em}
.hk .ln{font-size:88px;line-height:1.1;font-weight:500;white-space:nowrap;text-shadow:0 2px 18px rgba(0,0,0,.55)}
.hk .ln.sm{font-size:58px;line-height:1.2}
.hk b,.bkcap b{font-weight:800}
.w{display:inline-block;opacity:0;margin-right:.2em;will-change:transform,filter}
.bar{display:inline-block;opacity:0;background:#fff;color:#0E0F12;font-weight:800;border-radius:.2em;padding:.02em .2em .09em;transform:rotate(-2deg);
  text-shadow:none;margin:.04em .2em .04em -.03em;box-shadow:0 12px 32px -10px rgba(0,0,0,.55);will-change:transform,filter}
.bar .w:last-child{margin-right:0}
.hk .num{line-height:1;font-weight:800;letter-spacing:-.05em;position:relative;display:inline-block;white-space:nowrap;
  text-shadow:0 4px 30px rgba(0,0,0,.5);font-variant-numeric:tabular-nums}
.hk .num .gh{visibility:hidden} .hk .num .lv{position:absolute;left:0;top:0;opacity:0}
.hk .kick{display:flex;align-items:center;gap:16px;font-weight:700;font-size:30px;letter-spacing:.22em;text-transform:uppercase;margin-top:16px;
  opacity:0;white-space:nowrap;text-shadow:0 2px 14px rgba(0,0,0,.6)}
.hk .kick i{display:block;width:44px;height:4px;border-radius:2px;background:ACCENT}
.bk{position:absolute;inset:0;z-index:25;overflow:hidden;transform:translateX(1930px);will-change:transform;
  background:radial-gradient(ellipse 48% 30% at 50% 94%, rgba(116,66,38,.6), transparent),radial-gradient(ellipse 46% 34% at 50% 42%, rgba(84,64,56,.55), transparent),linear-gradient(#2C2D2F,#1E1F21 72%,#241E1C)}
.bk .bkcard{position:absolute;left:400px;top:70px;width:1120px;height:630px;border-radius:30px;overflow:hidden;background:#0B0C0E;
  box-shadow:0 44px 100px -24px rgba(0,0,0,.85),0 12px 30px rgba(0,0,0,.45)}
.bk .bkcard img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 0;transform-origin:50% 45%}
.bk .bktr{position:absolute;left:392px;top:62px;width:1136px;height:646px;overflow:visible}
.bkcap{position:absolute;left:160px;width:1600px;top:738px;text-align:center;font-family:"Inter Tight",Inter,sans-serif;font-weight:500;font-size:84px;
  line-height:1.12;letter-spacing:-.045em;color:#fff;white-space:nowrap}
""".replace("ACCENT", OR)
JS = """
function hkIn(sel, t, d){ tl.fromTo(sel, {opacity: 0, y: 16, filter: "blur(8px)"}, {opacity: 1, y: 0, filter: "blur(0px)", duration: d || .3,
  ease: "power3.out", immediateRender: false}, t); }
"""
SFX = []
sound = lambda t, kind, g: SFX.append(dict(t=round(t, 3), kind=kind, gain=g))


def xpx(s, x):
    """slide in px, clamped so the frame edge never shows"""
    m = max(0.0, (s - 1) / 2 * 1920 - 2)
    return max(-m, min(m, x * 1920))


def toks(line):
    """[(shown, spoken, style)] with style light | bold | bar; consecutive bar tokens share one bar"""
    out, bar = [], False
    for tok in line.split():
        if tok.startswith("["): bar, tok = True, tok[1:]
        end = tok.endswith("]")
        if end: tok = tok[:-1]
        bold = tok.startswith("*") and tok.endswith("*")
        if bold: tok = tok[1:-1]
        shown, _, spoken = tok.partition("|")
        out.append((shown.replace("~", "&nbsp;"), (spoken or shown).replace("~", ""), "bar" if bar else "bold" if bold else "light"))
        if end: bar = False
    return out


class Walk:
    """the hook's words in order: each token on screen takes the time of the next matching spoken word"""
    def __init__(self, ws): self.ws, self.k = ws, 0

    def t(self, spoken):
        n, j = Words._n(spoken), self.k
        last = min(self.k + 14, len(self.ws))
        while j < last and Words._n(self.ws[j][0]) != n: j += 1
        if j >= last: raise SystemExit(f"hook: {spoken!r} is not among the next spoken words: {' '.join(x for x, _ in self.ws[self.k:last])}")
        self.k = j + 1
        return self.ws[j][1]


def line_html(pid, li, tk, walk, J, hits):
    """one line: spans, plus the js that brings each word in on its onset"""
    html, k, times = "", 0, []
    while k < len(tk):
        shown, spoken, st = tk[k]
        if st == "bar":
            j = k
            while j < len(tk) and tk[j][2] == "bar": j += 1
            inner = ""
            for m in range(k, j):
                tw = walk.t(tk[m][1]); times.append(tw); wid = f"{pid}l{li}w{m}"
                inner += f'<span class="w" id="{wid}"{" style=opacity:1" if m == k else ""}>{tk[m][0]}</span>'
                if m == k: J(f'hkIn("#{pid}l{li}b{k}", {tw:.3f}, .34);'); hits.append(tw)
                else: J(f'hkIn("#{wid}", {tw:.3f});')
            html += f'<span class="bar" id="{pid}l{li}b{k}">{inner}</span>'
            k = j
        else:
            tw = walk.t(spoken); times.append(tw); wid = f"{pid}l{li}w{k}"
            html += f'<span class="w" id="{wid}">{"<b>" if st == "bold" else ""}{shown}{"</b>" if st == "bold" else ""}</span>'
            J(f'hkIn("#{wid}", {tw:.3f});')
            k += 1
    return html, times


def hook(c, fl):
    J = fl.js
    walk = Walk([(x["w"], x["s"]) for x in w.W if x["s"] < HOOK_END + .2])
    c.css(CSS); J(JS)
    c.html('<div class="hkshade" id="hkshade"></div>')
    J(f'tl.to("#hkshade", {{opacity: 0, duration: .3}}, {HOOK_END - .3:.3f});')
    names = list(BROLL)
    blocks, hits = [], []                                      # (kind, id, on, last)
    for n, spec in enumerate(HOOK):
        pid = f"hk{n}"
        if spec[0] == "t":
            lines, times = "", []
            for li, line in enumerate(spec[1]):
                h, ts = line_html(pid, li, toks(line), walk, J, hits); times += ts
                lines += f'<div class="ln">{h}</div>'
            c.html(f'<div class="hk" id="{pid}">{lines}</div>')
            blocks.append(("t", pid, times[0], times[-1]))
        elif spec[0] == "n":
            o = dict(dict(pre="", suf="", dec=0, frm=0), **spec[2])
            h, ts = line_html(pid, 0, toks(spec[1]), walk, J, [])
            tn = walk.t(o["word"])
            tl_ = at(o["label"], after=tn - .1)
            walk.t(o["label"].split()[-1])
            final = f'{o["pre"]}{o["to"]:,.{o["dec"]}f}{o["suf"]}'
            c.html(f'<div class="hk" id="{pid}"><div class="ln sm">{h}</div>'
                   f'<div class="num" style="font-size:{o["size"]}px"><span class="gh">{final}</span>'
                   f'<span class="lv" id="{pid}n">{o["pre"]}{o["frm"]:,.{o["dec"]}f}{o["suf"]}</span></div>'
                   f'<div class="kick" id="{pid}k"><i></i>{o["label"]}</div></div>')
            J(f'hkIn("#{pid}n", {tn - .08:.3f}, .34); UIK.count("#{pid}n", {o["frm"]}, {o["to"]}, {tn - .08:.3f}, {tn + o["land"]:.3f}, '
              f'{{pre: "{o["pre"]}", suf: "{o["suf"]}", dec: {o["dec"]}}}); hkIn("#{pid}k", {tl_ - .04:.3f});')
            sound(tn + o["land"], "ding", -33)
            blocks.append(("n", pid, ts[0], tl_ + .5))
        else:
            i = names.index(spec[1]); t0, t1, img = BROLL[spec[1]]
            rel = c.asset(f"{SHOTS}/{img}")
            lines = "".join(f'<div>{line_html(pid, li, toks(line), walk, J, [])[0]}</div>' for li, line in enumerate(spec[2]))
            c.html(f'<div id="bk{i}" class="bk"><div class="bkcard" id="bk{i}c"><img id="bk{i}i" src="{rel}" alt=""></div>'
                   f'<svg class="bktr" viewBox="0 0 1136 646"><rect id="bk{i}t" x="3" y="3" width="1130" height="640" rx="36" pathLength="1" fill="none" '
                   f'stroke="{OR}" stroke-width="5" stroke-linecap="round"/></svg><div class="bkcap">{lines}</div></div>')
            touch = lambda a, b: abs(a - b) < .01                       # two cards that touch move as one strip
            p_in = i > 0 and touch(BROLL[names[i - 1]][1], t0)
            p_out = i + 1 < len(names) and touch(BROLL[names[i + 1]][0], t1)
            k_in = [[t0, 1930], [t0 + (.56 if p_in else .5), 0, [.62, 0, .32, 1] if p_in else [.42, 0, .2, 1]]]
            k_out = [[t1, 0], [t1 + (.56 if p_out else .46), -1930, [.62, 0, .32, 1] if p_out else [.5, 0, .85, .4]]]
            J(f'AE.keys(tl, "#bk{i}", {{ x: {json.dumps(k_in + k_out)} }}, {{ smear: {{ shutter: 140, max: 26, strength: .5 }} }});'
              f'tl.fromTo("#bk{i}c", {{x: 70}}, {{x: 0, duration: .64, ease: UIK.land, immediateRender: false}}, {t0 + .05:.3f});'
              f'tl.fromTo("#bk{i}i", {{scale: 1}}, {{scale: 1.04, duration: {t1 - t0 + .5:.3f}, ease: UIK.drift, immediateRender: false}}, {t0:.3f});'
              f'UIK.draw("#bk{i}t", {t0 + .42:.3f}, .9);')
            sound(t0 + .12, "tick", -36)
            blocks.append(("c", pid, t0, t1))
    # a block leaves at the next block, the next hard cut, once a card covers it, or 1.4 s after its last word
    side = [b for b in blocks if b[0] != "c"]
    for n, (kind, pid, on, last) in enumerate(side):
        off = min(side[n + 1][2] if n + 1 < len(side) else 1e9, last + 1.4, HOOK_END - .02)
        for x in HARD:
            if on + .25 < x < off: off = x
        for _, _, t0, t1 in [b for b in blocks if b[0] == "c"]:
            if on < t0 + .5 < off: off = t0 + .5
        J(f'tl.set("#{pid}", {{visibility: "visible"}}, {on:.3f}); tl.to("#{pid}", {{opacity: 0, duration: .1}}, {off - .1:.3f});'
          f'tl.set("#{pid}", {{visibility: "hidden"}}, {off:.3f});')
        if off - last < .3: print(f"  note: {pid} leaves {off - last:.2f} s after its last word ({last:.2f})")
    for t in hits: sound(t, "pop", -40)
    print(f"hook: {len(side)} word blocks, {len(BROLL)} b-roll cards, ends at {HOOK_END:.2f} of {D:.2f} s")


# ============================== build ==============================
shots = [x for x in HARD if x <= HOOK_END + .01]
if len(FRAMES) < len(shots) + 1: sys.exit(f"FRAMES has {len(FRAMES)} framings but the hook has {len(shots) + 1} shots (cuts at {shots})")
c = Comp(P, D, bg="#010101")
c.fonts = c.fonts.replace("&display=block", "&family=Inter+Tight:wght@500;700;800&family=Inter:wght@400;500;600;700;800&display=block")
c.base("base.mp4")
fl = Flow(c, cuts=HARD, start=(xpx(*FRAMES[0]), FRAMES[0][0]), captions=False)
fl.state(0, "full")
for x, (s, dx) in zip(shots, FRAMES[1:]):
    if any(a + .2 <= x <= b for a, b, _ in BROLL.values()):              # under a card: change the framing unseen
        fl.cam.set(x, xpx(s, dx), s); fl.full_frame = (xpx(s, dx), s); fl.hide(x)
    else: fl.through(x, s=s, x=dx)
wide = True
for x in HARD[len(shots):]: wide = not wide; fl.through(x, s=1.0 if wide else 1.09)     # after the hook: wide and close in turn
hook(c, fl)
fl.build(); c.write()
json.dump(dict(total=D, sections=[], zooms=[], fade=False, sfx=sorted(SFX, key=lambda e: e["t"])), open(f"{RD}/plan.json", "w"), indent=1)
print(f"built {P}/index.html and {RD}/plan.json ({len(SFX)} sounds)")
if "--snap" in sys.argv: c.snapshot([float(t) for t in opt("--snap").split(",")], f"{RD}/snaps"); print(f"sheet: {RD}/snaps/sheet.jpg")
if "--render" in sys.argv: print("render rc", c.render(f"{P}/video.mp4", resolution="4k"))
