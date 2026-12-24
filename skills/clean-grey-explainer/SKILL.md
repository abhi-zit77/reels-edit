---
name: clean-grey-explainer
description: >-
  Make a faceless 9:16 explainer reel (about 50 to 60 seconds) on a flat light-grey page. The narration builds word by word under one floating object at a time: real logos, white cards with soft shadows, browser and phone windows that can play video, thin lines that connect things, with a music bed and quiet UI sounds timed to the picture. Input is an idea or a script, plus a voice file you recorded or made. Use when someone asks for a clean explainer, a faceless explainer reel or short, "explain this tool in a simple animated video", or a how-it-works reel with no camera footage. Not for editing filmed footage, for a launch promo with a big headline and product UI (product-launch-promo), or for news about a feature (feature-news-reel).
---

# Clean grey explainer

## Windows execution

Use the project Python and `reels-shared/windows/run.py` for the commands below.
Pass a path relative to the Skills folder, followed by the helper's original arguments.
For a script copied into the edit, pass its full path. From PowerShell, `& $py $run hyperframes <arguments>`
runs the pinned renderer and `& $py $run native <tool> <arguments>` runs the corresponding media helper.
The project guide sets `$py` and `$run`, lists every style in its category, and gives the quality checks.


One run makes one faceless 9:16 explainer reel in code (HTML and GSAP, rendered with HyperFrames).

You write three things: the **script**, a short **storyboard**, and the **scenes** (small JavaScript files that place
objects on word times). The engine does the rest: word timing from the voice, sound effects from what the picture does,
the clips inside windows, the 60 fps render and the checks.

**In:** a concept (what the reel explains). Optional: a call to action, facts and links, a voice.
**Out:** `~/reels/<name>/final/<name>.mp4` (1080x1920, 60 fps, about 25 MB), `caption.txt`, `meta.json`, `LICENSES.txt`.

## Needs

On Windows, use the fork's `install.ps1` environment and the [Windows execution](#windows-execution) steps. The macOS setup uses the original toolchain described below.

