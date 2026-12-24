"""Reproducible Windows renderer regression using synthetic picture and digital silence."""

import argparse
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image
from render_legacy import isolation_model
from render_picture import RATIONAL
from render_util import HERE, ffmpeg, probe, video
from render_voice import samples


def tool(name, *args):
    subprocess.run([sys.executable, str(HERE / f"render_{name}.py"), *map(str, args)], check=True)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def read_frame(path, index):
    data = ffmpeg(
        "-i",
        path,
        "-vf",
        f"select=eq(n\\,{index})",
        "-frames:v",
        "1",
        "-an",
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "-",
        capture_output=True,
    ).stdout
    info = video(path)
    return np.frombuffer(data, np.uint8).reshape(info["height"], info["width"], 3)


def verify_mix(base, insert, mix):
    source = video(base)
    alpha = video(insert)
    final = video(mix)
    require(
        (source["width"], source["height"], int(source["nb_frames"])) == (320, 180, 30),
        "Bad base geometry",
    )
    require(
        alpha["pix_fmt"].startswith("yuva") and alpha["codec_name"] == "prores", "Missing ProRes alpha"
    )
    require(
        int(final["nb_frames"]) == 30 and final["avg_frame_rate"] == "30/1", "Composite changed timing"
    )
    for i in (0, 7, 8, 19, 20, 29):
        a, b = read_frame(base, i), read_frame(mix, i)
        require(
            np.abs(a[90, 10].astype(float) - [35, 51, 73]).max() < 8, "HyperFrames base color was lost"
        )
        require(np.abs(b[90, 10].astype(float) - a[90, 10]).max() < 8, "Transparent margin covers base")
        diff = np.abs(a.astype(float) - b)
        if 8 <= i < 20:
            require((diff.max(axis=2) > 50).sum() > 1200, f"Missing overlay on frame {i}")
        else:
            require(
                diff.mean() < 2 and (diff.max(axis=2) > 50).sum() < 50, f"Insert leaked onto frame {i}"
            )
    ffmpeg("-xerror", "-i", mix, "-f", "null", "-")


