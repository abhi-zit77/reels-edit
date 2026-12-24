"""broll_template.py [work folder] [--snap] [--render] [--assemble OUT]: the youtube-broll-edit style on 40 s of invented lines.

The page that is named fills the frame and is worked through on the words (zoom, then highlight), a cursor clicks the button on "click",
and one serif line sits beside the speaker on the point. Without a work folder it sets up the example project in
~/reels/broll-example with a stand-in for the footage.

For your video: copy it to <project>/work/build.py, delete the example branch, and replace the beats. For a short sample render see
youtube-simple-cuts/scripts/raw_template.py (base_t0).
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-broll-edit/scripts"))
from broll_kit import BrollEdit

if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
    W = os.path.abspath(sys.argv[1]); P = os.path.join(os.path.dirname(W), "gfx"); SCR = f"{W}/screens"
else:
    from example_project import setup
    W, P, SCR = setup("broll-example")

e = BrollEdit(W, P)
at = e.w.at
e.punches()

# "This is the menu page we use, and this line here says ...": the real page, choreographed to the words.
t = at("this is the menu page")
e.cutaway("menu", t - .15, at("the next morning", end=True) + .7, f"{SCR}/menu.png", url="example.com/menu",
          beats=[("zoom", "Order by noon for the next morning", at("this line here")),
                 ("highlight", "Order by noon for the next morning", at("order by noon"))])

# "You just click start an order": a product scene, the click on the word.
e.scene("start", at("and if you want") - .1, at("you are done", end=True) + .6, "click_demo", src=f"{SCR}/menu.png", url="example.com/menu",
        capture=json.load(open(f"{SCR}/menu.json")), select="#start", at_click=at("click start"), note="Order started", accent=["started"])

# The point: a line beside the speaker, and the camera slides them over to make room.
a = at("good flour")
e.side(a - .1, at("makes it easy", end=True) + .6, "blur_line", side="left", align="left", words=e.w.words(a, at("makes it easy", end=True) + .05), accent=["easy"])

e.build(sys.argv)
