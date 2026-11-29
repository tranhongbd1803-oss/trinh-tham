// Tập 2: Vì sao lương tăng mà vẫn thấy nghèo đi?
const {hl,hlr}=H, L=H.lower, I=H.it, C=H.center;

S.s1=H.scrim("b")
  +H.snap("luong",".3s","b",{mark:"u",markAt:"a",left:470,top:50})
  +L("a","b",`Lương tối thiểu vùng 1<br>từ 5,31 lên ${hl("5,7 triệu đồng")}`,84)
  +H.snap("nso","b","999s",{mark:"o",markAt:"c",left:470,top:50,rot:1})
  +H.big("c","999s",{left:120,bottom:90,label:"Thu nhập bình quân người lao động · quý III/2026",num:"9,2 triệu/tháng",col:H.AMB,fs:140})
  +H.at("d","999s","left:120px;bottom:330px;font-size:60px",hl("+9,9% so với cùng kỳ"))
  +H.src("Nguồn: Nghị định 399/2026/NĐ-CP qua VietnamPlus; Cục Thống kê",true);

S.s2=H.scrim("b")
  +L(".3s","a",`Trên giấy:<br>${hl("giàu lên rất nhanh")}`,96)
  +I("a","c",`“Năm nay có thấy dư dả hơn năm ngoái không?”`,64)
  +L("c","999s",`Một cái ${hlr("lắc đầu")}`,120);

S.s3=H.scrim("b")
  +L(".3s","a",`Lương tăng đều<br>mỗi năm`,96)
  +L("a","b",`Cảm giác nghèo đi<br>${hlr("cũng tăng đều mỗi năm")}`,88)
  +I("b","c",`Lười hơn bố mẹ? Tiêu hoang hơn bố mẹ?`,64)
  +C("c","999s",`Hay ${hl("luật chơi")} đã đổi?`,120,420);

S.s4=H.scrim("dim")+H.title("Hành trình của video này")
  +[["a","Tờ phiếu lương<br>của bạn"],["b","Hai loại giá"],["c","Tối Chủ nhật<br>năm 1971"],["d","Bộ não<br>đếm tiền sai"]].map(([m,t],i)=>
    `<div class="abs glass in" style="--at:var(--${m});left:${100+i*440}px;top:300px;width:400px;height:440px;padding:36px;text-align:center"><div class="cap amb" style="font-size:170px;line-height:1">${i+1}</div><div class="cap" style="font-size:40px;margin-top:26px;line-height:1.3">${t}</div></div>`).join("");

S.c1=H.chap("Chương 1","Tờ phiếu lương biết nói dối");
S.c2=H.chap("Chương 2","Hai loại giá");
S.c3=H.chap("Chương 3","Tối Chủ nhật năm 1971");
S.c4=H.chap("Chương 4","Bộ não đếm tiền sai");
S.c5=H.chap("Chương 5","Vậy thì sao với bạn?");

S.s5=H.scrim("l")
  +H.big("a","999s",{left:110,top:130,label:"Thu nhập người lao động · quý III/2026",num:"+9,9%",col:H.AMB,fs:190})
  +H.big("c","999s",{left:110,top:470,label:"Giá tiêu dùng (CPI) · bình quân 10 tháng 2026",num:"+4,57%",fs:190})
  +H.snap("cpi","b","d",{mark:"u",markAt:"c",left:900,top:230,rot:1.2})
  +H.at("d","999s","left:110px;bottom:90px;font-size:84px",`Vẫn dư ra ${hl("hơn 5%")}`)
  +H.src("Nguồn: Cục Thống kê qua Thời báo Tài chính Việt Nam",true);

S.s6=H.scrim("b")
  +L(".3s","a",`Và thống kê<br>${hl("không sai")}`,100)
  +I("a","b",`Phở, xăng, tiền điện:<br>lương năm nay mua được nhiều hơn năm ngoái`,58)
  +L("b","c",`Thứ khiến bạn<br>thấy mình nghèo`,92)
  +L("c","999s",`${hlr("không nằm trong")}<br>giỏ hàng đó`,100);

S.s7=H.scrim("b")
  +C(".3s","a",`Có ${hl("hai loại giá")}`,130,420)
  +L("a","b",`Loại 1 · giá của thứ bạn ${hl("tiêu")}<div class="it" style="text-transform:none;font-size:54px;font-weight:500">cơm · xăng · điện · quần áo</div>`,84)
  +L("b","999s",`Loại 2 · giá của thứ bạn<br>${hl("muốn sở hữu")}`,88)
  +H.at("c","999s","right:120px;bottom:130px;font-size:56px;text-transform:none",`nhà · đất · cổ phần`,"it sh");

