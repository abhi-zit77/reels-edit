#!/usr/bin/env python3
"""finish_body: the body's audio. Voice + SFX from render_reel (edit_audio.wav, the cut starts `lead` seconds into the
composition, after the chapter card), plus the SFX that fall outside the speech (the card's swish and typing, anything
after the last word), then loudness to -14 LUFS / -1.5 dBTP. No music bed: the body runs dry.

    python3 finish_body.py WORK render.mp4 out.mp4 --lead 2.6

WORK holds edit_audio.wav (render_reel ... audio, made from plan.json in edit time) and plan_comp.json (every SFX in
composition time, as the engine wrote it).
"""
import json, os, re, subprocess, sys, wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import FFMPEG as FF, FFPROBE as FP, SFX as LIB  # noqa: E402
SR = 48000


def read(path):
    raw = subprocess.run([FF, "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def dur(path):
    return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True).stdout)


def main(work, video, out, lead):
    voice = read(os.path.join(work, "edit_audio.wav"))
    total = int(round(dur(video) * SR))
    a0 = int(round(lead * SR))
    end_voice = lead + len(voice) / SR
    mix = np.zeros((max(total, a0 + len(voice)), 2), dtype=np.float32)
    mix[a0:a0 + len(voice)] = voice
    turn, n = {}, 0
    for ev in json.load(open(os.path.join(work, "plan_comp.json")))["sfx"]:
        if lead - .02 <= ev["t"] < end_voice - .05: continue      # already in edit_audio.wav
        files = sorted(f for f in os.listdir(LIB) if f.startswith(ev["kind"] + "-") or f == ev["kind"] + ".wav")
        if not files: continue
        k = turn.get(ev["kind"], 0); turn[ev["kind"]] = k + 1
        s = read(os.path.join(LIB, files[k % len(files)]))
        s = s / max(1e-6, np.abs(s).max()) * 10 ** ((ev["gain"] + 4.4) / 20)   # +4.4 dB: render_reel's loudness lift
        a = int(ev["t"] * SR); b = min(len(mix), a + len(s))
        mix[a:b] += s[:b - a]; n += 1
    wav = out.replace(".mp4", "-mix.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix[:total], -1, 1) * 32767).astype("<i2").tobytes())
    # two-pass loudnorm to -14 LUFS
    r = subprocess.run([FF, "-hide_banner", "-i", wav, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r, re.S).group(0))
    af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run([FF, "-y", "-v", "error", "-i", video, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", af + ",aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo", "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart", out], check=True)
    os.remove(wav)
    print(f"voice from {lead:.2f}s + {n} card/tail sfx, loudnorm -14: {out}")


if __name__ == "__main__":
    if len(sys.argv) < 4: sys.exit(__doc__)
    a = sys.argv[1:]
    lead = float(a[a.index("--lead") + 1]) if "--lead" in a else 0.0
    main(a[0], a[1], a[2], lead)