- macOS (Linux works too if you install the same tools), Node 22+, `ffmpeg` and `ffprobe` on the PATH, Python 3 with numpy
  (the repo's installer makes `~/.cache/reels-edit/venv`, which `reel.py` uses when it is there).
- The `reels-shared` skill, which comes with this repo: it times the words of the voice and holds the phone check.
- A connection: GSAP and the fonts load from a CDN, and the first `reel.py voice` downloads the speech model.

Run every command from this folder: `cd ~/.claude/skills/clean-grey-explainer`, then `python3 reel.py ...`. Reels are
made in `$REELS_HOME` (default `~/reels`), never in the skill folder. Every command takes `--run <name>`; without it, it
uses the newest reel of this style.

```bash
python3 reel.py doctor    # must end with "all good"
```

To see the style first, build the example film (no spending; `say` is the Mac's built-in voice, only for the test):

```bash
python3 reel.py new demo --example
say -o ~/reels/demo/work/vo.aiff -f ~/reels/demo/script.txt
python3 reel.py voice work/vo.aiff --run demo
python3 reel.py finish --run demo
```

## Hard rules

1. **Phone safe area.** Everything that matters stays inside x 100-980, y 270-1590, and under x 890 below y 1150
   (`docs/style.md`, "Safe area").
2. **Never render the final without the real voice.** `finish` refuses. Draft timings are only for building.
3. **Ask before spending.** Text-to-speech services charge. Say what a take will cost before making it, and take a second
   one only if the first drops or adds words.
4. **True claims only.** For a real product, check its own pages and copy button, menu and plan names exactly.
5. **The call to action promises only what exists.** No freebie? End on `followCard` ("Follow for more"). This skill does
   not set up a comment auto-reply: say so when the end card asks for a comment.
6. **Real logos only.** `python3 reel.py logo <slug>`, or the brand's own SVG. Never draw a fake logo.
7. **Never speed up or time-stretch the voice.**
8. **Look before you say it's done.** Read every motion sheet `review` writes (`work/snap/m0.jpg` ...).
9. **Per-reel changes go in the reel's folder.** Leave `engine/` alone.

## 1. Make the run

`python3 reel.py new <short-slug>` makes `~/reels/<short-slug>/`. Everything for this reel lives there.

## 2. Script (`docs/script.md`)

Write in the reel's folder:
- `script.txt`: 150-190 words, one sentence or clause per line, numbers as words.
- `title.txt`: one line, the hook as a title.
- `caption.txt`: the post caption.

Get the length right now: every word index shifts when a word is added or cut, and scenes are timed by index.

## 3. Draft timings

```bash
python3 reel.py draft     # times every word from the text alone (3.35 words a second) and builds
python3 reel.py words     # each line's words as index:word@seconds
```

Scenes are timed with word indexes, `W[i]` (word i starts) and `WE[i]` (word i ends), never with fixed seconds, so they
follow the real voice later on their own.

## 4. Storyboard

Read `docs/style.md`, `docs/scenes.md` and at least two files in `examples/video-as-code/scenes/`. Then write
`STORYBOARD.md` in the reel's folder, one row per script line:

| words | the hero object | how it arrives | what moves while it holds | how the scene leaves |
|---|---|---|---|---|

One hero at a time. A new object every 2-4 s. When the concept has something to show playing (the product, a page, the
reel itself), plan one or two windows (browser, phone) that play a clip (`vid`). Plan the ending (`endCard` with a
freebie, `followCard` without).

## 5. Scenes

A scene is one `scene()` layer: a stretch of one to three script lines where the same objects stay on screen. A reel has
about 10-16 of them, in 5-8 files: `src/scenes/01_hook.js`, `02_....js` (inlined in name order). `docs/kit.md` lists every
piece; the example shows them in a whole film. Get logos as you need them:

```bash
python3 reel.py logo notion shopify openai      # brand logos -> assets/logos/<slug>.svg, use img(LG("notion.svg"), 96)
python3 reel.py icon laptop user save           # plain line icons -> assets/icons/<name>.svg, use img(IC("laptop.svg"), 120)
```

Loop on one scene at a time:

```bash
python3 reel.py build                     # must print "events: ..." and no "!!" lines
python3 reel.py snap 12.4,13.1,14.0       # stills -> work/snap/custom.jpg: open and look at it
python3 reel.py snap                      # every sentence's last moment -> work/snap/lastwords.jpg
```

`build` fails on a script error in a scene and warns about script words no `say()` shows. Fix both.

To see motion before there is a voice (free): `python3 reel.py plates`, `python3 reel.py render --draft`,
`python3 reel.py review`, then read the sheets as in step 8.

## 6. Voice (`docs/voice.md`)

- **A narration file you recorded, or any text-to-speech you have the rights to use:** `python3 reel.py voice <file>`.
- **ElevenLabs API key** (`ELEVENLABS_API_KEY`, and `voice.elevenlabs.voice_id` in `config.json`):
  `python3 reel.py voice-tts`. It costs credits.

It prints `N script words; N heard`. A word the recogniser split or joined ("flip book") is fine; a dropped or added word
is not: fix the line or retake. Then `python3 reel.py build` and snap a few moments again: the scenes have moved to the
real timings.

## 7. Finish

```bash
python3 reel.py finish        # build, music, sound effects, clips, 60 fps render, review, deliver
```

`config.json` → `deliver_dir` can name a folder that also gets a copy; `--local` skips it.

## 8. Review, fix, repeat

Open `work/snap/m0.jpg`, `m1.jpg` ... (7.5 frames a second, one row = 1.6 s) and `lastwords.jpg`. Look for:
- an object covering the words, or two heroes at once
- a stretch where nothing moves (the review prints STILL stretches) or the frame is empty
- a word that leaves before it is said, a sentence cut off at its last word
- a grey "clip" box (run `python3 reel.py plates`) or a missing logo
- levels: the review must say `loudness OK`

Then the phone check, and look at every tile:

```bash
PY=~/.cache/reels-edit/venv/bin/python
$PY ~/.claude/skills/reels-shared/tools/phoneview.py ~/reels/<name>/final/<name>.mp4 --n 8 -o ~/reels/<name>/phone.jpg
```

Fix the scene, then `python3 reel.py finish` again (it redoes everything after the voice).

## 9. Report

Fill in `LICENSES.txt` in the reel's folder (the voice line, any logos or footage you added) and run
`python3 reel.py deliver` again so `final/` has it. Then, in a few lines: the file path, the length, what you checked,
what you spent, anything not set up (the comment auto-reply), and what only a person can judge (how it feels in motion and
how the mix sounds).

## Making pictures

This look is drawn in code and has no photos or AI pictures. If the person asks for one anyway, `~/.claude/skills/reels-shared/tools/picture.py`
makes it with their image model: read `~/.claude/skills/reels-shared/docs/pictures.md` first.

## Files

| | |
|---|---|
| `reel.py` | the CLI (`python3 reel.py` prints every command) |
| `config.json` | your handle and bio (both optional), size, voice settings, music, delivery folder |
| `engine/` | what every reel copies: the film engine, kit, tools, logos; sounds and music are used from here |
| `examples/video-as-code/` | a whole film: script, word timings, scenes |
| `docs/` | script, style, scenes, kit, voice, music and sound, clips (`plates.md`), troubleshooting |
