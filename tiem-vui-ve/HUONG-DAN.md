# Khung video kênh Tiệm Vui Vẻ

Sáu khung 1080×1920 nền trong suốt trong `khung/`: đỏ Tết, bạc hà, cam đào, vàng bơ, tím mơ, hồng phấn. Xem nhanh ở `xem-truoc-6-mau.png`.

## Dùng trong CapCut
1. Tạo dự án tỉ lệ 9:16, đưa video vào. Kéo video lên nửa trên màn hình (phần hình thấy được là từ mép trên xuống khoảng 60% chiều cao).
2. Bấm **Lớp phủ → Thêm lớp phủ**, chọn file khung PNG, kéo cho phủ kín màn hình. Khung nằm trên video.
3. Thêm **Văn bản** vào trong thẻ: tiêu đề 2 dòng chữ đậm, mô tả 2–3 dòng chữ thường.
4. Chữ chỉ đặt trong thẻ. Phần dưới thẻ và mép phải sẽ bị nút và chú thích của TikTok che.

## Tạo khung có sẵn chữ hoặc thêm màu mới
```
node khung.js --mau do-tet --tieu-de "DÒNG 1|DÒNG 2" --mo-ta "Mô tả ngắn" --ra ten-file.png
```
Thêm bộ màu: sửa bảng `MAU` ở đầu file `khung.js` rồi chạy `node khung.js`.

## Công thức video affiliate của kênh (chốt 28/11/2026)

- **Khung:** luôn dùng đỏ Tết (`khung/khung-do-tet.png`) cho mọi sản phẩm — chủ kênh đã chọn màu đỏ làm màu kênh (nhắc lại 29/11/2026). Không tự đổi màu khác nếu chủ kênh không yêu cầu.
- **Giọng:** VieNeu `Trúc Ly`, bản "thanh" (nâng tông 6%, làm sáng âm, nén nhẹ, đọc sát nhịp).
- **Độ dài:** 35–40 giây. Lời thoại 170–195 chữ (đã tính tốc độ x1.15).
- **Lời thoại:** câu móc trong 5 giây đầu (kiểu "Trời ơi! …") → cầm/ngửi → cắn/nhai → chấm/kết hợp → dịp dùng (Tết, bia, biếu) → lợi ích chốt → **câu kêu gọi cuối: "Bấm ngay vào giỏ hàng ở góc trái màn hình để đặt mua nha!"**
- **Giọng điệu:** giữ từ đệm thân mật ("luôn á", "nha", "trời ơi" trong câu). **Không** dùng tiếng cảm thán rời ("Ưm!", "Ôi,", "hứ") và **không** dùng tiếng cười máy `[cười]` — nghe bị lố.
- **Tốc độ đọc:** x1.15 sau khi nâng tông.
- **Nhãn cuối video:** 3–4 giây cuối hiện nhãn vàng "Bấm giỏ hàng góc trái" ở góc trái dưới thẻ chữ.
- **Hình:** 12–15 đoạn cắt 2–3 giây, xếp đúng theo lời thoại; hình chỉ nằm ở 60% phía trên, thẻ chữ ở dưới.
- **Âm nền:** tiếng ăn (nhai nhẹ làm nền ở đoạn xé–nhai–chấm; tiếng cắn, mở lon, rót bia, cụng ly đặt đúng chữ). Không ghép nhạc — chọn nhạc thịnh hành trong TikTok lúc đăng.
- **Trên thẻ:** tiêu đề 2 dòng (tên món + lợi ích), mô tả 2–3 dòng. Giá, mã giảm, "bấm giỏ hàng" để ở chú thích TikTok.
- **Giao kèm mỗi video:** chú thích TikTok (2–3 phương án, có câu nhắc bấm giỏ hàng) và bộ hashtag (3–4 thẻ rộng + 3–4 thẻ đúng món + 1–2 thẻ mùa vụ). Gửi dạng chữ ngay trong tin nhắn để chủ kênh sao chép trên điện thoại.
- **Video không có giọng đọc** (chỉ hình + nhạc/âm thanh nguồn): để tốc độ bình thường, không tăng x1.15. Mức x1.15 chỉ áp dụng cho giọng đọc.

## Cách viết lời thoại (chủ kênh chốt 29/11/2026, sau video dầu sáp ong đồ gỗ)

