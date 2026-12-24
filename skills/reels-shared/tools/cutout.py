#!/usr/bin/env python3
"""cutout: the foreground of one shot as a VP9 webm with alpha, so big words can sit BEHIND it. macOS only (Apple Vision).

    PY=~/.cache/reels-edit/venv/bin/python
    $PY ~/.claude/skills/reels-shared/tools/cutout.py SRC.mp4 T0 T1 OUT.webm --kind person|ground|both|lift
        [--band 0.36,0.55] [--fps 30000/1001] [--crop X,Y,W,H] [--pick PX,PY] [--jobs 3] [--reuse-mask]

  person  Vision's person segmentation (matte.swift, built once into ~/.cache/reels-edit/bin): the speaker stays
          opaque, everything else is transparent. Words go behind the head and shoulders.
  lift    Vision's foreground-instance mask (the "lift subject" in Photos): crisp, smooth edges on a hat, hair or ears
          where the person matte bulges and leaves a halo. Needs --crop (it runs on the crop, about 0.45 s a frame,
          split over --jobs processes). --pick PX,PY (0 to 1 inside the crop, default 0.5,0.45) picks the instance
          under that point. A chair or mic touching the speaker can come with them, so use it where only the head shows.
  ground  the land under the skyline stays opaque and the sky is transparent: words rise from behind a ridge on a drone
          shot. The skyline is found per frame (the strongest bright-above / dark-below edge in the middle band),
          smoothed across the frame and over time. Check it on a frame strip: haze, snow or white cloud can fool it and
          cut notches into the letters. --band LO,HI limits the search to that slice of the frame height.
  both    ground and person together: words sit behind the houses or hills AND behind the speaker in front of them.

Frame-exact: the clip starts on source frame round(T0 * fps) and prints START, the time to use as the clip's
data-start in the composition. Output keeps the source's size (4K stays 4K).
"""
import json, os, subprocess, sys

import numpy as np

FF, FP = os.environ.get("FFMPEG", "ffmpeg"), os.environ.get("FFPROBE", "ffprobe")
BIN = os.path.expanduser("~/.cache/reels-edit/bin")
MATTE = f"{BIN}/matte"
MATTE_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "matte.swift")
LIFT = f"{BIN}/lift"
LIFT_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lift.swift")


def probe(src):
    v = json.loads(subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                                   "-of", "json", src], capture_output=True, text=True).stdout)["streams"][0]
    n, d = v["r_frame_rate"].split("/")
    return v["width"], v["height"], int(n) / int(d)


