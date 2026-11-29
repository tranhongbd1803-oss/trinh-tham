// Tập 3: Mỹ lại đánh thuế cả thế giới: ai là người trả tiền?
const {hl,hlr}=H, L=H.lower, I=H.it, C=H.center;
const sub=t=>`<div class="it" style="text-transform:none;font-size:50px;font-weight:500;margin-top:8px">${t}</div>`;
const road=items=>H.scrim("dim")+H.title("Hành trình của video này")+items.map(([m,t],i)=>
  `<div class="abs glass in" style="--at:var(--${m});left:${100+i*440}px;top:300px;width:400px;height:440px;padding:36px;text-align:center"><div class="cap amb" style="font-size:170px;line-height:1">${i+1}</div><div class="cap" style="font-size:40px;margin-top:26px;line-height:1.3">${t}</div></div>`).join("");

S.s1=H.scrim("b")+H.map("vn",H.AMB,"c","999s")
  +L(".3s","a",`25 · 11 · 2026${sub("Văn phòng Đại diện Thương mại Mỹ công bố một đề xuất")}`,110)
  +L("a","c",`Thuế quan mới với<br>${hl("14 đối tác lớn")}`,100)
  +H.at("b","c","right:120px;bottom:140px;font-size:50px;text-transform:none",`Trung Quốc · châu Âu · Nhật Bản · Hàn Quốc…`,"it sh")
  +H.at("c","999s","left:90px;top:380px;font-size:130px",`Và có<br>${hl("Việt Nam")}`)
  +H.src("Nguồn: VnExpress, Công an Nhân dân · Ảnh vệ tinh: NASA Blue Marble",true);

S.s2=H.scrim("l")
  +H.big("a","c",{left:120,top:170,label:"Mức trần đề xuất cho hàng Việt Nam",num:"35%",col:H.RED,fs:300})
  +H.at("b","c","left:120px;top:640px;font-size:64px",`có thể về ${hl("20%")} nếu đạt thỏa thuận`)
  +H.big("d","999s",{left:120,bottom:110,label:"VN-Index · phiên 26/11/2026",num:"−3,42%",col:H.RED,fs:230})
  +H.src("Nguồn: VnExpress, Bộ Công Thương, Tạp chí Kinh tế Tài chính · các báo đưa mức trần khác nhau",true);

S.s3=H.scrim("b")
  +I(".3s","a",`Một câu hỏi ít ai hỏi cho đến nơi đến chốn`,64)
  +L("a","b",`Chiếc áo may ở Việt Nam<br>${hl("bán ở Mỹ")}`,96)
  +C("b","c",`Ai là người ${hlr("móc ví?")}`,140,410)
  +L("c","999s",`Công nhân Việt Nam? Doanh nghiệp Mỹ?<br>${hl("Người mua chiếc áo?")}`,72);

S.s4=road([["a","Tờ hóa đơn<br>ở cảng biển"],["b","Đo từng đô la<br>tiền thuế"],["c","Nước Mỹ<br>năm 1930"],["d","Một xưởng may<br>ở Việt Nam"]]);

S.c1=H.chap("Chương 1","Tờ hóa đơn ở cảng");
S.c2=H.chap("Chương 2","Đo từng đô la");
S.c3=H.chap("Chương 3","Nước Mỹ năm 1930");
S.c4=H.chap("Chương 4","Việt Nam đứng ở đâu?");
S.c5=H.chap("Chương 5","Vậy thì sao với bạn?");

S.s5=H.scrim("b")
  +L(".3s","a",`Điều đầu tiên<br>cần biết`,96)
  +L("a","b",`Thuế quan ${hlr("không do")}<br>nước xuất khẩu nộp`,92)
  +I("b","c",`Công ten nơ cập cảng Mỹ. Người ký séc nộp thuế là…`,60)
  +L("c","999s",`${hl("Doanh nghiệp nhập khẩu")}<br>của Mỹ`,104);

S.s6=H.scrim("l")+H.title("Ba cách của nhà nhập khẩu")
  +H.tags(120,230,[["a",`<span class="amb">1</span>&nbsp; Ép nhà cung cấp nước ngoài giảm giá`,"d"],["b",`<span class="amb">2</span>&nbsp; Tự chịu, chấp nhận lãi mỏng đi`,"d"],["c",`<span class="amb">3</span>&nbsp; Tăng giá bán, đẩy sang người mua`,"d"]],48)
  +L("d","999s",`Ai trả thuế =<br>${hlr("ai yếu thế nhất")}`,110);

