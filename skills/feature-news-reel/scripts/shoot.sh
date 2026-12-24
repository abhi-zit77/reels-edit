#!/bin/bash
# Phone-width screenshot of a web page with headless Chrome (2x, so 1080 px wide).
#   shoot.sh <out.png> <url> [css-height=1100]
# Use a tall height (e.g. 9000) to capture a whole article, then crop sections with ffmpeg.
# Sites behind Cloudflare checks, paywalls or cookie walls may come back blank or blocked: look, and skip them.
OUT="$1"; URL="$2"; H="${3:-1100}"
C="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
"$C" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 --window-size=540,"$H" \
  --virtual-time-budget=12000 \
  --user-agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1" \
  --screenshot="$OUT" "$URL" >/dev/null 2>&1
ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0:s=x "$OUT"
