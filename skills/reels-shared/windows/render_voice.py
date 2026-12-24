"""Windows voice chain for the two upstream 30000/1001 EDL renderers."""

import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np
from render_util import HERE, ffmpeg, probe
from scipy import ndimage, signal

SR = 48000
BLOCK = 30 * SR
CEILING = 10 ** (-1.5 / 20)


def samples(frame):
    # Each EDL boundary is rounded independently from the absolute frame number.
    return (frame * SR * 1001 + 15000) // 30000


def mono_samples(source, target, mic="auto", threshold=30.0):
    track = next((s for s in probe(source)["streams"] if s["codec_type"] == "audio"), None)
    if track is None:
        raise ValueError(f"No audio stream in {source}")
    channels = int(track["channels"])
    raw = target.with_suffix(".stereo")
    command = [
        "-i",
        source,
        "-map",
        "0:a:0",
        "-vn",
        "-ar",
        str(SR),
        "-ac",
        str(min(2, channels)),
        "-f",
        "f32le",
        raw,
    ]
    ffmpeg(*command)
    data = np.memmap(raw, dtype="<f4", mode="r").reshape(-1, min(2, channels))
    if mic not in {"auto", "mix", "left", "right"}:
        raise ValueError(f"Unknown mic mode {mic!r}")
    if data.shape[1] == 2 and mic == "auto":
        energy = np.zeros(2)
        for start in range(0, len(data), BLOCK):
            frame = data[start : start + BLOCK : 7].astype("float64")
            energy += np.einsum("ij,ij->j", frame, frame)
        mic = (
            "left"
            if energy[0] > threshold * energy[1]
            else ("right" if energy[1] > threshold * energy[0] else "mix")
        )
    with target.open("wb") as handle:
        for start in range(0, len(data), BLOCK):
            # A view of the final chunk keeps the Windows mapping open after the conversion.
            frame = np.array(data[start : start + BLOCK], copy=True)
            mono = (
                frame[:, 0]
                if data.shape[1] == 1 or mic == "left"
                else frame[:, 1]
                if mic == "right"
                else frame.mean(axis=1)
            )
            handle.write(mono.astype("<f4").tobytes())
    del data
    raw.unlink()
    return np.memmap(target, dtype="<f4", mode="r")


