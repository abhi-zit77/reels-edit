#!/usr/bin/env python3
"""Gradient backdrop explainer: every step, one command each.

  backdrop new <project> CLIP [--audio FILE]   make a project from a talking clip (only read); a bare name goes in ~/reels
  backdrop listen <project>                    word times -> transcript.txt; then write "takes" in film.json
  backdrop cut <project>                       cut, frame, grade; prints when each word is said in film seconds
  backdrop matte <project>                     head and mic cutout -> qa/matte.jpg (heavy, takes its turn)
  backdrop build <project>                     runs film.py -> index.html
  backdrop check <project>                     renderer check, words outside the safe area, words on the face
  backdrop snap <project> t1,t2,...            stills -> qa/snap.jpg
  backdrop sheet <project>                     the whole film in stills -> qa/sheet.jpg
  backdrop render <project>                    240 fps, real motion blur, 29.97 fps, -14 LUFS -> renders/final.mp4 (heavy)
  backdrop sound <project>                     only the sound changed: build, then remix it under the finished picture (seconds)
  backdrop verify <project>                    words heard, length, loudness, black frames, a strip of every change
  backdrop deliver <project> [folder]          final and a phone preview -> that folder (default: final/), never replacing a file
"""
from pathlib import Path
import glob, json, os, re, shutil, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor
os.environ.update(GLOG_minloglevel="3", TF_CPP_MIN_LOG_LEVEL="3")
SK = os.path.dirname(os.path.dirname(os.path.realpath(__file__))); sys.path[:0] = [f"{SK}/tools", f"{SK}/engine"]; sys.dont_write_bytecode = True
import footage as fo
from footage import F, ff, lufs
HFV = "0.10.41"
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
def load(p): return json.load(open(p))


def hf():
    if os.name == "nt":
        from reels_runtime import hyperframes_command
        return hyperframes_command(f"hyperframes@{HFV}")
    for i in range(2):
        for p in glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/hyperframes/package.json")):
            if load(p).get("version") == HFV: return ["node", os.path.join(os.path.dirname(p), "bin", "hyperframes.mjs")]
        if not i: sp.run(["npx", "--yes", f"hyperframes@{HFV}", "--version"], capture_output=True)
    die(f"hyperframes {HFV} could not be installed")


def place(p):
    """A bare project name lands in $REELS_HOME (~/reels); anything with a slash is used as it is."""
    p = os.path.expanduser(p)
    return p if os.path.dirname(p) or "/" in p or p in (".", "..") else os.path.join(os.environ.get("REELS_HOME") or os.path.expanduser("~/reels"), p)


def new(project, a):
    clip = os.path.abspath(os.path.expanduser(a[0])); os.path.exists(clip) or die("not found: " + clip)
    os.path.exists(project + "/film.json") and die("that project already exists")
    for d in ("work", "qa", "renders", "assets/v", "assets/audio"): os.makedirs(f"{project}/{d}", exist_ok=True)
    for d in ("fonts", "logos"): shutil.copytree(f"{SK}/assets/{d}", f"{project}/assets/{d}", dirs_exist_ok=True)
    for f in glob.glob(f"{SK}/assets/sfx/*.wav"): shutil.copy(f, f"{project}/assets/audio/")
    shutil.copy(f"{SK}/starter/film.py", project)
    n = os.path.basename(os.path.abspath(project)); c = {"title": n, "clip": clip, "takes": [], "mic": [], "names_said": ""}
    if "--audio" in a: c["audio"] = os.path.abspath(os.path.expanduser(a[a.index("--audio") + 1]))
    json.dump(c, open(f"{project}/film.json", "w"), indent=1); json.dump({"id": n, "name": n}, open(f"{project}/meta.json", "w"))
    json.dump({"paths": {"assets": "assets"}, "authoringSkill": "hyperframes"}, open(f"{project}/hyperframes.json", "w")); print("made", os.path.abspath(project), "\nnext: backdrop listen")


