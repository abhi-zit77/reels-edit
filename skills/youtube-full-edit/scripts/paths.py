"""Where the YouTube skills keep things. Every path can be changed with an environment variable.

  REELS_HOME   the workspace (default ~/reels)
                 <project>/work/      transcript, envelope, cut list, plan.json
                 <project>/gfx/       HyperFrames compositions and the base clip
                 <project>/final/     finished files
                 _tools/              the compiled Swift tools (scripts/setup.sh builds them)
                 _graphics/_library/  logos/ and gifs/ shared by every project (long-video-to-reels/scripts/fetch_logo.py)
  REELS_GFX    the shared graphics folder (default $REELS_HOME/_graphics; HF_ROOT and G also work)
  SFX_LIB      sound effects (default ~/.claude/skills/reels-shared/kit/sfx), see reference/sound.md
  REELS_MUSIC  music beds    (default ~/.claude/skills/reels-shared/kit/music)
  REELS_BURNS  film burns, 1920x1080 (default ~/.claude/skills/reels-shared/kit/burns/h)
  REELS_TOOLS  the compiled Swift tools (default $REELS_HOME/_tools)

ffmpeg and ffprobe come from PATH; HyperFrames runs through npx at a pinned version.
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import json, os, shutil, sys

HOME = os.path.expanduser(os.environ.get("REELS_HOME") or "~/reels")
SKILLS = os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills")
SHARED = f"{SKILLS}/reels-shared"
G = os.path.expanduser(os.environ.get("REELS_GFX") or os.environ.get("HF_ROOT") or os.environ.get("G") or f"{HOME}/_graphics")
LIBRARY = f"{G}/_library"
LOGOS = f"{LIBRARY}/logos"
TOOLS = os.path.expanduser(os.environ.get("REELS_TOOLS") or f"{HOME}/_tools")
SFX = os.path.expanduser(os.environ.get("SFX_LIB") or f"{SHARED}/kit/sfx")
MUSIC = os.path.expanduser(os.environ.get("REELS_MUSIC") or f"{SHARED}/kit/music")
BURNS = os.path.expanduser(os.environ.get("REELS_BURNS") or f"{SHARED}/kit/burns/h")
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
HYPERFRAMES = hf_argv("hyperframes@0.10.41")

_venv = os.path.expanduser(os.environ.get("REELS_PY") or "~/.cache/reels-edit/venv/bin/python")
PYTHON = _venv if os.path.exists(_venv) else sys.executable       # has cv2, numpy, mediapipe, faster-whisper


def tool(name):
    """a compiled Swift tool: $REELS_HOME/_tools/<name>"""
    p = f"{TOOLS}/{name}"
    if not os.path.exists(p): raise SystemExit(f"{p} is missing: run youtube-full-edit/scripts/setup.sh once")
    return p


def load_words(work):
    """[{"w", "s", "e"}] from <work>/words.jsonl (stt2) or <work>/words.json (reels-shared/tools/transcribe.py)"""
    a, b = f"{work}/words.jsonl", f"{work}/words.json"
    if os.path.exists(a): return [json.loads(l) for l in open(a) if l.strip()]
    if os.path.exists(b): return json.load(open(b))
    raise SystemExit(f"no transcript in {work}: write words.jsonl (stt2) or words.json (transcribe.py) first")


def tool_command(name, directory=None):
    """Return a subprocess argv prefix, including an interpreter when required."""
    if os.name == "nt":
        from reels_runtime import native_command
        return native_command(name)
    binary = os.path.join(directory or TOOLS, name)
    if not os.path.isfile(binary):
        raise SystemExit(f"Missing {binary}: run the style setup script")
    return [binary]
