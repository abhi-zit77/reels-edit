#!/usr/bin/env python3
"""Load the built film in headless Chrome (HyperFrames validate) and save what the scenes logged: every sound event
(pop, rise, typing, scene change, sfx()), every clip (vid), how many stills, and the scenes. Page errors from the
scene code are printed too: a broken scene shows up here first.

    python3 tools/events.py            -> work/events.json   (exit 1 if the page has a script error)
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import json, pathlib, re, subprocess, sys

root = pathlib.Path(__file__).resolve().parent.parent
HF = json.load(open(root / "project.json")).get("hyperframes") or "hyperframes"
MARK = "CLEAN_EXPLAINER_EVENTS:"
EXPECTED = re.compile(r"assets/(plates|stills)/")      # clips and stills that don't exist yet are normal before plates


def strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)


def run(args):
    r = subprocess.run(hf_argv(HF) + args, cwd=root, capture_output=True, text=True)
    return (r.stdout or "") + "\n" + (r.stderr or "")


def parse(txt):
    ev, errs = None, []
    i = txt.find("{")
    if i >= 0:
        try:
            j = json.JSONDecoder().raw_decode(txt[i:])[0]
            for k in ("errors", "warnings"):
                for w in j.get(k, []) or []:
                    t = w.get("text", "") if isinstance(w, dict) else str(w)
                    if MARK in t: ev = json.loads(t.split(MARK, 1)[1])
                    elif k == "errors" and not EXPECTED.search(t + str(w.get("url", "") if isinstance(w, dict) else "")): errs.append(t)
            if ev is None:
                for s in strings(j):
                    if MARK in s: ev = json.loads(s.split(MARK, 1)[1]); break
        except Exception:
            pass
    if ev is None and MARK in txt:          # plain-text output: take the JSON object right after the marker
        try: ev = json.JSONDecoder().raw_decode(txt.split(MARK, 1)[1].replace('\\"', '"'))[0]
        except Exception: pass
    return ev, errs


if not (root / "compositions" / "film.html").exists():
    sys.exit("build first: python3 src/build.py")
out = run(["validate", "--json", "--no-contrast", "--timeout", "8000"])
ev, errs = parse(out)
if ev is None:                               # newer CLIs fold validate into check
    out2 = run(["check", "--json"])
    ev, errs2 = parse(out2); errs += errs2; out += out2
if ev is None:
    print(out[-2500:])
    sys.exit("!! the page never logged its events: the scene code probably threw before the end of build(). "
             "Look for the error above, or open the film with `npx " + HF + " preview`.")
json.dump(ev, open(root / "work" / "events.json", "w"))
kinds = {}
for e in ev["sfx"]: kinds[e[1]] = kinds.get(e[1], 0) + 1
print(f"events: {len(ev['sfx'])} sounds ({', '.join(f'{k} {n}' for k, n in sorted(kinds.items()))}), "
      f"{len(ev['plates'])} clips {[p['id'] for p in ev['plates']]}, {ev['stills']} stills, {len(ev['scenes'])} scenes")
words = json.load(open(root / "work" / "words.json"))
said = set(ev.get("said", []))
miss = [i for i in range(len(words)) if i not in said]
if miss:
    runs, a = [], miss[0]
    for x, y in zip(miss, miss[1:] + [None]):
        if y != x + 1: runs.append((a, x)); a = y
    print("!! script words no say() shows (the narration is the type: every word should be on screen): "
          + ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in runs[:12]) + (" ..." if len(runs) > 12 else ""))
if errs:
    print("!! page errors:")
    for e in dict.fromkeys(errs): print("   ", e[:300])
    sys.exit(1)