S.s8=H.scrim("full")+H.title("Giá căn hộ mới ở Hà Nội","triệu đồng mỗi m² · CBRE · số năm 2019 quy đổi từ khoảng 1.340 USD/m²")
  +H.bars([{x:330,h:186,col:H.INK,at:"a",top:"31",lab:"năm 2019",fs:90},{x:620,h:516,col:H.AMB,at:"c",top:"86",lab:"quý III/2026",fs:110}])
  +H.snap("cbre","b","d",{mark:"u",markAt:"c",left:900,top:200,rot:1.2})
  +H.at("d","999s","right:130px;top:330px;font-size:120px;text-align:right;line-height:1.25",`${hlr("gần ×3")}<div class="it" style="text-transform:none;font-size:52px;font-weight:500;margin-top:14px">chỉ sau 7 năm</div>`)
  +H.src("Nguồn: CBRE Việt Nam qua Dân trí");

S.s9=H.scrim("full")
  +`<div class="fdo" style="--at:0s;--ot:var(--d)">`+H.title("Thu nhập bình quân người lao động","triệu đồng mỗi tháng · Cục Thống kê · số năm 2019 là xấp xỉ")
  +H.bars([{x:420,h:260,col:H.INK,at:"a",top:"≈ 6,5".replace("≈","khoảng"),lab:"năm 2019",fs:64},{x:900,h:368,col:H.AMB,at:"b",top:"9,2",lab:"quý III/2026",fs:100}])
  +H.at("c","999s","right:130px;top:360px;font-size:84px;text-align:right;line-height:1.3",`chưa đến<br>${hl("gấp rưỡi")}`)+`</div>`
  +H.split("d","Lương","Giá nhà")
  +H.at("d","999s","left:110px;bottom:120px;font-size:100px",`đi ${hl("thang bộ")}`)
  +H.at("e","999s","right:110px;bottom:120px;font-size:100px",`đi ${hlr("thang máy")}`);

S.s10=H.scrim("l")+H.title("Làm thử một phép tính","phép tính minh họa của kênh, từ số liệu CBRE và Cục Thống kê")
  +H.big("a","999s",{left:130,top:230,label:"Căn hộ 65 m² × 86 triệu đồng/m²",num:"5,6 tỷ đồng",col:H.AMB,fs:150})
  +H.at("b","999s","left:130px;top:520px;font-size:42px;text-transform:none",`Thu nhập 9,2 triệu/tháng · không tiêu một đồng nào`,"it sh")
  +H.at("c","999s","left:130px;top:590px;font-size:230px;color:#FF4B3A;line-height:1",`50 năm`)
  +H.at("d","999s","left:130px;bottom:70px;font-size:60px",`Dài hơn ${hlr("cả một đời đi làm")}`);

S.s11=H.scrim("b")
  +I(".3s","a",`Hai câu nghe mâu thuẫn mà cùng đúng`,64)
  +L("a","b",`Lương tăng nhanh hơn<br>${hl("giá bát phở")}`,92)
  +L("b","c",`Và bạn ngày càng<br>${hlr("xa căn nhà")}`,96)
  +C("c","999s",`Vì sao hai loại giá chạy<br>${hl("hai tốc độ")} khác nhau?`,92,360);

S.s12=H.scrim("tb")+H.map("us",H.AMB,"b","999s",H.pin("us","dc","Washington"))
  +C("a","b",`15 · 8 · 1971<div class="it" style="text-transform:none;font-size:56px;font-weight:500;margin-top:10px">Tổng thống Nixon lên truyền hình</div>`,170,330)
  +L("b","999s",`Nước Mỹ ngừng đổi<br>${hl("đô la ra vàng")}`,104)
  +H.src("Ảnh vệ tinh: NASA Blue Marble",true);

S.s13=H.scrim("b")
  +H.big("a","b",{left:120,bottom:120,label:"Trước đêm đó · đô la bị buộc vào vàng",num:"35 USD = 1 ounce",col:H.AMB,fs:130})
  +L("b","c",`Sau đêm đó<br>${hlr("sợi dây bị cắt")}`,104)
  +L("c","999s",`Lượng tiền chỉ còn phụ thuộc vào<br>${hl("ngân hàng trung ương")}<br>và hệ thống ngân hàng`,66);

