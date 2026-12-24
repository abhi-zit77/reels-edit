#!/usr/bin/env python3
"""Dreamscape reel: every step, one command each.

  A project is a name (made in $REELS_HOME, default ~/reels) or a path to a folder.

  dream new <project> [voice.mp3]     make a project (the voice file is copied in, never changed)
  dream new <project> --example       the worked example, silent, with its own word times
  dream voice <project>               find each line of reel.json in the narration, cut in the pauses -> word times
  dream build <project>               write out/index.html, mix the sounds, warn about anything outside the safe area
  dream check <project>               renderer check, errors only
  dream snap <project> t1,t2,...      stills -> qa/snap.jpg
  dream sheet <project>               the whole reel in stills, plus every cut -> qa/sheet.jpg, qa/cuts.jpg
  dream render <project>              60 fps, real speed blur, -14 LUFS -> renders/<name>.mp4 (slow: run it in the background)
  dream verify <project>              words, length, loudness, black frames, strips of every cut
  dream deliver <project> [folder]    the final and a phone preview -> <project>/final, or that folder
  dream world <recipe> [--draft]      make a new landscape from assets/worlds/recipes/<recipe>.json
"""
import os
os.environ.update(GLOG_minloglevel="3", TF_CPP_MIN_LOG_LEVEL="3")
import glob, json, re, shutil, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor

SK = os.path.dirname(os.path.dirname(os.path.realpath(__file__))); FPS = 60; HFV = "0.10.41"; SR = 48000
SHARED = next((p for p in (os.path.join(os.path.dirname(SK), "reels-shared"), os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "reels-shared")) if os.path.isdir(p)), os.path.join(os.path.dirname(SK), "reels-shared"))      # sounds and music
CODE = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
# name: (file, loudness of its loudest 50 ms in dBFS, seconds from the file's start to the moment that must land on the action, extra filter)
SFX = {"hit": ("impact-2", -18, .02, "lowpass=f=170"), "whoosh": ("whoosh_soft", -24, .40, "highpass=f=350"), "swish": ("swish-1", -27, .10, "highpass=f=250"),
       "air": ("whoosh_soft", -36, .30, "highpass=f=1200"), "low": ("impact-1", -25, .02, "lowpass=f=240,afade=t=out:st=0.25:d=0.3,atrim=0:0.56"), "pop": ("pop-1", -28, .01, "anull"),
       "tick": ("tick-1", -32, .01, "anull"), "click": ("tick-2", -28, .01, "highpass=f=500"), "key": ("tick-2", -38, .008, "highpass=f=1400,atrim=0:0.06,afade=t=out:st=0.03:d=0.03"),
       "ding": ("ding-2", -29, .01, "anull"), "shutter": ("shutter", -32, .23, "anull")}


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
    if r.stderr.strip(): print(r.stderr.strip()[-600:], file=sys.stderr)
    if r.returncode: die("ffmpeg failed: " + " ".join(map(str, a))[:300])
def load(p, d=None): return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
def save(p, o, **k): json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, **k)
def cfg(): return load("reel.json") or die("no reel.json here; run `dream new` first")


def pcm(p, ch=1, af=None):
    import numpy as np
    r = sp.run(["ffmpeg", "-v", "error", "-i", p, *(["-af", af] if af else []), "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(r, np.float32); return x if ch == 1 else x.reshape(-1, ch)
def wav(p, x):
    x.astype("float32").tofile(p + ".f32"); ff("-f", "f32le", "-ar", SR, "-ac", 1 if x.ndim == 1 else x.shape[1], "-i", p + ".f32", "-c:a", "pcm_s24le", p); os.remove(p + ".f32")
def lufs(p):
    r = out("ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-").stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r)[-1]), float((re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r) or ["0"])[-1])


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


def where(p): return os.path.abspath(os.path.expanduser(p)) if os.path.dirname(p) or "/" in p or p.startswith(".") else os.path.join(os.environ.get("REELS_HOME") or os.path.expanduser("~/reels"), p)


