# Windows media tools

Run these from the fork root in PowerShell after the Windows installation. The same scripts ship inside the project’s installed `reels-shared` folder. The original style entry points call them automatically.

~~~powershell
$python = '.\.venv\Scripts\python.exe'
$native = '.\skills\reels-shared\windows\native_media.py'
& $python $native models person foreground pick face ocr
& $python $native transcribe '.\clips\camera.mp4' -o '.\work\words.json'
& $python $native matte '.\work\cut.mp4' '.\work\person-mask.mp4' --size 1080x1920 --smooth 0.12
& $python $native ocr '.\work\screen.mp4' '.\work\screen.json' --at 1.2 --find 'Export video'
~~~

## Model and file contracts

| Command | Windows implementation | What an edit receives |
| --- | --- | --- |
| `matte`, `pmatte`, `pmatte916` | RVM MobileNetV3 FP32. Four recurrent states carry information between successive frames. | White-person, black-background H.264. The first selected frame starts at zero and subsequent frames keep their source presentation intervals. Default sizes are respectively 1080×1920, 1920×1080 and 1080×1920. |
| `pmatte-raw`, `pmatte-bgra` | RVM for the stacked-captions raw grayscale file and the gradient style’s BGRA input pipe. | One 8-bit mask per source frame. |
| `fgmatte` | U²-Net salient foreground on each frame, with the requested temporal smoothing. | 2560×1440 broad foreground by default. A foreground object such as a microphone can stay with the speaker. |
| `lift W H [x y]` | EfficientSAM with a point inside the intended instance. Without a point, U²-Net extracts salient foreground. | RGB24 on stdin, one 8-bit grayscale mask per frame on stdout. The shared cutout tool merges the mask into VP9 WebM alpha. Coordinates are normalized within the crop. |
| `face`, `face-2560`, `face-normalized` | OpenCV YuNet finds the largest detected face by width. | The named 1920×1080 rectangle, 2560×1440 numeric center and dimensions, or normalized center and dimensions expected by the calling style. |
| `ocr` | Tesseract LSTM through tesserocr with `tessdata_best`. | UTF-8 JSON with source image dimensions, lines, confidence and top-left pixel boxes for `--find` matches. |
| `transcribe`, `podcast-words`, `stt2` | Faster-Whisper with word timestamps, using CTranslate2. | Existing formats for the style, including `w`, `s`, `e` arrays, podcast probability `p`, and one word per line for long edits. Times are relative to the selected audio. |

`--from` and `--dur` on file mattes select a half-open time span. Infer a person matte on the same cut, crop and orientation used in the composition. `--size` defines the output dimensions. A source of another aspect ratio needs the same framing transform on both picture and matte. The `--smooth` value is the previous frame’s weight. Fast hand motion often needs less smoothing. Across a large visual discontinuity, the tool resets its recurrent state and the smoothing history.

The `person`, `ground`, `both` and `lift` cutout modes are accessible through `reels-shared/tools/cutout.py`. For a selected subject use `--crop X,Y,W,H --pick x,y`. Inspect fast movement, hair, glasses, hands and a microphone against both light and dark artwork. When a selected subject leaves the anchor or overlaps another object, split the shot and place a new point inside the intended subject. Recheck face margins at each head turn. A low-resolution or occluded subject can require a hand-corrected mask or crop.

## Model cache and language

The first use of each vision model checks its SHA-256 digest and downloads the corresponding weight into `~/.cache/reels-edit/models`. `models` preloads any subset by name. Set `REELS_MODELS` for a different local cache and `REELS_OFFLINE=1` to require cached weights. Model loading transfers weights into the machine. Transcription, face detection, OCR and matting operate on local media.

Whisper uses the multilingual `small` model by default and detects the spoken language. An explicit `--lang en` uses `small.en` by default. To prewarm the multilingual model, transcribe a local speech sample once while online. `--model` or `REELS_WHISPER` accepts a CTranslate2 model directory or a Faster-Whisper model name. Use `--lang hi`, `--lang en` or another supported language when appropriate for the recording. The task is transcription. Review names, numbers and language switches against the recording.

