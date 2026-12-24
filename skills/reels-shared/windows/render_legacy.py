"""Native Windows counterparts to the original Swift CLI signatures."""

import argparse
import glob
import hashlib
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from render_picture import FPS, picture
from render_util import ffmpeg, probe, staged_output
from render_voice import extract_audio, master

RNNOISE_URL = (
    "https://raw.githubusercontent.com/GregorR/rnnoise-models/"
    "3eee541a283fd3b8f81b85b1748e3b9ccbefa04d/somnolent-hogwash-2018-09-01/sh.rnnn"
)
RNNOISE_SHA256 = "70bb6685eb0c2a1d18e2918dca3fbfbd39317010b1802eb1b6ea73a92f3fdec0"


def isolation_model():
    folder = Path(os.environ.get("REELS_MODELS") or Path.home() / ".cache/reels-edit/models")
    return Path(os.environ.get("REELS_RNNOISE_MODEL") or folder / "speech-sh.rnnn")


def install_model():
    dest = isolation_model()
    if dest.is_file():
        if hashlib.sha256(dest.read_bytes()).hexdigest() == RNNOISE_SHA256:
            print(dest)
            return
        raise ValueError(f"A different model already exists at {dest}")
    with staged_output(dest) as tmp:
        with urllib.request.urlopen(RNNOISE_URL, timeout=45) as source, tmp.open("wb") as target:
            shutil.copyfileobj(source, target)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != RNNOISE_SHA256:
            raise ValueError("RNNoise model checksum mismatch")
    print(dest)


def isolate(source, output, wet):
    if not 0 <= wet <= 100:
        raise ValueError("Wet mix must be 0 to 100")
    track = next((s for s in probe(source)["streams"] if s["codec_type"] == "audio"), None)
    if track is None:
        raise ValueError(f"No audio stream in {source}")
    model = isolation_model()
    if not model.is_file():
        raise ValueError(
            "Install the speech isolation model: python render_legacy.py install-isolate-model"
        )
    with tempfile.TemporaryDirectory() as folder, staged_output(output) as tmp:
        shutil.copyfile(model, Path(folder) / "speech.rnnn")
        sr = int(track["sample_rate"])
        fx = f"aresample=48000,arnndn=m=speech.rnnn:mix={wet / 100},aresample={sr}"
        # Maintain the WAV's sample count even if the model flushes in 10 ms blocks.
        if "duration_ts" in track and "time_base" in track:
            from fractions import Fraction

            n = round(int(track["duration_ts"]) * Fraction(track["time_base"]) * sr)
            fx += f",apad,atrim=end_sample={n}"
        ffmpeg(
            "-i",
            source.absolute(),
            "-map",
            "0:a:0",
            "-af",
            fx,
            "-ar",
            str(sr),
            "-c:a",
            "pcm_f32le",
            tmp,
            cwd=folder,
        )


def edit_list(source, edl):
    data = json.loads(edl.read_text(encoding="utf-8-sig"))
    sources = [source]
    for name in data.get("sources", []):
        path = Path(name).expanduser()
        if not path.is_absolute():
            sibling = edl.parent / path
            path = sibling if sibling.is_file() else path
        sources.append(path)
    segments = []
    for item in data.get("segments", []):
        if (
            not isinstance(item, list)
            or len(item) not in (2, 3)
            or not all(type(x) is int for x in item)
        ):
            raise ValueError(f"Expected integer [start, end, optionalSourceIndex], got {item}")
        start, end = item[:2]
        index = item[2] if len(item) == 3 else 0
        if start < 0 or end <= start or not 0 <= index < len(sources):
            raise ValueError(f"Invalid EDL range/source: {item}")
        if not sources[index].is_file():
            raise ValueError(f"Missing EDL source: {sources[index]}")
        segments.append((start, end, index))
    if not segments:
        raise ValueError("EDL has no keep segments")
    return sources, segments


def luma_patch(path, t):
    data = ffmpeg(
        "-ss",
        f"{t:.9f}",
        "-i",
        path,
        "-map",
        "0:v:0",
        "-an",
        "-frames:v",
        "1",
        "-vf",
        "scale=128:72",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
        capture_output=True,
    ).stdout
    if len(data) != 128 * 72 * 3:
        raise ValueError(f"No video frame at {t:.3f}s: {path}")
    rgb = np.frombuffer(data, np.uint8).reshape(72, 128, 3)
    patch = rgb[int(0.08 * 72) : int(0.55 * 72), int(0.36 * 128) : int(0.66 * 128)]
    return patch @ np.array([0.299, 0.587, 0.114])


