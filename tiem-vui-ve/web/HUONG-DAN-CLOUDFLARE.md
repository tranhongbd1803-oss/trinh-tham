# Tiệm Vui Vẻ Studio trên Cloudflare — Giai đoạn 1 (Kho video + Hàng chờ)

Đã có: web đăng nhập bằng mật khẩu, Kho video (lưu ở R2), tick chọn → "Thêm vào hàng chờ" → thành 1 sản phẩm (sắp xếp thứ tự clip, "Gửi dựng"),
và tiện ích Chrome gom video từ trang Yêu thích TikTok đẩy vào Kho.
CHƯA có: dựng video trên web (giai đoạn 2 — Worker không chạy được ffmpeg/Whisper, cần máy dựng riêng).

## Cài (làm 1 lần, trên máy có Node)
```
cd tiem-vui-ve/web && npm i wrangler
npx wrangler login
npx wrangler d1 create tiem-vui-ve        # chép database_id vào wrangler.toml
npx wrangler r2 bucket create tiem-vui-ve-kho
npx wrangler d1 execute tiem-vui-ve --remote --file=schema.sql
npx wrangler secret put APP_PASSWORD      # đặt mật khẩu
npx wrangler deploy                       # in ra địa chỉ https://tiem-vui-ve-studio.<tên>.workers.dev
```
R2 cần bật trong tài khoản Cloudflare (có thể yêu cầu thẻ thanh toán, có hạn mức miễn phí).
Mỗi video tải lên Worker tối đa ~100 MB (gói Free); clip TikTok thường nhỏ hơn.

## Tiện ích TikTok (Chrome)
1. chrome://extensions → bật Developer mode → Load unpacked → chọn thư mục `tien-ich-tiktok`.
2. Bấm biểu tượng tiện ích, nhập địa chỉ web + mật khẩu.
3. Vào TikTok (đã đăng nhập) → Yêu thích, cuộn xuống hết → bấm nút đỏ "Lưu cả trang vào Kho".
Cookie TikTok ở lại trong trình duyệt của anh, không gửi lên server. Video trùng link tự bỏ qua.
**Chưa thử trên TikTok thật**: TikTok hay đổi cấu trúc trang; nếu báo "lỗi" nhiều, gửi em dòng lỗi (F12 → Console) để chỉnh.

## Đã kiểm thử (máy em, wrangler dev local)
Đăng nhập đúng/sai, tải video lên, chặn trùng link, tạo sản phẩm có clip, phát video theo Range (206), giao diện 200.
Chưa kiểm thử: deploy thật, giao diện bấm chuột trên trình duyệt, tiện ích với TikTok.
