// Bộ khối dựng hình dùng chung. Mỗi tập chỉ cần viết scenes.js: gán S.<mã cảnh> = chuỗi HTML ghép từ các hàm H.* dưới đây.
// Mốc thời gian a, b, c... của từng cảnh lấy từ giọng đọc (build/timeline.js) và dùng trong CSS dạng var(--a).
(function(){
  const R={latin:"U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
    vietnamese:"U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB"};
  let css="";
  for(const sub in R)for(const w of[500,700,800,900])for(const s of["normal","italic"])
    css+=`@font-face{font-family:"BVP";font-weight:${w};font-style:${s};src:url(../may-dung/fonts/be-vietnam-pro-${sub}-${w}-${s}.woff2) format("woff2");unicode-range:${R[sub]}}`;
  const st=document.createElement("style");st.textContent=css;document.head.appendChild(st);
})();

const S={}, HOOKS={};
const V=m=>/^[a-z]$/.test(m)?`var(--${m})`:m;          // "a" -> var(--a); còn lại giữ nguyên (".4s", "999s", "calc(...)")
const H={
  AMB:"#FFB52E", RED:"#FF4B3A", INK:"#f4efe4",
  scrim(k="b"){const g={b:"linear-gradient(0deg,#000d,#0002 60%)",l:"linear-gradient(90deg,#000d 0%,#0009 45%,#0003)",full:"#000a",dim:"#0007",
      ll:"linear-gradient(90deg,#000b,#0004 45%,#0000 60%)",tb:"linear-gradient(0deg,#000c,#0003 55%,#0006)"}[k]||k;
    return `<div class="scrim" style="background:${g}"></div>`},
  lower(at,ot,html,fs=88){return `<div class="abs io cap sh" style="--at:${V(at)};--ot:${V(ot)};left:120px;bottom:120px;font-size:${fs}px;line-height:1.35">${html}</div>`},
  it(at,ot,html,fs=62){return `<div class="abs io it sh" style="--at:${V(at)};--ot:${V(ot)};left:120px;bottom:140px;font-size:${fs}px;line-height:1.35">${html}</div>`},
  center(at,ot,html,fs=100,top=400){return `<div class="abs io cap sh" style="--at:${V(at)};--ot:${V(ot)};left:60px;right:60px;top:${top}px;text-align:center;font-size:${fs}px;line-height:1.4">${html}</div>`},
  at(at,ot,style,html,cls="cap sh"){return `<div class="abs io ${cls}" style="--at:${V(at)};--ot:${V(ot)};${style}">${html}</div>`},
  title(t,small=""){return `<div class="title cap sh">${t}${small?`<small>${small}</small>`:""}</div>`},
  src(t,right=false){return `<div class="src"${right?' style="left:auto;right:60px"':""}>${t}</div>`},
  hl:t=>`<span class="hl">${t}</span>`, hlr:t=>`<span class="hlr">${t}</span>`,
  chap(k,t){return `<div class="wrap chap">${H.scrim("full")}<div class="k cap" style="position:relative">${k}</div><div class="t cap sh" style="position:relative">${t}</div><div class="ln" style="position:relative"></div></div>`},
  end(next,credit="Cảnh quay: Mixkit · Ảnh vệ tinh: NASA Blue Marble · Giọng đọc: máy (VieNeu)"){return `<div class="wrap chap"><div class="scrim" style="background:#000b"></div><div class="k cap" style="position:relative">Tập sau</div><div class="t cap sh" style="position:relative;font-size:80px;line-height:1.3">${next}</div><div class="ln" style="position:relative"></div><div class="src" style="left:0;right:0;text-align:center">${credit}</div></div>`},
  map(k,col,at="0s",ot="999s",extra=""){const m=MAPS[k];return `<svg viewBox="0 0 1920 1080" class="fdo" style="--at:${V(at)};--ot:${V(ot)}"><path d="${m.near}" fill="none" stroke="#ffffff40" stroke-width="1.5"/><path d="${m.target}" fill="${col}30" stroke="${col}" stroke-width="4" stroke-linejoin="round" style="filter:drop-shadow(0 0 10px ${col})"/>${k==="vn"?H.islands(col):""}${extra}</svg>`},
  islands(col){const p=MAPS.vn.pt;return `<g fill="none" stroke="${col}" stroke-width="3" stroke-dasharray="6 6"><circle cx="${p.hoangSa[0]}" cy="${p.hoangSa[1]}" r="30"/><circle cx="${p.truongSa[0]}" cy="${p.truongSa[1]}" r="44"/></g><g font-family="BVP" font-size="24" font-style="italic" fill="${col}" text-anchor="middle"><text x="${p.hoangSa[0]}" y="${p.hoangSa[1]-42}">Hoàng Sa</text><text x="${p.truongSa[0]}" y="${p.truongSa[1]+76}">Trường Sa</text></g>`},
  pin(k,name,label){const p=MAPS[k].pt[name];return `<g><circle cx="${p[0]}" cy="${p[1]}" r="9" fill="#fff"/><text x="${p[0]+22}" y="${p[1]+9}" font-family="BVP" font-weight="700" font-size="28" fill="#fff">${label}</text></g>`},
  tags(left,top,items,fs=38){return `<div class="abs" style="left:${left}px;top:${top}px;display:flex;flex-direction:column;gap:22px;align-items:flex-start">${items.map(([at,html,ot])=>`<div class="tag glass io" style="--at:${V(at)};--ot:${V(ot||"999s")};font-size:${fs}px;line-height:1.3">${html}</div>`).join("")}</div>`},
  // số lớn kèm nhãn: {left|right, top|bottom, label, num, sub, col, fs}
  big(at,ot,o){const pos=["left","right","top","bottom"].filter(k=>o[k]!==undefined).map(k=>`${k}:${o[k]}px`).join(";");
    return `<div class="abs io sh" style="--at:${V(at)};--ot:${V(ot)};${pos}">${o.label?`<div class="it" style="font-size:${o.lfs||42}px">${o.label}</div>`:""}<div class="cap" style="font-size:${o.fs||150}px;line-height:1.08;white-space:nowrap;color:${o.col||H.INK}">${o.num}</div>${o.sub?`<div class="cap" style="font-size:${o.sfs||50}px;margin-top:6px">${o.sub}</div>`:""}</div>`},
  count(to,mark,dur=1,dec=0){return `<span data-count="${to}" data-mark="${mark}" data-dur="${dur}" data-dec="${dec}">0</span>`},
  paper(at,o,style="right:120px;top:120px;width:900px;height:640px;transform:rotate(1.6deg)"){return `<div class="abs in paper" style="--at:${V(at)};${style};padding:60px 64px;text-align:center">
    <div style="font-size:26px;font-weight:700;letter-spacing:5px;border-bottom:3px solid #2a2520;padding-bottom:14px;position:relative;z-index:2">${o.head}</div>
    <div style="font-size:${o.fs||66}px;font-weight:800;margin-top:60px;line-height:1.2;position:relative;z-index:2">${o.title}${o.hl?`<br><span style="background:#FFB52E;padding:0 12px">${o.hl}</span>`:""}</div>
    <div style="font-size:38px;font-weight:500;margin-top:50px;position:relative;z-index:2">${o.by||""}</div></div>`},
  split(at,l,r,eq=false){return `<div class="abs fd" style="--at:${V(at)};left:958px;top:0;width:4px;height:1080px;background:#f4efe4"></div>
    <div class="abs in cap" style="--at:${V(at)};left:110px;top:90px;font-size:44px"><span class="hl" style="background:#f4efe4">${l}</span></div>
    <div class="abs in cap" style="--at:${V(at)};right:110px;top:90px;font-size:44px"><span class="hl">${r}</span></div>${eq?`<div class="abs in cap" style="--at:calc(${V(at)} + .5s);left:860px;top:440px;width:200px;height:200px;border-radius:50%;background:var(--amb);color:#17120a;font-size:150px;display:flex;align-items:center;justify-content:center;box-shadow:0 20px 70px #000c">${eq}</div>`:""}`},
  // biểu đồ đường: {box:[l,t,r,b], x:[min,max], y:[min,max], yt:[...], xt:[[x,nhãn]...], series:[{pts,col,at,du,w}]} -> {svg,X,Y}
  line(c){const [l,t,r,b]=c.box||[230,215,1700,905];const X=x=>l+(x-c.x[0])/(c.x[1]-c.x[0])*(r-l),Y=y=>b-(y-c.y[0])/(c.y[1]-c.y[0])*(b-t);
    const d=a=>a.map((p,i)=>(i?"L":"M")+X(p[0]).toFixed(1)+" "+Y(p[1]).toFixed(1)).join(" ");
    const fmt=c.fmt||(v=>v.toLocaleString("de-DE"));
    let svg=`<svg viewBox="0 0 1920 1080">`+(c.yt||[]).map(v=>`<line x1="${l}" x2="${r}" y1="${Y(v)}" y2="${Y(v)}" stroke="#ffffff22" stroke-width="2"/><text x="${l-24}" y="${Y(v)+9}" text-anchor="end" font-size="26" fill="#d8d1c4" font-family="BVP" font-weight="500">${fmt(v)}</text>`).join("")
      +(c.xt||[]).map(([x,lab])=>`<text x="${X(x)}" y="${b+50}" text-anchor="middle" font-size="26" fill="#d8d1c4" font-family="BVP" font-weight="500">${lab}</text>`).join("")
      +c.series.map(s=>`<path d="${d(s.pts)}" pathLength="1" fill="none" stroke="${s.col}" stroke-width="${s.w||7}" stroke-linejoin="round" stroke-linecap="round" class="dr" style="--at:${V(s.at)};--du:${s.du||"1.2s"};filter:drop-shadow(0 0 12px ${s.col}cc)"/>`).join("")
      +(c.dots||[]).map(o=>`<g class="in" style="--at:${V(o.at)}"><circle cx="${X(o.x)}" cy="${Y(o.y)}" r="16" fill="none" stroke="${o.col}" stroke-width="5"/><circle cx="${X(o.x)}" cy="${Y(o.y)}" r="6" fill="${o.col}"/></g>`).join("")+(c.extra?c.extra(X,Y):"")+`</svg>`;
    return {svg,X,Y}},
  // biểu đồ cột: items [{x,h,col,at,top,lab}] với h tính bằng px, đáy ở y=base
  bars(items,base=860,w=190){return `<div class="abs" style="left:150px;top:${base}px;width:1620px;height:3px;background:#ffffff66"></div>`+items.map(o=>`<div class="abs" style="left:${o.x}px;top:${base-o.h}px;width:${w}px;height:${o.h}px;background:${o.col};border-radius:8px 8px 0 0;transform-origin:bottom;animation:growy .6s ${V(o.at)} both"></div>
    <div class="abs in cap sh" style="--at:${V(o.at)};left:${o.x-80}px;top:${base-o.h-84}px;width:${w+160}px;text-align:center;white-space:nowrap;font-size:${o.fs||56}px;color:${o.col}">${o.top}</div>
    <div class="abs fd it sh" style="--at:${V(o.at)};left:${o.x-80}px;top:${base+20}px;width:${w+160}px;text-align:center;font-size:30px;line-height:1.25">${o.lab}</div>`).join("")},
  // ảnh chụp trang nguồn (tạo bằng chup_nguon.cjs) kèm gạch chân hoặc khoanh tròn đúng câu trích.
  // o: {mark:"u" gạch chân | "o" khoanh, markAt: mốc vẽ dấu, left, top, k: tỉ lệ, rot: độ nghiêng}
  snap(id,at,ot,o={}){const m=(window.SNAPS||{})[id];if(!m)return `<div class="abs" style="left:100px;top:100px;color:red;font-size:40px">THIẾU ẢNH NGUỒN ${id}</div>`;
    const k=o.k||1.3,left=o.left??460,top=o.top??70,rot=o.rot??-1.2,ma=V(o.markAt||at);
    const marks=m.rects.map(r=>{const y=r.y+r.h+4;
      return (o.mark||"u")==="o"
        ? `<path d="M${r.x-16} ${r.y+r.h/2} C${r.x-16} ${r.y-22} ${r.x+r.w+22} ${r.y-18} ${r.x+r.w+18} ${r.y+r.h/2} C${r.x+r.w+16} ${r.y+r.h+22} ${r.x-20} ${r.y+r.h+20} ${r.x-10} ${r.y+4}" pathLength="1" fill="none" stroke="#FF2D20" stroke-width="5" stroke-linecap="round" class="dr" style="--at:calc(${ma} + .15s);--du:.55s"/>`
        : `<rect x="${r.x-4}" y="${r.y-2}" width="${r.w+8}" height="${r.h+4}" fill="#FFE04A" opacity=".45" style="mix-blend-mode:multiply;transform-box:fill-box;transform-origin:left;animation:growx .45s calc(${ma} + .1s) both"/><path d="M${r.x-4} ${y} Q${r.x+r.w/2} ${y+5} ${r.x+r.w+6} ${y-1}" pathLength="1" fill="none" stroke="#FF2D20" stroke-width="5" stroke-linecap="round" class="dr" style="--at:calc(${ma} + .15s);--du:.45s"/>`}).join("");
    return `<div class="abs" style="left:${left}px;top:${top}px;width:${m.w}px;transform:rotate(${rot}deg) scale(${k});transform-origin:top left"><div class="io" style="--at:${V(at)};--ot:${V(ot)};background:#fff;box-shadow:0 30px 90px #000d;border-radius:10px;overflow:hidden">
      <div style="background:#14110d;color:#f4efe4;padding:10px 18px;font-size:20px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"><span style="color:#FFB52E">${m.host}</span> &nbsp;·&nbsp; <span style="font-weight:500">${m.head}</span></div>
      <div style="position:relative;height:${m.h}px"><img src="nguon/${id}.jpg" style="width:${m.w}px;height:${m.h}px;display:block"><svg viewBox="0 0 ${m.w} ${m.h}" style="position:absolute;inset:0;width:${m.w}px;height:${m.h}px">${marks}</svg></div></div></div>`},
  // lời kêu gọi cuối video: nút theo dõi/đăng ký + giới thiệu tập sau (hiện ở mốc a)
  cta(next){return H.scrim("full")
    +`<div class="abs in" style="--at:.3s;left:0;right:0;top:150px;text-align:center"><div class="cap sh" style="font-size:84px">Thấy có ích?</div>
      <div style="display:inline-flex;gap:28px;margin-top:44px"><div class="cap" style="background:#FF2D20;color:#fff;font-size:60px;padding:20px 54px;border-radius:999px;box-shadow:0 16px 50px #000a">+ Theo dõi</div><div class="cap" style="background:#f4efe4;color:#17120a;font-size:60px;padding:20px 54px;border-radius:999px;box-shadow:0 16px 50px #000a">Đăng ký kênh</div></div>
      <div class="it sh" style="font-size:46px;margin-top:34px">để không bỏ lỡ tập tiếp theo</div></div>`
    +`<div class="abs in" style="--at:var(--a);left:0;right:0;bottom:110px;text-align:center"><div class="cap amb" style="font-size:40px">Tập sau</div><div class="cap sh" style="font-size:66px;line-height:1.3;margin-top:8px">${next}</div></div>`
    +H.src("Cảnh quay: Mixkit · Ảnh vệ tinh: NASA Blue Marble · Giọng đọc: máy (VieNeu)")},
  // đường nhiễu giả lập giá: nối các mốc, thêm dao động nhỏ cố định
  jitter(P,amp,seed=7){const rnd=()=>{seed=(seed*16807)%2147483647;return seed/2147483647-.5};const o=[];
    for(let i=0;i<P.length-1;i++){const[a,b]=[P[i],P[i+1]];const n=Math.max(2,Math.round((b[0]-a[0])*(P.dens||5)));
      for(let k=0;k<n;k++){const f=k/n;o.push([a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f+(k?rnd()*amp:0)])}}
    o.push(P[P.length-1]);return o},
};

