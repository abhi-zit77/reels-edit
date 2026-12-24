#!/usr/bin/env python3
"""grade.py <base.mp4> [--look lift|pale|warm|none]: a gentle grade baked into a base clip before graphics.

Grade the BASE (render / render_reel output), not the final: the cutout, the board's soft edge and every frame then
match. The ungraded file is kept as <name>_ungraded.mp4, and grading again always starts from it.

Looks:
  lift   the default for a dark room: raises shadows and mids a little, keeps the black point, highlights and contrast, and
         takes out about a third of a warm white balance. No added saturation or warmth, so skin stays skin.
  pale   a full neutral balance plus a big shadow lift. Easily looks washed out and overexposed.
  warm   the same lift with added saturation and warmth. On footage that is already warm it turns skin orange.
  none   no change.
Stay close to what the camera saw. Measure the forehead: with lift it should sit near R:G:B 1 : 0.59 : 0.36.

A fresh render at <name>.mp4 replaces <name>_ungraded.mp4: a sidecar <name>.graded.json marks a file this script wrote, and a
duration that differs from the ungraded file also counts as a fresh render. Without that, a re-cut base would be silently
replaced by a grade of the old cut and run out of sync.
"""
import json, os, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import FFMPEG, FFPROBE  # noqa: E402

LOOKS = {
    "lift": ("curves=r='0/0 0.6/0.60 1/1':g='0/0 0.4/0.44 0.8/0.825 1/1':b='0/0 0.3/0.35 0.6/0.66 1/1'"
             ":master='0/0 0.12/0.13 0.5/0.56 0.85/0.885 1/1'"),
    "pale": ("curves=r='0/0 0.25/0.232 0.5/0.468 0.75/0.725 1/1':g='0/0 0.25/0.262 0.5/0.522 0.75/0.765 1/1'"
             ":b='0/0 0.1/0.108 0.2/0.228 0.4/0.465 0.6/0.68 0.8/0.87 1/1':master='0/0 0.05/0.065 0.22/0.31 0.5/0.62 0.8/0.88 1/1'"),
    "warm": "curves=master='0/0 0.05/0.065 0.22/0.31 0.5/0.62 0.8/0.88 1/1',eq=saturation=1.1,colorbalance=rm=0.02:bm=-0.02",
    "none": "null",
}


def _dur(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except ValueError: return -1.0


def _stamp(path):
    st = os.stat(path)
    return {"size": st.st_size, "mtime": st.st_mtime}


def grade(src, look="lift"):
    base, ext = os.path.splitext(src)
    orig = f"{base}_ungraded{ext}"
    mark = f"{base}.graded.json"
    if os.path.exists(orig) and os.path.exists(src):
        ours = os.path.exists(mark) and json.load(open(mark)).get("stamp") == _stamp(src)
        fresh = (os.path.exists(mark) and not ours) or (not os.path.exists(mark) and abs(_dur(src) - _dur(orig)) > 0.05)
        if fresh:
            os.replace(src, orig)                              # a new render: it becomes the ungraded source
            print(f"new render: {src} replaces {orig}")
    elif not os.path.exists(orig):
        shutil.move(src, orig)                                 # never grade twice: always grade from the ungraded file
    tmp = f"{base}.grading{ext}"
    cmd = [FFMPEG, "-nostdin", "-v", "error", "-y", "-i", orig, "-map", "0:v:0", "-map", "0:a?", "-vf", LOOKS[look],
           "-c:v", ("hevc_videotoolbox" if sys.platform == "darwin" else "libx265"), "-b:v", "45M", "-tag:v", "hvc1", "-c:a", "copy", "-movflags", "+faststart", tmp]
    subprocess.run(cmd, check=True)
    os.replace(tmp, src)
    json.dump({"look": look, "stamp": _stamp(src)}, open(mark, "w"))
    print(f"graded ({look}): {src}  (ungraded: {orig})")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    grade(a[0], a[a.index("--look") + 1] if "--look" in a else "lift")