def skyline_masks(src, f0, n, W=540, H=960, band=(.22, .55)):
    """per-frame ground masks (uint8, 255 = ground) at W x H"""
    p = subprocess.Popen([FF, "-v", "error", "-i", src, "-vf", f"select='between(n\\,{f0}\\,{f0 + n - 1})',scale={W}:{H}",
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    lines = []
    lo, hi, up, dn = int(H * band[0]), int(H * band[1]), max(6, H // 80), max(12, H // 40)
    for _ in range(n):
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        Y = (np.frombuffer(b, np.uint8).reshape(H, W, 3).astype(np.float32) @ np.array([.299, .587, .114], np.float32))
        c = np.cumsum(np.vstack([np.zeros((1, W), np.float32), Y]), 0)
        ys = np.arange(lo, hi)
        above = (c[ys] - c[ys - up]) / up
        below = (c[ys + dn] - c[ys]) / dn
        score = np.where(below < 105, above - below, -1e9)
        sky = lo + np.argmax(score, 0).astype(np.float32)
        # a column with no clear bright-over-dark edge (white wall, white hair, haze) has no skyline of its own: argmax
        # would put it at the top of the band and cover the words there with a block of sky.
        # Take it from the nearest columns that have one; with none at all, the line sits at the bottom of the band.
        ok = score.max(0) > 12
        sky = np.interp(np.arange(W), np.where(ok)[0], sky[ok]).astype(np.float32) if ok.any() else np.full(W, hi, np.float32)
        sky = np.array([np.median(sky[max(0, i - 7):i + 8]) for i in range(W)], np.float32)
        lines.append(sky)
    p.wait()
    L = np.array(lines)
    L = np.array([np.median(L[max(0, k - 2):k + 3], 0) for k in range(len(L))])      # steady over time
    yy = np.arange(H, dtype=np.float32)[:, None]
    for sky in L:
        yield (np.clip((yy - sky[None, :] + 1.0) / 2.0, 0, 1) * 255).astype(np.uint8)  # ~2 px soft edge


def main():
    a = sys.argv[1:]
    if len(a) < 4: raise SystemExit(__doc__)
    src, t0, t1, out = a[0], float(a[1]), float(a[2]), a[3]
    kind = a[a.index("--kind") + 1] if "--kind" in a else "person"
    band = tuple(float(x) for x in a[a.index("--band") + 1].split(",")) if "--band" in a else (.22, .55)
    # --crop X,Y,W,H (source px): keep only that part of the frame (a head breakout only needs the head, and a 2000x900 clip encodes and renders ~5x faster than full 4K)
    crop = [int(float(x)) for x in a[a.index("--crop") + 1].split(",")] if "--crop" in a else None
    W, H, fps = probe(src)
    if "--fps" in a: n_, d_ = a[a.index("--fps") + 1].split("/"); fps = int(n_) / int(d_)
    f0, f1 = round(t0 * fps), round(t1 * fps)
    n = f1 - f0
    from fractions import Fraction
    fr = Fraction(fps).limit_denominator(1001)          # 30000/1001, not 29.970030 (that adds a frame and drifts)
    clk = f"settb={fr.denominator}/{fr.numerator},setpts=N"   # pts = frame number, same timebase on every input
    mask = os.path.splitext(out)[0] + "_mask.mp4"
    mw, mh = (W // 2, H // 2) if max(W, H) > 2000 else (W, H)
    def person_mask(path):
        if os.name == "nt":
            from reels_runtime import native_command
            cmd = native_command("matte")
        else:
            cmd = [MATTE]
        if os.name != "nt" and (not os.path.exists(MATTE) or os.path.getmtime(MATTE) < os.path.getmtime(MATTE_SRC)):
            os.makedirs(os.path.dirname(MATTE), exist_ok=True)
            subprocess.run(["swiftc", "-O", "-suppress-warnings", MATTE_SRC, "-o", MATTE], check=True)
        subprocess.run([*cmd, src, path, "--size", f"{mw}x{mh}", "--smooth", "0.3",
                        "--from", f"{(f0 - .25) / fps:.5f}", "--dur", f"{(n - .5) / fps:.5f}"], check=True)

    def lift_mask(path):
        if os.name == "nt":
            from reels_runtime import native_command
            cmd = native_command("lift")
        else:
            cmd = [LIFT]
        if os.name != "nt" and (not os.path.exists(LIFT) or os.path.getmtime(LIFT) < os.path.getmtime(LIFT_SRC)):
            os.makedirs(os.path.dirname(LIFT), exist_ok=True)
            subprocess.run(["swiftc", "-O", "-suppress-warnings", LIFT_SRC, "-o", LIFT], check=True)
        cx, cy, cw, ch = crop[0], crop[1], crop[2] // 2 * 2, crop[3] // 2 * 2
        px, py = (a[a.index("--pick") + 1].split(",") if "--pick" in a else ("0.5", "0.45"))
        jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else (1 if os.name == "nt" else 3)
        if jobs < 1:
            raise SystemExit("--jobs must be at least 1")
        edges = [round(n * k / jobs) for k in range(jobs + 1)]
        parts, procs = [], []
        for k in range(jobs):
            s0, s1 = edges[k], edges[k + 1]
            if s1 <= s0: continue
            part = os.path.splitext(path)[0] + f"_p{k}.mp4"
            ta, tb = (f0 + s0 - .5) / fps, (f0 + s1 - .5) / fps
            dec = subprocess.Popen([FF, "-v", "error", *(["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []), "-ss", f"{max(0, ta - 1.5):.4f}", "-copyts", "-i", src,
                                    "-vf", f"select='gte(t\\,{ta:.5f})*lt(t\\,{tb:.5f})',crop={cw}:{ch}:{cx}:{cy}", "-fps_mode", "passthrough",
                                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
            lf = subprocess.Popen([*cmd, str(cw), str(ch), px, py], stdin=dec.stdout, stdout=subprocess.PIPE)
            dec.stdout.close()
            enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{cw}x{ch}", "-r", f"{fps:.6f}",
                                    "-i", "-", "-c:v", "libx264", "-crf", "6", "-pix_fmt", "yuv420p", part], stdin=lf.stdout)
            lf.stdout.close()
            procs += [dec, lf, enc]; parts.append(part)
        statuses = [process.wait() for process in procs]
        if any(statuses):
            raise RuntimeError(f"Lift decode, segmentation or encode failed: {statuses}")
        lst = os.path.splitext(path)[0] + "_parts.txt"
        with open(lst, "w", encoding="utf-8", newline="\n") as listing:
            for part in parts:
                basename = os.path.basename(part).replace("'", "'\\''")
                listing.write(f"file '{basename}'\n")
        subprocess.run([FF, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", path], check=True)
        for p in parts + [lst]: os.remove(p)

    def ground_mask(path):
        enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{mw // 2}x{mh // 2}",
                                "-r", f"{fps:.6f}", "-i", "-", "-vf", f"scale={mw}:{mh}:flags=bicubic", "-c:v", "libx264",
                                "-crf", "10", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
        k = 0
        for m in skyline_masks(src, f0, n, mw // 2, mh // 2, band):
            enc.stdin.write(m.tobytes()); k += 1
        enc.stdin.close(); enc.wait()
        if enc.returncode or k != n:
            raise RuntimeError(f"Ground matte produced {k}/{n} frames (encoder {enc.returncode})")

    if kind == "lift":
        if not crop: raise SystemExit("--kind lift needs --crop X,Y,W,H")
        if not ("--reuse-mask" in a and os.path.exists(mask)):    # --reuse-mask: only redo the merge below
            lift_mask(mask)
        cw, ch = crop[2] // 2 * 2, crop[3] // 2 * 2
        ta, tb = (f0 - .5) / fps, (f1 - .5) / fps
        subprocess.run([FF, "-v", "error", "-y", "-ss", f"{max(0, ta - 1.5):.4f}", "-copyts", "-i", src, "-i", mask, "-filter_complex",
                        f"[0:v]select='gte(t\\,{ta:.5f})*lt(t\\,{tb:.5f})',{clk},crop={cw}:{ch}:{crop[0]}:{crop[1]},format=yuva444p[c];"
                        # erosion: pull the edge in 1 px so the wall's colour on the edge pixels never shows as a
                        # thin dark outline on light paper
                        # the same frame clock on the mask as the colour: with its own mp4 timestamps (or setpts to a
                        # different timebase) its pts landed a hair after the colour's, alphamerge paired each frame with
                        # the mask before it, and every jump cut showed one frame of the old head shape over the wall
                        f"[1:v]{clk},format=gray,erosion,gblur=sigma=0.7[m];[c][m]alphamerge,format=yuva420p",
                        "-an", "-r", f"{fr.numerator}/{fr.denominator}", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "24M", "-deadline", "good",
                        "-cpu-used", "4", "-row-mt", "1", "-auto-alt-ref", "0", out], check=True)
        print(json.dumps({"start": round(f0 / fps, 5), "dur": round(n / fps, 5), "frames": n, "out": out, "mask": mask}))
        return
    if kind == "person":
        person_mask(mask)
    elif kind == "both":   # the land under the skyline AND the speaker: words sit behind the houses and the speaker
        mp, mg = mask.replace("_mask.mp4", "_mask_p.mp4"), mask.replace("_mask.mp4", "_mask_g.mp4")
        person_mask(mp); ground_mask(mg)
        subprocess.run([FF, "-v", "error", "-y", "-i", mp, "-i", mg, "-filter_complex",
                        "[0:v]format=gray[a];[1:v]format=gray[b];[a][b]blend=all_mode=lighten,format=yuv420p",
                        "-c:v", "libx264", "-crf", "10", mask], check=True)
    else:
        ground_mask(mask)
    subprocess.run([FF, "-v", "error", "-y", "-i", src, "-i", mask, "-filter_complex",
                    f"[0:v]select='between(n\\,{f0}\\,{f1 - 1})',{clk},format=yuva444p[c];"
                    f"[1:v]{clk},scale={W}:{H}:flags=bicubic,format=gray,gblur=sigma=1.2[m];[c][m]alphamerge"
                    + (f",crop={crop[2] // 2 * 2}:{crop[3] // 2 * 2}:{crop[0]}:{crop[1]}" if crop else "") + ",format=yuva420p",
                    "-an", "-r", f"{fr.numerator}/{fr.denominator}", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "40M", "-deadline", "good",
                    "-cpu-used", "4", "-row-mt", "1", "-auto-alt-ref", "0", out], check=True)
    print(json.dumps({"start": round(f0 / fps, 5), "dur": round(n / fps, 5), "frames": n, "out": out, "mask": mask}))


if __name__ == "__main__":
    main()
