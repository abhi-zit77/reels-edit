#!/usr/bin/env python3
"""Narration → word timings. The picture is timed to work/words.json ([word, start, end] per script word).

  python3 src/voice.py --draft [words_per_second]   timings from script.txt alone (no audio): block the scenes
                                                     before paying for a voice take
  python3 src/voice.py <take in work/> [speed]      a real take: level it, trim the pauses, transcribe it, line the
                                                     transcript up with script.txt, write assets/audio/vo.wav

Either way, if work/anchors.json and work/music.json exist, short holds are added so chosen words start on
the music's events. anchors.json is a list, in script order:
  [{"word": 21, "event": "hit1", "offset": 0.05, "slots": {"9": 1}}, ...]
"word" must start at the event's time + offset; the silence needed to get there is shared between "slots"
(script word index: share), which are words to pause AFTER, somewhere between the previous anchor and this
one. Pick slots where the picture wants a beat anyway (after a big word). "event" may also be a number of seconds.
"""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import json, os, pathlib, subprocess, difflib, re, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 48000
# pacing lives in project.json → "pace": keep / keep_long = the longest pause left inside a sentence / after a
# full stop when trimming; min_stop / min_comma = the least quiet there must be after a full stop / a comma
# (0 = leave as spoken). A calm film wants about 0.2 / 0.42 / 0.5 / 0.28; a fast one 0.17 / 0.36 / 0 / 0.
CFG = json.load(open(ROOT / "project.json"))
PACE = {"keep": 0.17, "keep_long": 0.36, "min_stop": 0.0, "min_comma": 0.0, **CFG.get("pace", {})}
LUFS = CFG.get("voice_lufs", -15)          # level the voice is evened to; lower it if tools/levels.py says the render is loud
HF = CFG.get("hyperframes") or "hyperframes" # the HyperFrames CLI to run with npx; "hyperframes@0.10.41" pins a version
KEEP, KEEP_LONG = PACE["keep"], PACE["keep_long"]
mine = (ROOT / "script.txt").read_text().split()
(ROOT / "work").mkdir(exist_ok=True)

def dec(path, extra=()):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), *extra, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()

def transcribe(tr):
    """word timings for tr/vo.wav: faster-whisper through the reels-shared skill, else HyperFrames' own recogniser"""
    out = tr / "transcript.json"; out.unlink(missing_ok=True); log = ""
    skills = pathlib.Path(os.environ.get("CLAUDE_SKILLS_DIR", "~/.claude/skills")).expanduser()
    tool, venv = skills / "reels-shared" / "tools" / "transcribe.py", pathlib.Path(os.environ.get("REELS_PY") or "~/.cache/reels-edit/venv/bin/python").expanduser()
    if tool.exists():
        r = subprocess.run([str(venv) if venv.exists() else sys.executable, str(tool), "vo.wav", "-o", "transcript.json"], cwd=tr, capture_output=True, text=True)
        log = r.stderr or r.stdout
        if out.exists(): return [{"text": w["w"], "start": w["s"], "end": w["e"]} for w in json.load(open(out))]
    r = subprocess.run([*hf_argv(HF), "transcribe", "vo.wav", "--json"], cwd=tr, capture_output=True, text=True)
    if out.exists(): return json.load(open(out))
    sys.exit("speech recognition gave no transcript. Run the repo's install.sh (it sets up faster-whisper). The first run downloads\n"
             "a speech model and needs a connection. Last output:\n" + (log or r.stderr or r.stdout)[-600:])

def holds_for(words):
    ap, mp = ROOT / "work" / "anchors.json", ROOT / "work" / "music.json"
    if not (ap.exists() and mp.exists()): return {}
    ev = json.load(open(mp)); hold = {}; moved = 0.0
    for a in json.load(open(ap)):
        target = (ev[a["event"]] if isinstance(a["event"], str) else float(a["event"])) + a.get("offset", 0.0)
        need = target - (words[a["word"]][1] + moved)
        if need < -0.03: print(f'!! anchor "{mine[a["word"]]}" ({a["word"]}) cannot be met: the voice is {-need:.2f} s late for {a["event"]}. Move the anchor to a later word or an earlier event.')
        need = max(0.0, need); tot = sum(a["slots"].values())
        for k, share in a["slots"].items(): hold[int(k)] = round(need * share / tot, 3)
        moved += need
    if hold: print("holds:", {f"{k}:{mine[k]}": v for k, v in sorted(hold.items())})
    return hold

draft = sys.argv[1:2] == ["--draft"]
if draft:
    pace = float(sys.argv[2]) if len(sys.argv) > 2 else 2.6
    avg = sum(len(re.sub(r"\W", "", w)) or 1 for w in mine) / len(mine); t = 0.0; words = []
    for w in mine:
        d = max(0.12, (len(re.sub(r"\W", "", w)) or 1) / avg * 0.78 / pace)
        words.append([w, round(t, 2), round(t + d, 2)])
        t += d + (KEEP_LONG if w[-1] in ".?!:" else KEEP if w[-1] in ",;—" else 0.22 / pace * 0.35)
    v = None
