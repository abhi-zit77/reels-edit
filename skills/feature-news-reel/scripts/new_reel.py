#!/usr/bin/env python3
"""Start a feature-news reel project (9:16 explainer: recreated product UI on a camera canvas).

    python3 new_reel.py <name or path> [--handle "@yourhandle"] [--size 1080x1920] [--example assistant-shop-pages]

A plain name goes in $REELS_HOME (default ~/reels). Copies the template, names the project and builds once on draft timings
from the placeholder script. --example fills the project with the skill's worked film instead.
"""
import json, os, pathlib, re, shutil, subprocess, sys, datetime
args = sys.argv[1:]
if not args or args[0].startswith("-"): sys.exit(__doc__)
target = pathlib.Path(args[0]).expanduser()
if not target.is_absolute() and len(target.parts) == 1:
    target = pathlib.Path(os.environ.get("REELS_HOME", "~/reels")).expanduser() / target
target = target.resolve()
opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
skill = pathlib.Path(__file__).resolve().parent.parent
venv = pathlib.Path(os.environ.get("REELS_PY") or "~/.cache/reels-edit/venv/bin/python").expanduser()
PY = str(venv) if venv.exists() else sys.executable
if target.exists(): sys.exit(f"{target} already exists: pick another name, or work in it")
ex = skill / "examples" / opt("--example") if opt("--example") else None
if ex and not ex.is_dir(): sys.exit(f"no example called {ex.name}: have {', '.join(d.name for d in (skill / 'examples').iterdir() if d.is_dir())}")
shutil.copytree(skill / "template", target, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
name = target.name
p = target / "package.json"; p.write_text(p.read_text().replace("__NAME__", name))
cfg = json.load(open(target / "project.json"))
w, h = (int(v) for v in opt("--size", "1080x1920").lower().split("x"))
cfg.update({"name": name, "size": [w, h], "handle": opt("--handle", "@yourhandle" if ex else ""), "hud": {"left": "", "right": ""}})
json.dump(cfg, open(target / "project.json", "w"), indent=2, ensure_ascii=False)
json.dump({"id": name, "name": name, "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat()}, open(target / "meta.json", "w"), indent=2)
(target / "src" / "plates.json").write_text("[]\n")
for d in ("compositions", "renders", "final", "work/snap", "assets/plates", "assets/real", "assets/audio"): (target / d).mkdir(parents=True, exist_ok=True)
(target / "LICENSES.txt").write_text("Voice\n- \n\nMusic\n- \n\nSound effects\n- reels-shared kit (made in code, free to use), unless you swapped in your own\n\nReal footage, press images, screenshots (source URL + capture date)\n- \n\nGenerated pictures (if any)\n- \n")
if ex:
    for f in ex.glob("0*.js"): shutil.copy(f, target / "src" / "scenes" / f.name)
    for f in (ex / "real").iterdir(): shutil.copy(f, target / "assets" / "real" / f.name)
    shutil.copy(ex / "script.txt", target / "script.txt"); shutil.copy(ex / "words.json", target / "work" / "words.json")
    show = ", ".join(f"{k}: {json.dumps(v)}" for k, v in json.load(open(ex / "show.json")).items())
    s = target / "src" / "scenes" / "00_setup.js"; s.write_text(s.read_text().replace("const SHOW = {};", "const SHOW = { " + show + " };", 1))
    m = target / "src" / "mix_sfx.py"; m.write_text(m.read_text().replace("\npeak = float(", "\n" + (ex / "sfx_plan.py").read_text() + "\n\npeak = float(", 1))
    subprocess.run([PY, "src/mix_sfx.py"], cwd=target, check=True)
else:
    subprocess.run([PY, "src/voice.py", "--draft"], cwd=target, check=True, stdout=subprocess.DEVNULL)
subprocess.run([PY, "src/build.py"], cwd=target, check=True)
print(f"\ncreated {target}\nnext: " + ("python3 tools/snap.py look 3,12,24,33,45,58" if ex else "RESEARCH.md + script.txt + the canvas plan, then `python3 src/voice.py --draft && python3 src/build.py` and `python3 tools/snap.py first 0.8,2.6`"))
