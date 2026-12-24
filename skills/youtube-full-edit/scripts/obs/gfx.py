"""gfx.py <work>: the small overlays under your camera square, as one transparent HyperFrames composition.

Every event (a fast-forward badge, a word counter chip, a GIF card) gets its own slot on the composition's
timeline; the final pass cuts each slot out of the render and lays it over the edit at the event's time. Writes
<work>/gfx/overlays/index.html and <work>/events.json (edit time, slot, duration, sound).
"""
import json, os, subprocess, sys

W = sys.argv[1]
import emap
from config import load, load_words, G, FFMPEG as FF, FFPROBE
CFG = load(W)

PROJ = f"{W}/gfx/overlays"
CW, CH = 480, 320                # canvas; sits at overlay_pos, e.g. centred under the camera square
POS = CFG["overlay_pos"]
WORD = CFG["counter"].strip().lower()
os.makedirs(f"{PROJ}/assets", exist_ok=True)
ws = load_words(W)

ev = []
# fast-forward badges: every sped-up segment
for sg in emap.SEGS:
    if sg["speed"] > 1:
        ev.append(dict(kind="badge", t=sg["f0"] / 30, d=sg["n"] / 30, speed=sg["speed"]))
# the word counter; hits under 7 s apart share one chip that keeps counting
hits = [emap.edit(w["s"], False) for w in ws if WORD and WORD in w["w"].lower()]
hits = [h for h in hits if h is not None]
groups = []
for n, h in enumerate(hits, 1):
    if groups and h - groups[-1][-1][1] < 7: groups[-1].append((n, h))
    else: groups.append([(n, h)])
for g in groups:
    t0 = g[0][1] - 0.04
    d = (g[-1][1] - t0) + 2.5
    nxt = [b["t"] for b in ev if b["kind"] == "badge" and t0 < b["t"] < t0 + d]
    if nxt: d = min(nxt) - 0.1 - t0         # never share the spot with a fast-forward badge
    ev.append(dict(kind="chip", t=t0, d=round(d, 3), counts=[n for n, _ in g], at=[round(h - t0, 3) for _, h in g]))
# GIF cards
for name, wi, d, hgt in CFG["gifs"]:
    ev.append(dict(kind="gif", t=emap.edit(ws[wi]["s"]) + 0.15, d=d, gif=name, h=hgt))
ev.sort(key=lambda e: e["t"])

# slots
if not ev: json.dump(dict(pos=POS, size=[CW, CH], D=0, events=[]), open(f"{W}/events.json", "w")); sys.exit("no badges, counters or GIFs in this edit: nothing to render")
slot = 0.0
for e in ev:
    e["slot"] = round(slot, 3)
    slot += e["d"] + 0.5
D = round(slot, 2)

# sounds (kinds from reference/sound.md, at quiet levels)
for e in ev:
    if e["kind"] == "badge": e["sfx"] = [[0.0, "swish", -35]]
    elif e["kind"] == "chip": e["sfx"] = [[0.0, "pop", -30]] + [[a, "tick", -31] for a in e["at"][1:]]
    else: e["sfx"] = [[0.0, "pop", -30]]

# GIFs: loop each one to its card length, sized for the card
for e in ev:
    if e["kind"] != "gif": continue
    src = f"{G}/_library/gifs/{e['gif']}.mp4"
    out = f"{PROJ}/assets/{e['gif']}.mp4"
    subprocess.run([FF, "-v", "error", "-y", "-stream_loop", "-1", "-i", src, "-t", f"{e['d'] + 0.2:.2f}",
                    "-vf", f"scale=-2:{e['h'] * 2}:flags=lanczos,format=yuv420p", "-an", "-c:v", "libx264", "-crf", "16",
                    "-r", "30", out], check=True)
    probe = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=width,height", "-of", "json", out],
                           capture_output=True, text=True, check=True)
    stream = json.loads(probe.stdout)["streams"][0]
    w, h = stream["width"], stream["height"]
    e["w"] = round(e["h"] * w / h)
    meta = json.load(open(f"{G}/_library/gifs/{e['gif']}.json"))
    e["credit"] = f"{meta['title']} ({meta['url']})"

