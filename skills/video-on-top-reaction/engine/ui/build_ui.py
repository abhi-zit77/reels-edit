#!/usr/bin/env python3
"""build_ui.py: the Claude Code desktop demo for the split's top half (1080x960), drawn in HTML -> index.html, then assets/ref/ui.mp4.
   build_ui.py [--text "Create a style guide, then edit this video."] [--file my-video.mp4] [--model "Opus 5.5"] [--head "What should we make?"] [--thumb second of the cut] [--t in=.22,over=.84,land=1.22,type=1.46,dur=.82,go=1.72,send=2.44] [--len 3.5]
Times are seconds from the start of the clip: the file comes in, is over the box, is let go, the prompt types (for dur), the cursor goes, send. Move land / type / send onto the spoken words. --head is the line above the box; --thumb picks the frame of the cut shown as the file."""
import os

if os.name == "nt":
    from reels_runtime import hyperframes_command as hf_argv
else:
    def hf_argv(package):
        return ["npx", "--yes", package]

import argparse, os, subprocess
H = os.path.dirname(os.path.abspath(__file__)); PR = os.path.dirname(os.path.dirname(H)); A = argparse.ArgumentParser(); A.add_argument("--text", default="Create a style guide, then edit this video."); A.add_argument("--model", default="Opus 5.5"); A.add_argument("--file", default="my-video.mp4"); A.add_argument("--head", default="What should we make?"); A.add_argument("--thumb", type=float, default=2.); A.add_argument("--t", default=""); A.add_argument("--len", type=float, default=3.5); A = A.parse_args()
TXT = A.text; D = A.len; T_ = dict(dict(zip("in over land type dur go send".split(), (.22, .84, 1.22, 1.46, .82, 1.72, 2.44))), **{k: float(v) for k, v in (q.split("=") for q in A.t.split(",") if q)})
if os.path.exists(PR + "/assets/v/cut_4k.mp4"): subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(A.thumb), "-i", PR + "/assets/v/cut_4k.mp4", "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", H + "/assets/thumb.jpg"], check=True)
elif not os.path.exists(H + "/assets/thumb.jpg"): subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=0x4a4a4a:s=640x360", "-frames:v", "1", H + "/assets/thumb.jpg"], check=True)      # no cut yet: a plain grey file
crab = "".join('<i style="left:%dpx;top:%dpx;width:%dpx;height:%dpx"></i>' % b for b in [(8, 0, 40, 28), (0, 9, 56, 10), (11, 28, 6, 9), (20, 28, 6, 9), (30, 28, 6, 9), (39, 28, 6, 9)])
sv = lambda w, p, sw=2: '<svg width="%d" height="%d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round">%s</svg>' % (w, w, sw, p)
chev = sv(26, '<path d="M6 9.5l6 6 6-6"/>', 1.8)
open(H + "/index.html", "w").write('''<!doctype html><html><head><meta charset="utf-8"><title>ui</title><script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>
@font-face{font-family:"IT";src:url(assets/InterTight-Variable.ttf);font-weight:100 900}
html,body{margin:0;background:#171717}#root{position:relative;width:1080px;height:960px;overflow:hidden;background:#171717;font-family:"IT";color:#ecebe6}
#head{position:absolute;left:90px;top:214px;white-space:nowrap;font-size:72px;line-height:1.1;font-weight:380;letter-spacing:-.035em;color:#f4f3ee}
#comp{position:absolute;left:84px;top:336px;width:912px;height:236px;border-radius:26px;background:#2f2f2f;box-shadow:inset 0 0 0 2px #434343}
#hot{position:absolute;inset:0;border-radius:26px;box-shadow:inset 0 0 0 4px #d97757;background:rgba(217,119,87,.11);opacity:0}
#ph,#tx{position:absolute;left:36px;font-weight:430;font-size:46px;line-height:1.24;letter-spacing:-.008em}
#ph{top:32px;color:#8f8e89}#tx{top:176px;width:850px;color:#f4f3ee}
#tx span{opacity:0}#car{position:absolute;width:3px;height:52px;background:#f4f3ee;opacity:0}
#chip{position:absolute;left:32px;top:30px;width:430px;height:122px;border-radius:18px;background:#3b3b3a;box-shadow:inset 0 0 0 1.5px #525250;opacity:0;transform-origin:20%% 50%%}
.th{position:absolute;border-radius:12px;overflow:hidden;background:#000}.th img{width:100%%;height:100%%;object-fit:cover;display:block;filter:brightness(1.35)}
.pl{position:absolute;left:50%%;top:50%%;width:42px;height:42px;margin:-21px;border-radius:50%%;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center}.pl:after{content:"";border-left:14px solid #fff;border-top:9px solid transparent;border-bottom:9px solid transparent;margin-left:4px}
#bar{position:absolute;left:0;right:0;bottom:24px;height:56px}
.ic{position:absolute;top:8px;color:#d9d8d3}
#send{position:absolute;right:26px;top:-2px;width:60px;height:60px;border-radius:16px;background:#c6613f;color:#fff;display:flex;align-items:center;justify-content:center;opacity:.45}
#wave{position:absolute;right:104px;top:8px}
#meta{position:absolute;left:112px;top:600px;width:856px;height:44px;font-size:34px;font-weight:440;letter-spacing:-.008em;color:#e4e3de}#meta div{position:absolute;top:0;display:flex;align-items:center;gap:12px;white-space:nowrap}#meta em{font-style:normal;color:#8f8e89}#meta svg{color:#b9b8b2}
#crab{position:absolute;left:870px;top:300px;width:56px;height:37px}#crab i{position:absolute;background:#d97757}#crab b{position:absolute;top:8px;width:4px;height:7px;background:#171717}
#drag{position:absolute;left:0;top:0;width:0;height:0}#ghost{position:absolute;left:-150px;top:-96px;width:300px;transform-origin:50%% 50%%}
#ghost .th{position:relative;width:300px;height:169px;border-radius:14px;box-shadow:0 22px 50px rgba(0,0,0,.6),0 0 0 2px rgba(255,255,255,.18)}#ghost p{margin:12px auto 0;width:max-content;padding:4px 14px 6px;border-radius:9px;background:#2f6fde;font-size:31px;font-weight:520;letter-spacing:-.01em;color:#fff}
#cur{position:absolute;left:0;top:0;width:64px}
</style></head><body><div id="root" data-composition-id="ui" data-start="0" data-duration="%(D)s" data-width="1080" data-height="960">
<div id="head">%(head)s</div><div id="crab">%(crab)s<b style="left:17px"></b><b style="left:35px"></b></div>
<div id="comp"><div id="ph">Describe a task or ask a question</div><div id="hot"></div>
<div id="chip"><div class="th" style="left:14px;top:14px;width:166px;height:94px"><img src="assets/thumb.jpg"><div class="pl"></div></div><div style="position:absolute;left:198px;top:25px;font-size:33px;font-weight:560;letter-spacing:-.012em">%(file)s</div><div style="position:absolute;left:198px;top:68px;font-size:27px;color:#a3a29c">Video</div></div>
<div id="tx">%(tx)s</div><div id="car"></div>
<div id="bar"><div class="ic" style="left:32px">%(plus)s</div><div class="ic" id="mic" style="right:108px">%(mic)s</div><div id="send">%(up)s</div></div></div>
<div id="meta"><div style="left:0">%(fold)sDesktop %(chev)s</div><div style="left:236px">%(lap)sLocal %(chev)s</div><div style="right:0">%(model)s <em>Extra</em> %(chev)s</div></div>
<div id="drag"><div id="ghost"><div class="th"><img src="assets/thumb.jpg"><div class="pl"></div></div><p>%(file)s</p></div></div>
<div id="cp"><svg id="cur" viewBox="0 0 32 40"><path d="M4 3v27l6.2-5.6 4.4 10.2 5.2-2.3-4.5-10h8.6z" fill="#000" stroke="#fff" stroke-width="2.6" stroke-linejoin="round"/></svg></div>
</div><script>
const tl=gsap.timeline({paused:true}),S={immediateRender:false};
// the cursor brings the file in along a slight arc: fast, then settling over the box
gsap.set("#cp",{x:1180,y:960});gsap.set("#drag",{x:1180,y:960});
for(const e of["#cp","#drag"]){tl.to(e,{x:%(DX)d,duration:.86,ease:"power3.out"},%(in)s);tl.to(e,{y:%(DY)d,duration:.86,ease:"power2.inOut"},%(in)s)}
tl.to("#hot",{opacity:1,duration:.12,ease:"none"},%(over)s);tl.to("#ph",{opacity:.25,duration:.12,ease:"none"},%(over)s);
// let go: the file shrinks into its place and the box makes room
const L=%(land)s;
tl.to("#ghost",{x:%(GX)d,y:%(GY)d,scale:.55,duration:.17,ease:"power3.in"},L);tl.to("#ghost",{opacity:0,duration:.05,ease:"none"},L+.13);tl.to("#ghost p",{opacity:0,duration:.08,ease:"none"},L);
tl.to("#comp",{height:368,duration:.22,ease:"power3.out"},L+.02);tl.to("#meta",{y:132,duration:.22,ease:"power3.out"},L+.02);
tl.to("#hot",{opacity:0,duration:.16,ease:"none"},L+.08);tl.to("#ph",{opacity:0,duration:.06,ease:"none"},L);
tl.fromTo("#chip",{opacity:0,scale:.94},{opacity:1,scale:1,duration:.16,ease:"power2.out",...S},L+.13);
// the prompt types out, a caret after the last letter
const T=%(type)s,N=document.querySelectorAll("#tx span"),gap=%(dur)s/N.length,car=document.querySelector("#car"),cx=document.querySelector("#tx");
let s=7;const rnd=()=>(s=(s*16807)%%2147483647)/2147483647;const at=[];let a=T;N.forEach((c,i)=>{at.push(a);a+=gap*(.55+.9*rnd())});const k=%(dur)s/(a-T);
document.fonts.load('430 46px "IT"').then(()=>{});
N.forEach((c,i)=>tl.set(c,{opacity:1},T+(at[i]-T)*k));
const P=Array.from(N).map(c=>[c.offsetLeft+c.offsetWidth,c.offsetTop]);tl.set(car,{opacity:1,left:36,top:178},L+.2);P.forEach((p,i)=>tl.set(car,{left:36+p[0]+2,top:178+p[1]},T+(at[i]-T)*k));
tl.to("#send",{opacity:1,duration:.1,ease:"none"},T);
// and send
tl.to("#cp",{x:934,duration:.66,ease:"power2.out"},%(go)s);tl.to("#cp",{y:634,duration:.66,ease:"power2.inOut"},%(go)s);const X=%(send)s;
tl.to("#cur",{scale:.86,transformOrigin:"10%% 8%%",duration:.07,ease:"power2.out"},X-.04);tl.to("#cur",{scale:1,duration:.14,ease:"power2.out"},X+.05);
tl.to("#send",{scale:.86,backgroundColor:"#e8835f",duration:.07,ease:"power2.out"},X);tl.to("#send",{scale:1,duration:.16,ease:"power2.out"},X+.08);
window.__timelines=window.__timelines||{};window.__timelines["ui"]=tl;
</script></body></html>''' % dict(D=D, crab=crab, chev=chev, tx="".join('<span>%s</span>' % c for c in TXT), plus=sv(44, '<path d="M12 5v14M5 12h14"/>', 1.7), mic=sv(42, '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0013 0M12 18v3"/>', 1.6), up=sv(38, '<path d="M12 19V5M6 11l6-6 6 6"/>', 2.2),
    fold=sv(36, '<path d="M3.5 6.5a2 2 0 012-2h3.6l2.2 2.4h7.2a2 2 0 012 2v8.6a2 2 0 01-2 2h-13a2 2 0 01-2-2z"/>', 1.7), lap=sv(36, '<rect x="5.5" y="5" width="13" height="9.5" rx="1.8"/><path d="M3.5 18.5h17l-2-4h-13z"/>', 1.7),
    DX=560, DY=470, GX=-270, GY=-44, file=A.file, model=A.model, head=A.head, **T_))
subprocess.run([*hf_argv("hyperframes@0.10.41"), "render", "-o", PR + "/assets/ref/ui.mp4", "-f", "30000/1001", "-q", "delivery"], cwd=H, check=True, stdout=open(H + "/render.log", "w"), stderr=subprocess.STDOUT); print("assets/ref/ui.mp4")