def cutdiff(source, edl):
    sources, segments = edit_list(source, edl)
    scores = []
    for (_, end, a), (start, _, b) in itertools.pairwise(segments):
        before = luma_patch(sources[a], (end - 1) / FPS)
        after = luma_patch(sources[b], start / FPS + 0.001)
        scores.append(np.mean(np.abs(before - after)))
    print(",".join(f"{score:.2f}" for score in scores))


def grid(output, cols, width, patterns, vertical):
    if min(cols, width) < 1:
        raise ValueError("Columns and tile width must be positive")
    files = []
    for pattern in patterns:
        # CLI globs from PowerShell arrive unexpanded; already-expanded Git Bash names still work.
        matches = [pattern] if Path(pattern).is_file() else sorted(glob.glob(pattern))
        if not matches:
            raise ValueError(f"No matching image: {pattern}")
        files.extend(matches)
    height = max(1, round(width * (16 / 9 if vertical else 9 / 16)))
    sheet = Image.new("RGB", (cols * width, ((len(files) + cols - 1) // cols) * height))
    draw = ImageDraw.Draw(sheet)
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    for i, f in enumerate(files):
        x, y = i % cols * width, i // cols * height
        with Image.open(f) as src:
            sheet.paste(src.convert("RGB").resize((width, height), Image.Resampling.LANCZOS), (x, y))
        if vertical:
            for left, top, right, bottom in [
                (0, 0, 1080, 270),
                (0, 1590, 1080, 1920),
                (890, 1150, 1080, 1590),
                (0, 0, 100, 1920),
                (980, 0, 1080, 1920),
            ]:
                a, b = x + round(left * width / 1080), y + round(top * height / 1920)
                c, d = x + round(right * width / 1080) - 1, y + round(bottom * height / 1920) - 1
                for u in range(a, c, 8):
                    for v in (b, d):
                        draw.line((u, v, min(u + 4, c), v), fill=(239, 59, 59))
                for v in range(b, d, 8):
                    for u in (a, c):
                        draw.line((u, v, u, min(v + 4, d)), fill=(239, 59, 59))
        xy = (x + 5, y + 3)
        label = Path(f).stem
        draw.rectangle(draw.textbbox(xy, label, font=font), fill="black")
        draw.text(xy, label, fill="yellow", font=font)
    with staged_output(output) as path:
        sheet.save(path, format="JPEG", quality=88)


def render(args):
    work = args.work.absolute()
    work.mkdir(parents=True, exist_ok=True)
    plan_file = work / "plan.json"
    plan = json.loads(plan_file.read_text(encoding="utf-8-sig")) if plan_file.exists() else {}
    sources, segments = edit_list(args.source, args.edl)
    reel = args.command == "render_reel"
    audio = work / "edit_audio.wav"
    # Prepare both outputs before replacing an existing master.
    with staged_output(audio) as pending:
        master(sources, segments, work, plan, reel, pending)
        if args.option != "audio":
            output = args.output.absolute()
            if output == audio or any(output == s.absolute() for s in sources):
                raise ValueError("Choose a separate output for the edited video")
            with staged_output(output) as clip:
                picture(sources, segments, pending, plan, work, clip, reel, args.option)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for cmd in ("render", "render_reel"):
        p = subs.add_parser(cmd)
        for name in ("source", "edl", "output", "work"):
            p.add_argument(name, type=Path)
        p.add_argument("option", nargs="?", help="audio, or [4k:]start:duration for render")
        p.set_defaults(run=render)
    p = subs.add_parser("audio", help="Extract 48 kHz mono WAV and a 10 ms RMS envelope")
    for name in ("source", "wav", "envelope"):
        p.add_argument(name, type=Path)
    p.set_defaults(run=lambda a: extract_audio(a.source, a.wav, a.envelope))
    p = subs.add_parser("isolate", help="Offline neural speech denoising, optional wet percentage")
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("wet", type=float, default=100, nargs="?")
    p.set_defaults(run=lambda a: isolate(a.source, a.output, a.wet))
    subs.add_parser("install-isolate-model").set_defaults(run=lambda a: install_model())
    p = subs.add_parser("cutdiff", help="Print per-cut luma differences")
    p.add_argument("source", type=Path)
    p.add_argument("edl", type=Path)
    p.set_defaults(run=lambda a: cutdiff(a.source, a.edl))
    for cmd in ("grid", "vgrid"):
        p = subs.add_parser(cmd)
        p.add_argument("output", type=Path)
        p.add_argument("cols", type=int)
        p.add_argument("width", type=int)
        p.add_argument("files", nargs="+")
        p.set_defaults(run=lambda a: grid(a.output, a.cols, a.width, a.files, a.command == "vgrid"))
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
