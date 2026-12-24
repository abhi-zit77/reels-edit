# Windows validation

Tested on Windows x64 on 24 December 2026, starting from upstream commit `efac4376d531f1a1a7f720f00ece10b26d9725c5`. The machine has a GeForce RTX 3050 Laptop GPU with 4 GB VRAM and driver 581.29. Tests used public speech and portrait fixtures, generated visuals, digital silence and reusable style templates.

| Area | Observed result |
| --- | --- |
| Skill catalog | All 31 styles and two helpers have parseable Codex skill metadata. All named dependencies resolve. Repeating the Windows link installation preserves the existing entries. |
| Installer | The full PowerShell installer passed against the project’s existing `Skills` folder. It checked Python dependencies, reinstalled 303 pinned npm packages, verified all 33 junctions and ran the doctor. The link and category commands also passed under Windows PowerShell 5.1. |
| Category workflow | Tests exercise the exact 15 / 1 / 9 / 6 membership, missing contributions, focal overlaps, frame ranges and required proof files. |
| Windows test suite | All 21 tests passed across the CPU and isolated CUDA environments. These cover the edit workflow, original recipe launcher, browser selection, compositor audio behavior, and real vision and speech inference. Ruff passed and mypy reported no issues in the 23 Windows Python files. |
| Original recipes | The motion-toolkit suite passed all 178 checks. All 284 tracked Python sources compiled, Git Bash parsed 41 shell entry points, and the runner exercised Python, Bash and Node with spaces in paths. |
| Windows vision | Seven CPU checks passed, including real RVM, U²-Net, EfficientSAM, YuNet, OCR text boxes, frame rotation, exact timestamps, fractional/VFR handling and failed-output recovery. A four-frame VP9 cutout decoded opaque at the face and transparent in the background in person and point-selected modes. |
| RTX inference | The RVM test recorded 295 nodes executing on CUDA. On the 512 × 512 portrait fixture, mean absolute alpha difference from CPU was 0.000084 on the 0–1 scale. U²-Net and EfficientSAM also ran on the GPU. |
| Speech | A seven-second speech excerpt produced 12 timed words using Faster-Whisper on both CPU and CUDA FP16. The shared and podcast entry points returned their native output schemas. The optional TorchAudio Wav2Vec2 alignment ran offline on the same 12 English words. Seven onsets shifted by more than 150 ms from the supplied timing estimates. PyAV 16.1.0 was tested with Faster-Whisper 1.2.1. |
| On-camera preparation | `glass-ui-graphics` generated 18 person-mask frames at 1920 × 1080 and 18 foreground masks at 2560 × 1440, at 30000/1001 fps. Seven face samples drove its cutout framing. |
| On-camera delivery | The installed `glass-ui-graphics` recipe rendered three scenes at 1080 × 1920 and 30000/1001 fps. All 226 H.264 frames decoded. The public portrait remained visible in front of the stripe on navy and cream backgrounds. The separate archival speech in the 48 kHz AAC track matched the supplied sample at zero measured lag. This test used the direct 29.97 fps finish and a static subject. |
| Authored style exports | Museum poster produced 444 frames at 1080 × 1920 and 30 fps, 14.8 seconds, with AAC. Narrated motion graphics produced 402 frames at 1920 × 1080 and 30 fps, 13.4 seconds. Both complete encoded streams decoded successfully. |
| Procedural landscape | The original cream-valley Blender recipe rendered a 540 × 960 EEVEE draft and completed its haze and JPEG grade. Compared at equal size against the bundled 1296 × 2304 artwork, the image had SSIM 0.969 and mean absolute RGB difference 1.94/255. The first local render took about 20 minutes. |
| B-roll and podcast examples | The original kinetic starter rendered 240 frames at 720 × 1280 and 30 fps. The podcast bakery template built seven scenes and six moves, then rendered a 410-frame 1920 × 1080 draft at 25 fps with matching 16.4-second audio. Its fixture uses the template's stand-in and silent voice. A browser check found its requested favicon was absent and no page script errors. |
| Remotion and HyperFrames | The 30-frame H.264 base, the 12-frame ProRes 4444 alpha insert and the composite passed pixel, frame-count and audio-stream checks. The overlay appeared on frames 8–19 and left the transparent margin intact. The AAC master stayed byte-identical in a packet-level remux check. An independent per-edit Remotion project rendered using the shared packages. |
| Offline Windows browser | After the full reinstall, a test cleared all five browser overrides, used a fresh HyperFrames cache and restricted the renderer and browser to localhost. It found the installed headless shell and completed a 30-frame, silent 320 × 180 H.264 export at 30 fps. The entire stream decoded. |
| Wide edits and sound | The original EDL schema produced a 3840 × 2160 HEVC export at 30000/1001 fps. A separate 15-frame camera-cut export retained 10-bit YUV 4:2:0 and BT.709 primaries, transfer and matrix tags. Tests checked source switching, layout sections, crops, 48 kHz / 24-bit PCM sample counts, isolation, RMS envelopes and safe-area grids. A dialogue-only reaction mix measured −14.0 LUFS on the two-second speech fixture. |
| Generated assets | A connected ImageGen call supplied the desk timer. The registered still, brief and provenance are included in the renderer examples. With browser overrides cleared, HyperFrames found a cached browser and rendered the cutaway at 1080 × 1920, 30 fps, using `--low-memory`. All 60 frames decoded. Four original 48 kHz stereo Sound beds occupy the existing template slots. Timing and mix should be auditioned in the final edit. |

These are technical and representative style checks. A complete source-to-delivery run for every style, moving hair under difficult lighting, multilingual caption accuracy on a particular speaker, phone playback and a same-source Apple Vision comparison each need their own review. A matching Mac reference was unavailable for this port.

## Repeat locally

Run the checks in the fork checkout. Model-backed tests use the public fixture paths described in the native media notes.

```powershell
.\reels.ps1 doctor
$py = (Resolve-Path '.\.venv\Scripts\python.exe').Path
& $py -m unittest discover -s '.\skills\reels-shared\windows\tests' -v
& $py '.\skills\reels-shared\windows\render_smoke.py' '.\renders\windows proof'
.\reels.ps1 category list faceless
```

The render proof uses an FFmpeg / ffprobe pair on PATH or `REELS_FFMPEG_DIR`. The denoising case uses the RNNoise model provisioned by `render_legacy.py install-isolate-model`. For the model-specific GPU commands and source fixtures, see the [Windows media notes](skills/reels-shared/windows/NATIVE-MEDIA.md). For the edit and generated-image commands, see the [editing guide](WINDOWS.md).