def extract_audio(source, wav, envelope):
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "mono.raw"
        data = mono_samples(source, raw, os.environ.get("REELS_MIC", "mix"))
        ffmpeg("-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", raw, "-c:a", "pcm_s16le", wav)
        with Path(envelope).open("w", encoding="ascii", newline="\n") as out:
            for start in range(0, len(data) // 480 * 480, BLOCK):
                stop = min(start + BLOCK, len(data) // 480 * 480)
                blocks = np.asarray(data[start:stop], dtype="float64").reshape(-1, 480)
                db = 10 * np.log10(np.einsum("ij,ij->i", blocks, blocks) / 480 + 1e-12)
                np.savetxt(out, db, fmt="%.1f")
        del data


def prepare_audio(sources, segs, tmp, work, reel):
    settings = work / "../../source.json"
    preset = json.loads(settings.read_text(encoding="utf-8-sig")) if settings.is_file() else {}
    mode = os.environ.get("REELS_MIC", preset.get("mic", "auto"))
    indices = sorted({segment[2] for segment in segs})
    mics = {
        i: mono_samples(sources[i], tmp / f"mic-{i}.raw", mode, 30.0 if reel else 10**1.2)
        for i in indices
    }
    frames = 0
    with (tmp / "edited.raw").open("wb") as handle:
        for start, end, index in segs:
            count = samples(frames + end - start) - samples(frames)
            src_start = samples(start)
            for pos in range(0, count, BLOCK):
                n = min(BLOCK, count - pos)
                src = mics[index][src_start + pos : src_start + pos + n]
                piece = np.zeros(n, dtype="<f4")
                piece[: len(src)] = src
                if pos == 0:
                    a = min(n, 288)
                    piece[:a] *= np.arange(a) / 288
                if pos + n >= count - 1200:
                    positions = np.arange(pos, pos + n)
                    piece *= np.minimum(1, (count - 1 - positions) / 1200)
                handle.write(piece.tobytes())
            frames += end - start
    mics.clear()
    return np.memmap(tmp / "edited.raw", dtype="<f4", mode="r")


def filtered_chunks(source, fn):
    """Read overlapping windows for short IIR/envelope tails without allocating a film-sized array."""
    for start in range(0, len(source), BLOCK):
        begin = max(0, start - SR)
        end = min(len(source), start + BLOCK)
        values = fn(np.array(source[begin : min(len(source), end + SR)], dtype=np.float64))
        trim = slice(start - begin, end - begin)
        yield start, [x[trim] for x in values]


def passband(freq, kind, samples_in):
    return signal.sosfilt(signal.butter(2, freq, btype=kind, fs=SR, output="sos"), samples_in)


def bands(raw):
    x = passband(90, "highpass", passband(90, "highpass", raw))
    lo = passband(250, "lowpass", passband(250, "lowpass", x))
    hi = passband(250, "highpass", passband(250, "highpass", x))
    voice = passband(4000, "lowpass", passband(400, "highpass", passband(400, "highpass", x)))
    decay = math.exp(-1 / (0.005 * SR))

    def envelope(sample):
        energy = np.square(sample)
        forward = signal.lfilter([1 - decay], [1, -decay], energy)
        backward = signal.lfilter([1 - decay], [1, -decay], energy[::-1])[::-1]
        return (forward + backward) / 2

    return lo, hi, envelope(lo), envelope(voice)


def gain_release(target, seconds):
    """Minimum of a target and an exponential return toward unity, as in the Swift processor."""
    coefficient = math.exp(-1 / (seconds * SR))
    missing = 1 - target
    work = np.empty_like(target)
    # Short chunks avoid overflow in the closed-form cumulative maximum.
    span = 1024
    carry = 0.0
    for start in range(0, len(missing), span):
        values = missing[start : start + span]
        decay = coefficient ** np.arange(1, len(values) + 1)
        damped = np.maximum.accumulate(np.maximum(values / decay, carry)) * decay
        work[start : start + len(values)] = 1 - damped
        carry = damped[-1]
    return work


def clean(source, destination, reel):
    temp = np.memmap(destination, dtype="<f4", mode="w+", shape=source.shape)
    if not reel:
        for start, (x,) in filtered_chunks(source, lambda s: [passband(80, "highpass", s)]):
            temp[start : start + len(x)] = x
        return temp
    levels = [
        (lo[::48].copy(), vo[::48].copy()) for _, (_, _, lo, vo) in filtered_chunks(source, bands)
    ]
    lo, vo = [np.concatenate(values) for values in zip(*levels)]
    loud = np.percentile(vo, 98)
    speech = lo[vo > loud * 0.001]
    cap = np.percentile(speech, 97) if len(speech) else math.inf

    def deplosive(raw):
        low, high, el, ev = bands(raw)
        depth = 10 * np.log10(max(loud, 1e-15) / np.maximum(ev, 1e-15))
        margin = 10 ** (np.clip((30 - depth) / 15, 0, 1))
        ratio = np.minimum(1, cap / np.maximum(el, 1e-24))
        over = (el > loud * 10**-4.5) & (el > ev * margin)
        ratio[over] = np.minimum(ratio[over], ev[over] * margin[over] / el[over])
        gain = gain_release(np.sqrt(ratio), 0.060)
        gain = gain_release(gain[::-1], 0.003)[::-1]
        return [high + low * gain]

    for start, (chunk,) in filtered_chunks(source, deplosive):
        temp[start : start + len(chunk)] = chunk
    return temp


def loudness(x):
    """BS.1770 K weighting and dual-mono absolute/relative gates, 400 ms blocks, 100 ms hops."""
    b1 = [1.5351248596, -2.6916961894, 1.1983928109]
    a1 = [1, -1.6906592932, 0.7324807742]
    a2 = [1, -1.9900474548, 0.9900722504]
    hop = 4800
    power = []
    z1 = np.zeros(2)
    z2 = z1.copy()
    for i in range(0, len(x), BLOCK):
        weighted, z1 = signal.lfilter(b1, a1, x[i : i + BLOCK], zi=z1)
        weighted, z2 = signal.lfilter([1, -2, 1], a2, weighted, zi=z2)
        complete = len(weighted) // hop * hop
        if complete:
            power.extend((weighted[:complete].reshape(-1, hop) ** 2).mean(axis=1) * 2)
        elif len(x) < hop:
            power.append(float(np.mean(weighted**2)) * 2)
    blocks = np.convolve(power, np.ones(4) / 4, mode="valid") if len(power) >= 4 else np.array(power)
    blocks = blocks[blocks > 10 ** ((-70 + 0.691) / 10)]
    if not len(blocks):
        return -math.inf
    gated = blocks[blocks > blocks.mean() * 0.1]
    return -0.691 + 10 * math.log10(float(gated.mean()))


def compress(x, rg, reel):
    level = loudness(x)
    if not math.isfinite(level):
        rg[:] = x
        return
    pregain = 10 ** ((-20 - level) / 20)
    det = math.exp(-1 / (0.010 * SR))
    attack, release = (math.exp(-1 / (s * SR)) for s in (0.005, 0.12))
    ms_state = np.zeros(1)
    gr = 0.0
    hpf = np.vstack([signal.butter(2, 150, "highpass", fs=SR, output="sos")] * 2)
    hp_state = np.zeros((2, 2))
    for start in range(0, len(x), BLOCK):
        sample = np.asarray(x[start : start + BLOCK], dtype="float64") * pregain
        side = sample
        if reel:
            side, hp_state = signal.sosfilt(hpf, side, zi=hp_state)
        ms, ms_state = signal.lfilter([1 - det], [1, -det], side**2, zi=ms_state)
        over = 10 * np.log10(ms + 1e-12) + 26
        target = np.where(over > 3, -over * 2 / 3, -(np.maximum(0, over + 3) ** 2) / 18)
        gains = np.empty(len(sample))
        for i, wanted in enumerate(target):
            coeff = attack if wanted < gr else release
            gr = coeff * gr + (1 - coeff) * wanted
            gains[i] = gr
        rg[start : start + len(sample)] = sample * 10 ** (gains / 20)
    level = loudness(rg)
    if math.isfinite(level):
        makeup = 10 ** ((-14 - level) / 20)
        for i in range(0, len(rg), BLOCK):
            rg[i : i + BLOCK] *= makeup


def effects(samples_in, plan, work):
    folder = Path(os.environ.get("SFX_LIB", HERE.parent / "kit/sfx"))
    levels_file = folder / "levels.json"
    trims = json.loads(levels_file.read_text(encoding="utf-8-sig")) if levels_file.exists() else {}
    turns: dict[str, int] = {}
    for event in plan.get("sfx", []):
        kind = event.get("kind", "")
        if event.get("file"):
            path = work / event["file"]
        else:
            files = sorted(
                p for p in folder.glob("*.wav") if p.stem == kind or p.stem.startswith(kind + "-")
            )
            if not files:
                raise ValueError(f"Supply a local SFX file for {kind!r} in plan.json or SFX_LIB")
            turn = turns.get(kind, 0)
            path = files[turn % len(files)]
            turns[kind] = turn + 1
        if not path.is_file():
            raise ValueError(f"Missing SFX: {path}")
        raw = ffmpeg(
            "-i", path, "-vn", "-ar", str(SR), "-ac", "1", "-f", "f32le", "-", capture_output=True
        ).stdout
        value = np.frombuffer(raw, dtype="<f4")
        peak = np.max(np.abs(value), initial=0)
        start = int(float(event["t"]) * SR)
        at, end = max(0, start), min(len(samples_in), start + len(value))
        if peak > 1e-8 and end > at:
            db = float(event.get("gain", -26)) + float(trims.get(kind, 0))
            samples_in[at:end] += value[at - start : end - start] / peak * 10 ** (db / 20)


def master(sources, segs, work, plan, reel, target):
    with tempfile.TemporaryDirectory(dir=work) as folder:
        tmp = Path(folder)
        edited = prepare_audio(sources, segs, tmp, work, reel)
        cleaned = clean(edited, tmp / "clean.raw", reel)
        raw = tmp / "master.raw"
        mix = np.memmap(raw, dtype="<f4", mode="w+", shape=cleaned.shape)
        compress(cleaned, mix, reel)
        effects(mix, plan, work)

        # Look ahead by 5 ms, recover over 60 ms, and clip a possible inter-window overshoot.
        def limit(values):
            look = int(0.005 * SR)
            bounds = np.minimum(1, CEILING / np.maximum(np.abs(values), 1e-12))
            headroom = ndimage.minimum_filter1d(
                bounds, size=look + 1, origin=-(look // 2), mode="constant", cval=1
            )
            gains = gain_release(headroom, 0.060)
            smooth = signal.lfilter(
                np.ones(look) / look, [1], gains, zi=np.linspace(1 - 1 / look, 1 / look, look - 1)
            )[0]
            return [np.clip(values * smooth, -CEILING, CEILING)]

        final_raw = tmp / "limited.raw"
        with final_raw.open("wb") as handle:
            for start, (piece,) in filtered_chunks(mix, limit):
                tail = int(SR * (0.8 if plan.get("fade", not reel) else 0.06))
                where = np.arange(start, start + len(piece))
                piece *= np.minimum(1, (len(mix) - 1 - where) / tail)
                handle.write(piece.astype("<f4").tobytes())
        del mix, cleaned, edited
        ffmpeg(
            "-f",
            "f32le",
            "-ar",
            str(SR),
            "-ac",
            "1",
            "-i",
            final_raw,
            "-af",
            "pan=stereo|c0=c0|c1=c0",
            "-c:a",
            "pcm_s24le",
            target,
        )
