#!/usr/bin/env python3
"""Stacked word captions: every step, one command each.

  tight new <project> TALK [TALK ...] [--broll CLIP ...]   make a project (the clips are only read); a bare name goes in ~/reels
  tight listen <project>                clean the voice, transcribe with word times -> transcript.txt
  tight broll <project>                 a still every few seconds of each b-roll clip -> qa/broll_<name>.jpg, to pick from
  tight cut <project>                   cut, frame, grade and join the shots in reel.json, cut out the head
  tight build <project>                 write out/index.html from reel.json and type.json
  tight check <project>                 renderer check, words over a face, words outside the phone's safe area
  tight snap <project> t1,t2,...        stills -> qa/snap.jpg
  tight sheet <project>                 every group and every cut in stills, before rendering
  tight render <project>                240 fps, real motion blur, 29.97 fps, -14 LUFS -> renders/final.mp4
  tight verify <project>                words, length, loudness, black frames, strips of the final
  tight go <project>                    cut to verify in one turn at the lock (stops if the check fails)
  tight deliver <project> [folder]      final and phone preview -> that folder (default: final/)
"""
import os
os.environ.update(GLOG_minloglevel="3", TF_CPP_MIN_LOG_LEVEL="3")
import glob, json, re, shutil, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor

SK = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
F = 1001 / 30000                      # one finished frame
PW, PH = 1512, 2688                   # the plate: 1.4 times the phone, so the opening push-in stays sharp
HFV = "0.10.41"
LOCK = "/private/tmp/reels-render.lock"
DF = os.environ.get("REELS_DEEPFILTER") or os.path.expanduser("~/.cache/deepfilternet-venv/bin/deepFilter")
CODE = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
FONT = f"{SK}/assets/fonts/Inter-Variable.ttf"
# highlights stop near 210 so pure white type stays the brightest thing on screen
GRADE = {"natural": "curves=master='0/0 0.1/0.1 0.3/0.325 0.5/0.55 0.8/0.79 1/0.87'",
         "film": "curves=master='0/0.01 0.1/0.06 0.5/0.52 0.8/0.75 1/0.83',curves=r='0/0 0.12/0.1 1/1':b='0/0.012 0.2/0.21 0.75/0.71 1/0.94',eq=saturation=1.06",
         "light": "curves=master='0/0 0.15/0.14 0.4/0.6 0.55/0.84 0.75/0.95 1/0.98'",      # a pale b-roll surface under dark diff type
         "none": "null"}
VOICE = ("highpass=f=80:p=2,equalizer=f=220:t=q:w=1:g=-1.5,equalizer=f=3800:t=q:w=0.9:g=2,deesser=i=0.25,"
         "acompressor=threshold=-26dB:ratio=2.6:attack=8:release=140:makeup=2")
CAM = {"pull": (1.387, 1, 2.89), "punch": (1, 1.19, 4.0), "push": (1, 1.15, 2.7), "drift": (1, 1, 1)}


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


def run(*a, **k): return sp.run([str(x) for x in a], check=True, **k)
def out(*a): return sp.run([str(x) for x in a], capture_output=True, text=True)
def die(m): sys.exit("STOP: " + m)
def load(p, d=None): return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
def save(p, o, **k): json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, **k)
def ff(*a):
    r = sp.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], stderr=sp.PIPE, text=True)
    if r.stderr.strip(): print(r.stderr.strip()[:600], file=sys.stderr)
    if r.returncode: die("ffmpeg failed: " + " ".join(map(str, a))[:300])


def lufs(p, a=None, b=None):
    r = out("ffmpeg", "-hide_banner", "-nostats", *(["-ss", a, "-to", b] if a is not None else []), "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-").stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]), float((re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r) or ["0"])[-1])


def samples(p, rate=16000, ch=1):
    import numpy as np
    r = sp.run(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", str(ch), "-ar", str(rate), "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(r, np.float32)
    return x if ch == 1 else x.reshape(-1, ch)


def hf():
    """One pinned copy of the renderer. Several `npx hyperframes` at once collide while they update themselves."""
    if os.name == "nt":
        from reels_runtime import hyperframes_command
        return hyperframes_command(f"hyperframes@{HFV}")
    for i in range(2):
        for p in glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/hyperframes/package.json")):
            if load(p).get("version") == HFV: return ["node", os.path.join(os.path.dirname(p), "bin", "hyperframes.mjs")]
        if i == 0: out("npx", "--yes", f"hyperframes@{HFV}", "--version")
    die(f"hyperframes {HFV} could not be installed with npx")


def place(p):
    """A bare project name lands in $REELS_HOME (~/reels); anything with a slash is used as it is."""
    p = os.path.expanduser(p)
    return p if os.path.dirname(p) or "/" in p or p in (".", "..") else os.path.join(os.environ.get("REELS_HOME") or os.path.expanduser("~/reels"), p)


def cfg():
    c = load("reel.json") or die("no reel.json here; run `tight new` first")
    for k, v in (("speed", 1.08), ("join", "soft"), ("grade", "natural"), ("shade", .2), ("sheen", .4), ("broll", {})): c.setdefault(k, v)
    for k in ("talk", "broll"): c[k] = {n: os.path.expanduser(p) for n, p in c.get(k, {}).items()}
    return c


def shots(c):
    S = c.get("shots") or die("reel.json has no shots yet")
    if len({s["id"] for s in S}) != len(S): die("two shots share an id")
    return S


def size(p):
    r = json.loads(out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", p).stdout)["streams"][0]
    rot = [abs(int(s["rotation"])) for s in r.get("side_data_list", []) if "rotation" in s]     # iPhone clips list other data first
    return (r["height"], r["width"]) if rot and rot[0] in (90, 270) else (r["width"], r["height"])


def faces(imgs):
    """Largest face in each picture as x, y, w, h in 0..1, or None."""
    import mediapipe as mp
    sys.stderr.flush(); err = os.dup(2); os.dup2(os.open(os.devnull, os.O_WRONLY), 2)      # MediaPipe talks a lot
    det = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=.4); R = []
    for f in imgs:
        r = det.process(f).detections if f is not None else None
        b = max(r, key=lambda d: d.location_data.relative_bounding_box.width).location_data.relative_bounding_box if r else None
        R.append((b.xmin, b.ymin, b.width, b.height) if b else None)
    os.dup2(err, 2); return R


def heard(c, n):
    """The words with their times put right: Whisper stretches a word over the pause before it, and misspells names ("fix" in reel.json)."""
    import numpy as np
    W = [list(w) for w in load(f"cut/{n}.words.json") or die("run `tight listen` first")]; x = samples(f"cut/{n}.wav"); m = len(x) // 160
    db = 20 * np.log10(np.sqrt((x[:m * 160].reshape(-1, 160) ** 2).mean(1)) + 1e-9); on = db > np.percentile(db[db > -75], 92) - 24
    for w in W:
        a, b = int(w[1] * 100), min(m, int(w[2] * 100))
        if b - a < 45: continue
        v = np.where(on[a:b])[0]
        if not len(v): continue
        runs = np.split(v, np.where(np.diff(v) > 18)[0] + 1); runs = [r for r in runs if len(r) >= 6] or [v]
        w[1], w[2] = round((a + runs[-1][0]) / 100, 2), round((a + runs[-1][-1] + 1) / 100, 2)      # the last piece of sound is the word
    fix = [(k.split(), v) for k, v in c.get("fix", {}).items()]; i = 0
    while i < len(W):
        for k, v in fix:
            if [re.sub(r"[.,!?]$", "", w[0]) for w in W[i:i + len(k)]] == k:
                e = W[i + len(k) - 1]; W[i:i + len(k)] = [[v + (re.findall(r"[.,!?]$", e[0]) or [""])[0], W[i][1], e[2]]]; break
        i += 1
    return W


def still(p, t, W=960):
    import numpy as np
    w, h = size(p); H = round(h * W / w / 2) * 2
    raw = sp.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", p, "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3) if len(raw) == W * H * 3 else None


