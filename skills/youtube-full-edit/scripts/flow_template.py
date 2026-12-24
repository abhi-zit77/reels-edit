"""flow_template.py [work dir]: a worked example of the flow style (reference/flow.md), 51 s, 1920x1080.

Mostly cutting: the speaker full frame, hard jump cuts hidden in small camera moves, one push on the point. Visuals only
where a system is being described: an assistant browsing a shop page like a person, then a request turning into data,
four results, approve, reserved.

Copy it to <work>/<section>/flow.py next to the words.json and cuts.json from long-video-to-reels/scripts/reel_cut.py, then
rewrite the states and scenes to your words. Run as it is, it uses the invented bike shop lines in example/.

    python3 flow.py --snap 8,16,22       stills and a contact sheet
    python3 flow.py --render             4K video without sound (add the sound as in reference/pipeline.md)
"""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from ytkit import Comp
from flowkit import Flow, Board, Words, ico
from paths import HOME

HERE = os.path.dirname(os.path.abspath(__file__))
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] != "--snap"]
OUT = os.path.abspath(args[0]) if args else HERE if os.path.exists(f"{HERE}/words.json") else f"{HOME}/flow-example"
RD = OUT if os.path.exists(f"{OUT}/words.json") else os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts/example")
P = f"{OUT}/gfx"                         # index.html goes here, next to the base clip base.mp4
os.makedirs(P, exist_ok=True)
w = Words(RD, fix={"4": "four"})         # fix: spellings for anything shown on screen
at, D, C = w.at, w.D, w.cuts
HARD = [x for x in C if not any(abs(x - s) < .01 for s in w.soft)]   # soft cuts (tiny forward jumps mid-sentence) stay plain
c = Comp(P, D, bg="#010101")
c.base("base.mp4")
fl = Flow(c, cuts=HARD)
ui, J = fl.ui, fl.js
bd = Board(fl)
sfx = []
def sound(t, kind, g): sfx.append(dict(t=round(t, 3), kind=kind, gain=g))
def cut_near(t, within=.7):
    k = min(C, key=lambda x: abs(x - t)); assert abs(k - t) <= within, (t, k); return k

BIKE = ('<svg width="{s}" height="{s}" viewBox="0 0 64 64" fill="none" stroke="{c}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"><circle cx="15" cy="42" r="11"/><circle cx="49" cy="42" r="11"/>'
        '<path d="M15 42 L25 24 H43 L31 42 Z M25 24 L31 42 M43 24 L49 42 M43 24 L41 16 H47 M21 18 H29 M25 24 L24 18"/></svg>')
bike = lambda s=90, col="#2B2A26": BIKE.format(s=s, c=col)

# ======================= the edit: the speaker, cut tight =======================
t_store, t_off = cut_near(at("Right now an assistant")), cut_near(at("But that is slow"))
t_prompt, t_canvas, t_back, t_return = cut_near(at("I want this bike")), cut_near(at("To the assistant")), cut_near(at("So the list")), cut_near(at("Then you put in"))
for x in HARD:
    if x < t_store - .1 or t_off < x < t_prompt - .1 or t_back + .1 < x < t_return - .1:
        fl.through(x)                                 # hard jump cuts on the speaker: a small camera move across the cut
fl.push(at("bold") - .2, 1.08, 1.3)                   # the point

# ======================= visuals: only where a system is being described =======================
fl.state(0, "full")
fl.cut(t_store, "split")                              # an assistant acting like a person
fl.cut(t_off, "full")
fl.cut(t_prompt, "split")                             # the request -> data -> results system
fl.cut(t_canvas, "canvas")
fl.cut(t_back, "full")
fl.cut(t_return, "split")                             # back to the chat: approve, reserved
fl.captions(w.words(), size=46, accent=["data", "second", "applicable"])

# ======================= scene 1: browsing the shop like a person =======================
cards = "".join(f'<div id="s1p{k}" style="border-radius:18px;border:1.5px solid #ECE9E1;background:#FCFBF8;padding:16px;display:flex;flex-direction:column;align-items:center;gap:8px">'
                f'<div style="width:100%;height:130px;border-radius:12px;background:{bgc};display:flex;align-items:center;justify-content:center">{bike(92, col)}</div>'
                f'<div style="font-weight:700;font-size:22px;color:#1F1E1C">{n}</div><div id="s1a{k}" style="height:42px;width:100%;border-radius:12px;background:#1F1E1C;color:#fff;'
                f'display:flex;align-items:center;justify-content:center;font-weight:600;font-size:19px">Add to cart</div></div>'
                for k, (n, bgc, col) in enumerate([("Harbor 2", "#EAF1EA", "#2F6B45"), ("Commuter 4", "#F6EBDD", "#9A5A23"), ("Bridge 3", "#E7EDF5", "#2D4F7C"), ("Canal 6", "#F3E6E6", "#8A3434")]))
