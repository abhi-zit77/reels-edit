---
name: reels-shared
description: Shared helpers for the reels-edit video styles, installed with every style. Word timings from a clip (transcribe.py), a phone safe-area check for vertical video (phoneview.py), a person cutout so words can sit behind the speaker (cutout.py), Codex ImageGen B-roll, optional keyed picture clients, soundtrack beds, sound effects and silent film burns. Use directly when someone only wants word timestamps for a clip, a check of what a phone hides on a Reel, a transparent cutout of a speaker, a picture made with an image model, or the kit files. For a finished edit, use one of the style skills.
---

# Shared helpers

## Windows execution

Use the project Python and `reels-shared/windows/run.py` for the commands below.
Pass a path relative to the Skills folder, followed by the helper's original arguments.
For a script copied into the edit, pass its full path. From PowerShell, `& $py $run hyperframes <arguments>`
runs the pinned renderer and `& $py $run native <tool> <arguments>` runs the corresponding media helper.
The project guide sets `$py` and `$run`, lists every style in its category, and gives the quality checks.


```bash
PY=~/.cache/reels-edit/venv/bin/python        # made by install.sh
S=~/.claude/skills/reels-shared
```

| Need | Command |
|---|---|
| Word timings `[{"w","s","e"}]` | `$PY $S/tools/transcribe.py clip.mp4 -o words.json` |
| What the phone hides on a 9:16 video | `$PY $S/tools/phoneview.py reel.mp4 --n 8 -o phone.jpg` (rule: `docs/safe-area.md`) |
| The speaker as a transparent webm | `$PY $S/tools/cutout.py clip.mp4 T0 T1 out.webm --kind person` |
| A picture from an image model, cutouts included | `$PY $S/tools/picture.py make "a brass bell" bell.webp --cutout` (read `docs/pictures.md` first) |
| List or export the supplied soundtrack and effects | `python3 $S/tools/make_sounds.py` |
| Make the burns again | `$PY $S/tools/make_burns.py` |

Read the words after transcribing: names and numbers are where it slips, and every style lands each word on the frame it is spoken.

## The kit

`kit/sfx/` holds the upstream effects. `kit/music/` contains four original Sound beds for this Windows edition. `kit/burns/v` and `kit/burns/h` hold the vertical and wide light leaks. To change an edit’s sound palette, supply local files or generate new cues with Sound. Match the cue peak to the intended frame. [Soundtrack credits](kit/music/CREDITS.md)

A burn is screen blended over the scene change with its brightest frame (`peak_frame` in `burns.json`) on the cut.

On Windows, the local media adapters supply mattes and transcription. The Mac route uses Apple Vision and Swift. [Windows media tools](windows/NATIVE-MEDIA.md)
