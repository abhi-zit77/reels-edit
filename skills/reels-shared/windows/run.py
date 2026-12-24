"""Run a style helper from PowerShell with the checkout's media and renderer tools."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from reels_runtime import (
    HERE,
    MEDIA_TOOLS,
    RENDER_TOOLS,
    git_bash,
    hyperframes_command,
    native_command,
    render_lock,
    set_environment,
)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Native tools: " + ", ".join(sorted(MEDIA_TOOLS | RENDER_TOOLS)),
    )
    parser.add_argument(
        "helper",
        help="skill/helper.py, .sh or .mjs, a work-project script, or native / hyperframes",
    )
    parser.add_argument(
        "arguments", nargs=argparse.REMAINDER, help="use the original helper arguments"
    )
    args = parser.parse_args(argv)
    set_environment()
    if args.helper == "native":
        if not args.arguments:
            parser.error("native requires a tool name")
        cmd = [*native_command(args.arguments[0]), *args.arguments[1:]]
    elif args.helper == "prepare":
        from offline_gsap import prepare_project

        if len(args.arguments) != 1:
            parser.error("prepare requires one project directory or HTML page")
        for page in prepare_project(Path(args.arguments[0])):
            print(page)
        return 0
    elif args.helper == "hyperframes":
        cmd = [*hyperframes_command("hyperframes"), *args.arguments]
    elif args.helper == "_lock":
        if not args.arguments:
            parser.error("missing render command")
        if os.environ.get("REELS_LOCK_HELD") or os.name != "nt":
            return subprocess.call(args.arguments)
        with render_lock():
            return subprocess.call(
                args.arguments, env={**os.environ, "REELS_LOCK_HELD": "1"}
            )
    else:
        script = Path(args.helper).expanduser()
        if not script.is_file():
            script = Path(os.environ["REELS_SKILLS_DIR"]) / script
        if not script.is_file():
            parser.error(f"helper not found: {args.helper}")
        script = script.resolve()
        if script.suffix.lower() == ".py":
            cmd = [sys.executable, str(script)]
        elif script.suffix.lower() == ".sh" or script.name in (
            "board",
            "backdrop",
            "dream",
            "list",
            "reel",
            "tight",
        ):
            # Git Bash accepts drive-letter paths using forward slashes. Other
            # arguments (filter expressions, relative paths) remain untouched.
            os.environ["BASH_ENV"] = (HERE / "recipe-env.sh").as_posix()
            cmd = [str(git_bash()), script.as_posix()]
            args.arguments = [
                Path(a).as_posix()
                if os.name == "nt" and "\\" in a and Path(a).is_absolute()
                else a
                for a in args.arguments
            ]
        elif script.suffix.lower() in (".js", ".cjs", ".mjs"):
            cmd = ["node", str(script)]
        else:
            parser.error("expected a Python, Bash or Node.js helper")
        cmd.extend(args.arguments)
    return subprocess.call(cmd)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
