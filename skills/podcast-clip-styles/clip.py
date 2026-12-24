#!/usr/bin/env python3
"""podcast-clip-styles: turn a moment from a podcast or talking video into a designed short film, scene by scene.

    python3 clip.py <command> [args]          (SKILL.md is the runbook)

  doctor                                   check the tools
  moments <video> [--from S --to E]        transcribe a long video and print it by sentence, to pick the moment
  looks                                    list the saved looks (starting points) and the finished films you can copy
  template <name> [<slug>] [--src <video> --from S]
                                           copy a finished film (bakery, warm-serif, amber-caps, cyan-glow, gold-script,
                                           yellow-caps) into a project and build it on your clip, or on a drawn stand-in
  new <slug> --src <video> --from S --to E [--aspect 16:9|9:16] [--look NAME] [--exact]
                                           cut the clip at its own frame rate, transcribe it, find the face and the
                                           source's camera cuts, and write a starter film ($REELS_HOME/<slug>/, default ~/reels/<slug>/)
  words [run]                              every word with its time, sentence by sentence
  grade [run]                              bake look.json's footage grade into the picture
  grounds [run]                            paint look.json's grounds (paper, night, ...) as stop-motion stills
  music [run] <track> --drop-at T          fit a music bed (upbeat, calm, steady, warm-pulse, or your own file) that comes up on T
  build [run]                              film.py + film.js -> index.html, then lint
  snap [run] [--at t1,t2,...]              stills (default: 12 across the film) -> qa/snap.jpg
  render [run] [--draft]                   draft = one pass; final = 4x frame rate blended down (motion blur) + loudness
  moves [run]                              twelve frames across every camera move of the latest render -> qa/moves.jpg
  check [run]                              loudness, black/frozen frames, words on screen vs. words said, starter left in
  before-after [run] [--hook "..."] [--mark WORD] [--cta "..."] [--icon file.svg]
                                           a 9:16 raw-vs-edited reel of the finished film, with its editing timeline
  deliver [run] [--to DIR]                 copy the final (and the before/after reel) to <project>/final/ or DIR

[run] is a project name; it defaults to the newest one.
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import json, os, re, sys, shutil, subprocess, pathlib, math, html as htmllib

REPO = pathlib.Path(__file__).resolve().parent
HOME = pathlib.Path(os.environ.get("REELS_HOME", os.path.expanduser("~/reels")))
SHARED = next((p for p in (REPO.parent / "reels-shared", pathlib.Path.home() / ".claude" / "skills" / "reels-shared") if p.exists()), REPO.parent / "reels-shared")
CACHE = pathlib.Path.home() / ".cache" / "reels-edit"
VENV = CACHE / "venv" / "bin" / "python"
if VENV.exists() and pathlib.Path(sys.prefix).resolve() != VENV.parent.parent.resolve() and not os.environ.get("CLIP_NO_REEXEC"):
    os.environ["CLIP_NO_REEXEC"] = "1"; os.execv(str(VENV), [str(VENV), __file__] + sys.argv[1:])
CFG = json.loads((REPO / "config.json").read_text())
HF = CFG["hyperframes"]
FF = shutil.which("ffmpeg") or "ffmpeg"
BEDS = ("upbeat", "steady", "calm", "warm-pulse")
os.environ["CLIP_KIT"] = str(REPO)          # a film.py finds the kit here

def die(m): print("!! " + m); sys.exit(1)
def sh(*a, **k):
    r = subprocess.run([str(x) for x in a], **k)
    if r.returncode: die("failed: " + " ".join(str(x) for x in a[:6]) + " ...")
    return r
def py(tool, *a): return sh(sys.executable, REPO / "tools" / tool, *a)
def flag(args, name, default=None):
    if name in args:
        i = args.index(name); v = args[i + 1] if i + 1 < len(args) else None; del args[i:i + 2]; return v
    return default
def has(args, name):
    if name in args: args.remove(name); return True
    return False
def run_dir(args):
    if args and not args[0].startswith("--") and (HOME / args[0] / "project.json").exists(): return HOME / args.pop(0)
    rs = sorted((p for p in HOME.glob("*/project.json") if (p.parent / "film.py").exists()), key=lambda p: p.stat().st_mtime)
    if not rs: die("no projects yet: python3 clip.py new <slug> --src <video> --from S --to E")
    return rs[-1].parent
def dur(f):
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip()
    return float(o or 0)


# ---------------------------------------------------------------- commands
def cmd_doctor(args):
    ok = True
    for t in ("ffmpeg", "ffprobe", "node", "npx"):
        w = shutil.which(t); print(f"{'ok' if w else '!!'} {t} {w or 'missing'}"); ok &= bool(w)
    for m in ("faster_whisper", "mediapipe", "cv2", "numpy", "PIL"):
        try: __import__(m); print(f"ok python {m}")
        except Exception as e: print(f"!! python {m}: {e}"); ok = False
    r = subprocess.run([*hf_argv(HF), "--version"], capture_output=True, text=True); print(("ok " if r.returncode == 0 else "!! ") + f"{HF} {r.stdout.strip()}")
    enc = subprocess.run([FF, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    for e in ("libx264", "libvpx-vp9"): print(("ok " if e in enc else "!! ") + f"ffmpeg encoder {e}")
    print(("ok " if (SHARED / "kit").exists() else "!! ") + f"reels-shared (sounds, music, burns) at {SHARED}"); ok &= (SHARED / "kit").exists()
    print("all good" if ok else "fix the !! lines: run install.sh from the repo again, it sets all of this up")


def transcribe(audio, out, model=None):
    py("transcribe.py", audio, out, "--model", model or CFG["whisper_model"])


def cmd_moments(args):
    src = pathlib.Path(args.pop(0)).resolve(); a = float(flag(args, "--from", 0)); b = flag(args, "--to")
    cache = CACHE / "podcast-clips"; cache.mkdir(parents=True, exist_ok=True)
    key = re.sub(r"\W+", "_", src.stem)[:40] + f"_{int(a)}_{b or 'end'}"
    wav, js = cache / f"{key}.wav", cache / f"{key}.json"
    if not js.exists():
        cut = ["-ss", str(a)] + (["-to", str(b)] if b else [])
        sh(FF, "-v", "error", "-y", *cut, "-i", src, "-vn", "-ac", "1", "-ar", "16000", wav)
        transcribe(wav, js)
    ws = json.loads(js.read_text()); sent = []; cur = []
    for w in ws:
        cur.append(w)
        if re.search(r"[.!?]$", w["w"]) or (len(cur) > 1 and w["s"] - cur[-2]["e"] > 1.2): sent.append(cur); cur = []
    if cur: sent.append(cur)
    for s in sent: print(f"[{a + s[0]['s']:7.2f} - {a + s[-1]['e']:7.2f}] " + " ".join(x["w"] for x in s))
    print("\nPick 15-60 s that is one complete thought: a hook line that makes sense alone, the point, and a clean last line.\n"
          "Then: python3 clip.py new <slug> --src <video> --from <start> --to <end>")


def sentences(ws):
    """the words in sayable groups: a sentence each, and a long or unpunctuated one split at its breaths (2-4 s each)"""
    out, cur = [], []
    for i, w in enumerate(ws):
        cur.append(i)
        gap = ws[i + 1]["s"] - w["e"] if i + 1 < len(ws) else 9
        if re.search(r"[.!?]$", w["w"]) or gap > 0.9: out.append(cur); cur = []
    if cur: out.append(cur)
    fin = []
    for s in out:
        while ws[s[-1]]["e"] - ws[s[0]]["s"] > 4.2 and len(s) > 5:
            # split at the longest breath that leaves both halves at least 1.2 s and the first at most 3.6 s
            cand = [k for k in range(2, len(s) - 2) if 1.2 <= ws[s[k]]["e"] - ws[s[0]]["s"] <= 3.6]
            if not cand: break
            k = max(cand, key=lambda k: (ws[s[k + 1]]["s"] - ws[s[k]]["e"]) + (0.15 if re.search(r"[,;:]$", ws[s[k]]["w"]) else 0))
            fin.append(s[:k + 1]); s = s[k + 1:]
        fin.append(s)
    return fin


def pj(d): return json.loads((d / "project.json").read_text())
def look(d): return json.loads((d / "look.json").read_text())
def probe_fps(f):
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "json", str(f)], capture_output=True, text=True, check=True)
    o = json.loads(probe.stdout)["streams"][0]["r_frame_rate"].split("/")
    r = float(o[0]) / float(o[1] if len(o) > 1 and o[1] else 1)
    r = round(r)                       # 23.976 -> 24, 29.97 -> 30 (one repeated frame every 33 s; nobody sees it)
    return r // 2 if r > 40 else r     # 50 -> 25, 60 -> 30


def cmd_new(args):
    slug = args.pop(0); src = pathlib.Path(flag(args, "--src") or die("--src is required")).resolve()
    a = float(flag(args, "--from", 0)); b = flag(args, "--to"); b = float(b) if b else dur(src)
    aspect = flag(args, "--aspect", "16:9"); exact = has(args, "--exact"); lk = flag(args, "--look")
    if lk and not (REPO / "looks" / lk / "look.json").exists(): die(f"no look {lk!r}: python3 clip.py looks")
    d = HOME / slug
    if d.exists():
        if not has(args, "--force"): die(f"{d} exists (add --force to start it again from nothing)")
        shutil.rmtree(d)
    for sub in ("assets/v", "assets/img", "assets/fonts", "assets/audio", "work", "qa", "renders"): (d / sub).mkdir(parents=True, exist_ok=True)
    # 1. a padded window, transcribed, then snapped to whole sentences (never clip a word)
    pad = 0 if exact else 1.5; wa = max(0, a - pad); wb = b + pad
    sh(FF, "-v", "error", "-y", "-ss", wa, "-to", wb, "-i", src, "-vn", "-ac", "1", "-ar", "16000", d / "work" / "win.wav")
    transcribe(d / "work" / "win.wav", d / "work" / "win_words.json")
    ww = json.loads((d / "work" / "win_words.json").read_text())
    if not exact:
        inside = [w for w in ww if w["e"] > a - wa + 0.05 and w["s"] < b - wa - 0.05]
        if not inside: die("no speech in that range")
        i0 = ww.index(inside[0]); i1 = ww.index(inside[-1])
        for j in range(i0, max(-1, i0 - 6), -1):
            if j == 0 or re.search(r"[.!?]$", ww[j - 1]["w"]): i0 = j; break
        for j in range(i1, min(len(ww), i1 + 6)):
            if re.search(r"[.!?]$", ww[j]["w"]): i1 = j; break
        ca = wa + max(0, ww[i0]["s"] - 0.5); cb = wa + ww[i1]["e"] + 0.9          # half a second of the speaker before the first word, room to land after the last
        if i1 + 1 < len(ww): cb = min(cb, wa + ww[i1 + 1]["s"] - 0.05)
    else: ca, cb = a, b
    D = cb - ca; fps = probe_fps(src)
    # 2. the clip at its own frame rate (a 25 fps podcast stays 25: forcing 30 makes every pan stutter)
    vf = f"scale='min(2560,iw)':-2:flags=lanczos,fps={fps},format=yuv420p"
    sh(FF, "-v", "error", "-y", "-ss", ca, "-t", D, "-i", src, "-an", "-vf", vf, "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-g", "12", d / "work" / "src.mp4")
    sh(FF, "-v", "error", "-y", "-ss", ca, "-t", D, "-i", src, "-vn", "-af", f"aresample=async=1:first_pts=0,highpass=f=70,afade=t=in:d=0.03,afade=t=out:st={D - 0.06:.3f}:d=0.06,loudnorm=I=-15.5:TP=-2:LRA=9", "-ar", "48000", "-ac", "2", d / "assets" / "audio" / "voice.wav")
    sh(FF, "-v", "error", "-y", "-i", d / "assets" / "audio" / "voice.wav", "-ac", "1", "-ar", "16000", d / "work" / "clip.wav")
    transcribe(d / "work" / "clip.wav", d / "work" / "words.json")
    py("face.py", d / "work" / "src.mp4", d / "work" / "face.json")
    # 3. where the source itself cuts to another camera: a film hides these under a ground scene or inside a move
    o = subprocess.run([FF, "-hide_banner", "-i", str(d / "work" / "src.mp4"), "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    cuts = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", o)]
    ws = json.loads((d / "work" / "words.json").read_text()); F = 1 / fps
    end = round(math.floor(min(dur(d / "work" / "src.mp4") - 0.02, ws[-1]["e"] + 0.9) / F) * F, 3)
    W, H = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    json.dump({"slug": slug, "src": str(src), "from": round(ca, 3), "to": round(cb, 3), "fps": fps, "size": [W, H], "end": end, "cuts": cuts}, open(d / "project.json", "w"), indent=1)
    shutil.copy((REPO / "looks" / lk / "look.json") if lk else (REPO / "kit" / "starter" / "look.json"), d / "look.json")
    for f in ((REPO / "looks" / lk / "img").glob("*") if lk else []): shutil.copy(f, d / "assets" / "img" / f.name)
    grade_plate(d); cmd_grounds([slug]); starter(d)
    print(f"\nclip {ca:.2f}-{cb:.2f} s ({D:.1f} s) at {fps} fps in {d}" + (f"; the source cuts cameras at {', '.join(str(c) for c in cuts)} s" if cuts else ""))
    cmd_words([slug]); cmd_build([slug])
    print(f"\nThis is only a starter (two plain scenes). Now design the film: docs/METHOD.md, then look.json, film.py and film.js in {d}.")


def face_mid(d):
    tr = json.loads((d / "work" / "face.json").read_text()).get("track", [])
    if not tr: return 0.5, 0.35
    return sorted(r[1] for r in tr)[len(tr) // 2], sorted(r[2] for r in tr)[len(tr) // 2]


def starter(d):
    """two plain scenes from the first two sentences, with the real word times, so the run renders from minute one"""
    p = pj(d); W, H = p["size"]; ws = json.loads((d / "work" / "words.json").read_text()); ss = sentences(ws); fx, fy = face_mid(d)
    esc = lambda s: htmllib.escape(s, quote=True).replace("&#x27;", "&#39;")
    def line(s): return esc(" ".join(ws[i]["w"] for i in s[:-1])), esc(ws[s[-1]]["w"]), ws[s[0]]["s"], ws[s[-1]]["s"]
    s1 = ss[0]; l1, h1, t1, th1 = line(s1); wide = W > H
    x = round(W * (0.52 if fx < 0.5 else 0.07)) if wide else round(W * 0.1); y = round(H * 0.34) if wide else round(H * 0.145)
    size = round(W * 0.085) if wide else round(W * 0.09); small = lambda txt, x0: min(round(size * 0.28), int((W - x0 - 70) / (0.5 * max(6, len(htmllib.unescape(txt))))))
    rest = "".join(f"#   [{ws[s[0]]['s']:6.2f}-{ws[s[-1]]['e']:6.2f}] " + " ".join(ws[i]["w"] for i in s) + "\n" for s in ss)
    A = f"""f.scene("A", f'''
  {{ink({t1:.2f}, {max(0.1, th1 - t1):.2f}, {x}, {y}, {small(l1, x)}, "{l1}")}}
  {{hero("Ah", {x - 6}, {y + round(size * 0.34)}, {size}, "{h1}")}}''')"""
    B = ""; jsB = ""; gs = look(d)["grounds"]; gname = next((k for k, v in gs.items() if v.get("light")), next(iter(gs))); dk = ', "dk"' if gs[gname].get("light") else ""
    if len(ss) > 1:
        s2 = ss[1]; l2, h2, t2, th2 = line(s2); mv = round((ws[s1[-1]]["e"] + t2) / 2, 2)
        B = f"""f.move({mv}, "right")
