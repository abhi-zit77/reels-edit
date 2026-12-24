#!/usr/bin/env python3
"""Start a teaser project from the template.

    python3 ~/.claude/skills/saas-product-demo/scripts/new_teaser.py <name or path> --name "Product"

Copies templates/teaser, vendors ae-motion.js (the motion layer, ~/.claude/skills/motion-toolkit), writes silent placeholder
voice and music so it builds and passes the HyperFrames check straight away, and prints the next steps.
A plain name goes in $REELS_HOME (default ~/reels).
"""
import os, pathlib, shutil, subprocess, sys

args = sys.argv[1:]
if not args or args[0].startswith("-"): sys.exit(__doc__)
target = pathlib.Path(args[0]).expanduser()
if not target.is_absolute() and len(target.parts) == 1:
    target = pathlib.Path(os.environ.get("REELS_HOME", "~/reels")).expanduser() / target
target = target.resolve()
venv = pathlib.Path(os.environ.get("REELS_PY") or "~/.cache/reels-edit/venv/bin/python").expanduser()
PY = str(venv) if venv.exists() else sys.executable
name = args[args.index("--name") + 1] if "--name" in args else target.name
skill = pathlib.Path(__file__).resolve().parent.parent
if target.exists(): sys.exit(f"{target} already exists")
shutil.copytree(skill / "templates" / "teaser", target, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
(target / "assets" / "audio" / "src").mkdir(parents=True, exist_ok=True)
for d in ("renders", "final", "work"): (target / d).mkdir(exist_ok=True)
idx = target / "index.html"; idx.write_text(idx.read_text().replace("__NAME__", name))
for f in ("compositions/reveal.html", "compositions/end.html", "compositions/feature.html"):
    p = target / f; p.write_text(p.read_text().replace('"Product"', '"' + name + '"').replace(">Product<", ">" + name + "<"))
ae = skill.parent / "motion-toolkit" / "ae-motion.js"
if not ae.exists(): ae = (pathlib.Path(os.environ.get("REELS_SKILLS_DIR", "~/.claude/skills")).expanduser() / "motion-toolkit/ae-motion.js")
if not ae.exists(): sys.exit("motion-toolkit is not installed (~/.claude/skills/motion-toolkit): install it first")
shutil.copy(ae, target / "assets" / "ae-motion.js")
for tool in ("vo_place.py", "music_build.py"):
    subprocess.run([PY, f"tools/{tool}"], cwd=target, check=True)
subprocess.run([PY, "tools/ducks.py"], cwd=target, check=True)
print(f"""
created {target}
next:
  1. STORY.md + PLAN.md (references/story.md, references/plan-template.md): the pain, the reveal, one claim per feature,
     the CTA checked against the product's site. Get an OK on the plan.
  2. brand: replace assets/brand.css tokens and the scene markup with the product's own UI (its repo's CSS and markup).
  3. voice: a recording or text-to-speech take (references/voice.md) -> work/, transcribe, fill tools/vo.json, python3 tools/vo_place.py
  4. music: pick and arrange (references/music-and-sound.md) -> tools/music.json, python3 tools/music_build.py, tools/ducks.py
  5. npx --yes hyperframes@0.10.41 check, snapshot the seams, render at 30 fps (references/qa-and-render.md)
""")
