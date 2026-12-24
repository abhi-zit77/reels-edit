#!/usr/bin/env python3
"""new_reel.py <project_dir> --clip CUT.mp4 [--from S] [--dur D] [--words words.json] [--voice voice.wav]
                             [--music track.wav | --no-music] [--hold S]

Starts a glass-ui-graphics project (HyperFrames, 1080x1920, 29.97 fps) from a 16:9 clip that is ALREADY CUT (retakes and
pauses removed). It writes:

    src/base.mp4            the clip, video only, 29.97 fps (what the mattes and the cutout are made from)
    assets/audio/voice.wav  the clip's sound (or --voice, the cleaned voice track of the same cut)
    assets/audio/music.wav  the music bed trimmed to the film with a fade out (reels-shared's bed-upbeat by default)
    assets/{fonts,burns} and the sound effects in assets/audio
    words.json, words.txt   word timings shifted to the clip (if --words is given), for timing every word
    cutout.json             cutout settings for tools/cutout.py
    index.html              the kit plus three starter scenes (hook with the glass phone, glass tile, studio word)

The film is exactly as long as the clip. If the clip stops right on the speaker's last word, --hold 0.5 freezes its last
frame for half a second (silence under it) so the ending is not clipped. The starter renders once assets/v/cut.webm exists, so next run:
tools/prep.py <project>, tools/cutout.py <project> --at 1, tools/cutout.py <project>, then write the scenes.
"""
import argparse, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import burn  # noqa: E402

FR = 1001 / 30000
XD = 8 * FR
MUSIC = os.path.normpath(SKILL + "/../reels-shared/kit/music/bed-upbeat.wav")      # another track: --music


