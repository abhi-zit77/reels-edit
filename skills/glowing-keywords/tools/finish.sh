#!/usr/bin/env bash
# finish.sh <project> [gain_dB]: lint, render at 240 fps, blend to 29.97 fps with real motion blur, report.
#   renders/master_240.mp4   the 239.76 fps master (delete it once the final is approved; it is only an intermediate)
#   renders/final.mp4        the film: 1080x1920, 29.97 fps, H.264 + AAC
#   qa/final/sheet.jpg       two frames a second, to read the whole film at a glance
#   qa/final/phone.jpg       what an iPhone shows of it under Instagram's buttons (reels-shared's phoneview.py)
# Quality: the master is CRF 10 and the final CRF 14 at about 15-20 Mbps, so Instagram re-encodes from a rich file
# (a thin upload comes out soft). Upload the 1080x1920 final, never a small preview.
# gain_dB lifts or lowers the mix (aim for about -14 LUFS; the limiter holds peaks under -1 dBFS).
set -eo pipefail
P="$(cd -- "$1" && pwd)"; G=${2:-0}; H="$(cd -- "$(dirname -- "$0")" && pwd)"
PY="${REELS_PY:-$HOME/.cache/reels-edit/venv/bin/python}"; [[ -x $PY ]] || PY=python3
cd "$P"
mkdir -p renders qa/final
npx --yes hyperframes@0.10.41 check --json > qa/check.json 2>/dev/null || true
python3 -c "
import json,sys
raw=open('qa/check.json').read(); d=json.loads(raw[raw.index('{'):])
print('check ok:', d.get('ok'))
sys.exit(0 if d.get('ok') else 1)" || { echo "fix the errors in qa/check.json first"; exit 1; }
npx --yes hyperframes@0.10.41 render -o renders/master_240.mp4 -f 240000/1001 -q delivery --crf 10 --skill=hyperframes
bash "$H/blend.sh" renders/master_240.mp4 renders/final.mp4 $G 2>&1 | tail -1
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=width,height,r_frame_rate,nb_read_frames -show_entries format=duration -of default=nw=1 renders/final.mp4
ffmpeg -hide_banner -nostats -i renders/final.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak:" | tail -2
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 renders/final.mp4)
bash "$H/strips.sh" renders/final.mp4 0 $D 2 10 228 qa/final/sheet.jpg
PV=$H/../../reels-shared/tools/phoneview.py
if [[ -f $PV ]]; then "$PY" "$PV" renders/final.mp4 --n 10 -o qa/final/phone.jpg | tail -1; else echo "no phone view: $PV is missing"; fi
echo "look at $P/qa/final/sheet.jpg and phone.jpg, then a strip of every zoom, source cut and tableau:"
echo "  $H/strips.sh renders/final.mp4 <t - 0.3> 0.9 29.97 9 300 qa/final/z1.jpg"
