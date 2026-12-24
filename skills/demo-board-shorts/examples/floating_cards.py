import os, sys
# EXAMPLE 2: floating mode. python3 floating_cards.py <reel dir> <composition dir>
# No board, band or paper. The speaker's full shot runs the whole reel, and separate cards with their own shadows float
# on the wall above the head: in on the lines that show something, out on the claims. Two film burns mark the turns, a
# burn opens and closes the reel, and every other cut hides in a motion punch. The content is invented.
# The spoken lines ("|" is a jump cut, C[0] to C[5]):
#   This is a whole week of posts made from one recording. | Most people film something once and post it once. |
#   I drop the recording into one folder, and it comes back as a list of clips. | Then every clip gets a title, a
#   caption and a day. | If a clip is weak, I throw it out. | Comment the word week and I will send you the checklist.
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "paper-pop-out/scripts"))
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "demo-board-shorts/scripts"))
from paperkit import PaperReel, react
from uikit import UI, Flow, ico
from floatkit import Float, punches, transitions, bookends

RD, P = sys.argv[1], sys.argv[2]
r = PaperReel(RD, P, pop=False, face=(0.51, 0.40), face_y_full=0.60,      # eyes low in the frame, so there is wall above the head
              keywords=["week", "once", "folder", "clips", "title", "day", "weak"])
ui = UI(r)
ui.IG_PROFILE = dict(ui.IG_PROFILE, name="Studio Notes")
fl = Flow(r, ui)
fx = Float(r, ui)
at, J, C, ACC, GR = r.at, ui.js, r.cuts, "__ACC__", "#2F8F5B"
tick = lambda t, g=-37: r.sfx(t, "tick", g)
pop = lambda t, g=-35: r.sfx(t, "pop", g)
ding = lambda t, g=-36: r.sfx(t, "ding", g)
show = lambda sel, t, x=0, y=30: J(f'UIK.show("{sel}", {t:.3f}, {{x: {x}, y: {y}}});')

CAP_Y = 751                                   # captions hang from their bottom edge: the text ends at y 712
r.css.append(f"""
.cap{{transform:translateY(-100%)}}
.cap.pz-one{{font-size:62px}}
.cap.pz-one .ck2{{color:{ACC}}}
.zpill{{height:60px;padding:0 24px;display:flex;align-items:center;gap:12px;font-weight:700;font-size:25px;white-space:nowrap}}
.zday{{width:112px;height:150px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;font-weight:700;font-size:22px;color:#55534C}}
.zrow{{height:72px;padding:0 24px;display:flex;align-items:center;gap:16px;font-weight:700;font-size:26px;white-space:nowrap}}
.zrow em{{margin-left:auto;font-style:normal;font-weight:600;font-size:21px;color:#8C897F}}
.zcol{{padding:22px 24px}}
.zcol u{{display:block;text-decoration:none;font-size:20px;font-weight:700;color:#8C897F;margin-bottom:8px}}
.zcol b{{font-size:27px;font-weight:700;line-height:1.25;display:block}}
""")

# ---------------- the shot: full all the way. Two cuts get a burn, the rest hide in a punch ----------------
fl.state(0, "full")
BURNS = [(C[1], "burn-44"), (C[4], "burn-40")]
punches(r, C, skip=[t for t, _ in BURNS])

# ---------------- when pieces are up: about 70% of the time, away on the claims ----------------
INS = [(0.0, C[0]), (C[1], C[3]), (at("I will send") - 0.4, r.D + 1)]
r.cap_y["full"] = CAP_Y
for a, b in INS:
    r.cap_style(max(0.0, a - 0.05), min(r.D, b + 0.25), "pz-one", CAP_Y)
tin = lambda a: a - 0.12                      # inside the cut's move
tout = lambda b: b - 0.18

# ================= S0: frame one is the result, a week of posts =================
days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
s0 = (f'<div class="fc zpill" id="s0_h" style="left:100px;top:290px">{ico("cal", 30, ACC, 2.2)}This week</div>'
      f'<div class="frow" style="left:100px;top:366px;gap:22px">'
      + "".join(f'<div class="fc zday" id="s0_{k}" style="width:158px">{ico("play", 52, ACC, 2)}{d}</div>' for k, d in enumerate(days)) + '</div>')
fx.scene("s0", s0, 0, C[0])
for k in range(5): tick(0.35 + react(k, 1.4), -40)
fx.outs(["#s0_h"] + [f"#s0_{k}" for k in range(5)], tout(C[0]))

# ================= S1: the folder, then the list of clips =================
s1 = (f'<div class="fc zpill" id="s1_f" style="left:100px;top:290px">{ico("folder", 32, ACC, 2.2)}Recordings</div>'
      f'<div class="fc zpill" id="s1_r" style="left:356px;top:290px">{ico("mic", 28, "#55534C", 2.2)}tuesday-talk.mov</div>'
      + "".join(f'<div class="fc zrow" id="s1_{k}" style="left:100px;top:{366 + k * 84}px;width:880px">{ico("play", 28, ACC, 2)}{n}<em>{d}</em></div>'
                for k, (n, d) in enumerate([("The one question to ask first", "0:34"), ("What I got wrong", "0:41"), ("A two minute setup", "0:28")])))
fx.scene("s1", s1, tin(C[1]) + 0.2, C[2])
show("#s1_f", at("into one") - 0.1); show("#s1_r", at("the recording", after=C[1]) - 0.05, x=120, y=0); pop(at("into one") - 0.1)
for k in range(3):
    tk = at("comes back") + 0.15 + react(k, 2.6)
    show(f"#s1_{k}", tk); tick(tk)
fx.outs(["#s1_f", "#s1_r", "#s1_0", "#s1_1", "#s1_2"], tout(C[2]))

# ================= S2: title, caption, day, each on its word =================
cols = [("TITLE", "The one question to ask first", at("a title")), ("CAPTION", "Save this for your next plan", at("caption and")), ("DAY", "Monday, 9:00", at("a day"))]
s2 = "".join(f'<div class="fc zcol" id="s2_{k}" style="left:{100 + k * 300}px;top:330px;width:280px;height:210px"><u>{a}</u><b>{b}</b></div>' for k, (a, b, _) in enumerate(cols))
fx.scene("s2", s2, tin(C[2]), C[4])
for k, (*_, tk) in enumerate(cols):
    show(f"#s2_{k}", tk - 0.05); pop(tk - 0.05)
fx.outs([f"#s2_{k}" for k in range(3)], tout(C[3]))

# ================= S3: the message that arrives =================
s3 = (f'<div class="fc" id="s3_dm" style="left:100px;top:400px;width:880px;height:150px;padding:0 30px;display:flex;align-items:center;gap:22px">'
      f'{ui.avatar(84)}<div><div style="font-weight:700;font-size:28px">{ui.IG_PROFILE["name"]}</div>'
      f'<div style="font-size:25px;color:#55534C;margin-top:6px">Here is the checklist</div></div>'
      f'<div style="margin-left:auto;color:{GR};display:flex">{ico("check", 44, GR, 2.8)}</div></div>')
fx.scene("s3", s3, at("I will send") - 0.4, r.D)
show("#s3_dm", at("send you") - 0.05, y=-40); ding(at("send you"))

transitions(r, ui, burns=BURNS)
bookends(r, ui)
fl.build(check=False)
fx.build()
r.snaps += [0.6, at("comes back") + 1.0, at("a day") + 0.3, C[4], r.D - 0.8]
r.build()
