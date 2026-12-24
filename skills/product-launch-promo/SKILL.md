---
name: product-launch-promo
description: >-
  Make a faceless 9:16 promo reel (45 to 60 seconds) for one tool, product or feature launch. The narration builds as a big headline at the top, one hero word per sentence huge in orange, and under it the product's screens assemble themselves to show the claim: cards flying in on springs, connector lines, rolling numbers, lists reordering, a cursor pressing buttons, on a 3D stage the camera moves through. The ground flips between warm light and graphite. Input is the product with its real facts and logo, plus a voice file. Use for a product promo, a launch reel, or a faceless reel about a new tool with its UI on screen. Not for editing filmed footage, the calmer grey explainer (clean-grey-explainer), news explainers (feature-news-reel) or 16:9 demos (saas-product-demo).
---

# Product launch promo

## Windows execution

Use the project Python and `reels-shared/windows/run.py` for the commands below.
Pass a path relative to the Skills folder, followed by the helper's original arguments.
For a script copied into the edit, pass its full path. From PowerShell, `& $py $run hyperframes <arguments>`
runs the pinned renderer and `& $py $run native <tool> <arguments>` runs the corresponding media helper.
The project guide sets `$py` and `$run`, lists every style in its category, and gives the quality checks.


One run makes one faceless 9:16 promo reel in code (HTML and GSAP, rendered with HyperFrames). `docs/style.md` is the
whole style on one page: read it first.

You write three things: the **script**, a short **storyboard**, and the **scenes** (small JavaScript files that place
cards and their state changes on word times). The engine does the rest: word timing from the voice, the headline, the hero
words, the tile sweeps and dissolves, the camera's entrances, exits and drift, sound effects from what the picture does,
the 60 fps render and the checks.

**In:** the product or launch, with its real facts and links, and its logo.
**Out:** `~/reels/<name>/final/<name>.mp4` (1080x1920, 60 fps, about 20 MB), `caption.txt`, `meta.json`, `LICENSES.txt`.

## Needs

On Windows, use the fork's `install.ps1` environment and the [Windows execution](#windows-execution) steps. The macOS setup uses the original toolchain described below.

