#!/usr/bin/env python3
"""prep.py <project>: the person matte, the face position and the end-frame strip for a glowing-keywords project.

    src/_person.mp4      person matte (the speaker only, white on black), 1920x1080, Apple Vision, about 1.5 s per second of 4K
    src/face.json        the face in source px: {cx, cy, w, h, eye_y} (median of 7 frames; Vision's box runs brow to chin)
    qa/endframes.jpg     the eyes on the last 24 frames, numbered. Pick the last frame where the eyes are open and the
                         shot has not changed, and bake with --freeze N if it is not the last one.

The Swift helpers are built once in ~/.cache/glowing-keywords.
"""
import json, os, statistics, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gt  # noqa: E402

BIN = os.path.expanduser("~/.cache/glowing-keywords")
FACE_SWIFT = r'''import Vision
import AppKit
for p in CommandLine.arguments.dropFirst() {
  guard let img = NSImage(contentsOfFile: p), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
  let r = VNDetectFaceRectanglesRequest()
  try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([r])
  if let f = (r.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) {
    let b = f.boundingBox
    print(String(format: "%.5f %.5f %.5f %.5f", b.minX + b.width / 2, 1 - b.maxY + b.height / 2, b.width, b.height))
  }
}
'''


def build(name, src_path=None, src_text=None):
    if os.name == "nt":
        from reels_runtime import native_command
        return native_command("face-normalized" if name == "face" else name)
    out = os.path.join(BIN, name)
    src = src_path or os.path.join(BIN, name + ".swift")
    os.makedirs(BIN, exist_ok=True)
    if src_text and (not os.path.exists(src) or open(src).read() != src_text):
        open(src, "w").write(src_text)
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src):
        print("building", name)
        subprocess.run(["swiftc", "-O", src, "-o", out], check=True, stderr=subprocess.DEVNULL)
    return [out]


def main(P):
    P = os.path.abspath(P)
    base = P + "/src/base.mp4"
    assert os.path.exists(base), "no src/base.mp4: run new_film.py first"
    SW, SH, N = gt.probe(base)
    pm = P + "/src/_person.mp4"
    if os.path.exists(pm) and os.path.getmtime(pm) > os.path.getmtime(base):
        print("_person.mp4 is up to date")
    else:
        print("matte -> _person.mp4")
        r = subprocess.run([*build("pmatte", HERE + "/pmatte.swift"), base, pm, "--smooth", "0.12"], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr or "Matte generation failed")
        print((r.stdout.strip().splitlines() or [r.stderr.strip()])[-1])
    tmp, shots = tempfile.mkdtemp(), []
    for k in range(7):
        p = "%s/f%d.jpg" % (tmp, k)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % (N * gt.FR * (k + 0.5) / 7), "-i", base, "-frames:v", "1", "-vf", "scale=1920:-2", "-update", "1", p], check=True)
        shots.append(p)
    rows = [list(map(float, l.split())) for l in subprocess.run([*build("face", src_text=FACE_SWIFT), *shots], capture_output=True, text=True, check=True).stdout.splitlines() if l.strip()]
    if not rows:
        print("no face found: write src/face.json by hand ({cx, cy, w, h, eye_y} in source px) before baking"); return
    cx, cy, w, h = (statistics.median(r[i] for r in rows) for i in range(4))
    f = {"cx": round(cx * SW), "cy": round(cy * SH), "w": round(w * SW), "h": round(h * SH), "source": [SW, SH]}
    f["eye_y"] = round(f["cy"] - 0.22 * f["h"])
    json.dump(f, open(P + "/src/face.json", "w"))
    print("face: centre %d,%d  size %dx%d, eye line y=%d (source px, %dx%d)" % (f["cx"], f["cy"], f["w"], f["h"], f["eye_y"], SW, SH))
    # the eyes on the last 24 frames, to choose the frame the film holds on
    n0 = max(0, N - 24)
    bw, bh = int(f["w"] * 1.5) // 2 * 2, int(f["h"] * 0.9) // 2 * 2
    bx, by = max(0, min(SW - bw, f["cx"] - bw // 2)), max(0, min(SH - bh, f["eye_y"] - bh // 2))
    os.makedirs(P + "/qa", exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", base, "-vf",
                    "select='gte(n,%d)',crop=%d:%d:%d:%d,scale=300:-2,drawtext=%stext='%%{eif\\:n+%d\\:d}':x=6:y=6:fontsize=22:fontcolor=yellow:box=1:boxcolor=black@0.6,tile=6x4:padding=2" % (n0, bw, bh, bx, by, os.environ.get("REELS_DRAWTEXT", ""), n0),
                    "-fps_mode", "passthrough", "-frames:v", "1", "-update", "1", "-q:v", "3", P + "/qa/endframes.jpg"], check=True, stderr=subprocess.DEVNULL)
    print("look at %s/qa/endframes.jpg: the film holds on the last frame (%d) unless you bake with --freeze N" % (P, N - 1))


if __name__ == "__main__":
    main(sys.argv[1])