# ---------- new ----------
def new(project, a):
    i = a.index("--broll") if "--broll" in a else len(a); talk, br = a[:i], a[i + 1:]
    ab = lambda L: {os.path.splitext(os.path.basename(p))[0]: os.path.abspath(os.path.expanduser(p)) for p in L}
    talk, br = ab(talk), ab(br)
    if not talk: die("give at least one talking clip")
    for p in [*talk.values(), *br.values()]:
        if not os.path.exists(p): die("not found: " + p)
    if os.path.exists(os.path.join(project, "reel.json")): die("that project already exists")
    os.makedirs(project, exist_ok=True); os.chdir(project)
    for d in ("cut/seg", "qa", "renders", "assets/v", "assets/audio"): os.makedirs(d, exist_ok=True)
    shutil.copytree(f"{SK}/assets/fonts", "assets/fonts", dirs_exist_ok=True)
    slug = os.path.basename(os.path.abspath("."))
    save("meta.json", {"id": slug, "name": slug})
    save("hyperframes.json", {"paths": {"assets": "assets"}, "media": {"autoProxy": True}, "authoringSkill": "hyperframes"})
    save("reel.json", {"title": slug, "talk": talk, "broll": br, "speed": 1.08, "join": "soft", "grade": "natural", "names_said": "", "shots": []}, indent=1)
    print("made", os.getcwd(), "\nnext: tight listen, then write the shots into reel.json")


# ---------- listen ----------
def listen():
    import numpy as np

    c = cfg()

    def clean(n):
        o = f"cut/{n}.wav"
        if os.path.exists(o): return
        raw = f"cut/{n}_raw.wav"; ff("-i", c["talk"][n], "-vn", "-ar", "48000", "-c:a", "pcm_s16le", raw)
        probe = out("ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels", "-of", "json", raw)
        x = samples(raw, 16000, int(json.loads(probe.stdout)["streams"][0]["channels"]))
        if x.ndim == 1: x = x[:, None]
        lv = [20 * np.log10(np.sqrt((x[:, i] ** 2).mean()) + 1e-9) for i in range(x.shape[1])]
        k = int(np.argmax(lv)); print(n, "channel levels", [round(float(l), 1) for l in lv], "-> using channel", k + 1)
        one = f"cut/{n}_one.wav"; ff("-i", raw, "-af", f"pan=mono|c0=c{k}", "-ar", "48000", "-c:a", "pcm_s16le", one)
        if os.path.exists(DF):
            os.makedirs(f"cut/df_{n}", exist_ok=True); run(DF, one, "--atten-lim", "18", "-o", f"cut/df_{n}", capture_output=True)
            shutil.move(glob.glob(f"cut/df_{n}/*.wav")[0], o); shutil.rmtree(f"cut/df_{n}")
        elif os.name == "nt":
            from reels_runtime import native_command
            print("  cleaning the voice with RNNoise")
            sp.run([*native_command("isolate"), one, o, "70"], check=True)
        else: shutil.move(one, o); print("  no DeepFilterNet here: room noise left in")
        for f in (raw, one):
            if os.path.exists(f): os.remove(f)
    with ThreadPoolExecutor(2) as ex: list(ex.map(clean, c["talk"]))
    todo = [n for n in c["talk"] if not os.path.exists(f"cut/{n}.words.json")]
    m = recipe_whisper(8) if todo else None
    for n in todo:
        seg, _ = m.transcribe(f"cut/{n}.wav", language=recipe_language(), word_timestamps=True, condition_on_previous_text=False, initial_prompt=c.get("names_said") or None)
        W = []
        for w in (w for s in seg for w in s.words):      # "130" + ",000" and "end" + "-to" are one word
            if W and re.match(r"[,.\-%'’]", w.word.strip()): W[-1][0] += w.word.strip(); W[-1][2] = round(w.end, 2)
            else: W.append([w.word.strip(), round(w.start, 2), round(w.end, 2)])
        save(f"cut/{n}.words.json", W)
    with open("transcript.txt", "w") as f:
        for n in c["talk"]:
            line = []
            for w in heard(c, n) + [["", 1e9, 1e9]]:
                if line and w[1] - line[-1][2] > .45:
                    f.write(f"{n}  {line[0][1]:8.2f} - {line[-1][2]:8.2f}   {' '.join(q[0] for q in line)}\n"); line = []
                line.append(w)
    print(open("transcript.txt").read())


