#!/bin/bash
# snap.sh <name> <t,t,...> [cols] [width] : exact stills of the finished frame -> qa/_w/<name>.jpg
set -e
[[ "$1" =~ ^[a-zA-Z0-9_-]+$ ]] || { echo "Use a simple still set name." >&2; exit 1; }
cd "$(dirname "$0")/.."; mkdir -p qa/_w; npx --yes hyperframes@0.10.41 snapshot --at "$2" --no-end --keep --out "qa/_w/$1" > qa/_w/snap.log 2>&1 || { tail -5 qa/_w/snap.log >&2; exit 1; }
PY="${REELS_PY:-$HOME/.cache/reels-edit/venv/bin/python}"; [ -x "$PY" ] || PY=python3
"$PY" - "$1" "${3:-8}" "${4:-300}" <<'P'
import sys,glob,re,cv2,numpy as np
n,c,w=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);F=sorted((float(re.search(r"at-([\d.]+)s",f)[1]),f) for f in glob.glob(f"qa/_w/{n}/at-*"));I=[]
for t,f in F:
    a=cv2.imread(f);a=cv2.resize(a,(w,w*16//9),interpolation=cv2.INTER_AREA);cv2.putText(a,"%.2f"%t,(6,20),0,.5,(0,0,0),4);cv2.putText(a,"%.2f"%t,(6,20),0,.5,(80,240,255),1);I.append(a)
while len(I)%c:I.append(I[0]*0)
cv2.imwrite(f"qa/_w/{n}.jpg",np.vstack([np.hstack(I[i:i+c]) for i in range(0,len(I),c)]),[1,92]);print(len(F))
P
