"""Render an existing composition or composite a frame-aligned transparent insert."""

import argparse
import json
import os
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

from offline_gsap import prepare_project
from render_browser import configure_browser
from render_util import (
    RENDERER,
    binary,
    display_size,
    ffmpeg,
    probe,
    staged_output,
    video,
)


def node_cli(package, executable):
    runtime = Path(os.environ.get("REELS_RENDERER_HOME", RENDERER)).resolve()
    folder = runtime / "node_modules" / package
    manifest = folder / "package.json"
    if not manifest.is_file():
        raise ValueError(f'Install renderer dependencies with npm ci --prefix "{runtime}"')
    definition = json.loads(manifest.read_text(encoding="utf-8"))["bin"]
    entry = definition if isinstance(definition, str) else definition[executable]
    return ["node", str(folder / entry)]


def node_environment():
    env = os.environ.copy()
    ffdir = str(Path(binary("ffmpeg")).parent)
    env["PATH"] = os.pathsep.join([ffdir, env.get("PATH", "")])
    runtime = Path(env.get("REELS_RENDERER_HOME", RENDERER)).resolve()
    env["NODE_PATH"] = os.pathsep.join(
        filter(None, (str(runtime / "node_modules"), env.get("NODE_PATH")))
    )
    configure_browser(env)
    return env


def rate(value):
    fps = Fraction(value)
    if fps <= 0:
        raise ValueError("Frame rate must be positive")
    return fps


def existing(path):
    path = path.absolute()
    if not path.exists():
        raise ValueError(f"Path does not exist: {path}")
    return path


def hyperframes(args):
    folder = args.project.resolve()
    if not (folder / "index.html").is_file():
        raise ValueError("Pass the HyperFrames composition folder containing index.html")
    prepare_project(folder)
    command = node_cli("hyperframes", "hyperframes")
    env = node_environment()
    suffix = args.output.suffix.lower()
    if suffix not in {".mp4", ".mov"}:
        raise ValueError("Choose .mp4 for a delivery export or .mov for ProRes 4444")
    options = (
        ["--format", "mov", "--prores-profile", "4444"]
        if suffix == ".mov"
        else ["--crf", str(args.crf)]
    )
    if args.fps:
        options += ["--fps", str(rate(args.fps))]
    if args.resolution:
        options += ["--resolution", args.resolution]
    if args.low_memory:
        options.append("--low-memory-mode")
    with staged_output(args.output) as target:
        subprocess.run(
            [
                *command,
                "render",
                str(folder),
                "--output",
                str(target),
                "--quality",
                "delivery",
                "--strict",
                *options,
                "--workers",
                str(1 if args.low_memory else args.workers),
            ],
            cwd=folder,
            env=env,
            check=True,
        )
        info = video(target)
        if args.fps and Fraction(info["avg_frame_rate"]) != rate(args.fps):
            raise ValueError(f"Rendered frame rate {info['avg_frame_rate']} differs from {args.fps}")


def remotion(args):
    env = node_environment()
    entry = existing(args.entry)
    target_ext = ".mov" if args.alpha else ".mp4"
    if args.output.suffix.lower() != target_ext:
        raise ValueError(f"This render requires an output ending in {target_ext}")
    command = node_cli("@remotion/cli", "remotion")
    options = (
        [
            "--codec=prores",
            "--prores-profile=4444",
            "--pixel-format=yuva444p10le",
            "--image-format=png",
            "--muted",
        ]
        if args.alpha
        else ["--codec=h264", "--crf=16"]
    )
    if args.props:
        options.append(f"--props={existing(args.props)}")
    if args.public_dir:
        options.append(f"--public-dir={existing(args.public_dir)}")
    if args.project_root:
        project = existing(args.project_root)
    else:
        project = next((p for p in entry.parents if (p / "package.json").is_file()), entry.parent)
    if env.get("REELS_BROWSER"):
        options.append(f"--browser-executable={env['REELS_BROWSER']}")
    with staged_output(args.output) as target:
        subprocess.run(
            [
                *command,
                "render",
                str(entry),
                args.composition,
                str(target),
                f"--concurrency={args.workers}",
                *options,
            ],
            cwd=project,
            env=env,
            check=True,
        )
        info = video(target)
        if args.alpha and "a" not in info["pix_fmt"]:
            raise ValueError("Remotion did not deliver an alpha channel")


def audio_output_options(stream: dict | None, input_index: int) -> list[str]:
    if stream is None:
        return ["-an"]
    options = ["-map", f"{input_index}:a:0", "-c:a"]
    if stream["codec_name"] == "aac":
        return [*options, "copy"]
    return [*options, "aac", "-ar", "48000", "-b:a", "320k"]


