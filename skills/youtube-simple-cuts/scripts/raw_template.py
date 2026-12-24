"""raw_template.py [work folder] [--snap] [--render] [--assemble OUT]: the youtube-simple-cuts style on 40 s of invented lines.

A topic-change dissolve, one receipt (a menu page with the line being read marked) and one comment card. Without a work folder it
sets up the example project in ~/reels/simple-cuts-example with a stand-in for the footage.

For your video: copy it to <project>/work/build.py, delete the example branch, and replace the beats.
For a 2 minute sample, render the base for just that range and say where it starts:
    ~/reels/_tools/render SRC work/edl.json gfx/base.mp4 work/plan 4k:<S>:<dur>   ->  RawEdit(W, P, base_t0=S)
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-simple-cuts/scripts"))
from raw_kit import RawEdit

if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
    W = os.path.abspath(sys.argv[1]); P = os.path.join(os.path.dirname(W), "gfx"); SCR = f"{W}/screens"
else:
    from example_project import setup
    W, P, SCR = setup("simple-cuts-example")

e = RawEdit(W, P)
at = e.w.at
e.punches()

# Topic change: one calm dissolve on the cut.
e.dissolve(at("okay so switching gears"))

# Receipt: the page is named, so show it, and mark the line that is read out.
t = at("this is the menu page")
e.receipt("menu", t - .15, at("the next morning", end=True) + .8, f"{SCR}/menu.png", url="example.com/menu",
          highlight=("Order by noon for the next morning", at("order by noon")))

# Comment card: up while the question is read, gone when the answer starts.
e.comment("comment-03", at("do you need"), at("short answer") + .4, "@viewer", "Do you need a big oven to start baking at home?",
          read=("do you need", "at home"), index="03 / 15")

e.build(sys.argv)
