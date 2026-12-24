"""build.py <work> [video|audio|all]: the tutorial's base picture and voice from cuts.json.

The recording is 1080p at exactly 30 fps (the usual OBS setting), so every segment is a whole number of frames and the voice is 1600 samples per
frame. Picture: one ffmpeg encode per segment (speed-ups and privacy blurs baked in), joined without re-encoding.
Voice: slices of audio.wav, room tone under the fast-forwards, then the standard chain (HPF 80, pre-gain to
-20 LUFS, 3:1 compressor, makeup to -14 LUFS, limiter). Writes base/base_v.mp4, voice.wav and edit_map.json.
"""
import array, json, os, re, subprocess, sys, wave
import concurrent.futures as cf
from config import load, FFMPEG as FF, FFPROBE

W = sys.argv[1]
STAGE = sys.argv[2] if len(sys.argv) > 2 else "all"
CFG = load(W)
SRC = CFG["source"]
OUT = f"{W}/base"
FPS, SR = 30, 48000
SPF = SR // FPS
os.makedirs(OUT, exist_ok=True)

S = json.load(open(f"{W}/cuts.json"))["segments"]
BLUR = CFG["blur"]
rate = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", SRC], capture_output=True, text=True).stdout.strip().strip(",")
if rate != "30/1": sys.exit(f"{SRC} is {rate} fps: convert it to 30 fps first (ffmpeg -i in.mov -r 30 -c:v libx264 -crf 12 -c:a copy out.mov)")
f = 0
for sg in S:
    sg["n"] = round((sg["e"] - sg["s"]) * FPS / sg["speed"])
    sg["f0"] = f
    f += sg["n"]
TOTAL = f
json.dump(dict(fps=FPS, frames=TOTAL, segments=S), open(f"{W}/edit_map.json", "w"), indent=1)


def vjob(k, sg):
    out = f"{OUT}/v{k:03d}.mp4"
    if os.path.exists(out + ".ok"): return k, "skip"
    sp, dur = sg["speed"], sg["e"] - sg["s"]
    g = [f"[0:v]setpts=(PTS-STARTPTS)/{sp},fps={FPS}[a]"]
    last = "a"
    for j, b in enumerate(BLUR):          # anything private: blurred wherever the range overlaps this segment
        a0, a1 = max(b["s"], sg["s"]), min(b["e"], sg["e"])
        if a1 <= a0: continue
        t0, t1 = (a0 - sg["s"]) / sp, (a1 - sg["s"]) / sp
        x, y, w, h = b["rect"]
        g.append(f"[{last}]split[m{j}][c{j}];[c{j}]crop={w}:{h}:{x}:{y},gblur=sigma=26:steps=3[b{j}];"
                 f"[m{j}][b{j}]overlay={x}:{y}:enable='between(t,{t0:.4f},{t1:.4f})'[o{j}]")
        last = f"o{j}"
    g.append(f"[{last}]tpad=stop_mode=clone:stop=6[v]")
    cmd = [FF, "-nostdin", "-v", "error", "-y", "-ss", f"{sg['s'] - 1 / 120:.4f}", "-t", f"{dur + 0.25:.4f}", "-i", SRC,
           "-filter_complex", ";".join(g), "-map", "[v]", "-frames:v", str(sg["n"]), "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", "-g", "60",
           "-r", str(FPS), "-video_track_timescale", "15360", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: return k, "FAIL " + r.stderr[-400:]
    open(out + ".ok", "w").close()
    return k, "ok"


def frames(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-count_packets", "-select_streams", "v:0",
                        "-show_entries", "stream=nb_read_packets", "-of", "json", path], capture_output=True, text=True, check=True)
    return int(json.loads(r.stdout)["streams"][0]["nb_read_packets"])


def video():
    with cf.ThreadPoolExecutor(4) as ex:
        for k, msg in ex.map(lambda a: vjob(*a), enumerate(S)):
            if msg != "skip": print(f"seg {k + 1}/{len(S)} {msg}", flush=True)
    bad = [(k, sg["n"], n) for k, sg in enumerate(S) if (n := frames(f"{OUT}/v{k:03d}.mp4")) != sg["n"]]
    if bad: sys.exit(f"frame counts off (segment, want, got): {bad}")
    with open(f"{OUT}/list.txt", "w") as fh:
        for k in range(len(S)): fh.write(f"file 'v{k:03d}.mp4'\n")
    subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt",
                    "-c", "copy", "-movflags", "+faststart", f"{OUT}/base_v.mp4"], check=True)
    n = frames(f"{OUT}/base_v.mp4")
    print(f"base_v.mp4: {n} frames, want {TOTAL} ({TOTAL / FPS / 60:.2f} min)")
    if n != TOTAL: sys.exit("frame total off")


