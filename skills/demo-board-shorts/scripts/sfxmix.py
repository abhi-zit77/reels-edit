"""sfxmix.py <reel dir>: mix plan.json's sound effects over the voice-only track.

render_reel's `audio` mode re-reads the voice from the source clip. When only the effects changed, or the source drive
isn't mounted, this does the same mix from <reel dir>/edit_audio_voice.wav (saved the first time from the voice-only
edit_audio.wav): the files in SFX_LIB (default reels-shared/kit/sfx), in turn per kind, peak-normalised, at the plan's
gains, then render_reel's -1.5 dBFS lookahead limiter and 60 ms end de-click. Writes edit_audio.wav (24-bit dual mono,
48 kHz) and prints the loudness.
"""
import json, os, shutil, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "long-video-to-reels/scripts"))
from reel_paths import FFMPEG as FF, SFX as LIB  # noqa: E402

RD = sys.argv[1]
SR = 48000

voice_f = f"{RD}/edit_audio_voice.wav"
if not os.path.exists(voice_f):
    shutil.copyfile(f"{RD}/edit_audio.wav", voice_f)
    print("saved the voice-only track as edit_audio_voice.wav")


def load(path):
    # the first channel only: -ac 1 sums a dual-mono file's two channels (+3 dB)
    raw = subprocess.run([FF, "-v", "error", "-i", path, "-af", "pan=mono|c0=c0", "-f", "f32le", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


x = load(voice_f)
trim = json.load(open(f"{LIB}/levels.json")) if os.path.exists(f"{LIB}/levels.json") else {}
names = sorted(n for n in os.listdir(LIB) if n.lower().endswith(".wav") and not n.startswith("._"))
plan = json.load(open(f"{RD}/plan.json"))["sfx"]
cache, turn, n_ok, missing = {}, {}, 0, set()
for ev in plan:
    kind, t, db = ev["kind"], float(ev["t"]), float(ev.get("gain", -26))
    files = [n for n in names if n == f"{kind}.wav" or n.startswith(f"{kind}-")]
    if not files: missing.add(kind); continue
    k = turn.get(kind, 0); turn[kind] = k + 1
    f = f"{LIB}/{files[k % len(files)]}"
    if f not in cache:
        s = load(f); pk = np.abs(s).max(); cache[f] = s / pk if pk > 1e-6 else s
    s = cache[f] * 10 ** ((db + trim.get(kind, 0)) / 20)
    a = int(t * SR); b = min(len(x), a + len(s))
    if a < len(x): x[a:b] += s[:b - a]; n_ok += 1
print(f"sfx mixed: {len(plan)} events, {n_ok} from the library" + (f"; missing kinds: {sorted(missing)}" if missing else ""))

# lookahead peak limiter, ceiling -1.5 dBFS (render_reel's: 5 ms lookahead, 60 ms release, moving-average smoothing)
ceil = 10 ** (-1.5 / 20); look = int(0.005 * SR)
g = np.minimum(1.0, ceil / np.maximum(np.abs(x), 1e-12))
if g.min() < 1:
    pad = np.concatenate([g, np.ones(look)])
    h = np.lib.stride_tricks.sliding_window_view(pad, look + 1).min(axis=1)[:len(x)]
    rel = 1 - np.exp(-1 / (0.060 * SR)); r = 1.0; out = np.empty_like(h)
    for i in range(len(h)):
        r = min(h[i], r + (1 - r) * rel); out[i] = r
    c = np.cumsum(np.concatenate([[0], out]))
    idx = np.arange(len(out)); lo = np.maximum(0, idx - look + 1)
    avg = (c[idx + 1] - c[lo]) / (idx + 1 - lo)
    x = np.clip(x * avg, -ceil, ceil)
n = int(0.06 * SR); x[-n:] *= np.arange(n)[::-1] / n
st = np.repeat(x.astype(np.float32)[:, None], 2, axis=1).tobytes()
subprocess.run([FF, "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", f"{RD}/edit_audio.wav"], input=st, check=True)
m = subprocess.run([FF, "-v", "info", "-i", f"{RD}/edit_audio.wav", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
I = [l for l in m.splitlines() if l.strip().startswith("I:")][-1].split()[1]
print(f"loudness after: {I} LUFS, peak {20 * np.log10(np.abs(x).max()):.1f} dBFS -> {RD}/edit_audio.wav")
