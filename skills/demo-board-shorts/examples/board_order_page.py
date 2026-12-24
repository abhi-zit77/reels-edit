import os, sys
# EXAMPLE 1: the board, with the head breakout. python3 board_order_page.py <reel dir> <composition dir>
# A made-up bakery explains why it moved its orders onto one page. The names, numbers and pages are invented.
# It shows most of the scene shapes: a site with a cursor, tiles that arrive on their word, a phone in canvas, a list
# that comes back later with more filled in (the thread), a number stacked over it on plasma, a menu the camera pushes
# in on, a 3D deck of three choices, a text thread, and the comment CTA.
# The spoken lines ("|" is a jump cut, C[0] to C[8]):
#   Your next bakery customer might not call you at all. | They order on their phone while they wait in line. |
#   Most shops get orders by phone, by text and by email. | And every one of them lands in a different place. |
#   One order page puts all of them in a single list, and ours fills ninety orders a week. | Here is how you set it up. |
#   Open your site, click share, and copy the link. | Then pick how people pay, how they collect, and what day it is
#   ready. | The next order shows up here, and your customer gets a text. | Comment the word order and I will send you
#   the checklist.
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "paper-pop-out/scripts"))
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "demo-board-shorts/scripts"))
from paperkit import PaperReel, react
from uikit import UI, Flow, Board, ico, phone, lock, ios, chat, site, CURSOR_SVG
from fxkit import FXKit

RD, P = sys.argv[1], sys.argv[2]
FACE = (0.51, 0.40)                  # the point between the eyes, as fractions of the source frame: measure yours
CROP = None                          # (x, y, w, h) in base.mp4 px around the head: gives the crisp cut-out. None = soft matte
r = PaperReel(RD, P, pop=True, face=FACE, keywords=["phone", "line", "up", "order"])
ui = UI(r)
ui.IG_PROFILE = dict(ui.IG_PROFILE, user="cornerbakery", name="Corner Bakery")
fl = Flow(r, ui, breakout=dict(crop=CROP))
bd = Board(fl)
K = FXKit(r, ui, bd)
at, J, C, ACC = r.at, ui.js, r.cuts, "__ACC__"

# ---------------- states: a move on every cut ----------------
fl.state(0, "split")               # the hook, with the head breakout from frame one
fl.cut(C[0], "full")               # they order on their phone
fl.cut(C[1], "split")              # phone, text, email
fl.cut(C[2], "canvas")             # every one lands in a different place
fl.cut(C[3], "split")              # one list, ninety orders
fl.cut(C[4], "full")               # here is how
fl.cut(C[5], "split")              # open, share, copy
fl.cut(C[6], "canvas")             # three choices, as a deck
fl.cut(C[7], "split")              # the list again, one order longer
fl.state(at("your customer") - 0.15, "canvas")   # the text
fl.cut(C[8], "split")              # the CTA

r.css.append(f"""
.xtag{{position:absolute;left:34px;top:34px;height:44px;padding:0 16px;border-radius:12px;background:#1F1E1C;color:#fff;display:flex;
  align-items:center;font-weight:700;font-size:21px;white-space:nowrap}}
.xtag b{{position:absolute;left:16px;font-weight:700;opacity:0}}
.xtile{{width:270px;height:300px;border-radius:30px;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:20px;
  font-weight:800;font-size:34px;letter-spacing:-.02em;box-shadow:0 26px 50px -28px rgba(30,26,20,.45),0 0 0 2px #ECE9E1}}
.xtile em{{font-style:normal;font-weight:600;font-size:22px;color:#8C897F}}
.xlist{{position:absolute;inset:0;background:#fff;padding:28px 38px}}
.xlist h3{{margin:0 0 10px;font-size:32px;font-weight:800;letter-spacing:-.02em;display:flex;align-items:center;gap:12px}}
.xrow{{display:flex;align-items:center;gap:18px;height:88px;border-top:1.5px solid #F1EEE7;font-size:27px;font-weight:700;white-space:nowrap}}
.xrow span{{margin-left:auto;font-weight:600;font-size:22px;color:#8C897F}}
.xcard{{position:absolute;inset:0;display:flex;align-items:center;gap:34px;padding:0 50px}}
.xcard .n{{font-size:46px;font-weight:800;letter-spacing:-.03em}}
.xcard .d{{font-size:27px;font-weight:600;color:#6B6860;margin-top:8px}}
""")

