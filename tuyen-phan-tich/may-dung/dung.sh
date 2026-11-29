#!/bin/bash
# Dựng trọn một tập:  bash may-dung/dung.sh <thư mục tập> <thư mục clip> [tên file ra]
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; TAP="$(cd "$1" && pwd)"; CLIPS="$2"; OUT="${3:-video}"
python3 "$HERE/build_audio.py" "$TAP" 2>&1 | grep -v -i warning | tail -3
python3 "$HERE/build_bg.py" "$TAP" "$CLIPS" | tail -1
cd "$TAP" && node "$HERE/render.cjs" all 4 | tail -1
mkdir -p out
ffmpeg -v error -y -framerate 30 -i build/frames/f%06d.jpg -i build/voice_raw.wav -vf "noise=alls=4:allf=t" \
  -af "highpass=f=70,loudnorm=I=-15:TP=-1.5:LRA=9" -c:v libx264 -preset medium -crf 23 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart "out/$OUT.mp4"
ls -la "out/$OUT.mp4"