FFWD = ('<svg class="ff" viewBox="0 0 34 20" width="34" height="20"><path class="a1" d="M1 1.5L15 10 1 18.5z"/>'
        '<path class="a2" d="M17 1.5L31 10 17 18.5z"/></svg>')
html, js = [], []
for k, e in enumerate(ev):
    a, d = e["slot"], e["d"]
    if e["kind"] == "badge":
        html.append(f'<div class="ev badge" id="e{k}"><div class="pill">{FFWD}<span class="sp">{e["speed"]}&times;</span>'
                    f'<span class="lb">fast-forward</span><div class="prog"><i id="p{k}"></i></div></div></div>')
        js.append(f'badge({k}, {a}, {d});')
    elif e["kind"] == "chip":
        c = e["counts"]
        nums = "".join(f"<b>&times;{n}</b>" for n in [c[0] - 1] + c) if c[0] > 1 else "".join(f"<b>&times;{n}</b>" for n in [""] + c)
        html.append(f'<div class="ev chip" id="e{k}"><div class="pill"><span class="cz">{WORD}</span>'
                    f'<span class="ct"><span class="roll" id="r{k}">{nums}</span></span></div></div>')
        js.append(f'chip({k}, {a}, {d}, {json.dumps(e["at"])});')
    else:
        x = (CW - e["w"]) / 2
        html.append(f'<div class="ev gif" id="e{k}" style="left:{x:.0f}px;top:22px;width:{e["w"]}px;height:{e["h"]}px">'
                    f'<video id="vg{k}" src="assets/{e["gif"]}.mp4" muted playsinline data-start="{a}" data-duration="{d}" '
                    f'data-track-index="{k + 1}"></video></div>')
        js.append(f'gif({k}, {a}, {d});')

page = f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@500;600;700;800&display=block" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{CW}px;height:{CH}px;overflow:hidden;background:transparent}}
#root{{position:relative;width:{CW}px;height:{CH}px;overflow:hidden;font-family:"Montserrat",sans-serif;color:#fff;-webkit-font-smoothing:antialiased}}
.ev{{position:absolute;opacity:0;visibility:hidden}}
.badge,.chip{{left:0;right:0;top:34px;display:flex;flex-direction:column;align-items:center}}
.pill{{position:relative;display:flex;align-items:center;gap:12px;height:60px;padding:0 24px;border-radius:30px;overflow:hidden;
  background:linear-gradient(165deg,rgba(255,255,255,.10),rgba(255,255,255,.03) 45%,rgba(255,255,255,.05)),rgba(14,14,18,.80);
  box-shadow:inset 0 0 0 1px rgba(255,255,255,.16),0 10px 30px rgba(0,0,0,.45),0 2px 6px rgba(0,0,0,.35)}}
