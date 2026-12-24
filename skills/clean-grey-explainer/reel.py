#!/usr/bin/env python3
"""clean-grey-explainer: a narrated 9:16 explainer reel in the clean grey style, built in code (HTML + GSAP) and
rendered with HyperFrames. SKILL.md is the runbook.

  python3 reel.py new <slug> [--example] [--size 1080x1920]   make ~/reels/<slug>/ from engine/
  python3 reel.py draft [wps]          time the words from script.txt alone (no audio), then build
  python3 reel.py words                the script's words with their index and time (scenes are timed with W[i])
  python3 reel.py build                code lines + loudness table -> film -> load it headless: errors and events
  python3 reel.py snap [t1,t2,...]     stills as one contact sheet (default: the moment each sentence finishes)
  python3 reel.py logo <slug> [...]    real brand logos (Simple Icons) into the run's assets/logos/<slug>.svg
  python3 reel.py icon <name> [...]    plain line icons (Lucide: laptop, user, save, git-branch ...) into assets/icons/
  python3 reel.py voice-tts            make the voice with the ElevenLabs API (your ELEVENLABS_API_KEY; costs credits)
  python3 reel.py voice <file>         use a voice take (any mp3/wav): trim pauses, time every word, rebuild
  python3 reel.py music [file] [--start S]   level a music bed under the voice (default: the bundled track)
  python3 reel.py sfx                  sound effects from what the picture does (pops, swishes, typing, scene changes)
  python3 reel.py plates               the film inside the film: cut this film's draft into its vid() clips and stills
  python3 reel.py render [--draft] [--fps N]   renders/<name>.mp4 (60 fps by default) or renders/draft.mp4
  python3 reel.py review               after a render: still/empty scan, last-word check, loudness, 7.5 fps motion sheets
  python3 reel.py deliver [--local]    <run>/final/ (and a copy in config.json deliver_dir, if set; --local skips that)
  python3 reel.py finish [--local]     build, music, sfx, plates, render, review, deliver: everything after the voice
  python3 reel.py doctor               check node, ffmpeg, python and HyperFrames on this machine

Every command takes --run <name or path> (default: the newest reel of this style in ~/reels). -h after a command prints this.
Reels live in $REELS_HOME (default ~/reels).
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import datetime, json, os, pathlib, re, shutil, subprocess, sys, urllib.request

REPO = pathlib.Path(__file__).resolve().parent
CFG = json.load(open(REPO / "config.json"))
STYLE = "clean-grey-explainer"
ENGINE = REPO / "engine"
RUNS = pathlib.Path(os.environ.get("REELS_HOME", os.path.expanduser("~/reels"))).expanduser().resolve()
EXAMPLE = REPO / "examples" / "video-as-code"
VENV = pathlib.Path(os.environ.get("REELS_PY") or "~/.cache/reels-edit/venv/bin/python").expanduser()
PY = str(VENV) if VENV.exists() else (sys.executable or "python3")
sys.stdout.reconfigure(line_buffering=True)


def die(msg): print("!!", msg); sys.exit(1)


def show(p):
    """a path the way people write it: ~/reels/..."""
    p, home = str(p), os.path.expanduser("~")
    return "~" + p[len(home):] if p.startswith(home + os.sep) else p


def sh(cmd, cwd, check=True, quiet=False):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, text=True, capture_output=quiet)
    if check and r.returncode != 0:
        if quiet: print((r.stdout or "")[-3000:], (r.stderr or "")[-3000:])
        die(f"failed: {' '.join(map(str, cmd))}")
    return r


def opt(args, name, default=None, flag=False):
    if name in args:
        i = args.index(name)
        if flag: args.pop(i); return True
        if i + 1 >= len(args): die(f"{name} needs a value")
        v = args[i + 1]; del args[i:i + 2]; return v
    return False if flag else default


def run_dir(args):
    name = opt(args, "--run")
    if name:
        p = pathlib.Path(name)
        if not p.is_absolute(): p = RUNS / name if (RUNS / name).exists() else (pathlib.Path.cwd() / name)
        if not (p / "project.json").exists(): die(f"no run at {p}")
        return p.resolve()
    def mine(d):
        try: return json.load(open(d / "project.json")).get("style") == STYLE
        except (OSError, ValueError, AttributeError): return False
    runs = sorted([d for d in RUNS.glob("*") if mine(d)], key=lambda d: d.stat().st_mtime)
    if not runs: die(f"no {STYLE} reel in {show(RUNS)} yet: python3 reel.py new <slug>")
    return runs[-1]


def pj(d, **set_):
    f = d / "project.json"; j = json.load(open(f))
    if set_: j.update(set_); json.dump(j, open(f, "w"), indent=2)
    return j


def hf(d): return pj(d).get("hyperframes") or CFG.get("hyperframes") or "hyperframes"
def has_voice(d): return (d / "assets" / "audio" / "vo.wav").exists()
def words(d):
    f = d / "work" / "words.json"
    if not f.exists(): die("no word timings yet: python3 reel.py draft (or voice <file>)")
    return json.load(open(f))
def dur(d): return round(words(d)[-1][2] + pj(d)["tail"], 1)
def tool(d, name, *a, check=True): return sh([PY, d / "tools" / name, *a], d, check=check)
def src(d, name, *a, check=True): return sh([PY, d / "src" / name, *a], d, check=check)


# ------------------------------------------------------------------ new
def cmd_new(args):
    example = opt(args, "--example", flag=True); size = opt(args, "--size")
    if not args: die("usage: reel.py new <slug> [--example] [--size 1080x1920]")
    slug = re.sub(r"[^a-z0-9-]+", "-", args[0].lower()).strip("-") or "reel"
    d = RUNS / slug
    if d.exists(): die(f"{show(d)} already exists")
    shutil.copytree(ENGINE, d, ignore=shutil.ignore_patterns("sfx", "music", "work", "renders", "compositions", "node_modules", ".hyperframes", "__pycache__", "._*", ".DS_Store"))
    for sub in ("work", "renders", "assets/audio"): (d / sub).mkdir(parents=True, exist_ok=True)
    rel = lambda p: str(REPO / p)
    W, H = (int(v) for v in size.lower().split("x")) if size else CFG["size"]
    pj(d, name=slug, size=[W, H], tail=CFG["tail"], handle=CFG["handle"], bio=CFG.get("bio", ""), hyperframes=CFG.get("hyperframes", "hyperframes"),
       music_source=rel(CFG["music"]["default"]), music_bed=CFG["music"]["bed"], sfx_library=rel("engine/assets/sfx"))
    if example:
        shutil.copy(EXAMPLE / "script.txt", d / "script.txt"); shutil.copy(EXAMPLE / "words.json", d / "work" / "words.json")
        shutil.copy(EXAMPLE / "caption.txt", d / "caption.txt")
        (d / "title.txt").write_text((EXAMPLE / "title.txt").read_text())
        for f in sorted((EXAMPLE / "scenes").glob("*.js")): shutil.copy(f, d / "src" / "scenes" / f.name)
        rebuild(d)
        print(f"""made {show(d)} with the example film, timed and built (no voice yet).
