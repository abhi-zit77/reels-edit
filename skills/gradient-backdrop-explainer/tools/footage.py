"""Footage half of the reel: transcribe, cut, frame, grade, and the head cutout.

Everything is cut to one plate (assets/v/me.mp4) that covers both views of the speaker, and one head layer
(assets/v/head.webm) in the same frame, so the two always line up. The stage fades out at the shoulders, so only the
head (with any hat) and the mic need a matte. Hands, clothes and the chair are never cut out: below the fade it is the real room.
"""
import json, os, re, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2

F = 1001 / 30000
SK = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
CODE = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
GRADE = "curves=all='0/0 0.12/0.14 0.35/0.46 0.6/0.74 1/1',eq=saturation=1.02:contrast=1.03"
VOICE = ("highpass=f=80:p=2,equalizer=f=220:t=q:w=1:g=-1.5,equalizer=f=3800:t=q:w=0.9:g=2,deesser=i=0.25,"
         "acompressor=threshold=-26dB:ratio=2.6:attack=8:release=140:makeup=2")
PW = 1280                                  # plate width in source pixels of a 2160-line clip
LOCK = "/private/tmp/reels-render.lock"


def recipe_language():
    if os.name == "nt":
        from word_times import spoken_language
        return spoken_language()
    return "en"


def recipe_whisper(threads, workers=1):
    if os.name == "nt":
        from word_times import load_whisper
        return load_whisper()
    from faster_whisper import WhisperModel
    return WhisperModel("small.en", compute_type="int8", cpu_threads=threads, num_workers=workers)


def ff(*a):
    r = sp.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], stderr=sp.PIPE, text=True)
    if r.returncode: sys.exit("STOP: ffmpeg failed\n" + r.stderr[-900:])
def heavy(*a, **k):
    "One heavy job at a time on this Mac. Inside a job that already holds the turn, just run."
    lock = ([sys.executable, os.environ["REELS_RUNNER"], "_lock"] if os.name == "nt" else ["lockf", "-k", LOCK])
    return sp.run([*([] if os.environ.get("BACKDROP_TURN") else lock), *map(str, a)], **k)
def probe(p):
    s = json.loads(sp.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", p], capture_output=True, text=True).stdout)["streams"][0]
    rot = [abs(int(x.get("rotation", 0))) for x in s.get("side_data_list", [])]
    return (s["height"], s["width"]) if rot and rot[0] in (90, 270) else (s["width"], s["height"])
def lufs(p):
    r = sp.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]), float((re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r) or ["0"])[-1])
def frames(p, vf, w, h, ch):
    q = sp.Popen(["ffmpeg", "-v", "error", "-i", p, *(["-vf", vf] if vf else []), "-f", "rawvideo", "-pix_fmt", "rgb24" if ch == 3 else "gray", "-"], stdout=sp.PIPE, bufsize=1 << 24); n = w * h * ch
    while True:
        b = q.stdout.read(n)
        if len(b) < n: return
        yield np.frombuffer(b, np.uint8).reshape((h, w, 3) if ch == 3 else (h, w))


def listen(c):
    """Word times on the raw clip -> work/words_raw.json and transcript.txt."""

    ff("-i", c.get("audio") or c["clip"], "-vn", "-ac", 1, "-ar", 16000, "work/raw16.wav")
    m = recipe_whisper(6)
    W = []
    segments, speech = m.transcribe("work/raw16.wav", language=recipe_language(), word_timestamps=True, condition_on_previous_text=False, initial_prompt=c.get("names_said") or None)
    with open("work/alignment-language.txt", "w", encoding="utf-8") as language_file:
        language_file.write(speech.language)
    for s in segments:
        for w in s.words:
            if W and re.match(r"[,.\-%'’]", w.word.strip()): W[-1][0] += w.word.strip(); W[-1][2] = round(w.end, 2)
            else: W.append([w.word.strip(), round(w.start, 2), round(w.end, 2)])
    json.dump(W, open("work/words_raw.json", "w"))
    if W and W[-1][2] < 600: sp.run([sys.executable, f"{SK}/tools/align.py", "work/raw16.wav", "work/words_raw.json", speech.language], check=True); W = json.load(open("work/words_raw.json"))
    with open("transcript.txt", "w") as f:
        L = []
        for w in W + [["", 1e9, 1e9]]:
            if L and w[1] - L[-1][2] > .35: f.write(f"{L[0][1]:8.2f} - {L[-1][2]:8.2f}   {' '.join(q[0] for q in L)}\n"); L = []
            L.append(w)
    print(open("transcript.txt").read())


