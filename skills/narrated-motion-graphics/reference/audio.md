# Audio: voice, music, effects

Order matters, because the voice can be timed to the music and the music is cut to the voice:

1. draft timings → build the picture
2. voice take → `voice.py`
3. music → `music.py --events` → (`work/anchors.json`)
4. `voice.py` again if there are anchors → `music.py` → `build.py`
5. `mix_sfx.py`
6. `tools/levels.py` on a render

The profile (`profile.md`), if there is one, names the user's voice, music and sound sources. Without it,
ask for the voice (a recording, or any text-to-speech they have the rights to use) and use the free sounds and
music beds in the reels-shared skill.

A film needs a voice. Music and effects are optional: with no track, skip step 3 and the music runs in
step 4 (`music.py` says there is nothing to do and exits); with an empty sound plan, `mix_sfx.py` writes no
track. Say in the report if the film has none.

## Voice

- Any audio file of the narration works: generated speech or a recording. Save it as `work/<name>.mp3`
  (or .wav) and run `python3 src/voice.py <name>.mp3 [speed]`.
- For generated speech: one take of the whole script keeps the tone consistent. Put direction in whatever
  form the tool takes (many accept bracketed notes such as `[calm, warm, unhurried]` that are not read
  aloud), write numbers as words, and keep punctuation honest: full stops become the long pauses.
- Tell the user the cost before generating. Change a word in the script → take the whole thing again
  rather than splicing one line; the timings follow automatically.
- `voice.py` evens the level, trims pauses, transcribes the result and lines the transcript up with
  `script.txt`. It prints `97 script words; 97 heard`, and above that a line for every place the recogniser
  heard something else. A respelling or a word split in two is harmless; a missing or extra word means fix
  the line or retake.
- Words are timed with the reels-shared `transcribe.py` (falls back to `npx hyperframes transcribe`). The first
  run may download a speech-recognition model. If no transcript comes back, the script stops and
  says how to see the error.
- **Pacing** is `project.json` → `pace`:
  `keep` / `keep_long` = the longest pause left inside a sentence / after a full stop;
  `min_stop` / `min_comma` = the least quiet after a full stop / a comma (0 = as spoken).
  Loud: 0.17 / 0.36 / 0 / 0 (about 2.5 words a second). Soft: 0.2 / 0.42 / 0.5 / 0.28 (about 2.1).
  The optional `speed` argument changes tempo without pitch; prefer changing pauses.
- After any pacing change run `tools/lastwords.py`.

## Music

- `~/.claude/skills/reels-shared/kit/music/` has four original Sound beds: `bed-calm.wav` and
  `bed-warm-pulse.wav` suit the soft style, `bed-steady.wav` and `bed-upbeat.wav` the loud one. They are even beds:
  use `music_bed`, not anchors. To cover the film (`-t` = film length + 1):
  `ffmpeg -stream_loop -1 -i ~/.claude/skills/reels-shared/kit/music/bed-calm.wav -t 50 work/music-edit.wav`
- Or use a track the user is licensed for. If their library can make an edit to a
  given length, ask for one about a second (ambient) to three seconds (a track with an ending) longer than
  the film and let that tool do the cutting; don't splice such a track yourself, because you can't hear
  whether a join works. Save it as `work/music-edit.wav`.
- Check what you downloaded (`ffprobe`): a preview MP3 saved under a .wav name is an easy mistake.
- `python3 src/music.py --events` prints what it finds, for example
  `hit1@0.06 hit2@7.34 lift1@14.96 fall1@23.4 hit3@37.22 lift2@52.32 stop@58.9`.
  A hit is a single accent in a quiet stretch; a lift is where the full band comes in; the stop is where
  the last full section ends and the track rings out.
- **A track with events** (loud style): leave `music_bed` null. The bed is ducked where the full band
  plays and lifted for the tail.
- **An even ambient track** (soft style): the events it prints are noise. Set `music_bed` (about 0.25): one
  level, a soft start, a lifted tail after the voice. Look at where the track's energy actually ends; an
  edit often finishes several seconds before its file does, and that ending should fall about a second
  after the last word.

## Timing the voice to the music (tracks with events)

`work/anchors.json`, in script order:

```json
[
  {"word": 21,  "event": "hit2",  "offset": 0.05, "slots": {"9": 1}},
  {"word": 39,  "event": "lift1", "offset": 0.04, "slots": {"21": 0.55, "31": 0.40, "33": 0.19}},
  {"word": 147, "event": "stop",  "offset": 0.0,  "slots": {"132": 0.55, "141": 0.30, "144": 0.44}}
]
```

- `word` must start at the event's time plus `offset`. Use an offset equal to how early the picture starts
  that word, so the *picture* lands on the event.
- The silence needed is shared between `slots`: words to pause after, between the previous anchor and this
  one, with their shares. Choose sentence ends where the picture wants a hold anyway.
- Good anchors: the first big name or claim on the first hit; the turn of the film on a lift; the last word
  on the stop.
- `voice.py` prints the holds it added. Over about 0.7 s in one slot is a long silence: spread it or move
  the anchor. `!! anchor ... cannot be met` means the voice is already late for that event.
- Anchors also work with `--draft`.

## Sound effects

The plan lives in `src/mix_sfx.py` (helpers `hit`, `typing`, `slam`; `examples/*/sfx_plan.py` are two whole
plans).

- Every sound has something on screen that makes it, at the same word index and offset.
- `hit(t, file)` places the sound's loudest moment one frame after `t`, so a riser ends at `t`.
- The library is a folder of short sounds named by kind (`impact-1.wav`, `whoosh-1.wav`, `pop-1.wav`,
  `tick-1.wav`, `ding-1.wav` ...). The default is the free set in `~/.claude/skills/reels-shared/kit/sfx/`; to use
  your own licensed sounds, put your folder in `project.json` → `sfx_library` and keep the names. Missing files
  are skipped and listed.
- Loud: one or two sounds a second at the busiest, big impacts only on the three or four biggest words, one
  riser into the last. Soft: about a dozen in the whole film, 6-9 dB quieter, nothing percussive.

## Levels

`python3 tools/levels.py renders/<file>.mp4` prints integrated loudness, true peak, and each track's level
per stretch with how far the music sits under the voice.

- Aim for -14 to -15 LUFS; the tool passes -16 to -13 with the peak at or under -1 dBFS and prints
  `loudness OK` or what to change.
- The voice sets the overall level. It is evened to `voice_lufs` in `project.json` (default -15); a voice
  on its own, with no music, tends to measure a decibel or so louder than that. Change `voice_lufs`, rerun
  `src/voice.py`, render again.
- Music 8-12 dB under the voice measured this way (change `QUIET` / `FULL` in `src/music.py`, or `music_bed`).
- These are measurements. You have not heard it; say so.

## Licences

Keep `LICENSES.txt` current as you go: track, artist, source and ids; effect kinds; the voice (who or which
model and voice); generated assets; fonts.
