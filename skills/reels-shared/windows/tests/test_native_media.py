"""Offline checks; export REELS_TEST_PORTRAIT and REELS_TEST_SPEECH to exercise real models."""

import gc
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native_media import atomic_output, main, matte_file
from screen_ocr import phrase_hits
from vision_models import Matting, faces

PORTRAIT = os.environ.get("REELS_TEST_PORTRAIT")
SPEECH = os.environ.get("REELS_TEST_SPEECH")


def fixture_video(path, pixels):
    base = Fraction(1, 30000)
    with av.open(str(path), "w") as output:
        stream = output.add_stream("libx264", rate=Fraction(30000, 1001))
        stream.codec_context.width, stream.codec_context.height = pixels.shape[1], pixels.shape[0]
        stream.codec_context.pix_fmt = "yuv420p"
        stream.time_base = stream.codec_context.time_base = base
        stream.codec_context.max_b_frames = 0
        for t in [0, 1001, 2300, 3301]:
            frame = av.VideoFrame.from_ndarray(pixels, format="rgb24")
            frame.pts, frame.time_base = t, base
            output.mux(stream.encode(frame))
        output.mux(stream.encode(None))


class TimingAndGeometry(unittest.TestCase):
    def test_failure_preserves_result(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "existing.bin"
            dest.write_bytes(b"good")
            with self.assertRaises(ValueError), atomic_output(dest) as work:
                work.write_bytes(b"partial")
                raise ValueError("inference interrupted")
            self.assertEqual(dest.read_bytes(), b"good")
            self.assertEqual(list(dest.parent.iterdir()), [dest])

    def test_trimmed_variable_frame_times_and_polarity(self):
        with tempfile.TemporaryDirectory(prefix="reels path with spaces ") as folder:
            source = Path(folder) / "timing.mp4"
            target = Path(folder) / "gray.mp4"
            fixture_video(source, np.zeros((64, 96, 3), np.uint8))
            with patch("native_media.Matting") as ctor:
                alpha = np.zeros((64, 96), np.float32)
                alpha[:, :48] = 1
                ctor.return_value.alpha.return_value = alpha
                matte_file("matte", [str(source), str(target), "--size", "96x64", "--from", "0.03", "--dur", "0.08"])
            with av.open(str(target)) as output:
                frames = list(output.decode(video=0))
            self.assertEqual([f.pts * f.time_base for f in frames], [Fraction(0), Fraction(1299, 30000)])
            gray = frames[0].to_ndarray(format="gray")
            self.assertGreater(gray[:, :40].min(), 244)
            self.assertLess(gray[:, 58:].max(), 12)

    def test_ocr_phrase_respects_columns(self):
        rows = [
            {"paragraph": 0, "words": [("the", [3, 2, 15, 10], 1), ("multi-", [20, 2, 18, 10], 1)]},
            {"paragraph": 0, "words": [("day", [2, 18, 15, 10], 1), ("edit", [19, 18, 16, 10], 1)]},
            {"paragraph": 1, "words": [("tool", [70, 18, 12, 10], 1)]},
        ]
        self.assertEqual(phrase_hits(rows, "multi-day"), [[[20, 2, 18, 10], [2, 18, 15, 10]]])
        self.assertEqual(phrase_hits(rows, "edit tool"), [])


@unittest.skipUnless(PORTRAIT, "set REELS_TEST_PORTRAIT to the public NASA astronaut fixture")
class RealVision(unittest.TestCase):
    def test_raw_person_interfaces(self):
        with Image.open(PORTRAIT) as image:
            rgba = np.asarray(image.convert("RGBA").resize((256, 256)))
        cli = Path(__file__).resolve().parents[1] / "native_media.py"
        result = subprocess.run(
            [sys.executable, str(cli), "pmatte-bgra", "256", "256"],
            input=rgba[:, :, [2, 1, 0, 3]].tobytes(), capture_output=True, check=True,
        )
        mask = np.frombuffer(result.stdout, np.uint8).reshape(256, 256)
        self.assertGreater(mask[60, 110], 225)
        self.assertLess(mask[5, 5], 25)
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "sample.mp4", Path(folder) / "mask.gray"
            fixture_video(source, np.ascontiguousarray(rgba[:, :, :3]))
            main(["pmatte-raw", str(source), str(target), "--size", "256x256"])
            raw = np.fromfile(target, np.uint8).reshape(-1, 256, 256)
            self.assertEqual(len(raw), 4)
            self.assertTrue((raw[:, 60, 110] > 225).all())

    def test_mattes_and_face(self):
        with Image.open(PORTRAIT) as image:
            rgb = np.asarray(image.convert("RGB").resize((256, 256)))
        for kind, point in [("person", None), ("foreground", None), ("pick", (0.43, 0.24))]:
            with self.subTest(kind=kind):
                session = Matting(kind, device="cpu", pick=point)
                alpha = session.alpha(rgb)
                self.assertEqual(alpha.shape, (256, 256))
                self.assertTrue(np.isfinite(alpha).all())
                self.assertGreater(alpha[60, 110], 0.8)
                self.assertLess(alpha[5, 5], 0.15)
                if kind == "person":
                    again = session.alpha(rgb)
                    self.assertLess(np.abs(again - alpha).mean(), 0.03)
        with redirect_stdout(io.StringIO()) as result:
            faces([PORTRAIT], "face-normalized")
        cx, cy, width, height = map(float, result.getvalue().split())
        self.assertTrue(0.38 < cx < 0.50 and 0.15 < cy < 0.30)
        self.assertTrue(0.12 < width < 0.30 and 0.12 < height < 0.30)

    def test_ocr_image(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "screen.png"
            out = Path(folder) / "screen.json"
            img = Image.new("RGB", (900, 230), "white")
            draw = ImageDraw.Draw(img)
            draw.text((45, 48), "Project timeline", fill="black", font=ImageFont.load_default(size=48))
            img.save(source)
            main(["ocr", str(source), str(out), "--find", "timeline"])
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(report["size"], [900, 230])
            self.assertIn("timeline", report["lines"][0]["text"].lower())
            self.assertLess(report["finds"]["timeline"][0][0][2], report["lines"][0]["rect"][2])
            Image.new("RGB", (320, 200), "white").save(source)
            main(["ocr", str(source), str(out), "--find", "timeline"])
            blank = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(blank["lines"], [])
            self.assertEqual(blank["finds"], {"timeline": []})


@unittest.skipUnless(SPEECH, "set REELS_TEST_SPEECH to the public spoken JFK test fixture")
class RealSpeech(unittest.TestCase):
    def test_original_words_in_jsonl(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "words.jsonl"
            main(["stt2", SPEECH, str(out), "7"])
            words = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
            self.assertIn("country", " ".join(word["w"] for word in words).lower())
            self.assertTrue(all(0 <= w["s"] <= w["e"] <= 7 for w in words))
            self.assertEqual([w["s"] for w in words], sorted(w["s"] for w in words))


@unittest.skipUnless(PORTRAIT and SPEECH and os.getenv("REELS_TEST_CUDA") == "1", "enable optional CUDA fixtures")
class RealCuda(unittest.TestCase):
    def test_accelerated_matte_and_speech(self):
        import onnxruntime as ort

        with Image.open(PORTRAIT) as image:
            rgb = np.asarray(image.convert("RGB").resize((512, 512)))
        cpu = Matting("person", device="cpu").alpha(rgb)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            options = ort.SessionOptions()
            options.enable_profiling = True
            options.profile_file_prefix = str(Path(folder) / "gpu-profile")
            with patch.object(ort, "SessionOptions", return_value=options):
                engine = Matting("person", device="cuda")
            try:
                gpu = engine.alpha(rgb)
            finally:
                profile = Path(engine.session.end_profiling())
                del engine
                gc.collect()
            trace = json.loads(profile.read_text(encoding="utf-8"))
            gpu_nodes = sum(item.get("args", {}).get("provider") == "CUDAExecutionProvider" for item in trace)
            self.assertGreater(gpu_nodes, 0)
            difference = float(np.abs(cpu - gpu).mean())
            self.assertLess(difference, 0.01)
            out = Path(folder) / "gpu-words.jsonl"
            main(["stt2", SPEECH, str(out), "7", "--device", "cuda"])
            words = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
            self.assertIn("country", " ".join(w["w"] for w in words).lower())
            self.assertTrue(all(0 <= w["s"] <= w["e"] <= 7 for w in words))
            print(f"{gpu_nodes} CUDA node executions, mean absolute alpha difference {difference:.6g}, "
                  f"{len(words)} timestamped words.")


if __name__ == "__main__":
    unittest.main()