def head_box(c, takes):
    """Median face centre and width in source pixels, from three looks at every take."""
    os.environ.update(GLOG_minloglevel="3", TF_CPP_MIN_LOG_LEVEL="3")
    import mediapipe as mp
    det = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=.4); w, h = probe(c["clip"]); W = 960; H = round(h * W / w / 2) * 2
    def grab(t):
        r = sp.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", c["clip"], "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return np.frombuffer(r, np.uint8).reshape(H, W, 3)
    ts = [a + (b - a) * u for a, b in takes for u in (.15, .5, .85)]
    with ThreadPoolExecutor(5) as ex: im = list(ex.map(grab, ts))
    P = []
    for f in im:
        r = det.process(f).detections
        if r:
            b = max(r, key=lambda d: d.location_data.relative_bounding_box.width).location_data.relative_bounding_box
            P.append(((b.xmin + b.width / 2) * w, (b.ymin + b.height / 2) * h, b.width * w))
    if not P: sys.exit("STOP: no face found; set face: [cx, cy, width] in film.json (source pixels)")
    return [float(np.median([p[i] for p in P])) for i in range(3)], (w, h)


def cut(c):
    T = [[round(a / F), round(b / F)] for a, b in c["takes"]]
    if not T: sys.exit("STOP: put the takes you want in film.json first, [[from, to], ...] in seconds of the clip")
    fc, (w, h) = head_box(c, c["takes"]); fc = c.get("face") or fc; q = h / 2160 if w > h else w / PW
    cw = int(min(w, PW * q) // 2 * 2); x = int(max(0, min(w - cw, fc[0] - cw / 2)) // 2 * 2); grade = c.get("grade", GRADE)
    def enc(i):
        a, b = T[i]
        ff("-ss", f"{max(0, a * F - .004):.5f}", "-i", c["clip"], "-frames:v", b - a, "-an", "-vf", f"crop={cw}:{h}:{x}:0,{grade},setpts=N*1001/30000/TB,format=yuv420p", "-r", "30000/1001",
           "-c:v", "libx264", "-preset", "fast", "-crf", 13, "-g", 12, "-bf", 0, "-threads", 4, "-video_track_timescale", 30000, *CODE, f"work/seg{i}.mp4")
    with ThreadPoolExecutor(3) as ex: list(ex.map(enc, range(len(T))))
    open("work/seg.txt", "w").write("".join(f"file 'seg{i}.mp4'\n" for i in range(len(T))))
    ff("-f", "concat", "-safe", 0, "-i", "work/seg.txt", "-c", "copy", "assets/v/me.mp4")
    g = "".join(f"[0:a]atrim={a * F:.5f}:{b * F:.5f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={(b - a) * F - .03:.4f}:d=0.03[s{i}];" for i, (a, b) in enumerate(T))
    ff("-i", c.get("audio") or c["clip"], "-filter_complex", g + "".join(f"[s{i}]" for i in range(len(T))) + f"concat=n={len(T)}:v=0:a=1,{VOICE}[o]", "-map", "[o]", "-ac", 1, "-ar", 48000, "work/voice.wav")
    ff("-i", "work/voice.wav", "-af", f"volume={-15 - lufs('work/voice.wav')[0]:.2f}dB,alimiter=limit=0.8:attack=3:release=60:level=false", "-ar", 48000, "-c:a", "pcm_s16le", "assets/audio/voice.wav")
    raw = json.load(open("work/words_raw.json")); W = []; t = 0; joins = []
    for a, b in T:
        for wd, s, e in raw:
            if a * F <= (s + e) / 2 < b * F: W.append([wd, round(t + max(0, s - a * F), 3), round(t + min(e, b * F) - a * F, 3)])
            if s < a * F - .12 < e - .1: print(f"note: the take at {a * F:.2f} may start inside '{wd}'")
            if s < b * F - .05 and e > b * F + .12: print(f"note: the take ending {b * F:.2f} may cut '{wd}'")
        t += (b - a) * F; joins.append(round(t, 4))
    pl = {"frames": sum(b - a for a, b in T), "dur": round(t, 4), "joins": joins[:-1], "w": cw, "h": h, "face": [fc[0] - x, fc[1], fc[2]]}
    language = recipe_language() or "auto"
    if os.path.isfile("work/alignment-language.txt"):
        with open("work/alignment-language.txt", encoding="utf-8") as language_file:
            language = language_file.read().strip() or language
    json.dump(W, open("work/w.json", "w")); sp.run([sys.executable, f"{SK}/tools/align.py", "work/voice.wav", "work/w.json", language], check=True); W = json.load(open("work/w.json"))
    old = json.load(open("work/cut.json"))["plate"] if os.path.exists("work/cut.json") else {}          # a re-cut with the same frames keeps its head layer
    if all(old.get(k) == pl[k] for k in ("frames", "joins", "w", "h")): pl.update({k: old[k] for k in ("top", "cap_top") if k in old})
    json.dump({"plate": pl, "words": W}, open("work/cut.json", "w"), indent=0)
    print(f"{pl['frames']} frames, {t:.2f} s, plate {cw}x{h}, face at {fc[0] - x:.0f},{fc[1]:.0f} ({fc[2]:.0f} wide)")
    print(" ".join(f"{a}@{s:.2f}" for a, s, e in W))


def matte(c, only=None):
    """head.webm: the head and the mic, everything else clear. Works on the top part of the plate only."""
    cj = json.load(open("work/cut.json")); p = cj["plate"]; w, h, n = p["w"], p["h"], p["frames"]; fx, fy, fw = p["face"]
    y0 = int(max(0, fy - 2.0 * fw) // 2 * 2); y1 = int(min(h, fy + 2.4 * fw) // 2 * 2); HH = y1 - y0     # top of the head to chest
    if os.name == "nt":
        from reels_runtime import native_command
        cmd = native_command("pmatte-bgra")
    else:
        exe = os.path.expanduser("~/.cache/reels-edit/bin/gradient-backdrop-pmatte"); src = f"{SK}/tools/pmatte.swift"
        if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src): os.makedirs(os.path.dirname(exe), exist_ok=True); sp.run(["swiftc", "-O", src, "-o", exe], check=True, stderr=sp.DEVNULL)
        cmd = [exe]
    ff("-i", "assets/v/me.mp4", "-vf", f"crop={w}:{HH}:0:{y0}", "-c:v", "libx264", "-preset", "veryfast", "-crf", 12, "-pix_fmt", "yuv420p", *CODE, "work/top.mp4")
    mw = 960; mh = round(HH * mw / w / 2) * 2                   # the matte model works smaller than this anyway
    def masks():
        d = sp.Popen(["ffmpeg", "-v", "error", "-i", "work/top.mp4", "-vf", f"scale={mw}:{mh}", "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=sp.PIPE); q = sp.Popen([*cmd, str(mw), str(mh)], stdin=d.stdout, stdout=sp.PIPE, bufsize=1 << 22); d.stdout.close()
        while True:
            z = q.stdout.read(mw * mh)
            if len(z) < mw * mh:
                if q.wait() or d.wait():
                    raise RuntimeError("Person matte or frame decoder failed")
                return
            yield np.frombuffer(z, np.uint8).reshape(mh, mw)
    # the mic does not move: one still matte, grown from a polygon (film.json mic: [[x, y], ...] in plate pixels)
    mic = np.zeros((HH, w), np.float32)
    if c.get("mic"):
        med = np.median(np.stack([f for i, f in enumerate(frames("work/top.mp4", None, w, HH, 3)) if i % max(1, n // 24) == 0]), 0).astype(np.uint8)
        poly = np.array([[a, b - y0] for a, b in c["mic"]], np.int32); m = np.zeros((HH, w), np.uint8); cv2.fillPoly(m, [poly], 1)
        r = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)); lab = np.full((HH, w), cv2.GC_BGD, np.uint8); lab[cv2.dilate(m, r) > 0] = cv2.GC_PR_BGD; lab[m > 0] = cv2.GC_PR_FGD; lab[cv2.erode(m, r) > 0] = cv2.GC_FGD
        cv2.grabCut(cv2.cvtColor(med, cv2.COLOR_RGB2BGR), lab, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
        m = cv2.erode(np.isin(lab, (1, 3)).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))).astype(np.float32)
        wall = cv2.GaussianBlur(med.astype(np.float32), (0, 0), 1); m *= 1 - np.clip((wall[..., 0] - wall[..., 2] - 14) / 16, 0, 1)       # no rim of a warm wall round a black mic
        mic = cv2.GaussianBlur(m, (0, 0), 1.6)
        t0, t1 = poly[:, 1].min(), poly[:, 1].max(); mic *= np.clip((np.arange(HH) - t0 - .20 * (t1 - t0)) / (.34 * (t1 - t0)), 0, 1)[:, None] ** 1.5       # its stand melts into the backdrop: no post ending in mid air
    R = 2; TAU = 7.; cuts = {round(j / F) for j in p["joins"]}; shot = lambda i: sum(i >= q for q in cuts)
    guide = lambda im: cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY), (0, 0), 1.2).astype(np.float32)
    def guided(I, q, r, eps):
        b = lambda z: cv2.boxFilter(z, -1, (2 * r + 1,) * 2); mI, mq = b(I), b(q); a = (b(I * q) - mI * mq) / (b(I * I) - mI * mI + eps); return b(a) * I + b(mq - a * mI)
    def clean(im, q):
        a = cv2.resize(q, (w, HH), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
        hard = (a > .4).astype(np.uint8); k, lab, st, _ = cv2.connectedComponentsWithStats(hard, 8)
        if k > 1: hard = (lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
        bg = np.pad(1 - hard, ((1, 0), (1, 1)), constant_values=1); z = np.zeros((bg.shape[0] + 2, bg.shape[1] + 2), np.uint8); cv2.floodFill(bg, z, (0, 0), 2)
        holes = (bg[1:, 1:-1] == 1).astype(np.uint8)                                   # a gap that never reaches the edge is part of the person
        a = a * cv2.dilate(hard, np.ones((9, 9), np.uint8)); return np.maximum(a, cv2.GaussianBlur(holes.astype(np.float32), (0, 0), 1.2))
    enc = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{HH}", "-r", "30000/1001", "-i", "-", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "16",
                    "-row-mt", "1", "-threads", "8", "-deadline", "good", "-cpu-used", "4", "-auto-alt-ref", "0", *CODE, "assets/v/head.webm"], stdin=sp.PIPE)
    buf = {}; prev = None; crawl = []; chk = []; tops = []
    def emit(t):
        nonlocal prev
        im, a0, g0 = buf[t]; acc, ws = a0.copy(), np.ones_like(a0)
        for j, (_, a, g) in buf.items():
            if j == t or abs(j - t) > R or shot(j) != shot(t): continue
            u = np.exp(-cv2.GaussianBlur(np.abs(g - g0), (0, 0), 3) / TAU) * (.8 if abs(j - t) == 1 else .55); acc += u * a; ws += u
        a = np.clip(guided(g0 / 255, acc / ws, 8, 1e-3), 0, 1)
        a = np.clip((a - .32) / .5, 0, 1)                                              # pull the edge in a touch: no rim of the wall
        a = np.maximum(a, mic); a[:3] = 0
        # the wall's colour bleeds into the soft edge: take the colour there from just inside the person
        solid = (a > .97).astype(np.float32); num = cv2.GaussianBlur(im.astype(np.float32) * solid[..., None], (0, 0), 5); den = cv2.GaussianBlur(solid, (0, 0), 5)[..., None]
        inside = num / np.maximum(den, 1e-3); e = ((a > .01) & (a < .97) & (den[..., 0] > .02))[..., None]; rgb = np.where(e, inside * .75 + im * .25, im)
        if prev is not None and t - 1 in buf and shot(t) == shot(t - 1): crawl.append(float(np.abs(a - prev)[np.abs(g0 - buf[t - 1][2]) < 2].mean() * 1000))
        yy = np.where((a > .5).sum(1) > 30)[0]; tops.append(yy[0] if len(yy) else 0)
        prev = a; enc.stdin.write(np.dstack([np.clip(rgb, 0, 255), a * 255 + .5]).astype(np.uint8).tobytes())
        if t % max(1, n // 24) == 0: chk.append(np.clip(rgb * a[..., None] + np.array([255, 0, 255.]) * (1 - a[..., None]), 0, 255).astype(np.uint8))
    i = -1
    for i, (im, q) in enumerate(zip(frames("work/top.mp4", None, w, HH, 3), masks())):
        if i % 100 == 0: print(f"matte {i} of {n}", flush=True)
        buf[i] = (im, clean(im, q), guide(im))
        if i >= R: emit(i - R)
        buf.pop(i - 2 * R - 1, None)
    for t in range(max(0, i + 1 - R), i + 1): emit(t)
    if i + 1 != n: sys.exit(f"STOP: only {i + 1} of {n} frames were cut out; run matte again")
    enc.stdin.close(); enc.wait(); p["top"] = [y0, HH]; p["cap_top"] = round(y0 + float(np.median(tops))); json.dump(cj, open("work/cut.json", "w"), indent=0)
    s = [cv2.resize(x[:, :, ::-1], (w // 4, HH // 4), interpolation=cv2.INTER_AREA) for x in chk[:24]]
    while len(s) % 6: s.append(np.zeros_like(s[0]))
    cv2.imwrite("qa/matte.jpg", np.vstack([np.hstack(s[k:k + 6]) for k in range(0, len(s), 6)]), [1, 90])
    print(f"head layer: {i + 1} of {n} frames, {w}x{HH} from y {y0}; still-area crawl {np.mean(crawl):.2f}, worst {np.max(crawl):.2f} (per mille). Look at qa/matte.jpg")
