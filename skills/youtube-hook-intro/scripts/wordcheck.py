"""wordcheck.py: put each word of the hook on the moment it is said.

Transcript stamps mark a word's start up to 0.45 s early, so a caption built on them shows a word before it is spoken,
which viewers notice. Work on the EDIT audio (<part>/edit_audio.wav, written by render_reel), after the cut is final.

  python3 hook.py --dump-onsets                              # hook_onsets.json = the stamps
  python3 wordcheck.py env  AUDIO 19.0-20.3 22.1-23.2         # loudness in 20 ms steps (-dB): gaps between words show as 35+
  python3 wordcheck.py hear AUDIO 19.85-20.5 24.9-26.4        # what the recogniser hears in each slice on its own
  python3 wordcheck.py set  hook_onsets.json "these@19.32=19.50" "AI@19.62=19.80"

How to read it: a word starts where the level comes up out of a gap. Confirm with `hear`: a slice that starts at the
onset still contains the word; one that starts 0.15 s later has lost it. `set` only ever moves a word LATER, keeps the
order and keeps words at least 0.04 s apart. Automatic aligners (growing prefixes, 1 s slices)
move words wrongly; the stamps plus hand corrections where the envelope and a slice agree is what works.
Check first: a word after a pause, a number, the last word before a cut, the first word after a cut."""
import sys, os, json, subprocess, struct, math, tempfile

sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import FFMPEG as FF, tool_command


def env(audio, a, b):
    raw = subprocess.run([FF, "-v", "error", "-ss", str(a), "-to", str(b), "-i", audio, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    n = len(raw) // 2
    s = struct.unpack(f"<{n}h", raw)
    out = []
    for i, k in enumerate(range(0, n - 160, 160)):
        r = math.sqrt(sum(v * v for v in s[k:k + 160]) / 160) + 1
        if i % 10 == 0: out.append(f"[{a + i * .02:.1f}]")
        out.append(str(int(-20 * math.log10(r / 32768))))
    return " ".join(out)


def hear(audio, a, b):
    tmp = tempfile.mkdtemp()
    wp, jp = f"{tmp}/s.wav", f"{tmp}/s.jsonl"
    subprocess.run([FF, "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", audio, "-ac", "1", "-ar", "16000",
                    "-af", "afade=t=in:d=0.006,adelay=300,apad=pad_dur=0.6", wp])
    subprocess.run([*tool_command("stt2"), wp, jp], capture_output=True)
    return " ".join(json.loads(l)["w"].strip() for l in open(jp)) if os.path.exists(jp) else "?"


def set_(path, fixes):
    d = json.load(open(path))
    for f in fixes:
        key, t = f.rsplit("=", 1)
        w, s0 = key.rsplit("@", 1)
        hit = [x for x in d if x["w"] == w and abs(x["s0"] - float(s0)) < .011]
        if len(hit) != 1: sys.exit(f"{f}: {len(hit)} words match {w!r} at stamp {s0}")
        if float(t) < hit[0]["s0"]: sys.exit(f"{f}: that moves the word earlier than its stamp; only move words later")
        hit[0]["s"] = float(t)
    for a, b in zip(d, d[1:]):
        if b["s"] < a["s"] + .04: sys.exit(f"order: {a['w']}@{a['s']:.2f} then {b['w']}@{b['s']:.2f}; move the second one too")
    json.dump(d, open(path, "w"))
    print(f"{len(fixes)} words moved;", sum(1 for x in d if x["s"] != x["s0"]), "differ from their stamps in all")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd in ("env", "hear"):
        for x in sys.argv[3:]:
            a, b = map(float, x.split("-"))
            print(f"{a:8.2f}-{b:8.2f}  " + (env(sys.argv[2], a, b) if cmd == "env" else hear(sys.argv[2], a, b)))
    elif cmd == "set": set_(sys.argv[2], sys.argv[3:])
    else: print(__doc__)
