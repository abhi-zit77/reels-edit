#!/usr/bin/env python3
"""Numbered list reel: one locked shot, a numbered list that fills in above the speaker's head, one example card per item.

  list new <project> CLIP [CLIP ...]   make a project from raw vertical footage (only read); a bare name goes in ~/reels
  list listen <project>                clean the voice, transcribe with word times -> transcript.txt
  list cut <project>                   cut the items in reel.json together, frame them and level the voice -> cut/
  list cards <project>                 only the cards, large -> qa/cards.jpg
  list look <project>                  every item in stills, and every swap frame by frame -> qa/look.jpg, qa/swaps.jpg
  list render <project>                renders/final.mp4 (1080x1920, 29.97 fps, -14 LUFS)
  list verify <project>                words, loudness, black frames, safe area, face clearance, swap timing
  list deliver <project> [folder]      the film and a phone preview -> that folder (default: final/); never replaces a file
"""
from pathlib import Path
import os
os.environ.update(GLOG_minloglevel="3", TF_CPP_MIN_LOG_LEVEL="3")
import json, re, shutil, subprocess as sp, sys, glob, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2

SK = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
F = 1001 / 30000; W, H = 1080, 1920
CARD = (190, 700, 394)                    # x, width, height
BOTTOM = 1590                             # the card ends here: below it Instagram puts its own text
RISE, RISE_D, FADE_D, R = 64, .41, .29, 18  # card move: 64 px up on a cubic ease out, fade a little faster; corner radius
HEAD, TAIL = .12, .20                     # the swap lands .12 s before the word; the take runs .20 s past the last one
SHUTTER, SUB = .5, 8                      # half a frame of real motion blur, from 8 looks
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
DF = os.environ.get("REELS_DEEPFILTER") or os.path.expanduser("~/.cache/deepfilternet-venv/bin/deepFilter")
CODE = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
VOICE = ("highpass=f=80:p=2,equalizer=f=220:t=q:w=1:g=-1.5,equalizer=f=3800:t=q:w=0.9:g=2,deesser=i=0.25,"
         "acompressor=threshold=-26dB:ratio=2.6:attack=8:release=140:makeup=2")
DEFAULT = {"title": "", "items": [], "clips": {}, "speed": 1.08, "accent": "#eea963", "grade": "", "frame": None, "list": {}, "card_y": None,
           "music": {"file": "SKILL/assets/music/bed-warm-pulse.wav", "from": 0, "lufs": -28}, "names_said": ""}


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


def out(*a): return sp.run([str(x) for x in a], capture_output=True, text=True)
def die(m): sys.exit("STOP: " + m)
def ff(*a):
    r = sp.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], stderr=sp.PIPE, text=True)
    if r.returncode: die("ffmpeg failed: " + r.stderr[-600:])
def load(p, d=None): return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
def save(p, o, **k): json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, **k)
def place(p):
    """A bare project name lands in $REELS_HOME (~/reels); anything with a slash is used as it is."""
    p = os.path.expanduser(p)
    return p if os.path.dirname(p) or "/" in p or p in (".", "..") else os.path.join(os.environ.get("REELS_HOME") or os.path.expanduser("~/reels"), p)


def cfg():
    c = {**DEFAULT, **(load("reel.json") or die("no reel.json here; run `list new` first"))}; c["clips"] = {n: os.path.expanduser(p) for n, p in c["clips"].items()}
    return c


def lufs(p, a=None, b=None):
    r = out("ffmpeg", "-hide_banner", "-nostats", *(["-ss", a, "-to", b] if a is not None else []), "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-").stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]), float((re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r) or ["0"])[-1])


def samples(p, rate=16000):
    return np.frombuffer(sp.run(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "1", "-ar", str(rate), "-"], capture_output=True, check=True).stdout, np.float32)


def new(project, clips):
    if not clips: die("give at least one clip")
    if os.path.exists(os.path.join(project, "reel.json")): die("that project already exists")
    for c in clips:
        if not os.path.exists(c): die("not found: " + c)
    os.makedirs(project, exist_ok=True); os.chdir(project)
    for d in ("cut", "qa", "renders", "assets/img"): os.makedirs(d, exist_ok=True)
    for d in ("fonts", "logos"): shutil.copytree(f"{SK}/assets/{d}", f"assets/{d}", dirs_exist_ok=True)
    shutil.copy(f"{SK}/starter/cards.py", "cards.py")
    save("reel.json", {"title": "5 Things Your List Is About", "clips": {os.path.splitext(os.path.basename(c))[0]: os.path.abspath(c) for c in clips},
                       "items": [{"label": "First thing", "take": [os.path.splitext(os.path.basename(clips[0]))[0], 0, 4]}], "speed": 1.08}, indent=1)
    print("made", os.getcwd(), "\nnext: list listen, then write title and items into reel.json")