def new(project, voice=None):
    project = where(project); example = voice == "--example"; voice = None if example else voice; frm = SK + ("/examples/cake-orders" if example else "/starter")
    if os.path.exists(project + "/reel.json"): die("that project already exists")
    if voice and not os.path.exists(os.path.expanduser(voice)): die("not found: " + voice)
    for d in ("assets/img", "assets/audio", "qa", "renders"): os.makedirs(f"{project}/{d}", exist_ok=True)
    slug = os.path.basename(os.path.abspath(project)); c = load(frm + "/reel.json"); c["title"] = slug
    if voice: v = "assets/audio/narration" + os.path.splitext(voice)[1]; shutil.copy(os.path.expanduser(voice), f"{project}/{v}"); c["voice"] = v; c["lines"] = []
    save(project + "/reel.json", c, indent=1); shutil.copy(frm + "/scenes.py", project + "/scenes.py")
    if not os.path.exists(project + "/.gitignore"): open(project + "/.gitignore", "w").write("reference/\nout/\nrenders/\nqa/\n__pycache__/\n")
    if example:
        import numpy as np
        V = load(frm + "/voice.json"); save(project + "/assets/audio/voice.json", V); wav(project + "/assets/audio/voice.wav", np.zeros(int(V["dur"] * SR), np.float32))
        return print("made", project, "\nnext: `dream build`, then `dream sheet`")
    print("made", project, "\nnext: write the lines you want into reel.json, run `dream voice`, then write scenes.py")


