"""config: the tutorial's settings, <work>/tutorial.json. Everything but "source" has a default.

{
  "source": "/path/to/recording.mov",      a 1920x1080, 30 fps screen recording with your camera in a corner
  "app": [48, 105, 1392, 870],             x, y, w, h of the app window in your recorder's layout
  "overlay_pos": [1440, 745],              where the 480x320 slot for badges and GIF cards sits (here: under the camera square)
  "open": [[0, 23.2, 1], [23.2, 52, 6]],   a hand-cut opening: [start, end, speed]; the automatic cut starts where it ends
  "remove": [[479, 498], [1112, 1112]],    word ranges to take out, inclusive (false starts, fumbles)
  "blur": [{"s": 61.0, "e": 74.5, "rect": [220, 300, 400, 40]}],     source seconds: a name or a key blurred while it is on screen
  "private": [[300, 341]],                 source seconds never shown, not even fast-forwarded
  "counter": "layers",                     optional: a chip that counts every time you say this word
  "gifs": [["cat-typing", 2977, 3.6, 250]],  [gif in the library, word number, seconds, card height]
  "fix": {"\\\\bget hub\\\\b": "GitHub"}         caption spelling fixes, regex -> text
}
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from paths import FFMPEG, FFPROBE, G, HYPERFRAMES, SFX, load_words, tool, tool_command  # noqa: F401


def load(W):
    p = f"{W}/tutorial.json"
    if not os.path.exists(p): sys.exit(f"{p} is missing. Write it first:\n\n{__doc__}")
    c = dict(app=[48, 105, 1392, 870], overlay_pos=[1440, 745], open=[], remove=[], blur=[], private=[], counter="", gifs=[], fix={})
    c.update(json.load(open(p)))
    if "source" not in c: sys.exit(f"{p}: add \"source\", the recording")
    return c
