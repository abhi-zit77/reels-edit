"""Start and build a faceless b-roll reel. Projects live in $REELS_HOME/<name> (default ~/reels/<name>), or give a folder path.

    make.py new <name> [--kind listicle|desk] [--broll clip.mp4]
        listicle: a numbered list over one b-roll shot, with web pages in a card. Edit spec.json.
        desk:     a monitor and a laptop drawn over blurred b-roll, playing three clips. Edit index.html and loops/.
        Without --broll a drawn stand-in (soft lamps out of focus) plays, so it always runs.
    make.py narration <name> voice.wav
        listicle: finds the words you say for each part ("say" of each item and "cta_say" in spec.json) and sets the cuts there
        desk:     lays the voice under the scene and makes it as long as the voice
    make.py shots <name> [--again]      listicle: draw or capture the page pictures that are missing (--again: all of them)
    make.py loops <name> [--again]      desk: render the clips that are missing on the monitor
    make.py build <name>                everything, then final/final.mp4 at -14 LUFS (silent if there is no sound)
    make.py sheet <name>                qa/sheet.jpg: 24 frames, and qa/cuts.jpg: 0.6 s round every cut (listicle)
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import argparse, json, os, pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHARED = next((p for p in (ROOT.parent / "reels-shared", pathlib.Path.home() / ".claude/skills/reels-shared") if p.exists()), ROOT.parent / "reels-shared")
HFV = "0.10.41"
sys.path.insert(0, str(ROOT / "tools"))


def run(*c, **k): return subprocess.run([str(x) for x in c], check=True, **k)


def ff(*c): run("ffmpeg", "-v", "error", "-y", *c)


def length(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, check=True).stdout)


def lufs(f):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"^\s+I:\s+(-?[\d.]+)", e, re.M); return float(m[-1]) if m else -70.0


def npx(*c, cwd): run(*hf_argv(f"hyperframes@{HFV}"), *c, cwd=cwd)


def standin(out, secs=16):
    """soft lamps out of focus, drifting: a placeholder until there is real footage"""
    import numpy as np
    W, H, n = 270, 480, secs * 30; g = np.random.default_rng(4); y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.stack([30 + 26 * y / H, 26 + 14 * y / H, 34 - 8 * y / H], 2); L = [(g.uniform(0, W), g.uniform(40, H - 60), g.uniform(16, 44), g.uniform(.12, .4), g.uniform(0, 6.28), c) for c in ((255, 176, 92), (255, 206, 150), (120, 150, 210)) * 5]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-vf", "scale=1080:1920:flags=bicubic,gblur=sigma=9,noise=alls=5:allf=t", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    for f in range(n):
        a = 2 * np.pi * f / n; im = base.copy()
        for cx, cy, r, v, ph, c in L:
            d = np.hypot(x - cx - 9 * np.sin(a + ph), y - cy - 6 * np.cos(a + ph)); im += (np.clip((r - d) / 5, 0, 1) * v * (.85 + .15 * np.sin(2 * a + ph)))[..., None] * np.array(c, np.float32)
        p.stdin.write(im.clip(0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()


def needs(folder):
    """copy into a page's folder the shared files it names (fonts, motion script, tile, logos)"""
    for f in set(re.findall(r"assets/(?:fonts/|logos/)?[\w.-]*", (folder / "index.html").read_text())):
        src, dst = ROOT / f, folder / f
        if src.is_dir(): shutil.copytree(src, dst, dirs_exist_ok=True)
        elif src.is_file(): dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, dst)


def new(d, kind, broll):
    if d.exists(): sys.exit(f"{d} exists already")
    shutil.copytree(ROOT / "starters" / kind, d)
    for x in ("assets", "work", "qa", "final"): (d / x).mkdir(exist_ok=True)
    if kind == "listicle": (d / "shots").mkdir(); shutil.copytree(ROOT / "assets" / "fonts", d / "assets" / "fonts")
    else:
        (d / "assets" / "media").mkdir(); needs(d); shutil.copytree(ROOT / "starters" / "loops", d / "loops")
        for l in (d / "loops").iterdir(): needs(l)
    if broll: ff("-i", broll, "-an", "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", d / "assets" / "broll.mp4")
    else: standin(d / "assets" / "broll.mp4")
    print(f"{d}\nedit {'spec.json' if kind == 'listicle' else 'index.html and loops/'}, then: make.py build {d.name}")


def words(d):
    out = d / "work" / "words.json"; run(sys.executable, SHARED / "tools" / "transcribe.py", d / "work" / "narration.wav", "-o", out)
    return json.loads(out.read_text())


