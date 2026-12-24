#!/usr/bin/env python3
"""Worked example: one body chapter of the invented coffee shop video, pace="body". A chapter card, a screen with slow zooms and the
live camera in the corner, then the camera with sparse captions and one more look at the screen.

    python3 body.py            # index.html, plan.json, plan_comp.json and stills in ~/reels/split-body-example/snaps
    python3 body.py build      # files only
    python3 body.py render     # 4K render
"""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-split-captions/engine"))
from courseintro import Intro, WIDE, TIGHT  # noqa: E402
from demo import project, finder  # noqa: E402

# ---- your video: replace this block with json.load of your words.json, faces.json and cuts.json -----------------
P, words, faces, cuts, A = project("split-body-example", [
    "This is the whole week on one page, and every row is one job. On Tuesday, somebody will clean the grinder, and on Friday, we count the stock. "
    "That is all of it, nothing is hidden in another list.",
    "What I like about this is that nobody has to ask me what comes next. They look at the wall, instead of waiting for me.",
    "Some weeks we skip the tasting. It is totally optional.",
    "Now go back to the page for a second. Look at Wednesday, where we try one new recipe with the team.",
    "That is how the menu stays fresh, without changing it every month."])
SCREEN = f"{A}/recording.png"                      # a still here; with your own video, "screen.mp4": the recording cut with the same list as the base
CARD = 2.6                                    # the chapter card before the cut
at = finder(words, shift=CARD)                # phrase -> composition time
C1, C2, C3, C4 = [round(CARD + x, 3) for x in cuts["cuts"]]
END = cuts["total"]
D = round(CARD + END + .25, 3)

B = Intro(P, base="base.mp4", dur=D, words=words, faces=faces, base_dur=END, base_at=CARD, pace="body")

# ---- the chapter card: where we are in the video ----------------------------------------------------------------
PARTS = ["Choosing the beans", "A menu of six drinks", "The morning rush", "Planning the week", "Teaching the team"]
B.fade(0, .3)
B.progress_card(0, CARD, PARTS, idx=3)
B.burn(CARD, "burn-44", gain=-30)             # the one burn per chapter: out of the card

# ---- the screen, framed: zoom to what is named, the whole page again on the way out -----------------------------
PIP = (1420, 40, 424, 432)                    # the live camera, over the recorder's own bubble at the top right
BUBBLE = (1496, 40, 1874, 426)                # that bubble in recording px
B.screen(CARD, C1, SCREEN, pip=PIP, hide=BUBBLE,
         zooms=[(at("On Tuesday") - .2, 1.5, (690, 500)), (at("on Friday") - .2, 1.5, (690, 760)), (at("That is all") - .2, 1.0, None)])

# ---- on camera: centred, wide and tight on jump cuts, a gentle settle on every return ---------------------------
B.cam(C1, WIDE, settle=True)
B.cam(C2, TIGHT)
B.cam(C4, WIDE, settle=True)
B.split(at("instead of waiting") - .05, C2 - .15, left=[("lead", "instead of")], right=[("key", "waiting"), ("tuck", "for me.")])

# ---- one b-roll beat: back on the page, an arrow and a typed label ----------------------------------------------
WED = (690, 470)
B.screen(C3, C4, SCREEN, pip=PIP, hide=BUBBLE, zooms=[(at("Look at Wednesday") - .3, 1.6, WED)])
t = at("with the team")
pt = lambda x, y: B.screen_pt(B.last_screen, t, x, y)     # recording px -> screen px while the zoom holds
lx, ly = pt(420, 448)
ax, ay = pt(985, 474)                                     # just left of "try one new recipe"
arrow = B.arrow(t - .1, (lx + 290, ly + 30), (ax, ay), label="with the team", label_at=t, label_pos=(lx, ly), bend=0,
                label_style="color:#1d1b18;text-shadow:none")      # dark type: this screen is light
B.c.html(f'<div id="ar_wrap" style="position:absolute;inset:0;z-index:31;opacity:0">{arrow}</div>')
B.js(f'tl.set("#ar_wrap",{{opacity:1}},{t - .15:.3f});tl.set("#ar_wrap",{{opacity:0}},{C4:.3f});')

B.split(at("without changing"), D - .5, left=[("lead", "without")], right=[("lead", "changing it"), ("key", "every month.")])
B.fade(D - .45, .45, out=True)

# ---- files: plan.json in edit time for render_reel, plan_comp.json in composition time for finish_body.py --------
B.write(f"{P}/plan_comp.json")
comp = json.load(open(f"{P}/plan_comp.json"))
edit = [dict(e, t=round(e["t"] - CARD, 3)) for e in comp["sfx"] if CARD - .02 <= e["t"] < CARD + END - .05]
json.dump({"fade": False, "sfx": edit}, open(f"{P}/plan.json", "w"), indent=1)
print(f"wrote {P}/index.html ({D} s), {len(comp['sfx'])} sounds ({len(edit)} inside the cut)")

mode = sys.argv[1] if len(sys.argv) > 1 else "snap"
if mode == "render": B.render(f"{P}/body_4k.mp4", resolution="landscape-4k")
elif mode == "draft": B.render(f"{P}/body_draft.mp4", quality="draft")
elif mode == "snap":
    print(B.snapshot([1.6, CARD + 1, at("On Tuesday") + 1.5, at("on Friday") + 1.5, C1 - .3, C1 + 1.5, C2 - .4, C2 + 1, C4 - .3, D - .8], f"{P}/snaps"))
