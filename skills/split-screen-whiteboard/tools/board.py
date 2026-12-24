#!/usr/bin/env python3
"""Split-screen whiteboard reel: every step, one command each.

  board new <project> CLIP [CLIP ...]   make a project from raw footage (the clips are only read); a bare name goes in ~/reels
  board listen <project>                clean the voice, transcribe with word times -> transcript.txt
  board cut <project>                   cut, frame, grade, tighten and speed up the takes in reel.json
  board build <project> [V ...]         write out/<V>/index.html
  board check <project> [V ...]         renderer check, errors only
  board snap <project> V t1,t2,... [--top]   stills -> qa/snap_<V>.jpg (--top: only the board, larger)
  board sheet <project> [V ...]         the whole reel in stills, plus every burn and the loop, before rendering
  board render <project> [V ...]        240 fps, real motion blur, 29.97 fps, -14 LUFS -> renders/<V>.mp4
  board verify <project> [V ...]        words, length, loudness, black frames, strips of the burns and the loop
  board deliver <project> [folder]      finals and phone previews -> that folder (default: final/ in the project)
"""
import os
os.environ.update(GLOG_minloglevel="3", TF_CPP_MIN_LOG_LEVEL="3")
import json, re, shutil, subprocess as sp, sys, glob
from concurrent.futures import ThreadPoolExecutor

SK = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
F = 1001 / 30000                      # one finished frame
PW, PH = 1388, 1922                   # the speaker's plate on the page: wider than the phone, so the split view can pull back
HFV = "0.10.41"
DF = os.environ.get("REELS_DEEPFILTER") or os.path.expanduser("~/.cache/deepfilternet-venv/bin/deepFilter")
CODE = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
LIFT = "curves=all='0/0 0.12/0.16 0.35/0.51 0.6/0.79 1/1',eq=saturation=0.9"      # lifts a dim indoor clip; the colour stays natural
VOICE = ("highpass=f=80:p=2,equalizer=f=220:t=q:w=1:g=-1.5,equalizer=f=3800:t=q:w=0.9:g=2,deesser=i=0.25,"
         "acompressor=threshold=-26dB:ratio=2.6:attack=8:release=140:makeup=2")
FACE = 923                            # face centre, px from the top of the plate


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
def ff(*a):
    r = sp.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], stderr=sp.PIPE, text=True)
    m = "\n".join(l for l in r.stderr.splitlines() if "Drop frame is only allowed" not in l)     # harmless: the takes run at 1.08x frame rate
    if m: print(m, file=sys.stderr)
    if r.returncode: die("ffmpeg failed: " + " ".join(map(str, a))[:300])
def out(*a): return sp.run([str(x) for x in a], capture_output=True, text=True)
def die(m): sys.exit("STOP: " + m)
def load(p, d=None): return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
def save(p, o, **k): json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, **k)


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
    c = load("reel.json") or die("no reel.json here; run `board new` first")
    c.setdefault("speed", 1.08); c["clips"] = {n: os.path.expanduser(p) for n, p in c["clips"].items()}
    return c


def order(c):  # versions -> full list of takes
    return {v: list(h) + list(c["body"]) for v, h in c["versions"].items()}


def pick(c, args):
    vs = [a for a in args if a in c["versions"]] or list(c["versions"])
    return vs


# ---------- new ----------
def new(project, clips):
    if not clips: die("give at least one clip")
    if os.path.exists(os.path.join(project, "reel.json")): die("that project already exists")
    for c in clips:
        if not os.path.exists(c): die("not found: " + c)
    os.makedirs(project, exist_ok=True); os.chdir(project)
    for d in ("cut/seg", "qa", "renders", "assets/v", "assets/audio", "assets/img"): os.makedirs(d, exist_ok=True)
    for d in ("fonts", "burns", "logos"): shutil.copytree(f"{SK}/assets/{d}", f"assets/{d}", dirs_exist_ok=True)
    for f in glob.glob(f"{SK}/assets/sfx/*.wav"): shutil.copy(f, "assets/audio/")
    for f in ("scenes.py", "scenes.js", "sfx.json"): shutil.copy(f"{SK}/starter/{f}", f)
    slug = os.path.basename(os.path.abspath("."))
    save("meta.json", {"id": slug, "name": slug})
    save("hyperframes.json", {"paths": {"assets": "assets"}, "media": {"autoProxy": True}, "authoringSkill": "hyperframes"})
    names = {}
    for c in clips: names[os.path.splitext(os.path.basename(c))[0]] = os.path.abspath(c)
    save("reel.json", {"title": slug, "clips": names, "takes": {}, "body": [], "versions": {"A": []}, "names": {"A": "1 - " + slug}, "names_said": "", "speed": 1.08}, indent=1)
    print("made", os.getcwd(), "\nnext: board listen, then write takes, body and versions into reel.json")


