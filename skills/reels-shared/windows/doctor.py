"""Check the local Windows runtime without downloading models or sending footage."""
import importlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from category import REPO
from reels_runtime import git_bash, set_environment


def main() -> int:
    errors = []
    set_environment()
    catalog = json.loads((REPO / "skills.json").read_text(encoding="utf-8"))
    folders = [*catalog["skills"], *catalog["always"]]
    styles = [name for name, item in catalog["skills"].items() if item["group"] != "Helper"]
    for name in folders:
        if not (REPO / "skills" / name / "SKILL.md").is_file():
            errors.append(f"Missing skill instructions for {name}")
    print(f"Catalog: {len(styles)} styles, {len(folders) - len(styles)} helpers")
    print(f"Python: {sys.executable} ({sys.version.split()[0]})")
    if sys.version_info[:2] not in ((3, 11), (3, 12)):
        errors.append("Use 64-bit Python 3.11 or 3.12.")
    for name, flag in (("ffmpeg", "-version"), ("ffprobe", "-version"), ("node", "--version")):
        exe = shutil.which(name)
        if exe:
            version = subprocess.run([exe, flag], check=False, capture_output=True, text=True, errors="replace")
            if version.returncode == 0 and version.stdout.strip():
                first_line = version.stdout.splitlines()[0]
                print(f"{name}: {first_line}")
                if name == "node" and int(first_line.lstrip("v").split(".")[0]) < 22:
                    errors.append("Install Node 22 or newer.")
            else:
                errors.append(f"{name} could not start.")
        else:
            errors.append(f"Could not find {name}. Set PATH or REELS_FFMPEG_DIR for media tools.")
    try:
        print(f"Git Bash: {git_bash()}")
    except OSError as exc:
        errors.append(str(exc))
    for name in ("av", "cv2", "mediapipe", "numpy", "scipy", "PIL", "fontTools", "faster_whisper", "onnxruntime", "tesserocr"):
        try:
            module = importlib.import_module(name)
            print(f"{name}: {getattr(module, '__version__', 'imported')}")
            if name == "onnxruntime":
                print("ONNX execution providers: " + ", ".join(module.get_available_providers()))
        except (ImportError, OSError) as exc:
            errors.append(f"{name}: {exc}")
    renderer = Path(__file__).resolve().parent / "renderer"
    deps = json.loads((renderer / "package.json").read_text(encoding="utf-8"))["dependencies"]
    for name, expected in deps.items():
        if expected.startswith("npm:"):
            expected = expected.rsplit("@", 1)[-1]
        pkg = renderer / "node_modules" / name / "package.json"
        actual = json.loads(pkg.read_text(encoding="utf-8"))["version"] if pkg.is_file() else "missing"
        print(f"{name}: {actual}")
        if expected != actual:
            errors.append(f"{name} needs {expected}. Run install.ps1.")
    model_dir = Path(os.environ.get("REELS_MODELS") or Path.home() / ".cache/reels-edit/models")
    print(f"Model cache: {model_dir}. Use 'media models' to preload models for offline work.")
    for item in errors:
        print(f"FAIL: {item}", file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
