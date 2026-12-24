"""Export the included SFX and soundtrack files to a separate kit folder."""
import argparse
import shutil
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, nargs="?", help="Optional folder for a copy of the supplied kit.")
    args = parser.parse_args()
    kit = Path(__file__).resolve().parents[1] / "kit"
    for folder in ("sfx", "music"):
        files = sorted((kit / folder).glob("*.wav"))
        if not files:
            parser.exit(1, f"No supplied files in {kit / folder}. Restore the checkout or supply your own track.\n")
        if args.destination is not None and args.destination.resolve() != kit:
            target = args.destination / folder
            target.mkdir(parents=True, exist_ok=True)
            for source in files:
                dest = target / source.name
                if not dest.exists():
                    shutil.copy2(source, dest)
        print(f"{folder}: {len(files)} WAVs")


if __name__ == "__main__":
    main()
