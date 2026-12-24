#!/usr/bin/env python3
"""Giant text behind the head: every step, one command each.

  reel new <project> CLIP                make a project from a cut or raw 16:9 talking clip (only read); a bare name goes in ~/reels
  reel listen <project>                  words and times of the whole clip -> transcript.txt, to pick takes from
  reel cut <project>                     cut the takes in reel.json to 9:16, voice, word times, and the cutout
  reel build <project>                   scenes.py -> index.html, and the sound mix list
  reel check <project>                   renderer check, plus: nothing on the face or chest, all inside the phone safe area
  reel snap <project> t1,t2,...          stills -> qa/snap.jpg
  reel strip <project> t [frames]        every frame round t (a change of scene) -> qa/strip_<t>.jpg
  reel sheet <project>                   the whole reel, two stills a second -> qa/sheet.jpg
  reel render <project>                  240 fps, real motion blur, 29.97 fps, -14 LUFS -> renders/final.mp4
  reel verify <project>                  length, words heard, loudness, black frames, sheet of the finished file
  reel deliver <project> [folder]        the final and a small preview -> that folder (default: final/; never replaces a file)
"""
import os
os.environ.update(GLOG_minloglevel="3", TF_CPP_MIN_LOG_LEVEL="3")
import glob, json, re, shutil, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor

SK = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
F = 1001 / 30000
HFV = "0.10.41"
BIN = os.path.expanduser("~/.cache/reels-edit/bin/giant-text")
LOCK = ([sys.executable, os.environ["REELS_RUNNER"], "_lock"] if os.name == "nt"
        else ["lockf", "-k", "/private/tmp/reels-render.lock"])            # one heavy job at a time on this Mac
CODE = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
FACE = r'''import Vision
import AppKit
for p in CommandLine.arguments.dropFirst() { guard let img = NSImage(contentsOfFile: p), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
  let r = VNDetectFaceRectanglesRequest(); try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([r])
  if let f = (r.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) { let b = f.boundingBox; print(b.midX, 1 - b.midY, b.width, b.height) } }
'''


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


def die(m): sys.exit("STOP: " + m)
def out(*a, **k): return sp.run([str(x) for x in a], capture_output=True, text=True, **k)
def ff(*a):
    r = out("ffmpeg", "-v", "error", "-y", *a)
    if r.returncode: die("ffmpeg failed: " + r.stderr[-600:])
def load(p, d=None): return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
def save(p, o): json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def probe(p):
    s = json.loads(out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,nb_frames,duration", "-of", "json", p).stdout)["streams"][0]; return s["width"], s["height"], float(s.get("duration", 0))
def lufs(p):
    r = out("ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-").stderr; return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)[-1])


def hf():
    if os.name == "nt":
        from reels_runtime import hyperframes_command
        return hyperframes_command(f"hyperframes@{HFV}")
    for i in range(2):
        for p in glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/hyperframes/package.json")):
            if load(p).get("version") == HFV: return ["node", os.path.join(os.path.dirname(p), "bin", "hyperframes.mjs")]
        if not i: out("npx", "--yes", f"hyperframes@{HFV}", "--version")
    die(f"hyperframes {HFV} could not be installed with npx")


def place(p):
    """A bare project name lands in $REELS_HOME (~/reels); anything with a slash is used as it is."""
    p = os.path.expanduser(p)
    return p if os.path.dirname(p) or "/" in p or p in (".", "..") else os.path.join(os.environ.get("REELS_HOME") or os.path.expanduser("~/reels"), p)


def swift(name, src):
    if os.name == "nt":
        from reels_runtime import native_command
        return native_command("face-normalized" if name == "face" else name)
    os.makedirs(BIN, exist_ok=True); o = f"{BIN}/{name}"
    if not os.path.exists(o) or os.path.getmtime(o) < os.path.getmtime(src): sp.run(["swiftc", "-O", src, "-o", o], check=True, stderr=sp.DEVNULL)
    return [o]


def hear(p, prompt=""):

    m = recipe_whisper(6); seg, _ = m.transcribe(p, language=recipe_language(), word_timestamps=True, initial_prompt=prompt or None)
    return [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)} for s in seg for w in s.words]


