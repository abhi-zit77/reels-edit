"""A 9:16 "raw vs. edited" reel of a finished film: the edit, the raw clip greyed and tilted behind it, and a mock
editing timeline built from the film's own page (its scenes, burns, words, voice, music and sounds) with a playhead.

    before_after.py <run_dir> [--hook "One podcast answer, edited"] [--mark edited] [--cta "Full episode on the channel"] [--icon mark.svg] [--draft]

--hook   the line at the top (default "Raw vs. edited"). Keep it true. --mark colours one word of it in the accent.
--cta    a second, smaller line under the hook. Only when asked for, and only if it is true.
--icon   a small SVG placed before the marked word (a logo).
Colours and the title font come from look.json "reel": {"bg","ink","sub","accent"}.  Writes renders/before-after.mp4.
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import argparse, html, json, pathlib, re, shutil, subprocess, sys
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("run"); ap.add_argument("--hook", default="Raw vs. edited"); ap.add_argument("--mark"); ap.add_argument("--cta"); ap.add_argument("--icon")
ap.add_argument("--ffmpeg", default="ffmpeg"); ap.add_argument("--hf", default="hyperframes@0.10.41"); ap.add_argument("--draft", action="store_true")
a = ap.parse_args()
REPO = pathlib.Path(__file__).resolve().parent.parent; d = pathlib.Path(a.run).resolve(); FF = a.ffmpeg
def sh(*c): r = subprocess.run([str(x) for x in c], capture_output=True, text=True); (r.returncode and (print(r.stderr[-2500:]), sys.exit("!! failed: " + " ".join(str(x) for x in c[:4])))); return r
final = d / "renders" / "final.mp4"
if not final.exists(): sys.exit("!! render the film first: python3 clip.py render")
page = (d / "index.html").read_text(); FILM = json.loads(re.search(r"window\.FILM = (\{.*?\});\n", page)[1]); D = FILM["end"]; fps = FILM["fps"]
look = json.loads((d / "look.json").read_text()); th = {"bg": "#101114", "ink": "#F2F2EF", "sub": "#8a8d94", "accent": "#ff6a1f", **look.get("reel", {})}
wide = FILM["W"] > FILM["H"]; W, H = 1080, 1920
ba = d / "ba"; shutil.rmtree(ba, ignore_errors=True); (ba / "assets").mkdir(parents=True)

# ---- layout: everything inside the phone-safe area (x 100-980, y 270-1590)
HOOK_Y, hook_px = 282, min(66, int(880 / (0.5 * max(8, len(a.hook) + (2 if a.icon else 0)))))
cta_txt = a.cta or ""; cta_px = min(46, int(880 / (0.47 * max(8, len(cta_txt)))))
top = HOOK_Y + hook_px + 22 + ((cta_px + 22) if a.cta else 0) + 62
if wide: ew, eh = 880, 496; ex, ey = 100, top; rw, rh = 548, 308; rcx, rcy = 392, ey + eh + 104; rot = -4; r_e, r_r = 26, 20
else: eh = 1296 - top; ew = round(eh * 9 / 16); ex, ey = 980 - ew, top; rh = round(eh * 0.7); rw = round(rh * 9 / 16); rcx, rcy = ex - rw * 0.28, ey + eh - rh * 0.46; rot = -5; r_e, r_r = 30, 24
ew, eh, rw, rh = [int(v) // 2 * 2 for v in (ew, eh, rw, rh)]      # x264 wants even sizes
PANEL_Y0 = (rcy + rh / 2 + 30) if wide else (ey + eh + 34); PX0, PX1, TX0, TX1 = 60, 1020, 150, 996; RULER_Y = PANEL_Y0 + 20; LANE_Y0 = RULER_Y + 38; LANE_H, GAP = 36, 7
tx = lambda t: TX0 + (TX1 - TX0) * min(max(t, 0), D) / D

# ---- the two pictures and the sound
sh(FF, "-v", "error", "-y", "-i", final, "-an", "-vf", f"scale={ew}:{eh}:flags=lanczos,setsar=1,fps={fps},format=yuv420p", "-c:v", "libx264", "-crf", "15", "-g", "12", ba / "assets" / "edit.mp4")
src = d / "work" / "src.mp4"; sw, shh = [int(x) for x in sh("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", src).stdout.strip().split(",")[:2]]
crop = ""
if abs(sw / shh - rw / rh) > 0.02:      # the raw clip is shown in the film's own shape, centred on the same point as the film's footage
    px = float((re.search(r"--plate-pos:([\d.]+)%", page) or [0, 50])[1]) / 100; cw = round(shh * rw / rh); crop = f"crop={cw}:{shh}:{round((sw - cw) * px)}:0,"
sh(FF, "-v", "error", "-y", "-i", src, "-an", "-t", D, "-vf", f"{crop}scale={rw}:{rh}:flags=lanczos,setsar=1,eq=saturation=0.18:contrast=0.74:brightness=0.035:gamma=1.08,fps={fps},format=yuv420p", "-c:v", "libx264", "-crf", "17", "-g", "12", ba / "assets" / "raw.mp4")
sh(FF, "-v", "error", "-y", "-i", final, "-vn", "-ar", "48000", "-ac", "2", ba / "assets" / "edit.wav")
shutil.copy(REPO / "assets" / "fonts" / "InterTight-Variable.ttf", ba / "assets" / "InterTight-Variable.ttf")
icon = ""
if a.icon: shutil.copy(a.icon, ba / "assets" / "mark.svg"); icon = '<img src="assets/mark.svg" alt="" style="height:.82em;vertical-align:-.08em;margin-right:.16em">'

# ---- the timeline, read from the film's page
attrs = lambda tag: dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
lanes = {"Text": [], "FX": [], "Graphics": [], "Video": [], "SFX": []}; waves = {"Voice": [], "Music": []}
cuts = [0] + [m["t"] for m in FILM["moves"]] + [D]
for s, (t0, t1) in zip(FILM["scenes"], zip(cuts, cuts[1:])): lanes["Graphics" if s["ground"] else "Video"].append((t0, t1 - t0))
for m in re.finditer(r"<(video|audio)\b[^>]*>", page):
    t = attrs(m[0])
    if "clip" not in t.get("class", "").split() or "data-start" not in t: continue
    s0, dd = float(t["data-start"]), float(t.get("data-duration", 0)); p = t.get("src", "")
    if m[1] == "video":
        if "burn" in t.get("class", "") or "burn" in p: lanes["FX"].append((s0, dd))
    elif t.get("id") == "vo": waves["Voice"].append((s0, dd, d / p))
    elif t.get("id") == "mu": waves["Music"].append((s0, dd, d / p))
    else: lanes["SFX"].append((s0, dd))
lanes["Text"] = [(float(t), max(0.35, float(dd))) for t, dd in re.findall(r'class="ink[^"]*" data-t="([\d.]+)" data-d="([\d.]+)"', page)] + [(float(t), 0.45) for t in re.findall(r'class="rw" data-t="([\d.]+)"', page)]
def envelope(path, dur, cols):
    x = np.frombuffer(subprocess.run([FF, "-v", "error", "-t", str(dur), "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True).stdout, dtype=np.int16).astype(np.float32) / 32768
    if not len(x) or cols <= 0: return np.zeros(max(cols, 1))
    e = np.linspace(0, len(x), cols + 1).astype(int); return np.array([np.sqrt(np.mean(x[i:j] ** 2)) if j > i else 0 for i, j in zip(e[:-1], e[1:])])
def clip(x0, x1, y, fill, band):
    w = max(x1 - x0, 3); return (f'<rect x="{x0:.1f}" y="{y + 2}" width="{w:.1f}" height="{LANE_H - 4}" rx="4" fill="{fill}"/><rect x="{x0:.1f}" y="{y + 2}" width="{w:.1f}" height="7" rx="4" fill="{band}"/>'
                                 f'<rect x="{x0:.1f}" y="{y + 2}" width="{w:.1f}" height="{LANE_H - 4}" rx="4" fill="none" stroke="#000" stroke-opacity=".35"/>')
COL = {"Text": ("#c75f96", "#e892bf"), "FX": ("#e0661f", "#ff9a5c"), "Graphics": ("#7d6be0", "#a99cf5"), "Video": ("#4f6fd6", "#86a0f4"), "SFX": ("#2f9e63", "#62c98e"), "Voice": ("#2f9e63", "#62c98e"), "Music": ("#1f8a72", "#4fbfa5")}
order = [n for n in ("Text", "FX", "Graphics", "Video") if lanes[n]] + [n for n in ("Voice", "Music") if waves[n]] + (["SFX"] if lanes["SFX"] else [])
svg = [f'<line x1="{TX0}" y1="{RULER_Y + 22}" x2="{TX1}" y2="{RULER_Y + 22}" stroke="#2c303c" stroke-width="2"/>']
for s in range(0, int(D) + 1):
    x = tx(s); big = s % 5 == 0; svg.append(f'<line x1="{x:.1f}" y1="{RULER_Y + (6 if big else 13)}" x2="{x:.1f}" y2="{RULER_Y + 22}" stroke="#3a3f4e" stroke-width="2"/>' + (f'<text x="{x + 6:.1f}" y="{RULER_Y + 14}" class="tc">0:{s:02d}</text>' if big else ""))
nv = sum(1 for n in order if n in ("Text", "FX", "Graphics", "Video")); vi, ai = nv, 0
for i, name in enumerate(order):
    y = LANE_Y0 + i * (LANE_H + GAP)
    if name in ("Text", "FX", "Graphics", "Video"): lab = f"V{vi}"; vi -= 1
    else: ai += 1; lab = f"A{ai}"
    svg.append(f'<rect x="{TX0}" y="{y}" width="{TX1 - TX0}" height="{LANE_H}" rx="3" fill="#1b1e26"/><rect x="{PX0 + 16}" y="{y}" width="62" height="{LANE_H}" rx="4" fill="#222632"/><text x="{PX0 + 32}" y="{y + LANE_H / 2 + 6}" class="ln">{lab}</text>')
    if name in waves:
        for s0, dd, path in waves[name]:
            x0, x1 = tx(s0), tx(s0 + dd); svg.append(clip(x0 + 1, x1 - 1, y, *COL[name])); env = envelope(path, dd, int((x1 - x0) / 3))
            if env.max() > 0: env = env / np.percentile(env, 99.5)
            cy = y + LANE_H / 2 + 3; svg.append('<path d="' + " ".join(f"M{x0 + k * 3 + 2:.1f} {cy - max(1, min(1, e) * (LANE_H - 16) / 2):.1f}V{cy + max(1, min(1, e) * (LANE_H - 16) / 2):.1f}" for k, e in enumerate(env)) + '" stroke="#dcf8e8" stroke-opacity=".9" stroke-width="1.8" stroke-linecap="round"/>')
    else:
        for s0, dd in sorted(lanes[name]):
            x0 = tx(s0); svg.append(clip(x0 + (1 if name in ("Video", "Graphics") else 0), max(tx(s0 + dd) - 1, x0 + 5), y, *COL[name]))
PB = LANE_Y0 + len(order) * (LANE_H + GAP) + 14
if PB > 1600: print(f"note: the timeline ends at y {PB:.0f}, under the app's buttons on a phone; a shorter hook or no CTA gives it room")

# ---- the page
rgb = lambda h: ",".join(str(int(h.lstrip("#")[i:i + 2], 16)) for i in (0, 2, 4)); light = sum(int(th["bg"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) > 382
hook = html.escape(a.hook)
if a.mark and a.mark in a.hook: hook = hook.replace(html.escape(a.mark), f'{icon}<span style="color:{th["accent"]}">{html.escape(a.mark)}</span>', 1)
cta = f'<div id="cta" style="position:absolute;left:100px;width:880px;top:{HOOK_Y + hook_px + 22}px;text-align:center;white-space:nowrap;font-size:{cta_px}px;font-weight:500;letter-spacing:-.5px;line-height:1.2;opacity:0">{html.escape(a.cta)}</div>' if a.cta else ""
ecx, ecy = ex + ew / 2, ey + eh / 2
out = f'''<!doctype html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width={W}, height={H}">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>@font-face{{font-family:ITightBA;src:url(assets/InterTight-Variable.ttf);font-weight:100 900}}
*{{box-sizing:border-box;margin:0;padding:0}} html,body{{width:{W}px;height:{H}px;overflow:hidden;background:{th["bg"]}}}
#root{{position:relative;width:{W}px;height:{H}px;overflow:hidden;background:{th["bg"]};color:{th["ink"]};font-family:ITightBA}}
.abs{{position:absolute}} svg{{position:absolute;left:0;top:0}} .tc{{font:600 15px ITightBA;fill:#6b7285}} .ln{{font:700 17px ITightBA;fill:#8a91a3}} video{{display:block;width:100%;height:100%;object-fit:cover}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{D}" data-width="{W}" data-height="{H}">
<div class="abs" data-layout-allow-overflow style="inset:0;background:radial-gradient(560px 700px at {ecx}px {ecy}px,rgba({rgb(th["accent"])},{.18 if light else .26}),transparent 72%),radial-gradient(420px 420px at 120px 1180px,rgba({rgb(th["accent"])},{.07 if light else .11}),transparent 70%)"></div>
<div class="abs" style="inset:0;background-image:linear-gradient(rgba({rgb(th["ink"])},{.09 if light else .07}) 1px,transparent 1px),linear-gradient(90deg,rgba({rgb(th["ink"])},{.09 if light else .07}) 1px,transparent 1px),radial-gradient(circle,rgba({rgb(th["ink"])},{.34 if light else .26}) 1.6px,transparent 2.2px);background-size:120px 120px,120px 120px,30px 30px;background-position:0 0,0 0,15px 15px;-webkit-mask-image:linear-gradient(#000 0%,#000 80%,transparent 100%)"></div>
<svg width="{W}" height="{H}"><circle cx="{ecx - 40}" cy="{ecy}" r="560" fill="none" stroke="rgba({rgb(th["ink"])},.18)" stroke-width="1.5"/><circle cx="{ecx - 40}" cy="{ecy}" r="700" fill="none" stroke="rgba({rgb(th["ink"])},.13)" stroke-width="1.5" stroke-dasharray="3 9"/></svg>
<div class="abs" style="left:{PX0}px;width:{PX1 - PX0}px;top:{PANEL_Y0}px;height:{PB - PANEL_Y0}px;border-radius:22px;background:#14161c;box-shadow:0 20px 60px rgba(0,0,0,.35),inset 0 0 0 1px rgba(255,255,255,.06)"></div>
<svg width="{W}" height="{H}">{"".join(svg)}</svg>
<div class="abs" id="dim" style="left:{TX0}px;top:{RULER_Y - 6}px;width:{TX1 - TX0}px;height:{PB - RULER_Y - 4}px;background:rgba(20,22,28,.55)"></div>
<div class="abs" id="ph" style="left:{TX0 - 9}px;top:{RULER_Y - 10}px;width:17px;height:{PB - RULER_Y}px"><div class="abs" style="left:7px;top:6px;width:3px;bottom:6px;background:#2f8cff;border-radius:2px"></div><div class="abs" style="left:0;top:0;width:17px;height:17px;background:#2f8cff;border-radius:4px 4px 9px 9px"></div></div>
<div class="abs" style="left:100px;width:880px;top:{HOOK_Y}px;text-align:center;white-space:nowrap;line-height:1;font-size:{hook_px}px;font-weight:800;letter-spacing:-.03em">{hook}</div>
{cta}
<div class="abs" data-layout-allow-overflow style="left:{rcx - rw / 2}px;top:{rcy - rh / 2}px;width:{rw}px;height:{rh}px;transform:rotate({rot}deg)">
  <div class="abs" style="{f"left:{rw + 18}px;top:{rh / 2 - 4}px" if wide else "left:4px;top:-40px"};color:{th["sub"]};font-weight:600;font-size:26px">Raw</div>
  <div class="abs" style="inset:0;border-radius:{r_r}px;overflow:hidden;box-shadow:0 24px 60px rgba(0,0,0,.5)"><video id="raw" class="clip" src="assets/raw.mp4" muted playsinline data-start="0" data-duration="{D}" data-media-start="0" data-track-index="1"></video></div>
</div>
<div class="abs" style="left:{ex}px;top:{ey - 40}px;font-weight:600;font-size:28px">Edited</div>
<div class="abs" style="left:{ex}px;top:{ey}px;width:{ew}px;height:{eh}px;border-radius:{r_e}px;overflow:hidden;background:#000;box-shadow:0 30px 80px rgba(0,0,0,.6)"><video id="edit" class="clip" src="assets/edit.mp4" muted playsinline data-start="0" data-duration="{D}" data-media-start="0" data-track-index="2"></video></div>
<audio id="snd" class="clip" src="assets/edit.wav" data-start="0" data-duration="{D - 0.02:.3f}" data-track-index="10" data-volume="1"></audio>
</div>
<script>(function(){{const tl=gsap.timeline({{paused:true}});
tl.fromTo("#ph",{{x:0}},{{x:{TX1 - TX0},duration:{D},ease:"none"}},0);
tl.fromTo("#dim",{{scaleX:1}},{{scaleX:0,transformOrigin:"100% 50%",duration:{D},ease:"none"}},0);
{'tl.fromTo("#cta",{opacity:0,y:18},{opacity:1,y:0,duration:.5,ease:"power2.out"},.9);' if a.cta else ""}
tl.set({{}},{{}},{D});window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;}})();</script></body></html>'''
(ba / "index.html").write_text(out); (ba / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}, "media": {"autoProxy": True}})); (ba / "meta.json").write_text(json.dumps({"id": "ba", "name": "ba"}))
(d / "qa").mkdir(exist_ok=True); snap = d / "qa" / "ba_snap"; shutil.rmtree(snap, ignore_errors=True)
sh(*hf_argv(a.hf), "snapshot", ba, "--at", f"{D * 0.3:.2f},{D * 0.7:.2f}", "--no-end", "-o", snap)
ps = sorted(p for p in snap.glob("*.png") if "contact" not in p.name)
if ps: sh(FF, "-v", "error", "-y", "-i", ps[0], "-i", ps[-1], "-filter_complex", "[0][1]hstack,scale=1080:-2", "-q:v", "3", d / "qa" / "before-after.jpg")
sh(*hf_argv(a.hf), "render", ba, "-o", d / "renders" / "before-after.mp4", "-f", fps, "-q", "draft" if a.draft else "delivery", "--quiet")
