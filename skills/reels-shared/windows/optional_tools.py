"""Install the optional English CTC aligner or portable Blender inside this checkout."""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import subprocess
import sys
import tempfile
import urllib.request
import venv
import zipfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[3] / ".venv"
BLENDER_VERSION = "4.5.18"
# https://download.blender.org/release/Blender4.5/blender-4.5.18.sha256
BLENDER_HASHES = {
    "x64": "a30713554b8fe83e92114d7792a75cbc5204333b6edd886852c82195572a6c34",
    "arm64": "a714ee15dfb68b67a7bbec837229e00952a562a2e1446bfd153b09673db273d9",
}


def portable_blender() -> Path:
    architecture = platform.machine().upper()
    if architecture not in {"AMD64", "X86_64", "ARM64", "AARCH64"}:
        raise ValueError(f"Blender needs 64-bit Windows. Detected {architecture}")
    tag = "arm64" if architecture in {"ARM64", "AARCH64"} else "x64"
    return TOOLS / f"blender-{BLENDER_VERSION}-windows-{tag}" / "blender.exe"


def install_blender() -> None:
    target = portable_blender()
    if not target.is_file():
        archive = target.parent.name + ".zip"
        host = "https://download.blender.org/release/Blender4.5"
        with tempfile.TemporaryDirectory(prefix="blender-", dir=TOOLS) as tmp:
            package = Path(tmp) / archive
            digest = hashlib.sha256()
            with (
                urllib.request.urlopen(f"{host}/{archive}", timeout=60) as source,
                package.open("wb") as output,
            ):
                while chunk := source.read(4 * 1024 * 1024):
                    digest.update(chunk)
                    output.write(chunk)
            tag = target.parent.name.rsplit("-", 1)[-1]
            if digest.hexdigest() != BLENDER_HASHES[tag]:
                raise ValueError(
                    "The Blender archive did not match its release checksum."
                )
            with zipfile.ZipFile(package) as bundle:
                bundle.extractall(tmp)
            extracted = Path(tmp) / target.parent.name
            if not (extracted / "blender.exe").is_file():
                raise FileNotFoundError("Blender executable missing from its release.")
            extracted.rename(target.parent)
    subprocess.run([target, "--version"], check=True)


def install_alignment() -> None:
    if sys.version_info[:2] not in {(3, 10), (3, 11), (3, 12)}:
        raise ValueError("Run this installer with the project's Python 3.10–3.12.")
    environment = TOOLS / "alignment"
    python = environment / "Scripts/python.exe"
    if not python.is_file():
        venv.EnvBuilder(with_pip=True).create(environment)
    pip = [str(python), "-m", "pip", "install", "--disable-pip-version-check"]
    subprocess.run([*pip, "numpy==1.26.4"], check=True)
    subprocess.run(
        [
            *pip,
            "--index-url",
            "https://download.pytorch.org/whl/cpu",
            "torch==2.6.0",
            "torchaudio==2.6.0",
        ],
        check=True,
    )
    # Fetch weights here, so a managed workstation can render offline afterwards.
    env = {
        **os.environ,
        "TORCH_HOME": os.environ.get("TORCH_HOME", str(TOOLS / "torch-cache")),
    }
    subprocess.run(
        [
            python,
            "-c",
            (
                "from torchaudio.functional import forced_align, merge_tokens; "
                "from torchaudio.pipelines import WAV2VEC2_ASR_BASE_960H; "
                "WAV2VEC2_ASR_BASE_960H.get_model().eval()"
            ),
        ],
        env=env,
        check=True,
    )
    print(f"English forced alignment is ready at {python}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=("alignment", "blender"))
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("This optional-tools installer requires Windows.")
    TOOLS.mkdir(exist_ok=True, parents=True)
    if args.tool == "blender":
        install_blender()
    else:
        install_alignment()