def new(project, clip):
    if os.path.exists(project + "/reel.json"): die("that project already exists")
    if not os.path.exists(clip): die("not found: " + clip)
    for d in ("src", "assets/v", "assets/audio", "assets/img", "qa", "renders"): os.makedirs(f"{project}/{d}", exist_ok=True)
    shutil.copytree(f"{SK}/assets/fonts", project + "/assets/fonts", dirs_exist_ok=True)
    for f in glob.glob(f"{SK}/assets/sfx/*.wav"): shutil.copy(f, project + "/assets/audio/")
    shutil.copy(f"{SK}/starter/scenes.py", project)
    save(project + "/reel.json", {"title": os.path.basename(project), "clip": clip, "takes": [["a", 0, round(min(12, probe(clip)[2]), 2)]], "hold": 0.35, "music": {"file": "SKILL/assets/music/bed-upbeat.wav", "from": 0, "lufs": -31, "quiet": []}, "names_said": ""})
    print(f"made {project}\nnext: reel listen {project}, then set the takes in reel.json")


def cfg(): c = load("reel.json") or die("no reel.json here; run `reel new` first"); c["clip"] = os.path.expanduser(c["clip"]); return c


def listen():
    c = cfg(); ff("-i", c["clip"], "-vn", "-ac", 1, "-ar", 16000, "src/clip.wav"); W = hear("src/clip.wav", c.get("names_said", "")); t = "\n".join(f"{w['s']:7.2f} {w['e']:7.2f}  {w['w']}" for w in W)
    open("transcript.txt", "w").write(t + "\n"); print(" ".join(f"{w['w']}[{w['s']:.2f}]" for w in W))


