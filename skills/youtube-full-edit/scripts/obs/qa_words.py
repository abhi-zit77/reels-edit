"""qa_words.py <work> [out.srt]: transcribe the edit's own voice track and check it against the words that should be there.

Extra words mean a removed word leaked in; missing words mean a cut clipped one. The source transcript and the new one
disagree a little on their own (it's two runs of the recognizer), so read each hit in context. With out.srt, the new
transcript (already in edit time) becomes the captions file.
"""
import difflib, json, re, subprocess, sys

W = sys.argv[1]
import os
import emap
from config import load, load_words, tool_command
CFG = load(W)

if not (os.path.exists(f"{W}/edit_words.jsonl") and os.path.getmtime(f"{W}/edit_words.jsonl") > os.path.getmtime(f"{W}/voice_raw.wav")):
    subprocess.run([*tool_command("stt2"), f"{W}/voice_raw.wav", f"{W}/edit_words.jsonl"], check=True, capture_output=True)
got = [json.loads(l) for l in open(f"{W}/edit_words.jsonl") if l.strip()]
ws = load_words(W)
REMOVE = CFG["remove"]
gone = {i for a, b in REMOVE for i in range(a, b + 1)}
want = []
for i, w in enumerate(ws):
    if i in gone: continue
    m = (w["s"] + w["e"]) / 2
    t = emap.edit(m, False)
    sg = next((s for s in emap.SEGS if s["s"] <= m <= s["e"]), None)
    if t is not None and sg and sg["speed"] == 1: want.append(dict(w=w["w"], t=t))

norm = lambda s: re.sub(r"[^a-z0-9$']", "", s.lower())
A, B = [norm(w["w"]) for w in want], [norm(w["w"]) for w in got]
sm = difflib.SequenceMatcher(None, A, B, autojunk=False)
extra, missing = [], []
for op, a0, a1, b0, b1 in sm.get_opcodes():
    if op == "equal": continue
    if b1 > b0 and op in ("insert", "replace"):
        extra.append((got[b0]["s"], " ".join(g["w"].strip() for g in got[b0:b1]), " ".join(w["w"].strip() for w in want[a0:a1])))
    if a1 > a0 and op == "delete":
        missing.append((want[a0]["t"], " ".join(w["w"].strip() for w in want[a0:a1])))
print(f"words: expected {len(A)}, heard {len(B)}, matched {sum(b.size for b in sm.get_matching_blocks())} "
      f"({100 * sm.ratio():.1f}% similar)")
print(f"\nheard but not expected ({len(extra)}): edit time, heard -> expected")
for t, h, e in extra: print(f"  {emap.fmt(t)}  {h!r} -> {e!r}")
print(f"\nexpected but not heard ({len(missing)}):")
for t, e in missing: print(f"  {emap.fmt(t)}  {e!r}")

if len(sys.argv) > 2:      # captions: one line per cue, at most 42 characters, broken at pauses and sentence ends
    cues, cur = [], []
    for k, w in enumerate(got):
        cur.append(w)
        text = " ".join(x["w"].strip() for x in cur)
        nxt = got[k + 1] if k + 1 < len(got) else None
        gap = nxt["s"] - w["e"] if nxt else 9
        end = w["w"].strip()[-1:] in ".?!"
        if (not nxt or gap > 0.6 or (end and len(text) > 18) or len(text) > 34 or w["e"] - cur[0]["s"] > 5.5
                or (nxt and len(text) + len(nxt["w"]) > 42)):
            cues.append((cur[0]["s"], w["e"] + 0.15 if not nxt else min(w["e"] + 0.15, nxt["s"]), text)); cur = []
    cues = [(a, max(b, min(a + 0.7, cues[n + 1][0] if n + 1 < len(cues) else a + 0.7)), x) for n, (a, b, x) in enumerate(cues)]
    for k, (a, b, x) in enumerate(cues):
        for pat, rep in CFG["fix"].items(): x = re.sub(pat, rep, x)
        cues[k] = (a, b, x)
    ts = lambda t: f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(round(t % 1 * 1000)) % 1000:03d}"
    with open(sys.argv[2], "w") as f:
        for n, (a, b, text) in enumerate(cues, 1):
            f.write(f"{n}\n{ts(a)} --> {ts(b)}\n{text}\n\n")
    print(f"\n{len(cues)} captions -> {sys.argv[2]}")
