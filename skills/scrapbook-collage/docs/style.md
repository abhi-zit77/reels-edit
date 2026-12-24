# Scrapbook collage: the look, piece by piece

Read this before writing a scene. The starter `index.html` (from `tools/new_collage.py`) already holds one of each
scene kind with placeholder words; `examples/bake-rye/index.html` is a full 18 s film.

## 1. The idea

A new picture every few seconds that rotates between a close-up, a wide shot and a paper collage, with a small line over
one huge tight word, all on one talking clip. The accent is orange (`--ac` in `engine/kit.css`, `AC` in `engine/kit.js`, and
the orange tone in `tools/bake.py`: change all three for your own colour). The "wide" shot is made from the real frame, with
the wall stretched upward, and all words sit above the head.

## 2. The four scene kinds

Every id inside a scene starts with the scene's id (`s3k`, `s3cut`), so a scene is copied by changing that prefix.

**Close-up** (`close.mp4`). Head and shoulders in the lower 60% of the frame, the wall above the head is where the
words go. A small white line (`.sm`, 66 px) lands word by word, then one huge word (`.g`, 190 to 360 px, tight
tracking) with an orange highlight bar (`.bar`) wiping in behind its lower half, or a coloured pill (`.pill`) under
it holding two or three more words. The film's first close-up has the tracker box round the head (`.fbox.auto`,
sized from the speaker's baked face). A close-up can hold two word blocks: the first leaves to the right and the second
slides in from the left (`tswipe`), for a sentence that is too long for one block.

**Wide** (`wide.mp4`). The speaker sits small and low and the words sit on the wall as if painted there: small line, then
Bebas caps in orange (`.caps`) that build out of squares (`pixelReveal`) while loose orange squares flicker
(`mosaic`) and three sparks fall (`sparks`). For a second line in the same shot, a light streak runs round the
frame (`streak`) and lands two or three glowing words beside the speaker's shoulder (`glowIn`, `.glowtx`). The words are
children of `.cam`, so they move with the wall during the push.

**Cross collage** (`.scene.lt`, grey paper). Six duotone tiles cut from the speaker's own frame (three orange, three black
and white, `assets/img/tA..tF.jpg`) in a loose cross, the colour cutout in the middle, tiles D, E and F in front
of the chest so the cutout's flat bottom edge is hidden. The small line, the key word in white across the chest
(`slam`) and one orange script word that writes on (`writeOn`, SignPainter, tilted -6 degrees). Numbers stamp onto
three tiles if the speaker counts ("three things": 1, 2, 3). Dust specks drift. Use it for the line that names what the
video is about.

**Scrapbook board** (`.scene.lt` with `.rays`). The long scene, 5 to 7 s, for the part where the speaker explains or
quotes. The speaker sits large and centred in the lower half for the whole scene. Above and round the head, in order: a
headline in dark Bebas caps on an orange brush stroke; a polaroid of the speaker with a handwritten caption and tape; a
stopwatch whose hand runs for the scene; an alert card. Then the headline shrinks to a tag in the top-left corner
and a notebook page takes the space: a serif title (the source the speaker names), handwritten lines that land word by word
(Caveat), tick boxes that get ticked as the speaker finishes each point, an underline on the last line. Change the props to
what the speaker is talking about (the example's are a stopwatch and "Own size" alerts because the line is about speed to
rise). Keep it to five or six props; every prop pictures something the speaker says.

**Rhythm.** A scene every 3 to 4 s on average, one long board, never more than eight scenes in 18 s (the example
has seven; more than that feels restless). Open and end on a close-up. Rotate the kinds:
close, wide, collage, close, wide, board, close.

The face does not have to be in every scene, so a
collage or board without the cutout is fine when the line is about a thing rather than the speaker.

## 3. Scene changes: swipes and film burns, nothing else

No hard cuts, and no zooming in and out on cuts: over a whole reel it looks messy. Two slow, smooth changes do all the work.

- **Swipe right** (`swipe(old, new, C)`): the old scene slides off to the right and the new one follows it in from
  the left as one eased move (power3.inOut, 18 frames, centred on the cut) with sideways blur at its fastest point.
  Both scenes are on screen during it, so their `win()` and their video windows are widened by `H` (9 frames) on
  that side.
- **Burn cut** (`burnCut(old, new, C)` plus a burn tag): a film burn's white peak sits on the cut frame; the
  picture only goes soft for a moment. `tools/burn.py` prints the tag and both script lines.