Chủ kênh chê lời cũ "AI quá"; bản được duyệt là bản viết lại kiểu nói miệng. Từ nay làm như sau:
- Chủ kênh thường gửi lời nháp (câu dài, nhiều vế). **Luôn viết lại** thành câu ngắn kiểu kể chuyện nhà mình, giữ nguyên ý và mọi con số/ưu đãi chủ kênh đưa, không thêm con số mới.
- Mỗi câu 1 ý, 6–14 chữ; kể trải nghiệm ngôi "mình" ("Cứ tưởng… Ai ngờ…"), tránh câu quảng cáo dồn tính từ ("nhất định phải thử…").
- Câu mở phải **đổi kiểu theo từng video** (câu hỏi, câu kể, câu khẳng định…); chủ kênh không muốn video nào cũng "Trời ơi!" (29/11/2026). Video thoại dài thì kết bằng câu chốt chuẩn của kênh.
- Nhiều sản phẩm chỉ cần 1–2 câu thoại ở đầu rồi để trống cho nhạc (xem mục "thoại ngắn + nhạc" trong QUY-TRINH-DUNG.md); khi đó không đọc câu chốt, chỉ hiện nhãn vàng cuối video.
- Giọng Trúc Ly là giọng Bắc: dùng từ kiểu Bắc ("gọi thợ", "sờ vào", "dùng"), tránh trộn từ Nam ("xài", "vô", "hết á").
- Số đọc bằng chữ ("hai chai"), từ mượn viết tách âm ("véc ni") để máy đọc đúng.
- Khi cả các video nguồn đều có người nói thì không ghép nhạc nền; chủ kênh tự chọn nhạc trong TikTok.
- Gửi lời đã viết lại kèm video luôn, không cần hỏi duyệt lời trước.

Lời mẫu đã duyệt (35 giây):
> Trời ơi! Thật sự là dùng xong chai này mình mới thấy tiếc. Sao không biết nó sớm hơn, đỡ bao nhiêu tiền gọi thợ về sơn lại đồ gỗ! Bàn ghế, tủ thờ nhà mình bạc màu lâu năm rồi. Cứ tưởng phải đánh véc ni hay sơn lại mới cứu được. Ai ngờ xịt cái sáp ong dầu thông này lên, lau qua một lượt là bóng đẹp như mới luôn. […] Nhà nào có đồ gỗ thì kiểu gì cũng cần. Mua một chai dùng cả năm không hết. […] Bấm ngay vào giỏ hàng ở góc trái màn hình để đặt mua nha!
- Hook phải "đặc sắc", có vần/đối kiểu câu cửa miệng (chủ kênh gợi ý 29/11/2026): ví dụ đã duyệt hướng "Đám cưới phải có phong bì, năm mới phải có lì xì thì Tết mới vui!".

## Nhân bản video lì xì (chủ kênh dặn 29/11/2026)
- Mỗi video **lì xì** làm xong: gửi bản chính trong chat như thường, và **tự làm thêm ít nhất 1 bản nhân bản** để chủ kênh đăng lại gần Tết. Bản nhân bản phải khác bản chính: hook khác, thứ tự cảnh khác, đoạn cắt khác một chút (có thể đổi nhạc nguồn, đổi dòng 2 của tiêu đề).
- Bản nhân bản **gửi thẳng file trong chat** cùng bản chính; chủ kênh tự tải lên Drive (chốt 29/11/2026, vì công cụ Drive của phiên chỉ gửi được khoảng 3 MB mỗi lần). Không cần thử tải lên Drive nữa.
- Kịch bản dựng nhanh một bản (giọng + khung + cắt cảnh + nhạc nhỏ/to): xem `cong-cu/dung_ban.sh`.

## Âm thanh: KHÔNG ghép nhạc ngoài (chốt 29/11/2026)
- Video Noel TUHU dùng nhạc trích từ video nguồn đã bị TikTok tắt tiếng; TikTok khuyên dùng âm thanh có sẵn trong kho của TikTok.
- Từ nay mọi video chỉ xuất **giọng đọc** (và tiếng động tự có trong `am-thanh/` nếu là đồ ăn). Không trích nhạc từ video nguồn, không ghép nhạc ngoài. Chủ kênh tự thêm âm thanh trong TikTok lúc đăng.
- Mục "thoại ngắn + nhạc" trong QUY-TRINH-DUNG.md chỉ còn dùng khi chủ kênh yêu cầu rõ ràng và chấp nhận rủi ro bị tắt tiếng.

