"""Tesseract word rectangles and cross-line phrase matches in top-left image coordinates."""

import argparse
import json
import os
import re
from pathlib import Path

from vision_models import model_path


def enclosing(rectangles):
    x = min(r[0] for r in rectangles)
    y = min(r[1] for r in rectangles)
    right = max(r[0] + r[2] for r in rectangles)
    bottom = max(r[1] + r[3] for r in rectangles)
    return [x, y, right - x, bottom - y]


def read_words(image, lang, data_dir):
    from tesserocr import RIL, PyTessBaseAPI

    lines = []
    paragraph = -1
    with PyTessBaseAPI(path=str(data_dir), lang=lang) as api:
        api.SetImage(image)
        api.Recognize()
        iterator = api.GetIterator()
        if iterator is None:
            return lines
        line = None
        while True:
            if iterator.IsAtBeginningOf(RIL.PARA):
                paragraph += 1
            if iterator.IsAtBeginningOf(RIL.TEXTLINE) or line is None:
                line = {"paragraph": paragraph, "words": []}
                lines.append(line)
            word = None if iterator.Empty(RIL.WORD) else iterator.GetUTF8Text(RIL.WORD)
            if word and word.strip():
                x1, y1, x2, y2 = iterator.BoundingBox(RIL.WORD)
                line["words"].append((word.strip(), [x1, y1, x2-x1, y2-y1], iterator.Confidence(RIL.WORD)/100))
            if not iterator.Next(RIL.WORD):
                break
    return [entry for entry in lines if entry["words"]]


def phrase_hits(lines, phrase):
    """Keep columns independent and return word-tight boxes for each intersected line."""
    pattern = re.escape(phrase.strip()).replace(r"\ ", r"\s+").replace(r"\-", r"-\s*")
    if not pattern:
        return []
    paragraphs = {}
    for i, line in enumerate(lines):
        paragraphs.setdefault(line["paragraph"], []).append((i, line))
    hits = []
    for entries in paragraphs.values():
        flat = ""
        spans = []
        for i, line in entries:
            for word, box, _ in line["words"]:
                if flat:
                    flat += " "
                spans.append((len(flat), len(flat) + len(word), i, box))
                flat += word
        for match in re.finditer(pattern, flat, re.IGNORECASE):
            selections = {}
            for start, end, i, box in spans:
                if start < match.end() and end > match.start():
                    selections.setdefault(i, []).append(box)
            hits.append([enclosing(boxes) for boxes in selections.values()])
            if len(hits) == 6:
                return hits
    return hits


def image_at(path, at):
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        with Image.open(path) as source:
            return ImageOps.exif_transpose(source).convert("RGB")
    except UnidentifiedImageError:
        import av
        from native_media import frames_with_times, rotated_rgb

        with av.open(str(path)) as video:
            stream = video.streams.video[0]
            frame = next(frames_with_times(video, stream, at), None)
            if frame is None:
                raise ValueError(f"No video frame at {at} seconds in {path}")
            return Image.fromarray(rotated_rgb(frame[0]))


def ocr(argv):
    from native_media import atomic_output

    parser = argparse.ArgumentParser(prog="ocr", description="Find visible words at an image or video timestamp.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--at", type=float, default=0)
    parser.add_argument("--find", action="append", default=[])
    parser.add_argument("--lang", default=os.environ.get("REELS_OCR_LANG", "eng"))
    args = parser.parse_args(argv)
    if args.at < 0 or args.output.resolve() == args.source.resolve():
        parser.error("Use a nonnegative time and a separate output file.")
    data_dir = os.environ.get("REELS_TESSDATA") or model_path("ocr").parent
    for language in args.lang.split("+"):
        if not language.isalnum() or not (Path(data_dir) / (language + ".traineddata")).is_file():
            parser.error(f"Install {language}.traineddata in REELS_TESSDATA before using --lang {args.lang}.")
    img = image_at(args.source, args.at)
    rows = read_words(img, args.lang, data_dir)
    lines = []
    for row in rows:
        words, boxes, confidences = zip(*row["words"])
        lines.append({"text": " ".join(words), "rect": enclosing(boxes), "conf": round(sum(confidences)/len(words), 4)})
    report = {"source": str(args.source.resolve()), "at": args.at, "size": list(img.size), "lines": lines,
              "finds": {phrase: phrase_hits(rows, phrase) for phrase in args.find}}
    with atomic_output(args.output) as path:
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(lines)} OCR lines -> {args.output}")