- **Alternate them**: swipe, burn, swipe, burn. Never two burns in a row, never a zoom, punch-in or scale on a cut.
- **Inside a shot**: a line change is a text swipe (`tswipe`), not a camera move.
- **Camera**: one slow straight push per shot for its whole length (`push`, 1.0 to 1.04 or 1.06). All pushes go inward.
- **Burns**: the clips in `assets/burns`, about 0.3 s, peak on the cut, three or four in a reel plus one in
  at the start (`--open`) and one out at the end (`--close`), no clip twice.
- **The clip's own jump cuts** (`jumps.txt`): put scene cuts on those frames. One that falls inside a scene gets
  `jumpSlide("#s4cut", fr(302))` on a cutout (a 28 px eased slide that is soft in the middle) or `jumpDip(i, t)` on
  a close or wide shot. Nothing jumps bare.

## 4. Type

| Voice | CSS | Font | Used for |
|---|---|---|---|
| small line | `.sm` | Inter Tight 600, -0.04em, 58 to 76 px | the words around the key word |
| huge word | `.g` | Inter Tight 700, -0.055em, line-height .8, 176 to 360 px | the one word the line is about |
| caps | `.caps` | Bebas Neue, 184 to 272 px | words on the wall, the board headline, the closing line |
| script | `.script` | SignPainter (macOS), Caveat fallback, 158 px | one word per film, orange, written on |
| handwriting | `.hand` | Caveat 700, 50 to 62 px | notebook lines, polaroid caption |
| note title | `.note .ttl` | Playfair Display 700 (bundled with HyperFrames) | the source the speaker names |

Every word is its own `<span class="w">` and appears on the frame the speaker starts saying it. The one word move is `bl`:
out of a 20 px blur, a little low and small, tinted pale orange, it sharpens and turns white (or ink on paper:
`{ c: INK, c0: AC }`) in about 0.25 s. Accent `#ff6a1f`, pale `#ffb27a`, ink `#15110e`, paper `#e9e7e4`, the red
pill `#e5121c` is for a number claim only.

Show only words the speaker says, spelled as spoken. No invented labels on props: the alert cards in the example say
"Own size" because the speaker says "own size".

## 5. Where things go

Phone safe area: **x 100 to 980, y 270 to 1590, and under x 890 below y 1150**. Words never sit on the face or
chest; in footage shots they live above the head.

| Scene | Rows (left, top, size) |
|---|---|
| close, block with bar | small 176, 318, 66 · huge 166, 392, 360 (short word) · bar 160, 538, 610 x 150 |
| close, block with pill | small 128, 300, 66 · huge 120, 366, 222 (two words) · pill 300, 556, 72 |
| close, closing caps | small 128, 290, 66 · caps 124, 372, 246 |
| wide | small 150, 560, 70 · caps 144, 632, 272 (box 800 x 240) · glow words 650, 1000, 76 |
| collage | small 236, 936, 58 · key word 222, 966, 300 · script 262, 1172, 158 · cutout face at (541, 796), 177 wide |
| board | headline 118, 300, 84 and 114, 376, 184 · note 452, 296, 534 x 566 · polaroid 104, 590 · stopwatch 138, 884 · alerts 694, 908 · cutout face at (490, 1141), 275 wide |

The face after the default bake: close plate centre (540, 1224), 463 px wide, top of the hair about y 740; wide
plate centre (540, 1322), 211 px wide. If `bake.py` prints that a framing is off its target, move that scene's rows
by the difference.

**The cutout is placed by the face**, so a scene reads the same on any clip: `<div class="cutw"
style="--fx:490px;--fy:1141px;--fw:275px">` puts the face centre at (490, 1141), 275 px wide. Its bottom edge is
the bottom of the source frame (a flat cut through the chest, about 2.8 face-widths below the face centre): it must
run off the bottom of the frame, as on the board, or sit behind tiles, as in the collage.

## 6. Sound

Voice at 1.0, music bed at 0.28 (`reels-shared/kit/music/bed-upbeat.wav` by default, short fade in and out), quiet effects. Every effect
belongs to something visible.

| File | Use | Start | Volume |
|---|---|---|---|
| `shutter.wav` | the tracker box at the open | 0.03 | 0.22 |
| `swish2.wav` | a swipe, a text swipe | 0.06 before the cut, 0.03 before a text swipe | 0.26 to 0.30 |
| `whoosh_soft.wav` | into a burn cut | 0.37 before the cut | 0.26 to 0.30 |
| `whoosh1.wav` | into the board (the big change) | 0.38 before the cut | 0.32 |
| `swish1.wav` | the light streak | with the streak | 0.26 |
| `tick1`, `tick2` | numbers stamping, ticks being drawn (alternate them) | on the mark | 0.42 |
| `pop1`, `pop2` | a card or polaroid landing, a number popping | on the landing | 0.45 |
| `ding2.wav` | an alert card | on the card | 0.30 |

