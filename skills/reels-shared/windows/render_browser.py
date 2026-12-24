"""Select a local Windows browser for the renderers and their preview/check helpers."""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import MutableMapping
from pathlib import Path

# Pinned by hyperframes@0.10.41. Prefer this build over a differently versioned cache entry.
HF_HEADLESS_VERSION = "158.0.8127.107"


def cached_browser(cache: Path) -> Path | None:
    if not cache.is_dir():
        return None
    builds = (path for path in cache.glob("win*") if path.is_dir())

    def preference(path: Path) -> tuple[bool, tuple[int, ...]]:
        version = path.name.partition("-")[2]
        return version == HF_HEADLESS_VERSION, tuple(int(n) for n in re.findall(r"\d+", version))

    for build in sorted(builds, key=preference, reverse=True):
        for nested in ("chrome-headless-shell-win64", "chrome-headless-shell-win32", ""):
            exe = build / nested / "chrome-headless-shell.exe"
            if exe.is_file():
                return exe
    return None


def windows_browser(env: MutableMapping[str, str]) -> str | None:
    user = Path(env.get("USERPROFILE") or Path.home())
    local = Path(env.get("LOCALAPPDATA") or user / "AppData/Local")
    app_local = user / "AppData/Local"
    caches = [
        user / ".cache/hyperframes/chrome/chrome-headless-shell",
        user / ".cache/puppeteer/chrome-headless-shell",
        Path(__file__).parent / "renderer/node_modules/.remotion/chrome-headless-shell",
        local / "podcli/runtime/node_modules/.remotion/chrome-headless-shell",
        app_local / "podcli/runtime/node_modules/.remotion/chrome-headless-shell",
    ]
    if cache := env.get("PUPPETEER_CACHE_DIR"):
        caches.insert(1, Path(cache) / "chrome-headless-shell")
    if cache := env.get("HYPERFRAMES_CACHE_DIR"):
        caches.insert(0, Path(cache) / "chrome/chrome-headless-shell")
    for directory in dict.fromkeys(caches):
        if exe := cached_browser(directory):
            return str(exe)
    roots = [Path(env[k]) for k in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)") if env.get(k)]
    for name in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
        for root in dict.fromkeys([*roots, local, app_local]):
            if (exe := root / name).is_file():
                return str(exe)
    return next(
        (
            p
            for cmd in ("chrome", "msedge", "chromium")
            if (p := shutil.which(cmd, path=env.get("PATH")))
        ),
        None,
    )


def configure_browser(env: MutableMapping[str, str]) -> str | None:
    keys = (
        "REELS_BROWSER",
        "HYPERFRAMES_BROWSER_PATH",
        "PRODUCER_HEADLESS_SHELL_PATH",
        "PUPPETEER_EXECUTABLE_PATH",
        "CHROME",
    )
    selected = next((value for key in keys if (value := env.get(key))), None)
    if not selected and os.name == "nt":
        selected = windows_browser(env)
    if selected:
        # Distinct explicitly supplied engine paths keep their own precedence.
        for key in ("REELS_BROWSER", "HYPERFRAMES_BROWSER_PATH", "CHROME"):
            if not env.get(key):
                env[key] = selected
        for key in ("PRODUCER_HEADLESS_SHELL_PATH", "PUPPETEER_EXECUTABLE_PATH"):
            env.setdefault(key, env["HYPERFRAMES_BROWSER_PATH"])
    return selected
