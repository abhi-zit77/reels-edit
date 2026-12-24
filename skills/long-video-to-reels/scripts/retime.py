"""retime.py: re-time a reel's words from its own audio. reel_cut.py runs it at the end; standalone:
    python3 retime.py <work> <reel dir>        (re-reads edl.json, words_asr.json or words.json)

Why: a caption that shows a word before it is said spoils it. The long transcript stamps a word's start where the
previous word ended, so after every pause the next word (and its caption, card word or page change) can land up to a
second early.

How: the reel's voice is split into phrases at every pause of 0.12 s or more (the envelope), each phrase is transcribed
on its own (a short slice that starts in silence gets true word starts), and the words are matched back in order. A
phrase's first word never starts before the voice does. Words the slices didn't hear keep their old time, kept in
order. words_asr.json keeps reel_cut's original times; retime_cache.json keeps each slice's transcript.
Needs stt2 (setup.sh builds it): $REELS_STT2, or $REELS_HOME/_tools/stt2.
"""
import difflib, hashlib, json, os, re, shutil, statistics, subprocess, sys, tempfile, wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel_paths import TOOLS, source_info, tool_command, work_of  # noqa: E402

GAP = 12                        # a pause of 12 frames (0.12 s) or more splits phrases
FR = 1001 / 30000


def _n(w): return re.sub(r"[^a-z0-9%$']", "", w.lower())


def _find_stt2(rd, works):
    if os.name == "nt" and not os.environ.get("REELS_STT2"):
        return tool_command("stt2")
    for p in [os.environ.get("REELS_STT2", ""), f"{TOOLS}/stt2", f"{rd}/../tools/stt2"] + [f"{w}/tools/stt2" for w in works]:
        if p and os.path.isfile(p) and os.access(p, os.X_OK): return [p]
    return None


def _act(src):
    """a source's "clearly speaking" envelope level: reel_cut's own value, else worked out the same way"""
    if hasattr(src, "ACT"): return src.ACT
    v = sorted(src.RAW)
    return max(-60.0, min(-30.0, v[int(0.9 * (len(v) - 1))] - 20.0))


