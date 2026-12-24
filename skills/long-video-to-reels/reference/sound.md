# Sound

Reels ship with quiet UI sound effects under the voice, and music only when it's asked for.

## Effects library

The free kit in `~/.claude/skills/reels-shared/kit/sfx/` is the default library. Its sounds were made in code (`reels-shared/tools/make_sounds.py`), so they are free to use anywhere. Set `SFX_LIB=/path/to/folder` to use your own files instead. `render_reel` reads the folder directly:

- **File names:** `<kind>.wav`, or variants `<kind>-1.wav`, `<kind>-2.wav`… taken in turn so repeats don't sound identical.
- **Levels:** each file is peak-normalised on load, so the gains in the components keep their meaning whatever the file's level. `levels.json` (`{"whoosh": -3}`) trims a kind in dB.
- **Missing kinds** play a built-in synth version, and the run says which.
- **One-off sounds:** for a sound that fits only one beat, put the file in the project and pass its absolute path: `r.sfx(t, "custom", -30, file="/path/to/sound.wav")`.

| kind | used for | search for | length |
|---|---|---|---|
| pop | a piece entering, a GIF card | "soft ui pop", "bubble pop", "interface pop" | ≤ 250 ms |
| tick | typing, counting, checklist items | "ui click", "soft tick", "keyboard tap" | ≤ 80 ms |
| ding | a logo landing, a counter settling | "soft notification", "chime ding", "success chime" | ≤ 900 ms |
| whoosh | layout switches, scenes, GIF cutaways | "soft whoosh transition", "air swipe" | 300–700 ms |
| swish | zooms, small moves | "short swish", "fast swipe" | ≤ 300 ms |
| riser | building into a reveal | "short riser", "tension build" | 0.8–1.5 s |
| impact | the one dramatic beat | "soft cinematic hit", "deep boom short" | ≤ 1 s |
| shutter | a screenshot snapping in | "camera shutter", "screenshot" | ≤ 400 ms |
| marker | a highlighter sweep | "marker pen stroke", "highlighter" | 300–700 ms |
| scribble | a drawn circle, box or arrow | "pencil scribble", "pen circle drawing" | 400–900 ms |

If you build your own library, make 2–3 variants each for pop, tick and ding (they repeat the most). The kit also has `boom`, `chime`, `rustle`, `thump` and `whoosh_soft`, which a script can ask for by name.

## Swapping in your own sounds

Use only files you are licensed to use:
- a sound-library subscription;
- royalty-free packs with a clear licence (CC0, or a licence that allows use in monetised social video);
- sounds you recorded.

Never rip sounds or music from other videos, songs or platforms.

**Picking sounds without hearing them:**
1. Shortlist by title, tags and duration. Prefer short, clean, dry sounds: no long tails, no music bed inside an effect, nothing comedic unless the moment asks for it.
2. Measure each file with ffmpeg: duration, where the peak sits (a pop, tick or ding must peak within about 30 ms), tail length (`silencedetect`), overall level. Reject slow attacks for hits.
3. Put it in the sample render and have a person approve it by ear. If a sound is wrong, swap the file; the code stays the same.

**Logging:** list files from outside the kit in `$SFX_LIB/LICENSES.txt` (and music in the project's), one line each: `date · source · sfx|music · title · id or url · licence`.

## Music, when it's used

- **Tracks:** four free beds ship in `~/.claude/skills/reels-shared/kit/music/` (`bed-upbeat`, `bed-calm`, `bed-steady`, `bed-warm-pulse`), generated with Sound for this edition. Any track you are licensed to use works too.
- **Choosing:** instrumental only. Match the mood and the BPM to the pacing. Under talking, keep it sparse: soft keys, pads, light percussion. Use an instruments-only stem if the full mix is busy.
- **Length:** reels loop, so use a loopable edit at the reel's exact length if the library offers one, or trim on a bar line.
- **Mixing:** `scripts/music.py WORK --video <final.mp4> --music <track.wav> --fade-out 0`.
  - The bed stays at ONE steady level, no ducking: −30 LUFS for calm reels, −29 for upbeat (−28 at most).
  - The voice is level-matched to −16, and the result is mastered to −14 LUFS.
  - Re-run `qa.py` on the result; every word must still come through.
