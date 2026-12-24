#!/usr/bin/env python3
"""Start a narrated-motion-graphics project.

    python3 new_project.py <name or path> --style loud|soft|blank [--example] [--size 1920x1080] [--accent "#ff6a1f"] [--second "#5d8bff"]
                                        [--handle "@yourhandle"] [--font "Montserrat"]

  loud   black, neon accent, huge condensed type that stretches in, a comet that draws and cuts, real-looking UI
  soft   warm paper, words that blur in, one sans family with a heavier accent word, glass cards, footage plates
  blank  no look at all: the timeline, the helpers and plain defaults, to build a new style on (reference/new-style.md)

A plain name goes in $REELS_HOME (default ~/reels). --example fills the project with the style's whole worked film (loud or
soft) on draft timings; the soft one gets placeholder footage.
--handle is stored in project.json and reaches the scenes as HANDLE (the loud style also shows it in a corner).
The project builds straight away with draft timings from the placeholder script.
"""
import json, os, pathlib, shutil, subprocess, sys, datetime
args = sys.argv[1:]
if not args or args[0].startswith("-"): sys.exit(__doc__)
target = pathlib.Path(args[0]).expanduser()
if not target.is_absolute() and len(target.parts) == 1:
    target = pathlib.Path(os.environ.get("REELS_HOME", "~/reels")).expanduser() / target
target = target.resolve()
venv = pathlib.Path(os.environ.get("REELS_PY") or "~/.cache/reels-edit/venv/bin/python").expanduser()
PY = str(venv) if venv.exists() else sys.executable
opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
style = opt("--style")
skill = pathlib.Path(__file__).resolve().parent.parent
styles = sorted(p.name for p in (skill / "styles").iterdir() if (p / "film.src.html").exists())
if style not in styles: sys.exit(f"choose a style with --style: {' | '.join(styles)}\n\n{__doc__}")
if target.exists(): sys.exit(f"{target} already exists: pick another name, or work in it")
ex = skill / "examples" / f"{style}-film" if "--example" in args else None
if ex and not ex.is_dir(): sys.exit(f"no worked film for the {style} style: --example goes with loud or soft")
shutil.copytree(skill / "template", target, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
sd = skill / "styles" / style
shutil.copy(sd / "film.src.html", target / "src" / "film.src.html")
shutil.copytree(sd / "scenes", target / "src" / "scenes")
if (sd / "plates.json").exists(): shutil.copy(sd / "plates.json", target / "src" / "plates.json")
if (sd / "fonts").exists(): shutil.copytree(sd / "fonts", target / "assets" / "fonts", dirs_exist_ok=True)   # fonts HyperFrames doesn't bundle (loud: Anton)
ae = skill.parent / "motion-toolkit" / "ae-motion.js"      # window.AE, from the motion-toolkit skill installed beside this one
if not ae.exists(): ae = (pathlib.Path(os.environ.get("REELS_SKILLS_DIR", "~/.claude/skills")).expanduser() / "motion-toolkit/ae-motion.js")
if ae.exists(): shutil.copy(ae, target / "assets" / "ae-motion.js")
else: print("!! motion-toolkit isn't installed: window.AE won't be available in this project")
name = target.name
p = target / "package.json"; p.write_text(p.read_text().replace("__NAME__", name))
cfg = json.load(open(target / "project.json")); cfg.update(json.load(open(sd / "preset.json")))
w, h = (int(v) for v in opt("--size", "1920x1080").lower().split("x"))
cfg.update({"name": name, "style": style, "size": [w, h], "handle": opt("--handle", "")})
if opt("--accent"): cfg["theme"]["accent"] = opt("--accent")
if opt("--second"): cfg["theme"]["second"] = opt("--second")
if opt("--font"): cfg.setdefault("fonts", {})["text"] = opt("--font")
cfg["hud"] = {k: v.format(handle=opt("--handle", "@yourhandle").upper(), w=w, h=h, fps=cfg["fps"]) for k, v in cfg.get("hud", {}).items()}
json.dump(cfg, open(target / "project.json", "w"), indent=2, ensure_ascii=False)
json.dump({"id": name, "name": name, "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat()}, open(target / "meta.json", "w"), indent=2)
for d in ("compositions", "renders", "final", "work/snap", "assets/plates", "assets/stills"): (target / d).mkdir(parents=True, exist_ok=True)
(target / "LICENSES.txt").write_text("Music\n- (track, artist, source, licence or ids, date)\n\nSound effects\n- reels-shared kit (made in code, free to use), unless you swapped in your own\n\nVoice\n- (recorded by / model and voice, date)\n\nGenerated or supplied pictures and clips\n- (tool, model, ids or file names, date)\n\nFonts\n- (families and licences)\n")
if ex:
    shutil.rmtree(target / "src" / "scenes"); (target / "src" / "scenes").mkdir()
    for f in ex.glob("*.js"): shutil.copy(f, target / "src" / "scenes" / f.name)
    shutil.copy(ex / "script.txt", target / "script.txt")
    if (ex / "plates.json").exists(): shutil.copy(ex / "plates.json", target / "src" / "plates.json")
    m = target / "src" / "mix_sfx.py"; m.write_text(m.read_text().replace("\npeak = float(", "\n" + (ex / "sfx_plan.py").read_text() + "\npeak = float(", 1))
    subprocess.run([PY, "tools/placeholders.py"], cwd=target, check=True)
subprocess.run([PY, "src/voice.py", "--draft"], cwd=target, check=True, stdout=subprocess.DEVNULL)
if ex: subprocess.run([PY, "src/mix_sfx.py"], cwd=target, check=True)
subprocess.run([PY, "src/build.py"], cwd=target, check=True)
print(f"\ncreated {target} ({style})\nnext: " + ("python3 tools/snap.py look 2,8,14,20,28,36" if ex else "write script.txt, then `python3 src/voice.py --draft && python3 src/build.py` and `python3 tools/snap.py first 0.8,2.6,5.6`"))
