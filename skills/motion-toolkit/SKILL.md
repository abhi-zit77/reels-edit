---
name: motion-toolkit
description: >-
  After Effects-style motion for any HyperFrames or GSAP video, in one drop-in file (ae-motion.js, which defines window.AE). It gives keyframe tracks with a curve per property, springs, a depth camera with parallax, motion blur from real speed, text animators, mattes, trim paths, speed-matched transitions, beat and word timing, and 34 WebGL looks such as paper, halftone, dither, fluted glass and film burn. Use it when motion should look smoother, or less generic, or when someone asks for springs, overshoot, camera moves, kinetic type, motion blur, shaders, textures, glitch, confetti, or animation synced to music or a voice. It is a helper with no look of its own: narrated-motion-graphics, feature-news-reel, saas-product-demo, long-video-to-reels, paper-pop-out and the youtube skills load it. For a finished video start from one of those.
---

# motion-toolkit

## Windows execution

Use the project Python and `reels-shared/windows/run.py` for the commands below.
Pass a path relative to the Skills folder, followed by the helper's original arguments.
For a script copied into the edit, pass its full path. From PowerShell, `& $py $run hyperframes <arguments>`
runs the pinned renderer and `& $py $run native <tool> <arguments>` runs the corresponding media helper.
The project guide sets `$py` and `$run`, lists every style in its category, and gives the quality checks.


The motion layer for the video skills in this repo. Agent-made video looks generated because of its defaults: every element fades up
on `power3.out` over 0.5 s, even 0.08 s staggers, hand-tweened `filter: blur`, a camera that is a flat 2D pan. Pro After
Effects work has a curve per property, durations that come from distance and weight, a lead with uneven reactions, layered
depth, blur that follows real speed, and transitions that cut at the fastest frame. This skill gives you that as code.

It builds on hughminhphan/motion-kit (MIT): its curve library, timing formula, reaction offsets and text treatments are
inside `ae-motion.js`, credited. The shader looks take their menu from Yuan-ManX/open-motion (MIT), rewritten so they work
and seek safely. Notices are in `licenses/`.

**Needs:** a HyperFrames project (or any page with GSAP 3 loaded). GSAP itself is not bundled: load it from the CDN.
`scripts/hits.py` needs numpy and ffmpeg; `scripts/test.mjs` needs Node 18+.

Files beside this one:

| File | What |
|---|---|
| `ae-motion.js` | the library (plain IIFE, GSAP 3 only, defines `window.AE`) |
| `reference/API.md` | every call with its options |
| `reference/LIBRARY.md` | curves, springs, timing, treatments and which skill wants what |
| `scripts/vendor.sh <project>` | copies `ae-motion.js` into `<project>/assets/` |
| `scripts/test.mjs` | headless checks of the math and seek safety (`node scripts/test.mjs`) |
| `scripts/hits.py <track>` | onsets, strongest hits, downbeats and energy lifts of a music track (run it with `~/.cache/reels-edit/venv/bin/python`, which has numpy). Feeds `AE.beats(json)` |
| `examples/demo-reel/` | the demo: title sequence, UI explainer, transition set (a working reference for every call) |
| `examples/shader-looks/` | the first 12 shader looks on one 9:16 sheet, keyed reveals included |

## Load it

- **A HyperFrames project you control:** `bash ~/.claude/skills/motion-toolkit/scripts/vendor.sh <project>`, then in
  `index.html` `<head>`, GSAP first:
  `<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>` and
  `<script src="assets/ae-motion.js"></script>`. Sub-compositions use the global `AE`.
- **The other skills in this repo** load it on their own (narrated-motion-graphics and feature-news-reel through `build.py`,
  long-video-to-reels through `reelkit.py`, youtube-full-edit through `ytkit.py`). Loading it twice is harmless: the second
  copy returns early. It only defines `window.AE`, so it never collides with an engine's own `pop` or `ticks`.

## Work loop

1. **Pick a register** for the piece (technical, editorial, premium, launch, playful, calm; `reference/LIBRARY.md`). One
   expressive moment in a technical piece is normal; every register at once reads like a demo reel.
2. **Decide what each move is** before how it eases: does this line cut on, sweep on through masks, roll, count, or get thrown
   in? Most supporting text just cuts on. Write the beat times first (from `AE.words` or `AE.beats`).