# ---------- listen ----------
def listen():
    import numpy as np

    c = cfg()

    def clean(n):
        o = f"cut/{n}.wav"
        if os.path.exists(o): return
        raw = f"cut/{n}_raw.wav"; ff("-i", c["clips"][n], "-vn", "-ar", "48000", "-c:a", "pcm_s16le", raw)
        probe = out("ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels", "-of", "json", raw)
        x = samples(raw, 16000, int(json.loads(probe.stdout)["streams"][0]["channels"]))
        if x.ndim == 1: x = x[:, None]
        lv = [20 * np.log10(np.sqrt((x[:, i] ** 2).mean()) + 1e-9) for i in range(x.shape[1])]
        k = int(np.argmax(lv)); print(n, "channel levels", [round(float(l), 1) for l in lv], "-> using channel", k + 1)
        one = f"cut/{n}_one.wav"; ff("-i", raw, "-af", f"pan=mono|c0=c{k}", "-ar", "48000", "-c:a", "pcm_s16le", one)
        if os.path.exists(DF):
            os.makedirs(f"cut/df_{n}", exist_ok=True); run(DF, one, "--atten-lim", "14", "-o", f"cut/df_{n}", capture_output=True)
            shutil.move(glob.glob(f"cut/df_{n}/*.wav")[0], o); shutil.rmtree(f"cut/df_{n}")
        elif os.name == "nt":
            from reels_runtime import native_command
            print("  cleaning the voice with RNNoise")
            sp.run([*native_command("isolate"), one, o, "70"], check=True)
        else: shutil.move(one, o); print("  no DeepFilterNet here: room noise left in")
        for f in (raw, one):
            if os.path.exists(f): os.remove(f)
    with ThreadPoolExecutor(2) as ex: list(ex.map(clean, c["clips"]))
    todo = [n for n in c["clips"] if not os.path.exists(f"cut/{n}.words.json")]
    m = recipe_whisper(8) if todo else None
    for n in todo:
        seg, _ = m.transcribe(f"cut/{n}.wav", language=recipe_language(), word_timestamps=True, condition_on_previous_text=False, initial_prompt=c.get("names_said") or None)
        W = []
        for w in (w for s in seg for w in s.words):      # "130" + ",000" and "end" + "-to" are one word
            if W and re.match(r"[,.\-%'’]", w.word.strip()): W[-1][0] += w.word.strip(); W[-1][2] = round(w.end, 2)
            else: W.append([w.word.strip(), round(w.start, 2), round(w.end, 2)])
        save(f"cut/{n}.words.json", W)
    with open("transcript.txt", "w") as f:
        for n in c["clips"]:
            line = []
            for w in load(f"cut/{n}.words.json") + [["", 1e9, 1e9]]:
                if line and w[1] - line[-1][2] > .5:
                    f.write(f"{n}  {line[0][1]:8.2f} - {line[-1][2]:8.2f}   {' '.join(q[0] for q in line)}\n"); line = []
                line.append(w)
    print(open("transcript.txt").read())


