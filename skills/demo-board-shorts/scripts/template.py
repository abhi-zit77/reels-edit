import os, sys
# reel.py <reel dir> <composition dir>   (copy to $RD/reel.py, then replace every example scene with this reel's)
# demo-board-shorts: one board under the speaker's camera, the board camera flies scene to scene along lines, the
# speaker is on screen about 70% of the time, and every jump cut sits inside a state change. Read SKILL.md first;
# whole worked reels are in ../examples/.
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "paper-pop-out/scripts"))
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "demo-board-shorts/scripts"))
from paperkit import PaperReel, react
from uikit import UI, Flow, Board, ico, app_icon, claude_mark, phone, lock, ios, chat, site, quote_calc, E

RD, P = sys.argv[1], sys.argv[2]
WORK = os.path.dirname(os.path.dirname(os.path.abspath(RD)))
r = PaperReel(RD, P, pop=False, keywords=["apps", "business"])     # keywords: the big word in two-tier lines on the full shot
ui = UI(r)
fl = Flow(r, ui)
bd = Board(fl)
# with the head breakout instead: PaperReel(..., pop=True, face=(eyes x, eyes y)) and
# Flow(r, ui, breakout=dict(crop=(x, y, w, h)))   crop: a box round the head in base.mp4 px, with room for leans
at, lg, J = r.at, r.logo_svg, ui.js
tick = lambda t, g=-36: r.sfx(t, "tick", g)
img = lambda path: r._asset(path)
C = r.cuts                                                         # every jump cut needs a state change around it

# ---------------- 1. states: decide these FIRST, from the cut list ----------------
# full = the full shot | split = board over the band | canvas = band slides away, board fills the frame.
# fl.cut(c, s) centres a move on cut c; fl.state(t, s) moves anywhere inside a take. Alternate so every cut flips state,
# keep canvas to short stretches (phones, tall demos), and put claims and the payoff on the full shot.
fl.state(0, "split")                          # the hook: a capture or the first demo, the line in serif caps
fl.state(at("second phrase") - 0.1, "full")   # (example anchor: replace)
fl.cut(C[0], "split")
fl.cut(C[1], "canvas")
fl.cut(C[2], "full")
# ... one line per cut; build() prints "board: JUMP CUTS SHOWING at [...]" if any cut isn't inside a move

# ---------------- 2. scenes, in the order they are said ----------------
r.serif(0, at("second phrase") - 0.1)
bd.image(0, img(f"{WORK}/screens/page.png"))                      # scene 0: a capture of a public page

p = "s1"                                                           # scene 1: a window with a cursor clicking through
i = bd.scene(C[0], ui.win(60, 250, 960, 660, "Claude", ui.claude(p, "Chats", ["Recent chat"], "", "")) + ui.cursor(p))
ui.move(p, [(C[0] + 0.2, 760, 820), (at("click word"), f"#{p}_nav_artifacts", "click")])
bd.zoom(at("click word") - 0.4, i, (40, 290, 440, 420))           # push in on what is being named
tick(at("click word"))

# the next step of the same thing, in place: the number rides up over its report, white type on a plasma ground
# bd.stack(at("number word") - 0.2, '<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#fff">93%</div>', bg="plasma")
# options compared: a 3D deck the camera dives through on the words (canvas state); `end` pulls back to the whole deck
# bd.deck(C[3], [card_a, card_b, card_c], beats=[C[3] + 0.35, at("b word"), at("c word")], end=at("recap word"))

# a card that comes back: build it again later with the earlier state preset (tl.set at 0) and reveal the next part
# a counter: UIK.count("#id", 0, 93, t0, land, {suf: "%"}) and r.sfx(land, "ding", -36)

fl.build()
r.snaps += [0.0, 2.0, 4.0]
r.build()
