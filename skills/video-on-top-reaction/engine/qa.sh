#!/usr/bin/env bash
# qa.sh : every check on renders/final.mp4, side by side -> qa/ and qa/_w/qa.txt
cd -- "$(dirname -- "$0")/.."; PY="${REELS_PY:-$HOME/.cache/reels-edit/venv/bin/python}"; [[ -x "$PY" ]] || PY=python3; TR="${REELS_SKILLS_DIR:-$HOME/.claude/skills}/reels-shared/tools/transcribe.py"; T=$(mktemp -d); export HF_HUB_OFFLINE=1
"$PY" build/scan.py final.mp4 | grep "??\|frames" > "$T"/1 & "$PY" build/strips.py final.mp4 | tail -1 > "$T"/2 & "$PY" build/lock.py final.mp4 > "$T"/3 & "$PY" build/capcheck.py > "$T"/4 &
(ffmpeg -hide_banner -nostats -i renders/final.mp4 -map 0:a -af ebur128=peak=true:framelog=quiet -f null - 2>&1 | grep -E "I:|Peak:"; ffmpeg -hide_banner -i renders/final.mp4 -vf scale=270:-1,blackdetect=d=0.05:pix_th=0.05,freezedetect=n=0.0005:d=0.25 -an -f null - 2>&1 | grep -E "black_start|freeze_") > "$T"/5 &
for c in 0 1; do (ffmpeg -v error -y -i renders/final.mp4 -af "pan=mono|c0=c$c,adelay=700,apad=pad_dur=1,aresample=16000" "$T"/c$c.wav; "$PY" "$TR" "$T"/c$c.wav -o "$T"/c$c.json > /dev/null 2>&1) & done
ffmpeg -v error -y -i renders/final.mp4 -vf scale=540:960:flags=lanczos -c:v libx264 -crf 21 -preset slow -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart qa/preview.mp4 &
wait; cat "$T"/[1-5] > qa/_w/qa.txt
"$PY" - "$T" >> qa/_w/qa.txt <<'P'
import json,re,difflib,sys,subprocess; sys.path.insert(0,'build'); from plan import *; import cv2,numpy as np
n=lambda s:re.sub(r"[^a-z0-9']","",s.lower()); A=[n(q) for q in (HOOK or {}).get('said','').split()]+[n(x['w']) for x in WORDS if not x.get('gone')]
for f in ('c0','c1'):
    W=json.load(open(sys.argv[1]+'/'+f+'.json'));B=[n(x['w']) for x in W];print('channel',f,len(B),'words, differs:',[(A[a:b],B[c:d]) for o,a,b,c,d in difflib.SequenceMatcher(None,A,B,autojunk=False).get_opcodes() if o!='equal'],'last word ends',round(W[-1]['e']-.7,2))
c=cv2.VideoCapture('renders/final.mp4');a=c.read()[1].astype(float);c.set(1,NF-1);b=c.read()[1].astype(float);print('last vs first frame: mean %.1f / %.1f, difference %.2f of 255'%(b.mean(),a.mean(),np.abs(a-b).mean()))
if MONT:
 E_=[m[0] for m in MONT[1:]]+[MEND]
 c.set(1,MONT[0][0]);L=[cv2.resize(c.read()[1],(108,192),interpolation=cv2.INTER_AREA).mean()/255 for _ in range(MEND-MONT[0][0])];q=[(m[0],float(np.mean(L[m[0]-MONT[0][0]:e-MONT[0][0]]))) for m,e in zip(MONT,E_)];w=[MONT[0][0]]+[y[0] for x,y in zip(q[:-1],q[1:]) if abs(x[1]-y[1])>.2]+[MEND];print('montage big swings',w,'most in one second',max(sum(1 for y in w if x<=y<x+30) for x in w))
z=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i','renders/final.mp4','-ac','1','-ar','48000','-f','f32le','-'],capture_output=True).stdout,np.float32);j=np.r_[z[-4800:],z[:4800]];d=np.abs(np.diff(j));print('audio %.3f s, picture %.3f s | step at the join %.4f, largest step within 0.1 s either side %.4f'%(len(z)/48000,END,d[4799],np.delete(d,4799).max()))
P
echo qa done
