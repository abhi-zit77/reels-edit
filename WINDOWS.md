# Windows reel editing skills

Give Codex the footage or brief, the intended format and the outcome. A style name is enough to establish the main look. The editor uses every skill in the matching category, chooses where its contribution belongs, and keeps one main visual idea on screen at a time.

> Edit this talking-head recording into a vertical reel for my portfolio. Use giant text behind my head for the opening, apply the complete on-camera category across the edit, and use ImageGen for the illustrative cutaways. Keep my spoken order and show me where each technique lands.

## Start in PowerShell

From a Windows checkout of this fork:

```powershell
.\install.ps1
$engine = (Resolve-Path '.').Path
$reels = Join-Path $engine 'reels.ps1'
$py = Join-Path $engine '.venv/Scripts/python.exe'
$run = Join-Path $engine 'skills/reels-shared/windows/run.py'   # used by the individual skill recipes
& $reels doctor
& $reels category list camera
```

The checkout's `skills` directory is immediately usable. To expose all entries under another project's existing `Skills` directory, use `.\install.ps1 -Destination 'D:\Editing\Skills' -LinkOnly` after setup. The installer creates NTFS junctions, checks them on repeat runs, and stops on unrelated name collisions. Keep the checkout in place.

Install **Git for Windows**, **Node 22 or newer**, **64-bit Python 3.11 or 3.12**, and **FFmpeg with ffprobe**. Supply an interpreter with `-PythonPath` if several are installed. Place FFmpeg on PATH or set `$env:REELS_FFMPEG_DIR` to the directory containing both executables. The launcher can also locate PodCLI's installed FFmpeg pair. The Python environment stays in the checkout's `.venv`. The renderer has its own pinned npm dependencies.

