"""figures_template.py <work> <project>: the liquid glass figure edit as one worked example, 58 s, 1920x1080.

Every figure from reference/figures.md in one composition: chat to agent, two agent windows, one agent wired to its tools (the
only picture-in-picture), a live chart, a ranking, a map, a fork, a gauge, jargon that collapses, a line, a globe and a
waveform that follows the voice. For your video: copy this file, set D and the beat times in C to the words they belong
to, rewrite the copy, and keep only the figures that show something being said.

<project>/demo/base.mp4 is the base clip (render.swift). Until it exists a stand-in is drawn, so the example runs as it is.
Writes <work>/demo/plan.json (camera moves and SFX for render.swift) and <project>/demo/index.html.
Optional: <work>/voice_env.json {"t0", "fps", "v": [0..1]} for the waveform, else <work>/env.txt is used, else a made-up voice.
"""
import json, math, os, re, shutil, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts")]
from paths import LOGOS
from screenkit import Screen, kit as screen_kit
if len(sys.argv) < 3: sys.exit(__doc__)
SP, P = sys.argv[1], sys.argv[2]
D = 58.32                                     # length of this section, seconds. All times below are seconds from its start.


def voice_levels():
    """the speaker's loudness, 0 to 1, 30 values a second"""
    if os.path.exists(f"{SP}/voice_env.json"): return json.load(open(f"{SP}/voice_env.json"))
    if os.path.exists(f"{SP}/env.txt"):       # 10 ms dBFS values from the audio tool; fine when the base clip is uncut
        e = [float(x) for x in open(f"{SP}/env.txt") if x.strip()]
        return dict(t0=0, fps=30, v=[round(min(1, max(0, (max(e[int(k / .3):int(k / .3) + 3]) + 50) / 38)), 3) for k in range(int(len(e) * .3) - 1)])
    return dict(t0=0, fps=30, v=[round(abs(math.sin(k * .9) * math.sin(k * .23)) ** .7, 3) for k in range(int(D * 30))])


voice = voice_levels()
# Screenshots and screen recordings (reference/screens.md): (Screen, centre x, centre y).
# e.g. s = Screen("scr1", f"{SP}/screens/page.png", t0=33.7, t1=39.5, w=1040, h=640, url="example.com")
#      s.enter(33.6); s.zoom(34.5, find="headline", flat=True); s.highlight(35.7, find="the passage")
#      SCREENS.append((s, 1340, 520))
SCREENS = []
C = dict(
    D=D,
    v1=dict(i=1.72, arrow=2.57, agent=2.97, o=4.82),
    v2=dict(code=5.02, web=6.22, o=8.57),
    s=dict(s0=8.85, s1=23.07, hub=9.14, spokes=10.47,
           nodes=[13.32, 15.02, 17.42, 19.57, 21.54, None]),
    v4=dict(i=23.90, o=25.75),
    v5=dict(i=25.92, top=30.32, o=31.62),
    v6=dict(i=31.72, o=34.30),
    v7=dict(i=34.87, sw=37.45, o=37.95),
    v8=dict(i=38.12, caps=39.14, gauge=40.65, o=42.12),
    v9=dict(i=42.45, poof=44.00, o=44.47),
    v11=dict(i=47.00, o=49.55),
    v12=dict(i=49.90, o=56.25),
    v13=dict(i=56.33, mind=57.47),
    voice=dict(t0=voice["t0"], fps=voice["fps"], v=voice["v"]),
)

# ---------------- camera + SFX for the base footage (edit time) ----------------
zooms = [
    dict(t=0, s=1.0, dur=0), dict(t=1.438, s=1.12, dur=0),           # punch-in hides the jump cut
    dict(t=1.57, s=1.12, dur=1.1, x=0.05),                                    # slide right: room for the figure on the left
    dict(t=8.845, s=1.0, dur=0),                                              # cut into the PiP, wide
    dict(t=23.07, s=1.08, dur=1.0, x=0.045),                                   # grow back out of the PiP, still leaving room left
    dict(t=34.604, s=1.12, dur=0), dict(t=34.82, s=1.12, dur=1.0, x=-0.045),  # punch at the cut, then slide left for a figure on the right
    dict(t=42.345, s=1.0, dur=0),                                              # punch out wide at the next cut
    dict(t=44.77, s=1.10, dur=1.4),                                            # slow push-in: on the line that is the point
    dict(t=49.72, s=1.10, dur=1.2, x=-0.04),                                   # room for the globe on the right
    dict(t=56.07, s=1.10, dur=0.9, x=0.0),                                     # back to centre for the voice line
]
sfx = []
add = lambda t, k, g: sfx.append(dict(t=round(t, 3), kind=k, gain=g))
for t in (1.72, 5.02, 6.22, 23.90, 25.92, 34.87, 38.12, 49.90): add(t, "pop", -31)
add(2.97, "pop", -30)
for i in range(12): add(5.47 + i * .19, "tick", -40)
add(7.85, "tick", -33)
add(8.80, "whoosh", -28); add(9.14, "pop", -29); add(10.47, "swish", -32); add(23.02, "whoosh", -29)
for t in (13.32, 15.02, 17.42, 19.57, 21.54): add(t, "ding", -30)
for i in range(3): add(26.40 + i * .3, "tick", -36)
add(30.32, "ding", -29)
add(32.00, "pop", -29)
add(37.45, "tick", -31); add(37.52, "ding", -32)
for i in range(6): add(39.14 + i * .11, "tick", -38)
add(40.65, "swish", -31); add(41.47, "ding", -31)
for i in range(4): add(42.47 + i * .2, "tick", -39)
add(44.00, "swish", -31)
add(47.00, "pop", -34); add(56.33, "pop", -32)
for s_, _, _ in SCREENS: sfx.extend(dict(t=round(t, 3), kind=k, gain=g) for t, k, g in s_.sfx)
os.makedirs(f"{SP}/demo", exist_ok=True)
json.dump({"total": D, "sections": [], "zooms": zooms, "sfx": sorted(sfx, key=lambda e: e["t"]),
           "pip": {"x": 80, "y": 80, "w": 1120, "h": 630}, "card": {"x": 2400, "y": 92, "w": 1360, "h": 1900}},
          open(f"{SP}/demo/plan.json", "w"), indent=1)

def logo(name):
    """a real logo from the shared library (long-video-to-reels/scripts/fetch_logo.py), copied into the project; None if it isn't there"""
    src = f"{LOGOS}/{name}.svg"
    if not os.path.exists(src): return None
    os.makedirs(f"{P}/demo/assets/logos", exist_ok=True)
    shutil.copyfile(src, f"{P}/demo/assets/logos/{name}.svg")
    return f"assets/logos/{name}.svg"

TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="UTF-8" /><meta name="viewport" content="width=1920, height=1080" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=block" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1920px;height:1080px;overflow:hidden;background:#000}
#root{position:relative;width:1920px;height:1080px;overflow:hidden;font-family:"Montserrat",sans-serif;color:#fff;-webkit-font-smoothing:antialiased}
.abs{position:absolute}
.tx{font-family:"Montserrat",sans-serif;font-weight:600;letter-spacing:-.015em;text-shadow:0 2px 18px rgba(0,0,0,.55),0 1px 3px rgba(0,0,0,.45)}
.sf{font-family:"Helvetica Neue", Helvetica, Arial, sans-serif;font-style:italic;font-weight:400;color:#FF8A3D;text-shadow:0 2px 18px rgba(0,0,0,.5),0 1px 2px rgba(0,0,0,.35)}
.mut{color:rgba(255,255,255,.66)}
.mono{font-family:"JetBrains Mono",monospace}
.hd{white-space:nowrap;line-height:1}
.hd > span + span{margin-left:.24em}
.shade{position:absolute;pointer-events:none;border-radius:50%;background:radial-gradient(closest-side,rgba(0,0,0,.62),rgba(0,0,0,.35) 55%,rgba(0,0,0,0));filter:blur(18px)}
.lab{font-family:"Montserrat";font-weight:500;font-size:19px;letter-spacing:.02em;color:rgba(255,255,255,.72);text-shadow:0 1px 8px rgba(0,0,0,.5)}
.grp{position:absolute;opacity:0}
/* liquid glass, calmer: light blur, thin rim, no sheen */
.lg{position:absolute;isolation:isolate;overflow:hidden;--tint:.32;
  background:linear-gradient(165deg,rgba(255,255,255,.09),rgba(255,255,255,.025) 45%,rgba(255,255,255,.045)),rgba(16,16,20,var(--tint));
  -webkit-backdrop-filter:blur(14px) saturate(150%);backdrop-filter:blur(14px) saturate(150%);
  box-shadow:0 16px 40px rgba(0,0,0,.28),0 2px 6px rgba(0,0,0,.18),inset 0 1px 0 rgba(255,255,255,.22)}
.lg::before{content:"";position:absolute;inset:0;border-radius:inherit;padding:1px;pointer-events:none;
  background:linear-gradient(140deg,rgba(255,255,255,.42),rgba(255,255,255,.06) 35%,rgba(255,255,255,0) 60%,rgba(255,255,255,.12));
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}
.lg.dk{--tint:.45}
#frost{position:absolute;inset:-60px;opacity:0;filter:blur(46px) saturate(1.3) brightness(.48)}
#frost video{width:100%;height:100%;object-fit:cover}
#cam{position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden;border-radius:0;box-shadow:0 30px 80px rgba(0,0,0,.45)}
#cam video{width:100%;height:100%;object-fit:cover;display:block}
#camrim{position:absolute;inset:0;border-radius:inherit;opacity:0;pointer-events:none;box-shadow:inset 0 0 0 1px rgba(255,255,255,.22)}
#fade{position:absolute;inset:0;background:#000;pointer-events:none}
/* windows */
.tbar{height:46px;display:flex;align-items:center;gap:9px;padding:0 18px;border-bottom:1px solid rgba(255,255,255,.08)}
.tbar i{width:11px;height:11px;border-radius:50%;background:rgba(255,255,255,.22)}
.tbar .tl{margin-left:10px;font-size:16px;color:rgba(255,255,255,.75);display:flex;align-items:center;gap:9px}
.code{padding:14px 22px;font-size:21px;line-height:1.55;color:rgba(255,255,255,.88)}
.code .ln{opacity:0;white-space:nowrap}
.pr{color:#FF8A3D}.ok{color:#5BD08A}.dim{color:rgba(255,255,255,.5)}
.url{margin-left:12px;flex:1;height:28px;border-radius:14px;background:rgba(255,255,255,.07);display:flex;align-items:center;gap:8px;padding:0 12px;font-size:14px;color:rgba(255,255,255,.75)}
.blk{position:absolute;border-radius:8px;background:rgba(255,255,255,.10)}
.pc{position:absolute;width:132px;height:118px;border-radius:14px;background:rgba(255,255,255,.07);box-shadow:inset 0 0 0 1px rgba(255,255,255,.06)}
.pc b{position:absolute;left:14px;right:14px;top:12px;height:56px;border-radius:9px;background:rgba(255,255,255,.10)}
.pc s{position:absolute;left:14px;width:70px;bottom:18px;height:9px;border-radius:5px;background:rgba(255,255,255,.16)}
/* structure */
#struct{position:absolute;inset:0;opacity:0}
.spoke{position:absolute;height:2px;margin-top:-1px;transform-origin:0 50%;--on:0;
  background:linear-gradient(90deg,rgba(255,255,255,.10),rgba(255,255,255,calc(.24 + var(--on) * .3)))}
.pk{position:absolute;top:50%;width:10px;height:10px;margin:-5px 0 0 -5px;border-radius:50%;opacity:0;background:#FFB27A;box-shadow:0 0 12px 4px rgba(255,122,26,.6)}
.node{position:absolute;width:140px;opacity:0}
.tile{position:relative;width:140px;height:140px;border-radius:40px;display:flex;align-items:center;justify-content:center}
.tile img{width:72px;height:72px;object-fit:contain;filter:drop-shadow(0 4px 10px rgba(0,0,0,.35))}
.plus{font-size:52px;font-weight:300;color:rgba(255,255,255,.7)}
.nlab{position:absolute;left:-40px;width:220px;top:152px;text-align:center;font-weight:500;font-size:21px;color:rgba(255,255,255,.9);text-shadow:0 2px 10px rgba(0,0,0,.55)}
.nlab.up{top:-38px}
.hub{width:244px;height:244px;border-radius:70px;display:flex;flex-direction:column;gap:12px;align-items:center;justify-content:center;opacity:0}
.badge{position:absolute;right:-8px;top:-8px;min-width:34px;height:34px;padding:0 9px;border-radius:17px;background:#EA4335;font-weight:700;font-size:18px;display:flex;align-items:center;justify-content:center;opacity:0;box-shadow:0 4px 12px rgba(0,0,0,.35)}
.mini{position:absolute;opacity:0}
.cell{width:22px;height:14px;border-radius:3px;background:rgba(255,255,255,.12)}
/* charts and cards */
.live{display:inline-flex;align-items:center;gap:7px;font-size:15px;font-weight:600;color:#5BD08A;margin-left:12px}
.live i{width:8px;height:8px;border-radius:50%;background:#5BD08A;box-shadow:0 0 8px #5BD08A}
.row{position:absolute;left:24px;right:24px;height:64px;display:flex;align-items:center;gap:16px}
.rk{width:26px;font-weight:700;font-size:24px;color:rgba(255,255,255,.75)}
.ib{width:52px;height:52px;border-radius:16px;background:rgba(255,255,255,.07);display:flex;align-items:center;justify-content:center;flex:none}
.track{flex:1;height:12px;border-radius:6px;background:rgba(255,255,255,.08);position:relative;overflow:hidden}
.fill{position:absolute;left:0;top:0;bottom:0;border-radius:6px;background:rgba(255,255,255,.35);transform-origin:0 50%}
.top .fill{background:linear-gradient(90deg,#FF9B4D,#FF6A13);box-shadow:0 0 14px rgba(255,106,19,.5)}
.pill{font-size:14px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;padding:6px 12px;border-radius:12px;background:rgba(255,122,26,.18);color:#FFB27A;opacity:0}
.word{position:absolute;opacity:0;white-space:nowrap;font-weight:500;font-size:30px;color:rgba(255,255,255,.82);text-shadow:0 2px 14px rgba(0,0,0,.6)}
.word.sf{font-size:40px;color:rgba(255,190,140,.9)}
.oi{position:absolute;left:0;top:0;width:68px;height:68px;border-radius:50%;display:flex;align-items:center;justify-content:center}
.ctile{width:62px;height:62px;border-radius:18px;background:rgba(255,255,255,.06);display:flex;align-items:center;justify-content:center;color:rgba(255,255,255,.7);box-shadow:inset 0 0 0 1px rgba(255,255,255,.07)}
.capwrap{position:absolute;left:0;right:0;display:flex;justify-content:center;pointer-events:none}
.bar{width:6px;border-radius:3px;background:#fff;height:8px}
</style></head>
<body><div id="root" data-composition-id="demo" data-start="0" data-duration="__D__" data-width="1920" data-height="1080">
  <div id="frost"><video id="vfrost" src="base.mp4" muted playsinline data-start="__FS__" data-duration="__FD__" data-media-start="__FS__" data-track-index="0"></video></div>
  <div id="cam"><video id="vcam" src="base.mp4" muted playsinline data-start="0" data-duration="__D__" data-track-index="1"></video><div id="camrim"></div></div>

  <!-- V1: chat -> agent -->
  <div id="v1" class="grp" style="left:96px;top:270px;width:640px">
    <div id="v1h" class="hd"><span class="tx" style="font-size:42px">From answers</span> <span class="sf" style="font-size:66px">to actions</span></div>
    <div id="v1c" class="lg" style="position:relative;margin-top:16px;width:620px;height:262px;border-radius:30px">
      <div class="abs" style="left:46px;top:40px;width:150px;text-align:center">
        <svg width="132" height="112" viewBox="0 0 132 112" style="overflow:visible">
          <path d="M22 8h88a18 18 0 0118 18v40a18 18 0 01-18 18H58l-26 22v-22H22A18 18 0 014 66V26A18 18 0 0122 8z" fill="#4C8DFF" fill-opacity=".9"/>
          <circle class="v1d" cx="46" cy="46" r="7" fill="#fff"/><circle class="v1d" cx="66" cy="46" r="7" fill="#fff"/><circle class="v1d" cx="86" cy="46" r="7" fill="#fff"/>
        </svg>
        <div class="lab" style="margin-top:10px">Chatbot</div>
      </div>
      <svg class="abs" style="left:206px;top:72px;overflow:visible" width="190" height="60"><defs><linearGradient id="v1g" gradientUnits="userSpaceOnUse" x1="8" x2="170" y1="0" y2="0"><stop offset="0" stop-color="#4C8DFF"/><stop offset="1" stop-color="#FF7A1A"/></linearGradient></defs>
        <path id="v1ap" d="M8 30 H170" stroke="url(#v1g)" stroke-width="4" stroke-linecap="round" fill="none"/>
        <path id="v1ah" d="M158 18 L174 30 L158 42" stroke="#FF7A1A" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" fill="none" opacity="0"/></svg>
      <div id="v1agent" class="abs" style="left:398px;top:20px;width:200px;height:160px">
        <svg class="abs" style="left:0;top:0;overflow:visible" width="200" height="160"><ellipse cx="100" cy="80" rx="88" ry="32" fill="none" stroke="rgba(255,255,255,.18)" stroke-dasharray="4 7"/></svg>
        <div id="v1core" class="abs" style="left:58px;top:38px;width:84px;height:84px;border-radius:26px;background:linear-gradient(150deg,#FF9B4D,#FF6A13);box-shadow:0 8px 30px rgba(255,106,19,.45);display:flex;align-items:center;justify-content:center;z-index:2">
          <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#1a1209" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5l1.9 5.6 5.6 1.9-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.9z"/></svg></div>
        <div class="v1s abs" style="left:0;top:0;width:38px;height:38px;border-radius:12px;background:rgba(255,255,255,.92);display:flex;align-items:center;justify-content:center">__I_mail__</div>
        <div class="v1s abs" style="left:0;top:0;width:38px;height:38px;border-radius:12px;background:rgba(255,255,255,.92);display:flex;align-items:center;justify-content:center">__I_doc__</div>
        <div class="v1s abs" style="left:0;top:0;width:38px;height:38px;border-radius:12px;background:rgba(255,255,255,.92);display:flex;align-items:center;justify-content:center">__I_chart__</div>
      </div>
      <div class="lab abs" style="left:398px;top:204px;width:200px;text-align:center">Agent</div>
    </div>
  </div>

  <!-- V2: coding agent + browser agent -->
  <div id="v2" class="grp" style="left:0;top:0;width:1920px;height:1080px;opacity:1">
    <div id="v2al" class="abs tx" style="left:100px;top:198px;font-size:28px;opacity:0">Coding <span class="sf" style="font-size:40px">agent</span></div>
    <div id="v2a" class="lg dk" style="left:96px;top:244px;width:620px;height:276px;border-radius:22px;opacity:0">
      <div class="tbar"><i></i><i></i><i></i><div class="tl mono">__CLOGO__Claude Code</div></div>
      <div class="code mono">
        <div class="ln"><span class="pr">›</span> <span id="cq"></span></div>
        <div class="ln dim">⏺ Reading 12 files…</div>
        <div class="ln"><span class="ok">+</span> bookings/page.tsx</div>
        <div class="ln"><span class="ok">+</span> api/bookings/route.ts</div>
        <div class="ln"><span class="ok">✓</span> Tests passing · ready</div>
      </div>
    </div>
    <div id="v2bl" class="abs tx" style="left:100px;top:546px;font-size:28px;opacity:0">Browser <span class="sf" style="font-size:40px">agent</span></div>
    <div id="v2b" class="lg dk" style="left:96px;top:592px;width:620px;height:300px;border-radius:22px;opacity:0">
      <div class="tbar"><i></i><i></i><i></i><div class="url mono">__I_lock__<span id="burl"></span></div></div>
      <div class="blk" style="left:22px;top:66px;width:180px;height:16px"></div>
      <div class="blk" style="left:22px;top:92px;width:300px;height:10px;opacity:.6"></div>
      <div class="pc" style="left:22px;top:122px"><b></b><s></s></div>
      <div id="pc1" class="pc" style="left:166px;top:122px"><b></b><s></s></div>
      <div class="pc" style="left:310px;top:122px"><b></b><s></s></div>
      <div id="bbtn" class="abs" style="left:462px;top:206px;width:128px;height:36px;border-radius:18px;background:rgba(255,122,26,.85);font-size:15px;font-weight:700;color:#1a1209;display:flex;align-items:center;justify-content:center">Compare</div>
      <div id="ripple" class="abs" style="left:220px;top:160px;width:44px;height:44px;border-radius:50%;border:2px solid #FFB27A;opacity:0"></div>
      <svg id="cur" class="abs" style="left:540px;top:250px" width="26" height="30" viewBox="0 0 26 30"><path d="M3 2l18 13-8 1.6 4.6 9-3.6 1.8-4.6-9L3 23z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/></svg>
    </div>
  </div>

  <!-- structure: one cloud agent wired to the tools (the only PiP) -->
  <div id="struct">__SPOKES__
    <svg id="hring" class="abs" style="left:1092px;top:412px;opacity:0" width="296" height="296" viewBox="0 0 296 296"><circle cx="148" cy="148" r="142" fill="none" stroke="rgba(255,138,61,.35)" stroke-width="1.5" stroke-dasharray="3 9"/></svg>
    <div id="hub" class="lg hub" style="left:1118px;top:438px">
      <svg width="78" height="78" viewBox="0 0 24 24" fill="none" stroke="#FF8A3D" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M7 18.5h10.5a4 4 0 00.6-7.95A5.5 5.5 0 007.4 9.2 4.2 4.2 0 007 18.5z"/><path d="M12 12.2l.9 1.9 1.9.9-1.9.9-.9 1.9-.9-1.9-1.9-.9 1.9-.9z" fill="#FF8A3D" stroke="none"/></svg>
      <div style="font-weight:600;font-size:26px;text-shadow:0 2px 10px rgba(0,0,0,.45)">Cloud agent</div>
    </div>
    __NODES__
  </div>

  <!-- V4: a live chart -->
  <div id="v4" class="grp" style="left:96px;top:282px">
    <div class="hd"><span class="tx" style="font-size:42px">Morning</span> <span class="sf" style="font-size:66px">orders</span></div>
    <div class="lg" style="position:relative;margin-top:16px;width:580px;height:292px;border-radius:28px">
      <div class="abs" style="left:28px;top:24px;display:flex;align-items:center"><span class="tx" style="font-size:21px;font-weight:600">Your shop</span><span class="live"><i></i>Live</span></div>
      <div class="abs lab" style="right:28px;top:26px;display:flex;align-items:center;gap:6px;color:#5BD08A">__I_trend__ Trending up</div>
      <svg class="abs" style="left:26px;top:72px;overflow:visible" width="528" height="196">
        <defs><linearGradient id="v4fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FF7A1A" stop-opacity=".38"/><stop offset="1" stop-color="#FF7A1A" stop-opacity="0"/></linearGradient></defs>
        <g stroke="rgba(255,255,255,.07)"><path d="M0 40H528M0 95H528M0 150H528"/></g>
        <path id="v4area" d="M0 168 C 50 160, 80 150, 120 152 S 190 120, 230 128 S 300 100, 340 86 S 420 70, 450 48 S 500 24, 528 18 L528 196 L0 196 Z" fill="url(#v4fill)" opacity="0"/>
        <path id="v4line" d="M0 168 C 50 160, 80 150, 120 152 S 190 120, 230 128 S 300 100, 340 86 S 420 70, 450 48 S 500 24, 528 18" stroke="#FF8A3D" stroke-width="4" fill="none" stroke-linecap="round"/>
        <circle id="v4dot" cx="528" cy="18" r="8" fill="#FF8A3D" opacity="0"/><circle id="v4halo" cx="528" cy="18" r="8" fill="none" stroke="#FF8A3D" stroke-width="2" opacity="0"/>
      </svg>
    </div>
  </div>

  <!-- V5: best sellers -->
  <div id="v5" class="grp" style="left:96px;top:270px">
    <div class="hd"><span class="sf" style="font-size:66px">Best sellers</span> <span class="tx mut" style="font-size:30px">· Coffee beans</span></div>
    <div class="lg" style="position:relative;margin-top:16px;width:620px;height:318px;border-radius:28px">
      <div class="abs mono" style="left:26px;top:22px;font-size:16px;color:rgba(255,255,255,.55)">Counting this week<span id="v5dots"></span></div>
      <div id="r0" class="row top" style="top:62px"><span class="rk">1</span><span class="ib">__I_bean__</span><span class="track"><span class="fill" style="width:92%"></span></span><span id="v5pill" class="pill">Top seller</span></div>
      <div id="r1" class="row" style="top:142px"><span class="rk">2</span><span class="ib">__I_bag__</span><span class="track"><span class="fill" style="width:68%"></span></span></div>
      <div id="r2" class="row" style="top:222px"><span class="rk">3</span><span class="ib">__I_cup__</span><span class="track"><span class="fill" style="width:47%"></span></span></div>
    </div>
  </div>

  <!-- V6: near you -->
  <div id="v6" class="grp" style="left:96px;top:270px">
    <div class="hd"><span class="sf" style="font-size:66px">Near you</span> <span class="tx mut" style="font-size:30px">· what people ask for</span></div>
    <div class="lg" style="position:relative;margin-top:16px;width:600px;height:330px;border-radius:28px">
      <svg class="abs" style="left:0;top:0" width="600" height="330">
        <rect x="380" y="30" width="150" height="96" rx="14" fill="#34A853" fill-opacity=".10"/>
        <path d="M-10 250 C 120 210, 210 300, 330 260 S 520 190, 620 230" stroke="#4C8DFF" stroke-opacity=".22" stroke-width="20" fill="none"/>
        <g stroke="rgba(255,255,255,.13)" stroke-linecap="round" fill="none"><path d="M0 90H600M0 170H600M120 0V330M300 0V330M470 0V330" stroke-width="9"/><path d="M0 40H600M60 0V330M200 0V330M390 0V330M540 0V330M0 130H600" stroke-width="3.5"/></g>
        <g id="v6rings"><circle class="rr" cx="300" cy="170" r="30" fill="none" stroke="#FF7A1A" stroke-width="2" opacity="0"/><circle class="rr" cx="300" cy="170" r="30" fill="none" stroke="#FF7A1A" stroke-width="2" opacity="0"/><circle class="rr" cx="300" cy="170" r="30" fill="none" stroke="#FF7A1A" stroke-width="2" opacity="0"/></g>
        <g id="v6pin" opacity="0"><path d="M300 172 c-16 -22 -26 -34 -26 -48 a26 26 0 0 1 52 0 c0 14 -10 26 -26 48z" fill="#FF6A13"/><circle cx="300" cy="124" r="9" fill="#1a1209"/></g>
        __PEOPLE__
      </svg>
    </div>
  </div>

  <!-- V7: a fork -->
  <div id="v7" class="grp" style="left:1200px;top:240px;width:660px">
    <div class="shade" style="left:-60px;top:-50px;width:780px;height:520px"></div>
    <div style="position:relative;zoom:1.1">
    <svg width="620" height="330" style="overflow:visible">
      <path id="v7up" d="M170 140 C 270 140, 300 70, 410 70" stroke="rgba(255,255,255,.55)" stroke-width="3" fill="none"/>
      <path id="v7dn" d="M170 190 C 270 190, 300 262, 410 262" stroke="#FF7A1A" stroke-width="3" fill="none" opacity=".25"/>
      <g id="v7chip"><rect x="40" y="105" width="130" height="120" rx="26" fill="rgba(20,20,24,.55)" stroke="rgba(255,255,255,.35)"/>
        <g stroke="rgba(255,255,255,.35)" stroke-width="3"><path d="M70 95v10M105 95v10M140 95v10M70 225v10M105 225v10M140 225v10M30 140h10M30 190h10"/></g>
        <text x="105" y="180" text-anchor="middle" font-family="Montserrat" font-weight="700" font-size="42" fill="#fff">AI</text></g>
      <g id="v7chat"><path d="M428 40h96a14 14 0 0114 14v32a14 14 0 01-14 14h-52l-20 16v-16h-24a14 14 0 01-14-14V54a14 14 0 0114-14z" fill="#4C8DFF" fill-opacity=".85"/>
        <text x="478" y="77" text-anchor="middle" font-family="Montserrat" font-weight="600" font-size="17" fill="#fff">Chat</text></g>
      <g id="v7agent" opacity=".35"><rect x="418" y="226" width="120" height="72" rx="20" fill="url(#v7g)"/>
        <defs><linearGradient id="v7g" x1="0" x2="1"><stop offset="0" stop-color="#FF9B4D"/><stop offset="1" stop-color="#FF6A13"/></linearGradient></defs>
        <text x="478" y="269" text-anchor="middle" font-family="Montserrat" font-weight="700" font-size="18" fill="#1a1209">Agent</text>
        <circle cx="566" cy="236" r="12" fill="#fff" fill-opacity=".9"/><circle cx="578" cy="270" r="12" fill="#fff" fill-opacity=".9"/><circle cx="560" cy="302" r="12" fill="#fff" fill-opacity=".9"/>
        <path d="M538 250L556 240M538 264L566 270M538 280L550 296" stroke="rgba(255,255,255,.6)" stroke-width="2"/></g>
      <circle id="v7k" r="7" fill="#FFB27A" style="filter:drop-shadow(0 0 8px #FF7A1A)" opacity="0"/>
    </svg>
    <div class="hd" style="margin-top:10px"><span class="tx" style="font-size:40px">Same tool,</span> <span class="sf" style="font-size:62px">different job</span></div>
  </div></div>

  <!-- V8: capabilities + speed -->
  <div id="v8" class="grp" style="left:1236px;top:290px">
    <div class="lg" style="position:relative;width:620px;height:318px;border-radius:30px">
      <div class="abs" style="left:30px;top:36px;display:grid;grid-template-columns:repeat(3,62px);gap:16px">__CAPS__</div>
      <div class="abs lab" style="left:30px;top:226px">More <span class="sf" style="font-size:30px;color:#FF8A3D">tools</span></div>
      <svg class="abs" style="left:300px;top:22px;overflow:visible" width="300" height="230">
        <path d="M40 190 A 110 110 0 0 1 260 190" stroke="rgba(255,255,255,.12)" stroke-width="16" stroke-linecap="round" fill="none"/>
        <path id="v8arc" d="M40 190 A 110 110 0 0 1 260 190" stroke="url(#v8g)" stroke-width="16" stroke-linecap="round" fill="none"/>
        <defs><linearGradient id="v8g" x1="0" x2="1"><stop offset="0" stop-color="#FF9B4D"/><stop offset="1" stop-color="#FF5A1A"/></linearGradient></defs>
        <g stroke="rgba(255,255,255,.35)" stroke-width="2">__TICKS__</g>
        <line id="v8needle" x1="150" y1="190" x2="150" y2="96" stroke="#fff" stroke-width="5" stroke-linecap="round"/>
        <circle cx="150" cy="190" r="11" fill="#fff"/>
      </svg>
      <div class="abs lab" style="left:372px;top:226px">Less <span class="sf" style="font-size:30px;color:#FF8A3D">waiting</span></div>
    </div>
  </div>

  <!-- V9: the jargon -->
  <div id="v9" class="grp" style="left:0;top:0;width:1920px;height:1080px;opacity:1">
    <div id="v9sh" class="shade" style="left:40px;top:260px;width:820px;height:520px;opacity:0"></div>__WORDS__
    <div id="v9ring" class="abs" style="left:384px;top:504px;width:32px;height:32px;border-radius:50%;border:2px solid #FFB27A;opacity:0"></div>
  </div>

  <!-- V11: the point -->
  <div class="capwrap" style="top:880px"><div id="v11" class="hd" style="opacity:0"><span class="tx" style="font-size:46px">That is the</span> <span class="sf" style="font-size:72px">whole point</span></div></div>

  <!-- V12: a globe with apps in orbit -->
  <div id="v12" class="grp" style="left:1196px;top:200px;width:660px;height:640px">
    <div class="shade" style="left:40px;top:-30px;width:580px;height:600px"></div>
    <svg id="globe" class="abs" style="left:0;top:0;overflow:visible;z-index:2" width="660" height="500">
      <defs><radialGradient id="gg" cx=".38" cy=".32" r=".8"><stop offset="0" stop-color="#4C8DFF" stop-opacity=".22"/><stop offset=".7" stop-color="#4C8DFF" stop-opacity=".06"/><stop offset="1" stop-color="#4C8DFF" stop-opacity="0"/></radialGradient></defs>
      <circle cx="330" cy="250" r="168" fill="rgba(8,12,22,.72)"/><circle cx="330" cy="250" r="168" fill="url(#gg)" stroke="rgba(255,255,255,.45)" stroke-width="1.5"/>
      <g stroke="rgba(255,255,255,.16)" fill="none" stroke-width="1.2">__LATS__</g>
      <g id="mers" stroke="rgba(255,255,255,.2)" fill="none" stroke-width="1.2">__MERS__</g>
      <g id="gdots">__GDOTS__</g>
    </svg>
    __ORBIT__
    <div class="abs hd" style="left:0;right:0;top:500px;text-align:center"><span class="tx" style="font-size:40px">Works with</span> <span class="sf" style="font-size:62px">your other apps</span></div>
  </div>

  <!-- V13: with your voice -->
  <div class="capwrap" style="top:858px"><div id="v13" class="lg" style="position:relative;height:104px;padding:0 40px 0 22px;border-radius:999px;display:flex;align-items:center;gap:24px;opacity:0">
    <div style="width:64px;height:64px;border-radius:50%;background:linear-gradient(150deg,#FF9B4D,#FF6A13);display:flex;align-items:center;justify-content:center;box-shadow:0 6px 18px rgba(255,106,19,.45)">__I_mic__</div>
    <div id="wave" style="display:flex;align-items:center;gap:6px;height:70px">__BARS__</div>
    <div class="tx" style="font-size:36px;white-space:nowrap">With your <span style="position:relative;display:inline-block;width:128px;height:50px;vertical-align:-6px"><span id="vw1" class="sf abs" style="left:0;bottom:-6px;font-size:58px">voice</span><span id="vw2" class="sf abs" style="left:0;bottom:-6px;font-size:58px;opacity:0">hands</span></span></div>
  </div></div>

  <div id="fade"></div>
</div>
<script>
const C = __C__;
const tl = gsap.timeline({ paused: true });
const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
function inUp(el, t, o = {}) { tl.fromTo(el, { opacity: 0, y: o.y ?? 24, x: o.x ?? 0, scale: o.s ?? .97, filter: "blur(12px)" }, { opacity: 1, y: 0, x: 0, scale: 1, filter: "blur(0px)", duration: o.d ?? .6, ease: "power3.out" }, t); }
function outUp(el, t, d = .4) { tl.to(el, { opacity: 0, y: -12, filter: "blur(10px)", duration: d, ease: "power2.in" }, t); }
function pop(el, t, s = .6, d = .5) { tl.fromTo(el, { opacity: 0, scale: s }, { opacity: 1, scale: 1, duration: d, ease: "back.out(1.7)" }, t); }
function draw(el, t, d = .6, ease = "power2.inOut", to = 0) { const n = el.getTotalLength(); gsap.set(el, { strokeDasharray: n + " " + n }); tl.fromTo(el, { strokeDashoffset: n }, { strokeDashoffset: n * to, duration: d, ease }, t); }
function typeText(el, s, t, d) { tl.set(el, { textContent: "" }, 0); for (let i = 1; i <= s.length; i++) tl.set(el, { textContent: s.slice(0, i) }, t + d * i / s.length); }
function loop(el, from, to, t0, t1, period, delay = 0) { const n = Math.max(1, Math.floor((t1 - t0 - delay) / period)); tl.fromTo(el, from, { ...to, duration: period, repeat: n - 1, ease: to.ease || "none", immediateRender: false }, t0 + delay); }
function driver(t0, t1, fn) { const p = { v: 0 }; fn(t0); tl.to(p, { v: 1, duration: t1 - t0, ease: "none", onUpdate: () => fn(t0 + p.v * (t1 - t0)) }, t0); }

// Liquid glass, calmer: a thin lens at the rim, then a soft blur
(function lens() {
  const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg");
  svg.setAttribute("width", 0); svg.setAttribute("height", 0); svg.style.position = "absolute"; document.body.appendChild(svg);
  qa(".lg").forEach((el, k) => {
    const w = el.offsetWidth, h = el.offsetHeight; if (!w || !h) return;
    const r = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, h / 2, w / 2), b = Math.min(18, h * .22), S = 2;
    const c = document.createElement("canvas"); c.width = w * S; c.height = h * S; const g = c.getContext("2d"), im = g.createImageData(c.width, c.height);
    for (let py = 0; py < c.height; py++) for (let px = 0; px < c.width; px++) {
      const x = (px + .5) / S - w / 2, y = (py + .5) / S - h / 2, ix = Math.abs(x) - (w / 2 - r), iy = Math.abs(y) - (h / 2 - r);
      const d = -(Math.hypot(Math.max(ix, 0), Math.max(iy, 0)) + Math.min(Math.max(ix, iy), 0) - r);
      let dx = 0, dy = 0;
      if (d >= 0 && d < b) { let nx, ny; if (ix > 0 && iy > 0) { const l = Math.hypot(ix, iy); nx = ix / l; ny = iy / l; } else if (ix > iy) { nx = 1; ny = 0; } else { nx = 0; ny = 1; }
        const m = Math.pow(1 - d / b, 2.4); dx = -Math.sign(x) * nx * m; dy = -Math.sign(y) * ny * m; }
      const i = (py * c.width + px) * 4; im.data[i] = 128 + dx * 127; im.data[i + 1] = 128 + dy * 127; im.data[i + 2] = 128; im.data[i + 3] = 255;
    }
    g.putImageData(im, 0, 0);
    const f = document.createElementNS(NS, "filter"); f.setAttribute("id", "lgf" + k); f.setAttribute("color-interpolation-filters", "sRGB");
    ["x", "y"].forEach(a => f.setAttribute(a, "0")); ["width", "height"].forEach(a => f.setAttribute(a, "100%"));
    const fi = document.createElementNS(NS, "feImage"); fi.setAttribute("href", c.toDataURL()); fi.setAttribute("x", 0); fi.setAttribute("y", 0);
    fi.setAttribute("width", w); fi.setAttribute("height", h); fi.setAttribute("preserveAspectRatio", "none"); fi.setAttribute("result", "m");
    const dm = document.createElementNS(NS, "feDisplacementMap"); dm.setAttribute("in", "SourceGraphic"); dm.setAttribute("in2", "m");
    dm.setAttribute("scale", Math.min(30, h * .22)); dm.setAttribute("xChannelSelector", "R"); dm.setAttribute("yChannelSelector", "G");
    f.appendChild(fi); f.appendChild(dm); svg.appendChild(f);
    const bf = `url(#lgf${k}) blur(${el.classList.contains("dk") ? 18 : 14}px) saturate(150%)`;
    el.style.backdropFilter = bf; el.style.webkitBackdropFilter = bf;
  });
})();

// ---- V1: chat -> agent
{ const v = C.v1;
  inUp("#v1", v.i); tl.fromTo("#v1c", { opacity: 0 }, { opacity: 1, duration: .5 }, v.i + .15);
  tl.fromTo(".v1d", { y: 0 }, { y: -7, duration: .28, yoyo: true, repeat: 7, stagger: .12, ease: "sine.inOut" }, v.i + .3);
  draw(q("#v1ap"), v.arrow, .55); tl.to("#v1ah", { opacity: 1, duration: .15 }, v.arrow + .45);
  pop("#v1core", v.agent, .5, .6);
  const sats = qa(".v1s");
  tl.set(sats, { opacity: 0 }, 0); tl.to(sats, { opacity: 1, duration: .3, stagger: .1 }, v.agent + .2);
  driver(v.agent, v.o + .4, t => { const a = (t - v.agent) * 1.5; sats.forEach((s, i) => { const g = a + i * 2.094, front = Math.sin(g) > 0;
    s.style.transform = `translate(${100 + 88 * Math.cos(g) - 19}px, ${80 + 32 * Math.sin(g) - 19}px) scale(${front ? 1 : .78})`; s.style.zIndex = front ? 3 : 1; s.style.filter = front ? "none" : "brightness(.6)"; }); });
  outUp("#v1", v.o);
}

// ---- V2: coding agent + browser agent
{ const v = C.v2, lines = qa(".code .ln");
  inUp("#v2al", v.code - .05); inUp("#v2a", v.code);
  typeText(q("#cq"), "build me a booking page", v.code + .4, .9);
  tl.set(lines[0], { opacity: 1 }, v.code + .35);
  [1, 2, 3, 4].forEach((k, i) => tl.fromTo(lines[k], { opacity: 0, x: -10 }, { opacity: 1, x: 0, duration: .3, ease: "power2.out" }, v.code + 1.45 + i * .42));
  tl.fromTo("#clogo", { rotation: 0, transformOrigin: "50% 50%" }, { rotation: 540, duration: 2.6, ease: "power1.inOut" }, v.code + .4);
  tl.fromTo("#clogo", { scale: 1 }, { scale: 1.25, duration: .3, yoyo: true, repeat: 3, ease: "sine.inOut" }, v.code + .5);
  inUp("#v2bl", v.web - .05); inUp("#v2b", v.web);
  typeText(q("#burl"), "example.com/coffee", v.web + .3, .7);
  tl.fromTo("#cur", { x: 0, y: 0 }, { x: -330, y: -86, duration: .75, ease: "power2.inOut" }, v.web + 1.1);
  tl.to("#cur", { scale: .85, duration: .08, yoyo: true, repeat: 1, transformOrigin: "20% 10%" }, v.web + 1.88);
  tl.fromTo("#ripple", { opacity: .9, scale: .3 }, { opacity: 0, scale: 1.5, duration: .5, ease: "power2.out", immediateRender: false }, v.web + 1.9);
  tl.to("#pc1", { boxShadow: "inset 0 0 0 2px #FF8A3D, 0 0 22px rgba(255,122,26,.35)", y: -4, duration: .3 }, v.web + 1.92);
  tl.to("#cur", { x: -10, y: -20, duration: .6, ease: "power2.inOut" }, v.web + 2.3);
  outUp(["#v2al", "#v2a", "#v2bl", "#v2b"], v.o);
}

// ---- structure: footage to a glass PiP, the agent wires itself to each tool
{ const s = C.s;
  tl.to("#frost", { opacity: 1, duration: .6, ease: "power2.out" }, s.s0); tl.to("#frost", { opacity: 0, duration: .6, ease: "power2.inOut" }, s.s1);
  tl.to("#cam", { x: 40, y: 40, width: 560, height: 315, borderRadius: 26, duration: .8, ease: "expo.inOut" }, s.s0 - .05);
  tl.to("#camrim", { opacity: 1, duration: .4 }, s.s0 + .35); tl.to("#camrim", { opacity: 0, duration: .25 }, s.s1 - .05);
  tl.to("#cam", { x: 0, y: 0, width: 1920, height: 1080, borderRadius: 0, duration: .8, ease: "expo.inOut" }, s.s1);
  tl.set("#struct", { opacity: 1 }, s.s0);
  tl.fromTo("#hub", { opacity: 0, scale: .8, filter: "blur(14px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: .7, ease: "expo.out" }, s.hub);
  tl.to("#hring", { opacity: 1, duration: .6 }, s.hub + .2); tl.fromTo("#hring", { rotation: 0, transformOrigin: "50% 50%" }, { rotation: 120, duration: s.s1 - s.hub, ease: "none" }, s.hub);
  s.nodes.forEach((t, k) => {
    tl.fromTo("#sp" + k, { scaleX: 0 }, { scaleX: 1, duration: .55, ease: "power3.inOut" }, s.spokes + k * .09);
    tl.fromTo("#nd" + k, { opacity: 0, scale: .82, filter: "blur(10px)" }, { opacity: t ? .4 : .55, scale: .92, filter: "blur(0px)", duration: .5, ease: "power3.out" }, s.spokes + .25 + k * .09);
    if (!t) return;
    tl.set("#tl" + k + " > *", { opacity: 0, scale: .55 }, 0);
    tl.to("#nd" + k, { opacity: 1, scale: 1, duration: .5, ease: "back.out(1.6)" }, t - .08);
    tl.to("#tl" + k + " > *", { opacity: 1, scale: 1, duration: .55, ease: "back.out(1.8)" }, t - .06);
    tl.to("#sp" + k, { "--on": 1, duration: .4 }, t - .1);
    qa("#sp" + k + " .pk").forEach((pk, j) => loop(pk, { left: "4%", opacity: 0 }, { left: "96%", opacity: 1, ease: "power1.in" }, t + .1, s.s1, 1.3, j * .65));
  });
  // small signs of the agent at work in each app
  const g = s.nodes;
  pop("#mb", g[0] + .5, .3); [2, 3].forEach((n, i) => { tl.set("#mb", { textContent: n }, g[0] + 1.3 + i * .8); tl.fromTo("#mb", { scale: 1.3 }, { scale: 1, duration: .3, ease: "back.out(2)" }, g[0] + 1.3 + i * .8); });
  tl.fromTo("#msh", { opacity: 0, x: -10 }, { opacity: 1, x: 0, duration: .4 }, g[1] + .3);
  tl.to("#msh .cell", { backgroundColor: "rgba(52,168,83,.85)", duration: .15, stagger: .11 }, g[1] + .55);
  [0, 1].forEach(j => { tl.fromTo("#mdf" + j, { opacity: 0, y: -70 }, { opacity: 1, y: -6, duration: .45, ease: "power2.in" }, g[2] + .35 + j * 1.1); tl.to("#mdf" + j, { opacity: 0, scale: .4, duration: .25 }, g[2] + .82 + j * 1.1); });
  [0, 1, 2].forEach(j => { const h = "#mh" + j, t = g[3] + .35 + j * .45; tl.fromTo(h, { opacity: 0, y: 0, scale: .4 }, { opacity: 1, y: -46, scale: 1, duration: .4, ease: "back.out(2)" }, t); tl.to(h, { opacity: 0, y: -90, duration: .5 }, t + .55); });
  tl.fromTo("#myt", { opacity: 0 }, { opacity: 1, duration: .3 }, g[4] + .2); tl.fromTo("#myt i", { width: "0%" }, { width: "100%", duration: 1.2, ease: "none" }, g[4] + .3);
  tl.to("#struct", { opacity: 0, filter: "blur(12px)", scale: .97, duration: .45, ease: "power2.in" }, s.s1 - .2);
}

// ---- V4: a live chart
{ const v = C.v4; inUp("#v4", v.i); draw(q("#v4line"), v.i + .35, 1.1, "power2.out");
  tl.to("#v4area", { opacity: 1, duration: .8 }, v.i + .6); pop("#v4dot", v.i + 1.35, .2, .35);
  loop("#v4halo", { attr: { r: 8 }, opacity: .8 }, { attr: { r: 26 }, opacity: 0 }, v.i + 1.45, v.o, 1.0);
  outUp("#v4", v.o); }

// ---- V5: best sellers
{ const v = C.v5; inUp("#v5", v.i);
  for (let t = v.i + .4, k = 0; t < v.o; t += .35, k++) tl.set("#v5dots", { textContent: ".".repeat(k % 4) }, t);
  ["#r0", "#r1", "#r2"].forEach((r, i) => { inUp(r, v.i + .4 + i * .3, { y: 10, d: .45 }); tl.fromTo(r + " .fill", { scaleX: 0 }, { scaleX: 1, duration: .9, ease: "power3.out" }, v.i + .5 + i * .3); });
  pop("#v5pill", v.top, .5); tl.fromTo("#r0 .rk", { color: "rgba(255,255,255,.75)" }, { color: "#FF8A3D", duration: .3 }, v.top);
  outUp("#v5", v.o); }

// ---- V6: near you
{ const v = C.v6; inUp("#v6", v.i);
  tl.fromTo("#v6pin", { opacity: 0, y: -60 }, { opacity: 1, y: 0, duration: .55, ease: "bounce.out" }, v.i + .3);
  qa(".rr").forEach((r, i) => loop(r, { attr: { r: 18 }, opacity: .85 }, { attr: { r: 120 }, opacity: 0, ease: "power1.out" }, v.i + .8 + i * .5, v.o, 1.5));
  qa(".pp").forEach((p, i) => pop(p, v.i + .9 + i * .18, .3, .4));
  outUp("#v6", v.o); }

// ---- V7: a fork
{ const v = C.v7; inUp("#v7", v.i);
  draw(q("#v7up"), v.i + .2, .6); draw(q("#v7dn"), v.i + .3, .6);
  const up = q("#v7up"), dn = q("#v7dn"), k = q("#v7k"), nu = up.getTotalLength(), nd = dn.getTotalLength();
  tl.to("#v7k", { opacity: 1, duration: .2 }, v.i + .8);
  driver(v.i + .8, v.o + .4, t => { const before = t < v.sw, p = ((t - v.i - .8) / .9) % 1, path = before ? up : dn, pt = path.getPointAtLength(p * (before ? nu : nd));
    k.setAttribute("cx", pt.x); k.setAttribute("cy", pt.y); });
  tl.to("#v7up", { opacity: .18, duration: .35 }, v.sw); tl.to("#v7chat", { opacity: .3, duration: .35 }, v.sw);
  tl.to("#v7dn", { opacity: 1, duration: .35 }, v.sw); tl.to("#v7agent", { opacity: 1, duration: .35 }, v.sw);
  tl.fromTo("#v7agent", { scale: 1, svgOrigin: "478 262" }, { scale: 1.08, svgOrigin: "478 262", duration: .25, yoyo: true, repeat: 1 }, v.sw + .05);
  outUp("#v7", v.o); }

// ---- V8: more tools, less waiting
{ const v = C.v8; inUp("#v8", v.i); draw(q("#v8arc"), v.i + .1, .01, "none", 1);
  tl.to(".ctile", { backgroundColor: "rgba(255,122,26,.88)", color: "#1a1209", duration: .25, stagger: .11 }, v.caps);
  gsap.set("#v8needle", { svgOrigin: "150 190", rotation: -88 }); tl.fromTo("#v8needle", { rotation: -88 }, { rotation: 58, duration: 1.3, ease: "elastic.out(1,.5)" }, v.gauge);
  const a = q("#v8arc"), n = a.getTotalLength(); tl.fromTo(a, { strokeDashoffset: n }, { strokeDashoffset: n * .18, duration: 1.0, ease: "power3.out" }, v.gauge);
  outUp("#v8", v.o); }

// ---- V9: the jargon collapses
{ const v = C.v9, ws = qa(".word");
  tl.to("#v9sh", { opacity: 1, duration: .5 }, v.i); tl.to("#v9sh", { opacity: 0, duration: .5 }, v.poof + .1);
  ws.forEach((w, i) => inUp(w, v.i + i * .15, { y: 14, d: .45 }));
  tl.to(ws, { x: (i, el) => 400 - el.offsetLeft - el.offsetWidth / 2, y: (i, el) => 520 - el.offsetTop - el.offsetHeight / 2, scale: .15, opacity: 0, filter: "blur(6px)", duration: .42, ease: "power3.in", stagger: .02 }, v.poof - .3);
  tl.fromTo("#v9ring", { opacity: .9, scale: .4 }, { opacity: 0, scale: 2.6, duration: .5, ease: "power2.out", immediateRender: false }, v.poof + .1); }

// ---- V11: the point
inUp("#v11", C.v11.i, { y: 30, d: .7 }); outUp("#v11", C.v11.o);

// ---- V12: a turning globe, apps orbiting it
{ const v = C.v12; inUp("#v12", v.i, { d: .8 });
  const mers = qa("#mers ellipse"), dots = qa("#gdots circle"), orbit = qa(".oi"), R = 168, cx = 330, cy = 250;
  const DOTS = [[20, 10], [45, 80], [-10, 140], [-35, 200], [5, 260], [30, 320], [-25, 40]];
  driver(v.i, v.o + .5, t => { const ph = (t - v.i) * .55;
    mers.forEach((m, i) => { const a = ph + i * Math.PI / 6; m.setAttribute("rx", Math.abs(R * Math.sin(a)).toFixed(1)); });
    dots.forEach((d, i) => { const [la, lo] = DOTS[i], lat = la * Math.PI / 180, lon = lo * Math.PI / 180 + ph, z = Math.cos(lat) * Math.cos(lon);
      d.setAttribute("cx", (cx + R * Math.cos(lat) * Math.sin(lon)).toFixed(1)); d.setAttribute("cy", (cy - R * Math.sin(lat)).toFixed(1)); d.setAttribute("opacity", z > 0 ? (.35 + .65 * z).toFixed(2) : 0); });
    orbit.forEach((o, i) => { const a = (t - v.i) * .45 + i * Math.PI / 3, front = Math.sin(a) > 0;
      o.style.transform = `translate(${cx + 285 * Math.cos(a) - 34}px, ${cy + 62 * Math.sin(a) - 34}px) scale(${front ? 1 : .8})`;
      o.style.zIndex = front ? 3 : 1; o.style.opacity = front ? 1 : .45; }); });
  outUp("#v12", v.o); }

// ---- V13: the waveform follows the real voice
{ const v = C.v13, vo = C.voice, bars = qa(".bar");
  inUp("#v13", v.i, { y: 30, d: .6 });
  driver(v.i, C.D, t => { const f = Math.floor((t - vo.t0) * vo.fps);
    bars.forEach((b, i) => { const lv = vo.v[Math.max(0, Math.min(vo.v.length - 1, f - (i % 5)))] || 0, shape = .45 + .55 * Math.pow(Math.sin(i * 1.7 + 1), 2);
      b.style.height = (8 + 60 * lv * shape).toFixed(1) + "px"; b.style.opacity = (.55 + .45 * lv).toFixed(2); }); });
  tl.to("#vw1", { opacity: 0, y: -10, filter: "blur(6px)", duration: .3 }, v.mind); tl.fromTo("#vw2", { opacity: 0, y: 12, filter: "blur(6px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: .35 }, v.mind + .05); }

tl.fromTo("#fade", { opacity: 1 }, { opacity: 0, duration: .35, ease: "power1.out" }, 0); tl.to("#fade", { opacity: 1, duration: .55, ease: "power1.in" }, C.D - .55);
tl.to({}, { duration: C.D }, 0);
window.__timelines = window.__timelines || {};
window.__timelines["demo"] = tl;
</script></body></html>'''

# ---------------- generated pieces ----------------
def ic(path, size=24, color="currentColor", sw=1.8):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{path}</svg>'
I = {
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M4 7l8 6 8-6"/>',
    "doc": '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>',
    "trend": '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "bean": '<ellipse cx="12" cy="12" rx="6.5" ry="9" transform="rotate(35 12 12)"/><path d="M8 5.5c5 3-1 9 7 13"/>',
    "bag": '<path d="M7 3h10l1.5 4v14h-13V7z"/><path d="M5.5 7h13M9 13h6"/>',
    "cup": '<path d="M4 9h13v5a6 6 0 01-6 6h-1a6 6 0 01-6-6z"/><path d="M17 10.5h1.5a2.5 2.5 0 010 5H17M8 3v3M12 3v3"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0014 0M12 18v3"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "code": '<path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/>',
    "cal": '<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "image": '<rect x="3" y="4" width="18" height="16" rx="2.5"/><circle cx="9" cy="10" r="2"/><path d="M21 17l-5-5-8 8"/>',
    "cart": '<path d="M3 4h2.5l2.2 11.2a2 2 0 002 1.6h7.6a2 2 0 002-1.5L21 8H6.2"/><circle cx="10" cy="20.5" r="1.3"/><circle cx="17" cy="20.5" r="1.3"/>',
    "chat": '<path d="M5 5h14a2 2 0 012 2v8a2 2 0 01-2 2h-7l-5 4v-4H5a2 2 0 01-2-2V7a2 2 0 012-2z"/>',
    "play": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M10 9.5v5l4.5-2.5z" fill="currentColor"/>',
}
html = TEMPLATE
for k in ("mail", "doc", "chart"): html = html.replace(f"__I_{k}__", ic(I[k], 22, "#1a1209", 2))
html = html.replace("__I_lock__", ic(I["lock"], 14, "rgba(255,255,255,.7)", 2))
html = html.replace("__I_trend__", ic(I["trend"], 20, "#5BD08A", 2.2))
for k in ("bean", "bag", "cup"): html = html.replace(f"__I_{k}__", ic(I[k], 30, "rgba(255,255,255,.85)", 1.7))
html = html.replace("__I_mic__", ic(I["mic"], 32, "#1a1209", 2.2))
lg_ = logo("claude")
html = html.replace("__CLOGO__", f'<img id="clogo" src="{lg_}" style="width:22px;height:22px">' if lg_ else
                    '<svg id="clogo" width="22" height="22" viewBox="0 0 24 24"><path fill="#FF8A3D" d="M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4z"/></svg>')

# structure: spokes, nodes and the small app actions beside them
HX, HY, RX, RY = 1240, 560, 390, 300
NODES = [(-145, "gmail", "Gmail"), (-90, "sheets", "Sheets"), (-35, "drive", "Drive"), (35, "instagram", "Instagram"), (90, "youtube", "YouTube"), (145, None, "+ more")]
FALLBACK = dict(gmail="mail", sheets="chart", drive="doc", instagram="image", youtube="play")   # line icons until the logos are fetched
spokes, nodes = [], []
for k, (ang, lg, lab) in enumerate(NODES):
    x = HX + RX * math.cos(math.radians(ang)); y = HY + RY * math.sin(math.radians(ang))
    ln = math.hypot(x - HX, y - HY); a = math.degrees(math.atan2(y - HY, x - HX))
    spokes.append(f'<div id="sp{k}" class="spoke" style="left:{HX}px;top:{HY}px;width:{ln - 80:.0f}px;transform:rotate({a:.1f}deg)"><i class="pk"></i><i class="pk"></i></div>')
    src = lg and logo(lg)
    inner = (f'<img src="{src}">' if src else f'<span class="plus" style="display:flex">{ic(I[FALLBACK[lg]], 62, "rgba(255,255,255,.85)", 1.6)}</span>' if lg
             else '<span class="plus">+</span>')
    extra = ""
    if lg == "gmail": extra = '<div id="mb" class="badge">1</div>'
    nodes.append(f'<div id="nd{k}" class="node" style="left:{x - 70:.0f}px;top:{y - 70:.0f}px"><div class="lg tile" id="tl{k}">{inner}</div>{extra}<div class="nlab{" up" if ang == -90 else ""}">{lab}</div></div>')
def pos(k): ang = NODES[k][0]; return HX + RX * math.cos(math.radians(ang)), HY + RY * math.sin(math.radians(ang))
sx, sy = pos(1); dx_, dy_ = pos(2); ix_, iy_ = pos(3); yx, yy = pos(4)
cells = "".join('<i class="cell"></i>' for _ in range(12))
nodes.append(f'<div id="msh" class="mini" style="left:{sx + 86:.0f}px;top:{sy - 40:.0f}px;display:grid;grid-template-columns:repeat(3,22px);gap:5px">{cells}</div>')
for j in range(2):
    nodes.append(f'<div id="mdf{j}" class="mini" style="left:{dx_ - 18:.0f}px;top:{dy_ - 120:.0f}px">{ic(I["doc"], 36, "#FFFFFF", 1.8)}</div>')
for j in range(3):
    nodes.append(f'<div id="mh{j}" class="mini" style="left:{ix_ - 16 + (j - 1) * 26:.0f}px;top:{iy_ - 92:.0f}px"><svg width="32" height="30" viewBox="0 0 24 22"><path d="M12 21s-9-5.6-9-12A5 5 0 0112 6a5 5 0 019 3c0 6.4-9 12-9 12z" fill="#FF3B6B"/></svg></div>')
nodes.append(f'<div id="myt" class="mini" style="left:{yx - 60:.0f}px;top:{yy + 112:.0f}px;width:120px;height:6px;border-radius:3px;background:rgba(255,255,255,.18);overflow:hidden"><i style="display:block;height:100%;width:0;background:#FF0033"></i></div>')
html = html.replace("__SPOKES__", "".join(spokes)).replace("__NODES__", "".join(nodes))

# map people, capability tiles, gauge ticks, jargon, globe, orbit, waveform
PEOPLE = [(150, 70), (440, 210), (210, 250), (500, 70), (90, 200), (380, 290)]
html = html.replace("__PEOPLE__", "".join(
    f'<g class="pp" style="transform-origin:{x}px {y}px"><circle cx="{x}" cy="{y}" r="9" fill="#fff"/><path d="M{x + 12} {y - 34}h30a8 8 0 018 8v12a8 8 0 01-8 8h-16l-8 7v-7h-6a8 8 0 01-8-8v-12a8 8 0 018-8z" fill="#FF7A1A"/><text x="{x + 27}" y="{y - 15}" text-anchor="middle" font-family="Montserrat" font-weight="700" font-size="17" fill="#1a1209">?</text></g>'
    for x, y in PEOPLE))
html = html.replace("__CAPS__", "".join(f'<div class="ctile">{ic(I[k], 28, "currentColor", 1.8)}</div>' for k in ("search", "code", "mail", "cal", "image", "chart")))
ticks = []
for i in range(11):
    a = math.radians(180 + i * 18); r1, r2 = 124, 136
    ticks.append(f'<path d="M{150 + r1 * math.cos(a):.1f} {190 + r1 * math.sin(a):.1f}L{150 + r2 * math.cos(a):.1f} {190 + r2 * math.sin(a):.1f}"/>')
html = html.replace("__TICKS__", "".join(ticks))
WORDS = [("tokens", 150, 350, 0), ("embeddings", 360, 318, 1), ("RAG", 640, 380, 0), ("context windows", 120, 452, 0), ("MCP", 560, 470, 1),
         ("fine-tuning", 300, 560, 0), ("inference", 560, 610, 1), ("vector DBs", 130, 640, 0)]
html = html.replace("__WORDS__", "".join(f'<div class="word{" sf" if s else ""}" style="left:{x}px;top:{y}px">{w}</div>' for w, x, y, s in WORDS))
lats = "".join(f'<ellipse cx="330" cy="{250 - 168 * math.sin(math.radians(l)):.1f}" rx="{168 * math.cos(math.radians(l)):.1f}" ry="{168 * math.cos(math.radians(l)) * .16:.1f}"/>' for l in (-55, -28, 0, 28, 55))
html = html.replace("__LATS__", lats).replace("__MERS__", "".join('<ellipse cx="330" cy="250" rx="168" ry="168"/>' for _ in range(6)))
html = html.replace("__GDOTS__", "".join('<circle r="5" fill="#FF8A3D" style="filter:drop-shadow(0 0 6px #FF7A1A)"/>' for _ in range(7)))
html = html.replace("__ORBIT__", "".join(f'<div class="oi lg dk">{ic(I[k], 30, "#fff", 1.8)}</div>' for k in ("mail", "cart", "cal", "chat", "doc", "play")))
html = html.replace("__BARS__", "".join('<i class="bar"></i>' for _ in range(30)))

if SCREENS:
    sk_css, sk_js = screen_kit()
    html = html.replace("</style></head>", sk_css + "</style></head>", 1)
    html = html.replace("<script>\nconst C = __C__;", f"<script>{sk_js}</script>\n<script>\nconst C = __C__;", 1)
    html = html.replace('  <div id="fade"></div>', "".join(s_.html(x_, y_) for s_, x_, y_ in SCREENS) + '\n  <div id="fade"></div>', 1)
    html = html.replace("tl.fromTo(\"#fade\"", "\n".join(s_.js() for s_, _, _ in SCREENS) + "\ntl.fromTo(\"#fade\"", 1)
    for s_, _, _ in SCREENS:
        os.makedirs(os.path.dirname(f"{P}/demo/{s_.rel}"), exist_ok=True)
        shutil.copyfile(s_.src, f"{P}/demo/{s_.rel}")
s0, s1 = C["s"]["s0"], C["s"]["s1"]
html = (html.replace("__C__", json.dumps(C)).replace("__D__", str(D))
        .replace("__FS__", f"{s0 - .2:.3f}").replace("__FD__", f"{s1 - s0 + 1.2:.3f}"))
os.makedirs(f"{P}/demo", exist_ok=True)
if not os.path.exists(f"{P}/demo/base.mp4"):      # no footage yet: a head-and-shoulders stand-in
    stand = ('<svg viewBox="0 0 1920 1080" width="100%" height="100%"><rect width="1920" height="1080" fill="#1B1D22"/><circle cx="960" cy="430" r="150" fill="#3A3E47"/>'
             '<path d="M560 1080 C580 780 760 660 960 660 S1340 780 1360 1080Z" fill="#3A3E47"/></svg>')
    html = re.sub(r'<video id="v(frost|cam)".*?</video>', stand, html)
    print("note: no demo/base.mp4 yet, drawing a stand-in for the speaker")
open(f"{P}/demo/index.html", "w").write(html)
print("figures", D, "s;", len(sfx), "sfx;", len(zooms), "camera moves")