def cut():
    import cv2, numpy as np, time
    T = [time.time()]
    def tick(m): print(f"  {m}: {time.time() - T[0]:.0f} s", flush=True); T[0] = time.time()
    c = cfg(); SW, SH, _ = probe(c["clip"]); src = f"{BIN}/face.swift"; os.makedirs(BIN, exist_ok=True)
    if os.name != "nt" and (not os.path.exists(src) or open(src).read() != FACE): open(src, "w").write(FACE)
    fb = swift("face", src); segs, t = [], 0.0
    def snap(v): return round(v / F) * F
    def frames(k, a, b):
        ps = []
        for i in range(5):
            p = f"src/_{k}{i}.jpg"; ff("-ss", f"{a + (b - a) * (i + .5) / 5:.3f}", "-i", c["clip"], "-frames:v", 1, "-vf", "scale=1920:-2", "-update", 1, p); ps.append(p)
        R = np.array([[float(x) for x in l.split()] for l in out(*fb, *ps, check=True).stdout.splitlines()]); [os.remove(p) for p in ps]
        if not len(R): die(f"no face found in take {k}")
        return np.median(R, 0)
    CW = round(SH * 9 / 16 / 2) * 2
    for i, (k, a, b) in enumerate(c["takes"]):
        a = snap(a); n = round((b - a) / F) + (round(c.get("hold", 0) / F) if i == len(c["takes"]) - 1 else 0); fc = frames(k, a, b)
        x = int(min(max(0, fc[0] * SW - CW / 2 + c.get("shift_x", 0)), SW - CW)) // 2 * 2
        segs.append({"name": k, "in": a, "frames": n, "talk": round((b - a) / F), "x": x, "start": round(t, 5), "dur": round(n * F, 5), "face": [round((fc[0] * SW - x) / CW * 1080), round(fc[1] * 1920), round(fc[2] * SW / CW * 1080), round(fc[3] * 1920)]}); t += n * F
    old = {json.dumps([q["clip"], q["in"], q["frames"], q["x"]]): q["name"] for q in load("src/done.json", [])}
    def one(s):                              # the picture is only cropped: no grade
        if old.get(json.dumps([c["clip"], s["in"], s["frames"], s["x"]])) == s["name"] and os.path.exists(f"src/{s['name']}.mp4"): return
        ff(*(["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []), "-ss", f"{s['in'] + .002:.4f}", "-i", c["clip"], "-an", "-vf", f"fps=30000/1001,crop={CW}:{SH}:{s['x']}:0,tpad=stop_mode=clone:stop_duration=2", "-frames:v", s["frames"], "-c:v", "libx264", "-preset", "fast", "-crf", 14, "-g", 15, "-pix_fmt", "yuv420p", *CODE, f"src/{s['name']}.mp4")
        d = s["talk"] * F; ff("-ss", f"{s['in']:.4f}", "-t", f"{d:.4f}", "-i", c["clip"], "-vn", "-ac", 1, "-ar", 48000, "-af", f"afade=t=in:d=0.012,afade=t=out:st={d - .03:.4f}:d=0.03,apad=whole_dur={s['dur']:.5f}", "-t", f"{s['dur']:.5f}", f"src/{s['name']}.wav")
    with ThreadPoolExecutor(3) as ex: list(ex.map(one, segs))
    save("src/done.json", [{"clip": c["clip"], "in": s["in"], "frames": s["frames"], "x": s["x"], "name": s["name"]} for s in segs]); tick("takes")
    for e in ("mp4", "wav"): open(f"src/list_{e}.txt", "w").write("".join(f"file '{s['name']}.{e}'\n" for s in segs))
    ff("-f", "concat", "-i", "src/list_mp4.txt", "-c", "copy", "assets/v/person.mp4"); ff("-f", "concat", "-i", "src/list_wav.txt", "-c:a", "pcm_s16le", "src/voice_raw.wav")
    g = -16 - lufs("src/voice_raw.wav")[0]; ff("-i", "src/voice_raw.wav", "-af", f"volume={g:.2f}dB,alimiter=limit=0.8:level=false", "assets/audio/voice.wav")
    ex2 = ThreadPoolExecutor(1); heard = ex2.submit(hear, "assets/audio/voice.wav", c.get("names_said", ""))      # while the matte runs
    # matte: the person only, so the headline sits between them and the room
    pm = swift("pmatte916", f"{SK}/tools/pmatte.swift"); r = out(*LOCK, *pm, "assets/v/person.mp4", "src/matte.mp4", "--smooth", "0.12")
    if r.returncode: die("matte failed: " + r.stderr[-300:])
    tick("matte (and any wait for other renders)")
    N = sum(s["frames"] for s in segs); q = 15 * -(-N // 45)              # three pieces at once, joined without re-encoding
    def piece(k):
        a = k * q; n = min(q, N - a)
        if n > 0: ff("-ss", f"{a * F:.5f}", "-i", "assets/v/person.mp4", "-ss", f"{a * F:.5f}", "-i", "src/matte.mp4", "-filter_complex", "[0:v]setpts=N/(30000/1001)/TB,scale=1080:1920:flags=lanczos,format=rgba[c];[1:v]setpts=N/(30000/1001)/TB,format=gray,scale=1080:1920,gblur=sigma=0.9,lut=y='clip((val-88)*2.1,0,255)'[m];[c][m]alphamerge,format=yuva420p[v]", "-map", "[v]", "-r", "30000/1001", "-frames:v", n, "-c:v", "libvpx-vp9", "-b:v", 0, "-crf", 18, "-row-mt", 1, "-threads", 3, "-cpu-used", 6, "-deadline", "good", "-auto-alt-ref", 0, "-g", 15, f"src/cut{k}.webm")
        return f"file 'cut{k}.webm'\n" if n > 0 else ""
    with ThreadPoolExecutor(3) as ex: open("src/list_cut.txt", "w").write("".join(ex.map(piece, range(3))))
    ff("-f", "concat", "-i", "src/list_cut.txt", "-c", "copy", "assets/v/cut.webm"); tick("cutout")
    cap = cv2.VideoCapture("src/matte.mp4"); tops = []
    while True:
        ok, m = cap.read()
        if not ok: break
        r = np.where((m[:, :, 0] > 140).sum(1) > 40)[0]; tops.append(int(r[0]) if len(r) else 1920)
    cap = cv2.VideoCapture("assets/v/person.mp4"); prev = None; df = [0.0]     # jump cuts hiding inside a take
    while True:
        ok, im = cap.read()
        if not ok: break
        im = cv2.resize(im, (135, 240)).astype(np.float32); df.append(float(np.abs(im - prev).mean()) if prev is not None else 0.0); prev = im
    edges = {round(s["start"] / F) for s in segs}; df = df[1:]
    jumps = [k for k in range(1, len(df)) if k not in edges and df[k] > 4 and df[k] > 2.2 * np.median(df[max(0, k - 6):k + 7])]
    i = 0
    for s in segs: s["hair_top"] = int(np.percentile(tops[i:i + s["frames"]], 5)); i += s["frames"]
    W = heard.result(); save("words.json", W); f = np.median([s["face"] for s in segs], 0)
    save("plan.json", {"dur": round(t, 5), "face": {"cx": int(f[0]), "cy": int(f[1]), "w": int(f[2]), "h": int(f[3])}, "segs": segs, "jumps": [round(k * F, 4) for k in jumps]})
    for k in jumps: print(f"note: the picture jumps at {k * F:.2f} s. Trim the take, split it there, or put a change of scene on that frame.")
    print(f"{t:.2f} s, matte {len(tops)} frames"); [print(f"  take {s['name']}: starts {s['start']:.2f}, {s['dur']:.2f} s, top of the hair y {s['hair_top']}, face {s['face']}") for s in segs]; print(" ".join(f"{w['w']}[{w['s']:.2f}]" for w in W))


def bed(c, dur):
    m = c.get("music")
    if not m: return False
    q = "".join(f",volume=enable='between(t,{a},{b})':volume={v}" for a, b, v in m.get("quiet", [])); src = m["file"].replace("SKILL", SK)
    ff("-ss", m.get("from", 0), "-t", dur, "-i", src, "-ac", 2, "-ar", 48000, "src/bed.wav"); g = m.get("lufs", -31) - lufs("src/bed.wav")[0]
    ff("-i", "src/bed.wav", "-af", f"volume={g:.2f}dB{q},afade=t=in:d=0.08,afade=t=out:st={dur - .3:.3f}:d=0.3", "assets/audio/bed.wav"); return True


def build():
    c = load("reel.json"); P = load("plan.json") or die("run `reel cut` first"); W = load("words.json"); sys.path[:0] = [os.getcwd(), SK + "/engine"]; sys.dont_write_bytecode = True
    shutil.copytree(f"{SK}/assets/fonts", "assets/fonts", dirs_exist_ok=True)      # the type is drawn and measured from these, so both must match
    import parts, scenes
    for w in W: w.setdefault("e", w["s"] + .2)
    f = parts.Film(W, P["dur"], P); scenes.film(f); D = P["dur"]; rd = lambda p: open(p, encoding="utf-8").read()
    dur = {n: float(out("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"assets/audio/{n}.wav").stdout) for n in {s[0] for s in f.sfx}}
    snd = "\n".join(f'<audio id="fx{i}" src="assets/audio/{n}.wav" data-start="{t:.3f}" data-duration="{min(dur[n], D - t):.3f}" data-volume="{v}" data-track-index="{20 + i % 8}"></audio>' for i, (n, t, v) in enumerate(sorted(f.sfx, key=lambda s: s[1])) if t < D - .05)
    if bed(c, D): snd += f'\n<audio id="bed" src="assets/audio/bed.wav" data-start="0" data-duration="{D}" data-volume="1" data-track-index="11"></audio>'
    v = lambda i, s, k: f'<video id="{i}" class="clip" src="assets/v/{s}" muted playsinline data-start="0" data-duration="{D}" data-track-index="{k}"></video>'
    ov = "data-layout-allow-overflow data-layout-allow-overlap data-layout-allow-occlusion"
    html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1080, height=1920"><title>{c["title"]}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{rd(SK + "/engine/kit.css")}{getattr(scenes, "CSS", "")}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{D}" data-width="1080" data-height="1920">
<svg width="0" height="0" style="position:absolute"><filter id="pix" x="0" y="0" width="100%" height="100%"><feFlood x="10" y="10" width="4" height="4"/><feComposite width="24" height="24"/><feTile result="a"/><feComposite in="SourceGraphic" in2="a" operator="in"/><feMorphology operator="dilate" radius="12"/></filter></svg>
<div id="stage" {ov}><div id="under" {ov}>{f.h["under"]}</div>
<div id="person" {ov}><div class="cam" id="camA">{v("person_v", "person.mp4", 1)}</div><div id="dim"></div><div id="rows" {ov}>{f.h["rows"]}</div><div class="cam" id="camB">{v("cut_v", "cut.webm", 2)}</div></div>
<div id="vig"></div><div id="front" {ov}>{f.h["front"]}</div><div id="full" {ov}>{f.h["full"]}</div></div>
<div id="fx"><div class="lines lv"></div><div class="lines lh"></div><div class="tint cy" style="background:#19b7f0;mix-blend-mode:screen"></div><div class="tint rd" style="background:#c01024"></div><div class="tint gn" style="background:#10b868"></div></div>
<audio id="vo" src="assets/audio/voice.wav" data-start="0" data-duration="{D}" data-volume="1" data-track-index="10"></audio>
{snd}
</div><script>
{rd(SK + "/engine/kit.js")}
gsap.set("#person",{{clipPath:"none"}});
{chr(10).join(f.js)}
finish();</script></body></html>'''
    open("index.html", "w", encoding="utf-8").write(html); save("qa/boxes.json", {"boxes": f.boxes, "away": f.away}); print(f"built {D:.2f} s, {len(f.sfx)} sounds, {len(f.boxes)} pieces of type in front")


def check():
    import cv2, numpy as np
    B = load("qa/boxes.json") or die("build first"); cap = cv2.VideoCapture("src/matte.mp4"); bad = 0; P = load("plan.json"); face = P["face"]; M = []
    while True:
        ok, m = cap.read()
        if not ok: break
        M.append(m[:, :, 0] > 128)
    for name, (x, y, w, h), a, b in B["boxes"]:
        if x < 99 or x + w > 981 or y < 269 or y + h > 1591: print(f"  outside the safe area: {name} at x {x:.0f}-{x + w:.0f}, y {y:.0f}-{y + h:.0f}"); bad += 1
        worst = 0
        for t in np.arange(a, min(b, P["dur"] - F), .1):
            if any(p - .02 <= t < q for p, q in B["away"]): continue
            s = M[min(len(M) - 1, int(t / F))][max(0, int(y)):int(y + h), max(0, int(x)):int(x + w)]; worst = max(worst, s.mean() if s.size else 0)
        lim = .30 if name.startswith("sticker") else .06
        if worst > lim: print(f"  on the speaker: {name} covers them over {worst:.0%} of its box"); bad += 1
    r = out(*hf(), "check", "--json").stdout; d = json.loads(r[r.index("{"):]); er = []
    def walk(o):
        if isinstance(o, dict):
            if o.get("severity") == "error": er.append(json.dumps(o)[:360])
            [walk(q) for q in o.values()]
        elif isinstance(o, list): [walk(q) for q in o]
    walk(d); print("renderer check", "ok" if d.get("ok") else "NOT OK"); [print("  " + e) for e in er[:12]]; print("the face and chest are clear, everything inside the safe area" if not bad else f"{bad} placement notes")
    if bad or not d.get("ok"): sys.exit(1)


def stills(times, tag):
    o = f"qa/_{tag}"; shutil.rmtree(o, ignore_errors=True); r = out(*hf(), "snapshot", "--at", ",".join(f"{t:.4f}" for t in times), "--no-end", "-o", o)
    fs = sorted(glob.glob(o + "/frame*.png"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", os.path.basename(p))])
    if len(fs) != len(times): die(f"{len(fs)} of {len(times)} stills came back: {(r.stderr or r.stdout)[-400:]}")
    return fs


def tile(fs, o, cols, w, marks=None):
    import cv2, numpy as np
    im = []
    for i, f in enumerate(fs):
        x = cv2.imread(f) if isinstance(f, str) else f; x = cv2.resize(x, (w, round(w * 16 / 9)), interpolation=cv2.INTER_AREA)
        if marks: [cv2.putText(x, str(marks[i]), (6, 20), 0, .55, c, k) for c, k in (((0, 0, 0), 4), ((0, 255, 255), 1))]
        im.append(x)
    while len(im) % cols: im.append(np.zeros_like(im[0]))
    cv2.imwrite(o, np.vstack([np.hstack(im[i:i + cols]) for i in range(0, len(im), cols)]), [1, 90]); print("look at", os.path.abspath(o))


def many(times, tag, n=3):
    q = [times[i::n] for i in range(n)]; q = [x for x in q if x]
    with ThreadPoolExecutor(n) as ex: R = list(ex.map(lambda z: stills(z[1], f"{tag}{z[0]}"), enumerate(q)))
    o = [None] * len(times)
    for i, r in enumerate(R): o[i::n] = r
    return o


def render():
    os.makedirs("renders", exist_ok=True); m = "renders/master.mp4"
    r = out(*LOCK, *hf(), "render", "-o", m, "-f", "240000/1001", "-q", "delivery", "--skill=hyperframes")
    if r.returncode or not os.path.exists(m): die("render: " + (r.stderr or r.stdout)[-800:])
    g = -14 - lufs(m)[0]                     # 8 sub-frames a frame: the middle 4 averaged (180 degree shutter)
    ff("-i", m, "-filter_complex", f"[0:v]tmix=frames=4:weights='1 1 1 1',select='eq(mod(n\\,8)\\,5)',setpts=N/(30000/1001)/TB,noise=alls=3:allf=t+u,format=yuv420p[v];[0:a]volume={g:.2f}dB,alimiter=limit=0.84:level=false[a]", "-map", "[v]", "-map", "[a]", "-r", "30000/1001", "-c:v", "libx264", "-crf", 17, "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p", *CODE, "-c:a", "aac", "-b:a", "256k", "-ar", 48000, "-movflags", "+faststart", "renders/final.mp4")
    os.remove(m); print("renders/final.mp4", lufs("renders/final.mp4"))


def verify():
    import cv2, difflib
    f = "renders/final.mp4"; I, pk = lufs(f); D = load("plan.json")["dur"]; blk = out("ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vf", "blackdetect=d=0.03:pix_th=0.04:pic_th=0.995", "-an", "-f", "null", "-").stderr.count("black_start")
    cap = cv2.VideoCapture(f); fr = []
    while True:
        ok, i = cap.read()
        if not ok: break
        fr.append(cv2.resize(i, (270, 480), interpolation=cv2.INTER_AREA))
    n = lambda s: re.sub(r"[^a-z0-9' ]", "", s.lower()).split(); want = n(" ".join(w["w"] for w in load("words.json"))); got = n(" ".join(w["w"] for w in hear(f, load("reel.json").get("names_said", ""))))
    diff = [f"'{' '.join(want[a:b])}' heard as '{' '.join(got[x:y])}'" for t, a, b, x, y in difflib.SequenceMatcher(None, want, got, autojunk=False).get_opcodes() if t != "equal"]
    print(f"{len(fr)} frames (want {round(D / F)}), {len(fr) * F:.2f} s, {I} LUFS, peak {pk} dBFS, black frames {blk}"); print("\n".join("  word check: " + d for d in diff) or "  every word heard under the music and effects")
    k = list(range(0, len(fr), 10)); tile([fr[i] for i in k], "qa/final_sheet.jpg", 12, 160, k)


def deliver(folder):
    c = load("reel.json"); os.makedirs(folder, exist_ok=True); o = f"{folder}/{c['title']}.mp4"
    if os.path.exists(o): die("already there, not replaced: " + o)
    shutil.copyfile("renders/final.mp4", o); ff("-i", o, "-vf", "scale=720:1280", "-c:v", "libx264", "-crf", 23, "-preset", "fast", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f"{folder}/{c['title']} (preview).mp4"); print(o)


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] == "help": print(__doc__); return
    cmd, project, rest = a[0], os.path.abspath(place(a[1])), a[2:]
    if cmd == "new": return new(project, os.path.abspath(os.path.expanduser(rest[0])) if rest else die("give a clip"))
    if cmd == "deliver": rest = [os.path.abspath(os.path.expanduser(rest[0] if rest else project + "/final"))]
    os.chdir(project); os.makedirs("qa", exist_ok=True)
    if cmd in ("listen", "cut", "build", "check", "render", "verify"): globals()[cmd]()
    elif cmd == "snap": t = [float(x) for x in rest[0].split(",")]; tile(many(t, "snap"), "qa/snap.jpg", min(5, len(t)), 400 if len(t) > 3 else 540, [f"{x:.2f}" for x in t])
    elif cmd == "strip": t = float(rest[0]); n = int(rest[1]) if len(rest) > 1 else 20; k = round(t / F); q = [i for i in range(k - n // 4, k - n // 4 + n) if i >= 0]; tile(many([i * F + .004 for i in q], f"strip{t:.2f}_"), f"qa/strip_{t:.2f}.jpg", 10, 200, q)
    elif cmd == "sheet": D = load("plan.json")["dur"]; t = [x / 2 + .2 for x in range(int((D - .25) * 2))]; tile(many(t, "sheet"), "qa/sheet.jpg", 10, 200, [f"{x:.1f}" for x in t])
    elif cmd == "deliver": deliver(rest[0])
    else: print(__doc__)


main()
