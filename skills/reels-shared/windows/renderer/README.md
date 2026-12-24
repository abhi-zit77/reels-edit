# Rendering on Windows

The style's HyperFrames project supplies the main picture. Use a Remotion composition for a specific graphic or a full edit. Both engines can render locally. Keep each composition, its props, local fonts and source assets in the edit's working folder.

Install the pinned renderer dependencies with the fork's Windows installer. To run the following examples from the fork root in PowerShell, activate its Python environment or use the interpreter shown below.

```powershell
$python = '.\.venv\Scripts\python.exe'
$win = '.\skills\reels-shared\windows'
& $python "$win\render_bridge.py" hyperframes '.\work\hyperframes' '.\work\base.mp4'
& $python "$win\render_bridge.py" remotion '.\work\remotion\index.tsx' Headline '.\work\headline.mov' --props '.\work\props.json' --alpha
& $python "$win\render_bridge.py" composite '.\work\base.mp4' '.\work\headline.mov' '.\work\composite.mp4' --at-frame 83 --audio '.\work\mix.wav'
```

Use the edited timeline's frame numbers. A one-second insert placed at frame 83 in a 30 fps composition occupies frames 83–112. Render both canvases at identical dimensions and fps. The transparent Remotion export uses ProRes 4444. Frame 0 of the insert lands on the selected base frame. The base runs to its original end. The composite uses a single audio master from the base or a file supplied with `--audio`. An existing AAC stream passes through unchanged. A PCM master gets its delivery encode once at 48 kHz and 320 kb/s AAC. A silent base and silent insert produce a silent composite.

For a full Remotion edit, omit the alpha flag and select an MP4 output. Use `--public-dir` for a separate media directory and `--project-root` for a project with its own Remotion configuration. For HyperFrames, the authored frame rate applies by default. Retain a recipe's supersampling rate and finish stage when it specifies one. Use `--fps 240000/1001` or `--resolution portrait` where the recipe calls for it. An output ending in MOV requests a ProRes 4444 intermediate. The bridge copies the exact referenced GSAP build into the working composition and rewrites its CDN reference before rendering. Keep source templates in the skill directory and render from the work copy.

For a memory-constrained HyperFrames render, add `--low-memory` to the bridge command. It passes `--low-memory-mode` to HyperFrames, uses one screenshot-capture worker and skips worker calibration. The authored dimensions, requested frame rate and delivery encoding settings still apply.

## Original tool contracts

`render_legacy.py` accepts the original Swift tool name followed by its positional arguments. The project runner exposes the same commands. Supply local asset files for scheduled effects.

| Tool | Arguments | Output |
| --- | --- | --- |
| `render_reel` | source, EDL, video output, work directory, optional `audio` | A source-sized cut and a stereo 24-bit 48 kHz master. Each EDL segment is a half-open native frame interval with an optional source index. |
| `render` | source, EDL, video output, work directory, optional `audio` or `[4k:]start:seconds` | 3840×2160 composition, or 1920×1080 for the preview range. Reads camera moves, graphic sections, overlays and transitions from the plan and glyph/figure renders from its gfx directory. |
| `audio` | source, WAV, envelope text | 48 kHz mono mic with a 10 ms RMS envelope in dBFS. `REELS_MIC` selects left, right or mix. |
| `cutdiff` | source, EDL | CSV scores for brightness changes across cut boundaries. |
| `isolate` | input WAV, output WAV, optional wet percentage | RNNoise offline speech denoising with dry/wet mix and preserved sample count. |
| `grid` / `vgrid` | output JPEG, columns, tile width, frame files or glob | Wide contact sheet or a vertical contact sheet with platform safe areas. |

Both EDL tools interpret indices at exactly 30000/1001 frames per second. The final master uses a spoken-voice high-pass filter, compression, loudness normalization, event gains and a look-ahead limiter. The reel chain also treats low-frequency plosives. Full base outputs default to HEVC. Set `REELS_BASE_CODEC=h264` for workflows requiring H.264. Plain camera cuts preserve source orientation, dimensions and planar YUV bit depth for supported formats. Review HDR mastering metadata and the color-managed display separately for HDR jobs. The wide layout compositor operates in SDR.

Set `REELS_FFMPEG_DIR` for the directory containing both FFmpeg and ffprobe. On Windows the bridge and recipe runner reuse the pinned HyperFrames headless browser when it is cached. They then look for another cached shell, an installed Chrome or Edge, and finally let the renderer handle a first-time installation. `REELS_BROWSER` selects a specific executable. An explicit `HYPERFRAMES_BROWSER_PATH` retains precedence for HyperFrames. Install the optional speech model before going offline. The loader verifies its pinned SHA-256 on download.

```powershell
& $python "$win\render_legacy.py" install-isolate-model
& $python "$win\render_smoke.py" '.\renders\Windows render proof'
```

The smoke script generates test pictures, silent PCM and QA media under the specified scratch folder. It checks frame-accurate EDL source switching, audio sample count, preview layouts, grids and voice-isolation duration. For the hybrid proof, it checks decoded pixels before, during and after the insert and counts audio streams. It also retains the small composition sources in `examples/`. For the upstream model's intended noise conditions and distribution statement, see the [RNNoise model inventory](https://github.com/GregorR/rnnoise-models/tree/3eee541a283fd3b8f81b85b1748e3b9ccbefa04d).

Review actual footage for hair and hand mattes, speech or music balance, typography and playback on the target device. The smoke run uses controlled fixtures. Independent engines and operating systems can produce perceptible differences and require visual review. [HyperFrames](https://hyperframes.heygen.com/) · [Remotion rendering reference](https://www.remotion.dev/docs/cli/render)
