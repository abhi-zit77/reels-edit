#!/usr/bin/env bash
# finish.sh : 240 fps render -> 180 degree shutter blend to 29.97 -> mux with the mix -> renders/final.mp4. The picture's own moves already carry real shutter blur (pic.py); this gives the type the same.
cd -- "$(dirname -- "$0")/.."; set -e
npx --yes hyperframes@0.10.41 render -o renders/master_240.mp4 -f 240000/1001 -q delivery > qa/_w/render240.log 2>&1
ffmpeg -v error -y -i renders/master_240.mp4 -i assets/audio/mix.wav -map 0:v -map 1:a -vf "tmix=frames=4:weights='1 1 1 1',select='eq(mod(n\,8)\,5)',setpts=N/(30000/1001)/TB" -r 30000/1001 -c:v libx264 -crf 14 -preset slow -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 256k -movflags +faststart renders/final.mp4
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames,duration -of csv renders/final.mp4; echo finished
