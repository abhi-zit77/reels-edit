#!/usr/bin/env python3
"""mix.py: the sound, made to loop. Voice -14 LUFS, true peak under -1.6; music UNDER dB below it (plan.MUSIC["under"], 19.5); a soft whoosh under the comet, one peaking on each burn and on the loop.
The music never fades: the bar after the last frame is the first bar. The mix is made three times round and the middle one is kept, so tails carry over the loop. -> assets/audio/mix.wav"""
import subprocess, os, re, numpy as np
from plan import *
os.chdir(P); D = NF * FR; SR = 48000; N = round(D * SR); UNDER = MUSIC.get("under", 19.5); SFX = "assets/sfx/"
def ff(a): subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
def rd(f, af="anull"): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-af", af, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).astype(np.float64)
def loud(f):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-map", "0:a", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr; s = r[r.rindex("Integrated loudness"):]
    return float(re.search(r"I:\s+(-?[\d.]+)", s)[1]), float(re.search(r"Peak:\s+(-?[\d.]+)", s)[1])
def wr_(f, a): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", f], input=a.astype(np.float32).tobytes(), check=True)
# ---- the music, as a loop of whole bars, eased by a percent or two to the length of the picture. plan.MUSIC = dict(bar=seconds of one bar, splice=(second, bars it skips back)) or nothing: then it is worked out here. The bundled bed runs at 72 bpm: a bar is 240 / 72 s
def i(t):
    return int(round(t * SR))

has_bed = MUSIC.get("enabled", True) and os.path.isfile("assets/audio/music.wav")
if has_bed:
    BAR = MUSIC.get("bar", 240 / 72); NB = MUSIC.get("bars", max(1, round(D / BAR))); L0 = NB * BAR; tempo = L0 / D; HAVE = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "assets/audio/music.wav"], capture_output=True, text=True).stdout)
    def alike(T, back):                                                     # how much the half second before the splice sounds like the half second it jumps to: spectrum and level
        q = lambda t: np.log1p(np.abs(np.fft.rfft(M_[int(t * 8000):int(t * 8000) + 4000] * np.hanning(4000)))[:1500] * 8); a, b = q(T - .25), q(T - back - .25); return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)) - abs(a.sum() - b.sum()) / (a.sum() + b.sum() + 1e-9)
    if "splice" in MUSIC: T, BACK = MUSIC["splice"][0], MUSIC["splice"][1] * BAR
    elif L0 + .6 <= HAVE: T, BACK = L0 / 2, 0.                              # long enough as it is: nothing is skipped
    else:
        M_ = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", "assets/audio/music.wav", "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32); lo = int(np.ceil((L0 + .6 - HAVE) / BAR)); C_ = []
        for k in range(lo, int(HAVE / BAR) - 3):
            for t in np.arange((k + 2) * BAR, min(HAVE, L0) - 2 * BAR, BAR / 4): C_.append((alike(t, k * BAR) - .01 * (k - lo), t, k * BAR))
        assert C_, "the music is too short for this reel: use a longer track"
        _, T, BACK = max(C_)
    print("music: %d bars, played at %.3f, %s" % (NB, tempo, "no splice" if not BACK else "at %.2f s it goes back %d bars" % (T, round(BACK / BAR))), "" if abs(tempo - 1) < .025 else "| MORE THAN 2.5 % OFF SPEED: change the length or use another track")
    m = rd("assets/audio/music.wav"); X = i(.45)
    fade = np.sin(np.linspace(0, np.pi / 2, X))[:, None]; h = X // 2; a = m[:i(T) + h].copy(); b = m[i(T - BACK) - h:i(L0 - BACK) + i(.5)].copy(); a[-X:] *= fade[::-1]; b[:X] *= fade; loop = np.zeros((len(a) - X + len(b), 2)); loop[:len(a)] += a; loop[len(a) - X:] += b
    n0 = i(L0); tail = loop[n0:].copy() * np.cos(np.linspace(0, np.pi / 2, len(loop) - n0))[:, None]; loop = loop[:n0]; loop[:len(tail)] += tail * .7                                    # what rings past the end rings on under the start
    wr_("assets/audio/_loop3.wav", np.vstack([loop] * 3)); B_ = rd("assets/audio/_loop3.wav", "atempo=%.6f" % tempo); bed = B_[N:2 * N].copy(); w_ = i(.04); r_ = np.linspace(0, 1, w_)[:, None]; bed[:w_] = B_[2 * N:2 * N + w_] * (1 - r_) + bed[:w_] * r_; os.remove("assets/audio/_loop3.wav")
    # (the last 40 ms of wrap are cross-faded, so the join is continuous to the sample)
    db = lambda q: 20 * np.log10(np.sqrt((q ** 2).mean()) + 1e-9); R2 = np.vstack([bed, bed]); print("music level each .5 s: over the loop", [round(db(R2[N + i(k * .5):N + i(k * .5 + .5)]), 1) for k in range(-5, 5)], "| over the splice", [round(db(bed[i(T / tempo + k * .5):i(T / tempo + k * .5 + .5)]), 1) for k in range(-4, 4)])
