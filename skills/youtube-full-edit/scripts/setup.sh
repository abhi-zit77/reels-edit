#!/bin/bash
# setup.sh: one-time setup for the YouTube skills. Safe to run again; it rebuilds the tools.
# Compiles the Swift tools into $REELS_HOME/_tools and makes the workspace folders.
# Needs macOS, the Xcode command line tools (swiftc), Node (npx), ffmpeg and Python 3.
# The Windows installer provisions the project environment. Native helpers run through run.py.
if [[ "$OS" == "Windows_NT" ]]; then
  echo "Windows uses install.ps1 for setup and run.py native for these helpers."
  [[ -n "$REELS_RUNNER" && -f "$REELS_RUNNER" ]] || exit 1
  "$REELS_PY" "$REELS_RUNNER" --help
  exit
fi
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
RH="${REELS_HOME:-$HOME/reels}"
GFX="${REELS_GFX:-$RH/_graphics}"
TOOLS="${REELS_TOOLS:-$RH/_tools}"
PY="${REELS_PY:-$HOME/.cache/reels-edit/venv/bin/python}"

need() { command -v "$1" >/dev/null || { echo "missing $1: $2"; exit 1; }; }
need swiftc "install the Xcode command line tools: xcode-select --install"
need ffmpeg "install ffmpeg, e.g. brew install ffmpeg"
need npx "install Node 22 or newer"

mkdir -p "$TOOLS" "$GFX/_library/logos" "$GFX/_library/gifs"
for t in audio cutdiff grid render ocr matte isolate; do
  echo "building $t"
  swiftc -O -suppress-warnings "$HERE/$t.swift" -o "$TOOLS/$t"
done

# stt2: word timings. macOS 26 and newer have a fast on-device transcriber; older ones use faster-whisper.
rm -f "$TOOLS/stt2"
if [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 26 ]; then
  echo "building stt2"
  swiftc -O -suppress-warnings -parse-as-library "$HERE/stt2.swift" -o "$TOOLS/stt2"
else
  echo "stt2: faster-whisper ($PY)"
  printf '#!/bin/bash\nexec "%s" "%s/stt_whisper.py" "$@"\n' "$PY" "$HERE" > "$TOOLS/stt2"
  chmod +x "$TOOLS/stt2"
  [ -x "$PY" ] || echo "  note: that Python is missing. Run the repo's install.sh to make it."
fi

# render_reel (the flow edits and the hook intro use it) lives in long-video-to-reels
R="$HERE/../../long-video-to-reels/scripts/render_reel.swift"
if [ -f "$R" ]; then echo "building render_reel"; swiftc -O -suppress-warnings "$R" -o "$TOOLS/render_reel"; fi

echo "ready: tools in $TOOLS"
