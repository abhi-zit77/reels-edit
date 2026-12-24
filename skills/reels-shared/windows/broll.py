"""Hand a shot brief to Codex ImageGen and register the resulting still in an edit."""
import argparse
import hashlib
import io
import json
import os
import re
import tempfile
from pathlib import Path

from PIL import Image


def read_brief(file: Path) -> dict:
    brief = json.loads(file.read_text(encoding="utf-8-sig"))
    if not isinstance(brief, dict):
        raise TypeError("The brief must be a JSON object.")
    for key in ("id", "line", "prompt", "aspect"):
        if not isinstance(brief.get(key), str) or not brief[key].strip():
            raise ValueError(f"Missing {key} in the shot brief.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", brief["id"]):
        raise ValueError("Use a lowercase shot ID with letters, digits and hyphens.")
    if not re.fullmatch(r"[1-9]\d*:[1-9]\d*", brief["aspect"]):
        raise ValueError("Use an aspect ratio such as 9:16.")
    if type(brief.get("cutout", False)) is not bool:
        raise ValueError("cutout must be true or false.")
    return brief


def request(brief: dict) -> dict:
    return {
        "prompt": f"{brief['prompt'].strip()} Compose for a {brief['aspect']} frame. "
        "Keep the subject and essential detail inside the planned crop. Leave any requested text space empty.",
        "transparent_background": brief.get("cutout", False),
    }


def register(brief: dict, source: Path, work: Path) -> Path:
    payload = source.read_bytes()
    with Image.open(io.BytesIO(payload)) as image:
        image.load()
        extension = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}.get(image.format or "")
        if not extension or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Choose a single PNG, JPEG or WebP still.")
        if brief.get("cutout"):
            low, high = image.convert("RGBA").getchannel("A").getextrema()
            if low == high or high == 0:
                raise ValueError("The cutout needs both visible pixels and genuine transparency.")
        dimensions = list(image.size)
    assets = work / "assets" / "broll"
    assets.mkdir(parents=True, exist_ok=True)
    destination = assets / brief["id"]
    filename = "image" + extension
    receipt = {
        "kind": "generated illustration", "tool": "Codex ImageGen", "line": brief["line"],
        "request": request(brief), "aspect": brief["aspect"], "dimensions": dimensions,
        "file": filename, "sha256": hashlib.sha256(payload).hexdigest(),
    }
    with tempfile.TemporaryDirectory(prefix=".import-", dir=assets) as temp:
        staged = Path(temp) / "shot"
        staged.mkdir()
        (staged / filename).write_bytes(payload)
        (staged / "credits.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not destination.exists():
            try:
                os.rename(staged, destination)
            except OSError:
                if not destination.is_dir():
                    raise
        saved = json.loads((destination / "credits.json").read_text(encoding="utf-8"))
        if saved != receipt or hashlib.sha256((destination / filename).read_bytes()).hexdigest() != receipt["sha256"]:
            raise ValueError(f"Shot ID {brief['id']} is already in use. Give this revision a new ID.")
    return destination / filename


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("brief", "accept"):
        action = commands.add_parser(name)
        action.add_argument("shot", type=Path, help="JSON with id, line, prompt, aspect and optional cutout.")
        if name == "accept":
            action.add_argument("--image", type=Path, required=True, help="Original still returned by Codex ImageGen.")
            action.add_argument("--work", type=Path, required=True, help="The reel's existing work directory.")
    args = parser.parse_args()
    try:
        brief = read_brief(args.shot)
        if args.command == "brief":
            print(json.dumps(request(brief), ensure_ascii=False, indent=2))
        else:
            print(register(brief, args.image, args.work))
    except (OSError, ValueError, TypeError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
