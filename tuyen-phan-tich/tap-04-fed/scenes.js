// Tập 4: Một cuộc họp ở Washington: vì sao chứng khoán Việt Nam rơi?
const {hl,hlr}=H, L=H.lower, I=H.it, C=H.center;
const sub=t=>`<div class="it" style="text-transform:none;font-size:50px;font-weight:500;margin-top:8px">${t}</div>`;
const road=items=>H.scrim("dim")+H.title("Hành trình của video này")+items.map(([m,t],i)=>
  `<div class="abs glass in" style="--at:var(--${m});left:${100+i*440}px;top:300px;width:400px;height:440px;padding:36px;text-align:center"><div class="cap amb" style="font-size:170px;line-height:1">${i+1}</div><div class="cap" style="font-size:40px;margin-top:26px;line-height:1.3">${t}</div></div>`).join("");
// tam giác "bộ ba bất khả thi": A trên, B trái, C phải
const TRI={A:[960,190],B:[560,640],C:[1360,640]};
const tri=(at,dim)=>`<svg viewBox="0 0 1920 1080"><path d="M${TRI.A} L${TRI.B} L${TRI.C} Z" pathLength="1" fill="#00000055" stroke="#f4efe4" stroke-width="6" stroke-linejoin="round" class="dr" style="--at:${at};--du:1.2s"/></svg>`;
const corner=(k,at,html,col="#f4efe4",extra="")=>{const [x,y]=TRI[k];const pos=k==="A"?`left:${x-300}px;top:${y-120}px;width:600px;text-align:center`:k==="B"?`left:${x-470}px;top:${y+20}px;width:520px;text-align:center`:`left:${x-50}px;top:${y+20}px;width:520px;text-align:center`;
  return `<div class="abs in cap sh" style="--at:${at};${pos};font-size:54px;color:${col};${extra}">${html}</div><svg viewBox="0 0 1920 1080"><circle class="in" style="--at:${at}" cx="${x}" cy="${y}" r="18" fill="${col}"/></svg>`};

S.s1=H.scrim("b")
  +I(".3s","a",`Ngày 25/11/2026 · nhà đầu tư nước ngoài bán ròng`,58)
  +H.big("a","c",{left:120,bottom:110,label:"Ngày 25/11/2026 · khối ngoại bán ròng",num:"gần 5.700 tỷ đồng",col:H.RED,fs:150,sub:""})
  +H.at("b","c","right:120px;bottom:330px;font-size:60px",hlr("cao nhất từng ghi nhận trong một phiên"))
  +H.big("d","999s",{left:120,bottom:110,label:"VN-Index · phiên 26/11/2026",num:"−3,42%",col:H.RED,fs:260})
  +H.src("Nguồn: Dân trí, Thời báo Tài chính, Tạp chí Kinh tế Tài chính",true);

S.s2=H.scrim("b")
  +I(".3s","a",`Tính từ đầu năm 2026, khối ngoại đã rút ròng…`,58)
  +H.big("a","c",{left:120,bottom:110,label:"Khối ngoại bán ròng từ đầu năm 2026",num:"khoảng 125.000 tỷ đồng",col:H.RED,fs:124})
  +H.at("b","c","left:120px;bottom:340px;font-size:60px",hlr("nhiều hơn cả năm 2025"))
  +L("c","999s",`Nhà máy vẫn chạy<br>${hl("xuất nhập khẩu vẫn kỷ lục")}`,92)
  +H.src("Nguồn: FiinTrade qua Người Quan Sát",true);

S.s3=H.scrim("tb")+H.map("us",H.AMB,"a","b",H.pin("us","dc","Washington"))
  +C(".3s","a",`Vậy tiền ${hl("đi đâu?")}`,150,400)
  +L("a","b",`Cách Hà Nội<br>${hl("13.000 km")}`,120)
  +L("b","c",`Một phòng họp ở<br>${hl("Washington")}`,110)
  +H.big("c","999s",{left:120,bottom:110,label:"Xác suất Fed tăng lãi suất 0,25 điểm % trong tháng 12 · CME FedWatch ngày 25/11",num:"97,6%",col:H.AMB,fs:260,lfs:38})
  +H.src("Nguồn: CME FedWatch qua báo chí trong nước · Ảnh vệ tinh: NASA Blue Marble",true);

S.s4=road([["a","Cái giá<br>của tiền"],["b","Hai lần thế giới<br>chao đảo"],["c","Tam giác<br>không lối thoát"],["d","Tài khoản<br>của bạn"]]);

