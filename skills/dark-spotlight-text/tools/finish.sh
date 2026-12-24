#!/usr/bin/env bash
# finish.sh <project> [gain_dB]: lint, render at 240 fps, blend to 29.97 fps with real motion blur, report.
#   renders/master_240.mp4   the 239.76 fps master (delete it once the final is approved; it is only an intermediate)
#   renders/final.mp4        the film: 1080x1920, 29.97 fps, H.264 + AAC
#   qa/final/sheet.jpg       two frames a second, to read the whole film at a glance
# gain_dB lifts or lowers the mix (aim for about -14 LUFS; the limiter holds peaks under -1 dBFS).
set -eo pipefail
P="$(cd -- "$1" && pwd)"; G=${2:-0}; H="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$P"
mkdir -p renders qa/final
npx --yes hyperframes@0.10.41 check --json > qa/check.json 2>/dev/null || true
python3 -c "
import json,sys
raw=open('qa/check.json').read(); d=json.loads(raw[raw.index('{'):])
print('check ok:', d.get('ok'))
sys.exit(0 if d.get('ok') else 1)" || { echo "fix the errors in qa/check.json first"; exit 1; }
npx --yes hyperframes@0.10.41 render -o renders/master_240.mp4 -f 240000/1001 -q delivery --skill=hyperframes
bash "$H/blend.sh" renders/master_240.mp4 renders/final.mp4 $G 2>&1 | tail -1
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=width,height,r_frame_rate,nb_read_frames -show_entries format=duration -of default=nw=1 renders/final.mp4
ffmpeg -hide_banner -nostats -i renders/final.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak:" | tail -2
mkdir -p qa/final
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 renders/final.mp4)
bash "$H/strips.sh" renders/final.mp4 0 $D 2 10 216 qa/final/sheet.jpg
echo "look at $P/qa/final/sheet.jpg, then a strip of every cut: tools/strips.sh renders/final.mp4 <cut-0.27> 0.67 29.97 10 216 qa/final/cut_N.jpg"
