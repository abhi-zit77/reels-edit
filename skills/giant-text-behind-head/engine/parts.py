"""Scene parts: a Film collects markup, motion and sounds. Scene files call these; nothing here needs editing for a new reel.

Times are seconds in the finished film. f.at("word", n) is the n-th time it is said, f.end("word", n) is when it stops."""
import hashlib, json, os, random, re, sys
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import tall as echo_tall

A = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "assets")
FR = 1001 / 30000
X0, X1, Y0, Y1 = 100, 980, 270, 1590          # phone safe area
_f = {}


def font(n):
    if n not in _f:
        t = TTFont(f"{A}/fonts/{n}.ttf"); _f[n] = (t, t.getGlyphSet(), t.getBestCmap(), t["head"].unitsPerEm)
    return _f[n]


def width(text, n, track=0):                   # in em
    t, g, c, u = font(n); return sum(g[c.get(ord(ch), ".notdef")].width / u + track for ch in text)


def outline(text, n, x, y, w, h, track=-.012, space=.72):
    """Type drawn as one path, stretched to fill exactly x, y, w, h. Only the italic flicker twin uses it."""
    t, g, c, u = font(n); pos, adv = [], 0
    for ch in text:
        k = c.get(ord(ch)) or c[ord("?")]; pos.append((k, adv)); adv += g[k].width * (space if ch == " " else 1) + track * u
    b = BoundsPen(g)
    for k, a in pos: g[k].draw(TransformPen(b, (1, 0, 0, 1, a, 0)))
    x0, y0, x1, y1 = b.bounds; sx, sy = w / (x1 - x0), h / (y1 - y0); p = SVGPathPen(g, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for k, a in pos: g[k].draw(TransformPen(p, (sx, 0, 0, -sy, x + (a - x0) * sx, y + y1 * sy)))
    return p.getCommands()


def odd_caps(s):                               # the italic twin has scrambled capitals
    r = random.Random(s); return "".join(ch.upper() if r.random() < .5 else ch.lower() for ch in s)


def emoji(ch, size=320):
    """A system emoji as a picture, so the page never needs the emoji font."""
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs("assets/img", exist_ok=True); p = f"assets/img/e{hashlib.md5(ch.encode()).hexdigest()[:8]}.png"
    if not os.path.exists(p):
        emoji_font = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "seguiemj.ttf") if os.name == "nt" else "/System/Library/Fonts/Apple Color Emoji.ttc"
        f = ImageFont.truetype(emoji_font, 160); im = Image.new("RGBA", (240, 240)); ImageDraw.Draw(im).text((20, 20), ch, font=f, embedded_color=True)
        im = im.crop(im.getbbox()); im.resize((size, round(size * im.height / im.width)), Image.LANCZOS).save(p)
    return p


ICON = {k: f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round">{d}</svg>' for k, w, d in (
    ("phone", 0, '<path fill="currentColor" d="M6.6 10.8a15 15 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.2.4 2.4.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.5-1 1-1h3.500c.6 0 1 .4 1 1 0 1.200.2 2.400.6 3.600.1.300 0 .700-.2 1z"/>'),
    ("home", 1.9, '<path d="M4 11 12 4l8 7M6 9.500V20h12V9.500M10 20v-5h4v5"/>'), ("tool", 1.9, '<path d="M14.700 6.300a4 4 0 0 0-5 5L4 17l3 3 5.700-5.700a4 4 0 0 0 5-5L15 12l-3-3z"/>'),
    ("truck", 1.9, '<path d="M3 6h11v10H3zM14 10h4l3 3v3h-7"/><circle cx="7.500" cy="17.500" r="1.800"/><circle cx="17.500" cy="17.500" r="1.800"/>'), ("leaf", 1.9, '<path d="M5 19C4 10 10 5 20 5c0 10-5 15-13 13M5 19c2-5 5-7 9-9"/>'),
    ("bolt", 1.9, '<path d="M13 3 5 14h6l-1 7 8-11h-6z"/>'), ("brush", 1.9, '<path d="M5 4h12v5H5zM17 6h3v5h-9v3M10 14h2v6h-2z"/>'), ("user", 1.9, '<circle cx="12" cy="8" r="4"/><path d="M4.500 20c1-4 4-6 7.500-6s6.500 2 7.500 6"/>'),
    ("mic", 1.9, '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.500 11a6.500 6.500 0 0 0 13 0M12 17.500V21"/>'), ("cam", 1.9, '<rect x="3" y="7" width="12" height="10" rx="2"/><path d="m15 11 6-3v8l-6-3"/>'),
    ("more", 2.6, '<path d="M12 5.500v.01M12 12v.01M12 18.500v.01"/>'), ("x", 2.4, '<path d="M6 6l12 12M18 6 6 18"/>'), ("check", 2.6, '<path d="m5 12.500 4.500 4.500L19 7.500"/>'))}


