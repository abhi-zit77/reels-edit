# Glass UI graphics: the look, piece by piece

Read this before writing a scene. The worked example is `examples/bake-rye/index.html`.

1. The idea
2. Colour and type
3. The frame: where the speaker sits, where words go
4. Scene shapes
5. Words
6. Scene changes
7. Motion inside a scene
8. Sound
9. Kit helpers
10. Things that break
11. What does not work

## 1. The idea

A talking-head line becomes a run of short scenes, one per sentence. Every scene is **one colour world and one glass
object that pictures the sentence**: an orange glass phone carrying the hook, a dark tile whose check turns into a
red cross on "doesn't", a green clock orb that throws out small cards on "double their own size within an hour".
The colour carries the meaning (navy = calm studio, red = the bad thing, green = growth or money, orange = your accent). Words arrive one at a time on the voice, out of a soft blur. Scenes never cut: one pushes into a small
object, and that object becomes the next scene's object.

The speaker is on screen in the studio scenes and off screen in the graphic scenes. About half
and half works best: the graphics get room, and the face keeps coming back.

## 2. Colour and type

| Token | Value | Used for |
|---|---|---|
| studio navy | `#15427f` centre to `#040f26` edge (`.bd`) | every scene the speaker is in |
| orange | `#ff6a1f`, glass `#ff8a3a` to `#b5410b` | the hook object, small icons in bubbles |
| near-black | `#03050b` with a navy pool low right (`.dk`) | the lone glass tile |
| red | `#ff1a1a` mark, `#4c0707` flood | the thing that is wrong |
| green | `#55772f` to `#a9c667` flood (`.gbg`), lime `#eaff4a` | a good number, growth, a result |
| violet | `#3b2a8f` to `#9b7cf0` flood (`.vio`), ring `.ring.v`; dark violet `.vbg` for a device at night | the AI doing the work ("magic"), a phone or screen as the object |
| orange world | `#a8440c` to `#ff9a4a` flood (`.obg`), white cards on it | what the speaker ends up with (the posts, the output) |
| white | `#fff` | all words, comet, bubbles |

Your own accent: replace `#ff6a1f` and the glass oranges in `engine/kit.css` and `engine/template.html`.

- **Inter Tight 300**, tracking -0.045em (`.row.lt`): the sentence. 54 to 80 px.
- **Inter Tight 800**, tracking -0.06em, line-height .86 (`.row.hv`): the one or two words that matter. 200 to 262 px.
- **Helvetica Neue italic** in lime with a glow (`.ser`): one word in the whole film, in a colour world, about
  1.45x the size of the line it sits in.
- Emoji come from Apple Color Emoji through `@font-face "Emo"` (`.emo`), so they only render on a Mac.

A new colour world is a flood gradient (darker at the top so white words read), one object, and one accent for the
serif word. Keep to worlds whose colour means something in the line; do not add a colour for variety. A film of
five graphic scenes can use five worlds; a world can come back when its meaning comes back.

## 3. The frame: where the speaker sits, where words go