f.scene("B", f'''
  {{ink({t2:.2f}, {max(0.1, th2 - t2):.2f}, {round(W * 0.1)}, {round(H * 0.36)}, {small(l2, round(W * 0.1))}, "{l2}"{dk})}}
  {{hero("Bh", {round(W * 0.1) - 6}, {round(H * 0.36) + round(size * 0.34)}, {size}, "{h2}"{dk})}}''', ground="{gname}")"""
        jsB = f'rise("#Bh", {th2:.2f});\n'
    # a wide source in a tall film (or the reverse) is cropped: keep the face centred, one setting per source camera angle
    crop = ""; pos = "50% 50%"; sw, shh = json.loads((d / "work" / "face.json").read_text()).get("w", W), json.loads((d / "work" / "face.json").read_text()).get("h", H)
    bw, bh = W + 2 * round(W * 0.0844), H + 2 * round(H * 0.0944); vw = bh * sw / shh
    if vw - bw > 8:
        tr = json.loads((d / "work" / "face.json").read_text()).get("track", []); edges = [0] + p.get("cuts", []) + [1e9]; segs = []
        for a0, b0 in zip(edges, edges[1:]):
            xs = sorted(r[1] for r in tr if a0 <= r[0] < b0) or [fx]; segs.append((b0, round(100 * min(1, max(0, (xs[len(xs) // 2] * vw - bw / 2) / (vw - bw))))))
        pos = f"{segs[0][1]}% 50%"; expr = "".join(f"t < {b0} ? [{x}, 50] : " for b0, x in segs[:-1]) + f"[{segs[-1][1]}, 50]"
        crop = f"// the footage is cropped to fit: this keeps the face centred, one setting per camera angle of the source\nK.crop((t) => {expr});\n\n"
    (d / "film.py").write_text((REPO / "kit" / "starter" / "film.py").read_text().replace("__SENTENCES__", rest).replace("__SCENES__", A + "\n" + B).replace("__PLATEPOS__", pos))
    (d / "film.js").write_text((REPO / "kit" / "starter" / "film.js").read_text().replace("__FACE__", f"{fx * 100:.0f}% {fy * 100:.0f}%").replace("__ANIM__", crop + f'rise("#Ah", {th1:.2f});\n' + jsB))


def grade_plate(d):
    """look.json's footage grade, baked once with ffmpeg (never CSS filters on video): colour, contrast, warmth, tint, and a shade for type to sit on"""
    fo = look(d).get("footage", {}); stamp = d / "assets" / "v" / ".grade"; key = json.dumps(fo, sort_keys=True); out = d / "assets" / "v" / "plate.mp4"
    if out.exists() and (not stamp.exists() or stamp.read_text() == key): return     # no stamp = a plate graded by hand: leave it
    f = [f"eq=saturation={fo.get('saturation', 1)}:contrast={fo.get('contrast', 1)}:brightness={fo.get('brightness', 0)}:gamma={fo.get('gamma', 1)}"]
    wm = fo.get("warmth", 0)
    if wm: f.append(f"colorbalance=rm={wm}:bm={-wm * 1.4}")
    if fo.get("tint"):          # [hex, amount]: a monochrome picture washed in one colour
        hx, m = fo["tint"]; c = [int(hx.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]; L = max(1, 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]); k = [(1 - m) + m * x / L for x in c]
        f += ["hue=s=0", f"colorchannelmixer=rr={k[0]:.3f}:rg=0:rb=0:gr=0:gg={k[1]:.3f}:gb=0:br=0:bg=0:bb={k[2]:.3f}"]
    elif fo.get("mono"): f.append("hue=s=0")
    ins = ["-i", d / "work" / "src.mp4"]; fc = f"[0:v]{','.join(f)}[g]"; last = "[g]"
    if fo.get("shade"):         # [side, start, strength]: the picture gets darker toward one side, where the type goes
        import numpy as np, cv2
        side, s0, k = fo["shade"]; n = 512; u = np.clip((np.linspace(0, 1, n) - s0) / max(1e-3, 1 - s0), 0, 1); u = u * u * (3 - 2 * u); ramp = (255 * (1 - k * u)).astype(np.uint8)
        if side in ("left", "top"): ramp = ramp[::-1]
        m = np.tile(ramp, (n, 1)) if side in ("left", "right") else np.tile(ramp[:, None], (1, n))
        cv2.imwrite(str(d / "work" / "shade.png"), m); ins += ["-f", "image2", "-loop", "1", "-i", d / "work" / "shade.png"]      # -f image2: a smooth ramp can be misread as another format
        fc += ";[1:v]format=gbrp[m0];[m0][g]scale2ref[m][g2];[g2]format=gbrp[g3];[g3][m]blend=all_mode=multiply:shortest=1[s]"; last = "[s]"
    sh(FF, "-v", "error", "-y", *ins, "-filter_complex", fc + f";{last}format=yuv420p[o]", "-map", "[o]", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-g", "12", "-movflags", "+faststart", out)
    stamp.write_text(key)


def cmd_looks(args):
    for p in sorted((REPO / "looks").glob("*/look.json")):
        l = json.loads(p.read_text()); print(f"{l['name']:<17} grounds: {', '.join(l['grounds'])}\n{'':17} {l['idea']}\n")
    print("Finished films to copy (python3 clip.py template <name>): " + ", ".join(templates()) + "\n")
    print("A look is a starting point for the grounds, the grade and the palette. The scenes are still designed for the words (docs/METHOD.md).\nA new subject usually deserves its own look: docs/LOOK.md.")


def templates():
    return {p.parent.name: p.parent for base in ("examples", "looks-built") for p in sorted((REPO / base).glob("*/film.py"))}


def cmd_template(args):
    """a finished film on your own clip (or a drawn stand-in), so you can see it run and then change its words"""
    T = templates()
    if not args or args[0] not in T: die("template <name> [<slug>] [--src <video> --from S]: " + ", ".join(T))
    name = args.pop(0); src = flag(args, "--src"); a = flag(args, "--from", 0); force = has(args, "--force"); slug = args.pop(0) if args else name; d = HOME / slug
    if d.exists():
        if not force: die(f"{d} exists (add --force to start it again from nothing)")
        shutil.rmtree(d)
    d.parent.mkdir(parents=True, exist_ok=True); shutil.copytree(T[name], d, ignore=shutil.ignore_patterns("NOTE.md"))
    for sub in ("assets/v", "assets/img", "assets/fonts", "assets/audio", "work", "qa", "renders"): (d / sub).mkdir(parents=True, exist_ok=True)
    (d / "words.json").rename(d / "work" / "words.json")
    p = pj(d); p["slug"] = slug; json.dump(p, open(d / "project.json", "w"), indent=1)
    py("template_media.py", d, *(["--src", pathlib.Path(src).resolve(), "--from", a] if src else []))
    if look(d)["grounds"]: cmd_grounds([slug])
    cmd_build([slug])
    print(f"\n{name} is in {d}. Look: python3 clip.py snap {slug}\nIts words are an invented example. To make it yours: transcribe your clip (clip.py new), then change the words, the times and the pictures in film.py and film.js. What each part is: {T[name] / 'NOTE.md'}")


def cmd_grade(args):
    d = run_dir(args); s = d / "assets" / "v" / ".grade"
    s.write_text("") if (d / "assets" / "v" / "plate.mp4").exists() else None
    grade_plate(d); print("assets/v/plate.mp4 graded from look.json")


def cmd_grounds(args):
    d = run_dir(args); p = pj(d); W, H = p["size"]
    py("textures.py", d / "look.json", d / "assets" / "img", W + 2 * round(W * 0.0844), H + 2 * round(H * 0.0944), "--n", 8)


def cmd_words(args):
    d = run_dir(args); ws = json.loads((d / "work" / "words.json").read_text())
    for s in sentences(ws): print(f"[{ws[s[0]]['s']:6.2f}-{ws[s[-1]]['e']:6.2f}] " + "  ".join(f"{ws[i]['w']}@{ws[i]['s']:.2f}" for i in s))
    c = pj(d).get("cuts")
    if c: print("source camera cuts at " + ", ".join(str(x) for x in c) + " s")


def cmd_music(args):
    """music [run] <track> --drop-at T [--track-drop X] [--under LU]"""
    d = run_dir(args); tr = args.pop(0) if args and not args[0].startswith("--") else "steady"
    p = pathlib.Path(tr)
    if not p.is_file(): p = SHARED / "kit" / "music" / f"bed-{tr}.wav"
    if not p.exists(): die(f"no track {tr}: give a file, or one of " + ", ".join(BEDS))
    at = flag(args, "--drop-at") or die("--drop-at T (film seconds: the first move, or the turn in the story)")
    extra = ["--track-drop", flag(args, "--track-drop")] if "--track-drop" in args else []
    py("music.py", d, p, "--drop-at", at, "--under", flag(args, "--under", 11), "--ffmpeg", FF, *extra)
    print("rebuild to hear it: python3 clip.py build")


def cmd_build(args):
    d = run_dir(args); ph = flag(args, "--phase")
    sh(sys.executable, d / "film.py", *([ph] if ph else []), cwd=d)
    lint = subprocess.run([*hf_argv(HF), "lint", str(d)], capture_output=True, text=True)
    errs = [l for l in (lint.stdout + lint.stderr).splitlines() if re.search(r"✗|error\b", l, re.I) and "0 error" not in l]
    print("\n".join(errs[:12]) if errs else "lint: no errors")


def film_of(d):
    m = re.search(r"window\.FILM = (\{.*?\});\n", (d / "index.html").read_text())
    return json.loads(m[1])


def cmd_snap(args):
    d = run_dir(args); ats = flag(args, "--at"); cmd_build([d.name])
    end = film_of(d)["end"]; ts = ats.split(",") if ats else [f"{end * (k + 0.5) / 12:.2f}" for k in range(12)]
    out = d / "qa" / "snap"; shutil.rmtree(out, ignore_errors=True)
    sh(*hf_argv(HF), "snapshot", d, "--at", ",".join(ts), "--no-end", "-o", out, capture_output=True)
    key = lambda p: float((re.findall(r"[\d.]+", p.stem) or ["0"])[-1].strip("."))
    sheet(sorted([p for p in out.glob("*.png") if "contact" not in p.name], key=key), d / "qa" / "snap.jpg")
    print(f"look at {d}/qa/snap.jpg  ({', '.join(ts)} s)")

def sheet(pngs, out, cols=None):
    if not pngs: return
    import cv2, numpy as np
    ims = [cv2.imread(str(p)) for p in pngs]; h0, w0 = ims[0].shape[:2]; s = 360 / max(h0, w0)
    ims = [cv2.resize(i, (int(w0 * s), int(h0 * s))) for i in ims]; cols = cols or (6 if h0 > w0 else 4)
    while len(ims) % cols: ims.append(np.zeros_like(ims[0]))
    cv2.imwrite(str(out), np.vstack([np.hstack(ims[i:i + cols]) for i in range(0, len(ims), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 88])




def cmd_render(args):
    d = run_dir(args); draft = has(args, "--draft"); r = d / "renders"; fps = pj(d)["fps"]; cmd_build([d.name])
    wk = ["-w", CFG["workers"]] if CFG.get("workers") else []      # set "workers": 2 in config.json on a small machine
    if draft:
        sh(*hf_argv(HF), "render", d, "-o", r / "draft.mp4", "-f", fps, "-q", "draft", "--quiet", *wk)
        print(f"draft: {d}/renders/draft.mp4 (no motion blur: judge timing and layout, not the moves)"); return
    # final: 4x the frame rate, then each frame is the average of 3 of every 4 (a 270 degree shutter). kit.js smears fast moves to match.
    m = r / "master.mp4"; tmp = r / "blend.mp4"
    sh(*hf_argv(HF), "render", d, "-o", m, "-f", fps * 4, "-q", "delivery", "--quiet", *wk)
    sh(FF, "-v", "error", "-y", "-i", m, "-filter_complex",
       f"[0:v]tmix=frames=3:weights='1 1 1',select='eq(mod(n\\,4)\\,2)',setpts=N/{fps}/TB,noise=alls=2:allf=t+u,format=yuv420p[v]",
       "-map", "[v]", "-map", "0:a", "-r", fps, "-c:v", "libx264", "-crf", 15, "-preset", "slow", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", tmp)
    level(tmp, r / "final.mp4"); m.unlink(); i2, tp2 = loud(r / "final.mp4")
    print(f"final: {d}/renders/final.mp4  {i2:.1f} LUFS, peak {tp2:.1f} dBFS")


def level(src, dst):
    i, tp = loud(src); gain = CFG["target_lufs"] - i
    sh(FF, "-v", "error", "-y", "-i", src, "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit={10 ** (-2.0 / 20):.3f}:attack=2:release=60:level=false", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", dst)
    pathlib.Path(src).unlink()


def latest(d):
    f = d / "renders" / "final.mp4"
    return f if f.exists() else d / "renders" / "draft.mp4"


def cmd_moves(args):
    import cv2, numpy as np
    d = run_dir(args); f = latest(d); fm = film_of(d); rows = []
    if not f.exists(): die("render first")
    for m in fm["moves"]:
        tmp = d / "qa" / "_mv.jpg"
        sh(FF, "-v", "error", "-y", "-i", f, "-an", "-vf", f"trim=start={max(0, m['t'] - 0.24):.3f},setpts=PTS-STARTPTS,scale=320:-2,tile=12x1", "-frames:v", 1, "-update", 1, tmp); rows.append(cv2.imread(str(tmp))); tmp.unlink()
    if rows: cv2.imwrite(str(d / "qa" / "moves.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 86])
    print(f"look at {d}/qa/moves.jpg: one row per move ({', '.join(str(m['t']) for m in fm['moves'])} s). Every frame should carry on from the one before; a jump is a cut.")

def loud(f):
    o = subprocess.run([FF, "-hide_banner", "-nostats", "-i", str(f), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", o); p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", o)
    return (float(i[-1]) if i else 0.0), (float(p[-1]) if p else 0.0)




def cmd_check(args):
    d = run_dir(args); f = latest(d); fm = film_of(d); ws = json.loads((d / "work" / "words.json").read_text()); probs = []; maybe = []; src = (d / "index.html").read_text()
    norm = lambda s: re.sub(r"[^a-z0-9']", "", htmllib.unescape(s).lower().replace("\u2019", "'"))
    said = {}
    for w in ws: said.setdefault(norm(w["w"]), []).append(w["s"])
    # words on screen must be words that are said, on the frame they are said
    shown = [(t, None) for t in re.findall(r'class="(?:ink|hero)[^"]*"[^>]*>([^<]+)<', src)] + [(t, float(a)) for a, t in re.findall(r'class="rw" data-t="([\d.]+)">([^<]+)<', src)]
    for txt, t in shown:
        for w in txt.split():
            n = norm(w)
            if not n: continue
            if n not in said: maybe.append(w)
            elif t is not None and min(abs(t - s) for s in said[n]) > 0.14: probs.append(f'"{w}" rises at {t} s but is said at {min(said[n], key=lambda s: abs(s - t)):.2f} s')
    if look(d).get("name") == "starter": probs.append("look.json is still the starter look: design this film's own (docs/LOOK.md)")
    if "STARTER" in (d / "film.py").read_text()[:40]: probs.append("film.py is still the starter: write this film's own scenes")
    if fm["end"] < ws[-1]["e"] + 0.25: probs.append("the film ends less than 0.25 s after the last word: the last word may be clipped")
    for a, b in zip(fm["moves"], fm["moves"][1:]):
        if b["t"] - a["t"] < 1.1: probs.append(f"moves at {a['t']} and {b['t']} s are under 1.1 s apart: nobody can read the scene between them")
    for m in fm["moves"]:
        inw = [w for w in ws if w["s"] + 0.04 < m["t"] < w["e"] - 0.04 and w["e"] - w["s"] > 0.2]
        if inw: probs.append(f"the move at {m['t']} s lands in the middle of the word {inw[0]['w']!r}: put it in the breath before or after")
    for c in pj(d).get("cuts", []):
        k = max([i for i, m in enumerate(fm["moves"]) if m["t"] <= c], default=-1) + 1
        if not fm["scenes"][k]["ground"] and min([abs(m["t"] - c) for m in fm["moves"]] or [9]) > 0.25: probs.append(f"the source cuts cameras at {c} s while the footage is on screen (scene {fm['scenes'][k]['id']}): cover it with a ground scene or put a move on it")
    if f.exists():
        i, tp = loud(f); print(f"{f.name}: {i:.1f} LUFS, peak {tp:.1f} dBFS")
        if f.name == "final.mp4" and abs(i - CFG["target_lufs"]) > 1.2: probs.append(f"loudness {i:.1f} LUFS (target {CFG['target_lufs']})")
        if tp > -0.9: probs.append(f"peak {tp:.1f} dBFS (keep under -1)")
        o = subprocess.run([FF, "-hide_banner", "-i", str(f), "-vf", "blackdetect=d=0.12:pix_th=0.06,freezedetect=n=0.002:d=0.6", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
        bl = [x for x in re.findall(r"black_start:([\d.]+)", o) if float(x) < fm["end"] - 0.8]; fr = re.findall(r"freeze_start: ([\d.]+)", o)
        if bl: probs.append(f"black frames at {', '.join(bl)} s")
        if fr: probs.append(f"frozen picture at {', '.join(fr)} s")
    else: print("no render yet: checked the page only")
    if maybe: print("?? on screen but not in the transcript: " + ", ".join(dict.fromkeys(maybe)) + ". Listen or read the source's captions: keep a word only if it is said (transcripts mishear).")
    print("\n".join("!! " + p for p in probs) if probs else "no problems found")
    print("A machine cannot see taste. Look at qa/snap.jpg and qa/moves.jpg yourself (docs/CHECKLIST.md). The sound is measured, not heard: say so.")


def cmd_before_after(args):
    d = run_dir(args); extra = []
    for k in ("--hook", "--mark", "--cta", "--icon"):
        v = flag(args, k)
        if v: extra += [k, v]
    if has(args, "--draft"): extra.append("--draft")
    py("before_after.py", d, "--ffmpeg", FF, "--hf", HF, *extra)
    out = d / "renders" / "before-after.mp4"; tmp = d / "renders" / "_ba.mp4"; out.rename(tmp); level(tmp, out); i, tp = loud(out)
    print(f"before/after reel: {d}/renders/before-after.mp4  {i:.1f} LUFS, peak {tp:.1f} dBFS. Look at qa/before-after.jpg.")


def cmd_deliver(args):
    d = run_dir(args); to = pathlib.Path(flag(args, "--to") or CFG.get("deliver_to") or (d / "final")).expanduser()
    f = d / "renders" / "final.mp4"
    if not f.exists(): die("no final yet: python3 clip.py render")
    to.mkdir(parents=True, exist_ok=True)
    for src, name in ((f, f"{d.name}.mp4"), (d / "renders" / "before-after.mp4", f"{d.name}-before-after.mp4")):
        if src.exists(): shutil.copy(src, to / name); print(f"delivered {to / name}")


CMDS = {k[4:].replace("_", "-"): v for k, v in globals().items() if k.startswith("cmd_")}
if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help", "help"): print(__doc__); sys.exit(0)
    c = a.pop(0)
    if c not in CMDS: die(f"unknown command {c}: python3 clip.py help")
    CMDS[c](a)
