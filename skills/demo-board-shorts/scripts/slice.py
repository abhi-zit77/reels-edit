"""slice.py WORK t0:dur [t0:dur ...]: transcribe short slices of WORK/audio.wav and print each word at its real source
time, plus the envelope every 40 ms. The long-form transcript drifts 0.1-0.3 s and folds pauses into the next word;
a 2-4 s slice shows where a word truly starts and ends, so you can pin a cut (keep.json 3rd/4th value) in a real dip."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "long-video-to-reels/scripts"))
from reel_paths import FFMPEG as FF, source_info, tool_command  # noqa: E402
W = sys.argv[1]
STT, LANG = tool_command("stt2"), source_info(W).get("lang", "en-US")
E = [float(x) for x in open(os.path.join(W, "env.txt"))]
for spec in sys.argv[2:]:
    t0, d = map(float, spec.split(":"))
    tmp = tempfile.mkdtemp(); wav = f"{tmp}/s.wav"; js = f"{tmp}/s.jsonl"
    subprocess.run([FF, "-y", "-v", "error", "-ss", str(t0), "-t", str(d), "-i", f"{W}/audio.wav", "-ar", "16000", "-ac", "1", wav], check=True)
    subprocess.run([*STT, wav, js], check=True, env={**os.environ, "REELS_LANG": LANG})
    ws = [json.loads(l) for l in open(js)] if os.path.exists(js) else []
    print(f"--- {t0:.2f}+{d}: " + " ".join(f"{w['w'].strip()}[{t0 + w['s']:.2f}-{t0 + w['e']:.2f}]" for w in ws))
    print("    env " + " ".join(f"{t0 + k / 100:.2f}:{E[int(t0 * 100) + k]:.0f}" for k in range(0, int(d * 100), 4)))