def narration(d, clip):
    (d / "work").mkdir(exist_ok=True); ff("-i", clip, "-vn", "-ar", 48000, "-ac", 2, d / "work" / "narration.wav"); sp = d / "spec.json"
    if not sp.exists(): return print("voice added. The scene will be as long as it needs")
    S = json.loads(sp.read_text()); H = words(d); norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower().replace("-", " ")).split(); W = [(w, h["s"]) for h in H for w in norm(h["w"])]
    print("  ".join(f'{h["w"]}@{h["s"]:.2f}' for h in H)); S["narration"] = "work/narration.wav"; S["end"] = round(H[-1]["e"] + .8, 2); cuts, at, lost = [], 0, []
    for say in [i.get("say", "") for i in S["items"]] + [S.get("cta_say", "")]:
        k = norm(say); hit = next((i for i in range(at, len(W) - len(k) + 1) if k and [w for w, _ in W[i:i + len(k)]] == k), None)
        if hit is None: lost.append(say or "(empty)"); cuts.append(None)
        else: cuts.append(round(max(.3, W[hit][1] - .12), 3)); at = hit + len(k)
    if lost: print("\nNot heard word for word:", "; ".join(lost), "\nThe cuts were left alone. Fix the \"say\" lines (or set \"cuts\" by hand from the times above) and run narration again")
    else: S["cuts"] = cuts; print("\ncuts", cuts, "end", S["end"])
    sp.write_text(json.dumps(S, indent=1, ensure_ascii=False) + "\n")


def shots(d, again=False):
    S = json.loads((d / "spec.json").read_text()); jobs = []
    for it in S["items"]:
        o = d / it["shot"]; o.parent.mkdir(exist_ok=True)
        if o.exists() and not again: continue
        if it.get("page"): jobs.append(dict(html=str(d / it["page"]), out=str(o), w=412, h=1400, scale=3, solid=True))
        elif it.get("url"): run("node", ROOT / "tools" / "capture.mjs", o, it["url"], it.get("scheme", "dark"))
        else: sys.exit(f'{o} is missing: add the picture, or a "page" or "url" to make it from')
    if jobs: j = d / "work" / "shots.json"; j.write_text(json.dumps(jobs)); run("node", ROOT / "tools" / "shots.mjs", j)


def loops(d, again=False):
    M = d / "assets" / "media"; M.mkdir(parents=True, exist_ok=True)
    for n in re.findall(r"panel_(\w+)\.mp4", (d / "index.html").read_text()):
        o = M / f"panel_{n}.mp4"
        if o.exists() and not again: continue
        src = d / "loops" / n
        if not src.exists(): sys.exit(f"{o} is missing: put a 9:16 clip there, or a scene in {src}")
        npx("render", ".", "-o", "out.mp4", "-f", "30", "-q", "delivery", "--quiet", cwd=src)
        ff("-i", src / "out.mp4", "-an", "-vf", "scale=520:-2:flags=lanczos,crop=520:924,setsar=1", "-c:v", "libx264", "-crf", "15", "-g", 15, "-pix_fmt", "yuv420p", o)


def sound(d, end, S):
    """work/mix.wav: the voice, the music 12 LU under it (or alone), levelled to -14 LUFS under a limiter; silence if neither"""
    nar = d / S["narration"] if S.get("narration") else d / "work" / "narration.wav"; mus = S.get("music") or ""; mix = d / "work" / "mix.wav"; w = d / "work"
    if mus: mus = d / mus if (d / mus).is_file() else pathlib.Path(mus) if pathlib.Path(mus).is_file() else SHARED / "kit" / "music" / f"bed-{mus}.wav"
    if mus and not mus.exists(): sys.exit(f"no such music: {S['music']}")
    has = nar.is_file(); I = []; F = []
    if has: I += ["-i", nar]; F.append(f"[0]volume={-15 - lufs(nar):.2f}dB,apad[v]")
    if mus: I += ["-stream_loop", -1, "-ss", S.get("music_start", 0), "-i", mus]; F.append(f"[{int(has)}]volume={(-15 + S.get('music_db', -12) if has else -15) - lufs(mus):.2f}dB,afade=t=out:st={end - 1.1:.2f}:d=1.1[m]")
    if not I: ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", end, mix); return
    F.append("[v][m]amix=inputs=2:duration=longest:normalize=0[o]" if has and mus else f"[{'v' if has else 'm'}]anull[o]")
    ff(*I, "-filter_complex", ";".join(F), "-map", "[o]", "-t", end, "-ar", 48000, "-ac", 2, w / "raw.wav"); g = 0
    for _ in range(3): g += -14 - (lufs(mix) if _ else lufs(w / "raw.wav")); ff("-i", w / "raw.wav", "-af", f"volume={g:.2f}dB,alimiter=limit=0.8:attack=2:release=60:level=false", mix)
    (w / "raw.wav").unlink()


