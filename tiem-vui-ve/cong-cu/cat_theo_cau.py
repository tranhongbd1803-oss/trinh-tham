# canh.txt: "nguon ss Y" = cảnh theo câu thoại (lần lượt); "nguon ss Y dai" = cảnh im lặng nối phía sau
import re, subprocess
st=[]; cur=None
for b in open('goc.srt',encoding='utf-8').read().strip().split('\n\n'):
    l=b.split('\n'); a,c=[sum(float(x)*m for x,m in zip(re.split('[:,]',t),(3600,60,1,.001)))/1.219+.25 for t in l[1].split(' --> ')]
    if cur is None: cur=a
    if re.search(r'[.!?]$', l[2]): st.append(cur); cur=None
V=float(subprocess.check_output("ffprobe -v error -show_entries format=duration -of csv=p=0 giong.wav",shell=True))+.25
st[0]=0; st.append(V+0.35)
open('ds.txt','w').write(''); k=0; tong=0
for i,p in enumerate(l.split() for l in open('canh.txt') if l.strip()):
    v,ss,y=p[:3]
    if len(p)==4: d=float(p[3])
    else: d=round(st[k+1]-st[k],3); k+=1
    f=f"seg{i+1:02d}.mp4"; print(i+1,v,ss,d); tong+=d
    subprocess.run(f'ffmpeg -nostdin -v error -y -ss {ss} -t {d} -i ../src/{v}.mp4 -an -vf "scale=1080:1920:flags=lanczos,crop=1080:1230:0:{y},eq=saturation=1.06:contrast=1.03,unsharp=5:5:0.6,fps=30,setsar=1,format=yuv420p" -c:v libx264 -preset fast -crf 18 {f} 2>/dev/null',shell=True)
    open('ds.txt','a').write(f"file '{f}'\n")
open('cta.txt','w').write(str(round(tong-4,2))); print('het giong',round(V,2),'tong',round(tong,2))
