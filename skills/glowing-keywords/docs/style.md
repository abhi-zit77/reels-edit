# Glowing keywords: the look, piece by piece

Worked example: `examples/bake-rye/index.html` (18.6 s, 10 keywords, 3 tableaux).
Read that file next to this one: every part below is used there.

## The idea

One shot of the speaker that is never cut. The words sit on the wall above the head as a two-line lockup: a small plain
lead line that types word by word, over one heavy lowercase keyword that arrives letter by letter out of blur, on
the frame it is spoken. Thin white light strokes decorate the keyword. Two or three times in the film there is a
tableau: a comet of light sweeps across the frame and drops glowing cards, a script word writes itself on the wall
behind the head, and the punchline falls in as vertical streaks. The camera zooms slowly between wide and close on
the big phrase changes. Everything is white with a warm bloom; the only colours are the room and one orange accent (`--ac` in the kit's CSS).

## Frame and layers

1080 x 1920, 29.97 fps. Two layers:

- `#cam` is the room: the plate (`assets/v/plate.mp4`, the frame with the wall extended upward), the script words
  (`.scr`), and head-only windows of the cutout (`.cutw.hd`) that sit over the script words so the head passes in
  front of them. Everything in `#cam` zooms together.
- `#ui` is the screen: lockups, light strokes, trails, cards, sparks. It does not zoom.

`tools/bake.py` puts the eye line at y 1252 and the face 204 px wide (the example's framing) and writes the numbers
the film needs into `index.html`: the camera origin (the chest), the cutout box, the head mask, and
`HEAD = [x, y]`, the head centre. If the source frame ends close under the speaker the whole film sits a little lower
(`lowered` in `assets/v/layout.json`); place script words and trail ends from `HEAD`, not from the example's numbers.

Phone safe area (Instagram's own buttons and text cover the rest): what matters stays inside x 100-980, y 270-1590, and under
x 890 below y 1150. Lockups start at x 150, y 540. Cards and tiles stay left of x 980.
**Words go above the head, never on the chest or face:** they cover the hands and the expression.

## Type

| Part | Class | Font | Size | Notes |
|---|---|---|---|---|
| Lead line | `.lead` | Inter Tight 500 | 56 px | the words as said, sentence case, tracking -3.5% |
| Keyword | `.key` | Inter Tight 800 | 160-230 px | lowercase unless a proper noun; one or two words; set `font-size` so it ends before x 930 |
| Sub line | `.sb` | Inter Tight 800 | 66-74 px | the rest of a punchline, under the keyword ("things", "recipe notebook", "more likely to lift") |
| Script word | `.scr` | Kaushan Script | 160-216 px | one or two words, tilted -3 to -7 degrees, behind the head |

A lockup is `<div class="lk" id="L1">` holding a `.lead`, a `.key` and optionally a `.sb`, an `svg.dd.arcs` and a
`.ud` underline. Positions inside it: lead at 0,0; key at left 34, top 48-56; sub line at top 222-238.
Wrap every word in `<span class="w">`. Measure the keyword in a snapshot before trusting a size: 172 px fits
"weekday", 166 fits "kneading", 230 fits "rye", 164 fits two short words ("first thing", "own size").

Only words the speaker says go on screen, spelled as spoken, each on its own frame from `words.txt`.

## Building a lockup

```js
lead("#L2", [0.99, 1.17], 1.95);                 // one time per lead word; leaves at 1.95
keyDots("#L2 .key", [1.35], [0.058]);            // keyword starts when it is spoken; seconds per letter
drift("#L2", 0.99, 2.34);                        // slow slide while it is up
arc("#L2a", { cx: 352, cy: 142, rx: 368, ry: 112 }, 0.44, 0.07, 1.4, 0.42);   // "(" low left
arc("#L2a", { cx: 352, cy: 142, rx: 368, ry: 112 }, 0.9, 0.075, 1.46, 0.42);  // ")" high right
under("#L2u", 1.84);                             // orange dash, near the end of the word
smear("#L2 .key", 2.2022); fadeOut(["#L2a", "#L2u"], 2.2022);                 // out with the next phrase
```

- Seconds per letter: the word should finish forming just as it is said. 0.03-0.04 for a quick word, 0.05-0.07
  normally, 0.085 for a slow one.
- The ellipse for arcs is centred on the keyword and a little bigger than it (rx = half the word's width + 30).
- The next lockup's lead types in the same place while the old keyword is still up, then the old keyword smears out
  as the new one starts. The lead of lockup N leaves when the lead of N+1 starts.
- **Do not swap the keyword on every phrase.** Aim for one keyword every 1.5-2.5 s (the example has 10 in 18 s).
  When the sentence runs on, keep the keyword and give the lockup a second lead line: two `.lead` divs with
  classes `la` and `lb`, then `lead("#L5", [...], tOut, ".la")` and `lead("#L5", [...], tOut2, ".lb")`. A name or a
  source ("battered recipe notebook") deserves a long hold.
- Pick keywords that carry the meaning (the thing, the number, the source). Skip weak ones ("in a starter").
- A keyword can get one small picture drawn in light strokes inside its `svg.arcs`: the example draws a clock
  beside "hour" and runs its hand once round. Draw paths with `pathLength="1"` and `draw()`.

## Tableau (two or three per film)

The big moments: a count ("three things"), the core idea ("speed to rise"), the payoff ("7 times more likely to
lift that loaf"). Each one is a lockup whose keyword arrives with `keyStreak` instead of `keyDots`, plus:

```js
lines("#T1", 2.72, 40, 60, 470, 7, 5); keyStreak("#T1 .key", [2.76]);          // light lines, then the streak word
keyStreak("#T1 .sb", [2.85], { y: 60, sy: 2.4, sp: 12 });                      // the sub line, smaller streaks
comet("#cm1", 2.72, 0.36);                                                     // the trail (svg with .g and .k paths)
card("#k1", 2.81, 13); card("#k2", 2.9, 15); card("#k3", 2.99, 14);            // cards pop along it, 0.09 s apart
draw("#tk1a", 2.84, 0.16); draw("#tk1b", 3.1, 0.16);                           // a small tick arc at each end
sparks(3.04, 900, 1040, 3, 6);                                                 // where the trail ends
gsap.set("#sc1", { left: 150, top: HEAD[1] - 273, rotation: -7 });
script($("#sc1 .w"), 3.18, 0.3);                                               // the script word, behind the head
```

- **Trail**: an `svg.dd` (1080 x 1920 viewBox) with the same path twice, classes `g` (orange glow) and `k` (white
  core). Start it near the keyword's right end, sweep up and right, come down the right side, end beside the head.
  0.34-0.46 s. Tick arcs are `path.tk` with `pathLength="1"`.
- **Cards** grow along the trail, each bigger than the last, tilted 11-15 degrees, overlapping like a fanned chain.
  Two kinds:
  - photo cards (`.card` with `.gl`, `.ph` holding an `<img>` and an optional `<b>` number, `.wh`): a real thing in
    the shot. Make the stills with `tools/card.py` (3:4). Never a computer screen: what is on it may be private.
  - numbered tiles: `tiles("n", [[x, y, width], ...], t0)` builds a chain, the last one in orange. Use them for a
    count the speaker says ("7 times": seven tiles, then dim the first six to 0.62).
  Cards must picture what the speaker says. If nothing in the sentence can be pictured, use the trail and script word alone
  (the example's second tableau).
- **Script word**: the word the sentence lands on ("first", "rise", "that loaf"). It is a `.scr` div inside `#cam`
  with `data-layout-allow-occlusion` (on the `.scr` and on each `.w` inside it, or the linter fails the film), placed so its tail runs behind the hair (top about `HEAD[1] - 273` for a
  216 px word). It needs a head window over it:
  `<div class="cutw hd" id="cut1"><video id="cut1v" class="clip" src="assets/v/cut_col.webm" muted playsinline data-start="3.0030" data-duration="1.6016" data-media-start="3.0030" data-track-index="3"></video></div>`
  The window starts a few frames before the word writes on and runs until the word is gone. `data-start` sits on a
  frame edge (frame x 1001/30000) and `data-media-start` equals it, or the head doubles. Windows must not overlap.
- A card can answer a later line: in the example card 1 jumps forward when the speaker says "and the first one".
- Out: `smear` the keyword and sub line, `cardsOut([...], t - 0.03)`, `fadeOut` the ticks, `scriptOut("#sc1", t)`.
  The last tableau stays up through the hold.

## Camera

`camera([[0, 1.2], [1.2212, 1.0], [4.4711, 1.2], ...])`: the film opens pushed in (1.2), then alternates 1.0 and 1.2
on the big phrase changes. Each move is a 0.75 s sine zoom starting 0.3 s before its time, with a slow creep between.
Put a move where a lockup changes into or out of a tableau, and on every jump cut inside the source.

Rules:
- No hard cuts: nothing switches on in one frame. Lead lines leave on a 0.16 s defocus, keywords
  smear over 0.24 s, cards and strokes fade over 0.2-0.26 s.
- Slow, smooth zooms: sine and power2/power3 eases only, no expo, no back on the camera.
- Few moves: about one camera move every 3-4 s (the example has 5 in 18 s), never two
  within 2 s. More than that feels restless.

**Jump cuts inside the source.** A clip that was cut from a longer take has jump cuts of its own. `new_film.py` finds
them (`src/cuts.json`, and the `CUTS` line) and `dips(CUTS)` puts a defocus dip on the shot that peaks on each cut.
A dip alone on a still camera looks like a mistake, so plan a camera move on each one (give `camera()` the cut's
time). No film burns in this style: there is no scene change big enough to earn one.

## Opening and ending

- `opening()`: a pale square sits top left for three frames, folds to a line, drops onto the speaker, who flashes white
  for a few frames (`#cutF`, the cutout for the first 0.7 s). The first lead word types during it.
- `hold()`: the film ends on a 0.7 s hold so the last tableau can be read. The footage freezes (baked into the
  plate), the camera keeps creeping, the music fades over the last 0.6 s. Choose the freeze frame from
  `qa/endframes.jpg`: the last frame where the eyes are open and the shot has not changed. If a script word is up at
  the end, its head window must run to `HOLD`; the still `#cutE` takes over from there.

## Sound

The voice at 1, the music bed at 0.26, effects quiet. Each effect is placed so its peak lands on the picture:

| File | Length | Peak at | Use | Volume |
|---|---|---|---|---|
| `swish2.wav` | 0.19 | 0.07 | the square folding (t = 0) | 0.26 |
| `shutter.wav` | 0.38 | 0.24 | the white flash (t = 0.30) | 0.20 |
| `whoosh_soft.wav` | 0.90 | 0.35 | under each zoom: start 0.42 s before the zoom's time | 0.22 |
| `whoosh_soft.wav` / `whoosh1.wav` | 0.90 | 0.35 | a trail: start 0.3 s before `comet()` | 0.28-0.30 |
| `pop1.wav`, `pop2.wav` | 0.26, 0.20 | 0.02, 0.04 | cards, alternating, on each card's start | 0.30-0.42 |
| `tick1.wav`, `tick2.wav` | 0.17, 0.19 | 0.01 | an underline or a small drawing | 0.30-0.36 |
| `ding2.wav` | 1.20 | 0.03 | a script word starting to write | 0.22-0.24 |
| `riser1.wav`, `swish1.wav` | 1.00, 0.67 | 0.85, 0.18 | spare | 0.2 |

Every `<audio>` needs its own id and a track index that no overlapping clip shares (22-27 for effects).
Aim for about -14 LUFS with the peak under -1 dBFS (`finish.sh` prints both and takes a gain in dB).
The kit contains upstream sound effects and instrumental beds generated with Sound. To use your
own licensed files, replace the wavs in the project's `assets/audio` and pass `--music`.

## Things that break

- **A script word in front of the face**: its head window is missing, starts late, or is off a frame edge.
- **A ghost edge round the head**: the cutout box in the layout block was edited by hand, or the plate was re-baked
  without the cutout. Bake again; `bake.py --at T` reports the seam.
- **The head leaves the mask** when the speaker leans: widen the ellipse in `.cutw.hd` for that film (the two radii) and say
  so in a comment; a re-bake resets it.
- **A blur on a still camera**: a source cut with no camera move on it.
- **Blurred freeze at the end**: a source cut after the freeze frame is still in `CUTS` (bake removes them; do not
  add it back).
- **A keyword running under the like button**: it passes x 930 below y 1150, or x 980 anywhere. Shrink it.
- **Linter**: `text_occluded` on script words needs `data-layout-allow-occlusion`; `outside_safe_zone` warnings for
  the stricter Shorts/TikTok zones are fine while the content is inside the box above; `line_unread` on the last line
  means the hold is short (0.7 s is the default; `bake.py --hold`).
- **Seek safety**: every animation is a tween on the one timeline `tl` or a `drive()` callback. No `setTimeout`, no
  `Math.random` (use `rng(seed)`), no CSS animations.

## Helpers (in the kit, inlined into index.html)

`lead` `keyDots` `keyStreak` `lines` `smear` `fadeOut` `drift` `under` `arc` `draw` `script` `scriptOut` `comet`
`card` `cardsOut` `tiles` `sparks` `camera` `dips` `opening` `hold`, plus `drive(t, d, fn, ease)` for anything
procedural, `rng(seed)`, and `fe(t)` to snap a time to a frame edge. Each has a comment above it saying what its
arguments are.
