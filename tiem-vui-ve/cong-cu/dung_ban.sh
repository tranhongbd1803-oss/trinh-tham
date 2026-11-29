#!/bin/bash
# dung.sh <ten> <thu-muc-nguon> <nhac: file nguon> <tieu-de> <mo-ta> <co> <loi>   (danh sach canh doc tu stdin: v ss t y)
set -e
S=/tmp/claude-0/-home-user-trinh-tham/3c0154f2-e804-575a-ac86-08a01b99941d/scratchpad; R=/home/user/trinh-tham/tiem-vui-ve
ten=$1; src=$2; nhac=$3; td=$4; mt=$5; co=$6; loi=$7
W=$S/nb/$ten; mkdir -p $W; cd $W; cp $S/w/tts.py $S/w/nghe.py .
echo "$loi" > loi.txt
HF_HUB_OFFLINE=1 python3 tts.py >/dev/null 2>&1
ffmpeg -nostdin -v error -y -i goc.wav -af "asetrate=48000*1.06,aresample=48000,atempo=1.15,equalizer=f=250:t=o:w=1:g=-2.5,equalizer=f=3800:t=o:w=1.4:g=2,highshelf=f=7000:g=3,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3dB,loudnorm=I=-14:TP=-1.5" -ar 48000 giong.wav
V=$(ffprobe -v error -show_entries format=duration -of csv=p=0 giong.wav)
(cd $R && node khung.js --mau do-tet --co $co --tieu-de "$td" --mo-ta "$mt" --ra $W/khung.png >/dev/null)
rm -f seg*.mp4 ds.txt; n=0
while read v ss t y; do n=$((n+1)); f=seg$(printf %02d $n).mp4
ffmpeg -nostdin -v error -y -ss $ss -t $t -i $src/$v.mp4 -an -vf "scale=1080:1920:flags=lanczos,crop=1080:1230:0:$y,eq=saturation=1.1:contrast=1.04,unsharp=5:5:0.6,fps=30,setsar=1,format=yuv420p" -c:v libx264 -preset fast -crf 18 $f; echo "file '$f'" >> ds.txt; done
ffmpeg -nostdin -v error -y -f concat -safe 0 -i ds.txt -c copy nen.mp4
T=$(ffprobe -v error -show_entries format=duration -of csv=p=0 nen.mp4)
E=$(python3 -c "print(round($V+0.45,2))"); C=$(python3 -c "print($T-4)"); F=$(python3 -c "print($T-1.2)")
if [ "$nhac" = none ]; then ffmpeg -nostdin -v error -y -f lavfi -i anullsrc=r=48000:cl=stereo -t 1 nhac.wav; else ffmpeg -nostdin -v error -y -i $nhac -vn -af "loudnorm=I=-14:TP=-1.5,volume='if(lt(t,$E),0.2,if(lt(t,$E+0.8),0.2+0.8*(t-$E)/0.8,1))':eval=frame,afade=t=out:st=$F:d=1.2" -ar 48000 -ac 2 nhac.wav; fi
ffmpeg -nostdin -v error -y -f lavfi -i "color=c=0x8f0d22:s=1080x1920:r=30" -i nen.mp4 -i khung.png -i giong.wav -i nhac.wav -loop 1 -i $R/khung/nhan-cta.png \
 -filter_complex "[0:v][1:v]overlay=0:0:shortest=1[b];[b][2:v]overlay=0:0[c];[5:v]format=rgba,fade=t=in:st=$C:d=0.3:alpha=1[n];[c][n]overlay=0:0:enable='gte(t,$C)'[v];[3:a]adelay=250:all=1,pan=stereo|c0=c0|c1=c0,apad=whole_dur=$T[g];[4:a]apad=whole_dur=$T[m];[g][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9[a]" \
 -map "[v]" -map "[a]" -t $T -c:v libx264 -preset medium -crf 22 -pix_fmt yuv420p -c:a aac -ar 44100 -b:a 192k -movflags +faststart $S/drive/$ten.mp4
echo "== $ten T=$T giong=$V"; ffprobe -v error -show_entries stream=codec_type,sample_rate,duration -of csv=p=0 $S/drive/$ten.mp4 | tr '\n' ' '; echo
N=$(python3 -c "print(int($T*30/12))"); ffmpeg -nostdin -v error -y -i $S/drive/$ten.mp4 -vf "select='not(mod(n,$N))',crop=1080:1700:0:0,scale=180:-1,eq=contrast=1.2,tile=12x1" -frames:v 1 kt.png
python3 nghe.py $S/drive/$ten.mp4 2>&1 | grep -v -e Warn -e "=="
