import os, sys
# template.py <reel dir> <composition dir>
# An example reel script for the paper pop-out style. Copy it to <reel dir>/reel.py and rewrite every beat for your
# moment: each time comes from r.at("spoken words") in YOUR transcript, so the phrases below are placeholders.
# The example moment (about 45 s): a baker tells how a shop that lived on the phone moved its orders into one system.
# "These two are on the phone all day long. ... and with that they're trying to bake bread and manage a shop. How many
#  calls do I have to make in a day? So what we did is we connected the tools they already had, like Google, Zoom,
#  Google Docs, Google Sheets and QuickBooks. We built one order board. It managed the phone, it managed all of the
#  schedule and the Zoom calls. So you go from only 20 orders a week to now 90 a week. Imagine that."
# Plan one visual per spoken line, then check the pacing line build() prints.
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "paper-pop-out/scripts"))
from paperkit import PaperReel, react

RD, P = sys.argv[1], sys.argv[2]
WORK = os.path.dirname(os.path.dirname(os.path.abspath(RD)))
r = PaperReel(RD, P, keywords=["long", "bread", "shop", "tools", "board", "orders", "calls", "schedule"],
              face=(0.51, 0.40))                       # where the face sits in the source frame (0-1)
at = r.at
sc = lambda n: f"{WORK}/screens/{n}.png"               # captures made with long-video-to-reels/scripts/capture.mjs

# ---------- the shot list: a new visual every 1.5-3 s ----------
s_full1 = at("all day") - 0.05
s_jobs = at("and with that") - 0.03
s_shop = at("and manage") - 0.05
s_calls = at("how many") - 0.03
s_sys = at("what we did") - 0.02
s_tools = at("we connected") - 0.03
s_board = at("we built") - 0.04
s_made = at("it managed the phone") - 0.03
s_sched = at("it managed all") - 0.03
s_zoom2 = at("and the Zoom") - 0.03
s_go = at("you go from") - 0.02
s_20 = at("only 20") - 0.02
s_now = at("to now") - 0.02
s_90 = at("90 a week") - 0.02
s_end = at("imagine") - 0.05

for t, l in [(0, "split"), (s_full1, "full"), (s_jobs, "split"), (s_shop, "full"), (s_calls, "split"), (s_sys, "full"),
             (s_tools, "split"), (s_made, "full"), (s_sched, "split"), (s_go, "full"), (s_20, "split"), (s_now, "full"),
             (s_90, "split"), (s_end, "full")]:
    r.layout(t, l)
r.auto_punch(0.10)
r.push(s_end, 1.08, 1.4)

# ---------- "these two are on the phone": missed calls on the paper ----------
r.panel(0, s_full1)
r.notifs([("missed", "Missed call", "Front counter · 2 missed calls", 0.0),
          ("missed", "Missed call", "Flour delivery", at("phone"))], t1=s_full1, zone="card", scale=.78)

# ---------- "trying to bake bread": the day's jobs ----------
r.checklist([("Shape 60 loaves", at("bake")), ("Load the van", at("bread"))], s_jobs, s_shop,
            title="Before 7am", zone="card", w=780)

# ---------- "how many calls": the calls keep coming ----------
r.panel(s_calls, s_sys)
r.notifs([("missed", "Missed call", "Corner cafe", s_calls + 0.3),          # after the camera move settles
          ("missed", "Missed call", "Wedding cake order", at("calls", after=s_calls)),
          ("phone", "Voicemail", "\"Can I change my order?\"", at("in a day"))], t1=s_sys, zone="card", scale=.78)

# ---------- every tool that is named gets its own b-roll card ----------
# (stage is picked from each page's brightness: white pages on the light stage, dark pages on the blur)
r.logos(["google", "zoom", "googledocs", "googlesheets", "quickbooks"], times=[s_tools + 0.3 + react(k, 1.8) for k in range(5)],
        t1=at("like Google") - 0.05, zone="card", size=140, gap=22)
r.broll(sc("google-home"), at("like Google") - 0.03, at("Zoom") - 0.03, pos="50% 0%")
r.broll(sc("zoom-home"), at("Zoom") - 0.03, at("Google Docs") - 0.03, pos="50% 0%")
r.broll(sc("docs-home"), at("Google Docs") - 0.03, at("Google Sheets") - 0.03, pos="50% 0%")
r.broll(sc("sheets-home"), at("Google Sheets") - 0.03, at("and QuickBooks") - 0.03, pos="50% 0%")
r.broll(sc("quickbooks-home"), at("and QuickBooks") - 0.03, s_board, pos="50% 20%")

# ---------- "we built one order board": a live table on the paper ----------
r.rows("Order board", ["Order", "From", "Status"],
       [(["Sourdough x12", "Website"], "New", at("order")),
        (["Birthday cake", "Phone"], "Baking", at("board") + 0.3)],
       s_board + 0.1, s_made, zone="card", w=864)

# ---------- "all of the schedule and the Zoom calls" ----------
r.checklist([("Tue 6am · Farmers market", at("schedule")), ("Thu 2pm · Cake tasting", at("schedule") + 0.45)],
            s_sched, s_zoom2, title="This week", zone="card", w=780)
r.broll(sc("zoom-home"), s_zoom2, s_go, pos="50% 100%")

# ---------- 20 -> 90 orders a week ----------
r.number(s_20, s_now, 20, label="ORDERS A WEEK")
r.number(s_90, s_end, 90, frm=20, label="ORDERS A WEEK", land=at("90") + 0.3, start=s_90)

r.build()