store = (f'<div style="position:absolute;inset:0;background:#fff"><div style="display:flex;align-items:center;gap:30px;height:74px;padding:0 30px;border-bottom:1.5px solid #EFECE4">'
         f'<div class="serif" style="font-size:34px;color:#1F1E1C">Corner Cycles</div><span style="font-weight:600;font-size:20px;color:#77756D">Bikes</span>'
         f'<span style="font-weight:600;font-size:20px;color:#77756D">Helmets</span><span style="margin-left:auto">{ico("box", 26, "#55534C")}</span></div>'
         f'<div style="padding:24px 30px"><div style="font-weight:700;font-size:34px;letter-spacing:-.02em;margin-bottom:18px">Bikes</div>'
         f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:16px">{cards}</div></div></div>')
s1 = bd.scene(t_store, f'<div style="position:absolute;left:80px;top:110px;width:1040px;height:640px">{ui.win(0, 0, 1040, 640, "example.com/bikes", store, wid="s1w")}'
              f'{ui.cursor("s1c")}</div>', rect=(80, 110, 1040, 640))
t_sim, t_beh = at("simulating"), at("behavior")
ui.move("s1c", [(t_store + .3, 560, 560), (t_sim - .2, "#s1p0", [0, -40]), (t_sim + .5, "#s1p2", [0, -40]),
                (t_beh - .2, "#s1p1", [0, -30]), (t_beh + .25, "#s1a1", "click")])
J(f'UIK.setAt("#s1a1", {t_beh + .3:.3f}, {{background: "#3E9A5B", innerHTML: "Added"}}, {{background: "#1F1E1C", innerHTML: "Add to cart"}});')
sound(t_beh + .25, "tick", -35); sound(t_beh + .3, "pop", -35)

# ======================= scene 2: the request =======================
t_ask = at("I want this bike")
chips = [("Rack", at("a rack")), ("Disc brakes", at("disc brakes")), ("Step through", at("step through")), ("Under my budget", at("under this budget"))]
chip_h = "".join(f'<div id="s2c{k}" style="display:inline-flex;align-items:center;gap:10px;height:58px;padding:0 22px;border-radius:29px;background:#FFF1E8;border:2px solid #FFC9A8;'
                 f'font-weight:700;font-size:26px;color:#B5552F;margin:0 12px 14px 0;opacity:0">{ico("check", 22, "#FF6A13", 3)}{n}</div>' for k, (n, _) in enumerate(chips))
chat_h = (f'<div style="position:absolute;inset:0;background:#FAF9F5;padding:30px 34px">'
          f'<div id="s2u" style="opacity:0;margin-left:auto;max-width:640px;border-radius:24px;background:#1F1E1C;color:#fff;padding:22px 28px;font-size:30px;line-height:1.35;font-weight:500">'
          f'<span id="s2t"></span></div><div style="margin-top:22px;max-width:760px">{chip_h}</div>'
          f'<div id="s2r" style="margin-top:6px;max-width:700px;border-radius:24px;background:#fff;border:1.5px solid #ECE9E1;padding:22px 26px;opacity:0">'
          f'<div style="font-size:26px;font-weight:600;color:#1F1E1C;margin-bottom:16px">Found it. Matches all four.</div>'
          f'<div style="display:flex;align-items:center;gap:18px"><div style="width:110px;height:84px;border-radius:14px;background:#F6EBDD;display:flex;align-items:center;justify-content:center">{bike(64, "#9A5A23")}</div>'
          f'<div style="font-weight:700;font-size:26px">Commuter 4</div><div id="s2a" style="margin-left:auto;height:56px;padding:0 30px;border-radius:16px;background:#FF6A13;color:#fff;'
          f'display:flex;align-items:center;font-weight:700;font-size:24px">Approve</div></div></div>{ui.cursor("s2x")}</div>')
s2 = bd.scene(t_ask - .1, ui.win(110, 120, 980, 630, "Assistant", chat_h, wid="s2w"), rect=(110, 120, 980, 630))
J(f'UIK.show("#s2u", {t_ask - .12:.3f}, {{y: 16}});')
J(f'UIK.type("#s2t", "Find me a bike for work.", {t_ask:.3f}, {t_ask + .9:.3f});')
for k, (_, t) in enumerate(chips):
    J(f'UIK.show("#s2c{k}", {t - .05:.3f}, {{y: 20, s: .9}});'); sound(t - .05, "pop", -34)
sound(t_ask, "tick", -38)

# ======================= scene 3: it's all data: the query, then four bikes within a second =======================
t_data, t_four, t_app = at("that's all data"), at("four bikes"), at("applicable")
code = ('<span style="color:#7E7A70">// what the assistant sends</span>\n<span style="color:#E5A07E">search</span>(<span style="color:#D8D4C8">{</span>\n'
        '  rack: <span style="color:#E5A07E">true</span>,\n  brakes: <span style="color:#A7C78B">"disc"</span>,\n  frame: <span style="color:#A7C78B">"step through"</span>,\n'
        '  budget: <span style="color:#A7C78B">"mine"</span>\n})')
res = "".join(f'<div id="s3r{k}" style="border-radius:18px;background:#fff;padding:14px;display:flex;flex-direction:column;align-items:center;gap:8px;opacity:0">'
              f'<div style="width:100%;height:96px;border-radius:12px;background:{bgc};display:flex;align-items:center;justify-content:center">{bike(70, col)}</div>'
              f'<div style="font-weight:700;font-size:20px;color:#1F1E1C">{n}</div><div id="s3k{k}" style="display:flex;align-items:center;gap:6px;font-weight:700;font-size:17px;color:#3E9A5B;opacity:0">'
              f'{ico("check", 18, "#3E9A5B", 3)}matches</div></div>'
              for k, (n, bgc, col) in enumerate([("Harbor 2", "#EAF1EA", "#2F6B45"), ("Commuter 4", "#F6EBDD", "#9A5A23"), ("Bridge 3", "#E7EDF5", "#2D4F7C"), ("Canal 6", "#F3E6E6", "#8A3434")]))
html = (f'<div style="position:absolute;left:120px;top:90px;width:960px;height:330px;border-radius:26px;background:#17181B;box-shadow:0 40px 90px -30px rgba(0,0,0,.8),0 0 0 1.5px rgba(255,255,255,.08);'
        f'padding:30px 36px;font-family:JetBrains Mono;font-size:27px;line-height:1.5;color:#D8D4C8;white-space:pre"><div id="s3code" class="mono">{code}</div></div>'
        f'<div style="position:absolute;left:120px;top:470px;width:960px;display:grid;grid-template-columns:repeat(4,1fr);gap:18px">{res}</div>')
s3 = bd.scene(t_data - .05, f'<div class="flwtx" style="inset:0">{html}</div>', rect=(100, 70, 1000, 640))
J(f'tl.set("#s3code", {{clipPath: "inset(0 0 100% 0)"}}, 0); tl.fromTo("#s3code", {{clipPath: "inset(0 0 100% 0)"}}, {{clipPath: "inset(0 0 0% 0)", duration: {at("query") + .5 - t_data:.3f}, ease: "steps(7)", immediateRender: false}}, {t_data + .1:.3f});')
for k in range(4):
    J(f'UIK.show("#s3r{k}", {t_four + k * .12:.3f}, {{y: 30, s: .94}});'); sound(t_four + k * .12, "tick", -36)
    J(f'UIK.setAt("#s3k{k}", {t_app - .2 + k * .1:.3f}, {{opacity: 1}}, {{opacity: 0}});')
sound(at("second", after=t_four), "ding", -33)

# ======================= the thread: back to the chat, approve, reserved =======================
t_put, t_finds, t_apr, t_done = at("you put in"), at("finds it"), at("approve"), at("reserved")
bd.back(t_put - .3, s2, (110, 120, 980, 630))
J(f'UIK.show("#s2r", {t_finds - .1:.3f}, {{y: 30}});')
ui.move("s2x", [(t_finds + .2, 900, 560), (t_apr + .05, "#s2a", "click"), (t_done - .1, "#s2a", [150, 70])])
J(f'UIK.setAt("#s2a", {t_done:.3f}, {{background: "#3E9A5B", innerHTML: "Reserved ✓"}}, {{background: "#FF6A13", innerHTML: "Approve"}});')
sound(t_finds - .1, "pop", -34); sound(t_apr + .05, "tick", -35); sound(t_done, "ding", -31)

fl.build()
c.write()
json.dump(dict(total=D, sections=[], zooms=[], fade=False, sfx=sorted(sfx, key=lambda e: e["t"])), open(f"{OUT}/plan.json", "w"), indent=1)
if "--snap" in sys.argv:
    ts = [float(x) for x in sys.argv[sys.argv.index("--snap") + 1].split(",")]
    c.snapshot(ts, f"{P}/snaps")
    print("sheet:", f"{P}/snaps/sheet.jpg")
if "--render" in sys.argv:
    print("render rc", c.render(f"{P}/video.mp4", resolution="4k"))
