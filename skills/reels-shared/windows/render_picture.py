"""Frame-addressed EDL cut, camera move and layout compositor for the Windows port."""

import math
import os
import re
import subprocess
from contextlib import ExitStack, contextmanager
from pathlib import Path

import cv2
import numpy as np
from render_util import binary, display_size, video

FPS = 30000 / 1001
RATIONAL = "30000/1001"


@contextmanager
def reader(path, start, size, count=None, pixel_format="bgr24"):
    width, height = size
    cmd = [
        binary("ffmpeg"),
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-threads",
        "2",
        "-filter_threads",
        "2",
        "-ss",
        f"{start:.9f}",
        "-i",
        str(path),
        "-an",
        "-sn",
        "-map",
        "0:v:0",
        "-vf",
        f"fps={RATIONAL},scale={width}:{height}:flags=lanczos,setsar=1",
        "-pix_fmt",
        pixel_format,
        "-threads",
        "2",
    ]
    if count is not None:
        cmd.extend(["-frames:v", str(count)])
    proc = subprocess.Popen([*cmd, "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    assert proc.stdout is not None
    try:
        yield proc.stdout
    finally:
        # An outgoing graphics lane can have more frames than the transition needs.
        # Stop its writer before closing the pipe so expected early stops stay quiet.
        if proc.poll() is None:
            proc.terminate()
        proc.wait()
        proc.stdout.close()


def decoded(stream, size):
    width, height = size
    raw = stream.read(width * height * 3)
    if not raw:
        return None
    if len(raw) != width * height * 3:
        raise ValueError("Decoder ended inside a video frame")
    return np.frombuffer(raw, np.uint8).reshape(height, width, 3)


def easing(x, points):
    if x <= 0 or x >= 1:
        return max(0.0, min(1.0, x))
    x1, y1, x2, y2 = points
    u = x
    for _ in range(10):
        a = 1 - u
        dx = 3 * a * a * x1 + 6 * a * u * (x2 - x1) + 3 * u * u * (1 - x2)
        if abs(dx) < 1e-7:
            break
        error = 3 * a * a * u * x1 + 3 * a * u * u * x2 + u**3 - x
        u = max(0, min(1, u - error / dx))
    return 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u * u * y2 + u**3


class Graphics:
    """Read only the incoming/outgoing tracks needed at the current time."""

    def __init__(self, folder, size):
        self.folder = folder
        self.size = size
        self.active = {}
        self.used = set()

    def frame(self, section, suffix, t):
        path = self.folder / f"{section['name']}{suffix}.mp4"
        now = max(0, math.floor((t - section["start"]) * FPS + 0.5))
        key = (path, section["start"])
        self.used.add(key)
        if key not in self.active:
            if not path.is_file():
                raise ValueError(f"Missing rendered section {path}")
            context = reader(path, now / FPS, self.size)
            self.active[key] = [context, context.__enter__(), now - 1, None]
        state = self.active[key]
        while state[2] < now:
            frame = decoded(state[1], self.size)
            if frame is None:
                # Graphic tails can end during a transition; use their final registered frame.
                if state[3] is None:
                    raise ValueError(f"Rendered section ends before requested time: {path}")
                break
            state[2] += 1
            state[3] = frame
        return state[3]

    def release(self, all_tracks=False):
        for path in list(self.active):
            if all_tracks or path not in self.used:
                self.active.pop(path)[0].__exit__(None, None, None)
        self.used.clear()


class Compositor:
    def __init__(self, work, plan, size, duration):
        self.w, self.h = size
        self.k = self.w / 3840
        self.total = duration
        self.rect = np.array([0, 0, self.w, self.h], dtype=float)
        self.card = self.box(plan.get("card", {"x": 2400, "y": 92, "w": 1360, "h": 1900}))
        self.pip = self.box(plan.get("pip", {"x": 80, "y": 80, "w": 1120, "h": 630}))
        self.zooms = sorted(plan.get("zooms", []), key=lambda z: z["t"])
        self.sections = sorted(plan.get("sections", []), key=lambda s: s["start"])
        if not self.sections or self.sections[0]["start"] > 0:
            self.sections.insert(0, {"name": "head", "layout": "FULL", "start": 0.0, "kind": "none"})
        for s in self.sections:
            if s["layout"] not in {"FULL", "SPLIT", "HERO", "TAKE"} or s.get("kind", "none") not in {
                "opaque",
                "overlay",
                "none",
            }:
                raise ValueError(f"Unsupported section {s}")
            name = Path(s["name"])
            if not name.name or name.is_absolute() or ".." in name.parts:
                raise ValueError(f"Invalid graphic name: {s['name']}")
        self.gfx = Graphics(work / "gfx", size)

    def box(self, d):
        box = np.array([float(d[key]) for key in ("x", "y", "w", "h")])
        if min(box[2:]) <= 0:
            raise ValueError("Camera rectangles must have positive width and height")
        return box * self.k

    def zoom(self, t):
        z, x = 1.0, 0.0
        for event in self.zooms:
            if event["t"] > t:
                break
            d = event.get("dur", 0)
            p = 1 if d <= 0 else easing((t - event["t"]) / d, (0.72, 0, 0.22, 1.1))
            z += (event["s"] - z) * p
            x += (event.get("x", 0) - x) * p
        return z, x

    def background(self, s, t):
        if s.get("kind") == "opaque":
            return self.gfx.frame(s, "", t)
        return None

    def target(self, layout):
        return self.rect if layout == "FULL" else self.card if layout == "SPLIT" else self.pip

    def crop(self, layout):
        if layout == "SPLIT":
            w = self.h * self.card[2] / self.card[3]
            return np.array([np.clip(0.51 * self.w - w / 2, 0, self.w - w), 0, w, self.h], dtype=float)
        return self.rect

    def fit(self, head, crop, rect, boxness, under):
        if boxness <= 0.001 and rect[2] >= self.w - 1:
            return head
        x, y, w, h = rect
        cx, cy, cw, ch = crop
        k = h / ch
        matrix = np.array([[k, 0, x + (w - cw * k) / 2 - cx * k], [0, k, y - cy * k]], dtype=float)
        picture = cv2.warpAffine(head, matrix, (self.w, self.h), flags=cv2.INTER_CUBIC)
        radius, ring = 56 * self.k * boxness, 8 * self.k * boxness

        def mask(x, y, w, h, r):
            m = np.zeros((self.h, self.w), np.uint8)
            x0, y0 = round(x), round(y)
            x1, y1 = round(x + w) - 1, round(y + h) - 1
            rad = max(0, min(round(r), (x1 - x0) // 2, (y1 - y0) // 2))
            cv2.rectangle(m, (x0 + rad, y0), (x1 - rad, y1), 255, -1)
            cv2.rectangle(m, (x0, y0 + rad), (x1, y1 - rad), 255, -1)
            for a, b in (
                (x0 + rad, y0 + rad),
                (x1 - rad, y0 + rad),
                (x0 + rad, y1 - rad),
                (x1 - rad, y1 - rad),
            ):
                cv2.circle(m, (int(a), int(b)), int(rad), (255,), -1, cv2.LINE_AA)
            return m.astype("float32") / 255

        shadow = mask(x, y + 24 * self.k, w, h, radius)
        shade = cv2.GaussianBlur(shadow, (0, 0), max(0.01, 34 * self.k)) * (0.6 * boxness)
        base = cv2.blendLinear(under, np.zeros_like(under), 1 - shade, shade)
        border = mask(x - ring, y - ring, w + 2 * ring, h + 2 * ring, radius + ring) * min(1, boxness)
        base = cv2.blendLinear(base, np.full_like(under, (0, 107, 255)), 1 - border, border)
        inside = mask(x, y, w, h, radius)
        return cv2.blendLinear(base, picture, 1 - inside, inside)

    def overlay(self, s, t, base, weight):
        if weight <= 0:
            return base
        black = self.gfx.frame(s, "_k", t)
        white = self.gfx.frame(s, "_w", t)
        over = cv2.add(black, cv2.multiply(base, cv2.absdiff(white, black), scale=1 / 255))
        return cv2.addWeighted(base, 1 - weight, over, weight, 0)

    def dark(self):
        return np.full((self.h, self.w, 3), (10, 8, 8), np.uint8)

    def still(self, s, t, head):
        layout = s["layout"]
        if layout == "FULL":
            return self.overlay(s, t, head, 1) if s.get("kind") == "overlay" else head
        base = self.background(s, t)
        if base is None:
            base = self.dark()
        return (
            base
            if layout == "TAKE"
            else self.fit(head, self.crop(layout), self.target(layout), 1, base)
        )

    def whip(self, a, b, u, vertical):
        d = self.h if vertical else self.w
        cut = max(0, min(d, round(easing(u, (0.8, 0, 0.2, 1)) * d)))
        if vertical:
            result = np.concatenate((a[cut:], b[:cut]), axis=0)
        else:
            result = np.concatenate((a[:, cut:], b[:, :cut]), axis=1)
        blur = max(1, round(math.sin(math.pi * min(1, u)) * 90 * self.k))
        return cv2.blur(result, (1, blur) if vertical else (blur, 1), borderType=cv2.BORDER_REPLICATE)

    def frame(self, head, t):
        idx = max(i for i, s in enumerate(self.sections) if s["start"] <= t + 1e-8)
        s = self.sections[idx]
        prev = self.sections[idx - 1] if idx else s
        lay, old, elapsed = s["layout"], prev["layout"], t - s["start"]
        take = idx and "TAKE" in {old, lay} and elapsed < 0.34
        morph = idx and not take and old != lay and elapsed < 0.48
        whipping = idx and not take and old == lay and lay != "FULL" and elapsed < 0.24
        m = easing(elapsed / 0.48, (0.70, 0, 0.20, 1.1)) if morph else 1
        k = min(1, max(0, m))
        z, x = self.zoom(t)
        if lay != "FULL" and not (take and old == "FULL"):
            keep = max(0, 1 - m) if morph and old == "FULL" else 0
            z, x = 1 + (z - 1) * keep, x * keep
        if z != 1 or x != 0:
            fx, fy = 0.51 * self.w, 0.40 * self.h
            shift = np.clip(x * self.w, -(z - 1) * (self.w - fx), (z - 1) * fx)
            mat = np.array([[z, 0, (1 - z) * fx + shift], [0, z, (1 - z) * fy]], float)
            head = cv2.warpAffine(
                head, mat, (self.w, self.h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )
        if take:
            result = self.whip(self.still(prev, t, head), self.still(s, t, head), elapsed / 0.34, True)
        elif lay == "TAKE":
            result = self.still(s, t, head)
        elif lay == "FULL" and not morph:
            result = head
        else:
            initial = old if morph else lay
            crop = self.crop(initial) * (1 - k) + self.crop(lay) * k
            rect = self.target(initial) * (1 - m) + self.target(lay) * m
            boxness = (initial != "FULL") * (1 - k) + (lay != "FULL") * k
            bg = self.background(s, t)
            previous = self.background(prev, t) if (morph or whipping) else None
            if bg is None:
                bg = previous if previous is not None else self.dark()
            elif previous is not None:
                bg = (
                    self.whip(previous, bg, elapsed / 0.24, False)
                    if whipping
                    else cv2.addWeighted(previous, 1 - k, bg, k, 0)
                )
            result = self.fit(head, crop, rect, boxness, bg)
        if (
            not take
            and idx
            and prev.get("kind") == "overlay"
            and (morph or (elapsed < 0.3 and lay == old == "FULL"))
        ):
            result = self.overlay(prev, t, result, max(0, 1 - (m * 2.2 if morph else elapsed / 0.3)))
        if not take and s.get("kind") == "overlay":
            result = self.overlay(s, t, result, max(0, min(1, (m - 0.5) * 2)) if morph else 1)
        self.gfx.release()
        if self.total - t < 0.8:
            result = cv2.convertScaleAbs(result, alpha=max(0, (self.total - t) / 0.8))
        return result


def cut_format(source, size):
    """Keep planar camera chroma and bit depth through the plain-cut path."""
    source_format = source.get("pix_fmt", "")
    match = re.fullmatch(r"yuv(420|422|444)p(?:(10|12)le)?", source_format)
    chroma, depth = match.groups() if match else ("444", "10")
    fmt = f"yuv{chroma}p{depth + 'le' if depth else ''}"
    w, h = size
    cw = w if chroma == "444" else (w + 1) // 2
    ch = (h + 1) // 2 if chroma == "420" else h
    return fmt, (w * h + 2 * cw * ch) * (2 if depth else 1)


def picture(sources, segments, audio, plan, work, output, reel, option):
    total = sum(b - a for a, b, _ in segments)
    first, end = 0, total
    source_info = video(sources[0])
    size = display_size(source_info) if reel else (3840, 2160)
    if option:
        if reel:
            raise ValueError("render_reel accepts only the optional 'audio' argument")
        fourk = option.startswith("4k:")
        time, length = map(float, option.removeprefix("4k:").split(":"))
        first = round(time * FPS)
        end = min(total, first + round(length * FPS))
        if first < 0 or end <= first:
            raise ValueError("Invalid output preview range")
        if not fourk:
            size = (1920, 1080)
    w, h = size
    raw_format, frame_bytes = cut_format(source_info, size) if reel else ("bgr24", w * h * 3)
    output_format = raw_format if reel else "yuv420p"
    hevc = not option or option.startswith("4k:")
    codec = os.environ.get("REELS_BASE_CODEC", "hevc" if hevc else "h264").lower()
    if codec not in {"hevc", "h264"}:
        raise ValueError("REELS_BASE_CODEC must be hevc or h264")
    profile = (
        ["-c:v", "libx265", "-tag:v", "hvc1", "-x265-params", "log-level=error"]
        if codec == "hevc"
        else ["-c:v", "libx264"]
    )
    color = []
    frame_color = []
    if reel:
        for prop, flag, param in (
            ("color_primaries", "-color_primaries", "color_primaries"),
            ("color_transfer", "-color_trc", "color_trc"),
            ("color_space", "-colorspace", "colorspace"),
            ("color_range", "-color_range", "range"),
        ):
            value = source_info.get(prop)
            if value and value not in {"unknown", "unspecified"}:
                color += [flag, value]
                frame_color.append(f"{param}={value}")
    if frame_color:
        color.extend(["-vf", "setparams=" + ":".join(frame_color)])
    compositor = None if reel else Compositor(work, plan, size, total / FPS)
    cmd = [
        binary("ffmpeg"),
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        raw_format,
        "-s",
        f"{w}x{h}",
        "-framerate",
        RATIONAL,
        "-i",
        "-",
        "-ss",
        f"{first / FPS:.9f}",
        "-i",
        str(audio),
        "-map",
        "0:v",
        "-map",
        "1:a:0",
        "-t",
        f"{(end - first) / FPS:.9f}",
        *profile,
        "-preset",
        "fast",
        "-crf",
        "16",
        "-pix_fmt",
        output_format,
        *color,
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        str(output),
    ]
    with ExitStack() as stack:
        proc = stack.enter_context(subprocess.Popen(cmd, stdin=subprocess.PIPE))
        assert proc.stdin is not None
        stack.callback(proc.stdin.close)
        if compositor:
            stack.callback(compositor.gfx.release, True)
        timeline = 0
        for a, b, index in segments:
            lo, hi = max(timeline, first), min(timeline + b - a, end)
            if hi > lo:
                with reader(
                    sources[index], (a + lo - timeline) / FPS, size, hi - lo, raw_format
                ) as stream:
                    for n in range(lo, hi):
                        raw = stream.read(frame_bytes)
                        if len(raw) != frame_bytes:
                            raise ValueError(
                                f"Source ends before EDL frame {a + n - timeline} in {sources[index]}"
                            )
                        if compositor:
                            frame = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
                            raw = compositor.frame(frame, n / FPS).tobytes()
                        proc.stdin.write(raw)
            timeline += b - a
        proc.stdin.close()
        if code := proc.wait():
            raise subprocess.CalledProcessError(code, cmd)