# ---------- cut ----------
def faces(c, need):
    """Face centre in source pixels for every take: median of four looks."""
    import cv2, numpy as np, mediapipe as mp
    sys.stderr.flush(); err = os.dup(2); os.dup2(os.open(os.devnull, os.O_WRONLY), 2)      # MediaPipe talks a lot
    det = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=.4)
    size = {}
    for n, p in c["clips"].items():
        r = json.loads(out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", p).stdout)["streams"][0]
        rot = [abs(int(s.get("rotation", 0))) for s in r.get("side_data_list", [])]; w, h = r["width"], r["height"]
        size[n] = (h, w) if rot and rot[0] in (90, 270) else (w, h)
    def grab(q):
        n, t = q; w, h = size[n]; W = 960; H = round(h * W / w / 2) * 2
        raw = sp.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", c["clips"][n], "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(H, W, 3) if len(raw) == W * H * 3 else None
    ks = list(need); qs = [(c["takes"][k][0], c["takes"][k][1] + (c["takes"][k][2] - c["takes"][k][1]) * u) for k in ks for u in (.12, .35, .6, .85)]
    with ThreadPoolExecutor(5) as ex: im = list(ex.map(grab, qs))
    got = {}
    for i, k in enumerate(ks):
        w, h = size[c["takes"][k][0]]; pts = []
        for f in im[i * 4:i * 4 + 4]:
            r = det.process(f).detections if f is not None else None
            if r:
                b = max(r, key=lambda d: d.location_data.relative_bounding_box.width).location_data.relative_bounding_box
                pts.append(((b.xmin + b.width / 2) * w, (b.ymin + b.height / 2) * h))
        got[k] = [float(np.median([p[0] for p in pts])), float(np.median([p[1] for p in pts]))] if pts else None
    os.dup2(err, 2); return got, size


def cut():
    import numpy as np
    c = cfg(); T = c["takes"]; V = order(c); SPD = c["speed"]
    need = list(dict.fromkeys(k for L in V.values() for k in L))
    if not need: die("reel.json has no takes yet")
    for k in need:
        if k not in T: die(f"take '{k}' is used but not in takes")
    words = {n: load(f"cut/{n}.words.json") or die("run `board listen` first") for n in c["clips"]}
    # voice: one chain for all clips, every clip matched to the one most takes come from
    used = [T[k][0] for k in need]; main = max(set(used), key=used.count); base = None; wav = {}
    for n in [main] + [x for x in c["clips"] if x != main and x in used]:
        a, b = min(T[k][1] for k in need if T[k][0] == n), max(T[k][2] for k in need if T[k][0] == n)
        l = lufs(f"cut/{n}.wav", a, b)[0]; base = l if base is None else base; wav[n] = f"cut/{n}_fx.wav"
        ff("-i", f"cut/{n}.wav", "-af", f"volume={base - l:.2f}dB,{VOICE}", "-ar", "48000", "-c:a", "pcm_s24le", wav[n])
    X = {n: samples(p) for n, p in wav.items()}
    fr = {k: (round(T[k][1] / F), round(T[k][2] / F)) for k in need}; keep = {}; ws = {}
    print("take      first cut  kept   notes")
    for k in need:
        n = T[k][0]; a, b = fr[k]; L = (b - a) * F; i0 = int(a * F * 16000); m = int(L * 100); note = []
        db = np.array([20 * np.log10(np.sqrt((X[n][i0 + i * 160:i0 + (i + 1) * 160] ** 2).mean() + 1e-12)) for i in range(m)])
        pk = np.percentile(db, 95); quiet = db < max(np.percentile(db, 5) + 5, pk - 23); soft = db < pk - 14
        h = 0
        while h < m:                       # first real sound: a click shorter than 80 ms with silence after it does not count
            if quiet[h]: h += 1; continue
            e = h
            while e < m and not quiet[e]: e += 1
            if e - h < 8 and quiet[e:e + 20].all() and e + 20 < m: h = e; continue
            break
        t = m
        while t > h and soft[t - 1]: t -= 1
        h = c.get("head", {}).get(k, h / 100); last = k == V[next(v for v in V if k in V[v])][-1]
        keep[k] = (max(0, int((h - .03) / F)), min(b - a, int(-(-(t / 100 + (.11 if last else .07)) // F))))
        i = h * 100
        i = int(i); j = i
        while i < t:                       # pauses left inside the take: keep them or split it
            j = i
            while j < t and quiet[j]: j += 1
            if j - i >= 25: note.append(f"pause {i / 100:.2f}-{j / 100:.2f}s inside, split the take to lose it")
            i = max(j, i + 1)
        ws[k] = [[w, s - a * F, e - a * F] for w, s, e in words[n] if a * F < (s + e) / 2 < b * F]
        for w, s, e in words[n]:
            if s < a * F - .15 < e - .12: note.append(f"may start inside the word '{w}'")
            if s < b * F - .05 and e > b * F + .15: note.append(f"may end inside the word '{w}'")
        print(f"{k:9} {L:6.2f}   {(keep[k][1] - keep[k][0]) * F:5.2f}   {'; '.join(note)}")
    # picture: crop to the face, the same plate everywhere
    ov = c.get("crop_x", {}); fc, size = faces(c, need); clipx = {}
    for n in set(used):
        xs = [fc[k][0] for k in need if T[k][0] == n and fc[k]]; clipx[n] = float(np.median(xs)) if xs else size[n][0] / 2
    cyp = []; crop = {}
    for k in need:
        n = T[k][0]; w, h = size[n]; cw = min(w, h * PW / PH); ch = cw * PH / PW; cw, ch = int(cw // 2 * 2), int(ch // 2 * 2)
        cx = ov.get(k, ov.get(n, (fc[k] or [clipx[n]])[0])); cy = (fc[k] or [0, h * FACE / PH])[1]
        x = int(max(0, min(w - cw, cx - cw / 2)) // 2 * 2); y = int(max(0, min(h - ch, cy - FACE / PH * ch)) // 2 * 2)
        crop[k] = (cw, ch, x, y); cyp.append((cy - y) * PH / ch)
        if not fc[k] and k not in ov: print(f"{k}: no face found, framed like the rest of {n}; check it or set crop_x")
    down = c.get("down") or {"y": max(270, round(560 + .8 * (FACE - float(np.median(cyp))))), "scale": .8}
    def enc(k):
        a, b = fr[k]; p, q = keep[k]; cw, ch, x, y = crop[k]
        ff("-ss", f"{max(0, (a + p) * F - .004):.5f}", "-i", c["clips"][T[k][0]], "-frames:v", q - p, "-an", "-vf",
           f"crop={cw}:{ch}:{x}:{y},scale=1560:2160,{c.get('grade', LIFT)},setpts=N/({30000 * SPD}/1001)/TB,format=yuv420p", "-r", f"{round(30000 * SPD)}/1001",
           "-c:v", "libx264", "-preset", "fast", "-crf", "13", "-g", "12", "-bf", "0", "-threads", "4", "-video_track_timescale", "32400", *CODE, f"cut/seg/{k}.mp4")
    with ThreadPoolExecutor(4) as ex: list(ex.map(enc, need))
    plan = {"speed": SPD, "down": down, "v": {}}; clips = list(wav)
    for v, L in V.items():
        open(f"cut/{v}.txt", "w").write("".join(f"file 'seg/{k}.mp4'\n" for k in L))
        ff("-f", "concat", "-safe", "0", "-i", f"cut/{v}.txt", "-c", "copy", f"assets/v/me{v}.mp4")
        g = ""; t = 0; S = {}; H = {}; W = []
        for i, k in enumerate(L):
            a = fr[k][0]; p, q = keep[k]; d = (q - p) * F
            g += f"[{clips.index(T[k][0])}:a]atrim={(a + p) * F:.5f}:{(a + q) * F:.5f},asetpts=PTS-STARTPTS,afade=t=in:d=0.010,afade=t=out:st={d - .025:.4f}:d=0.025[s{i}];"
            S[k] = [round(t / SPD, 4), round((t + d) / SPD, 4)]; H[k] = round(p * F, 4)
            for w, x, y in ws[k]: W.append([w, round((t + min(d - .05, max(0, x - p * F))) / SPD, 3), round((t + min(d, max(.05, y - p * F))) / SPD, 3), k])
            t += d
        g += "".join(f"[s{i}]" for i in range(len(L))) + f"concat=n={len(L)}:v=0:a=1,atempo={SPD}[o]"
        ff(*sum((["-i", wav[n]] for n in clips), []), "-filter_complex", g, "-map", "[o]", "-ac", "1", f"cut/{v}_voice.wav")
        ff("-i", f"cut/{v}_voice.wav", "-af", f"volume={-14.6 - lufs(f'cut/{v}_voice.wav')[0]:.2f}dB,alimiter=limit=0.8:attack=3:release=60:level=false", "-ar", "48000", "-c:a", "pcm_s16le", f"assets/audio/voice{v}.wav")
        plan["v"][v] = {"dur": round(int(t / SPD / F) * F, 4), "seg": S, "head": H, "words": W}
        print(f"version {v}: {plan['v'][v]['dur']:.2f} s")
    save("cut/plan.json", plan)
    # captions: any take without groups gets two or three words at a time; edit them by hand after
    C = load("captions.json", {})
    for k in need:
        if k in C and sum(x[1] for x in C[k]) == len(ws[k]): continue
        if k in C: print(f"captions for '{k}' no longer fit its words: written again")
        G = []; cur = []
        for w in ws[k]:
            cur.append(w[0])
            if len(cur) == 3 or re.search(r"[.,?!]$", w[0]) or len(" ".join(cur)) > 14: G.append([" ".join(cur), len(cur)]); cur = []
        if cur: G.append([" ".join(cur), len(cur)])
        C[k] = G
    open("captions.json", "w").write("{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(C[k], ensure_ascii=False)}" for k in C) + "\n}\n")
    print("\nseconds to write in scenes.js, at(\"take\", seconds):")
    for k in need: print(f"{k:9}", " ".join(f"{w}@{max(0, s):.2f}" for w, s, e in ws[k]))
    print("\nspeaker in the split view:", down)


# ---------- build ----------
def bed(c, end, o):
    """Music whose last second runs into its first: a whole number of bars, the tail crossfaded into the second before bar one."""
    import numpy as np
    m = c.get("music", {"file": f"{SK}/assets/music/bed-upbeat.wav", "bar": 2.5, "from": 2.5, "lufs": -32})
    if not m: return False
    R = 48000; x = samples(m["file"].replace("SKILL", SK), R, 2); B = m["bar"]; a = m["from"]; n = max(1, round(end / B)); f = int(.97 * R); s = lambda t: int(t * R)
    have = int((len(x) / R - a) / B) // 4 * 4; y = np.zeros((s(n * B) + 1, 2), np.float32); xf = int(.03 * R)
    for i in range(0, n, have):            # longer than the track: repeat it on a bar line
        q = x[max(0, s(a) - xf):s(a + have * B)].copy(); r = np.linspace(0, 1, xf)[:, None]; q[:xf] *= np.sqrt(r) if i else 0; at = s(i * B) - xf
        if i: y[at:at + xf] *= np.sqrt(1 - r)
        q = q[max(0, -at):]; at = max(0, at); e = min(len(y), at + len(q)); y[at:e] += q[:e - at]
    u = np.linspace(0, np.pi / 2, f)[:, None]; L = s(n * B); y = y[:L]; y[L - f:] = y[L - f:] * np.cos(u) + x[s(a) - f:s(a)] * np.sin(u)
    tmp = o + ".f32"; y.astype(np.float32).tofile(tmp)
    ff("-f", "f32le", "-ar", R, "-ac", "2", "-i", tmp, "-af", f"atempo={n * B / end:.5f}", "-t", end, o + ".wav"); g = m.get("lufs", -32) - lufs(o + ".wav")[0]
    ff("-i", o + ".wav", "-af", f"volume={g:.2f}dB", o); os.remove(tmp); os.remove(o + ".wav")
    return True


def build(vs):
    c = cfg(); P = load("cut/plan.json") or die("run `board cut` first"); SPD = P["speed"]; C = load("captions.json"); FXD = {"whoosh_soft": .9, "tick1": .18, "tick2": .19, "pop1": .26, "pop2": .2}
    sys.path[:0] = [os.getcwd(), f"{SK}/engine"]; sys.dont_write_bytecode = True
    import scenes
    rd = lambda p: open(p, encoding="utf-8").read()
    for v in vs:
        p = P["v"][v]; END = p["dur"]; S = p["seg"]; W = p["words"]; d = f"out/{v}"; N = round(END / F)
        at = lambda k, t=0: S[k][0] + (t if t <= 0 else max(0, t - p["head"][k])) / SPD
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d + "/renders"); run("cp", "-Rc", "assets", d + "/assets")
        for o in c["versions"]:
            if o != v:
                for f in (f"{d}/assets/v/me{o}.mp4", f"{d}/assets/audio/voice{o}.wav"):
                    if os.path.exists(f): os.remove(f)
        for f in ("hyperframes.json", "meta.json"): shutil.copy(f, d)
        # captions
        raw = []
        for k, (a, b) in S.items():
            w = [q for q in W if q[3] == k]; i = 0
            if sum(g[1] for g in C[k]) != len(w): die(f"captions.json '{k}' covers {sum(g[1] for g in C[k])} words, the take has {len(w)}: {[q[0] for q in w]}")
            for g in C[k]: raw.append([g[0], w[i][1] if i else a, b]); i += g[1]
        cap = "".join(f'<div class="cap" data-s="{x[1]:.3f}" data-e="{raw[j + 1][1] if j + 1 < len(raw) else x[2]:.3f}">{x[0]}</div>' for j, x in enumerate(raw) if x[0])
        # film burns: peak on the cut; one more is split over the loop
        peak = {"burn-44": (5, 17), "burn-40": (4, 18), "burn-02": (6, 13)}
        vid = lambda i, cls, clip, st, n, m, z: f'<div class="{cls}" id="{i}"><video id="{i}v" class="clip" src="assets/burns/{clip}.mp4" muted playsinline data-start="{st:.4f}" data-duration="{n * F:.4f}" data-media-start="{m * F + (.004 if m else 0):.4f}" data-track-index="{z}"></video></div>'
        body = c["body"]; turns = c.get("burns", [[body[0], "burn-44"], [body[-1], "burn-40"]] if len(body) > 1 else []); H = ""; snd = []
        for i, (k, clip) in enumerate(turns):
            if k not in S or S[k][0] < .5: continue
            pk, n = peak[clip]; f0 = round(S[k][0] / F) - pk; H += vid(f"bu{i}", "burn", clip, f0 * F, min(n, N - f0), 0, 3 + i % 2); snd.append(("whoosh_soft", S[k][0] - .34, .16))
        loop = c.get("loop", True)
        if loop:
            for i, st, n, m in (("lo", 0, 6, 7), ("lc", (N - 7) * F, 7, 0)):
                H += vid(i + "s", "burn", "burn-02", st, n, m, 5) + vid(i + "n", "burnn", "burn-02", st, n, m, 6)
            snd.append(("whoosh_soft", END - .42, .15))
        # sound
        snd += [(n, at(k, t), g) for k, t, n, g in load("sfx.json", []) if k in S]
        au = "\n".join(f'<audio id="fx{i}" src="assets/audio/{n}.wav" data-start="{t:.3f}" data-duration="{min(FXD.get(n, .5), END - t):.3f}" data-volume="{g}" data-track-index="{20 + i % 6}"></audio>' for i, (n, t, g) in enumerate(sorted(snd, key=lambda z: z[1])) if t >= 0)
        if loop: au += '\n<audio id="fxl" src="assets/audio/whoosh_soft.wav" data-start="0" data-duration="0.48" data-media-start="0.42" data-volume="0.15" data-track-index="26"></audio>'
        if bed(c, END, f"{d}/assets/audio/bed.wav"): au += f'\n<audio id="bed" src="assets/audio/bed.wav" data-start="0" data-duration="{END}" data-volume="1" data-track-index="11"></audio>'
        big = "".join('<div class="big" data-layout-allow-overlap>' + " ".join(f'<span id="{i}"{" class=hot" if hot else ""}>{t}</span>' for i, t, hot in L) + "</div>" for L in scenes.big(v))
        html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1080, height=1920"><title>{c["title"]} {v}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{rd(SK + "/engine/board.css")}{getattr(scenes, "CSS", "")}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{END}" data-width="1080" data-height="1920">
<div id="cam" data-layout-allow-overflow><video id="me" class="clip" src="assets/v/me{v}.mp4" muted playsinline data-start="0" data-duration="{END}" data-track-index="1"></video></div>
{big}
<div id="board" data-layout-allow-overflow data-layout-allow-overlap><div id="grid"></div>{scenes.scenes(v, at)}{cap}</div>
{H}
<audio id="vo" src="assets/audio/voice{v}.wav" data-start="0" data-duration="{END}" data-volume="1" data-track-index="10"></audio>
{au}
</div><script>
const V="{v}",S={json.dumps(S)},HEAD={json.dumps(p["head"])},SP={SPD},END={END},DOWN={json.dumps(P["down"])},LOOP={json.dumps(loop)};
{rd(SK + "/engine/board.js")}
{rd("scenes.js")}
finish();</script></body></html>'''
        open(d + "/index.html", "w", encoding="utf-8").write(html); print("built", v, f"{END:.2f} s,", cap.count("class="), "captions,", H.count("<video"), "burn layers")


# ---------- look ----------
def check(vs):
    h = hf(); bad = 0
    def one(v): return v, sp.run(h + ["check", "--json"], cwd=f"out/{v}", capture_output=True, text=True).stdout
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, vs))
    for v, r in R:
        d = json.loads(r[r.index("{"):]); errs = []
        def walk(o):
            if isinstance(o, dict):
                if o.get("severity") == "error": errs.append(str(o)[:400])
                for q in o.values(): walk(q)
            elif isinstance(o, list): [walk(q) for q in o]
        walk(d); print(v, "ok" if d.get("ok") else "NOT OK", *errs, sep="\n  " if errs else " "); bad += not d.get("ok")
    if "STARTER" in open("scenes.py").read(): print("note: scenes.py is still the starter (plain cards). Write the real scenes before you render.")
    if bad: sys.exit(1)


def stills(v, times, tag):
    o = f"out/{v}/snap_{tag}"; shutil.rmtree(o, ignore_errors=True)
    r = sp.run(hf() + ["snapshot", "--at", ",".join(f"{t:.3f}" for t in times), "--no-end", "-o", f"snap_{tag}"], cwd=f"out/{v}", capture_output=True, text=True)
    fs = sorted(glob.glob(o + "/frame*.png"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", os.path.basename(p))])
    if len(fs) != len(times): die(f"{len(fs)} of {len(times)} stills came back for {v}: {(r.stderr or r.stdout)[-400:]}")
    return fs


def tile(files, o, cols, w, top=False):
    import cv2, numpy as np
    im = []
    for f in files:
        x = cv2.imread(f) if isinstance(f, str) else f
        if top: x = x[:1000]
        im.append(cv2.resize(x, (w, round(x.shape[0] * w / x.shape[1])), interpolation=cv2.INTER_AREA))
    while len(im) % cols: im.append(np.zeros_like(im[0]))
    cv2.imwrite(o, np.vstack([np.hstack(im[i:i + cols]) for i in range(0, len(im), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 88]); print("look at", os.path.abspath(o))


def turns(v):
    p = load("cut/plan.json")["v"][v]; c = cfg(); return p["dur"], [p["seg"][k][0] for k, _ in c.get("burns", [[c["body"][0], 0], [c["body"][-1], 0]]) if p["seg"].get(k, [0])[0] > .5]


def sheet(vs):
    for v in vs:
        E, B = turns(v); n = max(8, round(E / 1.25)); L = [.25 + i * (E - .6) / (n - 1) for i in range(n)]
        Q = [L[i:i + 8] for i in range(0, n, 8)]; Z = [[.002 + i * F for i in (0, 1, 2, 3, 5, 8)] + [E - i * F + .002 for i in (6, 4, 2, 1)]] + [[b + i * F for i in (-6, -4, -2, 0, 1, 2, 4, 6, 9, 12)] for b in B]
        with ThreadPoolExecutor(4) as ex: R = list(ex.map(lambda q: stills(v, q[1], str(q[0])), enumerate(Q + Z)))
        tile(sum(R[:len(Q)], []), f"qa/sheet_{v}.jpg", 8, 270); tile(sum(R[len(Q):], []), f"qa/burns_{v}.jpg", 10, 216)


# ---------- render ----------
def render(vs):
    h = hf(); os.makedirs("renders", exist_ok=True)
    def one(v):
        d = f"out/{v}"; r = sp.run(h + ["render", "-o", "renders/master.mp4", "-f", "240000/1001", "-q", "delivery", "--skill=hyperframes"], cwd=d, capture_output=True, text=True); m = d + "/renders/master.mp4"
        if r.returncode or not os.path.exists(m): return v, "FAILED " + (r.stderr or r.stdout)[-600:]
        # 8 sub-frames a frame: the middle 4 averaged (180 degree shutter), one kept, a light grain on top; then levelled
        g = -14 - lufs(m)[0]
        ff("-i", m, "-filter_complex", f"[0:v]tmix=frames=4:weights='1 1 1 1',select='eq(mod(n\\,8)\\,5)',setpts=N/(30000/1001)/TB,noise=alls=3:allf=t+u,format=yuv420p[v];[0:a]volume={g:.2f}dB,alimiter=limit=0.86:level=false[a]",
           "-map", "[v]", "-map", "[a]", "-r", "30000/1001", "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p", *CODE, "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", f"renders/{v}.mp4")
        os.remove(m); return v, "done"
    bad = 0
    with ThreadPoolExecutor(2) as ex:
        for v, r in ex.map(one, vs): print(v, r, flush=True); bad += r != "done"
    if bad: sys.exit(1)


def norm(s):
    s = s.lower().replace("-", " "); n = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}
    return [n.get(w, w) for w in re.sub(r"[^a-z0-9' ]", "", s).split()]


def verify(vs):
    import cv2, difflib

    P = load("cut/plan.json")["v"]; c = cfg(); m = recipe_whisper(4, 3)
    def one(v):
        f = f"renders/{v}.mp4"; I, pk = lufs(f); black = out("ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vf", "blackdetect=d=0.03:pix_th=0.06", "-an", "-f", "null", "-").stderr.count("black_start")
        got = norm(" ".join(s.text for s in m.transcribe(f, language=recipe_language(), initial_prompt=c.get("names_said") or None)[0])); want = norm(" ".join(w[0] for w in P[v]["words"]))
        diff = [f"'{' '.join(want[a:b])}' heard as '{' '.join(got[x:y])}'" for t, a, b, x, y in difflib.SequenceMatcher(None, want, got, autojunk=False).get_opcodes() if t != "equal"]
        cap = cv2.VideoCapture(f); fr = []
        while True:
            ok, i = cap.read()
            if not ok: break
            fr.append(cv2.resize(i, (162, 288), interpolation=cv2.INTER_AREA))
        n = len(fr); E, B = turns(v); strip = fr[n - 7:] + fr[:7]
        for b in B: k = round(b / F); strip += fr[k - 4:k + 10]
        return v, n, I, pk, black, diff, strip
    with ThreadPoolExecutor(3) as ex: R = list(ex.map(one, vs))
    S = []
    for v, n, I, pk, black, diff, strip in R:
        print(f"{v}: {n * F:.1f} s, {n} frames (want {round(P[v]['dur'] / F)}), {I} LUFS, peak {pk} dBFS, black frames {black}"); [print("   word check:", d) for d in diff]; S += strip
        if not diff: print("   every word heard, first to last")
    tile(S, "qa/final_strips.jpg", 14, 135)


def deliver(folder):
    c = cfg(); os.makedirs(folder + "/previews", exist_ok=True)
    def one(v):
        n = c.get("names", {}).get(v, f"{c['title']} {v}"); o = f"{folder}/{n}.mp4"
        if os.path.exists(o): return f"already there, not replaced: {o}"
        shutil.copyfile(f"renders/{v}.mp4", o); ff("-i", o, "-vf", "scale=540:960", "-c:v", "libx264", "-crf", "24", "-preset", "fast", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f"{folder}/previews/{n} (preview).mp4"); return o
    with ThreadPoolExecutor(2) as ex: print("\n".join(ex.map(one, [v for v in c["versions"] if os.path.exists(f"renders/{v}.mp4")])))


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] == "help": print(__doc__); return
    cmd, project, rest = a[0], a[1], a[2:]
    if cmd == "new": return new(place(project), [os.path.abspath(os.path.expanduser(r)) for r in rest])
    project = place(project)
    if cmd == "deliver": rest = [os.path.abspath(os.path.expanduser(rest[0] if rest else project + "/final"))]
    os.chdir(project); c = cfg(); vs = pick(c, rest); os.makedirs("qa", exist_ok=True)
    if cmd == "listen": listen()
    elif cmd == "cut": cut()
    elif cmd == "build": build(vs)
    elif cmd == "check": check(vs)
    elif cmd == "sheet": sheet(vs)
    elif cmd == "render": render(vs)
    elif cmd == "verify": verify(vs)
    elif cmd == "deliver": deliver(rest[0])
    elif cmd == "snap":
        t = [float(x) for x in rest[1].split(",")]; top = "--top" in rest; tile(stills(rest[0], t, "one"), f"qa/snap_{rest[0]}.jpg", min(len(t), 4 if top else 8), 540 if top else 324, top)
    else: print(__doc__)


main()