Codex follows the project instructions to open `skills/<style>/SKILL.md` directly. This also works in a session with no slash-command picker entries. For a separate Codex project that needs automatic skill discovery, the same installer can target its `.agents\skills` directory. Reopen that project to refresh discovery. [Codex skill documentation](https://developers.openai.com/codex/skills/)

Use the editing project's brand kit and working-folder rules. Keep source media, asset receipts and edit-specific files outside the skill checkout.

## Choose a category and use the full set

| Category | Use it for | Styles |
| --- | --- | ---: |
| `camera` | A person addressing the viewer in a vertical edit | 15 |
| `podcast` | An interview or podcast excerpt in either orientation | 1 |
| `faceless` | A story, explainer or demo carried by narration and pictures | 9 |
| `youtube` | A wide YouTube opening, chapter or full edit | 6 |

Choose by the actual footage and editorial purpose. A named style becomes the visual lead. Read the other entries in the same category and give each a concrete contribution. A podcast preset is an internal choice within its one skill. If a project contains two distinct formats, plan each deliverable or chapter separately.

1. Probe the media, transcribe the original language, and make the editorial cut. Keep a single output clock with an exact frame count and frame rate. Preserve the speaker's qualifiers, names and numbers.
2. Create the coverage sheet. Assign each row a half-open output range, a role and the precise line, object or cut it serves. A **focal** treatment leads a beat, **support** changes a caption, material or background, and **editorial** selects, trims or verifies material. Assign the role that describes what actually happens.
3. Open each style's recipe and its references. Apply the technique inside the chosen palette and typography. Separate competing headlines and keep the face and key information clear. A technique can be brief. If a source lacks the material for a required step, ask for the missing input or agree a change to the cut.
4. Save a representative frame, short preview or edit decision record for every row. Add its path relative to the sheet. Recheck the finished cut at normal speed and on a phone.

```powershell
# Example timeline only. Supply the actual edit length and frame rate for a real project.
$work = (New-Item -ItemType Directory -Force -Path '.\work\reel-01-example').FullName
$env:REELS_HOME = $work
& $reels category new camera --frames 900 --fps 30 --out "$work\coverage.json"
# Fill in role, from_frame, until_frame and applied_to on every row.
& $reels category check "$work\coverage.json"
# After rendering, enter the proof paths, then run:
& $reels category check "$work\coverage.json" --proof
```

For example, the clip selector can establish the complete opening thought. A masked headline can introduce it, stacked captions can carry the next phrase, and a demo board can show a real example later. The coverage checker catches missing or duplicate skills, out-of-range timing, missing proof files and overlapping focal treatments. Reviewing the proof establishes whether the technique belongs on that beat.

### On camera

| Skill | Where to use it |
| --- | --- |
| [split-screen-whiteboard](skills/split-screen-whiteboard/SKILL.md) | Draw the relationship the speaker explains in the upper stage. |
| [numbered-list-overlay](skills/numbered-list-overlay/SKILL.md) | Reveal the next item as it is spoken and keep its example with it. |
| [gradient-backdrop-explainer](skills/gradient-backdrop-explainer/SKILL.md) | Separate the speaker from a tonal background so a diagram reads. |
| [giant-text-behind-head](skills/giant-text-behind-head/SKILL.md) | Occlude one short hook or payoff with the speaker's real silhouette. |
| [stacked-word-captions](skills/stacked-word-captions/SKILL.md) | Set a key phrase in a compact, word-timed stack. |
| [video-on-top-reaction](skills/video-on-top-reaction/SKILL.md) | Pair the speaker's reaction with the relevant clip in the upper panel. |
| [dark-spotlight-text](skills/dark-spotlight-text/SKILL.md) | Hold a quiet line with restrained lighting and a single headline. |
| [glass-ui-graphics](skills/glass-ui-graphics/SKILL.md) | Give a process step or real data point a legible glass card. |
| [big-word-app-cards](skills/big-word-app-cards/SKILL.md) | Pair one anchor word with the app or example it names. |
| [scrapbook-collage](skills/scrapbook-collage/SKILL.md) | Use a cut paper edge or a single tactile artifact to mark a memory or example. |
| [glowing-keywords](skills/glowing-keywords/SKILL.md) | Light one spoken keyword at its point of emphasis. |
| [chrome-serif-text](skills/chrome-serif-text/SKILL.md) | Give a short title or payoff a restrained metallic type treatment. |
| [paper-pop-out](skills/paper-pop-out/SKILL.md) | Let the subject cross the boundary of a paper band at a reveal. |
| [demo-board-shorts](skills/demo-board-shorts/SKILL.md) | Show a real step or comparison in the board above the speaker. |
| [long-video-to-reels](skills/long-video-to-reels/SKILL.md) | Choose a complete spoken thought and check both ends of each retained word. |

### Podcast clips

| Skill | Where to use it |
| --- | --- |
| [podcast-clip-styles](skills/podcast-clip-styles/SKILL.md) | Design each sentence around one visual idea and land type on the actual speech. |

The recipe includes wide and vertical looks. Choose the one that suits the framing. For example, use warm serif for a measured interview and amber caps for a punchy statement. Keep a complete exchange and caption the actual recording.

### Faceless

| Skill | Where to use it |
| --- | --- |
| [dreamy-landscape-explainer](skills/dreamy-landscape-explainer/SKILL.md) | Establish the setting with a slowly moving atmospheric plate. |
| [museum-poster-reel](skills/museum-poster-reel/SKILL.md) | Frame a sourced object as an exhibit with a concise label. |
| [paper-cutout-explainer](skills/paper-cutout-explainer/SKILL.md) | Build an explanation by revealing cut-paper subjects in order. |
| [clean-grey-explainer](skills/clean-grey-explainer/SKILL.md) | Give the densest idea a calm, high-contrast diagram and a readable hold. |
| [product-launch-promo](skills/product-launch-promo/SKILL.md) | Create a short setup, reveal and payoff from the subject of the film. |
| [feature-news-reel](skills/feature-news-reel/SKILL.md) | Show the precise feature change or changed detail in a screen or callout. |
| [faceless-broll-reel](skills/faceless-broll-reel/SKILL.md) | Place the illustrative shot alongside the phrase it helps explain. |
| [narrated-motion-graphics](skills/narrated-motion-graphics/SKILL.md) | Time the movement and scene transitions to the narration. |
| [saas-product-demo](skills/saas-product-demo/SKILL.md) | Direct attention through a verified interface or a clearly illustrative sequence of steps. |

For an abstract topic, a “demo” can be a clearly illustrated sequence. Actual claims about software need a verified screen capture or approved interface. Product-launch pacing can structure a reveal even when the subject is an object or an idea.

### YouTube wide

| Skill | Where to use it |
| --- | --- |
| [youtube-split-captions](skills/youtube-split-captions/SKILL.md) | Place a key phrase on both sides of the speaker without covering the face. |
| [youtube-hook-intro](skills/youtube-hook-intro/SKILL.md) | Build the opening from a payoff the full video actually delivers. |
| [flower-collage-intro](skills/flower-collage-intro/SKILL.md) | Use a brief tactile collage transition or title accent in the opening. |
| [youtube-full-edit](skills/youtube-full-edit/SKILL.md) | Build the main edit, voice mix, chapters and timed figures on one timeline. |
| [youtube-broll-edit](skills/youtube-broll-edit/SKILL.md) | Place a relevant cutaway over speech at the moment it supplies evidence. |
| [youtube-simple-cuts](skills/youtube-simple-cuts/SKILL.md) | Tighten an exchange while preserving breaths, sentence meaning and continuity. |

**Shared helpers.** [motion-toolkit](skills/motion-toolkit/SKILL.md) supplies reusable, seekable motion. [reels-shared](skills/reels-shared/SKILL.md) supplies captions, vision, safe-area checks, audio assets and Windows tools. The Windows installer links both. Dependencies between styles are recorded in [the upstream catalog](skills.json).

## Run an original recipe on Windows

Use `run` with the relative path under the skill collection and the original helper arguments. Quote each path containing a space. It invokes the matching Python, Node or Git Bash process, sets the local skill and renderer paths for child processes, and dispatches supported Apple helper calls to their Windows implementations. Read each recipe's Windows section before using its original Mac command examples.

```powershell
& $reels run 'podcast-clip-styles/clip.py' looks
& $reels media transcribe '.\clips\interview.mp4' -o "$work\words.json"
& $reels media matte "$work\cut.mp4" "$work\mask.mp4" --size 1080x1920
& $reels run 'reels-shared/tools/cutout.py' "$work\cut.mp4" 0 2 "$work\speaker.webm" --kind person
& $reels media ocr "$work\screen.mp4" "$work\screen.json" --at 1.2 --find 'Export'
```

### How the Mac functions translate

| Original operation | Windows implementation | Check on the actual edit |
| --- | --- | --- |
| Vision person segmentation | Recurrent RVM via ONNX Runtime produces a soft person matte and VP9 alpha cutout | Composite hair, glasses, fingers and moving shoulders against light and dark plates. Review several consecutive frames. |
| Lift subject / foreground | U²-Net selects salient foreground, EfficientSAM selects a pointed-at object, and the original skyline routine selects land | Choose the mode for the subject. Place a fresh point after an occlusion or shot change. |
| Vision face boxes | OpenCV YuNet, converted to the coordinate system the recipe expects | Inspect the crop at head turns, reframes and cuts. Compare foreground and background alignment. |
| Apple Speech / local transcription | Faster-Whisper with real word timestamps and the original style's JSON or JSONL format | Listen to sentence boundaries and verify numbers, names and multilingual terms. The default model detects language. |
| Vision screen text | Local Tesseract LSTM with text and word boxes | Check small UI labels against the actual screenshot. Use matching language data for non-English UI. |
| AVFoundation cut, sound isolation, grids and edit assembly | FFmpeg, PyAV, NumPy/SciPy, RNNoise and Windows cut-list rendering | Verify sample counts, channel choice, dialogue quality, positions and transitions. Compare to the untreated recording. |
| Style discovery and renders | Local skill folders, PowerShell, Node, Git Bash for shell recipes, HyperFrames and optional Remotion | Render a representative shot at delivery size and frame rate. Check captions and alpha after encoding. |

First use downloads the selected model weights. `& $reels media models person foreground pick face ocr` preloads the five vision/OCR weights. Use `REELS_MODELS` to select the cache and `REELS_OFFLINE=1` to require local weights. The Windows media notes list model sources, licenses, ASR controls, CUDA setup and coordinate contracts. [Media tools and models](skills/reels-shared/windows/NATIVE-MEDIA.md)

### GPU, scene generation and alignment

Use the CPU environment for a portable baseline. On the configured RTX workstation, set `$env:REELS_DEVICE = 'cuda'` before `media`, `native` or `run` to select the installed GPU environment for supported vision and speech tasks. Remove that session variable to return to CPU. The CUDA setup for another workstation is in [the media guide](skills/reels-shared/windows/NATIVE-MEDIA.md).

The dreamy-landscape style can render new Blender worlds. The gradient-backdrop style can additionally refine English word alignment with a compatible TorchAudio model. Provision the optional component once from the fork checkout:

```powershell
& $py (Join-Path $engine 'skills/reels-shared/windows/optional_tools.py') blender
& $py (Join-Path $engine 'skills/reels-shared/windows/optional_tools.py') alignment
```

## Make B-roll with Codex ImageGen

Start with what the viewer needs to see on a specific line. Use an original photograph or generated illustration for atmosphere, an object, a location concept or a cutaway. Use the actual product, UI, company mark or factual source when the picture supplies evidence. Keep the lighting, lens, negative space and grade consistent with adjoining shots.

Save a shot brief in the edit's working folder. This example is an illustrative cutaway for a line about time:

```json
{
  "id": "desk-timer",
  "line": "The handoff used to take most of the morning.",
  "aspect": "9:16",
  "cutout": false,
  "prompt": "A single analogue desk timer on a warm cream worktable, soft side light, quiet editorial product photograph. Timer in the lower right, clear space above for the headline. No lettering."
}
```

```powershell
& $reels broll brief "$work\desk-timer.json"
# Codex sends the printed prompt and transparency setting to its connected ImageGen tool.
# After inspecting the returned image, use its local path.
& $reels broll accept "$work\desk-timer.json" --image '.\returned-image.png' --work $work
```

The still and its `credits.json` land together in `assets/broll/desk-timer/`. The receipt records the source line, prompt, size and fingerprint. Inspect the final crop, reserve the planned caption space and give a revised image a new shot ID. A cutout brief requires real transparency. No provider API key is needed for the connected tool. The upstream keyed picture client remains available for an explicitly chosen provider.

The included [desk timer](skills/reels-shared/windows/renderer/examples/broll/assets/broll/desk-timer/image.png) was generated through the connected tool. Its [receipt and final prompt](skills/reels-shared/windows/renderer/examples/broll/assets/broll/desk-timer/credits.json) and [cutaway composition](skills/reels-shared/windows/renderer/examples/broll/index.html) show the complete handoff.

## Render with HyperFrames and Remotion

Use HyperFrames for the original HTML/GSAP compositions. Choose Remotion for a frame-driven insert such as a freeze, a data-driven glass chart with verified numbers, or a subject crossing a type layer. Match dimensions, frame rate and the output timebase. Keep one master audio track through the final assembly.

On a workstation with limited free memory, run one export at a time and add `--low-memory` to the HyperFrames command. It uses one screenshot worker and keeps the requested dimensions, frame rate and delivery settings.

```powershell
& $reels render hyperframes "$work\composition" "$work\base.mp4" --fps 30
& $reels render remotion "$work\remotion\src\index.tsx" GlassGraph "$work\graph.mov" --alpha
& $reels render composite "$work\base.mp4" "$work\graph.mov" "$work\review.mp4" --at-frame 90
```

The example composition ID and paths refer to an edit you author. The helper accepts Remotion props and a public asset directory. Alpha inserts use silent ProRes 4444. Composite uses base audio by default or a matching `--audio` master. Check the first and last insert frames, transparent edges and audio sync. The bundled [renderer examples](skills/reels-shared/windows/renderer/examples) run without client footage. [Remotion alpha rendering](https://www.remotion.dev/docs/transparent-videos)

## Finish and review

Use source dialogue, recorded voice or a Sound-generated narration stem. For new music or sound effects, use Sound. Keep any supplied music inside an authorized local or connected library. Select a bed for its movement under this cut, confirm the downbeat before synchronizing transitions and duck it under speech. Keep the dialogue-only version available. Log music, SFX and generated visuals in the edit's asset receipts.

Run the recipe's checks and the coverage check with proof. Decode the complete MP4. Confirm requested frame rate, dimensions, duration, first/last frame, subtitle timing, the audio stream count and mix. Review a contact sheet and play the encoded file through for readability, matte stability, abrupt cuts and A/V sync. Deliver the final export, cover, captions and edit notes following the project's folder rules.

The Windows code, model versions and encoded checks are reproducible. Establish visual parity for a particular subject by comparing a matching source, treatment and reference export when available. [Validation record](WINDOWS-VALIDATION.md)
