# Music and sound effects

## Music

`python3 reel.py music` (run by `finish`) cuts the bundled track (`engine/assets/music/bed-steady.wav`)
to the film's length, holds it as a quiet even bed under the voice
(`project.json` → `music_bed`, 0.2), lifts it after the last word, and evens out its loud and quiet stretches so
it sits at one distance under the voice the whole way (`tools/even_music.py`).

Another track (`reels-shared/kit/music/` has four beds):

```bash
python3 reel.py music /path/to/track.mp3 --start 12.5     # start 12.5 s into the track
```

Use only music you are licensed to use, and add it to `LICENSES.txt` in the run. A calm, even track works
best; something with big drops fights the voice. No music at all: delete `assets/audio/music.wav` and build.

## Sound effects

`python3 reel.py sfx` (run by `finish`) writes one effects track from what the picture does. `build` loads the
film in headless Chrome, and every move logs a sound: `pop` a soft pop, `rise` a swish up, `typeInto` and
`counter` key clicks, a list `focus` or `check`, a `cursor` click or a `button` press a tick, every ground sweep a
whoosh, every card dissolve a quiet swish. Automatic sounds are thinned so no more than three land in any 0.45 s;
sounds placed by hand are always kept.

In a scene:
- `pop(el, t, { sfx: false })`: silent
- `pop(el, t, { sfx: "ding", gain: -3 })`: a different sound, 3 dB quieter
- `sfx(t, "shutter", -5)`: one by hand (a frame captured, a page turned, a cross drawn)

| kind | files (`engine/assets/sfx`) | use |
|---|---|---|
| pop | pop-1, pop-2, pop-3 | something arrives |
| up | swish-2 | something rises in |
| whoosh | whoosh-1 (also whoosh-2) | the ground sweep (automatic) |
| swish | swish-1 | the card dissolve (automatic), a quick move |
| ding | ding-1, ding-2 | success, done, a tick |
| shutter | shutter | a frame captured |
| marker | marker-1, marker-2 | a cross or a line drawn |
| scribble | scribble-1, scribble-2 | a circle or a note drawn |
| tick | tick-1..3 | a list item, a key |
| impact, riser | impact-2, riser-2 (also -1) | rare: a big reveal |

Every sound must belong to something you can see. Levels are set per kind (`src/mix_sfx.py`); the review's
loudness line shows the effects track sitting about 20 dB under the voice.

## Levels

`python3 reel.py review` measures the render: it must say `loudness OK` (-16 to -13 LUFS, peak at or under
-1 dBFS) and show the music 10-14 dB under the voice. Too loud overall: lower `voice_lufs` in `project.json`.

## Licences

The shared kit includes original Sound music and upstream effects, also in commercial videos. To use your own licensed audio, save wav files under the same names.