def run(*a):
    subprocess.run(list(a), check=True)


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("--clip", required=True)
    ap.add_argument("--from", dest="start", type=float, default=0.0); ap.add_argument("--dur", type=float)
    ap.add_argument("--words"); ap.add_argument("--voice"); ap.add_argument("--music", default=MUSIC)
    ap.add_argument("--no-music", action="store_true"); ap.add_argument("--hold", type=float, default=0.0)
    A = ap.parse_args()
    P = os.path.abspath(A.project)
    if os.path.exists(P + "/index.html"):
        sys.exit("there is already a project at %s (index.html exists); pick another folder" % P)
    for d in ("src", "assets/audio", "assets/v", "qa", "renders"):
        os.makedirs(P + "/" + d, exist_ok=True)
    for d in ("fonts", "burns"):
        shutil.copytree(SKILL + "/assets/" + d, P + "/assets/" + d, dirs_exist_ok=True)
    for f in os.listdir(SKILL + "/assets/sfx"):
        shutil.copy(SKILL + "/assets/sfx/" + f, P + "/assets/audio/" + f)

    cut = ["-ss", "%.3f" % A.start] + (["-t", "%.3f" % A.dur] if A.dur else [])
    run("ffmpeg", "-v", "error", "-y", *cut, "-i", A.clip, "-an", "-vf", "fps=30000/1001" + (",tpad=stop_mode=clone:stop_duration=%.3f" % A.hold if A.hold else ""), "-c:v", "libx264", "-crf", "10", "-preset", "fast", "-pix_fmt", "yuv420p", P + "/src/base.mp4")
    run("ffmpeg", "-v", "error", "-y", *cut, "-i", A.voice or A.clip, "-vn", *(["-af", "apad=pad_dur=%.3f" % A.hold] if A.hold else []), "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", P + "/assets/audio/voice.wav")
    counts = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
         "-show_entries", "stream=nb_read_packets", "-of", "json", P + "/src/base.mp4"],
        capture_output=True, text=True, check=True,
    )
    n = int(json.loads(counts.stdout)["streams"][0]["nb_read_packets"])
    clip = n * FR
    if clip < 7:
        sys.exit("the clip is %.1f s; the starter needs at least 7 s" % clip)
    END = round(clip - 0.00005, 4)                  # the film is the clip, frame for frame
    voice = min(dur(P + "/assets/audio/voice.wav"), END - 0.03)

    music = ""
    if not A.no_music and A.music and os.path.exists(A.music):
        run("ffmpeg", "-v", "error", "-y", "-i", A.music, "-t", "%.3f" % END, "-af", "afade=t=out:st=%.3f:d=1.6" % (END - 1.6), "-ac", "2", "-ar", "48000", P + "/assets/audio/music.wav")
        music = '<audio id="mu" class="clip" src="assets/audio/music.wav" data-start="0" data-duration="%.2f" data-track-index="21" data-volume="0.26"></audio>' % (END - 0.005)
    elif not A.no_music:
        print("music not found at %s: add assets/audio/music.wav and its <audio> tag yourself" % A.music)

    if A.words:
        raw = json.load(open(A.words)); raw = raw.get("words", raw) if isinstance(raw, dict) else raw
        g = lambda x, ks: next(x[k] for k in ks if k in x)
        W = []
        for x in raw:
            s, e = g(x, ("s", "start")) - A.start, g(x, ("e", "end")) - A.start
            if -0.05 <= s < clip - A.hold:
                start = max(0.0, s)
                end = max(start, min(e, clip - A.hold))
                W.append({"w": str(g(x, ("w", "word", "text"))).strip(), "s": round(start, 3), "e": round(end, 3)})
        json.dump(W, open(P + "/words.json", "w"))
        open(P + "/words.txt", "w").write("\n".join("%6.2f  %6.2f  f%-4d %s" % (w["s"], w["e"], round(w["s"] / FR), w["w"]) for w in W) + "\n")
        print("words.txt: %d words (start, end, frame, word)" % len(W))

    c1f, c2f = 60, 150                              # starter scene changes: 2.0 s and 5.0 s
    C1, C2 = c1f * FR + 0.0005, c2f * FR + 0.0005
    bh, bt, _ = burn.cut("burn-20", c2f, "b1")
    t = open(SKILL + "/engine/template.html", encoding="utf-8").read()
    for a, b in (("__KIT_CSS__", open(SKILL + "/engine/kit.css").read().rstrip()), ("__KIT_JS__", open(SKILL + "/engine/kit.js").read().rstrip()),
                 ("__END__", "%.4f" % END), ("__VOICE__", "%.2f" % voice), ("__MUSIC__", music), ("__BURN__", bh), ("__TAIL__", bt),
                 ("__C1F__", str(c1f)), ("__C2F__", str(c2f)), ("__S1DUR__", "%.4f" % (C1 + XD)), ("__C2__", "%.4f" % C2), ("__S3DUR__", "%.4f" % (END - C2)),
                 ("__WH1__", "%.3f" % (C1 - 0.38)), ("__WH2__", "%.3f" % (C2 - 0.38)), ("__POP__", "%.3f" % (C2 + 1.8))):
        t = t.replace(a, b)
    open(P + "/index.html", "w", encoding="utf-8").write(t)
    name = os.path.basename(P)
    json.dump({"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json", "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
               "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"}, "media": {"autoProxy": True},
               "authoringSkill": "hyperframes"}, open(P + "/hyperframes.json", "w"), indent=2)
    json.dump({"id": name, "name": name}, open(P + "/meta.json", "w"))
    json.dump({"name": name, "private": True, "type": "module"}, open(P + "/package.json", "w"), indent=2)
    json.dump({"mode": "subject", "limit_above_y": None, "keep_boxes": [], "crop": None, "zoom": 1.0}, open(P + "/cutout.json", "w"), indent=1)
    print("project: %s\nfilm %.4f s (%d frames)\nnext: prep.py, cutout.py --at 1, cutout.py, then the scenes in index.html" % (P, END, n))


if __name__ == "__main__":
    main()