def listen():
    from faster_whisper import BatchedInferencePipeline
    c = cfg()

    def clean(n):
        o = f"cut/{n}.wav"
        if os.path.exists(o): return
        ch = int(out("ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels", "-of", "csv=p=0", c["clips"][n]).stdout.split()[0].strip(",") or 1)
        raw = f"cut/{n}_raw.wav"; ff("-i", c["clips"][n], "-vn", "-ar", "48000", "-c:a", "pcm_s16le", raw)
        x = np.frombuffer(sp.run(["ffmpeg", "-v", "error", "-i", raw, "-f", "f32le", "-ar", "16000", "-"], capture_output=True).stdout, np.float32).reshape(-1, ch)
        k = int(np.argmax((x ** 2).mean(0))); one = f"cut/{n}_one.wav"; ff("-i", raw, "-af", f"pan=mono|c0=c{k}", "-c:a", "pcm_s16le", one)      # the louder mic channel
        if os.path.exists(DF):
            d = f"cut/df_{n}"; os.makedirs(d, exist_ok=True); r = out(DF, one, "--atten-lim", "14", "-o", d); g = glob.glob(d + "/*.wav")
            if not g: die("DeepFilterNet failed: " + r.stderr[-300:])
            shutil.move(g[0], o); shutil.rmtree(d)
        elif os.name == "nt":
            from reels_runtime import native_command
            print("  cleaning the voice with RNNoise")
            sp.run([*native_command("isolate"), one, o, "70"], check=True)
        else: shutil.move(one, o); print("  no DeepFilterNet here: room noise left in")
        for f in (raw, one):
            if os.path.exists(f): os.remove(f)
    with ThreadPoolExecutor(3) as ex: list(ex.map(clean, c["clips"]))
    todo = [n for n in c["clips"] if not os.path.exists(f"cut/{n}.words.json")]
    if todo:
        m = BatchedInferencePipeline(recipe_whisper(8))
        for n in todo:
            seg, _ = m.transcribe(f"cut/{n}.wav", language=recipe_language(), word_timestamps=True, batch_size=8, initial_prompt=c["names_said"] or None); save(f"cut/{n}.words.json", [[w.word.strip(), round(w.start, 2), round(w.end, 2)] for s in seg for w in s.words])
    with open("transcript.txt", "w") as f:
        for n in c["clips"]:
            line = []
            for w in load(f"cut/{n}.words.json") + [["", 1e9, 1e9]]:
                if line and (w[1] - line[-1][2] > .5 or re.search(r"[.?!]$", line[-1][0])): f.write(f"{n}  {line[0][1]:8.2f} - {line[-1][2]:8.2f}   {' '.join(q[0] for q in line)}\n"); line = []
                line.append(w)
    print("read", os.path.abspath("transcript.txt"))


def size(p):
    r = json.loads(out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", p).stdout)["streams"][0]
    rot = [abs(int(s["rotation"])) for s in r.get("side_data_list", []) if "rotation" in s]
    return (r["height"], r["width"]) if rot and rot[0] in (90, 270) else (r["width"], r["height"])


def face_boxes(frames):
    """Face centre x, brow line, chin and height for each picture, as fractions. MediaPipe talks a lot, so it is muted."""
    import mediapipe as mp
    sys.stderr.flush(); keep = os.dup(2); os.dup2(os.open(os.devnull, os.O_WRONLY), 2); o = []
    det = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=.4)
    for f in frames:
        r = det.process(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)).detections if f is not None else None
        if not r: o.append(None); continue
        b = max(r, key=lambda d: d.location_data.relative_bounding_box.width).location_data.relative_bounding_box; o.append((b.xmin + b.width / 2, b.ymin, b.ymin + b.height * .97, b.height))
    os.dup2(keep, 2); return o


def cap_top(b): return b[1] - .38 * b[3]        # top of the head (hair or hat) from the face box: .25-.39 of its height in tests