3. **Author** with the calls below. Elements a camera or transition owns are wrappers; animate their children.
4. **Finish** each composition with `AE.finish(tl, '<composition-id>', duration)`.
5. **Look**: `npx hyperframes check --json`, then `npx --yes hyperframes@0.10.41 snapshot --at <t,...> --no-end` on the frames that matter: the
   fastest frame of every move, one frame either side of every seam, each landing. Fix, then render.

## The calls you will use most

```js
const { keys, camera, textRange, cut, trim, tx, matte, words, beats, settle, influence, react, dur, finish } = AE;
const tl = gsap.timeline({ paused: true });

// An AE layer: one keyframe track per property, any curve per segment ('+0.6' = relative time).
keys(tl, '#card', {
  y: [[0.5, 1560], ['+1.2', 0, 'kit.land']],                 // thrown in from below, long settle
  rotation: [[0.5, 5], [1.85, 0, 'kit.land']],
  scale: [[2.0, 1], ['+0.5', 1.04, 'spring(0.45,0.7)']],      // overshoot and settle (transforms only)
}, { smear: { max: 26 } });                                   // motion blur from its real speed

// A 2.5D camera over depth layers (children of #stage with data-z; far layers oversized, e.g. inset:-30%).
camera(tl, '#stage', {
  z: [[0, -380], [2.6, 0, 'kit.land']], x: [[0, 130], [2.6, 0, 'kit.land']], roll: [[0, -2.2], [2.8, 0, 'kit.heavy']],
  handheld: { x: 3, y: 2.5, roll: 0.08, freq: 0.45 }, until: 5,
});

// AE text animator: a range selector sweeps characters up out of their own masks.
textRange(tl, '#title', 0.3, 1.0, { by: 'chars', from: { yPercent: 118, rotation: 10 }, origin: '0% 100%', width: 0.6, shape: 'kit.land' });

// Transitions are halves that meet at a seam; speeds match across the cut.
tx.whip(tl, { out: '#sceneA', in: '#sceneB', at: 5, dir: 'left' });
tx.iris(tl, { in: '#next', at: 7, x: 946, y: 1222, r0: 20 });    // the object becomes the next world

finish(tl, 'main', 9);
```

Also: `trim` (AE Trim Paths), `follow` (path with auto-orient), `matte.linear | iris | box | track | text`, `tx.push | stack |
wipe | zoom | dip | bars | flip | flash`, `camera3d` (true 3D orbit over z-layers: pan, tilt, orbit, dolly, roll, rack
focus), `track(keys, { interp: 'auto' })` (AE continuous bezier through every key), `spring({ overshoot: 10, duration })`,
`slam`, `flip`, `wiggly`, `odometer`, `swap`, `slot`, `roll` (slot word), `count`, `scramble`, `typeOn` (human rhythm and
caret), `revealWords`, `revealLines`, `textOut`, `drag`, `anticipate`, `arc`, `wiggle`, `shake` (decaying impact),
`grain` / `rgbSplit` (opt-in finishing), `shader` (WebGL looks, below), `shatter`, `burst`, `rings`, `blob`, `orbit`, `slices`, `tx.blinds`, `tx.tiles`, `controller` + `link` (null and pick-whip), `ramp` (time remap), `track` + `drive`
(any value as a function of time). Full list: `reference/API.md`.

## Rules

**Curves and timing**
- No named preset as a default. Choose the curve for the move: `kit.land` (arrive from off-frame), `kit.heavy` (big objects,
  camera), `kit.whip` (state change), `kit.glide` (camera travel), `kit.leave` (exits), `ae.easy` (AE F9),
  `influence(out, in)` (an AE graph-editor handle pair), a spring, or `settle(...)` for something dropped.
- A curve per property: x and y can differ, so travel bends.
- Duration from distance and weight: `dur(px, weight)`. Exits are about 0.65x the entrance and accelerate out.
- A lead and reactions at uneven offsets, `react(i)` (0, 4, 9, 15, 22, 30 frames at 60 fps). Never an even stagger.
- Overshoot only on transforms and only where it is physical (thrown, dropped, a UI key popping). One visible bounce per scene.

**Holds and camera**
- A landed title is dead still. Life goes to the camera (handheld at most 3 px and 0.1 degrees) or to the next element. No
  breathing, pulsing or floating loops on titles or UI, and no slow creeping push late in a scene.
- The camera owns each layer's transform. Far layers are oversized so pans never show an edge. Pass `until` so the camera
  runs for the whole scene.

