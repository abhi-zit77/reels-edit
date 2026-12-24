"""Shared media commands. All user paths are passed as individual arguments."""

import json
import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
RENDERER = HERE / "renderer"


def binary(name):
    override = os.environ.get(name.upper())
    if override and Path(override).is_file():
        return str(Path(override).resolve())
    names = (name, name + ".exe")
    if directory := os.environ.get("REELS_FFMPEG_DIR"):
        for basename in names:
            if (candidate := Path(directory) / basename).is_file():
                return str(candidate.resolve())
    if direct := shutil.which(name):
        return direct
    if os.name == "nt":
        app_local = Path.home() / "AppData/Local"
        for folder in dict.fromkeys((Path(os.environ.get("LOCALAPPDATA") or app_local), app_local)):
            for basename in names:
                if (candidate := folder / "podcli/runtime/ffmpeg" / basename).is_file():
                    return str(candidate.resolve())
    raise ValueError(f"Install {name} on PATH or set REELS_FFMPEG_DIR to its directory")


def ffmpeg(*args, **kwargs):
    return subprocess.run(
        [binary("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
        check=True,
        **kwargs,
    )


def probe(path):
    return json.loads(
        subprocess.check_output(
            [
                binary("ffprobe"),
                "-v",
                "error",
                "-show_format",
                "-show_streams",
                "-of",
                "json",
                str(path),
            ]
        )
    )


def video(path):
    for stream in probe(path)["streams"]:
        if stream["codec_type"] == "video" and not stream.get("disposition", {}).get("attached_pic"):
            return stream
    raise ValueError(f"Missing video stream in {path}")


def display_size(stream):
    width, height = stream["width"], stream["height"]
    rotation = next((d["rotation"] for d in stream.get("side_data_list", []) if "rotation" in d), 0)
    return (height, width) if round(rotation) % 180 == 90 else (width, height)


@contextmanager
def staged_output(path):
    """Leave an existing deliverable intact if a decoder, renderer or validation fails."""
    dest = Path(path).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".reels-render-", dir=dest.parent) as folder:
        pending = Path(folder) / dest.name
        yield pending
        if not pending.is_file() or pending.stat().st_size == 0:
            raise ValueError(f"No media produced for {dest}")
        os.replace(pending, dest)
