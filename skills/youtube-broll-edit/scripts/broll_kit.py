"""broll_kit: the youtube-broll-edit style (between plain cuts and fully produced). The speaker keeps talking while the picture cuts
away to the thing being described: a browser on the app, the news story, a dashboard, animated to the words.

Builds on raw_kit (inserts over a render.swift base, punches from head jumps) and adds:
  - cutaway(): a full-frame capture choreographed to the words (several zooms / highlights / circles / scrolls)
  - scene(): a full-frame product scene (click_demo, screen_change, count_up)
  - side(): a figure or line in the column opposite the face, with the camera reframing to make room

    import sys, os; sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-broll-edit/scripts"))
    from broll_kit import BrollEdit
    e = BrollEdit(WORK, P_ROOT); e.punches()
    t = e.w.at("this is the menu page")
    e.cutaway("menu", t - .15, t + 7, f"{WORK}/screens/menu.png", url="example.com/menu",
              beats=[("zoom", "Order by noon", e.w.at("this line here")),
                     ("highlight", "Order by noon", e.w.at("order by noon")),
                     ("scroll", "Opening hours", e.w.at("and the hours"))])
    e.scene("pricing", a, b, "click_demo", src=f"{WORK}/screens/pricing.png",
            capture=json.load(open(f"{WORK}/screens/pricing.json")), select="#start", at_click=e.w.at("click start"))
    e.side(e.w.at("the point is"), e.w.at("the point is") + 3.2, "blur_line", side="left", text="...", accent=[...])
    e.build(sys.argv)          # --snap / --render / --assemble OUT

All times are EDITED seconds. In scene()/side() options, any key starting with "at_" is an edited time and is
converted to the insert's local clock for you. Style rules: ../reference/style.md.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-simple-cuts/scripts"))
from raw_kit import RawEdit
from inserts import Insert
from screenkit import Screen

COLS = {"left": (80, 160, 680, 760), "right": (1180, 160, 680, 760), "chest": (360, 840, 1200, 140)}
ACTIONS = ("zoom", "highlight", "underline", "circle", "box", "arrow", "focus", "unfocus", "popout", "scroll", "reset", "flat")


class BrollEdit(RawEdit):
    def cutaway(self, name, t0, t1, src, url="", beats=(), frame="browser", enter="tilt", dark=False,
                w=1500, h=900, tilt=(8, -14, -1.5)):
        """beats: [(action, find_phrase_or_None, edit_time[, {extra kwargs}]), ...] with screenkit actions
        (zoom, highlight, underline, circle, box, arrow, focus, unfocus, popout, scroll, reset, flat).
        At most two annotations on screen at once; each annotation holds until the next zoom/reset or the end."""
        ins = Insert(self.P, name, t0 - .1, t1 + .1, self.base, base_t0=self.base_t0)
        L = ins.L
        s = Screen(name, src, L(t0), L(t1), w=w, h=h, frame=frame, url=url, tilt=tilt, dark=dark)
        s.enter(L(t0), enter); s.float(L(t0) + .8, L(t1))
        marks = [b for b in beats if b[0] in ("highlight", "underline", "circle", "box", "arrow", "popout")]
        for b in beats:
            act, find, t = b[0], b[1], b[2]
            kw = dict(b[3]) if len(b) > 3 else {}
            if act not in ACTIONS: raise SystemExit(f"{name}: unknown screen action {act}")
            if find: kw["find"] = find
            if act in ("highlight", "underline", "circle", "box", "arrow", "popout") and "until" not in kw:
                nxt = [x[2] for x in beats if x[2] > t and x[0] in ("zoom", "reset", "scroll")]
                kw["until"] = L(min(nxt + [t1]) - .25)
            if act == "zoom": kw.setdefault("flat", True); kw.setdefault("pad", .2)
            getattr(s, act)(L(t), **kw)
        if len(marks) > 6: print(f"  note: {name} has {len(marks)} annotations; the limit is two on screen at once")
        s.exit(L(t1) - .35)
        ins.c.screen(s, 960, 540)
        self.sfx += [dict(t=round(ins.t0 + t, 3), kind=k, gain=g) for t, k, g in s.sfx]
        self.inserts.append(ins)
        return ins

    def scene(self, name, t0, t1, fx, frost=True, bg=None, sound=("whoosh", -30), **opts):
        """A full-frame product scene (see youtube-full-edit/scripts/fx/README.md) as a cutaway."""
        ins = Insert(self.P, name, t0 - .1, t1 + .1, self.base, frost=frost, base_t0=self.base_t0)
        for k in list(opts):
            if k.startswith("at_") and isinstance(opts[k], (int, float)): opts[k] = ins.L(opts[k])
        ins.c.fx(fx, ins.L(t0), ins.L(t1), bg=bg, **opts)
        if sound: self.sfx.append(dict(t=round(t0, 3), kind=sound[0], gain=sound[1]))
        self.inserts.append(ins)
        return ins

    def side(self, t0, t1, fx, side="left", box=None, reframe=True, sound=("pop", -31), **opts):
        """A figure/line in a column while the speaker stays on screen. The camera slides them away from it (baked in the base)."""
        b = box or COLS[side]
        ins = Insert(self.P, f"side-{fx}-{t0:.2f}".replace(".", "_"), t0 - .1, t1 + .1, self.base, frost=False, base_t0=self.base_t0)
        for k in list(opts):
            if k.startswith("at_") and isinstance(opts[k], (int, float)): opts[k] = ins.L(opts[k])
        if "words" in opts: opts["words"] = [[x, ins.L(t)] for x, t in opts["words"]]
        ins.c.fx(fx, ins.L(t0), ins.L(t1), box=b, **opts)
        if reframe and side in ("left", "right"):
            x = .045 if side == "left" else -.045
            self.zooms += [dict(t=round(t0 - .25, 3), s=1.08, dur=1.0, x=x), dict(t=round(t1 + .1, 3), s=1.0, dur=1.0, x=0)]
        if sound: self.sfx.append(dict(t=round(t0, 3), kind=sound[0], gain=sound[1]))
        self.inserts.append(ins)
        return ins
