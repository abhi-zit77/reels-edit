"""Plan contributions from every style in the selected category on the output timeline."""
import argparse
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path

GROUPS = {
    "camera": "On camera (vertical)",
    "podcast": "Podcast clips",
    "faceless": "Faceless",
    "youtube": "YouTube (wide)",
}
REPO = Path(__file__).resolve().parents[3]


def styles(category: str) -> dict:
    catalog = json.loads((REPO / "skills.json").read_text(encoding="utf-8"))["skills"]
    return {name: info for name, info in catalog.items() if info["group"] == GROUPS[category]}


def valid_timeline(frames: object, fps: object) -> bool:
    if type(frames) is not int or frames < 1:
        return False
    try:
        rate = Fraction(str(fps))
        return rate > 0 and math.isfinite(float(rate))
    except (ValueError, ZeroDivisionError, OverflowError):
        return False


def new_plan(category: str, frames: int, fps: str) -> dict:
    if not valid_timeline(frames, fps):
        raise ValueError("Use a positive frame count and a positive frame rate such as 30 or 30000/1001.")
    return {
        "category": category, "frames": frames, "fps": fps,
        "applications": [{
            "skill": name, "read": f"{name}/SKILL.md", "technique": info["contribution"],
            "role": "", "from_frame": None, "until_frame": None, "applied_to": "", "evidence": "",
        } for name, info in styles(category).items()],
    }


def check(plan: dict, base: Path, proof: bool = False) -> list[str]:
    category = plan.get("category")
    if not isinstance(category, str) or category not in GROUPS:
        return ["Choose a category from " + ", ".join(GROUPS)]
    frames = plan.get("frames")
    if type(frames) is not int or not valid_timeline(frames, plan.get("fps")):
        return ["Invalid output frame count or frame rate."]
    rows = plan.get("applications")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        return ["applications must be a list of style entries."]
    names = Counter(row["skill"] for row in rows if isinstance(row.get("skill"), str))
    expected = set(styles(category))
    errors = [f"{name}: exactly one entry required (found {names[name]})" for name in sorted(expected) if names[name] != 1]
    if len(rows) != sum(names.values()) or set(names) - expected:
        errors.append("Include only named styles from this category. Track dependencies in the edit plan.")
    focal: list[tuple[int, int, str]] = []
    for row in rows:
        name = row.get("skill", "unnamed skill")
        start, end = row.get("from_frame"), row.get("until_frame")
        role = row.get("role")
        if role not in ("focal", "support", "editorial"):
            errors.append(f"{name}: assign focal, support or editorial.")
        if type(start) is not int or type(end) is not int or not (0 <= start < end <= frames):
            errors.append(f"{name}: provide a nonempty range within 0..{frames} (end exclusive).")
        elif role == "focal":
            focal.append((start, end, str(name)))
        if not isinstance(row.get("applied_to"), str) or not row["applied_to"].strip():
            errors.append(f"{name}: describe the actual source line, visual or cut decision.")
        if proof:
            ref = row.get("evidence")
            if not isinstance(ref, str) or not ref.strip() or not (base / ref).is_file():
                errors.append(f"{name}: evidence must point to a frame, clip or edit record that exists.")
    last_end, last_name = -1, ""
    for start, end, name in sorted(focal):
        if start < last_end:
            errors.append(f"Two focal treatments overlap: {last_name} and {name} at frame {start}.")
        if end > last_end:
            last_end, last_name = end, name
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    ls = subs.add_parser("list")
    ls.add_argument("category", choices=GROUPS)
    new = subs.add_parser("new", help="Create a new coverage sheet in the working edit folder.")
    new.add_argument("category", choices=GROUPS)
    new.add_argument("--frames", required=True, type=int)
    new.add_argument("--fps", required=True)
    new.add_argument("--out", required=True, type=Path)
    verify = subs.add_parser("check", help="Check coverage and focal overlaps.")
    verify.add_argument("plan", type=Path)
    verify.add_argument("--proof", action="store_true", help="Require an existing evidence file for every application.")
    args = parser.parse_args()
    try:
        if args.command == "list":
            for name, info in styles(args.category).items():
                print(f"{name:29} {info['contribution']}")
        elif args.command == "new":
            plan = new_plan(args.category, args.frames, args.fps)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("x", encoding="utf-8") as file:
                json.dump(plan, file, indent=2, ensure_ascii=False)
                file.write("\n")
            print(f"{len(plan['applications'])} style entries ready in {args.out}. Fill in the output frames and contributions.")
        else:
            plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
            if not isinstance(plan, dict):
                raise ValueError("Expected a JSON object.")
            errors = check(plan, args.plan.parent, args.proof)
            if errors:
                raise ValueError("\n".join(errors))
            print(f"Coverage complete for {len(plan['applications'])} styles. Review the actual cut against the sheet.")
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
