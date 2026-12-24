#!/bin/bash
# Pre-render and post-render checks for a reel project. Run from the project folder.
#   check.sh            syntax-check and run the built composition (a JS error renders an all-black video)
#   check.sh <render>   also: size/bitrate sanity, loudness, still/empty stretches, stereo phase, an overview sheet
set -e
PY="${REELS_PY:-$HOME/.cache/reels-edit/venv/bin/python}"; [ -x "$PY" ] || PY=python3
CHK="$(mktemp -d)/film.js"
if command -v cygpath >/dev/null; then CHK=$(cygpath -m "$CHK"); fi
export CHK
"$PY" src/build.py >/dev/null
"$PY" - <<'PY'
import os, re; s = open("compositions/film.html").read()
open(os.environ["CHK"], "w").write(max(re.findall(r"<script>(.*?)</script>", s, re.S), key=len))
PY
node --check "$CHK" && echo "composition script: OK"
PP="${PUPPETEER_DIR:-}/puppeteer-core"
[[ -d "$PP" ]] || PP=$(find ~/.npm/_npx -maxdepth 3 -type d -name puppeteer-core 2>/dev/null | head -1)
if [ -n "$PP" ]; then node "$(dirname "$0")/runtime_check.cjs" "$PP"; else echo "(no puppeteer-core in the npx cache: runtime check skipped; run any npx hyperframes command once)"; fi
# motion lint (motion-kit rules, references/motion.md): warn on GSAP preset eases and blur-ins in the scenes
"$PY" - <<'PY'
import re, glob
bad = []
for f in sorted(glob.glob("src/scenes/*.js")):
    if f.endswith("00_motion.js"): continue
    for n, ln in enumerate(open(f), 1):
        code = "" if ".blob" in ln else re.sub(r"/\*.*?\*/|//.*$", "", ln)
        for m in re.finditer(r"\"(power[0-4]|sine|expo|circ|quad|cubic|quart|quint|back|elastic|bounce)\.[a-zA-Z]+(\([^)]*\))?\"|blur\(\d|\bpop\(", code):
            bad.append(f"{f}:{n}: {m.group(0)}")
if bad:
    print(f"!! motion: {len(bad)} preset ease / blur-in / engine pop() uses. Use an EZ curve, cutOn, popIn (references/motion.md):")
    print("   " + "\n   ".join(bad[:12]) + ("\n   ..." if len(bad) > 12 else ""))
else:
    print("motion lint: OK (no preset eases, blur-ins or engine pop)")
PY
[ -z "$1" ] && exit 0
R="$1"
ffprobe -v error -show_entries format=duration,bit_rate -of default=nw=1 "$R"
BR=$(ffprobe -v error -show_entries format=bit_rate -of csv=p=0 "$R"); [ "$BR" -lt 1500000 ] && echo "!! bitrate ${BR} is suspiciously low: look at a frame, the render may be black"
"$PY" tools/levels.py "$R" | grep -E "render:|loudness|under the voice"
"$PY" tools/deadair.py "$R" | tail -1
ffmpeg -i "$R" -af "aphasemeter=video=0,ametadata=print:key=lavfi.aphasemeter.phase:file=-" -f null - 2>/dev/null | awk -F= '/phase/{s+=$2;n++} END{if(n) printf "stereo phase correlation %.2f (above 0 = mono-safe)\n", s/n; else print "no audio track yet"}'
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$R")
"$PY" tools/strips.py "$R" all 0 "$D" 1.2 10 150 | tail -1
