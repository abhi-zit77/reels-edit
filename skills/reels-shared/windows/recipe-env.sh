# Sourced only by Bash processes started by the recipe launcher.
# Native executables receive arguments individually, including spaces in paths.
python3() { "$REELS_PY" "$@"; }
npx() {
  if [[ "$1" == "--yes" && "$2" == "hyperframes@0.10.41" ]]; then
    [[ -f "$REELS_HF_CLI" ]] || { echo "Install the pinned renderer with install.ps1." >&2; return 1; }
    shift 2
    "$REELS_PY" "$REELS_RUNNER" hyperframes "$@"
  else
    command npx "$@"
  fi
}
