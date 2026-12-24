#!/usr/bin/env python3
"""Worked example: a split-caption intro for an invented coffee shop video. Copy it and change the lines, times and screens.

    python3 intro.py            # writes index.html + plan.json (sounds), stills of every beat in ~/reels/split-intro-example/snaps
    python3 intro.py build      # index.html + plan.json only
    python3 intro.py render     # 4K render (add "draft" instead for a quick 1080p one)
"""
import os, sys

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-split-captions/engine"))
from courseintro import Intro, WIDE, TIGHT  # noqa: E402
from demo import project, finder  # noqa: E402

# ---- your video: replace this block with json.load of your words.json, faces.json and cuts.json -----------------
P, words, faces, cuts, A = project("split-intro-example", [
    "If they don't get a cup from you, they're going to get a cup from someone else.",
    "So when a new order comes in, the bar sees it within seconds, every single time.",
    "We sell about 340 cups a day, which is very very good.",
    "And the whole menu is only six drinks, each one simple enough to teach in a morning.",
    "By the end of this video, you will understand how I plan a full week in one page.",
    "I'm going to show you the exact menu, the exact plan, and how we use them.",
    "There are five parts to this, and they all build on each other.",
    "So let's get into it right now."])
at = finder(words)
C1, C2, C3, C4, C5, C6, C7 = cuts["cuts"]
END = cuts["total"]
D = round(END + 1.8, 3)                       # the chapter card runs on after the last word

I = Intro(P, base="base.mp4", dur=D, words=words, faces=faces, base_dur=END)

# ---- camera: centred, wide and tight alternating on jump cuts, a settle on every return from b-roll -------------
BACK = at("each one simple") - .1              # back on camera inside the fourth line
SYS = at("plan a full week") - .1              # the plan fills the screen inside the fifth line
I.cam(0, WIDE, settle=1.13, dur=.6)
I.cam(C1, TIGHT)
I.cam(C2, TIGHT, settle=1.09)
I.cam(C3, WIDE)
I.cam(BACK, WIDE, settle=1.09)
I.cam(C4, TIGHT)
I.cam(C7, WIDE, settle=1.09)

# ---- 1. cold open -----------------------------------------------------------------------------------------------
I.split(.1, C1, left=[("lead", "if they don't get a cup"), ("key", "from you,")],
        right=[("lead", "they're going to get"), ("lead", "a cup from"), ("key", "someone else.")], fade=.12)
I.burn(C1, "burn-02")

# ---- 2. b-roll: the order screen wipes in, an arrow on the new order --------------------------------------------
R = (320, 180, 1440, 810)                      # where the 1920x1080 capture sits: 0.75x
tip = (R[0] + 80 * .75 - 14, R[1] + 215 * .75)  # left edge of the first row
arrow_at = at("within seconds")
I.scene(C1, C2, I.shot(f"{A}/orders.png", R, wipe_at=C1 + .05)
        + I.arrow(arrow_at - .3, (150, 130), tip, label="within seconds", label_at=arrow_at, label_pos=(120, 60), bend=-40), push=(1.0, 1.05))

# ---- 3. a spoken number counts up -------------------------------------------------------------------------------
I.split(C2 + .04, C3, left=[("lead", "we sell about"), ("num", "340")], right=[("key", "cups a day,"), ("tuck", "very very good.")])
I.burn(C3, "burn-44")

# ---- 4. b-roll: the menu, one tile at a time --------------------------------------------------------------------
cells = [(80 + 600 * c, 180 + 420 * r, 560, 380) for r in (0, 1) for c in (0, 1, 2)]
I.scene(C3, BACK, I.pieces(f"{A}/menu.png", (1920, 1080), (180, 60, 1560, 878), cells, [C3 + .25 + .3 * k for k in range(6)]), push=(1.0, 1.05))
I.split(BACK + .05, C4, left=[("lead", "each one"), ("key", "simple")], right=[("lead", "enough to teach in"), ("key", "a morning.")])

# ---- 5. the promise ---------------------------------------------------------------------------------------------
I.split(C4 + .04, SYS, left=[("lead", "by the end of"), ("key", "this video,")], right=[("lead", "you will"), ("key", "understand")])
I.scene(SYS, C5, I.shot(f"{A}/week.png", (240, 135, 1440, 810)), push=(1.0, 1.06), whip=True)
I.burn(C5, "burn-40", gain=-25)

# ---- 6. what you'll get, then the roadmap -----------------------------------------------------------------------
I.show_card(C5, C6, "I'm going to show you", [("the exact menu", at("the exact menu")), ("the exact plan", at("the exact plan"))],
            [(f"{A}/menu.png", C5), (f"{A}/week.png", at("the exact plan"))])
I.dip(C6)
PARTS = ["Choosing the beans", "A menu of six drinks", "The morning rush", "Planning the week", "Teaching the team"]
I.roadmap(C6, C7, PARTS, first_at=C6 + .2, step=.22)

# ---- 7. the last line, then the first chapter -------------------------------------------------------------------
I.split(C7 + .04, END, left=[("lead", "let's get into it")], right=[("key", "right now.")], fade=.08)
I.burn(END, "burn-43")
I.chapter_card(END, D, "01", PARTS[0])

I.write(sfx_plan=f"{P}/plan.json")
print(f"wrote {P}/index.html ({D} s), {len(I.sfx)} sounds")

mode = sys.argv[1] if len(sys.argv) > 1 else "snap"
if mode == "render": I.render(f"{P}/intro_4k.mp4", resolution="landscape-4k")
elif mode == "draft": I.render(f"{P}/intro_draft.mp4", quality="draft")
elif mode == "snap":
    print(I.snapshot([C1 - .3, C1 + .5, arrow_at + .7, C2 + 1.6, C3 - .5, C3 + 1.2, BACK - .3, C4 - .4, SYS - .3, C5 - .5, at("the exact plan") + .8,
                      C7 - .4, END - .35, D - .4], f"{P}/snaps"))
