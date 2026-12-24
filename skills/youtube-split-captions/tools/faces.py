#!/usr/bin/env python3
"""faces: where the speaker's face is in each segment of a cut, for centring the camera and placing split captions.

    python3 faces.py base.mp4 cuts.json faces.json      # cuts.json: {"total": T, "cuts": [t, ...]} (sc_words.py output)

Writes [[t0, t1, cx, cy, fw], ...] in 1920x1080 px (face centre and face width), one row per segment, from Apple
Vision face rectangles on three frames per segment (median). Needs swiftc (Xcode's command line tools); the helper is built once in
~/reels/_tools/face.
"""
import json, os, statistics, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import FFMPEG as FF, TOOLS  # noqa: E402

BIN = f"{TOOLS}/face"


def build():
    if os.name == "nt":
        from reels_runtime import native_command
        return native_command("face")
    if os.path.exists(BIN): return [BIN]
    os.makedirs(os.path.dirname(BIN), exist_ok=True)
    subprocess.run(["swiftc", "-O", os.path.join(HERE, "face.swift"), "-o", BIN], check=True)
    return [BIN]


def main(base, cuts_json, out):
    command = build()
    cj = json.load(open(cuts_json))
    edges = [0] + cj["cuts"] + [cj["total"]]
    rows, tmp = [], tempfile.mkdtemp()
    for a, b in zip(edges, edges[1:]):
        shots = []
        for k, f in enumerate((.25, .5, .75)):
            p = os.path.join(tmp, f"{a:.2f}_{k}.jpg")
            subprocess.run([FF, "-v", "error", "-y", "-ss", f"{a + (b - a) * f:.3f}", "-i", base, "-frames:v", "1",
                            "-vf", "scale=1920:1080", p], check=True)
            shots.append(p)
        found = []
        for line in subprocess.run([*command, *shots], capture_output=True, text=True, check=True).stdout.splitlines():
            parts = dict(kv.split("=") for kv in line.split() if "=" in kv)
            if "cx" in parts: found.append((float(parts["cx"]), float(parts["cy"]), float(parts["w"])))
        if not found:
            print(f"  no face in {a:.2f}-{b:.2f}; using the previous segment"); found = [tuple(rows[-1][2:])] if rows else [(960, 540, 220)]
        med = [round(statistics.median(v[i] for v in found)) for i in range(3)]
        rows.append([round(a, 3), round(b, 3), *med])
        print(f"  {a:6.2f}-{b:6.2f}  face cx={med[0]} cy={med[1]} w={med[2]}")
    json.dump(rows, open(out, "w"))


if __name__ == "__main__":
    if len(sys.argv) < 4: sys.exit(__doc__)
    main(*sys.argv[1:4])
