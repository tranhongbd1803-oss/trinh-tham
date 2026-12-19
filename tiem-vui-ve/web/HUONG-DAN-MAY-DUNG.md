# Giai đoạn 2 — Máy dựng

Luồng: Web → tick clip → Hàng chờ → **Gửi dựng** → máy dựng (agent) nhận việc → dựng bằng Studio (cắt cảnh, giọng Trúc Ly, khung đỏ, nhãn giỏ hàng) → đẩy video + caption về Kho → hiện trong tab Hàng chờ (xem, tải về).
Máy dựng cứ 20 giây hỏi Kho 1 lần; không cần mở cổng, không cần IP tĩnh. Chỉ cần máy bật và có mạng.

## Cập nhật Kho (nếu đã deploy giai đoạn 1)
Bảng sản phẩm có thêm cột. Chưa có dữ liệu quan trọng thì xoá bảng rồi chạy lại schema:
`npx wrangler d1 execute tiem-vui-ve --remote --command "DROP TABLE products; DROP TABLE items; DROP TABLE videos;"` rồi
`npx wrangler d1 execute tiem-vui-ve --remote --file=schema.sql` và `npx wrangler deploy`.

## Cách A — chạy ngay trên Mac của anh (miễn phí, dễ nhất)
1. Cài Studio như file `Tiem-Vui-Ve-Studio-Mac.zip` (Cai-dat-Mac.command), hoặc `pip install -r studio-app/requirements.txt`.
2. Chép `web/may-dung/.env.mau` thành `.env`, điền địa chỉ + mật khẩu.
3. `python3 web/may-dung/agent.py` — để cửa sổ mở. Mac ngủ thì máy dựng ngủ theo.
## Cách B — VPS/NAS có Docker (chạy 24/7)
Xem `Dockerfile`. Cần ~4 GB RAM; dựng 1 video khoảng 1–3 phút trên CPU thường. Cloudflare Containers em chưa kiểm tra được gói của anh nên chưa dùng.

## Đã kiểm thử (máy em, Worker local + Studio thật)
2 sản phẩm gửi dựng: 1 ra video 1080×1920 có tiếng 44,1 kHz, đẩy về Kho, hiện caption; 1 bị chặn đúng vì clip dính chữ (chỉ ra 2,5s) và báo lỗi rõ trên web.
Chưa kiểm thử: Docker build, deploy Cloudflare thật, Mac thật, lời viết bằng Gemini (không có key; không có key thì lời ghép từ lời trong clip nên chưa hay).
Lưu ý: Studio cố ý bỏ mọi cảnh có chữ/logo; clip nhiều chữ thì video ngắn (mẫu thử ra 12s từ 3 clip). Nên chọn clip sạch, và thêm nhiều clip cho mỗi sản phẩm.

## Cập nhật 3 — Điện thoại, tự tải link, tự phân loại
- Web là PWA: mở trên điện thoại > "Thêm vào màn hình chính". Android: nút Chia sẻ của TikTok gửi thẳng link vào app.
- Máy dựng tự tải các link đã lưu (yt-dlp, dự phòng tikwm) vào Kho, rồi tự phân loại từng clip tại máy (miễn phí): người kể / cận cảnh, nhiều chữ, mờ, tối, ngắn, trùng, điểm chất lượng. Nhãn chỉ để gợi ý.
- Kho gom video theo nhóm (cách nhau <20 phút). Anh tick video cùng sản phẩm > "Thêm sản phẩm mới" thành "Sản phẩm số N" (bấm ✏️ để đổi tên) hoặc "Thêm & tạo ngay".
- Nếu đã deploy trước đó: `npx wrangler d1 execute tiem-vui-ve --remote --file=nang-cap-2.sql` rồi `npx wrangler deploy`.
- Đã thử: phân loại 5 clip mẫu (clip có chữ bị gắn "nhiều chữ", điểm thấp). Chưa thử: tải link TikTok thật, giao diện bấm chuột, điện thoại thật.
