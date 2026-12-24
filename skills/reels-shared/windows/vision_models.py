"""Verified, locally cached models for person mattes, foreground, picking and face boxes."""

import argparse
import hashlib
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np

MODELS = {
    "person": (
        "rvm_mobilenetv3_fp32.onnx",
        "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx",
        "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828",
    ),
    "foreground": (
        "u2net.onnx",
        "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx",
        "8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491",
    ),
    "pick": (
        "efficientsam_ti.onnx",
        "https://huggingface.co/spaces/yunyangx/EfficientSAM/resolve/d8dbb1eee73bfb3392aa6f6e8944aeb13f3f4036/efficientsam_ti.onnx",
        "143c3198a7b2a15f23c21cdb723432fb3fbcdbabbdad3483cf3babd8b95c1397",
    ),
    "face": (
        "face_detection_yunet_2023mar.onnx",
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
    "ocr": (
        "eng.traineddata",
        "https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec/eng.traineddata",
        "8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba",
    ),
}

_CUDA_DLL_HANDLES: list[object] = []


def cache_dir():
    return Path(os.environ.get("REELS_MODELS") or Path.home() / ".cache/reels-edit/models").expanduser()


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def model_path(name):
    filename, url, expected = MODELS[name]
    path = cache_dir() / filename
    if path.is_file() and digest(path) == expected:
        return path
    if os.environ.get("REELS_OFFLINE") == "1":
        raise RuntimeError(f"Missing or invalid cached weight: {path}. Preload with native_media.py models {name}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as temp:
        part = Path(temp.name)
    try:
        print(f"Downloading {name} weights to {path}", file=sys.stderr)
        request = Request(url, headers={"User-Agent": "reels-edit-windows"})
        with urlopen(request, timeout=120) as response, part.open("wb") as sink:
            shutil.copyfileobj(response, sink)
        if digest(part) != expected:
            raise ValueError(f"Checksum mismatch for {filename} from {url}")
        try:
            part.replace(path)
        except PermissionError:
            # A concurrent first run can finish, open, and lock the same verified file on Windows.
            if not path.is_file() or digest(path) != expected:
                raise
    finally:
        part.unlink(missing_ok=True)
    return path


def prepare_cuda():
    """Let the Windows loader find the CUDA 12/cuDNN DLLs installed with the GPU wheel."""
    if os.name != "nt":
        return
    import onnxruntime as ort

    if "CUDAExecutionProvider" in ort.get_available_providers():
        if not _CUDA_DLL_HANDLES:
            # cuDNN and CTranslate2 load additional plugins by DLL name after ORT starts.
            site = Path(ort.__file__).resolve().parent.parent
            dirs = sorted(p for p in (site / "nvidia").glob("*/bin") if p.is_dir())
            _CUDA_DLL_HANDLES.extend(os.add_dll_directory(str(p)) for p in dirs)
            if dirs:
                os.environ["PATH"] = os.pathsep.join(map(str, dirs)) + os.pathsep + os.environ.get("PATH", "")
        # Binary mask commands reserve stdout for pixel data.
        with redirect_stdout(sys.stderr):
            ort.preload_dlls()


def session_for(name, device):
    import onnxruntime as ort

    providers = {"cpu": "CPUExecutionProvider", "cuda": "CUDAExecutionProvider"}
    provider = providers[device]
    if provider not in ort.get_available_providers():
        raise RuntimeError(f"{provider} unavailable. Installed providers: {ort.get_available_providers()}")
    if device == "cuda":
        prepare_cuda()
    options = ort.SessionOptions()
    options.intra_op_num_threads = min(4, os.cpu_count() or 1)
    provider_options = {}
    if device == "cuda":
        # Keep convolution autotuning and temporary buffers within laptop GPU memory.
        provider_options = {"cudnn_conv_algo_search": "HEURISTIC", "cudnn_conv_use_max_workspace": "0"}
    session = ort.InferenceSession(
        str(model_path(name)), sess_options=options, providers=[(provider, provider_options)]
    )
    if session.get_providers()[0] != provider:
        raise RuntimeError(f"Requested {provider}, ONNX Runtime initialized {session.get_providers()} instead.")
    session.disable_fallback()
    return session


class Matting:
    """One inference context per contiguous shot. Alpha is returned at source resolution."""

    def __init__(self, kind, device="cpu", fast=False, pick=None):
        self.kind = kind
        self.session = session_for(kind, device)
        self.fast = fast
        self.pick = pick
        self.reset()

    def reset(self):
        self.states = {f"r{i}i": np.zeros((1, 1, 1, 1), np.float32) for i in range(1, 5)}

    def alpha(self, rgb):
        import cv2

        if self.kind == "foreground":
            # U²-Net's training normalization divides by the maximum of this input image.
            small = cv2.resize(rgb, (320, 320), interpolation=cv2.INTER_AREA).astype(np.float32)
            small /= max(1.0, float(small.max()))
            small -= np.array([0.485, 0.456, 0.406], np.float32)
            small /= np.array([0.229, 0.224, 0.225], np.float32)
            name = self.session.get_inputs()[0].name
            output = self.session.get_outputs()[0].name
            raw = self.session.run([output], {name: small.transpose(2, 0, 1)[None]})[0][0, 0]
            spread = float(np.ptp(raw))
            if spread > 1e-5:
                raw = (raw - raw.min()) / spread
            return cv2.resize(np.clip(raw, 0, 1), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_LINEAR)

        image = np.ascontiguousarray(rgb.transpose(2, 0, 1)[None], dtype=np.float32) / 255
        height, width = rgb.shape[:2]
        if self.kind == "pick":
            x, y = self.pick
            coords = np.array([[[[x * (width - 1), y * (height - 1)]]]], np.float32)
            labels = np.ones((1, 1, 1), np.float32)
            logits, iou, _ = self.session.run(None, {
                "batched_images": image, "batched_point_coords": coords, "batched_point_labels": labels,
            })
            best = logits[0, 0, int(np.argmax(iou[0, 0]))]
            return 1.0 / (1.0 + np.exp(-np.clip(best, -30, 30)))

        ratio = min(1.0, (256 if self.fast else 512) / max(width, height))
        values = self.session.run(["pha", "r1o", "r2o", "r3o", "r4o"], {
            "src": image, "downsample_ratio": np.array([ratio], np.float32), **self.states,
        })
        self.states = {f"r{i}i": value for i, value in enumerate(values[1:], 1)}
        return values[0][0, 0]


def faces(files, output_format):
    import cv2
    from PIL import Image, ImageOps

    detector = cv2.FaceDetectorYN.create(str(model_path("face")), "", (320, 320), 0.75)
    for path in files:
        with Image.open(path) as image:
            rgb = np.asarray(ImageOps.exif_transpose(image).convert("RGB"))
        height, width = rgb.shape[:2]
        scale = min(1.0, 640 / max(width, height))
        size = max(32, round(width * scale)), max(32, round(height * scale))
        frame = cv2.cvtColor(cv2.resize(rgb, size), cv2.COLOR_RGB2BGR)
        detector.setInputSize(size)
        _, found = detector.detect(frame)
        if found is None:
            if output_format == "face":
                print(Path(path).name)
            continue
        row = max(found, key=lambda r: r[2])
        x, y, w, h = [float(v) / denom for v, denom in zip(row[:4], size * 2)]
        right, bottom = min(1.0, x + w), min(1.0, y + h)
        x, y = max(0.0, x), max(0.0, y)
        w, h = max(0.0, right - x), max(0.0, bottom - y)
        cx, cy = x + w / 2, y + h / 2
        if output_format == "face":
            print(f"{Path(path).name} x={1920*x:.0f} y={1080*y:.0f} w={1920*w:.0f} h={1080*h:.0f} "
                  f"cx={1920*cx:.0f} cy={1080*cy:.0f}")
        elif output_format == "face-2560":
            print(f"{2560*cx:.1f} {1440*cy:.1f} {2560*w:.1f} {1440*h:.1f}")
        else:
            print(f"{cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")


def preload(args):
    parser = argparse.ArgumentParser(description="Preload and verify model files for offline inference.")
    parser.add_argument("names", nargs="*", metavar="person|foreground|pick|face|ocr")
    names = parser.parse_args(args).names or MODELS
    for name in names:
        if name not in MODELS:
            parser.error(f"Unknown model group: {name}")
        print(model_path(name))
