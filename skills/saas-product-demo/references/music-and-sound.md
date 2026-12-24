# Music and sound

## The track
- **Light and bright**: happy, hopeful indie or electronic pop, 118-132 BPM, no vocals. Club EDM and dark, tense or epic beds fight the voice and the story.
- Choose a Sound instrumental from the shared kit or an authorized local track. Measure its downbeats and set the edit's tempo and lead silence against this recording. Copy the chosen file to `assets/audio/src/track.wav` and use `tools/music.json` for its cuts.
- For a real lift, use a track you are licensed for (WAV, full length) in the same place. `assets/audio/src/` is gitignored.

## Find the grid, the downbeats and the lift
```bash
npx --yes hyperframes@0.10.41 beats assets/audio/src/track.wav --json > work/beats.json
$PY ~/.claude/skills/motion-toolkit/scripts/hits.py assets/audio/src/track.wav --beats work/beats.json -o work/hits.json
```
The output lists the downbeats (bar starts), lifts (the song's big rises) and the ending. At 128 BPM, one beat is 0.469 s and one bar is 1.875 s. Put scene starts, claims and card landings on that grid. Moving a scene by exactly one bar keeps everything after it on the beat.

## Arrange: `tools/music.json` then `$PY tools/music_build.py`
```json
{ "film": 49.3, "source": "assets/audio/src/track.wav", "lead_silence": 5.15,
  "segments": [{"from": 14.063, "dur": 37.53}, {"from": 135.938, "dur": 6.655}], "out": "assets/audio/music.wav" }
```
- `lead_silence` keeps the pain hook silent. The first segment starts one bar before the song's first lift, so the lift lands exactly on the reveal (lead + (lift − from) = reveal time).
- The last segment is the song's own ending under the end card. Put every cut on a downbeat. The builder joins segments with a 30 ms crossfade.
- Check by ear at each cut. The ending should resolve, not fade mid-phrase.

## Level and ducks
- The music clip sits in `index.html` at `data-volume="0.38"` with `data-fade-out="1.2"`. That puts the bed around -19 LUFS in the mix. Around -14 is too loud under a voice.
- Run `$PY tools/ducks.py [--reveal 7.025] [--duck 0.5]`. It writes a `data-automation` volume lane: silent until one bar before the reveal, a swell under the narrator's question, full on the reveal, then -6 dB under every voice passage (lines less than 1 s apart share one duck). Re-run it whenever a voice line moves.
- No low-pass "underwater" bed under the hook. Silence is the point.

## SFX
Copy sounds from `~/.claude/skills/reels-shared/kit/sfx/` (made in code, free to use) or your own licensed library into `assets/audio/`. Use one `<audio>` per hit in `index.html` with an id and a measured `data-start`. Keep them quiet: volume 0.15-0.4, under the voice.

| Moment | Sound | Kit file |
|---|---|---|
| dead-air counter | soft tick each second | `tick-1.wav` at volume 0.25 |
| hero card lands on the lift | soft pop | `pop-1.wav` |
| first two reel steps | slot clunk (wooden, short) | `marker-1.wav`, `marker-2.wav` |
| later steps and the run | ticks, closer and closer, timed from the reel's curve (`window.__rvSched` in the reveal) | `tick-1.wav` to `tick-3.wav` |
| world sweeps in | one soft whoosh | `whoosh_soft.wav` |
| camera whips | short whoosh, low volume | `swish-1.wav` |
| UI actions | click, key taps, check tick | `tick-2.wav`, `pop-3.wav` |
| end-card dot lands | soft pop | `pop-2.wav` |

No risers, no booms, no club impacts.

## Final loudness
After the render, normalise the whole mix to -14 LUFS, true peak -1.5 dBTP, with the video stream copied (see `qa-and-render.md`). Then measure the hook window (should be quiet), the reveal (music up) and a voiced feature beat (voice clearly on top).
