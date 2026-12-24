#!/usr/bin/env python3
"""Still frames from the composition, as one contact sheet. For layout: is it placed right, does it fill the frame.
(Stills cannot show whether it MOVES well; use tools/strips.py on a draft render for that.)

    python3 tools/snap.py <name> <t1,t2,...> [cols=4] [tile_width=480]      → work/snap/<name>.jpg
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import json, pathlib, subprocess, sys, shutil, math, re
root = pathlib.Path(__file__).resolve().parent.parent
HF = json.load(open(root / "project.json")).get("hyperframes") or "hyperframes"
name, times = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4; w = int(sys.argv[4]) if len(sys.argv) > 4 else 480
out = root / "work" / "snap" / name
shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
subprocess.run([*hf_argv(HF), "snapshot", "--at", times, "--no-end", "-o", str(out)], cwd=root, capture_output=True)
frames = sorted((f for f in out.glob("*.png") if "contact" not in f.name.lower()), key=lambda f: [int(n) for n in re.findall(r"\d+", f.name)][:1])
if not frames: sys.exit("no frames came back: run `npx " + HF + " snapshot --at 1` by hand to see the error")
for i, f in enumerate(frames): f.rename(out / f"s{i:03d}.png")
rows = math.ceil(len(frames) / cols)
sheet = root / "work" / "snap" / f"{name}.jpg"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", str(out / "s%03d.png"), "-vf", f"scale={w}:-1,tile={cols}x{rows}", "-frames:v", "1", str(sheet)], check=True)
print(f"{sheet}  ({len(frames)} frames, in time order: {times})")
