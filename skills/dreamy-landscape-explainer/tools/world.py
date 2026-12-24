#!/usr/bin/env python3
"""Make a landscape from a recipe.   world.py <recipe name or path> [--draft] [--out file.jpg]
   recipe -> clouds (kept if unchanged) -> Blender still -> soft focus, haze and grade -> assets/worlds/<name>.jpg (1296 x 2304)
   --draft: 540 px wide, a few seconds, for choosing colours and placement.
   --regrade: only light, colour and softness changed: reuse the picture Blender made last time, if it is still in the temp folder."""
import json, os, subprocess as sp, sys, tempfile
SK = os.path.dirname(os.path.dirname(os.path.realpath(__file__))); BL = os.environ.get("BLENDER", "blender" if os.name == "nt" else "/Applications/Blender.app/Contents/MacOS/Blender")
def silk(R, W):
    """The odd one out: dark folded silk with a thin measuring grid."""
    import cv2, numpy as np
    H = round(W * 16 / 9); k = W / 1080; y, x = np.mgrid[0:H, 0:W].astype(np.float32) / W; rng = np.random.default_rng(R.get("seed", 1)); u = x * .80 - y * .62; f = 0
    wob = .10 * np.sin(y * 2.3 + 1) + .05 * np.sin(x * 4 + y * 3)
    for a, w, p in ((1., 5.2, .4), (.6, 9.1, 2.), (.35, 15.7, 4.1)): f = f + a * np.sin((u + wob) * w + p + R.get("seed", 1))
    f = np.clip(f / 1.95 * .5 + .5, 0, 1) ** 2.2; c = lambda h: np.array([int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (4, 2, 0)], np.float32); a, b = c(R["silk"][0]), c(R["silk"][1])
    im = a + (b - a) * np.clip(f * 1.6, 0, 1)[..., None] * (.55 + .45 * np.clip(y / 1.6, 0, 1))[..., None]; g = np.zeros((H, W), np.float32); st = 173 * k
    for i in range(int(W / st) + 2): cv2.line(g, (int(i * st + 4 * k), 0), (int(i * st + 4 * k), H), .30, max(1, round(1.2 * k)))
    for j in range(int(H / st) + 2): cv2.line(g, (0, int(j * st - 28 * k)), (W, int(j * st - 28 * k)), .30, max(1, round(1.2 * k)))
    for i in range(int(W / st) + 2):
        for j in range(int(H / st) + 2): cv2.drawMarker(g, (int(i * st + 4 * k), int(j * st - 28 * k)), .9, cv2.MARKER_CROSS, int(15 * k), max(1, round(1.6 * k)))
    return np.clip(im + g[..., None] * np.array([.62, .72, .66]) * .62, 0, 1).astype(np.float32)


def main(a):
    import cv2, numpy as np
    draft = "--draft" in a; out = a[a.index("--out") + 1] if "--out" in a else None; p = a[0] if a[0].endswith(".json") else f"{SK}/assets/worlds/recipes/{a[0]}.json"
    R = json.load(open(p)); nm = os.path.basename(p)[:-5]; T = os.path.join(tempfile.gettempdir(), "dreamscape", nm); os.makedirs(T, exist_ok=True); W = 540 if draft else 1296
    if R["kind"] == "silk":
        out = out or (f"{T}/draft.jpg" if draft else f"{SK}/assets/worlds/{nm}.jpg"); cv2.imwrite(out, (silk(R, W) * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95]); return print("made", out)
    sp.run([sys.executable, f"{SK}/tools/clouds.py", p, T], check=True); raw = f"{T}/raw{W}.png"
    if os.path.exists(raw) and "--regrade" not in a: os.remove(raw)
    if "--regrade" in a and os.path.exists(raw): r = None                  # only the soft focus, light and darkness changed: keep the picture Blender made
    else:
        r = sp.run([BL, "-b", "--python-exit-code", "1", "-P", f"{SK}/tools/world_blender.py", "--", p, raw, str(W), "24" if draft else "64", T], capture_output=True, text=True, errors="replace")
        if r.returncode:
            sys.exit("Blender render failed\n" + (r.stdout + r.stderr)[-2000:])
    if not os.path.exists(raw): sys.exit("STOP: Blender made no picture\n" + (r.stdout + r.stderr)[-1500:])
    x = cv2.imread(raw).astype(np.float32) / 255; k = W / 1080
    x = cv2.GaussianBlur(x, (0, 0), R.get("soft", 3.2) * k)                                                   # never tack sharp: the UI on top is the sharp thing
    glow = cv2.GaussianBlur(np.clip(x - .45, 0, 1), (0, 0), 46 * k); x = 1 - (1 - x) * (1 - glow * R.get("glow", .45))
    g = x.mean(2, keepdims=True); x = g + (x - g) * R.get("sat", 1.12); x = x + (x - .42) * R.get("contrast", .14); lift = np.array([.022, .018, .015], np.float32); x = lift + np.clip(x, 0, None) * (1 - lift)
    h = np.linspace(0, 1, x.shape[0])[:, None, None]; x = x * R.get("dim", .92) * (1 - R.get("foot", .35) * np.clip((h - .62) / .38, 0, 1) ** 1.3) * (1 - R.get("top", .30) * np.clip((.34 - h) / .34, 0, 1) ** 1.2)   # quiet enough for white type; darker foot and top
    x += np.random.default_rng(1).normal(0, .006, x.shape); out = out or (f"{T}/draft.jpg" if draft else f"{SK}/assets/worlds/{nm}.jpg")
    cv2.imwrite(out, np.clip(x * 255, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 94]); print("made", out)
if __name__ == "__main__": main(sys.argv[1:]) if len(sys.argv) > 1 else print(__doc__)