S.s14=H.scrim("b")
  +L(".3s","a",`Tiền mới<br>${hlr("không rơi đều")}`,104)
  +`<div class="fdo" style="--at:0s;--ot:var(--c)">`+H.paper("a",{head:"KINH TẾ HỌC · THẾ KỶ 18",title:"Richard Cantillon",hl:"Hiệu ứng Cantillon",by:"viết khoảng năm 1730"})+`</div>`
  +L("c","d",`Tiền mới đi vào qua<br>${hl("một cái cửa")}`,100)
  +L("d","999s",`Gần cửa: nhận trước, giá chưa tăng<br>${hlr("Xa cửa: nhận sau, giá đã đắt")}`,62);

S.s15=H.scrim("b")
  +L(".3s","a",`Cái cửa đó tên là<br>${hl("tín dụng")}`,104)
  +I("a","b",`Tiền mới đi ra dưới dạng các khoản vay`,64)
  +L("b","c",`Vay được nhiều nhất<br>${hl("người đã có tài sản")}`,88)
  +L("c","d",`Mua thêm tài sản<br>${hl("giá tài sản lên")}`,92)
  +L("d","999s",`Người làm công ăn lương<br>${hlr("đứng cuối hàng")}`,88);

(function(){
  const ch=H.line({box:[200,300,1000,760],x:[1979,2024],y:[90,190],xt:[[1979,"1979"],[2000,"2000"],[2024,"2024"]],
    series:[{pts:[[1979,100],[1990,118],[2000,140],[2010,163],[2024,180.9]],col:H.AMB,at:"a",du:"1.4s"},{pts:[[1979,100],[1990,102],[2000,109],[2010,116],[2024,129.4]],col:H.INK,at:"c",du:"1.2s"}]});
  S.s16=H.scrim("linear-gradient(90deg,#000b,#0005 55%,#0002)")+H.map("us",H.AMB)
    +`<div class="abs glass" style="left:100px;top:150px;width:980px;height:740px"></div>`
    +`<div class="abs cap sh" style="left:140px;top:180px;font-size:38px">Nước Mỹ · 1979–2024<div class="it mut" style="text-transform:none;font-size:25px;margin-top:4px">năm 1979 = 100 · đường vẽ minh họa nối điểm đầu và điểm cuối</div></div>`
    +ch.svg
    +H.at("b","999s",`left:${ch.X(2024)-430}px;top:${ch.Y(180.9)-70}px;font-size:44px;color:#FFB52E`,`Năng suất +80,9%`)
    +H.at("d","999s",`left:${ch.X(2024)-470}px;top:${ch.Y(129.4)+44}px;font-size:44px`,`Lương theo giờ +29,4%`)
    +H.snap("epi","a","e",{mark:"u",markAt:"b",left:900,top:250,rot:1.2})
    +H.at("e","999s","left:1160px;top:330px;font-size:58px;line-height:1.4",`Phần chênh<br>chảy về<br>${hl("người nắm tài sản")}`)
    +H.src("Nguồn: Economic Policy Institute (qua NBC) · Ảnh vệ tinh: NASA Blue Marble");
})();

S.s17=H.scrim("full")+H.map("vn",H.AMB,"0s","a")
  +H.at(".3s","a","left:90px;top:400px;font-size:110px",`Còn ở<br>${hl("Việt Nam?")}`)
  +`<div class="fdo" style="--at:var(--a)">`+H.title("Tiền và lương","tăng trưởng mỗi năm")
  +H.bars([{x:230,h:456,col:H.AMB,at:"b",top:"+19%",lab:"Tín dụng năm 2025",fs:90},{x:790,h:360,col:"#FF8A2B",at:"c",top:"khoảng 15%",lab:"Mục tiêu tín dụng 2026",fs:64},{x:1250,h:238,col:H.INK,at:"d",top:"+9,9%",lab:"Thu nhập người lao động<br>quý III/2026",fs:80}],820)
  +`</div>`
  +H.snap("tindung","a","c",{mark:"u",markAt:"b",left:900,top:170,rot:1.2})
  +H.at("e","999s","right:100px;top:150px;font-size:60px;text-align:right",`Tiền chạy ${hlr("nhanh hơn lương rất xa")}`)
  +H.src("Nguồn: Ngân hàng Nhà nước qua Thanh Niên; Cục Thống kê");

S.s18=H.scrim("b")
  +I(".3s","a",`Sao chúng ta không nhận ra sớm hơn?`,64)
  +H.paper("a",{head:"IRVING FISHER · 1928",title:"The Money Illusion",by:"Nhà kinh tế học người Mỹ"},"right:110px;top:110px;width:860px;height:560px;transform:rotate(1.6deg)")
  +L("b","c",hl("Ảo giác tiền tệ"),120)
  +L("c","999s",`Nhìn con số trên tờ tiền<br>${hlr("không nhìn thứ nó mua được")}`,70);