else:
    RAW = ROOT / "work" / sys.argv[1]; SPEED = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    if not RAW.exists(): sys.exit(f"no take at work/{sys.argv[1]}: save the narration audio in work/ and give its file name")
    x = dec(RAW, ("-af", f"highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2,loudnorm=I={LUFS}:TP=-1.5:LRA=9"))
    mono = np.abs(x).max(axis=1); h = SR // 100
    env = np.array([mono[i:i + h].max() for i in range(0, len(mono) - h, h)]); sil = env < 0.012
    segs = []; pos = 0.0; i = 0
    while i < len(sil):
        if sil[i]:
            j = i
            while j < len(sil) and sil[j]: j += 1
            a, b = i * 0.01, j * 0.01; keep = KEEP_LONG if b - a >= 0.4 else KEEP
            if a > 0.05 and b - a > keep + 0.05:
                segs.append((pos, a + keep / 2)); pos = b - keep / 2
            i = j
        else: i += 1
    segs.append((pos, len(x) / SR))
    xf = int(0.008 * SR); out = np.zeros((0, 2), dtype=np.float32)
    for k, (a, b) in enumerate(segs):
        s = x[int(a * SR):int(b * SR)].copy()
        if k and len(out) > xf and len(s) > xf:
            r = np.linspace(0, 1, xf)[:, None]; out[-xf:] = out[-xf:] * (1 - r) + s[:xf] * r; s = s[xf:]
        out = np.concatenate([out, s])
    (ROOT / "assets" / "audio").mkdir(parents=True, exist_ok=True)
    vo = ROOT / "assets" / "audio" / "vo.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", f"atempo={SPEED},alimiter=limit=0.84", "-c:a", "pcm_s24le", str(vo)], input=out.tobytes(), check=True)
    tr = ROOT / "work" / "tr"; tr.mkdir(exist_ok=True)
    subprocess.run(["cp", str(vo), str(tr / "vo.wav")], check=True)
    asr = transcribe(tr)
    nums = {"30": "thirty", "1": "one", "2": "two", "3": "three", "10": "ten", "100": "hundred"}
    norm = lambda s: nums.get(re.sub(r"[^a-z0-9']", "", s.lower().replace("’", "'")), re.sub(r"[^a-z0-9']", "", s.lower().replace("’", "'")))
    a = [norm(t) for t in mine]; b = [norm(w.get("text") or w.get("word")) for w in asr]
    times = [None] * len(mine); heard = [w.get("text") or w.get("word") for w in asr]
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal": print(f'  heard differently at word {i1}: script "{" ".join(mine[i1:i2])}" / heard "{" ".join(heard[j1:j2])}"')
        if tag == "equal":
            for k in range(i2 - i1): times[i1 + k] = (asr[j1 + k]["start"], asr[j1 + k]["end"])
        elif j2 > j1:   # heard differently: spread the span evenly over the script words
            s, e = asr[j1]["start"], asr[j2 - 1]["end"]; n = max(1, i2 - i1)
            for k in range(i2 - i1): times[i1 + k] = (s + (e - s) * k / n, s + (e - s) * (k + 1) / n)
    for i, t in enumerate(times):
        if t is None:
            p = times[i - 1][1] if i else 0.0; times[i] = (p, p + 0.15)
    for i in range(1, len(times)):          # keep them in order: no word starts before the last one, or ends after the next starts
        times[i] = (max(times[i][0], times[i - 1][0] + 0.02), times[i][1])
        times[i - 1] = (times[i - 1][0], min(max(times[i - 1][1], times[i - 1][0]), times[i][0]))
    times[-1] = (times[-1][0], max(times[-1][1], times[-1][0] + 0.05))
    words = [[mine[i], round(times[i][0], 2), round(times[i][1], 2)] for i in range(len(mine))]
    print(f"{len(mine)} script words; {len(asr)} heard" + ("" if len(asr) == len(mine) else "  ← differs: see the lines above. A word split or joined by the recogniser is harmless; a dropped or added word means fix the line or retake"))
    v = dec(vo)

hold = holds_for(words)
MIN_STOP, MIN_COMMA = PACE["min_stop"], PACE["min_comma"]
for i in range(len(words) - 1):
    gap = words[i + 1][1] - words[i][2]; want = MIN_STOP if mine[i][-1] in ".?!:" else MIN_COMMA if mine[i][-1] in ",;" else 0
    if want - gap > 0.03: hold[i] = round(hold.get(i, 0) + want - gap, 3)
for i in sorted(hold, reverse=True):     # last one first, so earlier times stay valid
    if v is not None and hold[i] > 0:
        fd = int(0.006 * SR); r = np.linspace(1, 0, fd)[:, None]
        a0, b0 = int((words[i][2] - 0.06) * SR), int((words[i + 1][1] + 0.02) * SR)
        m = np.abs(v[a0:b0]).max(axis=1); win = int(0.02 * SR)
        q = min(range(0, max(1, len(m) - win), win // 4), key=lambda k: m[k:k + win].max()) + a0 + win // 2
        head, tail = v[:q].copy(), v[q:].copy(); head[-fd:] *= r; tail[:fd] *= r[::-1]
        v = np.concatenate([head, np.zeros((int(hold[i] * SR), 2), dtype=np.float32), tail])
    for w in words[i + 1:]: w[1] = round(w[1] + hold[i], 2); w[2] = round(w[2] + hold[i], 2)
if v is not None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", str(ROOT / "assets" / "audio" / "vo.wav")], input=v.tobytes(), check=True)
json.dump(words, open(ROOT / "work" / "words.json", "w"), ensure_ascii=False)
end = words[-1][2]
print(("DRAFT timings (no audio). " if draft else "") + f"voice {end:.2f} s; pace {len(mine) / end:.2f} words/s")
print(" ".join(f"{i}:{w}@{s}" for i, (w, s, _) in enumerate(words)))