def tile(im, o, cols, w):
    import cv2, numpy as np
    im = [cv2.imread(f) if isinstance(f, str) else f for f in im]; im = [cv2.resize(x, (w, round(x.shape[0] * w / x.shape[1])), interpolation=cv2.INTER_AREA) for x in im]
    while len(im) % cols: im.append(np.zeros_like(im[0]))
    os.makedirs(os.path.dirname(o), exist_ok=True); cv2.imwrite(o, np.vstack([np.hstack(im[i:i + cols]) for i in range(0, len(im), cols)]), [1, 88]); print("look at", os.path.abspath(o))


def stills(times, tag="s"):
    os.environ.get("BACKDROP_DRAFT") or os.path.exists("assets/v/head.webm") or die("no head layer yet: run matte first")
    """Four pages at a time: a long list comes back in a quarter of the time."""
    k = min(4, max(1, len(times) // 3)); Q = [times[i::k] for i in range(k)]; h = hf()
    def one(i):
        d = f"work/snap_{tag}{i}"; shutil.rmtree(d, ignore_errors=True)
        r = sp.run(h + ["snapshot", "--at", ",".join(f"{t:.3f}" for t in Q[i]), "--no-end", "-o", d], capture_output=True, text=True)
        fs = sorted(glob.glob(d + "/frame*.png"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", os.path.basename(p))])
        if len(fs) != len(Q[i]): die(f"{len(fs)} of {len(Q[i])} stills came back: {(r.stderr or r.stdout)[-500:]}")
        return fs
    with ThreadPoolExecutor(k) as ex: R = list(ex.map(one, range(k)))
    return [R[i % k][i // k] for i in range(len(times))]


def build(): sys.exit(sp.run([sys.executable, "-W", "ignore", "film.py"], env={**os.environ, "PYTHONPATH": f"{SK}/engine:{SK}/tools", "PYTHONDONTWRITEBYTECODE": "1"}).returncode)


BOX_JS = """<script>addEventListener('load',async()=>{await document.fonts.ready;const T=window.__timelines.main,o=[],step=1/12;
const vis=e=>{let q=e,a=1;while(q&&q.nodeType===1&&a>.05){a*=+getComputedStyle(q).opacity;q=q.parentElement}return a>.3};
for(let t=.02;t<END;t+=step){T.seek(t,false);for(const e of document.querySelectorAll('.cap span,#front svg.lk text,#world svg.lk text')){if(e.closest('mask'))continue;if(!vis(e))continue;const r=e.getBoundingClientRect(),w=e.closest('#world'),k=e.closest('.it')?.28:.17;o.push([+t.toFixed(2),e.textContent,Math.round(r.left),Math.round(r.top+r.height*k),Math.round(r.right),Math.round(r.bottom),w?1:0])}}
document.title='x';document.body.innerHTML='<pre id=out>'+JSON.stringify(o)+'</pre>'})</script>"""


def check():
    """The renderer's own check, then every word on screen measured 12 times a second against the safe area and the top of the head."""
    import tempfile
    def a(): return sp.run(hf() + ["check", "--json"], capture_output=True, text=True).stdout
    def b():
        open("work/_box.html", "w").write(re.sub(r"<(video|audio)[^>]*></\1>", "", open("index.html").read()).replace("assets/", "../assets/").replace("</body>", BOX_JS + "</body>"))
        with tempfile.TemporaryDirectory() as d:
            r = sp.run([os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"), "--headless=new", "--disable-gpu", "--allow-file-access-from-files", f"--user-data-dir={d}", "--window-size=1080,1920", "--virtual-time-budget=20000", "--dump-dom", Path("work/_box.html").resolve().as_uri()], capture_output=True, text=True, timeout=90).stdout
        m = re.search(r'<pre id="out">(.*?)</pre>', r, re.S); return json.loads(m.group(1).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")) if m else None
    with ThreadPoolExecutor(2) as ex: r, B = ex.submit(a), ex.submit(b); r, B = r.result(), B.result()
    d = json.loads(r[r.index("{"):]); E = []
    def walk(o):
        if isinstance(o, dict):
            if o.get("severity") == "error": E.append(f"{o.get('time', '')} {o.get('code')}: {o.get('message', '')[:140]} {o.get('selector', '')} / {o.get('containerSelector', '')} {o.get('text', '')}")
            [walk(q) for q in o.values()]
        elif isinstance(o, list): [walk(q) for q in o]
    walk(d); print("renderer:", "ok" if d.get("ok") else "NOT OK", *E, sep="\n  " if E else " ")
    if B is None: die("could not measure the words")
    c = load("work/cut.json")["plate"]; V = load("work/film.json")["views"]; vw = json.loads(re.search(r"VIEW=(\{.*?\}\}),FY", open("index.html").read()).group(1)); bad = {}
    for t, s, x0, y0, x1, y1, w in B:
        n = [q for a, q in V if a <= t + .01][-1]; v = vw[n]; cap = v["y"] + c["cap_top"] * v["s"]
        why = [m for m, k in (("outside x 100-980", x0 < 98 or x1 > 982), ("above y 270", y0 < 262 and y1 > 0), ("on the face or chest", not w and y1 - (y1 - y0) * .2 > cap + 6)) if k]
        if why and not w: bad.setdefault((s, ", ".join(why)), []).append((t, (x0, y0, x1, y1)))
    bad = {k: v for k, v in bad.items() if len(v) > 2}        # under a quarter second is a move, not a place
    for (s, why), L in bad.items(): print(f"  '{s}' {why}: {L[0][0]}-{L[-1][0]} s, at {L[len(L) // 2][1]}")
    print("words:", "all inside the safe area and clear of the speaker" if not bad else f"{len(bad)} to fix"); sys.exit(bool(bad) or not d.get("ok"))


def render():
    r = fo.heavy(*hf(), "render", "-o", "renders/master.mp4", "-f", "240000/1001", "-q", "delivery", "--skill=hyperframes", capture_output=True, text=True); m = "renders/master.mp4"
    if r.returncode or not os.path.exists(m): die("render failed " + (r.stderr or r.stdout)[-800:])
    g = -14 - lufs(m)[0]
    ff("-i", m, "-filter_complex", f"[0:v]tmix=frames=4:weights='1 1 1 1',select='eq(mod(n\\,8)\\,5)',setpts=N/(30000/1001)/TB,noise=alls=3:allf=t+u,format=yuv420p[v];[0:a]volume={g:.2f}dB,alimiter=limit=0.84:level=false[a]", "-map", "[v]", "-map", "[a]", "-r", "30000/1001",
       "-c:v", "libx264", "-crf", 17, "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p", *fo.CODE, "-c:a", "aac", "-b:a", "256k", "-ar", 48000, "-movflags", "+faststart", "renders/final.mp4")
    os.remove(m); print("renders/final.mp4", *lufs("renders/final.mp4"))


def sound():
    """Voice, effects (and music if the film asks for it) from index.html, mixed again under the picture that is already rendered."""
    A = re.findall(r'<audio id="\w+" src="([^"]+)" data-start="([\d.]+)" data-duration="([\d.]+)" data-volume="([\d.]+)"', open("index.html").read()); d = load("work/cut.json")["plate"]["dur"]
    g = "".join(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{u},volume={v},adelay={round(float(t) * 1000)}:all=1[a{i}];" for i, (_, t, u, v) in enumerate(A))
    ff(*sum((["-i", a[0]] for a in A), []), "-filter_complex", g + "".join(f"[a{i}]" for i in range(len(A))) + f"amix=inputs={len(A)}:normalize=0:duration=longest,apad,atrim=0:{d}[a]", "-map", "[a]", "-c:a", "pcm_f32le", "work/mix.wav")
    ff("-i", "renders/final.mp4", "-i", "work/mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"volume={-14 - lufs('work/mix.wav')[0]:.2f}dB,alimiter=limit=0.84:level=false", "-c:a", "aac", "-b:a", "256k", "-ar", 48000, "-movflags", "+faststart", "renders/new.mp4")
    os.replace("renders/new.mp4", "renders/final.mp4"); print("renders/final.mp4", len(A), "sounds", *lufs("renders/final.mp4"))


def hear():
    """What a listener hears, against what was said. Heavy: takes its turn."""
    import difflib

    norm = lambda s: re.sub(r"[^a-z0-9' ]", "", s.lower().replace("-", " ")).split()
    m = recipe_whisper(6); got = norm(" ".join(s.text for s in m.transcribe("renders/final.mp4", language=recipe_language(), initial_prompt=load("film.json").get("names_said") or None)[0])); want = norm(" ".join(w[0] for w in load("work/cut.json")["words"]))
    d = [f"'{' '.join(want[a:b])}' heard as '{' '.join(got[x:y])}'" for t, a, b, x, y in difflib.SequenceMatcher(None, want, got, autojunk=False).get_opcodes() if t != "equal"]
    print("every word heard" if not d else "word check: " + "; ".join(d))


def verify():
    import cv2
    f = "renders/final.mp4"; c = load("work/cut.json"); V = load("work/film.json")["views"]
    def black(): return sp.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vf", "scale=270:-2,blackdetect=d=0.03:pix_th=0.05", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr.count("black_start")
    def pics():
        cap = cv2.VideoCapture(f); L = []
        while True:
            ok, i = cap.read()
            if not ok: return L
            L.append(cv2.resize(i, (216, 384), interpolation=cv2.INTER_AREA))
    with ThreadPoolExecutor(3) as ex: b, d, e = ex.submit(black), ex.submit(lufs, f), ex.submit(pics); bl, (I, pk), L = b.result(), d.result(), e.result()
    print(f"{len(L)} frames (want {c['plate']['frames']}), {len(L) * F:.2f} s, {I} LUFS, peak {pk} dBFS, black stretches {bl}")
    S = sum((L[max(0, round(t / F) - 5):round(t / F) + 7] for t, _ in V if t > .3), []); S and tile(S, "qa/changes.jpg", 12, 150); tile(L[::12], "qa/final.jpg", 12, 180); print("the word check (one heavy job at a time):", flush=True)
    fo.heavy(sys.executable, "-W", "ignore", os.path.abspath(__file__), "hear", ".", env={**os.environ, "BACKDROP_TURN": "1"})


def main():
    a = sys.argv[1:]
    if len(a) < 2: return print(__doc__)
    cmd, project, rest = a[0], place(a[1]), a[2:]
    if cmd == "new": return new(project, rest)
    if cmd == "deliver": rest = [os.path.abspath(os.path.expanduser(rest[0] if rest else project + "/final"))]
    if cmd in ("listen", "matte", "hear") and not os.environ.get("BACKDROP_TURN"):        # heavy: one heavy job at a time on this Mac
        sys.exit(fo.heavy(sys.executable, "-W", "ignore", os.path.abspath(__file__), *a, env={**os.environ, "BACKDROP_TURN": "1"}).returncode)
    os.chdir(project); c = load("film.json"); c.update({k: os.path.expanduser(c[k]) for k in ("clip", "audio") if c.get(k)})
    if cmd in ("listen", "cut", "matte"): getattr(fo, cmd)(c)
    elif cmd in ("build", "check", "render", "verify", "hear", "sound"): globals()[cmd]()
    elif cmd == "snap": t = [float(x) for x in rest[0].split(",")]; tile(stills(t), "qa/snap.jpg", min(len(t), 5), 400)
    elif cmd == "sheet": d = load("work/cut.json")["plate"]["dur"]; n = round(d / .75); tile(stills([.1 + i * (d - .2) / (n - 1) for i in range(n)], "h"), "qa/sheet.jpg", 9, 216)
    elif cmd == "deliver":
        os.makedirs(rest[0], exist_ok=True); o = f"{rest[0]}/{c.get('name', c['title'])}.mp4"; os.path.exists(o) and die("already there, not replaced: " + o)
        shutil.copyfile("renders/final.mp4", o); ff("-i", o, "-vf", "scale=540:960", "-c:v", "libx264", "-crf", 24, "-preset", "fast", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", o[:-4] + " (preview).mp4"); print(o)
    else: print(__doc__)


main()