def silence(wav, n):
    # Zero samples only; the test intentionally has no audible program.
    with wave.open(str(wav), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(48000)
        file.writeframes(bytes(n * 2))


def hybrid(folder, verify_only=False):
    base, overlay, mix = (folder / name for name in ("base.mp4", "overlay.mov", "mixed.mp4"))
    if not verify_only:
        tool("bridge", "hyperframes", HERE / "renderer/examples/hyperframes", base)
        tool("bridge", "remotion", HERE / "renderer/examples/overlay.jsx", "Accent", overlay, "--alpha")
        tool("bridge", "composite", base, overlay, mix, "--at-frame", "8")
    verify_mix(base, overlay, mix)
    master = folder / "silent master.wav"
    silence(master, 48000)
    single = folder / "one master.mp4"
    tool("bridge", "composite", base, overlay, single, "--at-frame", "8", "--audio", master)
    require(sum(s["codec_type"] == "audio" for s in probe(single)["streams"]) == 1, "Wrong audio count")
    require(len(probe(mix)["streams"]) == 1, "Silent composite picked up an audio stream")
    print(
        "PASS HyperFrames H.264, Remotion ProRes 4444, alpha pixels, frames 7/8/19/20, silent/one master"
    )


def verify_camera_color(work, silent):
    """A plain cut must preserve stream metadata across the uncompressed-frame pipe."""
    camera = work / "10-bit camera"
    camera.mkdir(exist_ok=True)
    source = camera / "source.mp4"
    ffmpeg(
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=s=160x90:r={RATIONAL}",
        "-i",
        silent,
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-frames:v",
        "26",
        "-c:v",
        "libx265",
        "-pix_fmt",
        "yuv420p10le",
        "-vf",
        "format=yuv420p10le,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        "-x265-params",
        "log-level=error:pools=2:colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-c:a",
        "aac",
        source,
    )
    edl = camera / "edl.json"
    edl.write_text(json.dumps({"segments": [[1, 9], [10, 17]]}), encoding="utf-8")
    out = camera / "cut.mp4"
    tool("legacy", "render_reel", source, edl, out, camera)
    info = video(out)
    require(
        info.get("pix_fmt") == "yuv420p10le" and info.get("nb_frames") == "15",
        "Camera depth or frame count changed",
    )
    require(
        all(info.get(k) == "bt709" for k in ("color_primaries", "color_transfer", "color_space")),
        "Camera BT.709 primaries, transfer or color matrix lost",
    )


def legacy(folder):
    work = folder / "legacy proof"
    work.mkdir(exist_ok=True)
    gfx = work / "gfx"
    gfx.mkdir(exist_ok=True)
    master = work / "silence.wav"
    silence(master, samples(60))
    one, two = work / "clip one.mkv", work / "clip two.mkv"
    for color, path in (("0x172944", one), ("0xaad8dc", two)):
        ffmpeg(
            "-f",
            "lavfi",
            "-i",
            f"color={color}:s=320x180:r={RATIONAL}",
            "-i",
            master,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-frames:v",
            "60",
            "-c:v",
            "ffv1",
            "-c:a",
            "pcm_s16le",
            path,
        )
    plan = work / "plan.json"
    edl = work / "edl.json"
    edl.write_text(
        json.dumps({"segments": [[4, 14], [8, 28, 1]], "sources": [two.name]}), encoding="utf-8"
    )
    plan.write_text('{"fade":false}', encoding="utf-8")
    tool("legacy", "audio", one, work / "env.wav", work / "env.txt")
    env = work.joinpath("env.txt").read_text().splitlines()
    require(len(env) >= 190 and set(env) == {"-120.0"}, "RMS envelope differs from 10 ms PCM windows")
    scores = subprocess.check_output(
        [sys.executable, str(HERE / "render_legacy.py"), "cutdiff", str(one), str(edl)]
    )
    require(float(scores) > 100, "Head-cut metric did not detect the color change")
    result = work / "reel.mp4"
    tool("legacy", "render_reel", one, edl, result, work)
    info = video(result)
    require(
        int(info["nb_frames"]) == 30 and info["avg_frame_rate"] == RATIONAL, "29.97 EDL frame drift"
    )
    require((info["width"], info["height"]) == (320, 180), "Source dimensions changed")
    require(
        read_frame(result, 10)[90, 160].mean() - read_frame(result, 9)[90, 160].mean() > 100,
        "Wrong EDL source switch",
    )
    info = probe(work / "edit_audio.wav")["streams"][0]
    require(
        info["codec_name"] == "pcm_s24le"
        and info["channels"] == 2
        and int(info["duration_ts"]) == samples(30),
        "PCM format/sample count changed",
    )
    tool("legacy", "render_reel", one, edl, work / "unused.mp4", work, "audio")
    require(not (work / "unused.mp4").exists(), "Audio-only render wrote video")
    snapshot = work / "frame-10.png"
    Image.fromarray(read_frame(result, 10)).save(snapshot)
    for name, height in (("grid", 90), ("vgrid", 284)):
        path = work / (name + ".jpg")
        tool("legacy", name, path, 1, 160, work / "frame-*.png")
        with Image.open(path) as img:
            require(img.size == (160, height), "Bad contact sheet dimensions")
    if not isolation_model().is_file():
        raise ValueError(
            "Install RNNoise with render_legacy.py install-isolate-model before the legacy proof"
        )
    tool("legacy", "isolate", work / "env.wav", work / "isolated.wav", "70")
    raw, clean = probe(work / "env.wav")["streams"][0], probe(work / "isolated.wav")["streams"][0]
    require(raw["duration_ts"] == clean["duration_ts"], "Isolation changed sample count")
    # Exercise the original UHD layouts, camera moves, outgoing/incoming graphic tracks and preview ranges.
    for name, color in (
        ("board", "orange"),
        ("take", "teal"),
        ("mark_k", "black"),
        ("mark_w", "white"),
    ):
        ffmpeg(
            "-f",
            "lavfi",
            "-i",
            f"color={color}:s=320x180:r={RATIONAL}",
            "-frames:v",
            "60",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            gfx / (name + ".mp4"),
        )
    edl.write_text(json.dumps({"segments": [[0, 60]]}), encoding="utf-8")
    plan.write_text(
        json.dumps(
            {
                "zooms": [{"t": 0.1, "s": 1.12, "dur": 0.2, "x": 0.01}],
                "sections": [
                    {"name": "mark", "layout": "FULL", "kind": "overlay", "start": 0, "end": 0.14},
                    {"name": "board", "layout": "SPLIT", "kind": "opaque", "start": 0.14, "end": 0.60},
                    {"name": "board", "layout": "HERO", "kind": "opaque", "start": 0.60, "end": 1.05},
                    {"name": "take", "layout": "TAKE", "kind": "opaque", "start": 1.05, "end": 2.002},
                ],
            }
        ),
        encoding="utf-8",
    )
    wide = work / "preview.mp4"
    tool("legacy", "render", one, edl, wide, work, "0.10:1.12")
    info = video(wide)
    require(
        (info["width"], info["height"], int(info["nb_frames"])) == (1920, 1080, 34), "Bad preview range"
    )
    ffmpeg("-xerror", "-i", wide, "-f", "null", "-")
    verify_camera_color(work, master)
    print(
        "PASS multi-source EDL, source switching, 24-bit master, sample counts, isolated PCM, RMS, grids, UHD layout plan and 1080p range"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, help="A separate scratch/output folder for these generated fixtures"
    )
    parser.add_argument("--mode", choices=("both", "hybrid", "verify-hybrid", "legacy"), default="both")
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    if args.mode in ("both", "hybrid", "verify-hybrid"):
        hybrid(args.folder, args.mode == "verify-hybrid")
    if args.mode in ("both", "legacy"):
        legacy(args.folder)


if __name__ == "__main__":
    main()