1080x1920. A phone shows less than the file, so everything that matters stays inside **x 100-980, y 270-1590, and
left of x 890 below y 1150** (Instagram's buttons).

- The cutout is `assets/v/cut.webm`, 1370x1318, in the kit's `.cutw` box at left -104, top 805. `tools/cutout.py`
  crops it around the face so that every clip lands the same: head centred, hair top near y 910, shoulders running
  off both sides and the bottom. The box fades out at the bottom and at its lower-left corner so no straight edge
  shows. A `.seat` shadow sits behind the speaker.
- **Words live above the head, between y 290 and about 880.** Never over the face or chest.
- The phone is 620 px wide (x 230 to 850). Its heavy word stays inside it: three letters at 262 px, four or five at
  about 220 px, longer words on two rows.
- In a graphic scene the object's centre is near (540, 920 to 1040) and words sit above it (y 300 to 520) or inside it.
- Where an `.hv` row's letters really sit (measured): tall letters start at the row's `top`, the baseline is at
  `top + 0.78 x size`, and a g or y hangs to about `top + size`. So a light row above it must end at or above its
  `top`, and the next row can start at `top + 0.85 x size`. A `.lt` row fills `top` to `top + size`.

## 4. Scene shapes

Copy these from the example before inventing a part. A film is 4 to 6 scenes; open on the speaker, end on the speaker.

| Shape | The speaker is | What is in it | Use for |
|---|---|---|---|
| **Hook** (S1) | on screen | Studio, an orange glass phone behind the speaker with a white island, a hand-drawn squiggle, the first words on the phone: light line, one huge heavy word, light line. A pill button left, a tilted icon tile right. The island lets go and runs round as a comet. | The opening line |
| **Glass tile** (S2) | off | Near-black, one dark squircle tile with an icon, the sentence inside it word by word (two captions at most, the first fades before the second). Pips for a count. On the word that turns the line, the icon changes and tile, border and background turn red. | A claim, a count, a twist |
| **Studio word** (S3, S5) | on screen | Studio, no phone. One or two small light lines, then one or two heavy rows, then a thought bubble (two dots and a white disc with one icon or emoji) beside the heavy word. | The name of the thing; the number |
| **Colour world** (S4) | off | A flood of one colour, a ring with an orb in it, the sentence above in two or three light lines with the serif word last, glass cards flying out of the orb, pixel blocks flickering beside words. | The proof, the stat, the result |

Rules that make it one style:
- One object per scene, and the object pictures the sentence. In the example the orb is a clock whose hand sweeps
  once while the speaker says "within an hour"; the cards say "Own size" because those are the words.
- Show only what the speaker says. Cards carry a label and skeleton bars, never invented names, numbers or claims.
- Icons are drawn in SVG, white, round caps, simple (a check, a megaphone, a stopwatch). No downloaded assets.
- A product or platform the speaker names gets its real logo, on an app tile (`.app`, or `.app dkt` for
  a dark one, with its name under it in `.apl`), popping on the frame it is spoken. Nine common logos come with this repo's
  `big-word-app-cards` skill (`assets/logos`); copy the ones you need into the project's `assets/logos`, and take others from
  the product's own press page. Five
  tiles of 150 px fit across the safe width (left 113, pitch 176). See `examples/pottery-lessons`.
- The push target is any small thing that looks like the next object: the pill's check for a tile, a white disc
  (the bubble, or the toggle knob `.knob` in the pill) for an orb, a dark app tile for the dark glass tile.
- The tile's state change does not have to be check to cross: a plus that counts things and turns 135 degrees
  into a cross reads the same way (one tween on the icon's rotation).
- Glass means: a dark or tinted gradient fill, a thin lighter border, a soft inner highlight, a soft drop shadow.

## 5. Words

- Every word is its own `<span class="w">` with its trailing space inside the span, and lands on the frame the speaker says
  it: `wds("#row", [t1, t2, ...])`. Times come from `words.txt`. Blur 12 px to 0, a 7 px rise, 0.17 s.
- The heavy word is slower and softer: `big()` from 34 px of blur and 95% scale over 0.4 s. Give it its own time,
  usually the start of the word.
- The serif word: `serif()`, brighter and 1.25x larger as it lands.
- Lines build up and stay for the scene (a scene holds at most about 12 words on screen). Inside the tile a second
  caption replaces the first: fade the first out with 10 px of blur over 0.16 s, about 0.25 s before the next word.
- Spell words as spoken. Numbers the speaker says appear as numerals in the heavy weight.

## 6. Scene changes

There are no cuts, and nothing is quick or choppy:

- The old scene keeps pushing in and going soft for 0.42 s (`OUT`), ease `power2.in`.
- The new scene dissolves in over it for 8 frames (`XD`, `xfade`) while the old one is still moving. `win()` keeps
  the old scene visible until the dissolve is done.
- The new scene settles out of blur over 0.85 s, ease `power2.out` or `power3.out`.
- Both sides move the same way, always a push in. A pull-back after a push reads as a bounce.

Two kinds, alternate them:

| Kind | Helpers | When |
|---|---|---|
| **Object match** | `pushInto(old, t, from, to)` + `meet(newObject, t)` | Going into a graphic scene. Push into one small thing (the check button, the bubble) so it travels to the spot where the next scene's object sits. A white disc can carry across (`#s4wh` in the example). |
| **Defocus push** | `sOut(old, t)` + `sIn(new, t)` | Coming back to the studio. Add a film burn as a light leak on these: `tools/burn.py <clip> --cut <frame>`. |

Burns are the 9:16 clips in `assets/burns` (made in code, free to use; swap in your own footage if you like), screen blended at 60%, peak in the middle of the
dissolve. At most 3 or 4 in a film and no clip twice. The short example has
two and no closing burn; `burn.py --close` exists if a film needs an ending.

Scene length: one sentence, about 2 to 5 s (a long sentence can run to 6 s if its object keeps changing). Under
2 s feels restless: if the last sentence is short, scaffold with `--hold` so the last scene reaches 2 s.

## 7. Motion inside a scene

- **Open**: `openIn("#s1in")`, the whole first scene pulls back from 1.42x and 30 px of blur in 0.75 s.
- **Drift**: every scene moves a little the whole time (`drift`), 2 to 7% of scale, with different amounts on the
  text group, the object and the speaker so the layers separate. Nothing holds still for more than half a second.
- **Pops** (`pop`, `bubble`): scale .2 to 1 with a small overshoot, `back.out(1.35)`. Larger overshoots looked cheap.
- **Cards** (`cards`): out of the object's centre to their places, 0.5 s `power3.out`, no overshoot, 3 to 4 frames
  apart, the five big ones first then small ones filling the gaps.
- **Comet** (`comet`): the island's white stroke runs a path round the frame and across in front of the speaker, speeding up.
- **Pixel blocks** (`blocks`): 3 to 5 lime squares beside a word, fading up and away over about 10 frames. They
  fade; switching them on and off flickered.
- **State change** (the check opening into a cross): tween the two SVG lines' `attr` with `back.out(1.7)` over
  0.34 s, turn the icon 90 degrees, and turn tile, border and background red 0.05 s later.
- Curves: `power2` and `power3` and `sine`. No `expo` snaps, no 0.15 s whips.

## 8. Sound

Voice at 1.0, music bed at 0.26 (`reels-shared/kit/music/bed-upbeat.wav` by default, fading over the last 1.6 s), quiet effects from
`assets/audio`. Every effect belongs to something visible; start times put the loudest point on the action.

| File | Peak is at | Use | Volume |
|---|---|---|---|
| `whoosh_soft.wav` | 0.40 s | the open (start 0); defocus changes: start at change - 0.38 | 0.22 / 0.30 |
| `whoosh1.wav` | 0.40 s | object-match pushes: start at change - 0.38 | 0.32 |
| `swish1.wav` | 0.15 s | the comet letting go | 0.24 |
| `swish2.wav` | start | an icon flipping, the beat before a heavy word | 0.22 to 0.30 |
| `tick1`, `tick2` | start | counted words (alternate them), last small cards | 0.34 to 0.42 |
| `pop1`, `pop2` | start | a heavy word or bubble landing, the first cards | 0.32 to 0.42 |
| `ding2.wav` | start | arriving in a colour world; the last bubble | 0.18 to 0.20 |

Every `<audio>` needs an `id`, `class="clip"`, `data-start`, `data-duration`, `data-track-index`, `data-volume`.
Two sounds that overlap need different track indexes. Target about -14 LUFS with peaks under -1 dBFS (`finish.sh`
prints both). The upstream effects and Sound instrumental beds can be replaced with
your own licensed files if you like.

## 9. Kit helpers (in every index.html, from engine/kit.js)

| Helper | What it does |
|---|---|
| `F(n)` | the time of frame n, on a frame edge. Every scene change is `F(frame)` |
| `win(i, a, b)` | scene `#si` is visible from a to b (b null = to the end); pass `b = next change + XD` |
| `xfade(n, t)` | scene n dissolves in over 8 frames |
| `sOut(sel, t)`, `sIn(sel, t)` | defocus push out of a scene, focus in to the next |
| `pushInto(sel, t, [x, y], [x2, y2], {scale, blur, out})` | zoom into a small thing so it travels to (x2, y2) |
| `meet(sel, t, {from, d})` | the next scene's object grows out of blur to meet the push |
| `openIn(sel, d)` | the film's first move |
| `tail(id, a, b)` | fade a burn layer from a to b (printed by `burn.py`) |
| `punch(sel, t, a, b)` | a jump cut inside a studio scene: 16 frames of push on the speaker (scale a to b) with the cut in the middle |
| `gone(sel, t, d)` | words blur away to make room for the next ones in the same scene |
| `wds(sel, [t...], {b, y, d})`, `wd(el, t, o)` | words land on their times |
| `big(el, t, {d, b})` | the heavy word |
| `serif(el, t)` | the one serif word |
| `pop(sel, t, d)`, `bubble(d2, d1, bb, t)` | overshoot pop; thought bubble in three pops |
| `drift(sel, a, b, s0, s1)` | slow linear scale between two times |
| `draw(sel, t, d)` | draw an SVG path that has `pathLength="1"` |
| `comet(sel, t0, t1, {len, lead, w})` | run a white stroke along a path |
| `blocks(host, x, y, t, n, R)` | pixel blocks beside a word (`R = rng(seed)`) |
| `cards(host, {x, y}, [[cx, cy, scale, t]...], html)` | glass cards fly out of a point |
| `sparks(host, {x, y}, t, n, R)` | sparks on a colour world's first frames |
| `drive(t, d, fn, ease)` | call fn(0..1) from the timeline; for anything procedural |
| `rng(seed)` | repeatable random numbers |

## 10. Things that break

- **Procedural effects must go through `drive()`**. The renderer only seeks, and GSAP does not fire `onUpdate` on a
  seek. Anything set from `onUpdate` shows in preview and vanishes in the render.
- No timers, no `Math.random()` (use `rng(seed)`), no `repeat: -1`.
- **Scene changes on frame edges**: `F(frame)`. A change between frames flickers after the 240 fps blend.
- A cutout `<video>` in each studio scene: `data-start` = the scene's start, `data-media-start` = the same number
  (the clip plays in sync with the voice), `data-duration` = to the next change + `XD`. Never tween `display` or
  `visibility` on a `.clip`; `win()` does it on the scene div.
- **One HTML file with `data-composition-id` in the project root.** A backup copy beside `index.html` fails the
  check ("multiple root compositions"); keep copies in a subfolder.
- `fromTo` tweens that start later than 0 on something already animated need `immediateRender: false` (see `sOut`,
  `pushInto`), or the scene starts in its end state.
- A burn at 60% over the face goes milky if it sits there for long: keep the peak inside the dissolve and let
  `tail()` fade it.
- Fine text in cards (27 px and under) is texture. The check's "type floor" warning is expected for it.
- The check's `outside_safe_zone` warnings use YouTube Shorts' zones; judge the frame with the phone view instead.
- ffmpeg: single-image outputs need `-update 1`; to read `cut.webm` with alpha put `-c:v libvpx-vp9` before `-i`.
- **A matte that is one frame late.** The clip and its mattes round their timestamps differently, so pairing them by
  timestamp puts the matte a frame late in places, and one frame of the room flashes beside the head at a jump cut.
  `cutout.py` pairs by frame number. If you write another filter graph that joins `base.mp4` with
  `_fg.mp4`, `_person.mp4` or `_keep.mp4`, start every input with `settb=1/30000,setpts=N*1001`. And after any
  render, look at the single frames either side of each jump cut that sits inside a studio scene.

## 11. What does not work

- **The speaker on screen for the whole film** (one cutout layer above every world): it crowds the graphics and tires the eye.
- **Glitch slips and inverted frames**: they read as hard cuts.
- **Hard cuts and 2-frame flashes**: make every change a dissolve inside a push.
- **Burns at full strength on the change**: at 60%, mid-dissolve, they read as a light leak instead of a cut.
- **3D or generated objects**: an SVG orb that pictures the words is lighter, sharper and matches the glass.
