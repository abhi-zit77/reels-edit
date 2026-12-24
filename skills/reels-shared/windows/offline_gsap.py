"""Localize the two exact GreenSock builds referenced by the original style HTML."""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

PACKAGES = {"3.14.2": "gsap-3-14", "3.15.0": "gsap-3-15"}
MODULES = Path(__file__).resolve().parent / "renderer" / "node_modules"
GSAP = re.compile(
    r"https://cdn\.jsdelivr\.net/npm/gsap@(3\.14\.2|3\.15\.0)/dist/gsap\.min\.js"
)
NESTED = re.compile(
    r"""\b(?:data-composition-src|src)\s*=\s*["']([^"'<>]+?\.html(?:[?#][^"'<>]*)?)["']""",
    re.IGNORECASE,
)


def atomic_bytes(path: Path, data: bytes) -> None:
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".reels-gsap-", delete=False
    ) as temporary:
        temp_path = Path(temporary.name)
        try:
            temporary.write(data)
        except BaseException:
            temporary.close()
            temp_path.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)


def prepare_project(target: Path) -> list[Path]:
    """Change exact CDN script URLs in generated pages and keep source artwork in place."""
    target = target.resolve()
    entry = target / "index.html" if target.is_dir() else target
    if not entry.is_file() or entry.suffix.lower() != ".html":
        raise ValueError(
            f"Expected a project containing index.html, or an HTML page: {target}"
        )
    root = entry.parent
    vendor = root / "assets" / "reels-vendor"
    if not vendor.resolve().is_relative_to(root):
        raise ValueError(f"Vendor folder resolves outside the project: {vendor}")
    visited: set[Path] = set()
    pages = [entry]
    changed: list[Path] = []
    while pages:
        page = pages.pop()
        if page in visited:
            continue
        visited.add(page)
        data = page.read_bytes()
        html = data.decode("utf-8")
        for url in NESTED.findall(html):
            local = urlsplit(url)
            if local.scheme or local.netloc or not local.path:
                continue
            raw = unquote(local.path)
            child = (
                (root / raw.lstrip("/")) if raw.startswith("/") else (page.parent / raw)
            ).resolve()
            if child.is_relative_to(root) and child.is_file():
                pages.append(child)

        def local_url(match: re.Match[str], page: Path = page) -> str:
            version = match.group(1)
            source = MODULES / PACKAGES[version] / "dist" / "gsap.min.js"
            if not source.is_file():
                raise FileNotFoundError(
                    f"GSAP {version} is missing. Install renderer dependencies with install.ps1."
                )
            vendor.mkdir(parents=True, exist_ok=True)
            asset = vendor / f"gsap-{version}.min.js"
            original = source.read_bytes()
            if asset.exists() and asset.read_bytes() != original:
                raise ValueError(f"Conflicting local GSAP file: {asset}")
            if not asset.exists():
                atomic_bytes(asset, original)
            return Path(os.path.relpath(asset, page.parent)).as_posix()

        localized = GSAP.sub(local_url, html)
        if localized != html:
            atomic_bytes(page, localized.encode("utf-8"))
            changed.append(page)
    return changed


if __name__ == "__main__":
    try:
        for updated in prepare_project(Path(sys.argv[1] if len(sys.argv) > 1 else ".")):
            print(updated)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