**Blur**
- Blur belongs to speed. Use `keys(..., { smear })` on the few fast movers, or HyperFrames' root `data-motion-blur="on"`
  (`data-motion-blur-events="on"` with this library, since motion is set from a driver) for everything. Never both on one
  element: put `data-motion-blur="off"` on anything already smeared.
- HyperFrames' render blur skips movers inside a `preserve-3d` world (`camera3d`): a fast mover there renders sharp, so give
  it `smear` (or `AE.smear` with your own speed function).
- Smear and the transitions own the element's CSS `filter` while they run. Never blur-in type.
- Generated wrappers carry inline styles only (or an `ae-` prefix): a short class like `.wm` can collide with the
  project's own CSS.

**Transitions**
- Use 3 to 5 kinds in a film, each caused by something on screen. The cut lands on the fastest frame.
- The outgoing scene must cover the frame until the incoming lands (`tx.whip` does this). When halves live in different
  compositions, run each half in its own composition with the same seam time, extend the outgoing host by the incoming
  duration (about 0.3 s for a whip), and keep it under the incoming host with `z-index`.
- `tx.wipe` and `tx.stack` hide the covered outgoing scene when done. Give the stage behind receding cards a deliberate colour.

**Seek safety and performance**
- Everything is a pure function of timeline time. `drive` uses a property setter, so silent seeks render correctly
  (`onUpdate` does not fire on a silent seek). One driver per property per element. Don't GSAP-tween a property a driver owns.
- No template-literal `querySelector` calls (HyperFrames' StaticGuard rejects them).
- Split text after fonts load (`document.fonts.load(...)` then build), and register the timeline after the build.
- No timers, `requestAnimationFrame` or infinite repeats. Smear filters switch off when the mover is slow, so nothing burns
  CPU at rest.

**Shader looks (`AE.shader`, reference/API.md)**
- A look is a texture or a treatment, not a show. One or two per piece, where they mean something: `paper` under a board,
  `dots` pulsing out from the thing being named, a receipt that resolves out of `halftone` or `pixelate`, `fluted` glass
  sliding over footage as a scene change, `aurora` on a dark navy ground, `grain` / `mesh` behind a soft explainer.
- Keep the video's own colours: pass `colors` (for example paper `#F3EFE7`, ink `#161616`, one accent). Neon and rainbow looks
  date fast.
- Treatments read an `<img>`, a canvas or a `<video>`. DOM cards can't be sampled: render the card to a PNG first (the
  reel kits already do this for receipts) or treat the footage itself.
- No shader looks in youtube-hook-intro: it stays clean. Captions sit on top of a shader, never inside it.
- Look at the frames that matter (`hyperframes snapshot`): edges at `fit: 'cover'` clamp to the frame; with `'contain'`
  the area outside the picture is transparent.

**Restraint (each skill's own rules win for its own videos)**
- Plain first: no eyebrow labels, tracked caps, glows, pills, neon, sparkles or shimmer text. One accent colour.
- Use the real logo for any tool you show.
- Captions: never animate letter-spacing, and nothing appears before its word is said.
- `tx.flash`, `tx.zoom`, `shake`, `grain` and `rgbSplit` suit launches, trailers and music cuts. They are too harsh over
  someone talking.
- 9:16 text stays inside the phone safe area: `~/.claude/skills/reels-shared/docs/safe-area.md`.

## Demo

`examples/demo-reel` is a 21.8 s 1080x1920 reel. 0 to 5 s: title sequence with a depth camera, a range-selector title, a
dropped full stop with an inertial bounce, and a keyframe ruler whose playhead lights each key. 5 to 12 s: a speed-graph
window thrown in with follow-through, its handles pulled live by one null (curve, handles and readout), then a linear versus
eased race that leaves a frame-spacing chart. 12 to 21.8 s: transition set (iris out of the dot, whip, matte wipe, slide
stack, box expansion) and the end card. Render:

```bash
cp -R ~/.claude/skills/motion-toolkit/examples/demo-reel ~/reels/motion-toolkit-demo
bash ~/.claude/skills/motion-toolkit/scripts/vendor.sh ~/reels/motion-toolkit-demo
cd ~/reels/motion-toolkit-demo && npx --yes hyperframes@0.10.41 render --quality delivery --output renders/demo.mp4
```

Renders go in your project, never in the skill folder.
