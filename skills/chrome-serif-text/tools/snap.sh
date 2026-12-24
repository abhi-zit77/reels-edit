#!/usr/bin/env bash
# snap.sh <project> <name> t1,t2,...   stills at those times -> qa/snap/<name>/ and one sheet qa/snap/<name>.jpg (5 across)
# Take one mid-scene and three across every cut (cut-0.1, cut, cut+0.15), plus every lockup at the moment it is complete.
P="$(cd -- "$1" && pwd)"; N=$2; T=$3
set -e
[[ "$N" =~ ^[a-zA-Z0-9_-]+$ ]] || { echo "Use a simple still set name." >&2; exit 1; }
cd "$P"
mkdir -p qa/snap
folder=$(mktemp -d "qa/snap/${N}.XXXXXX")
npx --yes hyperframes@0.10.41 snapshot --at "$T" --no-end -o "$folder" >"$folder/log.txt" 2>&1 || { cat "$folder/log.txt" >&2; exit 1; }
python3 - "$folder" "qa/snap/$N.jpg" <<'PY'
from pathlib import Path
from PIL import Image
import math, re, sys
folder, output = Path(sys.argv[1]), Path(sys.argv[2])
def order(p):
    return [float(n) if i % 2 else n for i, n in enumerate(re.split(r"(\d+(?:\.\d+)?)", p.stem))]
stills = sorted(folder.glob("*.png"), key=order)
if not stills:
    sys.exit("No snapshot PNGs found. Inspect " + str(folder / "log.txt"))
with Image.open(stills[0]) as frame:
    width = 432
    height = round(frame.height * width / frame.width / 2) * 2
sheet = Image.new("RGB", (5 * (width + 4) - 4, math.ceil(len(stills) / 5) * (height + 4) - 4))
for i, path in enumerate(stills):
    with Image.open(path) as frame:
        sheet.paste(frame.convert("RGB").resize((width, height), Image.Resampling.LANCZOS),
                    (i % 5 * (width + 4), i // 5 * (height + 4)))
sheet.save(output, quality=95)
print(f"{len(stills)} stills in {folder} -> {output}")
PY
