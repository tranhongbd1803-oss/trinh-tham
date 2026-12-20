# Những lỗi đã gặp và quy ước bắt buộc (v2 + v3)

Tổng hợp đầy đủ các lỗi chủ kênh đã chê qua 12 video đầu (v2) cùng các lỗi thực tế rút ra khi phân tích 4 video mẫu và vận hành trên Windows (v3).

---

## 1. Khung và bố cục
- **Đặt khung sai vị trí**: luôn dùng đúng `assets/khung-linh.png` với tọa độ cố định trong `SKILL.md`, không tự vẽ lại.
- **Thu nhỏ hình rồi độn nền mờ hai bên**: cấm tuyệt đối. Hình luôn lấp đầy bề ngang `1080 px`.
- **Cắt khung không thấy rõ sản phẩm**: cảnh giới thiệu sản phẩm phải thấy rõ hình dáng hoặc nhãn bao bì.
- **Sản phẩm đặt quá cao, bỏ trống giữa màn hình**: đẩy `OY` để đáy sản phẩm nằm sát mép trên khung xanh (`80–88%` chiều cao cửa sổ).
- **Tiêu đề tràn xuống đè mô tả**: giữ mỗi dòng tiêu đề $\le 28$ ký tự; luôn kiểm tra cảnh báo từ `scripts/ve_the.py` và xem lại `soat-the.png`.
- **Làm mờ nhầm chữ nói về sản phẩm**: chữ in sẵn về chất liệu/khối lượng (như *"Vải nỉ san hô"* ở V2) mà không có cảnh thay thì giữ nguyên; chỉ né hoặc làm mờ tên tài khoản, logo, sub kênh khác.

## 2. Chọn và ghép cảnh
- **Gửi nhiều clip nhưng chỉ lấy dồn 1–2 clip**: mỗi clip nguồn phải góp ít nhất 1 cảnh; bỏ clip nào phải báo lý do rõ ràng.
- **Hai cảnh cùng clip đặt sát nhau**: phải xen kẽ giữa các clip để tạo cảm giác dựng mới.
- **Cắt dính khung cảnh kế bên gây nháy hình**: lùi ít nhất `0,15s` ở cả 2 đầu điểm chuyển cảnh gốc; luôn soát 3 khung (đầu–giữa–cuối) bằng `soat.py`.
- **Làm chậm cảnh**: cấm (`toc_do` luôn $\ge 1.0$).
- **Lặp cảnh na ná / thiếu người dùng thật**: ưu tiên cảnh có người thao tác thật; mỗi lần cắt phải đổi góc, mẫu màu hoặc hành động.
- **Cắt mặt người máy móc**: nếu cảnh là thao tác gắn với khuôn mặt (ăn uống, cạo râu, skincare, mặc đồ sấy tóc như V2–V4) thì giữ tự nhiên thay vì cắt mất phần đang chứng minh; chỉ đẩy mặt ra ngoài khi đó là mặt KOC kênh khác đang đứng nói không cần thiết.
- **Dùng hiệu ứng chuyển cảnh mờ/fade**: không dùng; 4 video mẫu đều là cắt thẳng dứt khoát (hard cut).

## 3. Lời đọc, giọng AI và âm thanh
- **Quên lấy lời dùng chung**: luôn chạy `nghe.py` để so lời các clip nguồn; từ 2 clip trùng câu mở/bài lời trở lên là ưu tiên số 1.
- **Hook dập khuôn / vòng vo**: không lặp *"Tỉnh táo lên mấy bà ơi"* qua nhiều video; câu mở tự viết gọn 8–12 chữ, đi thẳng vấn đề.
- **Lời chỉ thuyết minh hình ("Nhìn nè", "Xoay ngang coi nè")**: viết lại theo công thức *chi tiết → lợi ích*.
- **Giọng AI đọc sai từ ngoại / ký hiệu** *(lỗi thấy rõ trong V1 & V2)*: *"size"* bị đọc thành *"sa-xi"*, *"65x145 cm"* bị đọc thành *"65 dấu nhân 145 cen-ti-mét"*. Luôn chuẩn hóa trước khi tạo giọng (đã tích hợp trong `tao_giong.py`).
- **Âm lượng quá nhỏ hoặc nhạc nền lấn giọng** *(V4 chỉ đạt -23,1 LUFS)*: luôn mix nhạc nền nhỏ dưới giọng (`--bgm-vol 0.14`) và chuẩn hóa bản cuối về `-14 LUFS`.
- **Ghép giọng máy khi chủ kênh muốn bản không tiếng**: luôn tôn trọng chế độ chủ kênh chọn (Chế độ C xuất bản không tiếng hoàn toàn).

## 4. Kỹ thuật chạy trên Windows & Cách làm việc
- **Mất lớp phủ mờ và thẻ chữ ở nửa sau/cuối video (chỉ còn mảng xanh phẳng `#D4F0EC`)**: do FFmpeg 8 khi nối `concat` nhiều clip có `time_base` khác nhau sẽ ngắt lặp ảnh PNG đơn (không có `-loop 1`). Trong `dung.py` bắt buộc ép đồng nhất `-r 30 -video_track_timescale 15360`, đặt `setpts=N/(30*TB)`, gộp sẵn `khung-linh.png` + `the-chu.png` và truyền `-loop 1 -framerate 30` với `overlay=0:0:shortest=1`. Đồng thời `soat.py` bắt buộc chụp đủ 3 mốc **Đầu – Giữa – Cuối video** cho vùng viền mờ + thẻ chữ (`y=1050..1920`), không bao giờ chỉ chụp ở giây thứ 1.
- **FFmpeg `drawtext` crash trên Windows do thiếu Fontconfig**: mọi lệnh `drawtext` trong `khao_sat.py` và `khung_luoi.py` bắt buộc truyền `fontfile` rõ ràng (đã xử lý sẵn).
- **Dùng lại link Drive cũ**: luôn liệt kê lại thư mục và kiểm tra tên thư mục trước khi tải; không dùng bộ tải mặc định bị giới hạn 10 MB (dùng `tai_drive.py`).
- **Đợi gửi tiếp**: chủ kênh dặn đợi gửi thêm clip thì chỉ nhận và cất gọn, chưa dựng.
- **Trung thực khi soát**: chỉ báo đã soát khi thực sự đã mở xem `soat-canh.jpg` và `soat-the.png` của bản MP4 cuối cùng.
