#!/usr/bin/env python3
"""card.py <project> --grid [--at T]                 qa/grid_T.jpg: the source frame with a 200 px grid, to choose a crop
card.py <project> NAME --at T --box X,Y,W        assets/img/NAME.jpg: a 3:4 still (450x600) for a photo card

A photo card shows something that is really in the shot (the plant, the mic, the keyboard). The box is in source px;
its height is W x 4/3. Never crop the monitor into a card: what is on it is private.
"""
import argparse, json, os, subprocess, sys

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("project"); ap.add_argument("name", nargs="?"); ap.add_argument("--at", type=float, default=1.0)
ap.add_argument("--box"); ap.add_argument("--grid", action="store_true")
A = ap.parse_args(); P = os.path.abspath(A.project); base = P + "/src/base.mp4"
if A.grid or not A.name:
    out = "%s/qa/grid_%.2f.jpg" % (P, A.at); os.makedirs(P + "/qa", exist_ok=True)
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width", "-of", "json", base], capture_output=True, text=True, check=True)
    w = int(json.loads(probe.stdout)["streams"][0]["width"])
    dt_font = os.environ.get("REELS_DRAWTEXT", "")
    lab = "".join(",drawtext=%stext='%d':x=%d:y=8:fontsize=34:fontcolor=yellow:box=1:boxcolor=black@0.6,drawtext=%stext='%d':x=8:y=%d:fontsize=34:fontcolor=yellow:box=1:boxcolor=black@0.6" % (dt_font, v, v + 6, dt_font, v, v + 6) for v in range(200, w, 200))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % A.at, "-i", base, "-frames:v", "1", "-update", "1", "-vf", "drawgrid=w=200:h=200:t=2:c=yellow@0.5" + lab + ",scale=1920:-2", "-q:v", "3", out], check=True, stderr=subprocess.DEVNULL)
    print("look at", out, "(labels are source px)")
    sys.exit(0)
assert A.box, "give --box X,Y,W (source px)"
x, y, w = (int(v) for v in A.box.split(","))
out = "%s/assets/img/%s.jpg" % (P, A.name)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % A.at, "-i", base, "-frames:v", "1", "-update", "1", "-vf", "crop=%d:%d:%d:%d,scale=450:600:flags=lanczos" % (w, w * 4 // 3, x, y), "-q:v", "2", out], check=True)
print("wrote", out)
