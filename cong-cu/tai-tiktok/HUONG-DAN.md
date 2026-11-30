# Tải TikTok hàng loạt (MP4 không logo)

Dán tất cả link vào một ô, bấm **Tải tất cả** một lần. Tool chạy trên máy của bạn, tải 3 video cùng lúc.

## Máy tính (Windows / Mac)
1. Cài Python từ python.org (Windows: tick "Add Python to PATH").
2. Mở Terminal / Command Prompt: `pip install -U yt-dlp`
3. Chạy: `python tai_tiktok.py` → trình duyệt tự mở trang tải. Video nằm trong `Downloads/TikTok`.

## Điện thoại Android (Termux)
1. Cài app Termux (từ F-Droid), mở lên chạy lần lượt:
   `pkg install -y python ffmpeg` → `pip install -U yt-dlp` → `termux-setup-storage` (bấm Cho phép)
2. Chép file `tai_tiktok.py` vào thư mục Download của máy, rồi: `python ~/storage/downloads/tai_tiktok.py`
3. Mở Chrome vào `http://127.0.0.1:8765`. Video nằm trong `Download/TikTok`.

## Khi lỗi
- TikTok đổi cách chặn thường xuyên: chạy lại `pip install -U yt-dlp` rồi thử lại.
- Video riêng tư, bị xoá, hoặc là bài ảnh (slideshow) sẽ báo lỗi ở đúng dòng đó, các link khác vẫn tải.
