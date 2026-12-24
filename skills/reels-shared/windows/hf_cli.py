"""Launch the pinned HyperFrames CLI after preparing its local animation scripts."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from offline_gsap import prepare_project
from render_browser import configure_browser

PROJECT_COMMANDS = {
    "check",
    "inspect",
    "lint",
    "render",
    "snapshot",
    "validate",
    "preview",
}
VALUE_OPTIONS = {
    "-f",
    "--fps",
    "-o",
    "--out",
    "--output",
    "--output-dir",
    "-q",
    "--quality",
    "--format",
    "--at",
    "--frames",
    "--frame",
    "--crf",
    "--workers",
    "--skill",
    "--describe",
    "--port",
    "--browser-path",
    "--browser",
    "--timeout",
    "--props",
    "--scale",
    "--jobs",
}


def render_target(args: list[str]) -> Path | None:
    if not args or args[0] not in PROJECT_COMMANDS or "--help" in args or "-h" in args:
        return None
    rest = iter(args[1:])
    for arg in rest:
        if arg in VALUE_OPTIONS:
            next(rest, None)
        elif not arg.startswith("-"):
            candidate = Path(arg)
            if (
                candidate.is_file()
                and candidate.suffix.lower() == ".html"
                or (candidate / "index.html").is_file()
            ):
                return candidate
    return Path(".") if Path("index.html").is_file() else None


def main(args: list[str]) -> int:
    configure_browser(os.environ)
    cli = os.environ.get("REELS_HF_CLI")
    if not cli or not Path(cli).is_file():
        raise FileNotFoundError(
            "Install the renderer with install.ps1 before running this style."
        )
    target = render_target(args)
    if target is not None:
        prepare_project(target)
    return subprocess.call(["node", cli, *args])


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