S.s7=H.scrim("full")+H.title("Bao nhiêu tiền thuế đi vào giá hàng nhập khẩu tại Mỹ","càng gần 100%, nhà xuất khẩu nước ngoài càng ít phải giảm giá")
  +H.bars([{x:480,h:400,col:H.INK,at:"b",top:"80%",lab:"Đợt thuế 2018–2019",fs:110},{x:1150,h:470,col:H.AMB,at:"d",top:"94%",lab:"Đợt thuế 2025",fs:130}])
  +H.src("Nguồn: NBER Digest, tháng 4/2026");

S.s8=H.scrim("b")
  +L(".3s","a",`Từ cảng đến kệ hàng<br>là ${hl("quãng đường khác")}`,88)
  +I("a","b",`Một nghiên cứu về đợt thuế năm 2025 ước tính…`,60)
  +H.big("b","c",{left:120,bottom:110,label:"Phần tăng thuế đi tới giá bán lẻ ở Mỹ · năm 2025",num:"khoảng 26%",col:H.AMB,fs:210})
  +L("c","999s",`Phần còn lại: ${hlr("lợi nhuận bị bào mòn")}<br>của nhà nhập khẩu, phân phối, cửa hàng`,62)
  +H.src("Nguồn: Amiti, Heise &amp; Weinstein (NBER, 2026)",true);

S.s9=H.scrim("b")
  +L(".3s","a",`Giới nghiên cứu<br>${hlr("chưa thống nhất")}`,100)
  +I("a","b",`Một phân tích khác: nhà xuất khẩu nước ngoài đã gánh…`,60)
  +H.big("b","c",{left:120,bottom:110,label:"Một phân tích khác (CEPR): nhà xuất khẩu nước ngoài gánh",num:"gần một nửa",sub:"cú sốc thuế năm 2025",col:H.AMB,fs:190})
  +L("c","d",`Câu trả lời đổi theo<br>${hl("từng ngành, từng món hàng")}`,84)
  +L("d","999s",`Tùy xem ai<br>${hlr("dễ bị thay thế hơn")}`,110)
  +H.src("Nguồn: CEPR VoxEU",true);

S.s10=H.scrim("tb")+H.map("us",H.AMB,"a","999s",H.pin("us","dc","Washington"))
  +C(".3s","a",`Không phải ${hl("lần đầu")}`,130,420)
  +L("a","b",`17 · 6 · 1930${sub("Tổng thống Hoover ký đạo luật Smoot–Hawley")}`,120)
  +H.big("b","999s",{left:120,bottom:110,label:"Đạo luật Smoot–Hawley · tăng thuế lên",num:"hơn 20.000 mặt hàng",col:H.AMB,fs:120})
  +H.src("Ảnh vệ tinh: NASA Blue Marble",true);

S.s11=H.scrim("b")
  +I(".3s","a",`Trước đó một tháng…`,64)
  +H.big("a","b",{left:120,bottom:110,label:"Cùng ký thư xin tổng thống phủ quyết · tháng 5/1930",num:"1.028 nhà kinh tế",col:H.AMB,fs:140})
  +L("b","c",`Ông ${hlr("vẫn ký")}`,150)
  +L("c","999s",`Các nước khác<br>${hlr("đáp trả bằng thuế")}`,104);

S.s12=H.scrim("full")+H.title("Thương mại toàn cầu 1929–1934")
  +H.big("b","999s",{left:130,top:230,label:"giảm khoảng",num:"−66%",col:H.RED,fs:280,lfs:50})
  +H.big("c","999s",{left:1060,top:520,label:"Xuất khẩu Mỹ sang các nước trả đũa",num:"−31%",fs:190})
  +H.src("Nguồn: Encyclopaedia Britannica và các tổng hợp lịch sử kinh tế");

