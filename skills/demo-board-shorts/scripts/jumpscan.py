"""jumpscan.py <video.mp4>: list one-frame jumps (a big change between two calm frames) and frozen frames in motion.
A smooth slide shows as a run of medium diffs; a one-frame pop shows as a lone spike. Hard cuts (jump cuts on the speaker)
also show as spikes, so read the list against the reel's cut times."""
import os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "long-video-to-reels/scripts"))
from reel_paths import FFMPEG as FF  # noqa: E402
raw = subprocess.run([FF, "-v", "error", "-i", sys.argv[1], "-vf", "scale=108:192,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
a = np.frombuffer(raw, np.uint8).reshape(-1, 192, 108).astype(np.float32)
d = np.abs(np.diff(a, axis=0)).mean(axis=(1, 2)); fps = 30000 / 1001
print(f"{len(a)} frames")
for i in range(1, len(d) - 1):
    if d[i] > 3 * max(d[i - 1], d[i + 1]) + 2 and d[i] > 12:
        print(f"  spike {(i + 1) / fps:6.2f}s  {d[i - 1]:5.1f} {d[i]:6.1f} {d[i + 1]:5.1f}")
    if d[i] < 0.15 and d[i - 1] > 2 and d[i + 1] > 2:
        print(f"  frozen {(i + 1) / fps:6.2f}s")
