#!/usr/bin/env python3
"""prep.py <project>: the two Apple Vision mattes and the face position for a flower-collage-intro project.

    src/_fg.mp4      subject lift (the speaker plus what touches them: the mic, sometimes the chair), 2560x1440
    src/_person.mp4  person matte (the speaker only), 1920x1080
    src/face.json    the face in 2560x1440 px: {cx, cy, w, h} (median of 7 frames)

It also writes the eye line into index.html (the `const FACE = [x, y]` line the camera aims at) and a default `limit_above_y` into bake.json
(just under the chin: above that line the cutout is limited to the person matte, below it the subject lift is kept,
so the mic stays and the chair headrest goes). The Swift helpers are built once in ~/.cache/flower-collage-intro.
"""
import json, os, re, statistics, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.expanduser("~/.cache/flower-collage-intro")
FACE_SWIFT = r'''import Vision
import AppKit
for p in CommandLine.arguments.dropFirst() {
  guard let img = NSImage(contentsOfFile: p), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
  let r = VNDetectFaceRectanglesRequest()
  try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([r])
  if let f = (r.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) {
    let b = f.boundingBox
    print(String(format: "%.1f %.1f %.1f %.1f", (b.minX + b.width / 2) * 2560, (1 - b.maxY + b.height / 2) * 1440, b.width * 2560, b.height * 1440))
  }
}
'''


def build(name, src_path=None, src_text=None):
    if os.name == "nt":
        from reels_runtime import native_command
        return native_command("face-2560" if name == "face" else name)
    out = os.path.join(BIN, name)
    src = src_path or os.path.join(BIN, name + ".swift")
    if src_text:
        os.makedirs(BIN, exist_ok=True)
        open(src, "w").write(src_text)
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src):
        os.makedirs(BIN, exist_ok=True)
        print("building", name)
        subprocess.run(["swiftc", "-O", src, "-o", out], check=True, stderr=subprocess.DEVNULL)
    return [out]


def main(P):
    P = os.path.abspath(P)
    base = P + "/src/base.mp4"
    assert os.path.exists(base), "no src/base.mp4: run new_intro.py first"
    fg, pm = build("fgmatte", HERE + "/fgmatte.swift"), build("pmatte", HERE + "/pmatte.swift")
    for exe, out in ((fg, "_fg.mp4"), (pm, "_person.mp4")):
        if os.path.exists(P + "/src/" + out) and os.path.getmtime(P + "/src/" + out) > os.path.getmtime(base):
            print(out, "is up to date"); continue
        print("matte ->", out)
        r = subprocess.run([*exe, base, P + "/src/" + out, "--smooth", "0.12"], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr or "Matte generation failed")
        print((r.stdout.strip().splitlines() or [r.stderr.strip()])[-1])
    # face
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", base], capture_output=True, text=True).stdout)
    tmp, shots = tempfile.mkdtemp(), []
    for k in range(7):
        p = "%s/f%d.jpg" % (tmp, k)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % (dur * (k + 0.5) / 7), "-i", base, "-frames:v", "1", "-vf", "scale=1920:1080", "-update", "1", p], check=True)
        shots.append(p)
    rows = [list(map(float, l.split())) for l in subprocess.run([*build("face", src_text=FACE_SWIFT), *shots], capture_output=True, text=True, check=True).stdout.splitlines() if l.strip()]
    if not rows:
        print("no face found: set FACE in index.html and limit_above_y in bake.json by hand"); return
    cx, cy, w, h = (round(statistics.median(r[i] for r in rows)) for i in range(4))
    json.dump({"cx": cx, "cy": cy, "w": w, "h": h, "eye_y": round(cy - 0.22 * h), "space": [2560, 1440]}, open(P + "/src/face.json", "w"))
    eye = round(cy - 0.22 * h)                     # Vision's box runs brow to chin; the camera aims at the eye line
    print("face: centre %d,%d  size %dx%d, eye line y=%d (2560x1440 space)" % (cx, cy, w, h, eye))
    idx = P + "/index.html"
    if os.path.exists(idx):
        s = open(idx, encoding="utf-8").read()
        s2 = re.sub(r"const FACE = \[[^\]]*\]", "const FACE = [%d, %d]" % (cx, eye), s, count=1)
        if s2 != s:
            open(idx, "w", encoding="utf-8").write(s2); print("index.html: FACE set")
    bj = P + "/bake.json"
    if os.path.exists(bj):
        b = json.load(open(bj))
        if b.get("limit_above_y") is None:
            b["limit_above_y"] = int(cy + 0.62 * h)
            json.dump(b, open(bj, "w"), indent=1); print("bake.json: limit_above_y =", b["limit_above_y"])


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    main(sys.argv[1])