look at it:      python3 reel.py build --run {d.name}   then   python3 reel.py snap --run {d.name}
a free test voice on a Mac:   say -o {show(d)}/work/vo.aiff -f {show(d)}/script.txt
                              python3 reel.py voice work/vo.aiff --run {d.name}
then the whole film:          python3 reel.py finish --run {d.name}""")
    else:
        (d / "script.txt").write_text(""); (d / "title.txt").write_text(""); (d / "caption.txt").write_text("")
        print(f"made {show(d)}\nnext: write script.txt (docs/script.md), then python3 reel.py draft")


# ------------------------------------------------------------------ timing and voice
def rebuild(d):
    tool(d, "gen_code.py"); tool(d, "gen_amp.py"); src(d, "build.py")


def cmd_draft(args):
    d = run_dir(args)
    if not (d / "script.txt").read_text().split(): die("script.txt is empty")
    wps = args[0] if args else str(CFG["words_per_second"])
    src(d, "voice.py", "--draft", wps); rebuild(d)
    n = len((d / "script.txt").read_text().split()); lo, hi = CFG["script_words"]
    if not lo <= n <= hi: print(f"   note: {n} words; this style is made for {lo}-{hi} (about {lo / CFG['words_per_second']:.0f}-{hi / CFG['words_per_second']:.0f} s)")


def cmd_words(args):
    d = run_dir(args); w = words(d); i = 0
    for ln in (d / "script.txt").read_text().splitlines():
        k = len(ln.split())
        if not k: continue
        print("  ".join(f"{j}:{w[j][0]}@{w[j][1]}" for j in range(i, min(i + k, len(w))))); i += k


def tts_text(d):
    say = CFG["voice"].get("say_as", {}); out = []
    for t in (d / "script.txt").read_text().split():
        core = re.sub(r"[^\w'’-]", "", t)
        if core in say: t = t.replace(core, say[core])
        elif len(core) > 2 and core.isupper() and core.isalpha(): t = t.replace(core, core.lower())   # a keyword in capitals is said, not spelled
        out.append(t)
    return " ".join(out)


def cmd_voice_tts(args):
    d = run_dir(args); v = CFG["voice"]["elevenlabs"]; key = os.environ.get("ELEVENLABS_API_KEY")
    if not key: die("set ELEVENLABS_API_KEY (or use any recorded take: docs/voice.md)")
    if not v.get("voice_id"): die("set config.json voice.elevenlabs.voice_id to the ElevenLabs voice to use")
    body = json.dumps({"text": tts_text(d), "model_id": v["model_id"], "voice_settings": {"stability": v["stability"], "similarity_boost": v["similarity_boost"]}}).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{v['voice_id']}?output_format=mp3_44100_128", data=body,
                                 headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r: audio = r.read()
    except urllib.error.HTTPError as e: die(f"ElevenLabs said {e.code}: {e.read()[:400]!r}")
    f = d / "work" / "vo-tts.mp3"; f.write_bytes(audio); print(f"saved {show(f)} ({len(audio) // 1024} KB)")
    cmd_voice(["work/vo-tts.mp3", "--run", str(d)])


def cmd_voice(args):
    d = run_dir(args)
    if not args: die("usage: reel.py voice <file.mp3|wav>")
    f = pathlib.Path(args[0])
    for cand in (f, d / f, pathlib.Path.cwd() / f):
        if cand.exists(): f = cand.resolve(); break
    else: die(f"no file {args[0]}")
    dst = d / "work" / f.name
    if f != dst.resolve(): shutil.copy(f, dst)
    src(d, "voice.py", dst.name, *args[1:2]); rebuild(d)
    print("next: python3 reel.py build, then python3 reel.py finish")


# ------------------------------------------------------------------ build and look
def cmd_build(args):
    d = run_dir(args); rebuild(d)
    r = tool(d, "events.py", check=False)
    if r.returncode != 0: die("the film has a script error (above): fix the scene, then build again")


def cmd_snap(args):
    d = run_dir(args)
    if args: tool(d, "snap.py", "custom", args[0], *(args[1:3] or ["4", "300"])); return
    tool(d, "lastwords.py")


def cmd_logo(args):
    d = run_dir(args); color = opt(args, "--color")
    if not args: die("usage: reel.py logo <slug> [<slug> ...] [--color 2b2b2b]   (slugs as on simpleicons.org: notion, shopify, openai ...)")
    ld = d / "assets" / "logos"; ld.mkdir(parents=True, exist_ok=True); bad = []
    for slug in args:
        slug = slug.lower().strip(); f = ld / f"{slug}.svg"
        if f.exists() and not color: print(f"   {slug}: already in the run"); continue
        url = f"https://cdn.simpleicons.org/{slug}" + (f"/{color.lstrip('#')}" if color else "")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "clean-grey-explainer"}), timeout=30) as r: data = r.read()
            if b"<svg" not in data[:400]: raise ValueError("not an svg")
            f.write_bytes(data); print(f"   {slug}: saved assets/logos/{slug}.svg  (use: img(LG(\"{slug}.svg\"), 96))")
        except Exception as e: bad.append(slug); print(f"   {slug}: not found ({e})")
    if bad: print("!! not on Simple Icons: " + ", ".join(bad) + ". Get the brand's own SVG from its press or brand page, save it as "
                  f"{show(ld)}/<name>.svg, or draw a plain tile with its name. Never invent a logo.")


def cmd_icon(args):
    d = run_dir(args); color = "#" + (opt(args, "--color") or "2b2b2b").lstrip("#")
    if not args: die("usage: reel.py icon <name> [<name> ...] [--color 2b2b2b]   (names as on lucide.dev/icons: laptop, user, save, git-branch ...)")
    idir = d / "assets" / "icons"; idir.mkdir(parents=True, exist_ok=True); bad = []
    for name in args:
        name = name.lower().strip(); f = idir / f"{name}.svg"
        try:
            url = f"https://cdn.jsdelivr.net/npm/lucide-static@latest/icons/{name}.svg"
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "clean-grey-explainer"}), timeout=30) as r: data = r.read().decode()
            if "<svg" not in data: raise ValueError("not an svg")
            f.write_text(data.replace("currentColor", color)); print(f"   {name}: saved assets/icons/{name}.svg  (use: img(IC(\"{name}.svg\"), 120))")
        except Exception as e: bad.append(name); print(f"   {name}: not found ({e})")
    if bad: print("!! not in Lucide: " + ", ".join(bad) + ". Search lucide.dev/icons for the right name, or draw it with svg().")


# ------------------------------------------------------------------ sound
def cmd_music(args):
    d = run_dir(args); start = opt(args, "--start")
    if args:
        f = pathlib.Path(args[0]).expanduser()
        if not f.is_absolute(): f = (pathlib.Path.cwd() / f) if (pathlib.Path.cwd() / f).exists() else d / f
        if not f.exists(): die(f"no file {args[0]}")
        dst = d / "work" / ("music-src" + f.suffix.lower())
        if f.resolve() != dst.resolve(): shutil.copy(f, dst)
        pj(d, music_source=f"work/{dst.name}", music_start=float(start or 0))
    elif start is not None: pj(d, music_start=float(start))
    if not pj(d).get("music_source"): pj(d, music_source=str(REPO / CFG["music"]["default"]))
    src(d, "music.py")
    if (d / "assets" / "audio" / "music.wav").exists(): tool(d, "even_music.py", str(CFG["music"].get("under_loud_db", 5.5)))
    src(d, "build.py")


def cmd_sfx(args):
    d = run_dir(args)
    if not (d / "work" / "events.json").exists() or (d / "work" / "events.json").stat().st_mtime < (d / "compositions" / "film.html").stat().st_mtime:
        r = tool(d, "events.py", check=False)
        if r.returncode != 0: die("fix the script error first")
    src(d, "mix_sfx.py"); src(d, "build.py")


def cmd_plates(args):
    d = run_dir(args); reuse = opt(args, "--reuse", flag=True)
    rebuild(d); r = tool(d, "events.py", check=False)
    if r.returncode != 0: die("fix the script error first")
    tool(d, "plates.py", *(["--reuse"] if reuse else []))


# ------------------------------------------------------------------ render, review, deliver
def cmd_render(args):
    d = run_dir(args); draft = opt(args, "--draft", flag=True); fps = opt(args, "--fps", str(CFG.get("render_fps", 60)))
    name = pj(d)["name"]; out = d / "renders" / ("draft.mp4" if draft else f"{name}.mp4")
    cmd = [*hf_argv(hf(d)), "render", "-q", "draft" if draft else "high", "-o", out] + ([] if draft else ["--fps", fps])
    print("rendering", show(out), "...")
    log = d / "work" / "render.log"
    with open(log, "w") as fh: r = subprocess.run([str(c) for c in cmd], cwd=d, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0 or not out.exists(): print(log.read_text()[-3000:]); die("render failed (docs/troubleshooting.md)")
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout.strip()
    print(f"rendered {show(out)}  ({p.replace(',', ' s, ')} bytes)")


def latest_render(d):
    name = pj(d)["name"]; f = d / "renders" / f"{name}.mp4"
    return f if f.exists() else (d / "renders" / "draft.mp4" if (d / "renders" / "draft.mp4").exists() else None)


def cmd_review(args):
    d = run_dir(args); f = latest_render(d)
    if not f: die("render first")
    print(f"review of {show(f)}")
    tool(d, "deadair.py", f, check=False); tool(d, "lastwords.py", check=False); tool(d, "levels.py", f, check=False)
    L = dur(d); k = 0; t = 0.0
    for old in (d / "work" / "snap").glob("m[0-9]*.jpg"): old.unlink()
    while L - t > 0.4:
        span = 9.6 if L - t > 9.6 + 1.6 else L - t      # a short leftover joins the last sheet
        tool(d, "strips.py", f, f"m{k}", f"{t:.1f}", f"{span:.1f}", "7.5", "12", "150", check=False); k += 1; t += span
    print(f"read every sheet: {show(d)}/work/snap/m0.jpg ... m{k - 1}.jpg (one row = 1.6 s), and lastwords.jpg")


def cmd_deliver(args):
    local = opt(args, "--local", flag=True); d = run_dir(args); name = pj(d)["name"]; f = d / "renders" / f"{name}.mp4"
    if not f.exists(): die("render the final first: python3 reel.py render")
    title = ((d / "title.txt").read_text().strip() if (d / "title.txt").exists() else "") or name
    cap = (d / "caption.txt").read_text().strip() if (d / "caption.txt").exists() else ""
    o = d / "final"; o.mkdir(parents=True, exist_ok=True)
    shutil.copy(f, o / f"{name}.mp4"); (o / "caption.txt").write_text(cap + "\n")
    lic = d / "LICENSES.txt"
    if lic.exists(): shutil.copy(lic, o / "LICENSES.txt")
    meta = {"title": title, "run": d.name, "seconds": dur(d), "words": len(words(d)), "voice": "real" if has_voice(d) else "none",
            "made": datetime.datetime.now().isoformat(timespec="seconds")}
    json.dump(meta, open(o / "meta.json", "w"), indent=1)
    print(f"delivered {show(o)}/{name}.mp4")
    dd = pathlib.Path(CFG.get("deliver_dir") or "").expanduser()
    if CFG.get("deliver_dir") and dd.is_dir() and not local:
        # one folder per reel, "<date> - <title>", holding only the final video and its caption; delivering the same
        # title again replaces its video
        safe = re.sub(r'[\\/:*?"<>|]+', "", title)
        same = [p for p in dd.iterdir() if p.is_dir() and re.sub(r"^\d{4}-\d\d-\d\d - ", "", p.name) == safe]
        e = same[0] if same else dd / f"{datetime.date.today().isoformat()} - {safe}"
        e.mkdir(exist_ok=True)
        shutil.copy(f, e / f"{safe}.mp4"); (e / f"{safe} - caption.txt").write_text(cap + "\n")
        print(f"   and {e}/{safe}.mp4")


def cmd_finish(args):
    local = opt(args, "--local", flag=True); d = run_dir(args); a = ["--run", str(d)]
    if not has_voice(d): die("no voice yet (voice <file> or voice-tts): never render without the voice")
    cmd_build(list(a))
    if not (d / "assets" / "audio" / "music.wav").exists(): cmd_music(list(a))
    cmd_sfx(list(a)); cmd_plates(list(a)); cmd_sfx(list(a))
    cmd_render(list(a)); cmd_review(list(a)); cmd_deliver(list(a) + (["--local"] if local else []))


def cmd_doctor(args):
    ok = True
    def chk(label, cmd):
        nonlocal ok
        try: r = subprocess.run(cmd, capture_output=True, text=True, timeout=180); good = r.returncode == 0; out = (r.stdout or r.stderr).strip().splitlines()[:1]
        except Exception as e: good, out = False, [str(e)]
        ok &= good; print(("ok  " if good else "!!  ") + label + (": " + out[0] if out else ""))
    chk("python numpy", [PY, "-c", "import numpy; print(numpy.__version__)"])
    chk("ffmpeg", ["ffmpeg", "-version"]); chk("ffprobe", ["ffprobe", "-version"])
    chk("node", ["node", "--version"]); chk("hyperframes", [*hf_argv(CFG.get("hyperframes", "hyperframes")), "--version"])
    r = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True)
    if "libx264" not in r.stdout: ok = False; print("!!  ffmpeg has no libx264 encoder")
    print("all good" if ok else "fix the lines marked !! (docs/troubleshooting.md)")


CMDS = {"new": cmd_new, "draft": cmd_draft, "words": cmd_words, "build": cmd_build, "snap": cmd_snap, "logo": cmd_logo, "icon": cmd_icon, 
        "voice-tts": cmd_voice_tts, "voice": cmd_voice, "music": cmd_music, "sfx": cmd_sfx, "plates": cmd_plates, "render": cmd_render,
        "review": cmd_review, "deliver": cmd_deliver, "finish": cmd_finish, "doctor": cmd_doctor}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in CMDS or {"-h", "--help"} & set(sys.argv[2:]): print(__doc__); sys.exit(0 if len(sys.argv) < 2 or sys.argv[1] in CMDS else 1)
    CMDS[sys.argv[1]](sys.argv[2:])