For another OCR language, install its `.traineddata` file into `REELS_TESSDATA` and pass the Tesseract code, for example `--lang hin+eng`. Both files must be present for that language pair. [Tesseract language data](https://github.com/tesseract-ocr/tessdata_best)

## Optional NVIDIA acceleration

The default Windows environment uses CPU inference. To enable the NVIDIA backend on a second workstation, start in the installed fork and create a second interpreter. This setup shares the installed editing packages while loading CUDA libraries only in that interpreter. Use 64-bit Python 3.11 or 3.12 and a CUDA 12.9-compatible NVIDIA driver. The CUDA and cuDNN wheels require approximately 2 GB of downloads.

~~~powershell
$base = (Resolve-Path -LiteralPath '.\.venv\Scripts\python.exe').Path
& $base -m venv '.\.venv\gpu-qa'
if ($LASTEXITCODE) { throw 'GPU environment creation failed.' }
$site = (Resolve-Path -LiteralPath '.\.venv\Lib\site-packages').Path
$extra = Join-Path (Resolve-Path -LiteralPath '.\.venv\gpu-qa\Lib\site-packages').Path 'reels-cpu-dependencies.pth'
[IO.File]::WriteAllText($extra, "$site`n", [Text.UTF8Encoding]::new($false))
$gpu = (Resolve-Path -LiteralPath '.\.venv\gpu-qa\Scripts\python.exe').Path
& $gpu -m pip install 'onnxruntime-gpu[cuda,cudnn]==1.23.2' 'nvidia-cudnn-cu12==9.29.0.40' 'nvidia-cublas-cu12==12.9.2.10'
if ($LASTEXITCODE) { throw 'GPU runtime installation failed.' }
$env:REELS_PYTHON = $gpu
$env:REELS_DEVICE = 'cuda'
.\reels.ps1 media transcribe '.\clips\camera.mp4' -o '.\work\words.json'
~~~

RVM, U²-Net and EfficientSAM accept the CUDA execution provider. The speech recognizer uses CTranslate2 with FP16 on CUDA. Tesseract, YuNet, FFmpeg delivery settings and the browser renderer follow their own execution paths. A CUDA request fails explicitly if the runtime cannot initialize it. For a CPU-only session, clear `REELS_PYTHON` and `REELS_DEVICE`. [ONNX Runtime CUDA setup](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html) · [Faster-Whisper GPU libraries](https://github.com/SYSTRAN/faster-whisper#gpu)

To recheck CUDA on your machine, set the portrait and speech fixture paths from the test section, then run the optional profile. It counts graph nodes that really executed on the GPU, compares the CPU and GPU person alpha, and transcribes the fixture on CUDA.

~~~powershell
$env:REELS_TEST_CUDA = '1'
& $gpu '.\skills\reels-shared\windows\tests\test_native_media.py' RealCuda -v
~~~


On Windows with an RTX 3050 Laptop GPU (4 GB, driver 581.29), the 512×512 NASA portrait exercised 295 CUDA graph nodes. Its mean absolute person-alpha difference from CPU was 0.000084 on the 0–1 alpha scale. GPU FP16 recognized 12 timed words in the seven-second speech excerpt. The CPU glass-graphics prep also produced 18 person-mask frames at 1920×1080 and 18 broad-foreground frames at 2560×1440, both at 30000/1001 fps. These fixtures establish the tested device, geometry and file contracts. Inspect each edit’s moving edges and captions on its own source.

## Model sources

Model files are cached separately. The ports retain the publishers’ own terms. RVM uses the authors’ v1.0.0 ONNX release, U²-Net uses rembg’s ONNX conversion, EfficientSAM uses the authors’ EfficientSAM-Ti ONNX checkpoint and YuNet uses OpenCV Zoo’s March 2023 FP32 weights. The catalog in `vision_models.py` pins the download identities.

- RVM’s repository is GPL-3.0. [Official release](https://github.com/PeterL1n/RobustVideoMatting/releases/tag/v1.0.0) · [Inference settings](https://github.com/PeterL1n/RobustVideoMatting/blob/master/documentation/inference.md)
- U²-Net’s repository is Apache-2.0. [U²-Net](https://github.com/xuebinqin/U-2-Net) · [rembg conversion](https://github.com/danielgatis/rembg/releases/tag/v0.0.0)
- EfficientSAM’s repository is Apache-2.0. [EfficientSAM](https://github.com/yformer/EfficientSAM) · [Author’s ONNX models](https://huggingface.co/spaces/yunyangx/EfficientSAM/tree/main)
- OpenCV Zoo licenses the YuNet directory under MIT. [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)
- The speech backend and its word-timing features are documented by SYSTRAN. [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper) · [Converted multilingual model](https://huggingface.co/Systran/faster-whisper-small)

## Repeat the checks

The regular tests use a generated timing fixture and preserve fractional and variable presentation intervals. With the two environment variables below, the suite also runs actual visual and speech inference. The face/matte assertions refer to the public scikit-image astronaut picture. The speech assertion refers to the spoken JFK sample in Whisper’s tests.

~~~powershell
$env:REELS_TEST_PORTRAIT = 'C:\fixtures\astronaut.png'
$env:REELS_TEST_SPEECH = 'C:\fixtures\jfk.flac'
& $python '.\skills\reels-shared\windows\tests\test_native_media.py' -v
~~~

[Portrait test fixture](https://github.com/scikit-image/scikit-image/blob/v0.24.0/skimage/data/astronaut.png) · [Speech test fixture](https://github.com/openai/whisper/blob/main/tests/jfk.flac)