def broll():
    c = cfg()
    for n, p in c["broll"].items():
        d = float(out("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p).stdout); k = 24; T = [d * (i + .5) / k for i in range(k)]
        with ThreadPoolExecutor(4) as ex: im = list(ex.map(lambda t: still(p, t, 360), T))
        tile([label(x[:, :, ::-1].copy(), f"{t:.1f}s") for x, t in zip(im, T) if x is not None], f"qa/broll_{n}.jpg", 8, 240)


# ---------- cut ----------
def pmatte():
    if os.name == "nt":
        from reels_runtime import native_command
        return native_command("pmatte-raw")
    b = os.path.expanduser("~/.cache/reels-edit/bin/stacked-word-pmatte"); s = f"{SK}/tools/pmatte.swift"; os.makedirs(os.path.dirname(b), exist_ok=True)
    if not os.path.exists(b) or os.path.getmtime(b) < os.path.getmtime(s): run("swiftc", "-O", s, "-o", b, stderr=sp.DEVNULL)
    return [b]


def frames(p, w, h, gray=False):
    import numpy as np
    n = w * h * (1 if gray else 3); P = sp.Popen(["ffmpeg", "-v", "error", "-i", p, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray" if gray else "rgb24", "-"], stdout=sp.PIPE)
    while True:
        b = P.stdout.read(n)
        if len(b) < n: break
        yield np.frombuffer(b, np.uint8).reshape((h, w) if gray else (h, w, 3))
    P.wait()


def cut():
    import cv2, numpy as np
    c = cfg(); S = shots(c); SPD = c["speed"]; g = GRADE.get(c["grade"], c["grade"])
    words = {n: heard(c, n) for n in c["talk"]}
    used = [s["take"][0] for s in S]; main = max(set(used), key=used.count); base = None; wav = {}
    for n in [main] + [x for x in c["talk"] if x != main and x in used]:     # one voice chain, every clip matched to the main one
        T = [s["take"] for s in S if s["take"][0] == n]; l = lufs(f"cut/{n}.wav", min(t[1] for t in T), max(t[2] for t in T))[0]; base = l if base is None else base
        wav[n] = f"cut/{n}_fx.wav"; ff("-i", f"cut/{n}.wav", "-af", f"volume={base - l:.2f}dB,{VOICE}", "-ar", "48000", "-c:a", "pcm_s24le", wav[n])
    X = {n: samples(p) for n, p in wav.items()}; plan = []; t0 = 0
    print("shot      length   notes")
    for s in S:
        n, a, b = s["take"]; m = int((b - a) * 100); i0 = int(a * 16000); note = []
        db = np.array([20 * np.log10(np.sqrt((X[n][i0 + i * 160:i0 + (i + 1) * 160] ** 2).mean() + 1e-12)) for i in range(m)])
        pk = np.percentile(db, 95); quiet = db < max(np.percentile(db, 5) + 5, pk - 23); soft = db < pk - 14; h = 0
        while h < m:                       # first real sound: a click shorter than 80 ms with silence after it does not count
            if quiet[h]: h += 1; continue
            e = h
            while e < m and not quiet[e]: e += 1
            if e - h < 8 and quiet[e:e + 20].all() and e + 20 < m: h = e; continue
            break
        t = m
        while t > h and soft[t - 1]: t -= 1
        last = s is S[-1]; hold = s.get("hold", .45 if last else 0)
        p = a + max(0, h / 100 - .04); q = min(b + hold, a + t / 100 + (.12 + hold))
        i = h
        while i < t:
            j = i
            while j < t and quiet[j]: j += 1
            if j - i >= 28: note.append(f"pause at {a + i / 100:.2f}-{a + j / 100:.2f}s inside, split the shot to lose it")
            i = max(j, i + 1)
        for w, x, y in words[n]:
            if x < a - .15 < y - .27: note.append(f"may start inside '{w}'")
            if x < b - .05 and y > b + .15: note.append(f"may end inside '{w}'")
        N = round((q - p) / SPD / F); W = [[w, round(max(0, x - p) / SPD, 3), round(min((y - p) / SPD, N * F), 3)] for w, x, y in words[n] if a < (x + y) / 2 < b]
        plan.append({"id": s["id"], "clip": n, "src": round(p, 4), "n": N, "f0": t0, "words": W}); t0 += N
        print(f"{s['id']:9} {N * F:5.2f}    {'; '.join(note)}")

    # framing: top of the head to chin about .3 of the frame, top of the head near y 500
    def frame(k):
        s, P = S[k], plan[k]; fr = s.get("frame", {}); ov = s.get("over"); p = c["broll"][ov[0]] if ov else c["talk"][P["clip"]]; w, h = size(p); full = min(w, h * 9 / 16)
        if ov: cw = full / fr.get("zoom", 1); return cw, fr.get("x", .5) * w, fr.get("y", .5) * h, .5, p, w, h
        L = [still(p, P["src"] + P["n"] * F * SPD * u) for u in (.1, .35, .6, .85)]; B = [b for b in faces(L) if b]
        if not B: print(f"{s['id']}: no face found, framed on the middle; set \"frame\""); return full / fr.get("zoom", 1), w / 2, h / 2, .5, p, w, h
        x, y, fw, fh = np.median([(b[0] + b[2] / 2, b[1] + b[3] / 2, b[2], b[3]) for b in B], 0); cw = fw * w * 2.47 if "zoom" not in fr else full / fr["zoom"]
        return min(full, max(cw, 1080)), fr.get("x", x) * w, fr.get("y", y) * h, .465, p, w, h
    fm = [frame(k) for k in range(len(S))]
    tk = [k for k in range(len(S)) if not S[k].get("over")]
    for n in {plan[k]["clip"] for k in tk}:                                   # the same size for every shot of one clip
        z = float(np.median([fm[k][0] for k in tk if plan[k]["clip"] == n and "zoom" not in S[k].get("frame", {})] or [0]))
        for k in tk:
            if plan[k]["clip"] == n and z and "zoom" not in S[k].get("frame", {}): fm[k] = (z, *fm[k][1:])

    fresh = {}
    def enc(k):
        cw, cx, cy, at, p, w, h = fm[k]; ch = cw * 16 / 9; ch = min(ch, h); cw = ch * 9 / 16; cw, ch = int(cw // 2 * 2), int(ch // 2 * 2)
        x = int(max(0, min(w - cw, cx - cw / 2)) // 2 * 2); y = int(max(0, min(h - ch, cy - ch * at)) // 2 * 2); s, P = S[k], plan[k]; ov = s.get("over")
        ss, sp_ = (ov[1], ov[2] if len(ov) > 2 else 1) if ov else (P["src"], SPD)
        vf = f"crop={cw}:{ch}:{x}:{y},scale={PW}:{PH}:flags=lanczos:out_range=tv,format=yuv420p"; post = f"{GRADE.get(s.get('grade', c['grade']), s.get('grade', c['grade']))},setpts=(PTS-STARTPTS)/{sp_},fps=30000/1001:round=near,scale=out_range=tv,format=yuv420p,setparams=range=tv"
        extra, graph = [], f"[0:v]{vf},{post}[o]"
        if s.get("hide"):                  # anything private on a screen in a still shot: corners in 0..1 of the source picture
            m = np.zeros((PH, PW), np.uint8); cv2.fillPoly(m, [np.int32([[(u * w - x) / cw * PW, (v * h - y) / ch * PH] for u, v in q]) for q in (s["hide"] if isinstance(s["hide"][0][0], list) else [s["hide"]])], 255)
            cv2.imwrite(f"cut/seg/{s['id']}_hide.png", cv2.GaussianBlur(m, (0, 0), 5)); extra = ["-i", f"cut/seg/{s['id']}_hide.png"]
            graph = f"[0:v]{vf},format=yuv444p,split[a][b];[b]gblur=sigma=17[c];[1:v]format=gray,format=yuv444p,extractplanes=y,split=3[m1][m2][m3];[m1][m2][m3]mergeplanes=0x001020:yuv444p[m];[m]loop=-1:1[ml];[a][c][ml]maskedmerge,{post}[o]"
        key = f"{p} {ss} {P['n']} {s.get('hide')} {graph}"; kf = f"cut/seg/{s['id']}.key"; fresh[s["id"]] = not (os.path.exists(kf) and open(kf).read() == key)
        if not fresh[s["id"]]: return cw        # nothing about this shot changed since the last cut
        if os.path.exists(kf): os.remove(kf)
        ff("-ss", f"{max(0, ss):.4f}", "-i", p, *extra, "-an", "-filter_complex", graph, "-map", "[o]",
           "-frames:v", P["n"], "-c:v", "libx264", "-preset", "fast", "-crf", "13", "-g", "12", "-bf", "0", "-threads", "4", "-video_track_timescale", "30000", *CODE, f"cut/seg/{s['id']}.mp4")
        got = int(out("ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", f"cut/seg/{s['id']}.mp4").stdout.strip().strip(",") or 0)
        if got != P["n"]: die(f"{s['id']}: the clip gave {got} frames, {P['n']} are needed; start its b-roll earlier")
        open(kf, "w").write(key); return cw
    with ThreadPoolExecutor(3) as ex: cws = list(ex.map(enc, range(len(S))))
    open("cut/list.txt", "w").write("".join(f"file 'seg/{s['id']}.mp4'\n" for s in S))
    # one encode, never a stream copy: if two shots differ in any flag the renderer unpacks the frames after the cut early
    ff("-f", "concat", "-safe", "0", "-i", "cut/list.txt", "-c:v", "libx264", "-preset", "fast", "-crf", "13", "-g", "12", "-bf", "0", "-video_track_timescale", "30000", "-color_range", "tv", *CODE, "assets/v/me.mp4")
    # voice
    names = list(wav); G = ""
    for i, P in enumerate(plan):
        d = P["n"] * F; G += (f"[{names.index(P['clip'])}:a]atrim={P['src']:.5f}:{P['src'] + d * SPD:.5f},asetpts=PTS-STARTPTS,atempo={SPD},apad,atrim=end={d:.5f},"
                              f"afade=t=in:d=0.012,afade=t=out:st={d - .03:.4f}:d=0.03[s{i}];")
    G += "".join(f"[s{i}]" for i in range(len(plan))) + f"concat=n={len(plan)}:v=0:a=1[o]"
    ff(*sum((["-i", wav[n]] for n in names), []), "-filter_complex", G, "-map", "[o]", "-ac", "1", "cut/voice.wav")
    ff("-i", "cut/voice.wav", "-af", f"volume={-14.4 - lufs('cut/voice.wav')[0]:.2f}dB,alimiter=limit=0.8:attack=3:release=60:level=false", "-ar", "48000", "-c:a", "pcm_s16le", "assets/audio/voice.wav")

    # the head, cut out of the same footage, so words can pass behind it
    b = pmatte(); M = {}
    for k in tk:
        i = S[k]["id"]
        if fresh[i] or not os.path.exists(f"cut/seg/{i}.mask"):
            ff("-i", f"cut/seg/{i}.mp4", "-vf", "scale=1080:1920", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", *CODE, f"cut/seg/{i}_p.mp4")
            for go in range(3):
                try: run(*b, f"cut/seg/{i}_p.mp4", f"cut/seg/{i}.tmp", "--smooth", "0", "--size", "540x960", stdout=sp.DEVNULL, timeout=30 + plan[k]["n"]); break
                except (sp.TimeoutExpired, sp.CalledProcessError) as e: print(f"{i}: the cut-out helper stalled, trying again")
            else: die(f"{i}: the cut-out helper stalled three times; the Mac is probably overloaded, run `tight cut` again later")
            os.replace(f"cut/seg/{i}.tmp", f"cut/seg/{i}.mask")
        m = np.fromfile(f"cut/seg/{i}.mask", np.uint8).reshape(-1, 960, 540); m = m[:plan[k]["n"]]
        if len(m) < plan[k]["n"]: m = np.concatenate([m, np.repeat(m[-1:], plan[k]["n"] - len(m), 0)])
        q = np.pad(m, ((1, 1), (0, 0), (0, 0)), mode="edge"); m = np.median(np.stack([q[:-2], q[1:-1], q[2:]]), 0)     # no one-frame flicker
        bw = m > 128; top = []
        for z in bw:
            r = np.where(z.sum(1) > 40)[0]; top.append(r[0] * 2 if len(r) else 1920)
        plan[k]["cap"] = int(np.percentile(top, 12)); plan[k]["tops"] = [int(v) for v in top]; M[k] = m
        print(f"{i}: top of the head at y {min(top)}-{max(top)}, words sit on {plan[k]['cap']}")
    if tk:
        y0 = max(0, min(min(plan[k]["tops"]) for k in tk) - 40) // 2 * 2; y1 = min(1920, max(plan[k]["cap"] for k in tk) + 520) // 2 * 2; H = y1 - y0; cur = 0
        P = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"1080x{H}", "-r", "30000/1001", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuva420p", *CODE, "-c:v", "libvpx-vp9",
                      "-b:v", "0", "-crf", "16", "-row-mt", "1", "-cpu-used", "4", "-auto-alt-ref", "0", "assets/v/head.webm"], stdin=sp.PIPE)
        ramp = np.clip((y1 - np.arange(y0, y1)) / 90, 0, 1)[:, None]
        for k in range(len(S)):
            if k not in M: P.stdin.write(b"\0" * (1080 * H * 4 * plan[k]["n"])); continue
            for j, f in enumerate(frames(f"cut/seg/{S[k]['id']}.mp4", 1080, 1920)):
                a = M[k][j].astype(np.float32); big = cv2.morphologyEx((a > 110).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
                ct, _ = cv2.findContours(big, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); fill = np.zeros_like(big); cv2.drawContours(fill, ct, -1, 1, -1)      # no holes inside the person
                a = np.where(cv2.erode(fill, np.ones((9, 9), np.uint8)) > 0, 255, a); a = cv2.resize(a.astype(np.float32), (1080, 1920), interpolation=cv2.INTER_CUBIC)
                a = np.clip((cv2.GaussianBlur(a, (0, 0), 1.4) - 95) / 90, 0, 1)[y0:y1] * ramp
                P.stdin.write(np.dstack([f[y0:y1], (a * 255).astype(np.uint8)]).tobytes())
        P.stdin.close(); P.wait(); head = [y0, H]
    else: head = None
    for p in plan: p.pop("tops", None)
    save("cut/plan.json", {"speed": SPD, "n": t0, "head": head, "shots": plan}, indent=0)
    # type: every word on its own until you group them
    T = load("type.json", {})
    for P in plan:
        if P["id"] in T and sum(said(g) for g in T[P["id"]]) == len(P["words"]): continue
        if P["id"] in T: print(f"type.json '{P['id']}' no longer fits its words: written again")
        T[P["id"]] = [{"one": w[0]} for w in P["words"]]
    write_type({P["id"]: T[P["id"]] for P in plan})
    print(f"\n{t0 * F:.2f} s. Source width used: {cws} px (1080 or more is sharp)\nword times inside each shot:")
    for P in plan: print(f"{P['id']:9}", " ".join(f"{w}@{x:.2f}" for w, x, y in P["words"]))


def write_type(T):
    open("type.json", "w").write("{\n" + ",\n".join(f' {json.dumps(k)}: [\n' + ",\n".join("  " + json.dumps(g, ensure_ascii=False) for g in v) + "\n ]" for k, v in T.items()) + "\n}\n")


# ---------- type ----------
def rows(g): return [r if isinstance(r, list) else [r] for r in g["stack"]]
def said(g):
    """How many spoken words a group covers."""
    if "n" in g: return g["n"]
    if "skip" in g: return g["skip"]
    return sum(len(x.split()) for r in rows(g) for x in r) if "stack" in g else len((g.get("one") or g.get("hero")).split())


_f = {}
def width(t, s):
    from PIL import ImageFont
    if not _f: _f[0] = ImageFont.truetype(FONT, 200); _f[0].set_variation_by_axes([32, 700])
    return (_f[0].getlength(t) / 200 - .004 * len(t) + .035 * t.count("l")) * s


def layout(c, plan):
    """Every group with its place, size and times (seconds in the film)."""
    T = load("type.json"); out_ = []; cams = []; S = shots(c)
    for s, P in zip(S, plan):
        t0 = P["f0"] * F; end = t0 + P["n"] * F; W = P["words"]; talk = not s.get("over"); G = T[P["id"]]
        if sum(said(g) for g in G) != len(W): die(f"type.json '{P['id']}' covers {sum(said(g) for g in G)} words, the shot has {len(W)}: {[w[0] for w in W]}")
        # camera
        kind = s.get("cam", "drift"); a, b, d = CAM[kind]; hero = next((i for i, g in enumerate(G) if "hero" in g), None)
        if kind == "punch": st = s.get("cam_at", max(0, W[sum(said(g) for g in G[:hero])][1] - .5) if hero is not None else .3)
        elif kind == "push": st = s.get("cam_at", min(.8, P["n"] * F * .25))
        else: st = 0
        if kind == "drift": d = P["n"] * F; b = 1 + .0101 * d
        b = s.get("cam_to", b); d = s.get("cam_len", d); a = s.get("cam_from", a); cam = {"k": kind, "a": round(t0, 4), "s": round(t0 + st, 4), "d": round(d, 4), "from": a, "to": b, "creep": .007 if kind == "punch" else 0}; cams.append(cam)
        big = max(a if kind != "pull" else 1.03, b); room = 880 / big                         # what fits the safe width once the camera is in
        i = 0; made = []
        for g in G:
            n = said(g)
            if "skip" in g: i += n; made.append(None); continue
            at = lambda j: t0 + W[j][1]; lead = 2 * F if "stack" in g else F; a0 = max(t0, at(i) - lead)
            if a0 - t0 < .2 and i == 0: a0 = t0
            kind_ = "stack" if "stack" in g else "hero" if "hero" in g else "one"; lay = g.get("lay", "centre"); it = []; lines = []
            if kind_ == "stack":
                R = rows(g); sz = g.get("size", 120); gap = .24
                wd = lambda z: max(sum(width(x, z) for x in r) + gap * z * (len(r) - 1) for r in R)
                off = g.get("x") or ([0] * len(R) if lay == "centre" else [[0, -205, -90, 71, -40, 60][k % 6] for k in range(len(R))])
                while sz > 60 and (wd(sz) > room or any(abs(o) + (sum(width(x, sz) for x in r) + gap * sz * (len(r) - 1)) / 2 > room / 2 for o, r in zip(off, R))): sz -= 2
                ld = g.get("lead", max(.76 if g.get('ink') == 'diff' else 0, (.52 if len(R) == 2 else .6) if lay == "centre" else .7)) * sz; y = g.get("y", s.get("y"))
                last = (P["cap"] + .07 * sz) if talk and y is None else (y or 960) + ld * (len(R) - 1) / 2 + .27 * sz
                j = i
                for k, r in enumerate(R):
                    tot = sum(width(x, sz) for x in r) + gap * sz * (len(r) - 1); x0 = 540 + off[k] - tot / 2; by = last - ld * (len(R) - 1 - k)
                    for x in r:
                        ww = width(x, sz); it.append([x, x0 + ww / 2, by, sz, ww]); x0 += ww + gap * sz
                        lines.append(max(a0, at(min(j, len(W) - 1)) - lead)); j += len(x.split())
            else:
                x = g[kind_]; sz = g.get("size", 155 if kind_ == "hero" else 100)
                while sz > 60 and width(x, sz) > room: sz -= 1
                y = g.get("y", s.get("y")); by = (P["cap"] - 14 + (.12 * sz if kind_ == "hero" else 0)) if talk and y is None else (y or 960) + .37 * sz
                it.append([x, 540 + g.get("x", 0), by, sz, width(x, sz)])
            diff = g.get("ink") == "diff"
            made.append({"kind": kind_, "id": P["id"], "a": a0, "b": end, "lines": [round(v, 4) for v in lines], "dist": round((280 if g.get("from", "below") == "below" else -150) * sz / 120), "strobe": g.get("out") == "strobe",
                         "soft": talk and kind_ == "one", "diff": diff, "talk": talk, "it": it, "box": [min(q[1] - q[4] / 2 for q in it), min(q[2] - .74 * q[3] for q in it), max(q[1] + q[4] / 2 for q in it), max(q[2] + .04 * q[3] for q in it)]})
            i += n
        for q, nxt in zip(made, made[1:] + [None]):
            if q and nxt: q["b"] = nxt["a"]
        made = [q for q in made if q]
        for q in made:
            if q["strobe"] and q["b"] - max([q["a"], *q["lines"]]) < .7: print(f"note: '{q['it'][-1][0]}' in {P['id']} is on for {q['b'] - max([q['a'], *q['lines']]):.2f} s after its last word, too short for a strobe to read (0.7 s or more)")
        out_ += made
    return out_, cams


def scale(cams, t):
    """The same camera as tight.js."""
    C = {"pull": (.113, .508, 0, 1), "punch": (.317, .038, 0, 1), "push": (.331, .06, .086, 1)}; c = [q for q in cams if t >= q["a"] - 1e-4][-1]; x = min(1, max(0, (t - c["s"]) / c["d"]))
    if c["k"] in C and 0 < x < 1:
        x1, y1, x2, y2 = C[c["k"]]; lo, hi = 0, 1
        for _ in range(32):
            u = (lo + hi) / 2; lo, hi = (u, hi) if 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u * u * x2 + u ** 3 < x else (lo, u)
        x = 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u * u * y2 + u ** 3
    return (c["from"] + (c["to"] - c["from"]) * x) * (1 + c["creep"] * (min(t, c["s"]) - c["a"]))


def build():
    c = cfg(); P = load("cut/plan.json") or die("run `tight cut` first"); G, cams = layout(c, P["shots"]); N = P["n"]; END = round(N * F, 5); S = shots(c); d = "out"
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d + "/renders"); run("cp", "-Rc", "assets", d + "/assets")
    for f in ("hyperframes.json", "meta.json"): shutil.copy(f, d)
    rd = lambda p: open(p, encoding="utf-8").read(); esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;")
    H = ""
    for i, g in enumerate(G):
        cl = " ".join(["type", g["kind"]] + (["soft"] if g["soft"] else []) + (["diff"] if g["diff"] else []))
        H += f'<div class="{cl}" id="g{i}" data-layout-allow-overlap data-layout-allow-occlusion>' + "".join(
            f'<div class="w" id="g{i}w{j}" data-t="{esc(t).replace(chr(34), "&quot;")}" data-layout-allow-overlap data-layout-allow-occlusion style="left:{x - 1000:.1f}px;width:2000px;text-align:center;top:{y - .8638 * z:.1f}px;font-size:{z}px"><span class="l" data-layout-allow-overlap data-layout-allow-occlusion>{esc(t)}</span></div>' for j, (t, x, y, z, w) in enumerate(g["it"])) + "</div>\n"
    # a soft shade behind the words only, never on the face
    sh, SH = "", []
    for s, p in zip(S, P["shots"]):
        if s.get("over") or not s.get("shade", c["shade"]): continue
        i = "sh" + p["id"]; k = s.get("shade", c["shade"]); y = p["cap"]
        sh += f'<div class="shade" id="{i}" style="height:{y + 60}px;background:linear-gradient(rgba(0,0,0,{k}) 0%,rgba(0,0,0,{k}) {max(0, (y - 90) / (y + 60) * 100):.0f}%,rgba(0,0,0,0) 100%)"></div>'; SH.append([f"#{i}", p["f0"] * F, (p["f0"] + p["n"]) * F])
    J = []
    for s, p in list(zip(S, P["shots"]))[1:]:
        if s.get("join", c["join"]) == "soft": J.append([round(p["f0"] * F, 4), .2, .42, 18])
    head = P["head"]; hv = f'<div id="head" class="foot" style="top:{head[0]}px;height:{head[1]}px"><video id="hv" class="clip" src="assets/v/head.webm" muted playsinline data-start="0" data-duration="{END}" data-track-index="2" style="height:{head[1]}px"></video></div>' if head else ""
    au = ""
    m = c.get("music")
    if m:                                    # off by default: a dry voice and nothing else
        ff("-ss", m.get("from", 0), "-i", os.path.expanduser(m["file"]), "-t", END, "-af", f"afade=t=out:st={END - .8:.2f}:d=0.8", d + "/bed.wav"); ff("-i", d + "/bed.wav", "-af", f"volume={m.get('lufs', -34) - lufs(d + '/bed.wav')[0]:.2f}dB", d + "/assets/audio/bed.wav"); os.remove(d + "/bed.wav")
        au = f'<audio id="bed" src="assets/audio/bed.wav" data-start="0" data-duration="{END}" data-volume="1" data-track-index="11"></audio>'
    # diff words must blend with the footage and sit under nothing, so they come after the head
    keep = [k for k in ("kind", "a", "b", "lines", "dist", "strobe")]
    # the letters fall from white to a soft grey at the baseline, one fall per line so words side by side match; "sheen" is how far (0 = flat white)
    def fall(v):
        q = (255 * (1 - v), 255 * (1 - .985 * v), 255 * (1 - .95 * v)); at_ = lambda k: "rgb(%d,%d,%d)" % tuple(round(255 - (255 - x) * k) for x in q)
        return "linear-gradient(180deg,#fff .34em," + ",".join(f"{at_(k)} {y}em" for k, y in ((.1, .46), (.36, .6), (.72, .74), (1, .87))) + ")"
    v = min(1, max(0, float(c["sheen"]))); sheen = "#root{--sheen:%s}.diff{--sheen:%s}" % (fall(v), fall(.6 * v))     # dark words on a pale surface lose contrast faster
    html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1080, height=1920"><title>{esc(c["title"])}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{rd(SK + "/engine/tight.css")}{sheen}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{END}" data-width="1080" data-height="1920">
<div id="cam" data-layout-allow-overflow><div id="plate" class="foot"><video id="me" class="clip" src="assets/v/me.mp4" muted playsinline data-start="0" data-duration="{END}" data-track-index="1"></video></div>
{sh}
{H}{hv}</div>
<audio id="vo" src="assets/audio/voice.wav" data-start="0" data-duration="{END}" data-volume="1" data-track-index="10"></audio>{au}
</div><script>
const END={END},G={json.dumps([{k: g[k] for k in keep} for g in G])},CAMS={json.dumps(cams)},JOINS={json.dumps(J)},SHADE={json.dumps(SH)};
{rd(SK + "/engine/tight.js")}</script></body></html>'''
    open(d + "/index.html", "w", encoding="utf-8").write(html); save("cut/layout.json", {"groups": G, "cams": cams}); print(f"built {END:.2f} s, {len(G)} groups, {len(J)} buffered cuts")


# ---------- look ----------
def label(im, t):
    import cv2
    cv2.putText(im, t, (8, 30), 0, .9, (0, 0, 0), 5); cv2.putText(im, t, (8, 30), 0, .9, (80, 200, 255), 2); return im


def check():
    import cv2, numpy as np
    L = load("cut/layout.json") or die("run `tight build` first"); r = sp.run(hf() + ["check", "--json"], cwd="out", capture_output=True, text=True).stdout; d = json.loads(r[r.index("{"):]); errs = []
    def walk(o):
        if isinstance(o, dict):
            if o.get("severity") == "error": errs.append(str(o)[:400])
            for q in o.values(): walk(q)
        elif isinstance(o, list): [walk(q) for q in o]
    walk(d); print("renderer check:", "ok" if d.get("ok") else "NOT OK", *errs, sep="\n  " if errs else " "); bad = not d.get("ok")
    # words against faces and the phone's safe box, as the camera shows them
    G = L["groups"]; T = [max([g["a"], *g["lines"]]) + .75 * (g["b"] - max([g["a"], *g["lines"]])) for g in G]
    with ThreadPoolExecutor(4) as ex: im = list(ex.map(lambda t: still("assets/v/me.mp4", t, 540), T))
    for g, t, f in zip(G, T, faces(im)):
        s = scale(L["cams"], t); q = lambda x, y: (540 + (x - 540) * s, 960 + (y - 960) * s); x0, y0 = q(*g["box"][:2]); x1, y1 = q(*g["box"][2:]); nm = " / ".join(i[0] for i in g["it"])
        if x0 < 99 or x1 > 981 or y0 < 269 or y1 > 1591: print(f"  outside the safe box at {t:.2f}s: '{nm}' x {x0:.0f}-{x1:.0f}, y {y0:.0f}-{y1:.0f}"); bad = bad or t > .6
        if f:                                # brow-to-chin box
            a, b_, w, h = f[0] * 1080, f[1] * 1920, f[2] * 1080, f[3] * 1920; b = g["box"]
            if b[0] < a + w and b[2] > a and b[1] < b_ + h and b[3] > b_ - .1 * h: print(f"  OVER A FACE at {t:.2f}s: '{nm}'; move it with \"y\""); bad = True
    print("words:", "look at the notes above" if bad else f"{len(G)} groups clear of faces and inside the safe box")
    if bad: sys.exit(1)


def stills(times, tag):
    o = f"out/snap_{tag}"; shutil.rmtree(o, ignore_errors=True)
    r = sp.run(hf() + ["snapshot", "--at", ",".join(f"{t:.3f}" for t in times), "--no-end", "-o", f"snap_{tag}"], cwd="out", capture_output=True, text=True)
    fs = sorted(glob.glob(o + "/frame*.png"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", os.path.basename(p))])
    if len(fs) != len(times): die(f"{len(fs)} of {len(times)} stills came back: {(r.stderr or r.stdout)[-400:]}")
    return fs


def tile(files, o, cols, w):
    import cv2, numpy as np
    im = [cv2.imread(f) if isinstance(f, str) else f for f in files]; im = [cv2.resize(x, (w, round(x.shape[0] * w / x.shape[1])), interpolation=cv2.INTER_AREA) for x in im]
    while len(im) % cols: im.append(np.zeros_like(im[0]))
    cv2.imwrite(o, np.vstack([np.hstack(im[i:i + cols]) for i in range(0, len(im), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 88]); print("look at", os.path.abspath(o))


def sheet():
    import cv2
    L = load("cut/layout.json"); P = load("cut/plan.json"); G = L["groups"]; E = P["n"] * F
    A = [min(E - .02, max([g["a"], *g["lines"]]) + .7 * (g["b"] - max([g["a"], *g["lines"]]))) for g in G]
    st = [g for g in G if g["kind"] == "stack"]; B = [min(E - .02, g["a"] + k * F) for g in st for k in (1, 3, 5, 8, 12, 18, 26, 36)]
    C = [p["f0"] * F + k * F + .002 for p in P["shots"][1:] for k in (-6, -4, -2, -1, 0, 1, 3, 6)]
    Q = [("a", A), ("b", B), ("c", C)]; Q = [(n + str(i // 10), T[i:i + 10]) for n, T in Q for i in range(0, len(T), 10)]
    with ThreadPoolExecutor(3) as ex: R = dict(ex.map(lambda q: (q[0], [label(cv2.imread(f), f"{t:.2f}") for f, t in zip(stills(q[1], q[0]), q[1])]), Q))
    for n, o in (("a", "words"), ("b", "stacks"), ("c", "cuts")):
        k = sum((R[q] for q, _ in Q if q[0] == n), [])
        if k: tile(k, f"qa/sheet_{o}.jpg", 8, 240)


# ---------- render ----------
def render():
    os.makedirs("renders", exist_ok=True); r = sp.run(hf() + ["render", "-o", "renders/master.mp4", "-f", "240000/1001", "-q", "delivery", "--skill=hyperframes"], cwd="out", capture_output=True, text=True); m = "out/renders/master.mp4"
    if r.returncode or not os.path.exists(m): die("render failed: " + (r.stderr or r.stdout)[-900:])
    # 8 sub-frames a frame: the middle 4 averaged (180 degree shutter), one kept, a light grain on top; then levelled
    g = -14 - lufs(m)[0]
    ff("-i", m, "-filter_complex", f"[0:v]tmix=frames=4:weights='1 1 1 1',select='eq(mod(n\\,8)\\,5)',setpts=N/(30000/1001)/TB,noise=alls=3:allf=t+u,format=yuv420p[v];[0:a]volume={g:.2f}dB,alimiter=limit=0.86:level=false[a]",
       "-map", "[v]", "-map", "[a]", "-r", "30000/1001", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p", *CODE, "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "renders/final.mp4")
    os.remove(m); print("done: renders/final.mp4")


def norm(s):
    s = s.lower().replace("-", " "); n = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}
    return [n.get(w, w) for w in re.sub(r"[^a-z0-9' ]", "", s).split()]


def fixed(c, t):
    for k, v in c.get("fix", {}).items(): t = re.sub(rf"\b{re.escape(k)}\b", v, t)
    return t


def wrong_cuts(P):
    """Footage, head and words must change on the same frame. Compares the finished frames round each cut with the plate, below the words."""
    import cv2, numpy as np
    small = lambda p: [cv2.GaussianBlur(x[70:].astype(np.float32), (0, 0), 3) for x in frames(p, 72, 128)]
    A, B = small("renders/final.mp4"), small("assets/v/me.mp4"); R = []
    for p in P["shots"][1:]:
        c = p["f0"]
        for i in range(c - 4, c + 4):
            d = lambda q: np.abs((A[i] - A[i].mean()) - (B[q] - B[q].mean())).mean()
            if (d(c - 1 if i >= c else i) < d(i if i >= c else c)):
                if i >= c: R.append(f"frame {i} still shows the shot before the cut at {c}")
            elif i < c: R.append(f"frame {i} already shows the shot after the cut at {c}")
    return R


def verify():
    import cv2, difflib

    P = load("cut/plan.json"); c = cfg(); f = "renders/final.mp4"; I, pk = lufs(f)
    black = out("ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vf", "blackdetect=d=0.03:pix_th=0.06", "-an", "-f", "null", "-").stderr.count("black_start")
    m = recipe_whisper(8); got = norm(fixed(c, " ".join(s.text for s in m.transcribe(f, language=recipe_language(), initial_prompt=c.get("names_said") or None)[0]))); want = norm(" ".join(w[0] for p in P["shots"] for w in p["words"]))
    diff = [f"'{' '.join(want[a:b])}' heard as '{' '.join(got[x:y])}'" for t, a, b, x, y in difflib.SequenceMatcher(None, want, got, autojunk=False).get_opcodes() if t != "equal"]
    fr = [cv2.resize(cv2.cvtColor(x, cv2.COLOR_RGB2BGR), (216, 384), interpolation=cv2.INTER_AREA) for x in frames(f, 432, 768)]; n = len(fr)
    print(f"{n * F:.2f} s, {n} frames (want {P['n']}), {I} LUFS, peak {pk} dBFS, black frames {black}"); [print("   word check:", d) for d in diff]
    if not diff: print("   every word heard, first to last")
    late = wrong_cuts(P); [print("   cut check:", x) for x in late]
    k = max(1, n // 40); tile([label(fr[i].copy(), str(i)) for i in range(0, n, k)], "qa/final_film.jpg", 10, 190)
    if len(P["shots"]) > 1: tile([label(fr[p["f0"] + i].copy(), str(p["f0"] + i)) for p in P["shots"][1:] for i in range(-6, 8)], "qa/final_cuts.jpg", 14, 135)
    if n != P["n"] or black or diff or late or not -14.6 < I < -13.4 or pk > -1: print("NOT CLEAN: see above"); sys.exit(1)
    print("clean")


def go():
    for f in (cut, build, check, sheet, render, verify): print(f"\n== {f.__name__}"); f()


def deliver(folder):
    c = cfg(); os.makedirs(folder, exist_ok=True); n = c.get("name", c["title"])
    for o, a in ((f"{folder}/{n}.mp4", None), (f"{folder}/{n} (phone preview).mp4", 1)):
        if os.path.exists(o): print("already there, not replaced:", o); continue
        if a: ff("-i", "renders/final.mp4", "-vf", "scale=720:1280", "-c:v", "libx264", "-crf", "22", "-preset", "fast", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", o)
        else: shutil.copyfile("renders/final.mp4", o)
        print(o)


def main_():
    sys.stdout.reconfigure(line_buffering=True); a = sys.argv[1:]
    if len(a) < 2 or a[0] == "help": print(__doc__); return
    cmd, project, rest = a[0], os.path.abspath(place(a[1])), a[2:]
    # heavy steps queue behind any other render on this Mac
    if cmd in ("listen", "cut", "render", "verify", "go") and os.name == "nt" and not os.environ.get("REELS_LOCK_HELD"):
        sys.exit(sp.call([sys.executable, os.environ["REELS_RUNNER"], "_lock", sys.executable, __file__, *a]))
    if cmd in ("listen", "cut", "render", "verify", "go") and not os.environ.get("TIGHT_LOCKED") and shutil.which("lockf"):
        os.environ["TIGHT_LOCKED"] = "1"; os.execvp("lockf", ["lockf", "-k", LOCK, sys.executable, os.path.realpath(__file__), *a])
    if cmd == "new": return new(project, rest)
    os.chdir(project); os.makedirs("qa", exist_ok=True)
    if cmd == "snap": T = [float(x) for x in rest[0].split(",")]; return tile(stills(T, "one"), "qa/snap.jpg", min(len(T), 6), 420)
    if cmd == "deliver": return deliver(os.path.abspath(os.path.expanduser(rest[0] if rest else "final")))
    f = {"listen": listen, "broll": broll, "cut": cut, "build": build, "check": check, "sheet": sheet, "render": render, "verify": verify, "go": go}.get(cmd); f() if f else print(__doc__)


main_()
