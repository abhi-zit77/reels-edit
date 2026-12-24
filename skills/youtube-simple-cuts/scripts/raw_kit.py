"""raw_kit: the youtube-simple-cuts style on top of youtube-full-edit's engine (ytkit, inserts, screenkit, fx).

    import sys, os; sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-simple-cuts/scripts"))
    from raw_kit import RawEdit
    e = RawEdit(WORK, P_ROOT)                     # e.g. ~/reels/<project>/work, ~/reels/<project>/gfx (base.mp4 lives here)
    e.punches()                                   # alternate 1.08 / 1.0 at visible head jumps (headdiff.txt)
    t = e.w.at("look at this headline")
    e.receipt("menu", t - .2, t + 7.5, f"{WORK}/screens/menu.png", url="example.com/menu",
              highlight=("the passage being read", e.w.at("the passage being read")))
    e.comment("c03", e.w.at("next comment"), e.w.at("so here's", end=True), "@viewer",
              "Do you need a big oven to start baking at home?", read=("do you need", "at home"))
    e.dissolve(e.w.at("okay so switching gears"))  # topic change; snapped to the nearest cut before it
    e.build(sys.argv)                             # writes plan.json + inserts; --snap / --render / --assemble OUT

Every time is EDITED time (seconds on the cut timeline). Rules live in ../reference/style.md.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from ytkit import Words, contact_sheet
from inserts import Insert, assemble, sfx_events
from screenkit import Screen

LEFT = (80, 560, 780, 360)       # comment cards: left column, under the face line, clear of the face keep-out


class RawEdit:
    def __init__(self, work, root, base_t0=0.0, plan_dir=None):
        """base_t0: edit time where base.mp4 starts. 0 for the full video; S when base.mp4 is a `4k:S:dur` sample.
        plan_dir: where plan.json goes for render.swift (default <work>/plan)."""
        self.W, self.P, self.base_t0 = work, root, base_t0
        self.plan_dir = plan_dir or f"{work}/plan"
        self.w = Words(work)
        self.base = f"{root}/base.mp4"
        self.zooms, self.sfx, self.inserts = [dict(t=0.0, s=1.0, dur=0)], [], []

    # ---- camera: honest jump cuts --------------------------------------------------------------------------
    def punches(self, thresh=5.5, s=1.08):
        """Hard punch-in / punch-out alternation at cuts whose head jump scores >= thresh (cutdiff)."""
        if not os.path.exists(f"{self.W}/headdiff.txt"): raise SystemExit("score the cuts first: ~/reels/_tools/cutdiff SRC edl.json > headdiff.txt")
        scores = [float(x) for x in open(f"{self.W}/headdiff.txt").read().replace("\n", ",").split(",") if x.strip()]
        cuts, zin = self.w.cuts(), False
        for t, sc in zip(cuts, scores):
            if sc >= thresh:
                zin = not zin
                self.zooms.append(dict(t=round(t, 3), s=s if zin else 1.0, dur=0))
        return self

    def push(self, t, s=1.06, dur=1.4):
        """The one slow push-in a section gets, on the line that is the point."""
        self.zooms.append(dict(t=round(t, 3), s=s, dur=dur))

    # ---- receipts: the real thing, full frame, while the speaker keeps talking --------------------------------------
    def receipt(self, name, t0, t1, src, url="", frame="browser", highlight=None, focus=None, circle=None,
                tilt=(6, -12, -1), dark=False, push=True):
        """A capture full-frame over frosted footage. ONE annotation at most: highlight | focus | circle, each
        (find_phrase, edit_time). The page drifts in slowly (push) and leaves on t1."""
        if sum(a is not None for a in (highlight, focus, circle)) > 1: raise SystemExit(f"{name}: one annotation per receipt")
        ins = Insert(self.P, name, t0 - .1, t1 + .1, self.base, base_t0=self.base_t0)
        L = ins.L
        s = Screen(name, src, L(t0), L(t1), w=1500, h=900, frame=frame, url=url, tilt=tilt, dark=dark)
        s.enter(L(t0), "tilt"); s.float(L(t0) + .8, L(t1))
        if push: s.flat(L(t0) + 1.0, dur=1.6)
        if highlight: s.zoom(L(highlight[1]) - .5, find=highlight[0], pad=.22, flat=True); s.highlight(L(highlight[1]), find=highlight[0], until=L(t1) - .3)
        if focus: s.zoom(L(focus[1]) - .5, find=focus[0], pad=.3, flat=True); s.focus(L(focus[1]), find=focus[0])
        if circle: s.circle(L(circle[1]), find=circle[0], until=L(t1) - .3)
        s.exit(L(t1) - .35)
        ins.c.screen(s, 960, 540)
        self.sfx += [dict(t=round(ins.t0 + t, 3), kind=k, gain=g) for t, k, g in s.sfx]
        self.inserts.append(ins)
        return ins

    # ---- comment cards ------------------------------------------------------------------------------------
    def comment(self, name, t0, t1, handle, text, read=None, age="", likes="", index="", box=LEFT):
        """read=(first_words, last_words) said aloud while reading; those words light up on their spoken times."""
        ins = Insert(self.P, name, t0 - .1, t1 + .1, self.base, frost=False, base_t0=self.base_t0)
        o = dict(handle=handle, text=text, age=age, likes=likes, index=index)
        if read:
            a, b = self.w.at(read[0], after=t0 - 1), self.w.at(read[1], after=t0 - 1, end=True)
            o["read"] = [[x, ins.L(t)] for x, t in self.w.words(a, b + .01)]
        ins.c.fx("comment_card", ins.L(t0), ins.L(t1), box=box, **o)
        self.sfx.append(dict(t=round(t0, 3), kind="pop", gain=-33))
        self.inserts.append(ins)
        return ins

    # ---- the one transition -------------------------------------------------------------------------------
    def dissolve(self, t, half=.45):
        """soft_blur across the cut nearest to (and not after) t: a topic change."""
        cut = max([c for c in self.w.cuts() if c <= t + .05] or [t])
        ins = Insert(self.P, f"dissolve-{cut:.2f}".replace(".", "_"), cut - half, cut + half, self.base, frost=False, base_t0=self.base_t0)
        ins.c.fx("soft_blur", 0, ins.c.D, target="#cam", cut=ins.L(cut))
        self.inserts.append(ins)
        return ins

    # ---- build --------------------------------------------------------------------------------------------
    def build(self, argv=()):
        plan = f"{self.plan_dir}/plan.json"
        os.makedirs(os.path.dirname(plan), exist_ok=True)
        if os.path.exists(plan): os.remove(plan)
        sfx_events(plan, self.sfx)
        import json
        p = json.load(open(plan)); p["zooms"] = sorted(self.zooms, key=lambda z: z["t"]); p["total"] = self.w.tm.total
        json.dump(p, open(plan, "w"), indent=1)
        for i in self.inserts: i.write()
        print(f"plan: {len(p['zooms'])} camera events, {len(self.sfx)} sfx; {len(self.inserts)} inserts")
        if "--snap" in argv:
            for i in self.inserts: print("  sheet:", i.snapshot())
        if "--render" in argv:
            for i in self.inserts: i.render(); print("  rendered", i.name)
        if "--assemble" in argv:
            out = argv[list(argv).index("--assemble") + 1]
            assemble(self.base, self.inserts, out)