S.s19=H.scrim("tb")+H.split("a","An","Bình")
  +C(".3s","a",`Một câu đố · năm 1997`,100,440)
  +H.big("b","999s",{left:130,top:470,label:"Tăng lương",num:"+2%",sub:"lạm phát 0%",fs:230,sfs:60,lfs:48})
  +H.big("c","999s",{left:1090,top:470,label:"Tăng lương",num:"+5%",sub:"lạm phát 4%",fs:230,sfs:60,lfs:48,col:H.AMB})
  +H.src("Nguồn: Shafir, Diamond &amp; Tversky (1997), Quarterly Journal of Economics · tên nhân vật đã Việt hóa");

S.s20=H.scrim("tb")+H.split("0s","An","Bình")
  +H.big("a","999s",{left:130,top:330,label:"Ai khá hơn về kinh tế?",num:"71% chọn An",sub:hl("đúng"),fs:110,lfs:48,col:H.INK})
  +H.at("b","999s","left:1090px;top:330px;font-size:48px;text-transform:none",`Ai vui hơn?`,"it sh")
  +H.at("c","999s","left:1090px;top:400px;font-size:96px;line-height:1.2;color:#FFB52E",`phần đông<br>chọn Bình`)
  +H.at("d","999s","left:0;right:0;bottom:90px;text-align:center;font-size:58px",`Biết con số thật · ${hlr("cảm xúc chạy theo con số to")}`)
  +H.src("Nguồn: Shafir, Diamond &amp; Tversky (1997)");

S.s21=H.scrim("b")
  +L(".3s","a",`Vui trong ngày<br>${hl("tăng lương")}`,100)
  +L("a","b",`Hoang mang khi<br>${hlr("nhìn giá nhà")}`,100)
  +L("b","c",`Tờ phiếu lương<br>${hl("không nói dối")}`,100)
  +L("c","999s",`Nó chỉ trả lời<br>${hl("một câu hỏi khác")}`,100);

S.s22=H.scrim("b")
  +H.at(".3s","b","left:110px;top:130px;font-size:76px",`Giới hạn của video này`)
  +H.tags(110,300,[["a","1971 không phải nguyên nhân duy nhất","b"],["calc(var(--a) + 2s)","Giá nhà còn do nguồn cung, quy hoạch, đô thị hóa","b"]],40)
  +H.snap("cbre6","b","d",{mark:"o",markAt:"c",left:880,top:70,rot:1.2})
  +H.big("c","d",{left:120,bottom:110,label:"Giá căn hộ mới ở Hà Nội · quý III/2026",num:"−6%",sub:"so với cùng kỳ năm trước · CBRE",col:H.RED,fs:260,sfs:44})
  +C("d","999s",`Không có gì ${hl("tăng mãi")}`,130,420);

S.s23=H.scrim("b")
  +L(".3s","a",`Một điều<br>${hl("mang về")}`,104)
  +L("a","b",`Đừng so với<br>${hlr("lương năm ngoái")}`,100)
  +L("b","c",`Hãy so với giá thứ bạn<br>${hl("muốn sở hữu")}`,92)
  +L("c","999s",`Lương +10% · thứ đó +20%<br>${hlr("= bạn vừa bị giảm lương")}`,80);

S.s24=H.scrim("b")
  +I(".3s","a",`Bố mẹ không giỏi tiết kiệm hơn chúng ta`,64)
  +L("a","b",`Họ bắt đầu khi<br>${hl("vạch đích còn gần")}`,96)
  +I("b","c",`Hiểu điều đó không làm bạn giàu lên ngay`,64)
  +L("c","999s",`Nhưng bạn thôi<br>${hl("tự trách mình")}`,104);

S.s25=H.scrim("full")
  +C(".3s","a",`Video này<br>${hl("không khuyên mua hay bán")}`,96,360)
  +C("a","999s",`Lần gần nhất bạn thấy mình<br>${hl("khá lên")} là khi nào?`,88,300)
  +H.at("b","999s","left:0;right:0;top:680px;text-align:center;font-size:80px",hl("Kể mình nghe ở bình luận nhé"),"cap");

const NEXT=`Mỹ lại đánh thuế cả thế giới<br><span class="amb">ai là người trả tiền?</span>`;
S.cta=H.cta(NEXT);
S.end=H.cta(NEXT).replace(/--at:[^;]+;/g,"--at:0s;").replace(/class="abs in"/g,'class="abs"');
