"""example_project.py: the invented bakery lines as a tiny project, so the templates run before you have footage.

setup(name) copies the transcript, cut list and head-jump scores to ~/reels/<name>/work, captures the sample menu page, and
makes a plain stand-in for the base clip. Returns (work folder, graphics folder, screens folder).
"""
from pathlib import Path
import os, shutil, subprocess, sys
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import HOME, FFMPEG
from timeline import load

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts")


def setup(name):
    W, P = f"{HOME}/{name}/work", f"{HOME}/{name}/gfx"; S = f"{W}/screens"
    os.makedirs(S, exist_ok=True); os.makedirs(P, exist_ok=True)
    for f in ("words.jsonl", "keep.json", "edl.json", "headdiff.txt"): shutil.copyfile(f"{HERE}/example/{f}", f"{W}/{f}")
    if not os.path.exists(f"{S}/menu.png"):
        subprocess.run(["node", f"{ENGINE}/capture.mjs", (Path(HERE) / "example/menu.html").resolve().as_uri(), f"{S}/menu.png",
                        "--find", "Order by noon for the next morning", "--select", "#start"], check=True)
    if not os.path.exists(f"{P}/base.mp4"):
        D = load(W).total
        subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", f"color=0x3A3E47:s=3840x2160:r=30000/1001:d={D:.3f}", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                        "-vf",
                        "drawbox=x=0:y=0:w=3840:h=2160:color=0x1B1D22:t=fill,drawbox=x=1640:y=560:w=560:h=640:color=0x4A4F5A:t=fill,drawbox=x=1240:y=1360:w=1360:h=800:color=0x4A4F5A:t=fill",
                        "-t", f"{D:.3f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", f"{P}/base.mp4"], check=True)
    return W, P, S
