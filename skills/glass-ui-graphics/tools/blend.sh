#!/usr/bin/env bash
# Real motion blur: the film is rendered at 239.76 fps (8 sub-frames per frame), the middle 4 are averaged
# (a 180 degree shutter) and one frame in 8 is kept -> 29.97 fps. Footage frames stay sharp (all 4 samples sit
# inside one source frame); stop-motion scenes stay crisp (their pose only changes every 3 frames). Light grain on top.
#   blend.sh <in_240.mp4> <out.mp4> [gain_dB]
IN=$1; OUT=$2; G=${3:-0}
ffmpeg -v error -y -i "$IN" -filter_complex \
 "[0:v]tmix=frames=4:weights='1 1 1 1',select='eq(mod(n\,8)\,5)',setpts=N/(30000/1001)/TB,noise=alls=3:allf=t+u,format=yuv420p[v];[0:a]volume=${G}dB,alimiter=limit=0.89:level=false[a]" \
 -map "[v]" -map "[a]" -r 30000/1001 -c:v libx264 -crf 17 -preset slow -profile:v high -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
 -c:a aac -b:a 256k -ar 48000 -movflags +faststart "$OUT"