def lufs(path, af=""):
    r = subprocess.run([FF, "-nostdin", "-v", "info", "-i", path, "-af", (af + "," if af else "") + "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])


def audio():
    E = [float(x) for x in open(f"{W}/env.txt")]
    # room tone for the fast-forwards: the steadiest 4 s of mic hiss (no speech, no clicks, not digital silence)
    best = None
    for k in range(0, len(E) - 400, 25):
        w = E[k:k + 400]
        if max(w) < -52 and min(w) > -66:
            spread = max(w) - min(w)
            if best is None or spread < best[0]: best = (spread, k / 100)
    if best is None:                                     # a noisy or very clean room: just take the quietest 4 s
        k = min(range(0, max(1, len(E) - 400), 25), key=lambda k: max(E[k:k + 400])); best = (max(E[k:k + 400]) - min(E[k:k + 400]), k / 100)
    rt0 = best[1]
    src = wave.open(f"{W}/audio.wav", "rb")
    assert src.getframerate() == SR and src.getnchannels() == 1 and src.getsampwidth() == 2
    pcm = src.readframes(src.getnframes())
    tone = array.array("h", pcm[int(rt0 * SR) * 2:int((rt0 + 4) * SR) * 2])
    tone = tone + array.array("h", reversed(tone))        # forward then backward, so the loop has no seam
    print(f"room tone from {rt0:.2f}s (spread {best[0]:.1f} dB)")

    def fade(a, n, inn, out):
        n = min(n, len(a) // 2)
        for i in range(n):
            g = i / n
            if inn: a[i] = int(a[i] * g)
            if out: a[-1 - i] = int(a[-1 - i] * g)

    raw = wave.open(f"{W}/voice_raw.wav", "wb")
    raw.setnchannels(1); raw.setsampwidth(2); raw.setframerate(SR)
    for k, sg in enumerate(S):
        n = sg["n"] * SPF
        if sg["speed"] == 1:
            a0 = round(sg["s"] * FPS) * SPF
            a = array.array("h", pcm[a0 * 2:(a0 + n) * 2])
            a.extend([0] * (n - len(a)))
            joined_in = k > 0 and S[k - 1]["speed"] == 1 and abs(S[k - 1]["e"] - sg["s"]) < 0.01
            joined_out = k + 1 < len(S) and S[k + 1]["speed"] == 1 and abs(S[k + 1]["s"] - sg["e"]) < 0.01
            fade(a, 96, not joined_in, not joined_out)      # 2 ms at every real cut
        else:
            a = array.array("h", (tone * (n // len(tone) + 1))[:n])
            fade(a, 960, True, True)                      # 20 ms in and out of the hiss
        raw.writeframes(a.tobytes())
    raw.close()
    print(f"voice_raw.wav: {TOTAL * SPF / SR / 60:.2f} min")

    l1 = lufs(f"{W}/voice_raw.wav", "highpass=f=80:poles=2")
    stage1 = f"highpass=f=80:poles=2,volume={-20 - l1:.2f}dB,acompressor=threshold=-26dB:ratio=3:attack=6:release=140:makeup=1"
    l2 = lufs(f"{W}/voice_raw.wav", stage1)
    chain = f"{stage1},volume={-14 - l2:.2f}dB,alimiter=limit=0.84:attack=4:release=60:level=disabled"
    subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-i", f"{W}/voice_raw.wav", "-af", chain, "-c:a", "pcm_s24le",
                    f"{W}/voice.wav"], check=True)
    print(f"voice.wav: {lufs(f'{W}/voice.wav'):.1f} LUFS (raw {l1:.1f}, after compressor {l2 - (-20 - l1):.1f} -> makeup)")


if STAGE in ("video", "all"): video()
if STAGE in ("audio", "all"): audio()