function boot(){
  const stage=document.getElementById("stage"),bg=document.getElementById("bg"),els={};
  for(const sc of TL.scenes){
    const d=document.createElement("div");d.className="sc";d.id=sc.id;d.innerHTML=S[sc.id]?`<div class="wrap">${S[sc.id]}</div>`:"";
    if(/^<div class="wrap chap"/.test(S[sc.id]||""))d.innerHTML=S[sc.id];
    for(const k in sc.marks)d.style.setProperty("--"+k,sc.marks[k]+"s");
    stage.appendChild(d);els[sc.id]=d;
    if(!S[sc.id])console.log("THIẾU CẢNH",sc.id);
  }
  window.seek=async function(t,frame){
    if(frame!==undefined){bg.src="build/bg/f"+String(frame).padStart(6,"0")+".jpg";try{await bg.decode()}catch(e){}}
    for(const sc of TL.scenes){
      const el=els[sc.id],on=t>=sc.start&&t<sc.end;
      el.style.display=on?"block":"none";
      if(!on)continue;
      const local=t-sc.start;
      el.getAnimations({subtree:true}).forEach(a=>{a.pause();a.currentTime=local*1000});
      el.querySelectorAll("[data-count]").forEach(n=>{const m=sc.marks[n.dataset.mark]||0,f=Math.min(1,Math.max(0,(local-m)/(+n.dataset.dur)));
        const v=(+n.dataset.count)*(1-Math.pow(1-f,3)),dec=+n.dataset.dec;n.textContent=dec?v.toFixed(dec).replace(".",","):Math.round(v).toLocaleString("de-DE")});
      if(HOOKS[sc.id])HOOKS[sc.id](local,sc,el);
    }
  };
  window.ready=document.fonts.ready.then(()=>Promise.all([500,700,800,900].flatMap(w=>["normal","italic"].map(s=>document.fonts.load(`${s} ${w} 40px BVP`,"Việt ạ")))));
}
