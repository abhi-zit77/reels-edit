"""Windows media tools. All commands process local files. Use COMMAND --help for arguments."""

import argparse
import os
import sys
import tempfile
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path

import numpy as np
from vision_models import Matting, faces, preload

FILE_MATTES = {
    "matte": ("person", "1080x1920"),
    "pmatte": ("person", "1920x1080"),
    "pmatte916": ("person", "1080x1920"),
    "pmatte-raw": ("person", "1080x1920"),
    "fgmatte": ("foreground", "2560x1440"),
}


@contextmanager
def atomic_output(destination):
    """Keep a usable prior result when decode, inference or encoding fails mid-shot."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=destination.suffix, delete=False) as temp:
        path = Path(temp.name)
    try:
        yield path
        path.replace(destination)
    finally:
        path.unlink(missing_ok=True)


def size_pair(value):
    parts = value.lower().split("x")
    if len(parts) != 2 or not all(x.isdigit() and int(x) > 0 for x in parts):
        raise argparse.ArgumentTypeError("Size must be positive WIDTHxHEIGHT.")
    return tuple(int(x) for x in parts)


def rotated_rgb(frame):
    rgb = frame.to_ndarray(format="rgb24")
    rotation = getattr(frame, "rotation", 0) or 0
    if rotation % 90:
        raise ValueError(f"Unsupported display rotation {rotation}°. Normalize rotation with FFmpeg before matting.")
    return np.ascontiguousarray(np.rot90(rgb, int(rotation / 90) % 4))


def frames_with_times(container, stream, start=0, duration=None):
    """Yield presentation-order decoded frames in the selected half-open time span."""
    origin = (stream.start_time or 0) * stream.time_base
    low = Fraction(str(start))
    high = None if duration is None else low + Fraction(str(duration))
    if start > 0:
        tick = int((origin + low) / stream.time_base)
        container.seek(tick, backward=True, stream=stream)
    for frame in container.decode(stream):
        if frame.pts is None or frame.time_base is None:
            raise ValueError("Source video frame lacks a presentation timestamp.")
        t = frame.pts * frame.time_base - origin
        if t < low:
            continue
        if high is not None and t >= high:
            break
        yield frame, t


class MaskWriter:
    def __init__(self, path, size, rate, time_base, raw):
        import av

        self.raw = self.output = self.stream = None
        self.time_base = time_base
        self.last_pts = None
        self.durations = {}
        if raw:
            self.raw = path.open("wb")
        else:
            self.output = av.open(str(path), "w", format="mp4", options={"movflags": "+faststart"})
            self.stream = self.output.add_stream("libx264", rate=rate or Fraction(30))
            codec = self.stream.codec_context
            codec.width, codec.height = size
            codec.pix_fmt = "yuv420p"
            self.stream.time_base = codec.time_base = time_base
            codec.max_b_frames = 0
            codec.options = {"crf": "8", "preset": "veryfast"}

    def mux(self, packets):
        for packet in packets:
            duration = self.durations.pop(packet.pts, 0)
            if duration:
                packet.duration = duration
            self.output.mux(packet)

    def write(self, gray, elapsed, duration):
        import av

        pts = round(elapsed / self.time_base)
        if self.last_pts is not None and pts <= self.last_pts:
            raise ValueError("Source frame timestamps must be strictly increasing.")
        self.last_pts = pts
        if self.raw:
            self.raw.write(gray.tobytes())
        else:
            frame = av.VideoFrame.from_ndarray(gray, format="gray").reformat(format="yuv420p")
            frame.time_base, frame.pts = self.time_base, pts
            self.durations[pts] = round(duration / self.time_base)
            self.mux(self.stream.encode(frame))

    def close(self, success):
        if self.raw:
            self.raw.close()
        if self.output:
            try:
                if success:
                    self.mux(self.stream.encode(None))
            finally:
                self.output.close()


def matte_file(tool, argv):
    import av
    import cv2

    kind, default_size = FILE_MATTES[tool]
    parser = argparse.ArgumentParser(prog=tool, description="Render one white-on-black mask per source video frame.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--size", default=default_size, type=size_pair)
    parser.add_argument("--fast", action="store_true", help="Use a smaller internal RVM analysis size.")
    parser.add_argument("--smooth", type=float, default=0.35)
    parser.add_argument("--from", dest="start", type=float, default=0.0)
    parser.add_argument("--dur", type=float)
    parser.add_argument("--device", choices=("cpu", "cuda"), default=os.environ.get("REELS_DEVICE", "cpu"))
    args = parser.parse_args(argv)
    if args.source.resolve() == args.output.resolve():
        parser.error("Select a different output path from the source.")
    if not 0 <= args.smooth < 1 or (args.dur is not None and args.dur <= 0):
        parser.error("--smooth must be in [0,1) and --dur must be positive.")
    if tool != "pmatte-raw" and any(n % 2 for n in args.size):
        parser.error("H.264 yuv420p requires an even width and height.")
    model = Matting(kind, args.device, args.fast)
    count = 0
    with av.open(str(args.source)) as source, atomic_output(args.output) as path:
        stream = source.streams.video[0]
        writer = MaskWriter(path, args.size, stream.average_rate, stream.time_base, tool == "pmatte-raw")
        previous = thumb = first = None
        success = False
        try:
            for frame, stamp in frames_with_times(source, stream, args.start, args.dur):
                rgb = rotated_rgb(frame)
                current = cv2.resize(rgb, (32, 18), interpolation=cv2.INTER_AREA)
                if thumb is not None and np.abs(current.astype(np.int16) - thumb).mean() > 60:
                    model.reset()
                    previous = None
                thumb = current
                mask = np.clip(model.alpha(rgb) * 255 + 0.5, 0, 255).astype(np.uint8)
                gray = cv2.resize(mask, args.size, interpolation=cv2.INTER_LINEAR)
                if previous is not None and args.smooth:
                    gray = cv2.addWeighted(gray, 1 - args.smooth, previous, args.smooth, 0)
                previous = gray
                if first is None:
                    first = stamp
                frame_duration = (getattr(frame, "duration", 0) or 0) * frame.time_base
                writer.write(gray, stamp - first, frame_duration)
                count += 1
            if count == 0:
                raise ValueError("No frames in the requested time span.")
            success = True
        finally:
            writer.close(success)
    print(f"{kind}: {count} frames at {args.size[0]}x{args.size[1]} -> {args.output}")


def matte_pipe(tool, argv):
    parser = argparse.ArgumentParser(prog=tool, description="Read raw frames from stdin and emit 8-bit masks on stdout.")
    parser.add_argument("width", type=int)
    parser.add_argument("height", type=int)
    if tool == "lift":
        parser.add_argument("point", nargs="*", type=float, metavar="p")
    parser.add_argument("--device", choices=("cpu", "cuda"), default=os.environ.get("REELS_DEVICE", "cpu"))
    args = parser.parse_args(argv)
    point = getattr(args, "point", [])
    if min(args.width, args.height) < 1 or len(point) not in (0, 2) or any(not 0 <= p <= 1 for p in point):
        parser.error("Expected positive dimensions and optionally a normalized x y pair.")
    kind = "person" if tool == "pmatte-bgra" else "pick" if point else "foreground"
    model = Matting(kind, device=args.device, pick=point)
    channels = 4 if tool == "pmatte-bgra" else 3
    length = args.width * args.height * channels
    while True:
        data = sys.stdin.buffer.read(length)
        if not data:
            break
        if len(data) != length:
            raise ValueError(f"Truncated raw frame: {len(data)} of {length} bytes.")
        rgb = np.frombuffer(data, np.uint8).reshape(args.height, args.width, channels)
        if channels == 4:
            rgb = rgb[:, :, 2::-1]  # BGRA to RGB
        alpha = model.alpha(rgb)
        sys.stdout.buffer.write(np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8).tobytes())
    sys.stdout.buffer.flush()


def main(argv=None):
    from screen_ocr import ocr
    from word_times import transcribe

    argv = sys.argv[1:] if argv is None else argv
    commands = [*FILE_MATTES, "pmatte-bgra", "lift", "face", "face-2560", "face-normalized",
                "ocr", "stt2", "transcribe", "podcast-words", "models"]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__, "\nCommands:", ", ".join(commands))
        return
    tool, *args = argv
    if tool in FILE_MATTES:
        matte_file(tool, args)
    elif tool in ("pmatte-bgra", "lift"):
        matte_pipe(tool, args)
    elif tool in ("face", "face-2560", "face-normalized"):
        parser = argparse.ArgumentParser(prog=tool, description="Detect the widest face in each local still.")
        parser.add_argument("images", nargs="+")
        faces(parser.parse_args(args).images, tool)
    elif tool == "ocr":
        ocr(args)
    elif tool in ("transcribe", "stt2", "podcast-words"):
        transcribe(tool, args)
    elif tool == "models":
        preload(args)
    else:
        raise SystemExit("Unknown command. Choose from: " + ", ".join(commands))


if __name__ == "__main__":
    main()