Every `<audio>` needs an `id`, `class="clip"`, `data-start`, `data-duration`, `data-volume`, and no two on one
`data-track-index` may overlap. Aim for about -14 LUFS with peaks under -1 dBFS (`finish.sh` prints both). The
The upstream effects and Sound instrumental beds can be replaced with your own licensed files if you like.

## 7. Kit helpers (in every index.html, from engine/kit.js)

| Helper | What it does |
|---|---|
| `fr(n)`, `H` | time on the edge of frame n (every cut uses it); half a swipe (9 frames) |
| `win(i, a, b)` | scene `#si` is visible from a to b (b null = to the end); widen a swiping side by `H` |
| `swipe(o, n, t)` | swipe right from scene o to scene n, centred on t |
| `burnCut(o, n, t)`, `tail(id, a, b)` | soft dip under a film burn; fade the burn's tail (both lines printed by `burn.py`) |
| `tswipe(a, b, t)` | word block a leaves right, block b slides in from the left |
| `push(sel, a, b, s1, s0)` | the shot's one slow push |
| `jumpSlide(sel, t)`, `jumpDip(i, t)` | cover the clip's own jump cut on a cutout / on a footage shot |
| `bl(sel, t, o)`, `bls(sel, [t…], o)` | the word move, for one element / for each `.w` in order (`o`: `c` colour, `c0` start tint, `b` blur, `y`, `d`) |
| `slam(sel, t)`, `digit(sel, t)` | the collage's key word lands large / a number pops |
| `pill(sel, t)` | a pill's `.bg` or a `.bar` wipes in from the left |
| `pixelReveal(sel, t, d, {w, h, cell, seed})`, `mosaic([…], t)`, `sparks([…], t)` | caps build out of squares; loose squares; falling sparks |
| `writeOn(sel, t, d, rot)` | the script word writes on with a glow passing through it |
| `streak([paths], t, d)`, `glowIn(el, t)` | the light streak; a word arriving out of its glow |
| `card(sel, t, r, o)`, `alertIn(sel, t, r)`, `bump(sel, t)` | a paper prop drops in at r degrees; an alert pops in; a small pulse |
| `draw(sel, t, d)` | an SVG path draws itself (needs `pathLength="1"`): brush stroke, tick, underline, doodle |
| `tilesIn([[sel, dx, dy]…], t)`, `specks([…], a, b)`, `stamp(sel, t)` | collage tiles settle; dust drifts; a number stamps on |
| `sweep(i, a, b, deg, deg0, ease)` | the stopwatch hand and arc (`#siarc`, `#sihand`) |
| `breathe([…], a, b)` | props float a few px so a long board is never frozen |
| `drive(t, d, fn, ease)` | call fn(0..1) from the timeline; for anything procedural |

## 8. Things that break

- **Procedural effects must go through `drive()`**. The renderer only seeks; anything set from `onUpdate`, a timer
  or `Math.random()` is wrong in the render. No `repeat: -1`.
- **The swipe's blur goes on `#stage`**, never on each scene: blurred separately, each scene's edge fades to the
  dark background and a wide dark band shows at the seam. Every scene must be a child of `#stage`.
- **A second tween on the same property needs `immediateRender: false`** in its `fromTo`, or its start values are
  applied at time 0 (see `burnCut`, `bump`).
- **Never ease a blur with an overshoot** (`back.out`). A negative `blur()` is invalid and the word stays blurred.
- **Cut times on frame edges** (`fr(n)`). A cut between frames flickers after the 240 fps blend.
- **Plate and cutout videos: `data-media-start` equals `data-start`** (film time is clip time); burn videos start at
  their own time. A video's window is its scene's window, 9 frames wider on a side that swipes. Scenes are plain
  divs shown with `win()`; never tween `display` or `visibility` on a `.clip`.
- **Words a word block starts without**: a block that arrives by `tswipe` starts at x -180 with its words hidden by
  their own `bl`; give every word a time or it never appears.
- A long placeholder headline runs under the notebook page once it shrinks to the tag: keep the board headline to
  about 13 characters or lower the tag scale (0.35).
- Expected lint warnings: `font_face_local_only` (SignPainter), `outside_safe_zone` for TikTok's right edge,
  `line_unread` on fast lines. Stacked alert cards carry `data-layout-ignore`. Zero errors is the bar.
- ffmpeg: H.264 needs even sizes; single-image outputs need `-update 1`; to read `cut_col.webm` with alpha put
  `-c:v libvpx-vp9` before `-i`.
- A monitor in the room must stay unreadable: check the bake sheet and every tile in `qa/bake/stills.jpg`.
