# Sound effects and music

The default kit lives under `reels-shared/kit/` in the installed collection. It contains the original upstream effects and four instrumental beds generated with Sound for this edition. You can supply existing audio from an authorized local or connected library.

## Effects library

`kit/sfx/`, or any folder you point `SFX_LIB` at. The renderers read it directly.

- **File names:** `<kind>.wav`, or variants `<kind>-1.wav`, `<kind>-2.wav`, taken in turn so repeats do not sound identical.
- **Levels:** each file is peak-normalised when it loads, so the gains in a plan mean the same thing whichever file is behind them. An
  optional `levels.json` in the folder (`{"whoosh": -3}`) trims a kind in dB without touching a plan.
- **One-off sounds:** give an event a `"file"` (absolute path) instead of a `"kind"`.
- **Stand-ins:** the audio pass prints how many events came from the library and names any kind it had to synthesise. Ship
  with none: add the missing file.

| Kind | What it should sound like | Length |
|---|---|---|
| pop | soft interface pop | 250 ms or less |
| tick | small click or key tap | 80 ms or less |
| ding, chime | soft notification | 900 ms or less |
| whoosh, whoosh_soft | soft air swipe | 300 to 700 ms |
| swish | short fast swipe | 300 ms or less |
| riser | short build | 0.8 to 1.5 s |
| impact, boom, thump | soft low hit | 1 s or less |
| shutter | camera shutter | 400 ms or less |
| marker | marker pen stroke | 300 to 700 ms |
| scribble | pencil circle | 400 to 900 ms |

When you pick your own files: short, clean and dry, no long tails, no music inside an effect. A pop, tick or ding must peak within about 30 ms of
its start, or it lands late. Check that with ffmpeg if you cannot listen. Have 2 or 3 variants of pop, tick and
ding, because they repeat the most. Keep a note of where each licensed file came from.

## Music

None on long videos unless the person asks. When they do:

```bash
python3 $S/music.py final.mp4 --music ~/.claude/skills/reels-shared/kit/music/bed-calm.wav
```

- **Beds in the kit:** `bed-calm`, `bed-steady`, `bed-upbeat`, `bed-warm-pulse`. A bed shorter than the video loops.
- **Choosing your own:** instrumental, sparse under talking (soft keys, pads, light percussion), and at a tempo that suits the pace.
- **Level:** one steady level for the whole video, no ducking. A bed that pumps under speech is distracting. -30 LUFS for a calm video,
  -29 for an upbeat one, with the voice at -16 and the master at -14 LUFS.
- **Check:** transcribe the mix again. Every word must still come through. Put the music in the 1 to 2 minute sample first.
