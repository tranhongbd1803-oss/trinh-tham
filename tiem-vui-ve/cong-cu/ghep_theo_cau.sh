R=/home/user/trinh-tham/tiem-vui-ve; python3 cat.py
ffmpeg -nostdin -v error -y -f concat -safe 0 -i ds.txt -c copy nen.mp4; T=$(ffprobe -v error -show_entries format=duration -of csv=p=0 nen.mp4); C=$(cat cta.txt)
ffmpeg -nostdin -v error -y -f lavfi -i "color=c=0x8f0d22:s=1080x1920:r=30" -i nen.mp4 -i khung.png -i giong.wav -loop 1 -i $R/khung/nhan-cta.png \
 -filter_complex "[0:v][1:v]overlay=0:0:shortest=1[b];[b][2:v]overlay=0:0[c];[4:v]format=rgba,fade=t=in:st=$C:d=0.3:alpha=1[n];[c][n]overlay=0:0:enable='gte(t,$C)'[v];[3:a]adelay=250:all=1,pan=stereo|c0=c0|c1=c0,apad=whole_dur=$T,alimiter=limit=0.9[a]" \
 -map "[v]" -map "[a]" -t $T -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -c:a aac -ar 44100 -b:a 192k -movflags +faststart $1
ffprobe -v error -show_entries stream=codec_type,sample_rate,duration -of csv=p=0 $1 | tr '\n' ' '; echo
ffmpeg -nostdin -v error -y -i $1 -vf "fps=2,crop=1080:1240:0:0,scale=132:-1,eq=contrast=1.15,tile=15x4" -frames:v 1 kt.png