def composite(args):
    base = existing(args.base)
    overlay = existing(args.overlay)
    if args.output.resolve() in {base, overlay}:
        raise ValueError("Choose a separate output path")
    first, layer = video(base), video(overlay)
    fps = rate(first["avg_frame_rate"])
    if rate(layer["avg_frame_rate"]) != fps:
        raise ValueError(f"Overlay frame rate {layer['avg_frame_rate']} must match base {fps}")
    if display_size(first) != display_size(layer):
        raise ValueError("Render your overlay at the base canvas dimensions")
    fmt = layer["pix_fmt"]
    if not (fmt.startswith(("yuva", "gbrap", "rgba", "bgra", "argb", "abgr", "ya"))):
        raise ValueError(f"Expected a transparent insert, found {fmt}; render Remotion with --alpha")
    if args.at_frame < 0:
        raise ValueError("--at-frame must be nonnegative")
    duration = first.get("duration") or probe(base)["format"].get("duration")
    if duration and args.at_frame / fps >= Fraction(duration):
        raise ValueError("Insert starts after the last base frame")
    # A separate input supplies the one and only audio stream. The overlay is always picture-only.
    master = existing(args.audio) if args.audio else None
    source = master or base
    source_info = probe(source)
    astream = next((s for s in source_info["streams"] if s["codec_type"] == "audio"), None)
    if master and astream is None:
        raise ValueError(f"No audio stream in the selected master: {master}")
    if master and duration and astream:
        audio_duration = astream.get("duration") or source_info["format"].get("duration")
        if audio_duration and abs(Fraction(audio_duration) - Fraction(duration)) > 1 / fps:
            raise ValueError("The audio master must match the edited picture within one frame")
    args_in = ["-i", base, "-i", overlay] + (["-i", master] if master else [])
    graph = (
        f"[0:v]settb=AVTB,setpts=PTS-STARTPTS[base];"
        f"[1:v]settb=AVTB,setpts=PTS-STARTPTS+{args.at_frame}*{fps.denominator}/{fps.numerator}/TB[ov];"
        "[base][ov]overlay=eof_action=pass:repeatlast=0:format=auto,format=yuv420p[v]"
    )
    with staged_output(args.output) as target:
        ffmpeg(
            *args_in,
            "-filter_complex",
            graph,
            "-map",
            "[v]",
            *audio_output_options(astream, 2 if master else 0),
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-movflags",
            "+faststart",
            target,
        )
        rendered = video(target)
        if first.get("nb_frames") and rendered.get("nb_frames") != first["nb_frames"]:
            raise ValueError("Composite changed the frame count; check source PTS")
        if sum(s["codec_type"] == "audio" for s in probe(target)["streams"]) != int(
            astream is not None
        ):
            raise ValueError("Unexpected number of audio streams in the composite")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    hf = commands.add_parser("hyperframes", help="Render a HyperFrames project at delivery quality")
    hf.add_argument("project", type=Path)
    hf.add_argument("output", type=Path)
    hf.add_argument("--fps", help="Override the composition rate with an integer or exact fraction")
    hf.add_argument("--resolution", help="Optional HyperFrames size, for example portrait or 4k")
    hf.add_argument("--crf", default=16, type=int, choices=range(52), metavar="0..51")
    hf.add_argument("--workers", type=int, default=1)
    hf.add_argument(
        "--low-memory",
        action="store_true",
        help="Use one screenshot-capture worker and skip worker calibration",
    )
    hf.set_defaults(run=hyperframes)
    rm = commands.add_parser(
        "remotion", help="Render a Remotion composition or transparent ProRes 4444 insert"
    )
    rm.add_argument("entry", type=Path)
    rm.add_argument("composition")
    rm.add_argument("output", type=Path)
    rm.add_argument("--alpha", action="store_true")
    rm.add_argument("--props", type=Path)
    rm.add_argument("--public-dir", type=Path)
    rm.add_argument("--project-root", type=Path)
    rm.add_argument("--workers", type=int, default=1)
    rm.set_defaults(run=remotion)
    mix = commands.add_parser("composite", help="Place a silent alpha insert on the base timeline")
    mix.add_argument("base", type=Path)
    mix.add_argument("overlay", type=Path)
    mix.add_argument("output", type=Path)
    mix.add_argument("--at-frame", type=int, default=0)
    mix.add_argument("--audio", type=Path, help="Optional final audio master. Defaults to base audio.")
    mix.set_defaults(run=composite)
    args = parser.parse_args()
    if getattr(args, "workers", 1) < 1:
        parser.error("--workers must be positive")
    args.run(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