## Nhịp cảnh và độ dài (chủ kênh nhắc 30/11/2026)
- Video combo bánh tráng bản đầu (15,8 s, 11 cảnh, nhiều cảnh dưới 1,5 s) bị chê "cảnh nhanh quá, và bị ngắn". Bản sửa 25,9 s được làm theo cách: **mỗi câu thoại một cảnh**, câu 7–14 chữ nên mỗi cảnh dài khoảng 2–3 giây.
- Video có giọng đủ bài nên dài 22–30 giây khi nguồn đủ cảnh; không cắt cảnh ngắn hơn 1,5 giây. Chỉ làm video 14–16 giây khi nguồn quá ít cảnh (ví dụ 4 clip AI 8 giây) và nói rõ lý do.

## Tự chọn kiểu video (chủ kênh giao 30/11/2026)
- Tự quyết "lai" (thoại nửa đầu, nửa sau im lặng để chủ kênh ghép nhạc) hay "thoại đủ bài", miễn hợp sản phẩm; không cần hỏi trước, chỉ nói rõ đã chọn kiểu nào.
- Nguồn có nhiều KOL/người nổi tiếng: nửa đầu là cảnh người ăn kèm lời kể hay hơn (kể chuyện "ai cũng ăn"), nửa sau toàn cận cảnh sản phẩm không lộ mặt; video dài khoảng 30 giây.
- `cong-cu/cat_theo_cau.py`: dòng `nguồn ss Y` là cảnh theo câu thoại, dòng `nguồn ss Y dài` là cảnh im lặng nối phía sau.
- Mỗi lần giao video phải kèm **gợi ý nhạc để tìm trong TikTok** (chủ kênh dặn 30/11/2026): 2–3 từ khoá tìm kiếm + 1–2 tên bài cụ thể hợp không khí video, ghi rõ là chưa kiểm tra được bài đó có trong kho nhạc thương mại của TikTok hay không.
- Nguồn có người thường (không phải KOL/KOC): hướng "từ già đến trẻ ai cũng mê"; nghe lời video gốc để lấy chi tiết thật rồi viết lại theo góc nhìn kênh, có câu FOMO không bịa số liệu. Thứ tự cảnh: sản phẩm trước → người ăn → cận cảnh và chi tiết sản phẩm (chủ kênh dặn 30/11/2026).

## Thư mục nguồn cố định trên Drive (chủ kênh chốt 30/11/2026)
- Thư mục nguồn: https://drive.google.com/drive/folders/1XmauP8gYdQ4FuMCCV8tvD6qvBx6zvKUw (id `1XmauP8gYdQ4FuMCCV8tvD6qvBx6zvKUw`, đã bật chia sẻ theo liên kết).
- Khi chủ kênh nói **"làm video mới"** (không kèm file): tự vào thư mục này liệt kê file, tải tất cả video đang có rồi dựng. Chủ kênh xoá video cũ và tải video mới lên sau mỗi lần làm xong, nên mọi file đang có trong thư mục đều thuộc cùng một sản phẩm của lần này.
- Nếu thư mục trống hoặc vẫn là đúng bộ file của lần trước (so id/tên file), báo lại chứ không dựng lại video cũ. Bỏ qua file chỉ có tiếng (.mp3/.m4a) và file hỏng.
- Chủ kênh thường không ghi tên sản phẩm: tự xác định theo hình và lời video nguồn, nói rõ đã đoán là gì.
- Cách tải: xem ghi chú Drive trong QUY-TRINH-DUNG.md.
- **Không dùng câu "còn bạn thì sao?"** (hay biến thể "nhà bạn thì sao?", "bạn thử chưa?") ở cuối phần FOMO — chủ kênh bảo bỏ từ 30/11/2026. Lời cần cuốn hút hơn: hook có chi tiết lạ/gây tò mò, câu FOMO kết bằng khẳng định hoặc hình ảnh cụ thể thay vì hỏi ngược người xem.
