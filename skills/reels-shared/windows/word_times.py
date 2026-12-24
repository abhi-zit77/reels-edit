"""Word timings for original speech using Faster-Whisper and CTranslate2."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from vision_models import cache_dir, prepare_cuda


def spoken_language(value=None):
    value = value or os.environ.get("REELS_LANG", "auto")
    return None if value.lower() == "auto" else value.lower().replace("_", "-").split("-")[0]


def load_whisper(model=None, device=None, language=None):
    language = spoken_language(language)
    model = model or os.environ.get("REELS_WHISPER") or ("small.en" if language == "en" else "small")
    device = device or os.environ.get("REELS_DEVICE", "cpu")
    if device not in ("cpu", "cuda"):
        raise ValueError("REELS_DEVICE must be cpu or cuda.")
    if device == "cuda":
        prepare_cuda()
    from faster_whisper import WhisperModel

    compute = os.environ.get("REELS_COMPUTE") or ("int8" if device == "cpu" else "float16")
    if model.endswith(".en") and language not in (None, "en"):
        raise ValueError(f"Use a multilingual Whisper model to transcribe {language}.")
    return WhisperModel(
        model, device=device, compute_type=compute, download_root=str(cache_dir() / "whisper"),
        local_files_only=os.environ.get("REELS_OFFLINE") == "1",
    )


def ffmpeg_path():
    return os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"


def transcribe(tool, argv):
    from native_media import atomic_output

    parser = argparse.ArgumentParser(prog=tool, description="Write timed words in seconds relative to the selected audio.")
    parser.add_argument("source", type=Path)
    if tool in ("stt2", "podcast-words"):
        parser.add_argument("output", type=Path)
    else:
        parser.add_argument("-o", "--out", dest="output", type=Path)
    if tool == "stt2":
        parser.add_argument("max_seconds", nargs="?", type=float)
    parser.add_argument("--from", dest="start", type=float, default=0)
    parser.add_argument("--dur", type=float)
    parser.add_argument("--lang", "--language")
    parser.add_argument("--model")
    parser.add_argument("--device", choices=("cpu", "cuda"))
    args = parser.parse_args(argv)
    duration = args.dur if args.dur is not None else getattr(args, "max_seconds", None)
    if args.start < 0 or (duration is not None and duration <= 0):
        parser.error("Start must be nonnegative and duration positive.")
    output = args.output or args.source.with_suffix(".words.json")
    if output.resolve() == args.source.resolve():
        parser.error("Select a different output path from the recording.")
    language = spoken_language(args.lang)
    model = load_whisper(args.model, args.device, args.lang)
    podcast = tool == "podcast-words"
    words = []
    with tempfile.TemporaryDirectory(prefix="reels-words-") as temp:
        audio = args.source
        if args.start or duration is not None:
            audio = Path(temp) / "excerpt.wav"
            cmd = [ffmpeg_path(), "-nostdin", "-v", "error", "-ss", str(args.start), "-i", str(args.source)]
            if duration is not None:
                cmd += ["-t", str(duration)]
            subprocess.run(cmd + ["-vn", "-ac", "1", "-ar", "16000", str(audio)], check=True)
        segments, _ = model.transcribe(
            str(audio), task="transcribe", language=language, word_timestamps=True, beam_size=5,
            vad_filter=podcast, vad_parameters={"min_silence_duration_ms": 300} if podcast else None,
            condition_on_previous_text=not podcast,
        )
        for segment in segments:
            for w in segment.words or ():
                if not w.word.strip():
                    continue
                start = round(w.start, 3)
                end = round(w.end, 3)
                if duration is not None:
                    if start >= duration:
                        continue
                    end = min(end, duration)
                row = {"s": start, "e": end, "w": w.word if tool == "stt2" else w.word.strip()}
                if podcast:
                    row["p"] = round(w.probability, 3)
                words.append(row)
    if podcast:
        for i, word in enumerate(words):
            if word["e"] - word["s"] < 0.08:
                following = words[i + 1]["s"] if i + 1 < len(words) else word["s"] + 0.08
                if duration is not None:
                    following = min(following, duration)
                word["e"] = round(max(word["s"], min(word["s"] + 0.08, following)), 3)
    with atomic_output(output) as path, path.open("w", encoding="utf-8", newline="\n") as sink:
        if tool == "stt2":
            for word in words:
                sink.write(json.dumps(word, ensure_ascii=False) + "\n")
        else:
            json.dump(words, sink, indent=1, ensure_ascii=False)
            sink.write("\n")
    print(f"{len(words)} words -> {output}")