S.s13=H.scrim("b")
  +L(".3s","a",`Nói cho<br>${hl("công bằng")}`,104)
  +I("a","b",`Thương mại sụp vì Đại suy thoái, hay vì thuế quan?<br>Các nhà sử học kinh tế vẫn tranh luận.`,56)
  +L("b","c",`Nhưng điều này<br>ít ai cãi`,96)
  +L("c","999s",`Thuế quan<br>${hlr("mời gọi trả đũa")}`,110);

S.s14=H.scrim("ll")+H.map("vn",H.AMB)
  +H.at(".3s","999s","left:90px;top:150px;font-size:44px",`Giờ quay về Việt Nam`)
  +H.big("b","999s",{left:90,top:270,label:"Xuất khẩu sang Mỹ · 10 tháng 2026",num:"159 tỷ USD",col:H.AMB,fs:104,lfs:38})
  +H.at("c","999s","left:90px;top:560px;font-size:50px;line-height:1.45;width:580px",`Thị trường lớn nhất<br>${hl("khoảng 1/3")}<br>tổng xuất khẩu`)
  +H.src("Nguồn: Cục Thống kê · Ảnh vệ tinh: NASA Blue Marble");

S.s15=H.scrim("b")
  +I(".3s","a",`Hàng Việt Nam bán sang Mỹ phần lớn là…`,60)
  +L("a","b",`Quần áo · giày dép<br>đồ gỗ · điện tử lắp ráp`,88)
  +L("b","c",`Những ngành<br>${hl("nhiều nước cùng làm được")}`,84)
  +L("c","999s",`Dễ bị thay thế =<br>${hlr("yếu thế nhất")}`,110);

S.s16=H.scrim("b")
  +I(".3s","a",`Điều đó nghĩa là gì với một xưởng may?`,64)
  +I("a","b",`Nhà nhập khẩu Mỹ bị đánh thuế, gọi cho nhà máy:`,60)
  +L("b","c",`“Giảm giá cho tôi,<br>${hlr("không thì tôi chuyển đơn")}”`,88)
  +L("c","999s",`Giờ tăng ca bị cắt<br>${hlr("thưởng Tết mỏng đi")}`,100)
  +H.at("c","999s","right:100px;bottom:60px;font-size:30px;text-transform:none",`suy luận từ cơ chế, không phải số liệu`,"it sh");

S.s17=H.scrim("b")
  +L(".3s","a",`Một quyết định ở<br>${hl("Washington")}`,104)
  +L("a","b",`chạm vào ví người công nhân<br>${hl("Bình Dương, Bắc Ninh")}`,84)
  +L("b","999s",`dù trên giấy, người nộp thuế<br>là ${hlr("một công ty Mỹ")}`,84);

S.s18=H.scrim("l")
  +H.at(".3s","999s","left:110px;top:130px;font-size:76px",`Giới hạn của video này`)
  +H.tags(110,310,[["a","Mới là đề xuất, chưa có hiệu lực,<br>còn phụ thuộc đàm phán"],["b","Các nghiên cứu đo ở phía nước Mỹ,<br>chưa có số cho từng ngành của Việt Nam"],["c","Đoạn về xưởng may là suy luận từ cơ chế"]],42);

S.s19=H.scrim("b")
  +L(".3s","a",`Một ${hl("cách nhìn")}<br>mang về`,104)
  +L("a","b",`Đừng chỉ nhìn<br>${hlr("con số phần trăm")}`,100)
  +L("b","c",`Hãy hỏi: món hàng đó<br>${hl("có dễ bị thay thế không?")}`,84)
  +L("c","d",`Càng dễ thay thế<br>${hlr("càng phải gánh nhiều")}`,96)
  +C("d","999s",`Đúng cho một quốc gia<br>${hl("đúng cho từng người đi làm")}`,92,370);

S.s20=H.scrim("full")
  +C(".3s","a",`Video này<br>${hl("không khuyên mua hay bán")}`,96,360)
  +C("a","999s",`Công việc của bạn có dính tới<br>${hl("xuất khẩu")} không?`,88,300)
  +H.at("b","999s","left:0;right:0;top:680px;text-align:center;font-size:80px",hl("Kể mình nghe ở bình luận nhé"),"cap");

S.end=H.end(`Một cuộc họp ở Washington<br><span class="amb">vì sao chứng khoán Việt Nam rơi?</span>`);