def run(rd, segs, words):
    """segs: [(start frame, end frame, source)] in play order, source with .work and .RAW; words: reel_cut's list"""
    stt2 = _find_stt2(rd, [s.work for _, _, s in segs])
    if not stt2:
        print("retime: skipped, no stt2 found (set REELS_STT2). Words keep the transcript's times, which run early after pauses.")
        return words
    json.dump(words, open(f"{rd}/words_asr.json", "w"), indent=0)
    env = {**os.environ, "REELS_LANG": source_info(work_of(rd)).get("lang", "en-US")}
    # ---- the reel's envelope and voice, segment by segment
    SR, total_f = 48000, sum(e - s for s, e, _ in segs)
    renv, pcm, c0 = [], bytearray(), 0
    wavs = {}
    for s2, e2, src in segs:
        a, lev = s2 * FR, _act(src)
        k0, k1 = round(c0 * FR * 100), round((c0 + e2 - s2) * FR * 100)
        for k in range(k0, k1):
            renv.append(src.RAW[max(0, min(src.n - 1, round((a + k / 100 - c0 * FR) * 100)))] - lev)    # dB over "speaking"
        if src.work not in wavs:
            w = wave.open(f"{src.work}/audio.wav")
            if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() != SR:
                print(f"retime: skipped, {src.work}/audio.wav is not 48 kHz 16-bit mono"); return words
            wavs[src.work] = w
        w = wavs[src.work]
        n0, n1 = round(c0 * FR * SR), round((c0 + e2 - s2) * FR * SR)
        w.setpos(max(0, round(a * SR))); chunk = w.readframes(n1 - n0)
        pcm += chunk + b"\0\0" * (n1 - n0 - len(chunk) // 2)
        c0 += e2 - s2
    # ---- phrases: speech runs split at pauses of GAP frames or more, and at every cut (the join of two takes
    #      confuses the recognizer: "or | meta" came back a word off)
    N = len(renv)
    cuts, c = [], 0
    for s2, e2, _ in segs[:-1]: c += e2 - s2; cuts.append(round(c * FR * 100))
    cutset, runs, k = set(cuts), [], 0
    while k < N:
        if renv[k] > 0:
            j = k + 1
            while j < N and renv[j] > 0 and j not in cutset: j += 1
            if runs and k - runs[-1][1] < GAP and not any(runs[-1][1] <= x <= k for x in cuts): runs[-1][1] = j
            else: runs.append([k, j])
            k = j
        else: k += 1
    slices = []
    for i, (p0, p1) in enumerate(runs):
        g0 = p0 - (runs[i - 1][1] if i else 0)
        g1 = (runs[i + 1][0] if i + 1 < len(runs) else N) - p1
        lo = max([0] + [x for x in cuts if x <= p0]); hi = min([N] + [x for x in cuts if x >= p1])
        slices.append((max(lo, p0 - min(25, g0 // 2)), min(hi, p1 + min(25, g1 // 2)), p0))
    # ---- transcribe each slice (cached by its audio)
    cpath = f"{rd}/retime_cache.json"
    cache = json.load(open(cpath)) if os.path.exists(cpath) else {}
    tmp = tempfile.mkdtemp(prefix="retime")
    heard = []                  # (norm word, s, e, first in its slice, voice onset of the slice)
    for a, b, onset in slices:
        raw = bytes(pcm[a * SR // 100 * 2:b * SR // 100 * 2])
        key = hashlib.md5(raw).hexdigest()
        if key not in cache:
            wp, jp = f"{tmp}/s.wav", f"{tmp}/s.jsonl"
            with wave.open(wp, "wb") as o:
                o.setnchannels(1); o.setsampwidth(2); o.setframerate(SR); o.writeframes(raw)
            if os.path.exists(jp): os.remove(jp)
            subprocess.run([*stt2, wp, jp], check=True, env=env)
            cache[key] = [[x["w"].strip(), x["s"], x["e"]] for x in map(json.loads, open(jp)) if x["w"].strip()] if os.path.exists(jp) else []
        for j, (w_, s_, e_) in enumerate(cache[key]):
            heard.append((_n(w_), a / 100 + s_, a / 100 + e_, j == 0, onset / 100))
    json.dump(cache, open(cpath, "w"))
    shutil.rmtree(tmp, ignore_errors=True)
    # ---- match back in order
    old = [dict(w) for w in words]
    sm = difflib.SequenceMatcher(None, [_n(w["w"]) for w in words], [h[0] for h in heard], autojunk=False)
    new = {}
    for blk in sm.get_matching_blocks():
        for d in range(blk.size):
            i, h = blk.a + d, heard[blk.b + d]
            s = max(h[1], h[4] - 0.03) if h[3] else h[1]
            if abs(s - words[i]["s"]) <= 1.5: new[i] = (s, h[2])
    total = total_f * FR
    for i, w in enumerate(words):
        if i in new: w["s"], w["e"] = new[i]
    # unmatched words stay in order between their neighbours
    for i, w in enumerate(words):
        if i in new: continue
        lo = words[i - 1]["s"] + 0.05 if i else 0.0
        hi = next((words[j]["s"] - 0.05 for j in range(i + 1, len(words)) if j in new), total)
        w["s"] = min(max(w["s"], lo), max(lo, hi))
    for i, w in enumerate(words):
        w["s"] = round(min(w["s"], total - 0.05), 3)
        w["e"] = round(min(total, max(w["e"], w["s"] + 0.05)), 3)
    json.dump(words, open(f"{rd}/words.json", "w"), indent=0)
    d = [w["s"] - o["s"] for w, o in zip(words, old)]
    big = [f'{w["w"]} {x:+.2f}' for w, x in zip(words, d) if abs(x) >= 0.15]
    print(f"retime: {len(new)}/{len(words)} words re-timed from {len(slices)} phrases; median shift {statistics.median(d):+.2f} s; "
          f"{len(big)} moved 0.15 s or more" + (": " + ", ".join(big[:24]) + (" ..." if len(big) > 24 else "") if big else ""))
    return words


if __name__ == "__main__":
    WORK, RD = sys.argv[1], sys.argv[2]
    sys.argv = [sys.argv[0], WORK, RD]
    kj = json.load(open(f"{RD}/keep.json"))
    edl = json.load(open(f"{RD}/edl.json"))
    src = os.path.join(RD, "words_asr.json")
    ws = json.load(open(src if os.path.exists(src) else f"{RD}/words.json"))

    class _S:
        def __init__(self, work):
            self.work = work; self.RAW = [float(x) for x in open(f"{work}/env.txt")]; self.n = len(self.RAW)
    srcs = [_S(WORK)] + [_S(os.path.expanduser(v["work"]) if isinstance(v, dict) else v) for v in kj.get("sources", {}).values()]
    run(RD, [(s[0], s[1], srcs[s[2] if len(s) > 2 else 0]) for s in edl["segments"]], ws)
