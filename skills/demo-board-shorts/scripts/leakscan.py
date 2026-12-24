#!/usr/bin/env python3
"""leakscan.py <video.mp4> [--fps 2] [--allow "text"]... [--pattern REGEX]...

Reads frames (at --fps) of a finished reel with Apple Vision OCR and lists any on-screen text that looks private: app
addresses (app.* hosts, */mcp), URLs, emails, API keys and tokens. Run it on every reel that shows real screen
recordings, before you post. Exit code 1 if anything is found.

Add your own domains, client names or account names with --pattern. Public third-party addresses can be passed with
--allow so they don't block delivery. It uses the OCR tool setup.sh built (~/reels/_tools/ocr).
"""
import os, re, sys, json, glob, shutil, tempfile, subprocess
args = sys.argv[1:]
if not args or args[0].startswith("-"): print(__doc__); sys.exit(2)
video, fps, allow, pats = args[0], 2.0, [], []
i = 1
while i < len(args):
    if args[i] == "--fps": fps = float(args[i + 1]); i += 2
    elif args[i] == "--allow": allow.append(args[i + 1].lower()); i += 2
    elif args[i] == "--pattern": pats.append(args[i + 1]); i += 2
    else: i += 1
DEFAULT = [r"\bapp\.[a-z0-9-]+\.[a-z]{2,}", r"https?://[a-z0-9-]+\.[a-z]",
           r"[A-Za-z0-9._%+-]+@(?!x+\.)[A-Za-z0-9.-]+\.[a-z]{2,}", r"\bsk-[A-Za-z0-9]{8,}", r"\b(api[_ -]?key|secret|token)\s*[:=]",
           r"[a-z0-9-]+\.[a-z]{2,}\S*/mcp\b", r"\bBearer\s+[A-Za-z0-9]"]   # a masked address ("https://••••/mcp") passes
rx = re.compile("|".join(DEFAULT + pats), re.I)
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "long-video-to-reels/scripts"))
from reel_paths import FFMPEG as FF, tool_command  # noqa: E402
ocr = tool_command("ocr")
tmp = tempfile.mkdtemp(prefix="leakscan-")
try:
    subprocess.run([FF, "-v", "error", "-i", video, "-vf", f"fps={fps}", f"{tmp}/f_%05d.png"], check=True)
    hits = {}
    for f in sorted(glob.glob(f"{tmp}/f_*.png")):
        j = f[:-4] + ".json"
        subprocess.run([*ocr, f, j], check=True, stdout=subprocess.DEVNULL)
        if not os.path.exists(j): continue
        t = (int(f[-9:-4]) - 1) / fps
        for l in json.load(open(j)).get("lines", []):
            s = l["text"]
            if rx.search(s) and not any(a in s.lower() for a in allow):
                hits.setdefault(s, []).append(round(t, 1))
    n = len(glob.glob(f"{tmp}/f_*.png"))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print(f"leakscan: {n} frames read")
for s, ts in hits.items():
    print(f"  LEAK? {s!r} at {ts[0]}s" + (f" .. {ts[-1]}s ({len(ts)} frames)" if len(ts) > 1 else ""))
print("leakscan: clean" if not hits else f"leakscan: {len(hits)} suspicious lines: blur them in the recording or change the scene")
sys.exit(1 if hits else 0)
