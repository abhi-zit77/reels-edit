"""Commands and process-local configuration for the Windows style recipes."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

from render_browser import configure_browser

HERE = Path(__file__).resolve().parent
RENDER_TOOLS = frozenset(
    ("audio", "render", "render_reel", "grid", "vgrid", "cutdiff", "isolate")
)
MEDIA_TOOLS = frozenset(
    (
        "matte",
        "pmatte",
        "pmatte916",
        "fgmatte",
        "pmatte-bgra",
        "pmatte-raw",
        "lift",
        "face",
        "face-2560",
        "face-normalized",
        "ocr",
        "stt2",
    )
)
HF_PACKAGE = "hyperframes@0.10.41"


def native_command(name: str) -> list[str]:
    if name in RENDER_TOOLS:
        script = HERE / "render_legacy.py"
    elif name in MEDIA_TOOLS:
        script = HERE / "native_media.py"
    else:
        raise ValueError(f"Unknown native tool {name!r}. See run.py --help.")
    if not script.is_file():
        raise FileNotFoundError(f"Required adapter is missing: {script}")
    return [sys.executable, str(script), name]


def hyperframes_command(package: str) -> list[str]:
    """Use the installed Node entry point. No cmd.exe or shell argument interpolation."""
    if package not in ("hyperframes", HF_PACKAGE):
        raise ValueError(f"This port uses {HF_PACKAGE}. Requested {package!r}.")
    return [sys.executable, str(HERE / "hf_cli.py")]


def first_file(candidates: list[Path]) -> Path | None:
    return next((path for path in candidates if path.is_file()), None)


def git_bash() -> Path:
    if os.name != "nt":
        return Path(shutil.which("bash") or "/bin/bash")
    candidates: list[Path] = []
    if os.environ.get("REELS_BASH"):
        candidates.append(Path(os.environ["REELS_BASH"]))
    if git := shutil.which("git"):
        candidates.append(Path(git).parent.parent / "bin" / "bash.exe")
    for variable in ("ProgramW6432", "ProgramFiles", "LOCALAPPDATA"):
        if directory := os.environ.get(variable):
            candidates.extend(
                (
                    Path(directory) / "Git/bin/bash.exe",
                    Path(directory) / "Programs/Git/bin/bash.exe",
                )
            )
    bash = first_file(candidates)
    if not bash:
        raise FileNotFoundError(
            "Git Bash is required for .sh helpers. Install Git for Windows or set REELS_BASH."
        )
    return bash


def set_environment() -> None:
    """Apply to this child process only. Explicit overrides stay authoritative."""
    env = os.environ
    skills = Path(env.get("REELS_SKILLS_DIR", HERE.parents[1])).resolve()
    env["REELS_SKILLS_DIR"] = skills.as_posix()
    env["CLAUDE_SKILLS_DIR"] = skills.as_posix()
    env["REELS_PY"] = Path(sys.executable).as_posix()
    env["REELS_PYTHON"] = env["REELS_PY"]
    env["REELS_RUNNER"] = (HERE / "run.py").as_posix()
    env["PYTHONUTF8"] = "1"
    old_path = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(HERE) + (os.pathsep + old_path if old_path else "")
    # Permit the original shebangs in copies of generated shell helpers to find this Python.
    dirs = [Path(sys.executable).parent]
    if hint := env.get("REELS_FFMPEG_DIR"):
        dirs.insert(0, Path(hint))
    local = Path(env.get("LOCALAPPDATA", Path.home()))
    for base in (local, Path.home() / "AppData/Local"):
        portable = base / "podcli/runtime/ffmpeg"
        if portable.is_dir():
            dirs.extend((portable, portable / "bin"))
    # The binaries may also be supplied individually by a host or a project.
    for variable in ("FFMPEG", "FFPROBE"):
        if value := env.get(variable):
            path = Path(value)
            if path.is_file():
                dirs.insert(0, path.resolve().parent)
    env["PATH"] = (
        os.pathsep.join(str(p) for p in dirs if p.is_dir())
        + os.pathsep
        + env.get("PATH", "")
    )
    for program in ("ffmpeg", "ffprobe"):
        if exe := shutil.which(program):
            env.setdefault(program.upper(), Path(exe).as_posix())

    renderer = HERE / "renderer"
    modules = renderer / "node_modules"
    hf = modules / "hyperframes"
    manifest = hf / "package.json"
    if manifest.is_file():
        package = json.loads(manifest.read_text(encoding="utf-8"))
        if package.get("version") != HF_PACKAGE.split("@")[1]:
            raise ValueError(f"Expected {HF_PACKAGE} in {renderer}. Run the installer.")
        entry = package["bin"]
        cli = hf / (entry["hyperframes"] if isinstance(entry, dict) else entry)
        env.setdefault("REELS_HF_CLI", cli.as_posix())
    env.setdefault("PUPPETEER_DIR", modules.as_posix())
    for variable, name in (("GSAP", "gsap-3-14"), ("REELS_GSAP315", "gsap-3-15")):
        gsap = modules / name / "dist" / "gsap.min.js"
        if gsap.is_file():
            env.setdefault(variable, gsap.as_posix())

    if os.name == "nt":
        from optional_tools import TOOLS, portable_blender

        align_python = TOOLS / "alignment/Scripts/python.exe"
        if align_python.is_file():
            env.setdefault("REELS_ALIGN_PYTHON", str(align_python))
            env.setdefault("TORCH_HOME", str(TOOLS / "torch-cache"))
        system_font = Path(env.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf"
        if system_font.is_file():
            escaped = system_font.as_posix().replace(":", r"\:")
            env.setdefault("REELS_DRAWTEXT", f"fontfile='{escaped}':")
        locations = [
            Path(env[v])
            for v in (
                "ProgramW6432",
                "ProgramFiles",
                "ProgramFiles(x86)",
                "LOCALAPPDATA",
            )
            if v in env
        ]
        configure_browser(env)
        if not env.get("BLENDER"):
            blender = shutil.which("blender")
            if not blender:
                installed = sorted(
                    (
                        f
                        for p in locations
                        for f in p.glob("Blender Foundation/Blender */blender.exe")
                    ),
                    reverse=True,
                )
                if installed:
                    blender = str(installed[0])
                elif portable_blender().is_file():
                    blender = str(portable_blender())
            if blender:
                env["BLENDER"] = blender
        if not env.get("REELS_DEEPFILTER") and (
            deepfilter := shutil.which("deepFilter")
        ):
            env["REELS_DEEPFILTER"] = deepfilter


@contextlib.contextmanager
def render_lock() -> Iterator[None]:
    """Serialize expensive Windows renders. A dead process releases its OS file lock."""
    import msvcrt

    lock_root = Path(
        sys.prefix if sys.prefix != sys.base_prefix else tempfile.gettempdir()
    )
    path = lock_root / "reels-edit-render.lock"
    with path.open("a+b") as handle:
        if not handle.tell():
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        while True:
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except PermissionError:
                time.sleep(0.3)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