Z = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def voice():
    """Finds each line in the narration by its words, cuts in the middle of real pauses and joins the lines with the gap asked for."""
    import numpy as np
    c = cfg(); f = c.get("voice"); L = c.get("lines") or []
    if not L: die("reel.json has no lines yet")
    if not f:                                  # no narrator: silent reel, timed by hand ("lines": [["text", seconds], ...])
        t = 0; S = []; W = []
        for i, (s, d) in enumerate(L):
            w = s.split(); W += [[x, round(t + k * d / len(w), 3), round(t + (k + 1) * d / len(w), 3), i] for k, x in enumerate(w)]; S.append([round(t, 3), round(t + d, 3)]); t += d
        save("assets/audio/voice.json", {"dur": round(t, 3), "lines": S, "words": W}); wav("assets/audio/voice.wav", np.zeros(int(t * SR), np.float32)); return print("silent reel,", round(t, 2), "s")
    wf = os.path.splitext(f)[0] + ".words.json"
    if not os.path.exists(wf):

        seg, _ = recipe_whisper(8).transcribe(f, language=recipe_language(), word_timestamps=True, condition_on_previous_text=False, initial_prompt=c.get("names") or None)
        save(wf, [[w.word.strip(), round(w.start, 3), round(w.end, 3)] for s in seg for w in s.words])
    A = load(wf); x = pcm(f); hop = SR // 200; db = np.array([20 * np.log10(np.sqrt((x[i:i + hop] ** 2).mean()) + 1e-9) for i in range(0, len(x) - hop, hop)]); db -= np.percentile(db, 95)
    def gap_at(i):
        """the quietest moment between word i-1 and word i (word times are only good to about 0.1 s, so look from the middle of one to the middle of the next)"""
        if i == 0: return max(0, int(A[0][1] * 200) - 12), -99
        if i == len(A): return min(len(db) - 1, int(A[-1][2] * 200) + 30), -99
        lo, hi = int((A[i - 1][1] + 2 * A[i - 1][2]) / 3 * 200), int((A[i][1] * 2 + A[i][2]) / 3 * 200) + 1; w = db[lo:hi]; q = np.where(w <= max(-32, w.min() + 3))[0]
        return lo + int(q[len(q) // 2]), float(w.min())
    parts = []; S = []; W = []; t = 0; k = 0; said = [Z(a[0]) for a in A]
    for i, l in enumerate(L):
        s, gap = (l, c.get("gap", .12)) if isinstance(l, str) else (l[0], l[1]); want = [Z(w) for w in s.split() if Z(w)]
        m = next((j for j in list(range(k, len(A))) + list(range(0, k)) if said[j:j + len(want)] == want), None)
        if m is None: die(f"line {i} is not in the narration word for word: {s}\nheard: " + " ".join(a[0] for a in A))
        n = m + len(want); k = n; (p, dp), (q, dq) = gap_at(m), gap_at(n); a, b = p / 200, q / 200
        note = "" if max(dp, dq) < -22 else f"   <- cut in speech ({max(dp, dq):.0f} dB), keep this line joined to the one beside it"
        y = x[int(a * SR):int(b * SR)].copy(); n1, n2 = int(.006 * SR), int(.025 * SR); y[:n1] *= np.linspace(0, 1, n1); y[-n2:] *= np.linspace(1, 0, n2)
        S.append([round(t, 3), round(t + len(y) / SR, 3)]); W += [[g[0], round(max(t, t + g[1] - a), 3), round(t + g[2] - a, 3), i] for g in A[m:n]]
        parts += [y, np.zeros(int(gap * SR), np.float32)]; print(f"{i}  {S[-1][0]:6.2f} - {S[-1][1]:6.2f}  {s}{note}"); t += (len(y) + int(gap * SR)) / SR
    y = np.concatenate(parts); wav("assets/audio/v0.wav", y); g = -15 - lufs("assets/audio/v0.wav")[0]
    ff("-i", "assets/audio/v0.wav", "-af", f"equalizer=f=480:t=q:w=0.9:g=-2,highshelf=f=3800:g={c.get('crisp', 3)},volume={g:.2f}dB,alimiter=limit=0.8:attack=3:release=60:level=false", "-c:a", "pcm_s24le", "assets/audio/voice.wav"); os.remove("assets/audio/v0.wav")
    save("assets/audio/voice.json", {"dur": round(t, 3), "lines": S, "words": W}); print(f"speech {t:.2f} s\n" + " ".join(f"{w[0]}@{w[1]:.2f}" for w in W))


def mix(events, end, o):
    """Every sound on one track: put on its action by its own attack, slightly varied so repeats do not sound copied."""
    import numpy as np
    y = np.zeros((int((end + 3) * SR), 2)); src = {}; rng = np.random.default_rng(7)
    for n, (f, lv, lead, af) in SFX.items():
        x = pcm(f"{SHARED}/kit/sfx/{f}.wav", 2, af).astype(float); m = x.mean(1); k = int(.05 * SR); r = np.sqrt(np.convolve(m ** 2, np.ones(k) / k, "same").max()); src[n] = (x * 10 ** (lv / 20) / r, lead)
    last = {}
    for n, t, g in sorted(events, key=lambda e: e[1]):
        if t - last.get(n, -9) < .03: continue
        last[n] = t; x, lead = src[n]; v = 1 + rng.uniform(-.07, .07) * (n in ("key", "pop", "tick", "swish")); idx = np.arange(0, len(x) - 1, v); x = np.stack([np.interp(idx, np.arange(len(x)), x[:, i]) for i in (0, 1)], 1)
        g *= 1 + rng.uniform(-.2, .1) * (n == "key"); p = int((t - lead) * SR); x = x[max(0, -p):]; p = max(0, p); y[p:p + len(x)] += x[:len(y) - p] * g
    y = y[:int(end * SR)]; f = int(.05 * SR); y[-f:] *= np.linspace(1, 0, f)[:, None]; wav(o, np.clip(y, -.9, .9)); return len(events)


def bed(m, end, o):
    ff("-ss", m.get("from", 0), "-t", end + .2, "-i", os.path.expanduser(m["file"].replace("SHARED", SHARED)), "-ac", 2, "-ar", SR, "-af", f"afade=t=in:d={m.get('fade_in', .02)},afade=t=out:st={end - .7:.2f}:d=0.7", "-t", end, o + ".wav")
    g = m.get("lufs", -26) - lufs(o + ".wav")[0]; ff("-i", o + ".wav", "-af", f"volume={g:.2f}dB", "-c:a", "pcm_s24le", o); os.remove(o + ".wav")


def digits():
    """Two pictures of loose 0s and 1s on a 26.7 px pitch, thinned by soft noise. The reel swaps them every 0.2 s."""
    import cv2, numpy as np
    from PIL import Image, ImageDraw, ImageFont
    if os.path.exists(SK + "/assets/worlds/digits-b.png"): return
    f = ImageFont.truetype(SK + "/assets/fonts/JetBrainsMono-Regular.ttf", 21); r = np.random.default_rng(3); P = 32; W, Hh = 1296, 2304; nx, ny = W // P + 1, Hh // P + 1
    base = cv2.resize(cv2.GaussianBlur(r.random((ny, nx)).astype("float32"), (0, 0), 3.2), (nx, ny)); base = (base - base.min()) / np.ptp(base)
    for n in "ab":
        im = Image.new("RGBA", (W, Hh), (255, 255, 255, 0)); d = ImageDraw.Draw(im); keep = r.random((ny, nx))
        for j in range(ny):
            for i in range(nx):
                a = np.clip((base[j, i] - .30) * 2.4, 0, 1) * (1 if keep[j, i] > .22 else .25)
                if a > .05: d.text((i * P + 8, j * P + 4), "01"[int(r.random() < .5)], font=f, fill=(255, 255, 255, int(62 * a)))
        im.save(f"{SK}/assets/worlds/digits-{n}.png", optimize=True)


def scenes():
    sys.path[:0] = [os.getcwd(), SK + "/engine"]; sys.dont_write_bytecode = True
    import dream as D
    sys.modules["dream"] = D
    import scenes as S
    R = D.Reel(load("assets/audio/voice.json") or die("run `dream voice` first")); S.reel(R); return R


def safe(R):
    bad = 0
    for s in R.scenes:
        for e in s.els:
            if e.w * e.st["s"] > 1000 or e.gone or "cursor" in s.name: continue
            x, y = e.at(); w, h = e.w * e.st["s"] / 2, e.h * e.st["s"] / 2
            if x - w < 97 or x + w > 983 or y - h < 268 or y + h > 1592: bad += 1; print(f"  safe area: {e.id} in '{s.name}' rests at x {x - w:.0f}-{x + w:.0f}, y {y - h:.0f}-{y + h:.0f} (keep x 100-980, y 270-1590)")
    return bad


def build():
    c = cfg(); digits(); R = scenes(); END = round(R.end * FPS) / FPS; R.scenes[-1].b = END
    for p, n in zip(R.scenes, R.scenes[1:]):       # every scene lasts until the next one starts: no gap, no black frame
        n.a = round(n.a * FPS) / FPS - .002      # just before its frame, so rounding can never leave that frame empty
        if not n.reveal: p.b = n.a
    for k in range(round(END * FPS)):
        if not any(round(q.a, 4) <= k / FPS < round(q.a, 4) + round(q.b - q.a, 4) for q in R.scenes): die(f"frame {k} ({k / FPS:.3f} s) has no scene on it")
    shutil.rmtree("out", ignore_errors=True); os.makedirs("out/assets/worlds"); os.makedirs("out/renders")
    for d in ("fonts", "logos"): sp.run(["cp", "-Rc", f"{SK}/assets/{d}", f"out/assets/{d}"], check=True)
    for d in ("img", "audio"): sp.run(["cp", "-Rc", f"assets/{d}", f"out/assets/{d}"], check=True)
    B = [s.render() for s in R.scenes]; body = "".join(b[0] for b in B); js = "\n".join(b[1] for b in B)
    for n in set(re.findall(r"assets/worlds/([\w.-]+)", body)):
        p = next((p for p in (f"assets/worlds/{n}", f"{SK}/assets/worlds/{n}") if os.path.exists(p)), None) or die(f"no world called {n}; make it with `dream world`"); shutil.copy(p, "out/assets/worlds/")
    for a in set(re.findall(r'src="(assets/[^"]+)"', body)):
        if not os.path.exists("out/" + a): die("picture not found: " + a)
    n = mix(R.snd, END, "out/assets/audio/sfx.wav"); au = f'<audio id="vo" src="assets/audio/voice.wav" data-start="0" data-duration="{min(END, R.speech):.3f}" data-volume="1" data-track-index="10"></audio><audio id="sfx" src="assets/audio/sfx.wav" data-start="0" data-duration="{END:.3f}" data-volume="1" data-track-index="11"></audio>'
    if c.get("music"): bed(c["music"], END, "out/assets/audio/bed.wav"); au += f'<audio id="bed" src="assets/audio/bed.wav" data-start="0" data-duration="{END:.3f}" data-volume="1" data-track-index="12"></audio>'
    rd = lambda p: open(p, encoding="utf-8").read(); import scenes as S
    open("out/index.html", "w", encoding="utf-8").write(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1080, height=1920"><title>{c["title"]}</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{rd(SK + "/engine/dream.css")}{getattr(S, "CSS", "")}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{END:.4f}" data-width="1080" data-height="1920"><svg width="0" height="0" style="position:absolute"><defs id="defs"></defs></svg>
{body}{au}</div>
<script>{rd(SK + "/engine/dream.js")}
{js}
finish({END:.4f});</script></body></html>''')
    save("out/hyperframes.json", {"paths": {"assets": "assets"}, "authoringSkill": "hyperframes"}); save("out/meta.json", {"id": Z(c["title"]), "name": c["title"]})
    save("out/plan.json", {"end": END, "cuts": [round(s.a, 3) for s in R.scenes[1:]], "covers": [[s.reveal[2], s.reveal[2] + s.reveal[3]] for s in R.scenes if s.reveal], "scenes": [[s.name, round(s.a, 3), round(s.b, 3)] for s in R.scenes]})
    print(f"built {END:.2f} s, {len(R.scenes)} scenes, {n} sounds, {safe(R)} safe-area warnings"); [print(f"  {s.name:12} {s.a:6.2f} - {s.b:6.2f}  {s.world or 'cream'}") for s in R.scenes]


def check():
    h = hf(); nm = os.path.dirname(os.path.dirname(os.path.dirname(h[1]))); cov = load("out/plan.json")["covers"]
    with ThreadPoolExecutor(2) as ex:
        a = ex.submit(out, *h, "check", "--json", cwd="out"); b = ex.submit(out, "node", SK + "/tools/seek_test.mjs", nm, os.path.abspath("out")); r = a.result().stdout; seek = b.result()
    d = json.loads(r[r.index("{"):]); errs = []; warn = {}; skip = 0
    def walk(o):
        nonlocal skip
        if isinstance(o, dict):
            if o.get("severity") == "error":
                if o.get("code") == "text_occluded" and any(x - .05 <= o.get("time", -9) <= y + .05 for x, y in cov): skip += 1        # a circle opening over the old scene is meant to cover it
                else: errs.append(str(o)[:400])
            if o.get("severity") == "warning": k = o.get("code") or o.get("rule") or "?"; warn.setdefault(k, []).append(f"{o.get('time', '')}s {str(o.get('text') or o.get('selector') or o.get('message') or '')[:46]}")
            [walk(q) for q in o.values()]
        elif isinstance(o, list): [walk(q) for q in o]
    walk(d); print("renderer check:", "ok" if not errs else "NOT OK", f"({skip} covered words inside a circle reveal ignored)" if skip else "", *errs, sep="\n  " if errs else " ")
    for k in ("contrast_aa_failure", "container_overflow", "text_below_floor"):
        if k in warn: print(f"  look at {k}:", "; ".join(sorted(set(warn[k]))[:12]))
    print("  other warnings:", {k: len(v) for k, v in warn.items()}); print("frame check:", (seek.stdout or seek.stderr).strip()[-1500:])
    if "STARTER" in open("scenes.py").read(): print("note: scenes.py is still the starter")
    if errs or seek.returncode: sys.exit(1)


def stills(times, tag):
    o = f"out/snap_{tag}"; shutil.rmtree(o, ignore_errors=True); r = out(*hf(), "snapshot", "--at", ",".join(f"{t:.3f}" for t in times), "--no-end", "-o", f"snap_{tag}", cwd="out")
    fs = sorted(glob.glob(o + "/frame*.png"), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", os.path.basename(p))])
    if len(fs) != len(times): die(f"{len(fs)} of {len(times)} stills came back: {(r.stderr or r.stdout)[-400:]}")
    return fs


def many(times, tag):
    Q = [times[i:i + 8] for i in range(0, len(times), 8)]
    with ThreadPoolExecutor(3) as ex: return sum(ex.map(lambda q: stills(q[1], f"{tag}{q[0]}"), enumerate(Q)), [])


def tile(files, o, cols, w):
    import cv2, numpy as np
    im = [cv2.imread(f) if isinstance(f, str) else f for f in files]; im = [cv2.resize(x, (w, round(x.shape[0] * w / x.shape[1])), interpolation=cv2.INTER_AREA) for x in im]
    while len(im) % cols: im.append(np.zeros_like(im[0]))
    cv2.imwrite(o, np.vstack([np.hstack(im[i:i + cols]) for i in range(0, len(im), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 90]); print("look at", os.path.abspath(o))


def sheet():
    p = load("out/plan.json") or die("run `dream build` first"); E = p["end"]; n = max(16, round(E / .8)); T = [.4 + i * (E - .5) / (n - 1) for i in range(n)]
    C = [c + d for c in p["cuts"] for d in (-.4, -.2, -.05, .02, .12, .25, .45, .8) if c + d < E]
    tile(many(T, "s"), "qa/sheet.jpg", 8, 270); tile(many(C, "c"), "qa/cuts.jpg", 8, 200)


def name(): return re.sub(r"[^\w -]", "", cfg()["title"])


def render():
    r = out(*hf(), "render", "-o", "renders/master.mp4", "-f", FPS, "-q", "delivery", "--skill=hyperframes", cwd="out"); m = "out/renders/master.mp4"
    if r.returncode or not os.path.exists(m): die("render failed: " + (r.stderr or r.stdout)[-900:])
    a = "out/renders/a.wav"; ff("-i", m, "-vn", "-ar", SR, a); g = -14 - lufs(a)[0]
    for _ in range(3):                       # the limiter takes a little loudness back: measure and correct
        ff("-i", a, "-af", f"volume={g:.2f}dB,aresample=192000,alimiter=limit=0.84:attack=2:release=50:level=false,aresample=48000", "-c:a", "pcm_s24le", "out/renders/b.wav"); L = lufs("out/renders/b.wav")[0]
        if abs(L + 14) < .15: break
        g += -14 - L
    ff("-i", m, "-i", "out/renders/b.wav", "-map", "0:v", "-map", "1:a", "-vf", "noise=alls=2:allf=t+u,format=yuv420p", "-r", FPS, "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-profile:v", "high", *CODE, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", f"renders/{name()}.mp4")
    for f in (m, a, "out/renders/b.wav"): os.remove(f)
    print("done", os.path.abspath(f"renders/{name()}.mp4"))


def verify():
    import cv2, difflib

    f = f"renders/{name()}.mp4"; V = load("assets/audio/voice.json"); p = load("out/plan.json"); c = cfg()
    num = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten".split())}; N = lambda s: [num.get(w, w) for w in re.sub(r"[^a-z0-9' ]", "", s.lower().replace("-", " ")).split()]
    def heard():
        if not c.get("voice"): return ["silent reel: no words to check"]
        got = N(" ".join(s.text for s in recipe_whisper(6).transcribe(f, language=recipe_language(), initial_prompt=c.get("names") or None)[0])); want = N(" ".join(w[0] for w in V["words"]))
        return [f"word check: '{' '.join(want[a:b])}' heard as '{' '.join(got[x:y])}'" for t, a, b, x, y in difflib.SequenceMatcher(None, want, got, autojunk=False).get_opcodes() if t != "equal"] or ["every word heard, first to last"]
    def picture():
        cap = cv2.VideoCapture(f); fr = []
        while True:
            ok, i = cap.read()
            if not ok: return fr
            fr.append(cv2.resize(i, (162, 288), interpolation=cv2.INTER_AREA))
    with ThreadPoolExecutor(4) as ex:
        h, pic, lo, bl = ex.submit(heard), ex.submit(picture), ex.submit(lufs, f), ex.submit(lambda: out("ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vf", "blackdetect=d=0.03:pix_th=0.06", "-an", "-f", "null", "-").stderr.count("black_start"))
        fr = pic.result(); I, pk = lo.result(); want = round(p["end"] * FPS)
        import numpy as np
        df = [float(np.abs(a.astype(np.int16) - b).mean()) for a, b in zip(fr, fr[1:])]; odd = [i for i, x in enumerate(fr) if x.mean() < 6 or (0 < i < len(fr) - 1 and min(df[i - 1], df[i]) > 25)]
        if odd: print("  frames that flash (black, or unlike both neighbours):", [f"{i} ({i / FPS:.3f} s)" for i in odd[:12]])
        print(f"{len(fr) / FPS:.2f} s, {len(fr)} frames (want {want}), {I} LUFS, peak {pk} dBFS, black frames {bl.result()}"); [print("  ", x) for x in h.result()]
    tile([fr[max(0, min(len(fr) - 1, round(k * FPS) + d))] for k in p["cuts"] for d in (-24, -15, -9, -4, -1, 0, 2, 5, 9, 14, 20, 28, 40)], "qa/final_cuts.jpg", 13, 135)
    if len(fr) != want or abs(I + 14) > .6 or pk > -1 or bl.result() or odd: die("a number above is off")


def deliver(folder="final"):
    os.makedirs(folder, exist_ok=True); o = f"{folder}/{name()}.mp4"
    if os.path.exists(o): die("already there, not replaced: " + o)
    shutil.copyfile(f"renders/{name()}.mp4", o); ff("-i", o, "-vf", "scale=720:1280", "-r", 30, "-c:v", "libx264", "-crf", "23", "-preset", "fast", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f"{folder}/{name()} (preview).mp4"); print(o)


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] in ("help", "-h", "--help"): return print(__doc__)
    cmd, project, rest = a[0], a[1], a[2:]
    if cmd == "new": return new(project, *rest[:1])
    if cmd == "world": sys.exit(sp.run([sys.executable, SK + "/tools/world.py", project, *rest]).returncode)
    rest = [os.path.abspath(os.path.expanduser(r)) if cmd == "deliver" else r for r in rest]; os.chdir(where(project)); os.makedirs("qa", exist_ok=True)
    if cmd == "snap": return tile(many([float(x) for x in rest[0].split(",")], "one"), "qa/snap.jpg", min(len(rest[0].split(",")), 6), 432)
    if cmd == "deliver": return deliver(*rest[:1])
    f = {"voice": voice, "build": build, "check": check, "sheet": sheet, "render": render, "verify": verify}.get(cmd); f() if f else print(__doc__)


main()
