"""demo.py: an invented coffee shop video as a tiny project, so intro.py and body.py run before you have footage.

project(name, shots) writes word times and cuts for the lines, a plain stand-in for the camera clip, a face box per shot, and four
sample screens (the last one has a recorder's camera bubble in its corner). Returns (project folder, words, faces, cuts, screens folder). With your own video you load the real files instead.
"""
from pathlib import Path
import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import HOME, FFMPEG

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts")


def project(name, shots):
    P = f"{HOME}/{name}"; S = f"{P}/screens"
    os.makedirs(S, exist_ok=True)
    words, cuts, t = [], [], .08
    for n, line in enumerate(shots):
        if n: cuts.append(round(t - .1, 3))
        for w in line.split():
            d = .13 + .03 * len(w)
            words.append(dict(w=w, s=round(t, 3), e=round(t + d, 3))); t += d + .02
            if w[-1] == ",": t += .15
            if w[-1] == ".": t += .3
    cj = dict(total=round(t + .1, 3), cuts=cuts)
    edges = [0] + cuts + [cj["total"]]
    faces = [[a, b, 960, 440, 240] for a, b in zip(edges, edges[1:])]
    for n in ("orders", "menu", "week", "recording"):
        if not os.path.exists(f"{S}/{n}.png"):
            subprocess.run(["node", f"{ENGINE}/capture.mjs", (Path(HERE) / "screens.html").resolve().as_uri(), f"{S}/{n}.png", "--w", "1920", "--h", "1080", "--clip", f"#{n}"],
                           check=True, stdout=subprocess.DEVNULL)
    box = lambda x, y, w, h, c: f"drawbox=x={x}:y={y}:w={w}:h={h}:color={c}:t=fill"
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=0x1B1D22:s=1920x1080:r=30000/1001:d={cj['total']}",
                    "-vf", ",".join([box(820, 280, 280, 320, "0x4A4F5A"), box(620, 680, 680, 400, "0x4A4F5A")]),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", f"{P}/base.mp4"], check=True)
    json.dump(words, open(f"{P}/words.json", "w")); json.dump(faces, open(f"{P}/faces.json", "w")); json.dump(cj, open(f"{P}/cuts.json", "w"))
    return P, words, faces, cj, S


def finder(words, shift=0.0):
    """at("spoken words") -> the time the phrase starts"""
    n = lambda s: "".join(c for c in s.lower() if c.isalnum())
    W = [n(w["w"]) for w in words]

    def at(phrase, after=0.0):
        q = [n(x) for x in phrase.split()]
        for i in range(len(W)):
            if W[i:i + len(q)] == q and words[i]["s"] + shift >= after: return round(words[i]["s"] + shift, 3)
        raise SystemExit(f"not said: {phrase!r}")
    return at