def cut():
    c = cfg(); I = c["items"]; SPD = c["speed"]
    if not I: die("reel.json has no items")
    used = list(dict.fromkeys(i["take"][0] for i in I)); words = {n: load(f"cut/{n}.words.json") or die("run `list listen` first") for n in used}
    PRE = 1.5                             # only the takes are processed, with a little air round them, never the whole recording
    def voice(q):                         # every take is brought to one level, then through one voice chain
        k, (n, a, b) = q; l = lufs(f"cut/{n}.wav", a, b)[0]; s0 = max(0, a - PRE)
        ff("-ss", f"{s0:.5f}", "-t", f"{b - s0 + PRE:.5f}", "-i", f"cut/{n}.wav", "-af", f"volume={-24 - l:.2f}dB,{VOICE}", "-ar", "48000", "-c:a", "pcm_s24le", f"cut/voice{k}.wav"); return s0, samples(f"cut/voice{k}.wav")
    with ThreadPoolExecutor(4) as ex: V = list(ex.map(voice, enumerate(i["take"] for i in I)))
    seg = []; print("item  length  notes")
    for k, it in enumerate(I):
        n, a, b = it["take"]; note = []; s0, x = V[k]; x = x[int((a - s0) * 16000):int((b - s0) * 16000)]; m = len(x) // 160
        db = 10 * np.log10((x[:m * 160].reshape(m, 160) ** 2).mean(1) + 1e-12); pk = np.percentile(db, 95); loud = db > max(np.percentile(db, 5) + 5, pk - 26)
        run = np.convolve(loud, np.ones(8), "valid") >= 7; on = np.where(run)[0]                    # speech, not a click: 80 ms in a row
        if not len(on): die(f"item {k + 1}: no speech found in that take")
        s, e = a + on[0] / 100, a + (on[-1] + 8) / 100; p, q = max(0, s - HEAD), e + TAIL
        for w, ws, we in words[n]:
            if ws < a - .02 and we > a + .12: note.append(f"may start inside '{w}'")
            if ws < b - .05 and we > b + .15: note.append(f"may end inside '{w}'")
            if we > p + .02 and we < s - .05: note.append(f"'{w}' sits just before the take: the head is cut shorter"); p = max(p, we + .02)
            if ws > e + .05 and ws < q - .02: note.append(f"'{w}' follows closely: the tail is cut shorter"); q = min(q, ws - .02)
        gap = 0
        for j in range(on[0], on[-1]):
            gap = 0 if loud[j] else gap + 1
            if gap == 45: note.append(f"pause inside at {a + j / 100 - .45:.2f} s")
        fr = max(2, round((q - p) / SPD / F)); seg.append((n, p, p + fr * F * SPD, fr, [[w, ws, we] for w, ws, we in words[n] if ws < q and (ws + we) / 2 > p])); print(f"{k + 1:4}  {fr * F:5.2f}   {'; '.join(note)}")
    # picture: one frame for the whole reel, so the room never moves; only the speaker jumps
    looks = [(n, p + (q - p) * u) for n, p, q, _, _ in seg for u in (.08, .3, .55, .8, .95)]; sz = {n: size(c["clips"][n]) for n in used}
    def grab(z):
        n, t = z; w, h = sz[n]; w, h = 540, round(540 * h / w / 2) * 2; r = sp.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", c["clips"][n], "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
        return np.frombuffer(r, np.uint8).reshape(h, w, 3) if len(r) == w * h * 3 else None
    with ThreadPoolExecutor(5) as ex: B = [b for b in face_boxes(list(ex.map(grab, looks))) if b]
    if not B: die("no face found; set frame in reel.json")
    w0, h0 = sz[used[0]]; fit = max(W / w0, H / h0); chin = max(b[2] for b in B) * h0 * fit; cx = float(np.median([b[0] for b in B])) * w0 * fit; cy0 = BOTTOM - CARD[2]
    fr = c["frame"]
    if not fr:                            # as little zoom as gets the lowest chin above the card, never more than 1.15
        z = 1.0
        while z < 1.15 and chin * z - (h0 * fit * z - H) > cy0 - 12: z += .01
        fr = {"zoom": round(z, 2), "up": round(h0 * fit * z - H), "x": round(min(max(cx * z - W / 2, 0), w0 * fit * z - W))}
        want = chin * z - fr["up"]
        if want < 1000 and h0 * fit * z - H > 0: fr["up"] = max(0, round(chin * z - 1000))        # a wide shot: do not lift the speaker higher than this
    z, up, sx = fr["zoom"], fr["up"], fr["x"]; low = chin * z - up; cap = min(cap_top(b) for b in B) * h0 * fit * z - up; cy = c["card_y"] or round(min(cy0, max(1093, low + 14)))
    sw, sh = round(w0 * fit * z / 2) * 2, round(h0 * fit * z / 2) * 2; vf = f"scale={sw}:{sh}:flags=lanczos,crop={W}:{H}:{min(sx, sw - W)}:{min(up, sh - H)}" + (("," + c["grade"]) if c["grade"] else "")
    def enc(q):
        k, (n, a, b, fr_, _) = q
        ff("-ss", f"{a:.4f}", "-i", c["clips"][n], "-map", "0:v:0", "-map_metadata", "-1", "-map_chapters", "-1", "-dn", "-an", "-vf", f"setpts=(PTS-STARTPTS)/{SPD},fps=30000/1001,{vf},format=yuv420p", "-frames:v", fr_, "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-g", "15", "-bf", "0", "-video_track_timescale", "30000", *CODE, f"cut/seg{k}.mp4")
        return int(out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", f"cut/seg{k}.mp4").stdout.split()[0].strip(","))
    with ThreadPoolExecutor(3) as ex: got = list(ex.map(enc, enumerate(seg)))
    for k, (g, s) in enumerate(zip(got, seg)):
        if g != s[3]: die(f"item {k + 1}: {g} frames cut, {s[3]} wanted (the clip may end there)")
    open("cut/list.txt", "w").write("".join(f"file 'seg{k}.mp4'\n" for k in range(len(seg)))); ff("-f", "concat", "-safe", "0", "-i", "cut/list.txt", "-c", "copy", "cut/base.mp4")
    ins = sum((["-i", f"cut/voice{k}.wav"] for k in range(len(seg))), []); g = ""; t = 0; P = []
    for k, (n, a, b, fr_, ws) in enumerate(seg):
        d = fr_ * F; s0 = V[k][0]; g += f"[{k}:a]atrim={a - s0:.5f}:{b - s0:.5f},asetpts=PTS-STARTPTS,atempo={SPD},apad,atrim=0:{d:.5f},afade=t=in:d=0.02,afade=t=out:st={d - .05:.4f}:d=0.05[s{k}];"; P.append({"start": t, "frames": fr_})
        t += fr_
    ff(*ins, "-filter_complex", g + "".join(f"[s{k}]" for k in range(len(seg))) + f"concat=n={len(seg)}:v=0:a=1[o]", "-map", "[o]", "-ac", "1", "-ar", "48000", "cut/voice.wav")
    # read the finished cut back: these are the words in the film, with better times than the long transcript gives

    Wd = [[w.word.strip(), round(w.start, 3), round(w.end, 3), max(i for i, q in enumerate(P) if q["start"] * F <= w.start + (w.end - w.start) * .5)] for g in recipe_whisper(8).transcribe("cut/voice.wav", language=recipe_language(), word_timestamps=True, initial_prompt=c["names_said"] or None)[0] for w in g.words]
    print("\nwhat the cut says (every sentence must be whole):")
    for k in range(len(P)): print(f"{k + 1:4}  {' '.join(w[0] for w in Wd if w[3] == k)}")
    save("cut/plan.json", {"frames": t, "items": P, "words": Wd, "card_y": cy, "chin": round(low), "cap": round(cap), "frame": fr}, indent=1)
    print(f"{t * F:.2f} s   zoom {z}, card top y {cy}, chin at its lowest y {low:.0f}, top of the head at its highest y {cap:.0f}")
    if low > cy + 4: print(f"note: the chin dips {low - cy:.0f} px under the card's edge. Pick a take with less leaning in, or film with more room.")


# ---------- pictures: the list and the cards come out of Chrome once, as stills ----------
def shot(body, w, h, o, accent):
    css = open(f"{SK}/engine/kit.css").read(); p = os.path.abspath(f".page_{os.path.basename(o)}.html"); d = tempfile.mkdtemp()
    open(p, "w").write(f"<!doctype html><meta charset=utf-8><style>:root{{--accent:{accent}}}{css}</style><body style='width:{w}px'>{body}</body>")
    if os.path.exists(o): os.remove(o)
    try: r = sp.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--force-device-scale-factor=2", "--default-background-color=00000000", "--allow-file-access-from-files", "--virtual-time-budget=3000", f"--user-data-dir={d}", f"--window-size={w},{h + 200}", f"--screenshot={os.path.abspath(o)}", Path(p).resolve().as_uri()], capture_output=True, text=True, timeout=60)
    finally: shutil.rmtree(d, ignore_errors=True); os.remove(p)
    im = cv2.imread(o, cv2.IMREAD_UNCHANGED)
    if im is None: die("Chrome made no picture: " + r.stderr[-300:])
    return im[:h * 2, :w * 2]


def small(im):                            # 2x picture -> premultiplied float at 1x
    x = im.astype(np.float32); a = x[..., 3:] / 255; x = np.concatenate([x[..., :3] * a, a * 255], 2); return cv2.resize(x, (im.shape[1] // 2, im.shape[0] // 2), interpolation=cv2.INTER_AREA)


LH = 420; LY = 240                        # the strip of the frame the list lives in
def list_html(c):
    I = [i["label"] for i in c["items"]]; n = len(I); two = c["list"].get("columns", 2 if n > 4 else 1) == 2; rows = (n + 1) // 2 if two else n      # two columns keep the list clear of the head
    L = {"title": 46, "gap": 64, "x": 124, "col": 445, "indent": 50, **({"size": 31, "step": 45} if rows > 3 else {"size": 33, "step": 49})}
    L.update(c["list"]); h = ""; ty = 308 - LY                          # title baseline y 308, its top at y 273
    for s in range(n):
        b = lambda y, z: y - z * .864      # baseline -> top of a line-height 1 box in Inter
        q = f'<div class="title" style="top:{b(ty, L["title"]):.1f}px;font-size:{L["title"]}px">{c["title"]}</div>'
        for i in range(n):
            x = L["x"] + (L["col"] if i >= rows else 0); y = b(ty + L["gap"] + L["step"] * (i % rows), L["size"]); st = f'top:{y:.1f}px;font-size:{L["size"]}px'
            q += f'<div class="no" style="left:{x}px;{st}">{i + 1}.</div>' + (f'<div class="it{" hot" if i == s else ""}" style="left:{x + L["indent"]}px;{st}">{I[i]}</div>' if i <= s else "")
        h += f'<div class="state" style="height:{LH}px">{q}</div>'
    return h


def art(what=("list", "cards")):
    c = cfg(); n = len(c["items"]); r = {}
    def lst(): x = shot(list_html(c), W, LH * n, "cut/list.png", c["accent"]); return [small(x[LH * 2 * i:LH * 2 * (i + 1)]) for i in range(n)]
    def cards_art():
        sys.path[:0] = [os.getcwd(), f"{SK}/engine"]
        import cards
        C = cards.CARDS
        if len(C) != n: die(f"cards.py makes {len(C)} cards, reel.json has {n} items")
        for p in set(re.findall(r'src="([^"]+)"', "".join(C))):
            if not os.path.exists(p): die("cards.py uses a picture that is not in the project: " + p)
        w, h = CARD[1:]; x = shot("".join(C), w, h * n, "cut/cards.png", c["accent"]); m = np.zeros((h * 2, w * 2), np.uint8); q = R * 2
        cv2.rectangle(m, (q, 0), (w * 2 - q - 1, h * 2), 255, -1); cv2.rectangle(m, (0, q), (w * 2, h * 2 - q - 1), 255, -1); [cv2.circle(m, z, q, 255, -1, cv2.LINE_AA) for z in ((q, q), (w * 2 - q - 1, q), (q, h * 2 - q - 1), (w * 2 - q - 1, h * 2 - q - 1))]
        o = []
        for i in range(n): y = x[h * 2 * i:h * 2 * (i + 1)].copy(); y[..., 3] = (y[..., 3].astype(int) * m // 255).astype(np.uint8); o.append(small(y))
        return o
    with ThreadPoolExecutor(2) as ex: f = {k: ex.submit(v) for k, v in (("list", lst), ("cards", cards_art)) if k in what}; r = {k: v.result() for k, v in f.items()}
    return c, r


PADT, PADB, PADX = 40, 110, 40
def layer(card):                          # the card with its soft shadow and room to move in
    h, w = card.shape[:2]; o = np.zeros((h + PADT + PADB, w + PADX * 2, 4), np.float32); a = np.zeros(o.shape[:2], np.float32); a[PADT + 4:PADT + 4 + h, PADX:PADX + w] = card[..., 3]
    o[..., 3] = cv2.GaussianBlur(a, (0, 0), 9) * .34; k = o[PADT:PADT + h, PADX:PADX + w]; k[:] = card + k * (1 - card[..., 3:] / 255); return o


def move(lay, t):
    """The card t seconds after its swap: 8 looks inside half a frame, averaged. None on the bare frame."""
    if t < F * .5: return None
    if t > RISE_D + F: return lay
    s = 0
    for j in range(SUB):
        u = t - F * SHUTTER * (j + .5) / SUB; y = RISE * (1 - min(1, u / RISE_D)) ** 3; a = 1 - (1 - min(1, u / FADE_D)) ** 3
        s = s + a * cv2.warpAffine(lay, np.float32([[1, 0, 0], [0, 1, y]]), (lay.shape[1], lay.shape[0]), flags=cv2.INTER_LINEAR)
    return s / SUB


def over(fr, lay, x, y):
    h, w = lay.shape[:2]; r = fr[y:y + h, x:x + w].astype(np.float32); fr[y:y + h, x:x + w] = np.clip(lay[..., :3] + r * (1 - lay[..., 3:] / 255) + .5, 0, 255).astype(np.uint8)


class Film:
    def __init__(s):
        s.p = load("cut/plan.json") or die("run `list cut` first"); s.c, a = art(); s.lists = a["list"]; s.lays = [layer(x) for x in a["cards"]]; s.cy = s.p["card_y"]
        if len(s.p["items"]) != len(s.lists): die("reel.json changed since the last cut: run `list cut` again")
    def item(s, f): return max(i for i, q in enumerate(s.p["items"]) if q["start"] <= f)
    def draw(s, fr, f):
        i = s.item(f); t = (f - s.p["items"][i]["start"] + (3 if i == 0 else 0)) * F            # the first card is already on its way in, so frame one is not empty
        over(fr, s.lists[i], 0, LY); l = move(s.lays[i], t)
        if l is not None: over(fr, l, CARD[0] - PADX, s.cy - PADT)
        return fr
    def frames(s, want=None):
        r = sp.Popen(["ffmpeg", "-v", "error", "-i", "cut/base.mp4", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=sp.PIPE, stderr=sp.DEVNULL if want else None); n = W * H * 3; f = 0; last = max(want) if want else 1e9
        while f <= last:
            b = r.stdout.read(n)
            if len(b) < n: break
            if want is None or f in want: yield f, s.draw(np.frombuffer(b, np.uint8).reshape(H, W, 3).copy(), f)
            f += 1
        r.stdout.close(); r.kill(); r.wait()


def sheet(im, o, cols, w):
    im = [cv2.resize(x, (w, round(x.shape[0] * w / x.shape[1])), interpolation=cv2.INTER_AREA) for x in im]
    while len(im) % cols: im.append(np.zeros_like(im[0]))
    cv2.imwrite(o, np.vstack([np.hstack(im[i:i + cols]) for i in range(0, len(im), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 90]); print("look at", os.path.abspath(o))


FIT = """<script>document.fonts.ready.then(()=>{const o=[];document.querySelectorAll('.card').forEach((c,i)=>{const C=c.getBoundingClientRect();c.querySelectorAll('.words,.pill').forEach(w=>{const r=document.createRange();r.selectNodeContents(w);const b=r.getBoundingClientRect(),m=w.classList.contains('pill')?0:14;
if(b.left<C.left+m||b.right>C.right-m||b.bottom>C.bottom+2)o.push('card '+(i+1)+': "'+w.textContent+'" runs over the edge ('+Math.round(b.width)+' px wide)')})});document.body.dataset.fit='FIT['+o.join('; ')+']'})</script>"""


def fits(n):
    """Chrome measures every line of words on the cards: nothing may touch the card's edge."""
    import cards as cd
    p = os.path.abspath(".page_fit.html"); d = tempfile.mkdtemp(); open(p, "w").write(f"<!doctype html><meta charset=utf-8><style>{open(SK + '/engine/kit.css').read()}</style><body>{''.join(cd.CARDS)}{FIT}</body>")
    try: r = sp.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--allow-file-access-from-files", "--virtual-time-budget=3000", f"--user-data-dir={d}", "--dump-dom", Path(p).resolve().as_uri()], capture_output=True, text=True, timeout=60).stdout
    finally: shutil.rmtree(d, ignore_errors=True); os.remove(p)
    m = re.search(r'data-fit="FIT\[(.*?)\]"', r, re.S)
    return "could not measure the cards" if not m else m[1].replace("&quot;", '"')


def cards():
    c, a = art(("cards",)); e = fits(len(c["items"])); print("CHECK " + e if e else "every line of words fits its card"); g = 70; sheet([np.clip(x[..., :3] + g * (1 - x[..., 3:] / 255), 0, 255).astype(np.uint8) for x in a["cards"]], "qa/cards.jpg", 2, 700)


def look():
    m = Film(); S = [q["start"] for q in m.p["items"]]; still = [s + q["frames"] * 2 // 3 for s, q in zip(S, m.p["items"])]; sw = [s + k for s in S for k in range(-1, 9) if s + k >= 0]; G = dict(m.frames(set(still + [0] + sw)))
    sheet([G[0]] + [G[f] for f in still], "qa/look.jpg", min(6, len(still) + 1), 420); y = m.cy - 60
    sheet([G[s + k][y:y + 560, 100:980] if s + k >= 0 else np.zeros((560, 880, 3), np.uint8) for s in S for k in range(-1, 9)], "qa/swaps.jpg", 10, 250)
    cv2.imwrite("qa/still.png", G[still[len(still) // 2]])


def render():
    m = Film(); c = m.c; N = m.p["frames"]; D = N * F; os.makedirs("renders", exist_ok=True); v = -14.6 - lufs("cut/voice.wav")[0]; mu = c["music"]; f = mu["file"].replace("SKILL", SK) if mu else None
    if mu:
        fade = f"atrim=0:{D:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.05,afade=t=out:st={D - .35:.3f}:d=0.35"; ff("-stream_loop", "-1", "-ss", mu.get("from", 0), "-i", f, "-af", fade, "-t", f"{D:.4f}", "-ar", "48000", "-ac", "2", "cut/bed.wav"); g = mu["lufs"] - lufs("cut/bed.wav")[0]
    vo = f"[0:a]volume={v:.2f}dB,alimiter=limit=0.8:attack=3:release=60:level=false,aformat=channel_layouts=stereo[v]"
    ff("-i", "cut/voice.wav", *(["-i", "cut/bed.wav"] if mu else []), "-filter_complex", vo + (f";[1:a]volume={g:.2f}dB[b];[v][b]amix=inputs=2:normalize=0[o]" if mu else ";[v]anull[o]"), "-map", "[o]", "-ar", "48000", "-c:a", "pcm_s24le", "cut/mix.wav")
    e = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "30000/1001", "-i", "-", "-i", "cut/mix.wav", "-map", "0:v", "-map", "1:a", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-af", f"volume={-14 - lufs('cut/mix.wav')[0]:.2f}dB,alimiter=limit=0.86:level=false,apad", "-t", f"{D:.4f}",
                  "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-profile:v", "high", *CODE, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "renders/final.mp4"], stdin=sp.PIPE); n = 0
    for _, fr in m.frames(): e.stdin.write(fr.tobytes()); n += 1
    e.stdin.close()
    if e.wait() or n != N: die(f"render stopped at frame {n} of {N}")
    print("rendered", os.path.abspath("renders/final.mp4"), f"{D:.2f} s")


def norm(s):
    n = dict(zip("one two three four five six seven eight nine ten".split(), "1 2 3 4 5 6 7 8 9 10".split())); return [n.get(w, w) for w in re.sub(r"[^a-z0-9' ]", " ", s.lower()).split()]


def verify():
    import difflib

    c, a = art(); p = load("cut/plan.json"); f = "renders/final.mp4"; bad = []; say = lambda ok, m: (print(("ok    " if ok else "CHECK ") + m), None if ok else bad.append(m))
    if not os.path.exists(f): die("nothing rendered yet")
    with ThreadPoolExecutor(4) as ex:
        L = ex.submit(lufs, f); K = ex.submit(lambda: out("ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vf", "blackdetect=d=0.03:pix_th=0.04:pic_th=0.99", "-an", "-f", "null", "-").stderr.count("black_start"))
        T = ex.submit(lambda: " ".join(s.text for s in recipe_whisper(6).transcribe(f, language=recipe_language(), initial_prompt=c["names_said"] or None)[0])); r = cv2.VideoCapture(f); fr = []
        while True:
            ok, i = r.read()
            if not ok: break
            fr.append(cv2.resize(i, (270, 480), interpolation=cv2.INTER_AREA))
    I, pk = L.result(); N = p["frames"]; say(len(fr) == N, f"{len(fr)} frames, {len(fr) * F:.2f} s (planned {N})"); say(abs(I + 14) <= .6 and pk < -1, f"{I} LUFS, peak {pk} dBFS"); say(not K.result(), f"{K.result()} black frames")
    want, got = norm(" ".join(w[0] for w in p["words"])), norm(T.result()); d = [f"'{' '.join(want[x:y])}' heard as '{' '.join(got[u:v])}'" for t, x, y, u, v in difflib.SequenceMatcher(None, want, got, autojunk=False).get_opcodes() if t != "equal"]
    say(not d, "every word heard, first to last" if not d else "words heard differently: " + "; ".join(d))
    # where the list really sits
    ys, xs = np.where(a["list"][-1][..., :3].max(2) > 90); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min() + LY, ys.max() + LY; say(x0 >= 100 and x1 <= 980 and y0 >= 270, f"list inside the safe area: x {x0}-{x1}, y {y0}-{y1}")
    if len(c["items"]) > 4 and c["list"].get("columns", 2) == 2: g = a["list"][-1][90:, :, 3]; e = c["list"].get("x", 124) + c["list"].get("col", 445); say(g[:, e - 14:e - 2].max() < 90, "the two columns do not touch")
    e = fits(len(c["items"])); say(not e, e or "every line of words fits its card"); say(p["card_y"] + CARD[2] <= BOTTOM, f"card y {p['card_y']}-{p['card_y'] + CARD[2]}, x {CARD[0]}-{CARD[0] + CARD[1]}")
    B = [b for b in face_boxes([cv2.resize(x, (540, 960)) for x in fr[::6]]) if b]; cap = min(cap_top(b) for b in B) * H; chin = max(b[2] for b in B) * H; say(cap > y1 + 6, f"list ends y {y1}, the top of the head reaches about y {cap:.0f}"); say(chin < p["card_y"] + 6, f"the chin reaches y {chin:.0f}, card starts y {p['card_y']}")
    # every swap on its frame: the largest change in the card's place must be the planned one
    y = slice((p["card_y"] + 20) // 4, (p["card_y"] + 370) // 4); D = [0] + [float(np.abs(fr[i][y, 50:220].astype(int) - fr[i - 1][y, 50:220]).mean()) for i in range(1, len(fr))]
    off = [i + 1 for i, q in enumerate(p["items"]) if i and max(range(q["start"] - 4, q["start"] + 5), key=lambda k: D[k]) != q["start"]]; say(not off, "every card swaps on its own frame" if not off else f"swap not on its frame for items {off}")
    x = samples("cut/voice.wav"); m = len(x) // 160; db = 10 * np.log10((x[:m * 160].reshape(m, 160) ** 2).mean(1) + 1e-12); loud = np.convolve(db > np.percentile(db, 95) - 26, np.ones(8), "valid") >= 7
    first = [np.argmax(loud[int(q["start"] * F * 100):]) / 100 for q in p["items"]]; print("      the voice starts after the swap by", " ".join(f"{z:.2f}" for z in first), "s (aim for .06-.24)")
    print("PASS" if not bad else f"{len(bad)} to look at"); sys.exit(1 if bad else 0)


def deliver(folder):
    c = cfg(); os.makedirs(folder, exist_ok=True); n = re.sub(r'[/:*?"<>|]', "", c.get("name") or c["title"]); o = f"{folder}/{n}.mp4"
    if os.path.exists(o): die("already there, not replaced: " + o)
    shutil.copyfile("renders/final.mp4", o); ff("-i", o, "-vf", "scale=720:1280", "-c:v", "libx264", "-crf", "23", "-preset", "fast", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f"{folder}/{n} (preview).mp4"); print(o)


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] == "help": print(__doc__); return
    cmd, project, rest = a[0], place(a[1]), [os.path.expanduser(x) for x in a[2:]]
    if cmd == "new": return new(project, [os.path.abspath(r) for r in rest])
    rest = [os.path.abspath(r) for r in rest]; os.chdir(project); os.makedirs("qa", exist_ok=True); f = {"listen": listen, "cut": cut, "cards": cards, "look": look, "render": render, "verify": verify}.get(cmd)
    if cmd == "deliver": deliver(rest[0] if rest else os.path.abspath("final"))
    elif f: f()
    else: print(__doc__)


if __name__ == "__main__": main()