# ================= S0: the shop's site, the visitor turns out to be an order =================
tag = f'<div class="xtag" id="s0_tag"><span id="s0_a">Caller</span><b id="s0_b">Online order</b></div>'
cur = f'<div class="uicur" id="s0_cur">{CURSOR_SVG}{tag}</div><div class="uirip" id="s0_rip"></div>'
bd.scene(0, ui.win(30, 250, 1020, 560, "cornerbakery.example", site("s0")) + cur, rect=(30, 250, 1020, 560))
t = at("might not")
ui.move("s0", [(0.0, 980, 760), (at("customer"), "#s0_call", [0, 40]), (t - 0.1, "#s0_form", [-40, -60]), (t + 0.5, "#s0_form", [20, 120], "click")])
J(f'UIK.setAt("#s0_tag", {t:.3f}, {{backgroundColor: "{ACC}", width: 158}}, {{backgroundColor: "#1F1E1C", width: 98}});'
  f'UIK.setAt("#s0_a", {t:.3f}, {{opacity: 0}}, {{opacity: 1}}); UIK.setAt("#s0_b", {t:.3f}, {{opacity: 1}}, {{opacity: 0}});')
K.pop(t); K.tick(t + 0.5)

# ================= S1: phone, text, email, each on its word =================
kinds = [("phone", "Calls", "6 today", at("by phone") + 0.15), ("msg", "Texts", "9 today", at("by text") + 0.15), ("mail", "Email", "4 today", at("by email") + 0.15)]
tiles = "".join(f'<div class="xtile" id="s1_{k}">{ico(i, 88, ACC, 1.8)}{n}<em>{d}</em></div>' for k, (i, n, d, _) in enumerate(kinds))
bd.scene(C[1], f'<div style="position:absolute;left:90px;top:300px;width:900px;display:flex;justify-content:space-between">{tiles}</div>', rect=(70, 280, 940, 380))
for k, (*_, tk) in enumerate(kinds):
    K.fx("deal", f"#s1_{k}", tk, x=-120 + 120 * k, y=220, rot=[-9, 5, 9][k]); K.pop(tk)

# ================= S2 (canvas): the phone fills up =================
notes = [("phone", "Phone", "Missed call", "Front counter"), ("msg", "Messages", "Can I get 12 rolls?", "For Saturday morning"), ("mail", "Mail", "Birthday cake", "Is Friday still open?")]
inner = lock('<div class="ntfs">' + "".join(ios(f"s2_{k}", ico(i, 34, ACC, 2), a, t_, b) for k, (i, a, t_, b) in enumerate(notes)) + '</div>')
bd.scene(C[2], phone(270, 200, 540, 1040, inner))
for k in range(3):
    tk = at("every one") + 0.1 + react(k, 3.4)
    J(f'UIK.show("#s2_{k}", {tk:.3f}, {{y: 40}});'); K.tick(tk)

# ================= S3: one list (the thread), then its number on plasma =================
def order_list(pid, extra=False):
    rows = [("phone", "12 dinner rolls", "Sat 8:00"), ("msg", "Lemon cake", "Fri 3:00"), ("mail", "2 rye loaves", "Sun 9:00")]
    if extra: rows = [("cal", "Birthday cake", "New")] + rows[:2]
    return (f'<div class="xlist"><h3>{ico("form", 36, ACC, 2.2)}Orders</h3>'
            + "".join(f'<div class="xrow" id="{pid}_{k}">{ico(i, 34, "#55534C", 2)}{n}<span>{d}</span></div>' for k, (i, n, d) in enumerate(rows)) + '</div>')
bd.card(C[3], order_list("s3"))
for k in range(3):
    tk = at("puts all") + react(k, 2.6)
    J(f'UIK.show("#s3_{k}", {tk:.3f}, {{x: -40, y: 0}});'); K.tick(tk)