S.c1=H.chap("Chương 1","Cái giá của tiền");
S.c2=H.chap("Chương 2","Hai lần thế giới chao đảo");
S.c3=H.chap("Chương 3","Tam giác không lối thoát");
S.c4=H.chap("Chương 4","Vậy thì sao với bạn?");

S.s5=H.scrim("b")
  +L(".3s","a",`Bạn là một quỹ đầu tư<br>cầm ${hl("1 tỷ đô la")}`,92)
  +C("a","b",`Hai lựa chọn`,130,420)
  +L("b","c",`<span class="amb">1</span> · Cho chính phủ Mỹ vay<br>${hl("gần như không rủi ro")}`,84)
  +L("c","999s",`<span class="amb">2</span> · Mang tiền sang Việt Nam<br>${hlr("lãi cao hơn, rủi ro cao hơn")}`,80);

S.s6=H.scrim("b")+H.map("us",H.AMB,"d","999s")
  +I(".3s","a",`Lãi suất Mỹ thấp: lựa chọn thứ hai rất hấp dẫn`,60)
  +H.big("b","c",{left:120,bottom:110,label:"Trái phiếu chính phủ Mỹ kỳ hạn 10 năm đang trả",num:"gần 4,9%/năm",col:H.AMB,fs:190})
  +I("a","b",`Nhưng hiện giờ, trái phiếu chính phủ Mỹ 10 năm đang trả…`,58)
  +L("c","d",`Được trả ngần ấy để ngồi yên<br>${hlr("việc gì phải mạo hiểm?")}`,80)
  +L("d","999s",`Tiền quay đầu<br>${hl("về Mỹ")}`,120)
  +H.src("Nguồn: lợi suất 4,89% theo báo chí trong nước, cuối tháng 11/2026",true);

S.s7=H.scrim("b")
  +I(".3s","a",`Người ta gọi lãi suất của Mỹ là…`,60)
  +L("a","b",`${hl("Cái giá của tiền")}<br>trên toàn thế giới`,104)
  +L("b","c",`Cổ phiếu công nghệ Mỹ<br>hay cổ phiếu Việt Nam`,84)
  +L("c","999s",`đều bị<br>${hlr("định giá lại")}`,120);

S.s8=H.scrim("tb")+H.map("us",H.AMB,"a","c")+H.map("mx",H.RED,"c","999s")
  +L(".3s","a",`Chuyện này đã xảy ra<br>${hl("nhiều lần")}`,96)
  +I("a","b",`Đầu thập niên 1980 · Chủ tịch Fed Paul Volcker dập lạm phát`,54)
  +H.big("b","c",{left:120,bottom:110,label:"Đầu thập niên 1980 · Chủ tịch Fed Paul Volcker đẩy lãi suất lên",num:"gần 20%",col:H.AMB,fs:260})
  +H.at("c","999s","right:110px;top:330px;font-size:84px;text-align:right;line-height:1.3",`Ở phía nam<br>${hlr("thảm họa bắt đầu")}`)
  +H.src("Ảnh vệ tinh: NASA Blue Marble");

S.s9=H.scrim("linear-gradient(270deg,#000b,#0004 45%,#0000 60%)")+H.map("mx",H.RED)
  +H.at(".3s","a","right:110px;top:160px;font-size:60px;text-align:right;line-height:1.35;width:640px",`Mỹ Latinh đã vay<br>rất nhiều ${hl("bằng đô la")}`)
  +H.at("a","b","right:110px;top:160px;font-size:68px;text-align:right;line-height:1.35;width:640px",`Lãi suất tăng<br>${hlr("khoản nợ phình ra")}`)
  +H.at("b","c","right:110px;top:160px;font-size:64px;text-align:right;line-height:1.35;width:680px",`Tháng 8 · 1982<br>${hlr("Mexico không trả được nợ")}`)
  +H.at("c","d","right:110px;top:160px;font-size:68px;text-align:right;line-height:1.35;width:640px",`Khủng hoảng lan<br>khắp khu vực`)
  +H.at("d","999s","right:110px;top:160px;font-size:100px;text-align:right;line-height:1.3;width:700px",`Thập kỷ<br>${hlr("mất mát")}`)
  +H.src("Nguồn: Frankel (New York Fed); Kalemli-Özcan &amp; Ünsal · Ảnh vệ tinh: NASA Blue Marble");

S.s10=H.scrim("b")
  +L(".3s","a",`Lần thứ hai<br>${hl("gần hơn")}`,104)
  +L("a","b",`Tháng 5 · 2013${sub("Mỹ chưa tăng lãi suất, chỉ nói sẽ bớt bơm tiền")}`,110)
  +L("b","c",`Dòng vốn ${hlr("tháo chạy")} khỏi<br>thị trường mới nổi`,84)
  +L("c","999s",`Lãi suất ở các nước đó<br>${hlr("vọt lên mạnh hơn ở Mỹ")}`,80)
  +H.src("Nguồn: IMF (2014)",true);

