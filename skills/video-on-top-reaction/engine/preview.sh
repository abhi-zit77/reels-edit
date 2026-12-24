#!/usr/bin/env bash
# preview.sh : 30 fps render -> renders/preview_1080.mp4 -> qa/preview.mp4 (540x960)
cd -- "$(dirname -- "$0")/.."; npx --yes hyperframes@0.10.41 render -o renders/preview_1080.mp4 -f 30000/1001 -q standard > qa/_w/render.log 2>&1 || { tail -8 qa/_w/render.log >&2; exit 1; }
ffmpeg -v error -y -i renders/preview_1080.mp4 -vf scale=540:960:flags=lanczos -c:v libx264 -crf 20 -preset slow -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart qa/preview.mp4
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames,duration -of csv qa/preview.mp4