bd.stack(at("and ours") - 0.1, '<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff">'
         '<div id="s3_n" style="font-family:\'DM Serif Display\',serif;font-style:italic;font-size:230px;line-height:1">0</div>'
         '<div class="mn2" style="font-size:28px;letter-spacing:.06em">ORDERS A WEEK</div></div>', bg="plasma", until=C[4] + 0.5)
K.count("#s3_n", 0, 90, at("ninety") - 0.5, at("ninety") + 0.25); K.ding(at("ninety") + 0.25)

# ================= S4: share, copy the link =================
menu = ui.share_menu("s4", 616, 72, items=[("Copy link", "link"), ("Email it", "mail"), ("Add to home screen", "app")])
body = ('<div style="position:absolute;right:20px;top:16px" class="clpill dk" id="s4_share">' + ico("share", 18, "#fff", 2.2) + 'Share</div>'
        '<div style="position:absolute;left:44px;top:120px;font-weight:800;font-size:58px;letter-spacing:-.03em">Order page</div>'
        '<div style="position:absolute;left:44px;top:206px;font-size:27px;color:#6B6860;font-weight:600">Cakes, rolls and loaves, ready by Friday</div>')
i4 = bd.scene(C[5], ui.win(60, 250, 960, 520, "cornerbakery.example", body + menu) + ui.cursor("s4"), rect=(60, 250, 960, 520))
ui.move("s4", [(C[5] + 0.2, 420, 700), (at("click share") + 0.25, "#s4_share", "click"), (at("copy the") + 0.1, "#s4_mi0", [-40, 0], "click")])
J(f'UIK.show("#s4_menu", {at("click share") + 0.32:.3f}, {{y: -14, s: .98}}); UIK.setAt("#s4_mi0", {at("copy the") + 0.12:.3f}, {{background: "#F4EFE9"}}, {{background: "rgba(0,0,0,0)"}});')
bd.zoom(at("click share") - 0.1, i4, (560, 260, 470, 330))         # in on the menu as it opens
K.tick(at("click share") + 0.25); K.tick(at("copy the") + 0.1)

# ================= S5 (canvas): three choices as a 3D deck =================
def choice(icon, name, desc):
    return f'<div class="xcard">{ico(icon, 120, ACC, 1.7)}<div><div class="n">{name}</div><div class="d">{desc}</div></div></div>'
bd.deck(C[6], [choice("calc", "Pay", "Card now, or at pickup"), choice("box", "Collect", "Counter or delivery"), choice("cal", "Ready day", "You set the cut-off")],
        beats=[at("people pay") + 0.1, at("they collect") + 0.1, at("what day") + 0.2], size=(820, 400), until=C[7] + 0.6)
for w in ("people pay", "they collect", "what day"): K.pop(at(w) + 0.1, -37)

# ================= S6: the list comes back, one order longer =================
bd.card(C[7], order_list("s6", extra=True))
tn = at("shows up")
J(f'UIK.show("#s6_0", {tn:.3f}, {{x: 0, y: -50}}); UIK.setAt("#s6_0", {tn:.3f}, {{color: "{ACC}"}}, {{color: "#1F1E1C"}});'); K.ding(tn + 0.1)

# ================= S7 (canvas): the customer's text =================
th = chat("s7", "Corner Bakery", [("l", "Got it. Your cake will be ready Friday at 3:00."), ("r", "Perfect, thank you!")], initial="C")
bd.scene(at("your customer") - 0.05, phone(270, 200, 540, 1040, th))
J(f'UIK.show("#s7_b0", {at("gets a") + 0.05:.3f}, {{y: 30}}); UIK.show("#s7_b1", {at("gets a") + 0.75:.3f}, {{y: 30}});'); K.pop(at("gets a") + 0.05)

# ================= the CTA =================
w = at("order and")
K.cta(C[8], "ORDER", "example.com/checklist", t_word=w, t_word_end=w + 0.35, t_send=at("send you"), message="Here is the checklist")

fl.build()
r.snaps += [0.6, C[1] + 2.0, C[2] + 1.4, at("ninety") + 0.4, at("copy the") + 0.3, at("they collect") + 0.2, at("gets a") + 0.9, r.D - 0.8]
r.build()
