"""hear.py a-b [a-b ...]: what the recogniser hears in each source slice (audio.wav), each on its own"""
import sys, json, subprocess, os, tempfile
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("REELS_SKILLS_DIR") or "~/.claude/skills"), "youtube-full-edit/scripts"))
from paths import FFMPEG as FF, tool_command
W = os.environ.get("YT_WORK") or sys.exit("set YT_WORK to the video's work folder"); STT = tool_command("stt2")
tmp=tempfile.mkdtemp()
def hear(a,b,src=f"{W}/audio.wav"):
    wp,jp=f"{tmp}/s.wav",f"{tmp}/s.jsonl"
    subprocess.run([FF,"-v","error","-y","-ss",f"{a:.3f}","-to",f"{b:.3f}","-i",src,"-ac","1","-ar","16000","-af","afade=t=in:d=0.006,adelay=300,apad=pad_dur=0.6",wp])
    if os.path.exists(jp): os.remove(jp)
    subprocess.run([*STT,wp,jp],capture_output=True)
    return " ".join(json.loads(l)["w"].strip() for l in open(jp)) if os.path.exists(jp) else "?"
if __name__=="__main__":
    for x in sys.argv[1:]:
        a,b=map(float,x.split("-")); print(f"{a:8.2f}-{b:8.2f}  {hear(a,b)}")
