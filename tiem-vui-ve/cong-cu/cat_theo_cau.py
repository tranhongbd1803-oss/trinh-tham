import re, subprocess, sys
st=[]; cur=None
for b in open('goc.srt',encoding='utf-8').read().strip().split('\n\n'):
    l=b.split('\n'); a,c=[sum(float(x)*m for x,m in zip(re.split('[:,]',t),(3600,60,1,.001)))/1.219+.25 for t in l[1].split(' --> ')]
    if cur is None: cur=a
    if re.search(r'[.!?]$', l[2]): st.append(cur); cur=None
V=float(subprocess.check_output("ffprobe -v error -show_entries format=duration -of csv=p=0 giong.wav",shell=True))+.25
st[0]=0; st.append(V+1.6)
canh=[l.split() for l in open('canh.txt') if l.strip()]
open('ds.txt','w').write('')
for i,(v,ss,y) in enumerate(canh):
    d=round(st[i+1]-st[i],3); f=f"seg{i+1:02d}.mp4"; print(i+1,v,ss,d)
    subprocess.run(f'ffmpeg -nostdin -v error -y -ss {ss} -t {d} -i ../src/{v}.mp4 -an -vf "scale=1080:1920:flags=lanczos,crop=1080:1230:0:{y},eq=saturation=1.06:contrast=1.03,unsharp=5:5:0.6,fps=30,setsar=1,format=yuv420p" -c:v libx264 -preset fast -crf 18 {f} 2>/dev/null',shell=True)
    open('ds.txt','a').write(f"file '{f}'\n")
open('cta.txt','w').write(str(round(st[-2],2)))