class Film:
    def __init__(self, words, dur, plan):
        self.words, self.dur, self.plan = words, dur, plan; self.h = {k: "" for k in ("under", "rows", "front", "full")}; self.js, self.sfx, self.boxes = [], [], []; self.n = 0; self.away = []

    # ----- time
    def _w(self, word, n):
        k = re.sub(r"[^a-z0-9']", "", word.lower()); hit = [w for w in self.words if re.sub(r"[^a-z0-9']", "", w["w"].lower()) == k]
        if len(hit) < n: raise SystemExit(f"STOP: '{word}' is said {len(hit)} time(s), scenes.py asks for number {n}")
        return hit[n - 1]
    def at(self, word, n=1): return self._w(word, n)["s"]
    def end(self, word, n=1): return self._w(word, n)["e"]
    def run(self, first, n, count):            # start times of `count` words in a row, from the n-th `first`
        i = self.words.index(self._w(first, n)); return [w["s"] for w in self.words[i:i + count]]
    def take(self, name): return next(s["start"] for s in self.plan["segs"] if s["name"] == name)

    def _id(self, p): self.n += 1; return f"{p}{self.n}"
    def do(self, s): self.js.append(s)
    def sound(self, name, t, vol): self.sfx.append((name, max(0, t), vol))

    # ----- the speaker
    def cam(self, t0, t1, s0=1.0, s1=1.05): self.do(f"cam({t0:.4f},{s0},{t1:.4f},{s1});")
    def dim(self, t, v): self.do(f"dim({t:.4f},{v});")

    # ----- the headline behind the head
    def headline(self, rows, t, end, y=362, heights=(290, 330), enter="slide", flicker=False, gap=15, x=113, w=855, dim=.34, sound=True, counter=echo_tall.SLIM):
        """rows: one string = the same words twice. enter: slide | glow | wipe | cells | goo"""
        rows = [rows, rows] if isinstance(rows, str) else list(rows); hs = (list(heights) + [heights[-1]] * 3)[:len(rows)]; i = self._id("h"); g = d = ""; yy = y; body = twin = ""
        total = sum(hs) + gap * (len(rows) - 1)
        if enter == "wipe":
            ax = f'x1="{x}" x2="{x}" y1="{y}" y2="{y + total}"' if len(rows) > 1 else f'x1="{x}" x2="{x + w}" y1="0" y2="0"'
            d = f'<linearGradient id="{i}g" gradientUnits="userSpaceOnUse" {ax}><stop offset="0" data-a="-.75" data-b="1" stop-color="#fff"/><stop offset="0" data-a="-.32" data-b="1.45" stop-color="#e23a4e"/><stop offset="0" data-a="-.05" data-b="1.75" stop-color="#e23a4e" stop-opacity="0"/></linearGradient>'
        r = random.Random("".join(rows))
        if enter == "cells":
            n = 40; H = -(-(total + 20) // n) * n; d = f'<clipPath id="{i}g">' + "".join(f'<rect x="{X}" y="{y - 6}" width="{n + .5}" height="0" data-h="{H}" data-g="{r.randint(0, 4)}"/>' for X in range(x - 20, x + w + n, n)) + "</clipPath>"
        if enter == "goo":
            d = f'<filter id="{i}f" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="16"/><feColorMatrix values="1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 26 -11"/></filter><mask id="{i}g" maskUnits="userSpaceOnUse" x="0" y="0" width="1080" height="1920"><g filter="url(#{i}f)">'
            cx, cy = 7, 5
            for a in range(cx):
                for b in range(cy):
                    lag = (a / (cx - 1) * .62 + b / (cy - 1) * .38); d += f'<circle cx="{x + w * a / (cx - 1) + r.uniform(-24, 24):.0f}" cy="{y + total * b / (cy - 1) + r.uniform(-24, 24):.0f}" r="0" data-r="{r.uniform(150, 185):.0f}" data-g="{lag + r.uniform(0, .25):.2f}" fill="#fff"/>'
            d += "</g></mask>"
        for k, (s, h) in enumerate(zip(rows, hs)):
            fill = f"url(#{i}g)" if enter == "wipe" else "#fff"; body += f'<g class="r{k}"><path class="face" fill="{fill}" d="{echo_tall.line(s, x, yy, w, h, counter)}"/></g>'
            twin += f'<path fill="#19d6ef" d="{outline(odd_caps(s), "Tinos-BoldItalic", x - 190 + 60 * (k % 2), yy, w + 330, h, -.03)}"/>'; yy += h + gap
        wrap = {"cells": f'<g clip-path="url(#{i}g)">{body}</g>', "goo": f'<g mask="url(#{i}g)">{body}</g>'}.get(enter, body)
        self.h["rows"] += f'<svg class="rows" id="{i}" viewBox="0 0 1080 1920" data-layout-allow-overflow><defs>{d}</defs>{wrap}</svg>'
        if flicker:
            self.h["rows"] += f'<svg class="rows" id="{i}t" viewBox="0 0 1080 1920" style="filter:drop-shadow(0 0 22px #19e3e0) drop-shadow(0 0 60px rgba(25,227,224,.7))" data-layout-allow-overflow>{twin}</svg>'
            self.do(f'flick("#{i}","#{i}t",{t:.4f},2);'); self.sound("buzz", t, .22)
        else: self.do(f'on("#{i}",{t:.4f});')
        if dim: self.dim(t, dim)
        if enter == "slide": self.do(f'slide("#{i}",{t:.4f});smear("#{i}",{t:.4f});'); snd = ("swish1", .2)
        if enter == "glow": self.do(f'slide("#{i}",{t:.4f},72);glow("#{i}",{t:.4f});'); snd = ("boom", .5)
        if enter == "wipe": self.do(f'wipe("{i}g",{t:.4f},{.5 if len(rows) > 1 else .42});'); snd = ("swish1", .2)
        if enter == "cells": self.do(f'cells("{i}g",{t:.4f});glow("#{i}",{t:.4f},.42);'); snd = ("tick2", .3)
        if enter == "goo": self.do(f'goo("{i}g",{t:.4f});glow("#{i}",{t + 2 * FR:.4f},.3);'); snd = ("boom", .5)
        if sound: self.sound(*((snd[0], t, snd[1])))
        self.do(f'off("#{i}",{end:.4f});'); return i

    # ----- lines in front of the room
    def lead(self, text, t, end, y, size=None, style="wide", color="", flicker=False, layer="front", widest=860):
        """t: one time, or one per word. style wide | heavy | tall. color '' white, 'blue' gradient, 'ink' for white scenes."""
        words = text.upper().split(); times = t if isinstance(t, (list, tuple)) else [t + 2.4 * FR * k for k in range(len(words))]
        if len(times) != len(words): raise SystemExit(f"STOP: '{text}' has {len(words)} words and {len(times)} times")
        fnt, tr = {"wide": ("EchoLead", -.045), "heavy": ("EchoHeavy", -.06)}[style]; em = width(text.upper(), fnt, tr); size = min(size or 999, widest / em); i = self._id("l"); L = em * size; x = 540 - L / 2; bw = ""
        sp = '<span class="w">' + '</span> <span class="w">'.join(words) + "</span>"
        if color == "ink":                      # one gradient across the whole line, whatever word it is
            sp, xx = "", 0
            for w in words: sp += f'<span class="w" style="background-position:{-xx:.0f}px 0">{w}</span> '; xx += (width(w + " ", fnt, tr)) * size
            bw = f";--bw:{L:.0f}px"
        self.h[layer] += f'<div class="lead {style} {color}" id="{i}" style="top:{y}px;font-size:{size:.1f}px{bw}" data-layout-allow-overlap>{sp}</div>'
        if flicker:
            self.h[layer] += f'<svg class="rows" id="{i}t" viewBox="0 0 1080 1920" style="filter:drop-shadow(0 0 14px #19e3e0)" data-layout-allow-overflow><path fill="none" stroke="#19d6ef" stroke-width="2.5" d="{outline(odd_caps(text), "Tinos-BoldItalic", x - 40, y + size * .06, L + 80, size * .8, 0)}"/></svg>'
            times = [times[0]] * len(words); self.do(f'tl.set("#{i} .w",{{opacity:1}},0);flick("#{i}","#{i}t",{times[0]:.4f});'); self.sound("buzz", times[0], .2)
        else: self.do(f'on("#{i}",{min(times):.4f});drop("#{i}",{json.dumps([round(q, 4) for q in times])});')
        self.do(f'off("#{i}",{end:.4f});')
        if layer == "front": self.boxes.append((text, [x, y + size * .12, L, size * .74], min(times), end))
        return i, size

    def tall(self, text, t, end, y, h=120, w=None, enter="glow", flicker=False, color="#fff"):
        """One line of the tall type in front (above the head). enter glow | wipe"""
        w = w or min(860, echo_tall.units(text, echo_tall.OPEN) * h / 640); return self._tall(text, t, end, y, h, w, enter)
    def _tall(self, text, t, end, y, h, w, enter):
        self.boxes.append((text, [540 - w / 2, y, w, h], t, end)); keep = self.h["rows"]; self.h["rows"] = ""
        i = self.headline([text], t, end, y=y, heights=(h,), enter=enter, x=540 - w / 2, w=w, dim=0, sound=False, counter=echo_tall.OPEN); self.h["front"] += self.h["rows"]; self.h["rows"] = keep; self.sound("boom" if enter == "glow" else "swish1", t, .4 if enter == "glow" else .18); return i

    # ----- labels and stickers
    def _layer(self, t): return "full" if any(a <= t < b for a, b in self.away) else "front"     # over a full-screen scene, call it after the scene
    def sticker(self, ch, x, y, w, t, end, rot=-8, layer=None):
        layer = layer or self._layer(t)
        i = self._id("s"); self.h[layer] += f'<div class="stk" id="{i}" style="left:{x}px;top:{y}px;width:{w}px" data-layout-allow-overlap><img src="{emoji(ch)}" alt=""></div>'
        self.do(f'softIn("#{i}",{t:.4f},{rot});off("#{i}",{end:.4f});'); self.boxes.append(("sticker " + ch, [x, y, w, w], t, end)) if layer != "rows" else 0; self.sound("pop2", t, .2)

    def label(self, kind, text, x, y, t, end, size=40, icon="", w=None, rot=0, pad=(24, 16), sound=True):
        """kind: corner (blue, green dots) | sticker (white, tilted) | finder (navy, camera brackets) | glass (dark, dragged in by a hand)"""
        i = self._id("p"); em = width(text, "EchoHeavy" if kind == "corner" else "EchoText", -.03 if kind == "corner" else 0); W = w or em * size + 2 * pad[0] + (size * 1.46 if icon else 0); H = size * 1.18 + 2 * pad[1]
        inner = (f'<img src="{emoji(icon)}" alt="">' if icon else "") + f"<span>{text}</span>" + ("<i></i>" * 4 if kind in ("corner", "finder") else "") + (f'<img class="hand" src="{emoji("🖐️")}" alt="">' if kind == "glass" else "")
        self.h[self._layer(t)] += f'<div class="pop {kind}" id="{i}" style="left:{x}px;top:{y}px;width:{W:.0f}px;height:{H:.0f}px;font-size:{size}px" data-layout-allow-overlap data-layout-allow-overflow>{inner}</div>'
        self.do({"corner": f'burstIn("#{i}",{t:.4f});', "glass": f'dragIn("#{i}",{t:.4f},{-1 if x + W / 2 < 540 else 1});'}.get(kind, f'softIn("#{i}",{t:.4f},{rot});') + f'off("#{i}",{end:.4f});')
        if sound: self.sound({"corner": "tick1", "glass": "swish2"}.get(kind, "pop1"), t + (FR if kind == "corner" else 0), .34)
        self.boxes.append((text, [x, y, W, H], t, end)); return W, H

    def card(self, title, note, values, x, y, w, t, end, every=1):
        """White card whose number changes on every frame (or every n-th)."""
        i = self._id("k"); n = min(92, (w - 84) / max(width(v, "EchoHeavy", -.05) for v in values)); self.h[self._layer(t)] += f'<div class="card" id="{i}" style="left:{x}px;top:{y}px;width:{w}px" data-layout-allow-overlap><div class="t"><span>{title}</span><em>{note}</em></div><div class="n" id="{i}n" style="font-size:{n:.0f}px">{values[0]}</div></div>'
        self.do(f'softIn("#{i}",{t:.4f});count("#{i}n",{json.dumps(values)},{t:.4f},{every});off("#{i}",{end:.4f});'); self.boxes.append((title, [x, y, w, 190], t, end)); self.sound("pop1", t, .3)

    # ----- changes
    def blur_cut(self, t): self.do(f"blurCut({t:.4f});"); self.sound("whoosh_soft", t - .30, .2)
    def line_cut(self, t, way="v"): self.do(f'lineCut({t:.4f},"{way}");'); self.sound("lines", t - .07, .4)
    def flash_cut(self, t): self.do(f"flashCut({t:.4f});"); self.sound("shutter", t, .32); self.sound("boom", t, .7)
    def tint(self, t, color="rd", v=.2): self.do(f'steps(".tint.{color}","opacity",{t:.4f},[[0,{v}],[1,{v * .35:.3f}],[2,{v * .2:.3f}],[3,0]]);'); self.sound("boom", t, .8)

    # ----- full-screen scenes
    def orbit(self, t, end, nodes, lit=None, lit_at=None, cy=900, r=350, scale=.43):
        """White page. The speaker shrinks into the middle circle and the people round them drift. nodes: [(label, icon, colour), ...]"""
        i = self._id("o"); n = len(nodes); f = self.plan["face"]; import math; N = ""
        for k, (lab, ic, col) in enumerate(nodes):
            a = 2 * math.pi * k / n - 1.9; X, Y = 540 + r * math.cos(a), cy + r * math.sin(a); N += f'<div class="node" id="{i}n{k}" style="left:{X:.0f}px;top:{Y:.0f}px"><div class="d" style="background:{col}">{ICON[ic]}</div><b>{lab}</b></div>'
        rings = "".join(f'<circle cx="540" cy="{cy}" r="{q}" fill="none" stroke="#d9dbe0" stroke-width="{w}" opacity="{o}"/>' for q, w, o in ((188, 3, 1), (290, 2.5, .8), (430, 2.5, .8), (560, 2, .5)))
        self.h["under"] += f'<div class="scene orbit" id="{i}" data-layout-allow-overflow data-layout-allow-overlap><svg viewBox="0 0 1080 1920">{rings}</svg><div class="spin" id="{i}s" style="transform-origin:540px {cy}px">{N}</div></div>'
        self.do(f'show("#{i}",{t:.4f},{end:.4f});shrink({t:.4f},{{cx:540,cy:{cy},w:296,h:296,r:148,scale:{scale},fx:{f["cx"]},fy:{f["cy"]}}});unshrink({end:.4f});off("#vig",{t:.4f});on("#vig",{end:.4f});')
        self.do(f'tl.fromTo("#{i}s",{{rotation:34,scale:1.3}},{{rotation:0,scale:1,duration:.75,ease:"power3.out",...IN}},fr({t:.4f})).to("#{i}s",{{rotation:-9,duration:{max(.1, end - t - .75):.3f},ease:"none"}},fr({t:.4f})+.75);')
        self.do(f'tl.fromTo("#{i} .node",{{rotation:-34}},{{rotation:0,duration:.75,ease:"power3.out",...IN}},fr({t:.4f})).to("#{i} .node",{{rotation:9,duration:{max(.1, end - t - .75):.3f},ease:"none"}},fr({t:.4f})+.75);')
        if lit is not None: self.do(f'tl.fromTo("#{i}n{lit} .d",{{scale:1}},{{scale:1.34,duration:.3,ease:"back.out(2)",immediateRender:false}},{lit_at:.4f}).fromTo("#{i}n{lit} .d",{{boxShadow:"0 0 0 0px rgba(30,190,110,.55)"}},{{boxShadow:"0 0 0 46px rgba(30,190,110,0)",duration:.55,repeat:1,immediateRender:false}},{lit_at:.4f});'); self.sound("ring", lit_at, .3)
        self.sound("whoosh_soft", t - .1, .26); self.away.append((t, end)); return i

    def full(self, html, t, end, cls="dark"):
        i = self._id("f"); self.h["full"] += f'<div class="scene {cls}" id="{i}" data-layout-allow-overflow data-layout-allow-overlap>{html}</div>'; self.do(f'show("#{i}",{t:.4f},{end:.4f});'); self.away.append((t, end)); return i

    def phone(self, screen, t, end, clock="3:41"):
        """A phone rising out of the dark, tilted, squaring up, then a slow push in. `screen` is its markup."""
        i = self.full(f'<div class="phone"><div class="scr">{screen}</div><div class="bar"><span>{clock}</span><span>5G</span></div><div class="isl"></div></div>', t, end)
        self.do(f'tl.fromTo("#{i} .phone",{{rotation:-8,y:120,x:-46,scale:.93}},{{rotation:0,y:0,x:0,scale:.97,duration:.8,ease:"power3.out",...IN}},fr({t:.4f})).to("#{i} .phone",{{scale:1,duration:{max(.1, end - t - .8):.3f},ease:"none"}},fr({t:.4f})+.8);'); return i

    def panels(self, items, t, end, dim_at=None, bar=None, bar_label="", every=2):
        """White page, three titled dark cards (title, markup). At dim_at the page greys and blurs and a blue bar wipes across with a running number (bar: list of strings)."""
        H = "".join(f'<div class="pan" style="top:{278 + 444 * k}px"><h4>{a}</h4><div class="b">{b}</div></div>' for k, (a, b) in enumerate(items))
        i = self.full(f'<div class="pw" id="{""}">{H}</div>'.replace(' id=""', "") + '<div class="dimmer"></div>' + (f'<div class="bluebar"><div class="s">{bar_label}</div><div class="n">{bar[0]}</div></div>' if bar else ""), t, end, "panels")
        self.do(f'tl.fromTo("#{i} .pw",{{scale:1.05}},{{scale:1,duration:{end - t:.3f},ease:"none",transformOrigin:"540px 900px",...IN}},fr({t:.4f}));tl.fromTo("#{i} .pan",{{y:34}},{{y:0,duration:.45,stagger:.05,ease:"power3.out",...IN}},fr({t:.4f}));')
        if bar:
            d = dim_at; self.do(f'tl.fromTo("#{i} .dimmer",{{opacity:0}},{{opacity:.5,duration:.3,...IN}},fr({d:.4f})).fromTo("#{i} .pw",{{filter:"blur(0px)"}},{{filter:"blur(5px)",duration:.3,immediateRender:false}},fr({d:.4f}));tl.fromTo("#{i} .bluebar",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.34,ease:"power2.inOut",...IN}},fr({d:.4f}));count("#{i} .bluebar .n",{json.dumps(bar)},{d:.4f},{every});'); self.sound("swish1", d, .28)
        return i

    def call(self, t, end, top, name, who="Lead"):
        """A video call. The speaker shrinks into the lower tile; `top` is the upper tile's markup (a real picture or a plain avatar)."""
        i = self._id("c"); f = self.plan["face"]; c = "".join(f'<div class="{k}">{ICON[v]}</div>' for k, v in (("", "mic"), ("", "cam"), ("", "more"), ("end", "phone")))
        self.h["under"] += f'<div class="scene callw" id="{i}" data-layout-allow-overflow data-layout-allow-overlap><div class="tile" style="top:300px">{top}<div class="tag2">{who}</div></div><div class="ctl">{c}</div></div>'
        self.h["full"] += f'<div class="lead wide" id="{i}n" style="top:1392px;left:222px;width:auto;font-size:42px;font-family:EchoText;letter-spacing:-.03em">{name}</div>'
        self.do(f'show("#{i}",{t:.4f},{end:.4f});shrink({t:.4f},{{cx:540,cy:1170,w:700,h:560,r:40,scale:.68,fv:.46,fx:{f["cx"]},fy:{f["cy"]}}},.7);unshrink({end:.4f});off("#vig",{t:.4f});on("#vig",{end:.4f});on("#{i}n",{t + .4:.4f});off("#{i}n",{end:.4f});tl.fromTo("#{i} .ctl div",{{y:46,opacity:0}},{{y:0,opacity:1,duration:.24,stagger:.07,...IN}},fr({t:.4f})+.3);')
        self.sound("whoosh_soft", t - .1, .26); self.away.append((t, end)); return i
