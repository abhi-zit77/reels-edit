#!/usr/bin/env bash
# strips.sh in.mp4 start dur fps cols width out.jpg   one contact sheet of a stretch of video, each frame stamped with its time.
# e.g. strips.sh out.mp4 0 8 7.5 10 240 strip.jpg
IN=$1; ST=$2; DU=$3; FPS=$4; COLS=$5; WD=$6; OUT=$7
N=$(python3 -c "import math;print(math.ceil($DU*$FPS))"); ROWS=$(( (N + COLS - 1) / COLS ))
ffmpeg -v error -y -ss $ST -t $DU -i "$IN" -vf "fps=$FPS,scale=$WD:-2,drawtext=${REELS_DRAWTEXT:-}text='%{pts\:hms}':x=4:y=4:fontsize=16:fontcolor=yellow:box=1:boxcolor=black@0.6,tile=${COLS}x${ROWS}:padding=2" -frames:v 1 -q:v 3 "$OUT"