- macOS (Linux works too if you install the same tools), Node 22+, `ffmpeg` and `ffprobe` on the PATH, Python 3 with numpy
  (the repo's installer makes `~/.cache/reels-edit/venv`, which `reel.py` uses when it is there).
- The `reels-shared` skill, which comes with this repo: it times the words of the voice and holds the phone check.
- A connection: GSAP loads from a CDN, and the first `reel.py voice` downloads the speech model.

Run every command from this folder: `cd ~/.claude/skills/product-launch-promo`, then `python3 reel.py ...`. Reels are made
in `$REELS_HOME` (default `~/reels`), never in the skill folder. Every command takes `--run <name>`; without it, it uses
the newest reel of this style.

```bash
python3 reel.py doctor    # must end with "all good"
```

To see the style first, build the example (an invented app; no spending; `say` is the Mac's built-in voice, only for the
test):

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
4. **True claims only.** Check the product's own pages. Copy button, menu, plan and feature names exactly. A number on
   screen is real (with its source on the card) or the card carries an `Example` tag.
5. **The product's real logo and name** at the top (`mark()`): `python3 reel.py logo <slug>` or the brand's own SVG. Never
   draw a fake logo for a real product.
6. **End on the last line.** Add a call to action only when the user asks for one.
7. **Never speed up or time-stretch the voice.**
8. **One accent colour** (orange `#F26B1D` by default: `ORANGE` in `engine/src/film.src.html`), three fonts (Inter, Inter
   Tight, DM Mono), two grounds. No glows on type, neon, gradient text or small tracked capitals above headlines.
9. **Look before you say it's done.** Read every motion sheet `review` writes (`work/snap/m0.jpg` ...).
10. **Per-reel changes go in the reel's folder.** For a different accent, edit the reel's own `src/film.src.html`.

## 1. Make the run

`python3 reel.py new <short-slug>` makes `~/reels/<short-slug>/`. Everything for this reel lives there.

## 2. Script (`docs/script.md`)

Write in the reel's folder:
- `script.txt`: 130-175 words, one sentence or clause per line, numbers as words.
- `title.txt`: one line, the news as a title.
- `caption.txt`: the post caption.

Get the length right now: every word index shifts when a word is added or cut, and scenes are timed by index.

## 3. Draft timings

```bash
python3 reel.py draft     # times every word from the text alone (3.2 words a second) and builds
python3 reel.py words     # each line's words as index:word@seconds
```

Scenes are timed with word indexes, `W[i]` (word i starts) and `WE[i]` (word i ends), never fixed seconds, so they follow
the real voice later on their own.

## 4. Storyboard

Read `docs/style.md`, `docs/scenes.md` and at least three files in `examples/corner-app/scenes/`. Then write
`STORYBOARD.md` in the reel's folder, one row per sentence:

| words | ground | the card | what changes in it, on which word | headline: hero / keyword / bar |
|---|---|---|---|---|

- A new card or card state every 2-3 s. Something inside the card always moves.
- **Density.** A scene builds from pieces, not one static card: 3-6 parts that `fly()` in one by one on their words,
  `link()` lines wiring them together, `roll()` numbers, `ring()` / `scan()` / `pixelIn()` on what the voice points at,
  and `bits()` when something lands or is pressed. Pieces land where they belong (a tile docks into the sidebar row it
  came from), never in the middle of nothing.
- **Camera.** Give most scenes one or two `cam()` keys: push in on what's being said, track across a card wider than the
  frame, turn from one side to the other. The engine adds the entrance, the exit and a slow drift.
- A ground flip every 1-2 sentences, on a sentence turn. Never two flips within 3 s.
- One `H` hero a sentence at most, early in its phrase (`docs/scenes.md`). Orange stays in the headline.
- Every card is the product's real UI, recreated and named exactly. Get the real names from its site or docs.

## 5. Scenes

A scene is one `scene()` layer: one card (or two side by side) and its states, for one or two sentences. A reel has about
12-18 scenes in 8-12 files: `src/scenes/01_hook.js`, `02_....js` (inlined in name order). The first file calls
`mark("logo.svg", "Name")` once. `docs/kit.md` lists every piece.

```bash
python3 reel.py logo shopify notion            # brand logos -> assets/logos/<slug>.svg
python3 reel.py icon store search sparkles     # Lucide line icons -> assets/icons/<name>.svg, use ico("store", 36)
```

Loop on one scene at a time:

```bash
python3 reel.py build                     # must print "events: ..." and no "!!" lines
python3 reel.py snap 12.4,13.1,14.0       # stills -> work/snap/custom.jpg: open and look at it
python3 reel.py snap                      # every phrase's last moment -> work/snap/lastwords.jpg
```

`build` fails on a script error in a scene and warns about script words no `say()` shows. Fix both.

## 6. Voice (`docs/voice.md`)

- **A narration file you recorded, or any text-to-speech you have the rights to use:** `python3 reel.py voice <file>`.
- **ElevenLabs API key** (`ELEVENLABS_API_KEY`, `voice.elevenlabs.voice_id` in `config.json`): `python3 reel.py voice-tts`.
  It costs credits.

It prints `N script words; N heard`. A word the recogniser split or joined is fine; a dropped or added word is not: fix
the line or retake. Then `build` and snap a few moments again: the scenes moved to the real timings.

## 7. Finish

```bash
python3 reel.py finish        # build, music, sound effects, 60 fps render, review, deliver
```

`config.json` → `deliver_dir` can name a folder that also gets a copy; `--local` skips it.

## 8. Review, fix, repeat

Open `work/snap/m0.jpg`, `m1.jpg` ... (7.5 frames a second, one row = 1.6 s) and `lastwords.jpg`. Look for:
- a card sitting empty or idle for more than about 0.6 s (the review prints STILL stretches; the end hold is fine). If a
  hero word holds over an empty frame, put the scene's frame there first (empty slots, a header) and fill it.
- a flight you can't read: the piece should be visible for most of its path, not a blur
- a hero word that never settles (it was on the phrase's last word), or two orange things fighting
- a headline word that leaves before it is said, a card covering the headline
- text overflowing a card, a stray character, a missing logo or icon (a 404 in `build`)
- levels: the review must say `loudness OK`

Then the phone check, and look at every tile:

```bash
PY=~/.cache/reels-edit/venv/bin/python
$PY ~/.claude/skills/reels-shared/tools/phoneview.py ~/reels/<name>/final/<name>.mp4 --n 8 -o ~/reels/<name>/phone.jpg
```

Fix the scene, then `python3 reel.py finish` again (it redoes everything after the voice).

## 9. Report

Fill in `LICENSES.txt` in the reel's folder (the voice line, logos) and run `python3 reel.py deliver` so `final/` has it.
Then, in a few lines: the file path, the length, what you checked, what you spent, and what only a person can judge (how it
feels in motion and how the mix sounds).

## Making pictures

This look is drawn in code and has no photos or AI pictures. If the person asks for one anyway, `~/.claude/skills/reels-shared/tools/picture.py`
makes it with their image model: read `~/.claude/skills/reels-shared/docs/pictures.md` first.

## Files

| | |
|---|---|
| `reel.py` | the CLI (`python3 reel.py` prints every command) |
| `config.json` | size, voice settings, music, delivery folder |
| `engine/` | what every reel copies: film engine, kit, tools, fonts, logos; sounds and music are used from here |
| `examples/corner-app/` | a whole reel for an invented app: script, word timings, scenes, logo and icons |
| `docs/` | style, script, scenes, kit, voice, music and sound, troubleshooting |