S.s11=H.scrim("b")
  +I(".3s","a",`Hai câu chuyện cách nhau 30 năm, cùng một bài học`,60)
  +C("a","999s",`Mỹ thắt tiền<br>${hlr("nước chịu đau nhất")}<br>thường không phải nước Mỹ`,92,300);

S.s12=H.scrim("b")
  +I(".3s","a",`Sao các nước không đơn giản là mặc kệ nước Mỹ?`,60)
  +L("a","b",`Kinh tế học có<br>một quy tắc`,96)
  +C("b","999s",hl("Bộ ba bất khả thi"),140,420);

S.s13=H.scrim("dim")+tri(".3s")
  +corner("A","var(--a)","Tỷ giá ổn định")+corner("B","var(--b)","Vốn tự do<br>ra vào")+corner("C","var(--c)","Tự quyết<br>lãi suất")
  +H.at("d","999s","left:0;right:0;bottom:70px;text-align:center;font-size:92px",`Chỉ được ${hlr("chọn hai")}`);

S.s14=H.scrim("dim")+tri("0s")
  +corner("A","0s","Tỷ giá ổn định",H.AMB)+corner("B","0s","Vốn tự do<br>ra vào",H.AMB)
  +corner("C","0s","Tự quyết<br>lãi suất","#f4efe4","animation:pop .45s 0s both,dimc .6s var(--a) forwards")
  +H.at(".3s","b","left:0;right:0;top:330px;text-align:center;font-size:64px",`Việt Nam`)
  +H.at("b","c","left:0;right:0;bottom:70px;text-align:center;font-size:66px",`Mỹ tăng lãi suất · Ngân hàng Nhà nước ${hl("phải chọn")}`)
  +H.at("c","d","left:0;right:0;bottom:70px;text-align:center;font-size:80px",`để ${hlr("đồng tiền mất giá")}`)
  +H.at("d","999s","left:0;right:0;bottom:70px;text-align:center;font-size:72px",`hoặc để ${hlr("lãi suất trong nước nhích lên")}`)
  +`<style>@keyframes dimc{to{color:#FF4B3A;opacity:.55}}</style>`;

S.s15=H.scrim("b")
  +L(".3s","a",`Lãi suất nhích lên<br>${hl("chạm vào tất cả")}`,96)
  +L("a","b",`Người vay mua nhà<br>${hlr("trả nhiều hơn")}`,96)
  +L("b","c",`Doanh nghiệp vay vốn<br>${hlr("tốn hơn")}`,96)
  +L("c","d",`Gửi tiết kiệm<br>${hl("hấp dẫn hơn cổ phiếu")}`,92)
  +L("d","999s",`Washington · ba bước<br>${hl("về đến ví của bạn")}`,92);

S.s16=H.scrim("l")
  +H.at(".3s","999s","left:110px;top:130px;font-size:76px",`Giới hạn của video này`)
  +H.tags(110,310,[["a","Cuộc họp chưa diễn ra. Thị trường tin là sẽ tăng,<br>nhưng thị trường từng sai"],["b","Khối ngoại bán còn vì lý do riêng<br>của từng quỹ, từng cổ phiếu"],["c","Việt Nam 2026 khác Mexico 1982 ở rất nhiều điểm"]],42);

S.s17=H.scrim("b")
  +L(".3s","a",`Một ${hl("cách nhìn")}<br>mang về`,104)
  +I("a","b",`Thị trường đỏ lửa. Trước khi hỏi<br>“doanh nghiệp này có tốt không”…`,58)
  +L("b","c",`Hãy hỏi: cái giá của tiền<br>${hl("đang lên hay xuống?")}`,88)
  +L("c","999s",`Cổ phiếu tốt vẫn có thể giảm<br>${hlr("vì tiền ở nơi khác được trả cao hơn")}`,68);

S.s18=H.scrim("full")
  +C(".3s","a",`Video này<br>${hl("không khuyên mua hay bán")}`,96,360)
  +C("a","999s",`Lần thị trường giảm mạnh gần nhất<br>${hl("bạn đã làm gì?")}`,72,310)
  +H.at("b","999s","left:0;right:0;top:680px;text-align:center;font-size:80px",hl("Kể mình nghe ở bình luận nhé"),"cap");

S.end=H.end(`Cơn sốt AI có giống<br><span class="amb">bong bóng dot-com không?</span>`);
