#!/usr/bin/env python3
"""new_intro.py <project_dir> --clip CUT.mp4 [--from S] [--dur D] [--words words.json] [--voice voice.wav]
                              [--music track.wav | --no-music] [--tail 0.6]

Starts a flower-collage-intro project (HyperFrames, 1920x1080, 29.97 fps) from a clip that is ALREADY CUT (retakes and
pauses removed). It writes:

    src/base.mp4            the clip, video only, 29.97 fps (the Before picture, and what the mattes are made from)
    assets/audio/voice.wav  the clip's sound (or --voice, the cleaned voice track of the same cut)
    assets/audio/music.wav  the music bed trimmed to the film with a fade out (a free bed from reels-shared by default)
    assets/{img,fonts,burns} and the sound effects in assets/audio
    words.json, words.txt   word timings shifted to the clip (if --words is given), for timing every word
    bake.json               cutout settings for tools/bake.py
    index.html              the kit plus three starter scenes (footage, light collage, dark) that already render

The film is the clip plus --tail seconds, because the closing film burn needs air after the last word.
Then run: tools/prep.py <project>, tools/bake.py <project> --at 1, tools/bake.py <project>, and write the scenes.
"""
import argparse, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import burn  # noqa: E402

FR = 1001 / 30000
MUSIC = os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "reels-shared/kit/music/bed-steady.wav")


def run(*a):
    subprocess.run(list(a), check=True)


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("--clip", required=True)
    ap.add_argument("--from", dest="start", type=float, default=0.0); ap.add_argument("--dur", type=float)
    ap.add_argument("--words"); ap.add_argument("--voice"); ap.add_argument("--music", default=MUSIC)
    ap.add_argument("--no-music", action="store_true"); ap.add_argument("--tail", type=float, default=0.6)
    A = ap.parse_args()
    P = os.path.abspath(A.project)
    if os.path.exists(P + "/index.html"):
        sys.exit("there is already a project at %s (index.html exists); pick another folder" % P)
    for d in ("src", "assets/audio", "assets/v", "qa", "renders"):
        os.makedirs(P + "/" + d, exist_ok=True)
    for d in ("img", "fonts", "burns"):
        shutil.copytree(SKILL + "/assets/" + d, P + "/assets/" + d, dirs_exist_ok=True)
    for f in os.listdir(SKILL + "/assets/sfx"):
        shutil.copy(SKILL + "/assets/sfx/" + f, P + "/assets/audio/" + f)

    cut = ["-ss", "%.3f" % A.start] + (["-t", "%.3f" % A.dur] if A.dur else [])
    run("ffmpeg", "-v", "error", "-y", *cut, "-i", A.clip, "-an", "-vf", "fps=30000/1001", "-c:v", "libx264", "-crf", "10", "-preset", "fast", "-pix_fmt", "yuv420p", P + "/src/base.mp4")
    run("ffmpeg", "-v", "error", "-y", *cut, "-i", A.voice or A.clip, "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", P + "/assets/audio/voice.wav")
    clip = dur(P + "/src/base.mp4")
    if clip < 6:
        sys.exit("the clip is %.1f s; the starter needs at least 6 s" % clip)
    n = int(round((clip + A.tail) / FR))
    END = round(n * FR + 0.0014, 3)
    voice = min(dur(P + "/assets/audio/voice.wav"), END - 0.01)

    music = ""
    if not A.no_music and A.music and os.path.exists(A.music):
        run("ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", A.music, "-t", "%.3f" % END, "-af", "afade=t=out:st=%.3f:d=1.6" % (END - 1.6), "-ac", "2", "-ar", "48000", P + "/assets/audio/music.wav")
        music = '<audio id="mus" class="clip" src="assets/audio/music.wav" data-start="0" data-duration="%.3f" data-track-index="21" data-volume="0.3"></audio>' % END
    elif not A.no_music:
        print("music not found at %s: add assets/audio/music.wav and its <audio> tag yourself" % A.music)

    if A.words:
        raw = json.load(open(A.words)); raw = raw.get("words", raw) if isinstance(raw, dict) else raw
        g = lambda x, ks: next(x[k] for k in ks if k in x)
        W = []
        for x in raw:
            s, e = g(x, ("s", "start")) - A.start, g(x, ("e", "end")) - A.start
            if -0.05 <= s < clip:
                W.append({"w": str(g(x, ("w", "word", "text"))).strip(), "s": round(max(0, s), 3), "e": round(e, 3)})
        json.dump(W, open(P + "/words.json", "w"))
        open(P + "/words.txt", "w").write("\n".join("%6.2f  %6.2f  f%-4d %s" % (w["s"], w["e"], round(w["s"] / FR), w["w"]) for w in W) + "\n")
        print("words.txt: %d words (start, end, frame, word)" % len(W))

    cutframe = int(round(4.5 / FR))
    bo, to, _ = burn.opening("burn-20", "b0")
    bc, tc, T = burn.cut("burn-44", cutframe, "b1")
    bz, _, _ = burn.closing("burn-43", END, "b9")
    t = open(SKILL + "/engine/template.html", encoding="utf-8").read()
    for a, b in (("__KIT_CSS__", open(SKILL + "/engine/kit.css").read().rstrip()), ("__KIT_JS__", open(SKILL + "/engine/kit.js").read().rstrip()),
                 ("__END__", "%.3f" % END), ("__VOICE__", "%.3f" % voice), ("__MUSIC__", music), ("__BURN_OPEN__", bo), ("__BURN_CUT__", bc),
                 ("__BURN_CLOSE__", bz), ("__TAILS__", to + " " + tc), ("__CUTFRAME__", str(cutframe)), ("__S2DUR__", "%.3f" % (T - 2.0)),
                 ("__WHOOSH_CUT__", "%.3f" % (T - 0.38)), ("__RISER__", "%.3f" % (END - 0.885))):
        t = t.replace(a, b)
    open(P + "/index.html", "w", encoding="utf-8").write(t)
    name = os.path.basename(P)
    json.dump({"$schema": "https://hyperframes.heygen.com/schema/hyperframes.json", "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
               "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"}, "media": {"autoProxy": True},
               "authoringSkill": "hyperframes"}, open(P + "/hyperframes.json", "w"), indent=2)
    json.dump({"id": name, "name": name}, open(P + "/meta.json", "w"))
    json.dump({"name": name, "private": True, "type": "module"}, open(P + "/package.json", "w"), indent=2)
    json.dump({"mode": "subject", "limit_above_y": None, "keep_boxes": [], "crop": None, "accent": [255, 122, 46]}, open(P + "/bake.json", "w"), indent=1)
    print("project: %s\nclip %.2f s, film %.3f s (%d frames)\nnext: prep.py, bake.py --at 1, bake.py, then the scenes in index.html" % (P, clip, END, n))


if __name__ == "__main__":
    main()
