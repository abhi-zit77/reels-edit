"""inserts.py: long-form b-roll and screen cutaways without rendering the whole video in HyperFrames.

A 30-60 minute edit is too long to push through a browser frame by frame. Instead the base clip comes from
render.swift as usual (cuts, punch-ins and the mixed audio baked in), each cutaway is rendered as its own short
opaque HyperFrames clip with the matching slice of footage inside it (so glass and frost can blur the speaker), and one
ffmpeg pass lays the clips over the base at their edit times. The voice never stops: the base audio runs under.

    from inserts import Insert, assemble
    ins = Insert(P_ROOT, "03-product-site", t0=412.30, t1=419.80, base=f"{P_ROOT}/base.mp4")
    ins.c.fx("click_demo", ins.L(412.40), ins.L(419.6), src=".../product.png", ...)   # ins.L(edit_t) -> local time
    ins.write(); ins.render()                                  # -> <P_ROOT>/inserts/03-product-site/insert.mp4
    assemble(f"{P_ROOT}/base.mp4", [ins, ...], out_mp4)        # one pass, base audio copied

Insert edges: the clip itself owns its entrance and exit (cut, soft_blur, white_flash...). Its first and last frames
are the footage slice, so a clip whose effects start after t0 and end before t1 joins the base invisibly.
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ytkit import Comp
from paths import FFMPEG as FF, FFPROBE as FP

FPS = "30000/1001"


class Insert:
    def __init__(self, root, name, t0, t1, base, frost=True, w=1920, h=1080, base_t0=0.0):
        """base_t0: the edit time where base.mp4 starts (0 for a full render; S for a `4k:S:dur` sample render)."""
        self.name, self.t0, self.t1, self.base, self.base_t0 = name, round(t0, 3), round(t1, 3), base, base_t0
        self.P = f"{root}/inserts/{name}"
        self.out = f"{self.P}/insert.mp4"
        self.c = Comp(self.P, t1 - t0, w=w, h=h, comp_id=name.replace("-", "_"))
        self.c.footage("slice.mp4", media_start=0)          # this insert's own few seconds of base, cut by slice()
        if frost: self.frost_sel = self.c.frost("slice.mp4", 0, self.c.D, media_start=0)

    def L(self, t):
        """Edit time -> this insert's local time."""
        return round(t - self.t0, 3)

    def write(self): return self.c.write()

    def slice(self):
        """Cut this insert's range out of base.mp4 into <P>/slice.mp4 (frame-accurate re-encode, a few seconds of 4K).
        Needs the base render, so it runs at snapshot/render time, not at build time."""
        dst = f"{self.P}/slice.mp4"
        if os.path.exists(dst) and os.path.getmtime(dst) > os.path.getmtime(self.base): return dst
        if not os.path.exists(self.base): raise SystemExit(f"render the base first: {self.base}")
        cmd = [FF, "-nostdin", "-y", "-v", "error", "-ss", f"{self.t0 - self.base_t0:.4f}", "-i", self.base, "-t", f"{self.c.D:.4f}",
               "-an", "-c:v", ("h264_videotoolbox" if sys.platform == "darwin" else "libx264"), "-b:v", "60M", "-pix_fmt", "yuv420p", "-r", FPS, dst]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode: raise SystemExit(r.stderr[-800:])
        return dst

    def snapshot(self, times=None):
        self.slice(); d = self.c.D
        self.c.snapshot(times or [.3, d * .35, d * .65, d - .45], f"{self.P}/snaps")
        return f"{self.P}/snaps/sheet.jpg"

    def render(self, resolution="4k", quality="delivery"):
        self.slice()
        rc = self.c.render(self.out, quality=quality, resolution=resolution, fps=FPS)
        if rc: raise SystemExit(f"insert {self.name} failed to render (see {self.out}.log)")
        return self.out


def assemble(base, inserts, out, vcodec=("-c:v", ("hevc_videotoolbox" if sys.platform == "darwin" else "libx265"), "-b:v", "24M", "-tag:v", "hvc1")):
    """Lay every rendered insert over the base at its edit time and copy the base audio. Inserts must not overlap."""
    ins = sorted(inserts, key=lambda i: i.t0)
    for a, b in zip(ins, ins[1:]):
        if b.t0 < a.t1: raise SystemExit(f"inserts overlap: {a.name} and {b.name}")
    args, g, last = ["-i", base], [], "0:v"
    for n, i in enumerate(ins, 1):
        args += ["-i", i.out]
        g.append(f"[{n}:v]setpts=PTS-STARTPTS+{i.t0 - i.base_t0:.4f}/TB[i{n}];[{last}][i{n}]overlay=0:0:eof_action=pass:repeatlast=0[b{n}]")
        last = f"b{n}"
    graph = ";".join(g) if g else "[0:v]null[b0]"
    if not g: last = "b0"
    dur = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", base], capture_output=True, text=True).stdout.strip()
    cmd = [FF, "-nostdin", "-y", "-v", "error", *args, "-filter_complex", graph, "-map", f"[{last}]", "-map", "0:a?",
           *vcodec, "-c:a", "copy", "-t", dur, "-movflags", "+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-1500:])
    d = lambda p: float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                       capture_output=True, text=True).stdout or 0)
    print(f"assembled {len(ins)} inserts -> {out} ({d(out):.2f}s; base {d(base):.2f}s)")
    return out


def join(parts, out, vcodec=("-c:v", ("hevc_videotoolbox" if sys.platform == "darwin" else "libx265"), "-b:v", "24M", "-tag:v", "hvc1")):
    """Concatenate finished pieces (e.g. youtube-hook-intro's intro.mp4, then the body edit) into one upload.
    Re-encodes the picture once, so the pieces may differ in codec; they must share size and frame rate."""
    args = sum((["-i", p] for p in parts), [])
    graph = "".join(f"[{i}:v][{i}:a]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=1[v][a]"
    cmd = [FF, "-nostdin", "-y", "-v", "error", *args, "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
           *vcodec, "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-1500:])
    return out


def sfx_events(path, events):
    """Add SFX events [{t, kind, gain}] (edit time) to a render.swift plan.json. Run it once per build from a fresh plan."""
    plan = json.load(open(path)) if os.path.exists(path) else {"sections": [], "zooms": [], "sfx": []}
    plan["sfx"] = sorted(plan.get("sfx", []) + events, key=lambda e: e["t"])
    json.dump(plan, open(path, "w"), indent=1)
