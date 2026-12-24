#!/usr/bin/env python3
"""cutreel.py <spec.json> <out folder>: cut the reel's lines out of longer recordings, picture and voice together.

spec.json:  {"parts": {"a": {"video": "/path/camera.mp4", "voice": "/path/clean-voice.wav"}},
             "segs":  [["a", 133.99, 135.10], ["a", 135.84, 153.19, "x"]],
             "tail":  0.4}
"voice" may be left out: the video's own sound is used (mono, the louder channel, so a lapel mic on one side is found by itself).
Each in and out point snaps to the quietest frame within 0.22 s that sits in a real pause; a fourth item "x" keeps the point exactly.
Pauses over 0.5 s inside a line are shortened to 0.3 s. "tail" keeps that much real footage after the last word, so the reel can breathe and loop.

Writes cut_4k.mp4 (3840x2160, 29.97), voice.wav (-16 LUFS), words.json and joins.json, and prints what is heard either side of every join.
READ THAT PRINT: a clipped ending or a leaked word shows there. Fix it by moving the point, never by hoping."""
import json, os, subprocess, sys, tempfile, wave, numpy as np
FR = 1001 / 30000; SR = 48000; SNAP = .22; GAP = .5; KEEP = .3
CHAIN = "highpass=f=70:p=2,acompressor=threshold=-24dB:ratio=2:attack=20:release=250:knee=4:makeup=1"
PY = os.path.expanduser(os.environ.get("REELS_PY") or "~/.cache/reels-edit/venv/bin/python"); PY = PY if os.path.exists(PY) else sys.executable; TR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "reels-shared/tools/transcribe.py")
ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
def rd(p):
    n = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip().strip(","))
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-map", "0:a:0", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).reshape(-1, n); return x[:, int(np.argmax((x ** 2).mean(0)))]
def env(x): n = len(x) // 480; return 20 * np.log10(np.sqrt((x[:n * 480].reshape(n, 480) ** 2).mean(1)) + 1e-6)
def wr(p, a):
    with wave.open(p, "w") as o: o.setnchannels(1); o.setsampwidth(2); o.setframerate(SR); o.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
def lufs(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr; return float([l for l in r.split("\n") if l.strip().startswith("I:")][-1].split()[1])
def snap(e, t, floor, side):
    best = None
    for k in range(-int(SNAP / FR), int(SNAP / FR) + 1):
        tt = (round(t / FR) + k) * FR; i = int(tt * 100)
        if i < 3 or i + 3 >= len(e): continue
        lv = e[i - 3:i + 4].max(); sc = lv + abs(tt - t) * 6
        if lv <= floor + 9 and (best is None or sc < best[0]): best = (sc, tt, lv)
    if best is None: sys.exit("no pause near %.2f (%s point): pick another, or pin it with \"x\" once you have listened with transcribe.py" % (t, side))
    return best[1], best[2]
def hear(p): subprocess.run([PY, TR, p, "-o", p + ".json"], capture_output=True, check=True); return json.load(open(p + ".json"))
if len(sys.argv) != 3: sys.exit(__doc__)
S = json.load(open(sys.argv[1])); out = os.path.abspath(sys.argv[2]); os.makedirs(out, exist_ok=True); T = tempfile.mkdtemp(); V = {k: rd(p.get("voice") or p["video"]) for k, p in S["parts"].items()}
segs, vo, vp, joins, t = [], [], [], [], 0.
for q in S["segs"]:
    k, a, b = q[:3]; x = V[k]; e = env(x); floor = np.percentile(e[e > -70], 10)
    if len(q) > 3: a2, b2 = round(a / FR) * FR, round(b / FR) * FR; la, lb = e[int(a2 * 100)], e[min(int(b2 * 100), len(e) - 1)]
    else: (a2, la), (b2, lb) = snap(e, a, floor, "in"), snap(e, b, floor, "out")
    print("%-6s %8.2f -> %8.3f (%+.0f dB over the room)   %8.2f -> %8.3f (%+.0f)   %5.2f s" % (k, a, a2, la - floor, b, b2, lb - floor, b2 - a2)); subs, cur, i, i1 = [], a2, int(a2 * 100) + 10, int(b2 * 100) - 10
    while i < i1:
        if e[i] < floor + 6:
            j = i
            while j < i1 and e[j] < floor + 6: j += 1
            if (j - i) / 100 > GAP: subs.append((cur, round((i / 100 + KEEP / 2) / FR) * FR)); cur = round((j / 100 - KEEP / 2) / FR) * FR; print("       a %.2f s pause at %.2f shortened" % ((j - i) / 100, i / 100))
            i = j
        i += 1
    subs.append((cur, b2))
    for s0, s1 in subs:
        p = x[int(s0 * SR):int(s1 * SR)].copy(); f = int(.01 * SR); p[:f] *= np.linspace(0, 1, f); p[-f:] *= np.linspace(1, 0, f); vo.append(p); vp.append(k); segs.append([k, s0, s1]); t += s1 - s0; joins.append(round(t, 3))
for k in sorted(set(vp)):                                                # every recording to one loudness before they meet
    wr(T + "/l.wav", np.concatenate([a for a, q in zip(vo, vp) if q == k])); g = 10 ** ((-20 - lufs(T + "/l.wav")) / 20); vo = [a * g if q == k else a for a, q in zip(vo, vp)]
wr(T + "/r.wav", np.concatenate(vo)); ff("-i", T + "/r.wav", "-af", CHAIN, "-ar", "48000", T + "/c.wav"); ff("-i", T + "/c.wav", "-af", "volume=%.2fdB,alimiter=limit=0.89:attack=5:release=150:level=false" % (-16 - lufs(T + "/c.wav")), "-ac", "2", out + "/voice.wav")
tail = round(S.get("tail", .4) / FR) * FR; P = [list(s) for s in segs]; P[-1][2] += tail; args, fl = [], []
for i, (k, a, b) in enumerate(P):                                        # each piece is read on its own, seeking to it, so long recordings stay quick
    args += ["-ss", "%.4f" % max(0, a - .010), "-t", "%.4f" % (b - a + .2), "-i", S["parts"][k]["video"]]; fl.append("[%d:v]fps=30000/1001,trim=end_frame=%d,scale=3840:2160:flags=lanczos,setsar=1,setpts=PTS-STARTPTS[v%d]" % (i, round((b - a) / FR), i))
fl.append("".join("[v%d]" % i for i in range(len(P))) + "concat=n=%d:v=1:a=0[v]" % len(P)); ff(*args, "-filter_complex", ";".join(fl), "-map", "[v]", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-g", "15", "-pix_fmt", "yuv420p", out + "/cut_4k.mp4")
W = hear(out + "/voice.wav"); os.remove(out + "/voice.wav.json"); json.dump(W, open(out + "/words.json", "w")); json.dump(dict(segs=segs, joins=joins[:-1], words_end=round(t, 3), tail=tail), open(out + "/joins.json", "w"), indent=1)
print("\n%.2f s of voice + %.2f s tail, joins at %s\n" % (t, tail, joins[:-1]) + " ".join(w["w"] for w in W) + "\n\neither side of each join, heard on its own:")
for j in joins[:-1]: ff("-ss", "%.3f" % max(0, j - 1.6), "-t", "3.2", "-i", out + "/voice.wav", "-af", "adelay=500|500,apad=pad_dur=0.8", "-ac", "1", "-ar", "16000", T + "/j.wav"); print("  %6.2f  %s" % (j, " ".join(w["w"] for w in hear(T + "/j.wav"))))
