#!/usr/bin/env python3
"""finish: put the voice + SFX under the rendered intro, add the SFX that land after the last word (render_reel stops
at the end of the speech, the chapter card runs on), then lay the music bed with youtube-full-edit's music.py.

    python3 finish.py WORK render.mp4 music.wav out.mp4 [--bed -28]

WORK holds edit_audio.wav (render_reel ... audio) and plan.json (the SFX list the engine wrote).
"""
import json, os, subprocess, sys, wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import FFMPEG as FF, FFPROBE as FP, SFX as LIB  # noqa: E402
MUSIC = os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts/music.py")
SR = 48000


def read(path):
    raw = subprocess.run([FF, "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def dur(path):
    return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True).stdout)


def main(work, video, music, out, bed="-28"):
    voice = read(os.path.join(work, "edit_audio.wav"))
    total = int(round(dur(video) * SR))
    end_voice = len(voice) / SR
    mix = np.zeros((max(total, len(voice)), 2), dtype=np.float32)
    mix[:len(voice)] = voice
    turn, n = {}, 0
    for ev in json.load(open(os.path.join(work, "plan.json")))["sfx"]:
        if ev["t"] < end_voice - .05: continue          # already in edit_audio.wav
        files = sorted(f for f in os.listdir(LIB) if f.startswith(ev["kind"] + "-") or f == ev["kind"] + ".wav")
        if not files: continue
        k = turn.get(ev["kind"], 0); turn[ev["kind"]] = k + 1
        s = read(os.path.join(LIB, files[k % len(files)]))
        s = s / max(1e-6, np.abs(s).max()) * 10 ** ((ev["gain"] + 4.4) / 20)   # +4.4 dB: render_reel's loudness lift
        a = int(ev["t"] * SR); b = min(len(mix), a + len(s))
        mix[a:b] += s[:b - a]; n += 1
    tmp = out.replace(".mp4", "-nomusic.mp4")
    wav = out.replace(".mp4", "-voice.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix[:total], -1, 1) * 32767).astype("<i2").tobytes())
    subprocess.run([FF, "-y", "-v", "error", "-i", video, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "320k", "-shortest", tmp], check=True)
    print(f"voice + sfx muxed ({n} tail sfx after {end_voice:.2f}s): {tmp}")
    subprocess.run([sys.executable, MUSIC, tmp, "--music", music, "--start", "0", "--bed", bed,
                    "--fade-out", "0.5", "--out", out], check=True)
    os.remove(wav)


if __name__ == "__main__":
    if len(sys.argv) < 4: sys.exit(__doc__)
    a = sys.argv[1:]
    bed = a[a.index("--bed") + 1] if "--bed" in a else "-28"
    main(*a[:4], bed=bed)