.ff path{{fill:#FF6A13}}
.sp{{font-weight:800;font-size:30px;letter-spacing:-.02em;line-height:1}}
.lb{{font-weight:500;font-size:15px;letter-spacing:.04em;color:rgba(255,255,255,.62);text-transform:lowercase}}
.prog{{position:absolute;left:18px;right:18px;bottom:7px;height:3px;border-radius:2px;background:rgba(255,255,255,.12);overflow:hidden}}
.prog i{{display:block;height:100%;width:100%;background:#FF8A3D;transform-origin:0 50%;transform:scaleX(0)}}
.cz{{font-family:"Helvetica Neue", Helvetica, Arial, sans-serif;font-style:italic;font-size:40px;line-height:1;color:#FF8A3D;margin-top:-2px}}
.ct{{display:inline-block;height:34px;overflow:hidden}}
.roll{{display:flex;flex-direction:column}}
.roll b{{display:block;height:34px;line-height:34px;font-weight:800;font-size:31px;letter-spacing:-.02em;font-variant-numeric:tabular-nums}}
.gif{{border-radius:20px;overflow:hidden;box-shadow:0 0 0 1px rgba(255,255,255,.22),0 14px 36px rgba(0,0,0,.5),0 3px 8px rgba(0,0,0,.35)}}
.gif video{{width:100%;height:100%;object-fit:cover;display:block}}
</style></head>
<body><div id="root" data-composition-id="overlays" data-start="0" data-duration="{D}" data-width="{CW}" data-height="{CH}">
{chr(10).join(html)}
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
const $ = id => document.getElementById(id);
function show(k, a, d) {{ tl.set($("e" + k), {{ visibility: "visible" }}, a); tl.set($("e" + k), {{ visibility: "hidden" }}, a + d); }}
function badge(k, a, d) {{
  const e = $("e" + k); show(k, a, d);
  tl.fromTo(e, {{ opacity: 0, scale: .72, y: 10, filter: "blur(6px)" }}, {{ opacity: 1, scale: 1, y: 0, filter: "blur(0px)", duration: .32, ease: "back.out(2.2)", immediateRender: false }}, a);
  tl.fromTo($("p" + k), {{ scaleX: 0 }}, {{ scaleX: 1, duration: d, ease: "none", immediateRender: false }}, a);
  const arrows = e.querySelectorAll(".ff path");
  for (let t = a + .1; t < a + d - .3; t += .5) {{
    tl.fromTo(arrows[0], {{ opacity: .35 }}, {{ opacity: 1, duration: .2, immediateRender: false }}, t);
    tl.fromTo(arrows[1], {{ opacity: .35 }}, {{ opacity: 1, duration: .2, immediateRender: false }}, t + .12);
  }}
  tl.to(e, {{ opacity: 0, scale: .9, y: 6, duration: .24, ease: "power2.in" }}, a + d - .26);
}}
function chip(k, a, d, at) {{
  const e = $("e" + k), r = $("r" + k); show(k, a, d);
  tl.fromTo(e, {{ opacity: 0, scale: .6, rotation: -6, y: 14, filter: "blur(7px)" }}, {{ opacity: 1, scale: 1, rotation: -2.5, y: 0, filter: "blur(0px)", duration: .42, ease: "back.out(2.4)", immediateRender: false }}, a);
  at.forEach((t, i) => {{
    tl.to(r, {{ y: -34 * (i + 1), duration: .34, ease: "back.out(2)" }}, a + t + (i ? 0 : .14));
    if (i) tl.fromTo(e, {{ rotation: -2.5 }}, {{ keyframes: [{{ rotation: 3, duration: .06 }}, {{ rotation: -5, duration: .07 }}, {{ rotation: 2, duration: .07 }}, {{ rotation: -2.5, duration: .08 }}], immediateRender: false }}, a + t);
  }});
  tl.to(e, {{ opacity: 0, scale: .92, y: 8, filter: "blur(4px)", duration: .3, ease: "power2.in" }}, a + d - .32);
}}
function gif(k, a, d) {{
  const e = $("e" + k); show(k, a, d);
  tl.fromTo(e, {{ opacity: 0, scale: .55, rotation: -9, y: 30 }}, {{ opacity: 1, scale: 1, rotation: -3, y: 0, duration: .5, ease: "back.out(1.9)", immediateRender: false }}, a);
  tl.to(e, {{ opacity: 0, scale: .8, rotation: 4, y: 20, duration: .28, ease: "power2.in" }}, a + d - .3);
}}
{chr(10).join(js)}
tl.to({{}}, {{ duration: {D} }}, 0);
window.__timelines = window.__timelines || {{}};
window.__timelines["overlays"] = tl;
</script></body></html>
"""
open(f"{PROJ}/index.html", "w").write(page)
json.dump(dict(pos=POS, size=[CW, CH], D=D, events=ev), open(f"{W}/events.json", "w"), indent=1)
kinds = {}
for e in ev: kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
print(f"{len(ev)} events {kinds}, composition {D:.1f}s -> {PROJ}/index.html")
for e in ev:
    if e["kind"] != "badge": print(f"  {e['kind']:5} at {emap.fmt(e['t'])} for {e['d']:.2f}s  slot {e['slot']}  {e.get('counts', e.get('gif', ''))}")