def build(d):
    out = d / "final" / "final.mp4"; sp = d / "spec.json"; out.parent.mkdir(exist_ok=True); (d / "work").mkdir(exist_ok=True)
    if sp.exists():
        import listicle
        S = json.loads(sp.read_text()); n = len(S["items"])
        if len(S["cuts"]) != n + 1 or sorted(S["cuts"] + [S["end"]]) != S["cuts"] + [S["end"]]: sys.exit(f"\"cuts\" needs {n + 1} rising times (hook end, each next item, closing line), all before \"end\"")
        shots(d); sound(d, S["end"], S); S.update(broll=str(d / S["broll"]), shared=str(SHARED))
        for it in S["items"]: it["shot"] = str(d / it["shot"])
        listicle.draw(S, str(d / "work"), str(out))
    else:
        loops(d); nar = d / "work" / "narration.wav"; end = round(max(14.0, length(nar) + .8 if nar.is_file() else 0) * 30) / 30; h = (d / "index.html").read_text()
        h = re.sub(r"const LEN = [\d.]+;/\*LEN\*/", f"const LEN = {end:g};/*LEN*/", h); h = re.sub(r'(<div id="root"[^>]*data-duration=")[\d.]+', lambda m: m[1] + f"{end:g}", h); h = re.sub(r'(<video [^>]*data-duration=")[\d.]+', lambda m: m[1] + f"{end:g}", h); (d / "index.html").write_text(h)
        M = d / "assets" / "media"; long = lambda s, o, *v, ss=0: ff("-stream_loop", -1, "-ss", ss, "-i", s, "-t", end + .2, "-an", *v, "-c:v", "libx264", "-crf", 15, "-g", 15, "-pix_fmt", "yuv420p", o)
        long(d / "assets" / "broll.mp4", M / "bg.mp4", "-vf", "gblur=sigma=14,eq=brightness=-0.04")
        for n in re.findall(r"panel_(\w+)\.mp4", h):
            f = M / f"panel_{n}.mp4"
            if length(f) < end: long(f, M / "_.mp4", ss=1.8); os.replace(M / "_.mp4", f)
        npx("render", ".", "-o", "work/scene.mp4", "-f", "30", "-q", "delivery", "--quiet", cwd=d)
        so = d / "sound.json"; sound(d, end, json.loads(so.read_text()) if so.exists() else {}); ff("-i", d / "work" / "scene.mp4", "-i", d / "work" / "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out)
    v = lufs(out); print(f"{out}  {length(out):.2f} s  " + ("silent" if v < -60 else f"{v:.1f} LUFS"))


def sheet(d):
    import cv2, numpy as np
    v = cv2.VideoCapture(str(d / "final" / "final.mp4")); N = int(v.get(7)); fps = v.get(5)
    def tile(ns, cols, w, name):
        T = []
        for n in ns:
            v.set(1, min(max(n, 0), N - 1)); f = cv2.resize(v.read()[1], (w, w * 16 // 9), interpolation=cv2.INTER_AREA)
            for c, t in ((0, 0, 0), 4), ((255, 255, 255), 1): cv2.putText(f, f"{n / fps:.2f}", (8, 24), 0, .6, c, t, cv2.LINE_AA)
            T.append(f)
        while len(T) % cols: T.append(np.zeros_like(T[0]))
        cv2.imwrite(str(d / "qa" / name), np.vstack([np.hstack(T[i:i + cols]) for i in range(0, len(T), cols)]), [1, 88]); print(d / "qa" / name)
    (d / "qa").mkdir(exist_ok=True); tile([round(i * (N - 1) / 23) for i in range(24)], 8, 240, "sheet.jpg"); sp = d / "spec.json"
    if sp.exists(): tile([round(c * fps) + k for c in json.loads(sp.read_text())["cuts"] for k in range(-8, 10, 2)], 9, 220, "cuts.jpg")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("cmd", choices=["new", "narration", "shots", "loops", "build", "sheet"]); ap.add_argument("name"); ap.add_argument("clip", nargs="?")
ap.add_argument("--kind", choices=["listicle", "desk"], default="listicle"); ap.add_argument("--broll"); ap.add_argument("--again", action="store_true"); a = ap.parse_args()
d = pathlib.Path(a.name).expanduser().resolve() if os.path.dirname(a.name) or "/" in a.name or a.name.startswith(".") else pathlib.Path(os.environ.get("REELS_HOME") or os.path.expanduser("~/reels")) / a.name
if a.cmd != "new" and not d.exists(): sys.exit(f"{d} does not exist: make.py new {a.name}")
if a.cmd == "new": new(d, a.kind, a.broll)
elif a.cmd == "narration": narration(d, a.clip) if a.clip else sys.exit("give the voice file: make.py narration <name> voice.wav")
elif a.cmd in ("shots", "loops"): globals()[a.cmd](d, a.again)
else: globals()[a.cmd](d)
