#!/bin/bash
# setup.sh: one-time setup for long-video-to-reels (paper-pop-out and demo-board-shorts use it too). Safe to run again.
# Builds the small Swift tools into $REELS_HOME/_tools (default ~/reels/_tools).
# Needs the Xcode command line tools (swiftc), Node 22+, Python 3 and ffmpeg.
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
need node "install Node 22 or newer (nodejs.org)"
need python3 "install Python 3"
need ffmpeg "brew install ffmpeg"
need ffprobe "brew install ffmpeg"

mkdir -p "$GFX/_library/logos" "$GFX/_library/gifs" "$TOOLS"
echo "building the tools into $TOOLS"
for t in audio render_reel vgrid ocr; do swiftc -O "$HERE/$t.swift" -o "$TOOLS/$t" 2>/dev/null || { echo "could not build $t"; exit 1; }; done

# stt2: word timings on this Mac. macOS 26 and newer have a fast on-device transcriber; older ones use faster-whisper.
rm -f "$TOOLS/stt2"
MAJOR=$(sw_vers -productVersion | cut -d. -f1)
if [ "$MAJOR" -ge 26 ] && swiftc -O -parse-as-library "$HERE/stt2.swift" -o "$TOOLS/stt2" 2>/dev/null; then
  echo "transcriber: macOS on-device"
else
  printf '#!/bin/bash\nexec "%s" "%s/stt_whisper.py" "$@"\n' "$PY" "$HERE" > "$TOOLS/stt2"
  chmod +x "$TOOLS/stt2"
  echo "transcriber: faster-whisper ($PY)"
  [ -x "$PY" ] || echo "  note: that Python is missing. Run the repo's install.sh to make it."
fi

echo
echo "ready."
echo "  workspace  $RH        (one folder per video)"
echo "  tools      $TOOLS  (audio, stt2, render_reel, vgrid, ocr)"
echo "  library    $GFX/_library  (logos, gifs)"