else:
    bed = np.zeros((N, 2))
v = rd("assets/audio/voice.wav"); V = np.zeros((N, 2)); V[:min(N, len(v))] = v[:N]; e = i(.02); V[min(N, len(v)) - e:min(N, len(v))] *= np.linspace(1, 0, e)[:, None]
S = np.zeros((3 * N, 2))
def put(f, peak, at, db):
    w = rd(f) * 10 ** (db / 20)
    for k in range(3):
        s = i(at + k * D - peak)
        if s < 0 or s >= 3 * N: continue
        z = w[:3 * N - s]; S[s:s + len(z)] += z
if LIGHT and "whoosh" in LIGHT: put(SFX + "whoosh_soft.wav", .35, LIGHT["whoosh"], -16)
for bn, *_ in BURNS: put(SFX + "whoosh_1.wav", .35, bn * FR, -14)
if LOOP: put(SFX + "whoosh_1.wav", .35, D, -14)
wr_("assets/audio/_v.wav", np.vstack([V] * 3)); wr_("assets/audio/_m.wav", np.vstack([bed] * 3)); wr_("assets/audio/_s.wav", S)
vg = -14 - loud("assets/audio/voice.wav")[0]; mg = -14 - UNDER - loud("assets/audio/music.wav")[0] if has_bed else 0.0
for it in range(2):
    g = "[0:a]volume=%.2fdB,asplit[v][k];[1:a]volume=%.2fdB[m0];[m0][k]sidechaincompress=threshold=0.06:ratio=1.5:attack=80:release=700[m1];[v][m1][2:a]amix=3:normalize=0,aresample=192000,alimiter=limit=0.785:attack=3:release=60:level=0,aresample=48000,atrim=start_sample=%d:end_sample=%d,asetpts=N/SR/TB[a]" % (vg, mg, N, 2 * N)
    ff(["-i", "assets/audio/_v.wav", "-i", "assets/audio/_m.wav", "-i", "assets/audio/_s.wav", "-filter_complex", g, "-map", "[a]", "-c:a", "pcm_s24le", "assets/audio/mix.wav"]); l, pk = loud("assets/audio/mix.wav"); vg += -14 - l; mg += -14 - l
for f in ("_v", "_m", "_s"): os.remove("assets/audio/%s.wav" % f)
z = rd("assets/audio/mix.wav"); j = np.vstack([z[-4800:], z[:4800]]).mean(1); d = np.abs(np.diff(j)); print("mix %.1f LUFS, peak %.1f, %.3f s | step across the loop %.4f, usual step %.4f (99.9 %% %.4f) | level 0.1 s before / after %.1f / %.1f dB" % (l, pk, len(z) / SR, d[4799], np.median(d), np.quantile(d, .999), *[20 * np.log10(np.sqrt((q ** 2).mean()) + 1e-9) for q in (j[:4800], j[4800:])]))
