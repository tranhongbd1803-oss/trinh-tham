# Giải phẫu 4 video mẫu kênh `@mua_do_tiem_em`

Tài liệu này tổng hợp các thông số đo đạc trực tiếp từ 4 video đã đăng thực tế của chủ kênh để làm chuẩn tham chiếu cho mọi video dựng bằng `review-nhanh-video-v3`.

---

## Bảng so sánh nhanh 4 video mẫu

| Chỉ số | V1 — Bao lì xì vuông mini | V2 — Áo choàng tắm hở lưng | V3 — Cóc non chấm muối | V4 — Bộ dao cạo 2 cán + 72 đầu |
|---|---|---|---|---|
| **Thời lượng** | `22,71s` | `31,43s` | `27,12s` | `37,50s` |
| **Số cảnh / Nhịp TB** | ~22 cảnh (`1,03s`/cảnh) | ~29 cảnh (`1,06s`/cảnh) | ~26 cảnh (`1,03s`/cảnh) | ~28 cảnh (`1,32s`/cảnh) |
| **Kiểu chuyển cảnh** | Hard cut 100% | Hard cut 100% | Hard cut 100% | Hard cut 100% |
| **Giọng đọc** | Nữ AI nhanh, vui (~5,8 chữ/s) | Nữ AI rất nhanh, năng lượng (~7,0 chữ/s) | Nữ AI nhanh, hài hước (~6,8 chữ/s) | Nam AI trầm, điềm tĩnh (~5,9 chữ/s) |
| **Âm lượng tổng** | `-14,3 LUFS` | `-17,0 LUFS` | `-12,3 LUFS` | `-23,1 LUFS` |
| **Nhạc nền (BGM)** | Pop/acoustic tươi vui | Pop sôi nổi | Vui nhộn, bắt tai | Lo-fi nhẹ, hiện đại |
| **Tiêu đề thẻ xanh** | IN HOA (hook vần) | IN HOA (món + lợi ích) | Chữ thường (tò mò) | IN HOA (món + con số) |
| **Mô tả thẻ xanh** | 6 dòng chi tiết | 5 dòng thông số + lợi ích | 5 dòng + emoji + CTA | 3 dòng gạch ý cực gọn |
| **Tuyến kịch bản** | Tuyến 1 (Chị em sôi nổi) | Tuyến 1 (Chị em sôi nổi) | Tuyến 2 (Hài hước/kể chuyện) | Tuyến 3 (Điềm tĩnh/kinh tế) |

---

## Điểm chung bất di bất dịch (DNA nhận diện kênh)

1. **Khung xanh bạc hà cố định toàn video (`khung-linh.png`):** Video nằm gọn nửa trên (`1080×1230`), thẻ chữ xanh bạc hà có huy hiệu trái tim góc trên trái giữ cố định từ giây 0 đến hết video — người xem lướt qua nhận ra kênh ngay lập tức.
2. **Chuyển cảnh cắt dứt khoát (Hard cut), chuyển động liên tục:** Không dùng hiệu ứng fade/zoom rườm rà; giữ chân người xem bằng việc thay đổi góc máy, mẫu màu, hoặc thao tác thực tế mỗi `0,7–1,5 giây`, xen kẽ vài cảnh hành động trụ `1,5–3,0 giây`.
3. **Mở đầu bằng cảnh mạnh nhất trong 1–2 giây đầu:**
   - V1: Xếp phẳng rực rỡ + tay lật liên tục từng mẫu lì xì màu sắc.
   - V2: Người mẫu mặc áo choàng hở lưng quay lưng sấy tóc.
   - V3: Cận cảnh cắn miếng cóc non giòn + chấm bát muối ớt sệt.
   - V4: Đàn ông đưa dao cạo râu trực tiếp mượt mà trên má.
4. **Có cảnh "chứng minh không thể chối cãi" ở giữa video:**
   - V1: Nhét tờ tiền thật vào bao lì xì + xòe độ dày 60 cái.
   - V2: Cận cảnh móc cài quai đeo + cận sợi vải nỉ san hô + vắt nước thấm hút.
   - V3: Cắt đôi trái cóc non lộ ruột trắng không hột + chấm ngập 3 loại muối/sốt.
   - V4: Mở hộp thấy nguyên khay 72 đầu thay + cạo cả râu lẫn lông tay/chân.
5. **Thẻ chữ luôn là bản tóm tắt giá trị, không chép nguyên lời đọc:** Người xem tắt tiếng vẫn hiểu món gì, có bao nhiêu cái/kích thước bao nhiêu, vì sao đáng mua.

---

## Bài học kỹ thuật rút ra từ 4 video mẫu

1. **Chuẩn hóa chữ cho giọng AI (TTS):**
   - Trong V1, chữ `size` bị đọc thành *"sa-xi"*.
   - Trong V2, chữ `65x145 cm` bị đọc thành *"sáu mươi lăm dấu nhân một trăm bốn mươi lăm cen-ti-mét"*.
   - **Giải pháp v3:** Luôn tách 2 phiên bản nếu chạy TTS: bản hiển thị đẹp cho người đọc (`65x145 cm`, `size 8cm`) và bản đưa vào máy đọc đã chuẩn hóa (`sáu mươi lăm nhân một trăm bốn mươi lăm xen-ti-mét`, `sai tám xen-ti-mét`). Script `tao_giong.py` tự động xử lý sẵn bước này.
2. **Mặt người không phải lúc nào cũng phải cắt bỏ:**
   - Ở V2 (mặc áo choàng), V3 (ăn cóc), V4 (cạo râu), khuôn mặt là một phần của bằng chứng sử dụng thật. Chỉ đẩy mặt ra ngoài khung khi đó là host/KOC kênh khác đang đứng nói chuyện hoặc làm phân tán sự chú ý khỏi sản phẩm.
3. **Cân bằng âm lượng ổn định hơn:**
   - 4 video mẫu có độ lớn dao động từ `-12,3 LUFS` tới `-23,1 LUFS`. Bản v3 chuẩn hóa đồng nhất về **`-14 LUFS`** (chuẩn TikTok) để video nào cũng vang, rõ, không bị nhỏ tiếng khi người xem lướt.
