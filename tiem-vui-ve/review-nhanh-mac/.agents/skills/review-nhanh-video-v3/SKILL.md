---
name: review-nhanh-video-v3
description: Dựng video review bán hàng ngắn hoàn chỉnh (affiliate TikTok Shop) cho kênh "Review Nhanh" (@mua_do_tiem_em, tuyến Linh) từ các clip nguồn chủ kênh gửi — video dọc 9:16 có khung xanh bạc hà, thẻ chữ chuẩn mẫu, nhịp cắt nhanh cuốn mắt, hỗ trợ ghép sẵn giọng đọc AI tiếng Việt + nhạc nền (như 4 video mẫu đã đăng) HOẶC ghép giọng chủ kênh gửi HOẶC xuất bản không tiếng, kèm lời đọc, chú thích, hashtag và ảnh soát mắt. Dùng skill này bất cứ khi nào người dùng gửi clip nguồn hoặc đường dẫn thư mục Google Drive về một sản phẩm và nói "làm video", "dựng video", "cắt ghép video", "làm video theo phong cách của tôi", "video tuyến Linh", "video Review Nhanh", "làm video như mẫu", hoặc chỉ dán đường dẫn Drive kèm vài chữ — kể cả khi không nhắc tên kênh. Cũng dùng khi người dùng nhờ viết lời đọc, câu mở (hook), chú thích hoặc tạo thẻ chữ cho kênh này.
---

# Dựng video "Review Nhanh" v3 (Kết hợp v2 + 4 video mẫu `@mua_do_tiem_em`)

Chủ kênh gửi một nhóm clip nguồn (từ TikTok/Douyin hoặc Google Drive) về **MỘT sản phẩm**. Việc cần làm: dựng một video dọc 9:16 chuẩn khuôn kênh **Review Nhanh** (khung xanh bạc hà, thẻ chữ nổi bật, nhịp cắt nhanh cuốn mắt, hình đẹp sạch logo) theo đúng chất của 4 video mẫu đã đăng trên `@mua_do_tiem_em` (xem `references/phan-tich-4-video-mau.md`), rồi giao trọn gói kèm lời đọc, 3 câu mở, chú thích, hashtag và mục cần xác nhận.

Chủ kênh nhắn ngắn, hay viết tắt. Trả lời bằng tiếng Việt, gọn, dễ hiểu, không dùng thuật ngữ kỹ thuật rườm rà. Mọi quy ước cốt lõi từ v2 đều giữ nguyên (xem `references/loi-da-gap.md`) và được nâng cấp thêm phần **nhịp cắt động**, **thẻ chữ linh hoạt**, **giọng đọc + nhạc nền**, và **bộ script Python chạy trực tiếp trên Windows**.

---

## Quy trình chuẩn mặc định: Dựng Video Gốc + Tạo Dự Án CapCut ("Giọng bé")

Theo đúng cách làm thực tế trên máy của chủ kênh (CapCut Desktop v9.9):
1. **Dựng bản video gốc `1080×1920` không tiếng** (đã cắt ghép nhanh theo nhịp, phủ `khung-linh.png` + `the-chu.png`, soát sạch 3 khung mỗi cảnh) và lưu thẳng về máy tại `d:\AFF\video-XX\<ten-san-pham>.mp4`.
2. **Tạo sẵn dự án nháp trong CapCut Desktop** bằng `scripts/tao_du_an_capcut.py` (lưu thẳng vào `C:\Users\Envy\AppData\Local\CapCut\User Data\Projects\com.lveditor.draft\RN-<ten-san-pham>`, cần chạy bước ghi thư mục CapCut ngoài sandbox):
   - **Track 0 (Video chính):** `<ten-san-pham>.mp4` (`1080×1920`).
   - **Track 1 (Nhạc nền):** `assets/bgm/tiktok.mp4` đặt sẵn ngoài khung hình (`x = 2.31`), cắt bằng độ dài video, hạ sẵn âm lượng **`18%` (`0.18`)**.
   - **Track 2 (Văn bản kịch bản cho "Giọng bé"):** lời đọc đã chuẩn hóa đơn vị (`size` → `sai`, `65x145 cm` → `65 nhân 145 xen-ti-mét`), tự chia thành 1–2 đoạn $\le 420$ ký tự đặt ngoài khung hình (`x = 2.5`) để không che video.
   - Chủ kênh mở CapCut Desktop thấy ngay dự án trên đầu → chọn thanh chữ → **Đọc văn bản (Text to speech) → chọn "Giọng bé"** (`BV074_streaming_dsp`, tăng âm lượng giọng `~210% / +6 dB`, chỉnh nhẹ tốc độ video `1.05x–1.2x` nếu cần khớp chiều dài giọng) → bấm **Xuất** lưu về máy!

*(Ngoài ra skill vẫn hỗ trợ dự phòng: xuất thẳng MP4 ghép giọng AI `edge-tts` bằng `tao_giong.py` + `dung.py`, hoặc chỉ giao bản MP4 không tiếng nếu chủ kênh yêu cầu.)*

| Chế độ | Đầu ra | Nhịp tính độ dài cảnh | Khi nào dùng |
|---|---|---|---|
| **Mặc định — Dự án CapCut + "Giọng bé"** | Video `1080×1920` lưu trên máy + Dự án nháp trong CapCut Desktop (ghép sẵn nhạc `tiktok.mp4` + thanh chữ kịch bản) | `5,5–6,2 chữ/giây` (tốc độ đọc của "Giọng bé" trong CapCut) | Mặc định cho mọi video mới |
| **Phụ 1 — Xuất thẳng MP4 có giọng AI** | MP4 hoàn chỉnh (`edge-tts` + `vui-tuoi.mp3`, `-14 LUFS`) lưu trên máy | `5,5–6,5 chữ/giây` | Khi không muốn mở CapCut |
| **Phụ 2 — Chỉ MP4 không tiếng (v2 gốc)** | MP4 `1080×1920` không tiếng + `loi-doc.md` | `4,0 chữ/giây` (tự thu giọng) | Khi chủ kênh tự thu giọng ngoài |

---

## Thứ phải giao mỗi lần

1. **Tệp MP4 `1080×1920`, 30 khung/giây** đúng chế độ âm thanh đã chọn (A, B hoặc C) — **lưu trực tiếp về máy tính** trong thư mục dự án (ví dụ `d:\AFF\video-XX\<ten-san-pham>.mp4`), **không cần tải lên Google Drive** trừ khi chủ kênh yêu cầu riêng.
2. **Lời đọc liền một khối** trong một khung mã (không bảng, không mốc giây) để sao chép một lần.
3. **Một câu chú thích + 7–8 hashtag** trong một khung mã (một phương án duy nhất, luôn có `#reviewnhanh #muataitiktok`).
4. **Ba phương án câu mở** thuộc ba dạng khác nhau; nói rõ đang dùng câu nào và đi với cảnh đầu nào. Nếu có câu mở dùng chung ở nhiều clip nguồn thì **bắt buộc** chọn nó làm phương án 1 (đang dùng) và ghi rõ xuất hiện ở clip nào.
5. **Tóm tắt cách dựng** gọn 4–6 gạch đầu dòng (ý bán chính, tỷ lệ cảnh người dùng thật, nhịp cắt, cách xen kẽ nguồn, cách xử lý chữ/logo/mặt người, âm thanh).
6. **Mục cần xác nhận trước khi đăng**: giá, quà tặng, số lượng/kích thước, công dụng lấy theo nguồn chưa kiểm chứng, khác mẫu giữa các clip, hình giống AI, rượu bia/thuốc lá, cảnh còn thấy mặt người.
7. Nội dung `loi-doc.md` (lời đọc, ba câu mở, chú thích, bảng `giây – lời – cảnh (clip nào) – lý do mua`, thẻ chữ, mục cần xác nhận) **gửi trong tin nhắn, không lưu file** trừ khi chủ kênh yêu cầu. Mẫu: `references/mau-giao-hang.md`.

---

## Quy trình 8 bước (Chạy trực tiếp trên Windows bằng Python + FFmpeg)

Chỉ lưu lại **duy nhất video MP4 cuối cùng** trong `D:\AFF\output\` (chủ kênh muốn máy nhẹ). Mọi file trung gian (clip nguồn chép sang, bảng ảnh khảo sát, `canh.txt`, `the-chu.png`, giọng `.mp3`, ảnh soát) đặt trong một thư mục tạm của Windows (ví dụ `%TEMP%\rn-<ten-san-pham>\` với `nguon/clip1.mp4 …`) và **xóa sạch ngay sau khi đã soát và giao video**. Lời đọc, câu mở, chú thích, bảng lời theo cảnh gửi thẳng trong tin nhắn, không ghi thành file.

### Bước 1: Lấy clip nguồn
- Clip đính kèm trong tin nhắn: chép vào `nguon/` thành `clip1.mp4, clip2.mp4, …`.
- Thư mục Google Drive: liệt kê danh sách file để lấy ID từng clip, rồi tải bằng:
  ```powershell
  python <SKILL_DIR>/scripts/tai_drive.py nguon <id1> <id2> ...
  ```
  Không bị giới hạn 10 MB; luôn kiểm tra lại tên thư mục và danh sách mới vì chủ kênh hay dùng lại cùng một link Drive.
- Nếu chủ kênh nói "đợi gửi tiếp rồi làm" thì chỉ lưu clip và báo đã nhận, chưa dựng.

### Bước 2: Khảo sát hình & tìm lời dùng chung
```powershell
python <SKILL_DIR>/scripts/khao_sat.py nguon khao
python <SKILL_DIR>/scripts/nghe.py nguon/clip*.mp4 > nguon/loi-nguon.txt
```
- **Ưu tiên số 1 — Tìm lời dùng chung**: So `nguon/loi-nguon.txt` giữa các clip. Nếu từ **2 clip trở lên** (của các kênh khác nhau) dùng chung câu mở hoặc chung gần như cả bài lời thì bắt buộc lấy theo mục "Lời dùng chung" trong `references/viet-loi.md`.
- **Mở xem từng ảnh trong `khao/`**: Xác định rõ sản phẩm, thông số/số lượng đọc được trên bao bì hoặc trong lời, clip nào đẹp nhất để làm mở màn, cảnh nào là **chứng minh trực quan** (test nước, bẻ đôi, kéo giãn, mặc thử, cạo trực tiếp, đổ ra hộp), clip nào có watermark/sub/logo kênh khác, clip nào là Douyin khác bao bì.

### Bước 3: Chọn cảnh & thiết kế nhịp cắt
Lập `canh.txt`, mỗi dòng: `clip  bat_dau  do_dai  w:h:x:y  toc_do`.

**Hai kiểu nhịp cắt (chọn theo sản phẩm và lượng clip nguồn):**
- **Nhịp nhanh cuốn mắt (Chuẩn 4 video mẫu — mặc định khi nguồn nhiều, đẹp):** trung bình `1,0–1,4s/cảnh`.
  - Mở đầu `0–4s`: cắt nhanh dứt khoát `0,8–1,5s/cảnh` (lật mẫu, cắn giòn, xoay lưng mặc áo, đưa dao cạo ngay lập tức).
  - Giữa bài (chứng minh chất liệu / số lượng / đa công dụng): xen kẽ **cảnh trụ hành động** `1,5–2,8s` với **chuỗi chứng minh nhanh** `0,7–1,2s` (cận chất vải, vắt nước, chấm muối, thay đầu dao).
  - Chốt `2–3s` cuối: cảnh toàn bộ sản phẩm / bộ sản phẩm đẹp nhất (`1,5–2,2s`).
- **Nhịp vừa dễ nhìn (Tuyến Linh v2 — khi nguồn ít hoặc sản phẩm cần xem kỹ):** `1,3–3,5s/cảnh`, mỗi câu lời đi với 1–2 cảnh.

**Quy tắc bắt buộc khi chọn cảnh:**
- **Mỗi clip góp ít nhất 1 cảnh.** Clip đẹp lấy nhiều hơn; bắt buộc bỏ clip nào phải nêu lý do khi giao.
- **Xen kẽ triệt để:** không đặt 2 cảnh cùng một clip sát nhau (trừ khi clip đó quay nhiều góc/hành động hoàn toàn khác và không còn clip khác chen vào).
- **Ưu tiên người đang dùng sản phẩm** (mặc, ăn, cạo, xịt, lau, nướng, rút, cầm trên tay lật mẫu). Cảnh sản phẩm đặt tĩnh chỉ dùng để giới thiệu tổng thể và chốt.
- **Cắt sạch (Hard cut):** lùi vào trong ít nhất `0,15 giây` so với điểm chuyển cảnh gốc ở cả hai đầu. Tuyệt đối không dùng chuyển cảnh mờ/fade giữa các clip.
- **Không làm chậm** (`toc_do >= 1.0`). Có thể tăng tốc nhẹ `1.05–1.25` nếu vẫn nhìn rõ thao tác.
- **Clip Douyin khác bao bì:** chỉ lấy cảnh đang dùng sản phẩm, cắt bỏ cảnh lộ bao bì khác.
- **Tổng thời lượng:** `22–38 giây` (ngắn gọn `22–28s` cho đồ đơn giản/ăn vặt; `30–38s` cho sản phẩm nhiều công dụng/bộ nhiều món).

### Bước 4: Chọn khung cắt (`w:h:x:y`) cho từng cảnh
Trích khung đầu và cuối của từng đoạn kèm lưới 10% để chọn tọa độ cắt chuẩn xác:
```powershell
python <SKILL_DIR>/scripts/khung_luoi.py nguon luoi.jpg "3 6.2" "3 8.7" "5 0.3" "5 3.05"
```
Cửa sổ video phía trên khung xanh có tỉ lệ đúng **`1080:1230`** (với clip gốc `576×1024`, cửa sổ tiêu chuẩn là `576:656:0:OY`, `OY` từ `0` đến `368`). Vùng nhìn rõ hoàn toàn là **56% phía trên** của cửa sổ; **8% phía dưới** chuyển mờ êm vào khung xanh.

- **Lấp đầy bề ngang:** cấm thu nhỏ hình rồi độn nền mờ hai bên; không cắt khung hẹp hơn ~490 px (dễ vỡ hình).
- **Sản phẩm nằm sát mép trên khung xanh:** đáy sản phẩm rơi vào khoảng `80–88%` chiều cao cửa sổ (trung tâm tầm mắt). Sản phẩm quá cao có thể cho chìm nhẹ tối đa 1/3 xuống vùng mờ nhưng giữ nguyên nhãn/chi tiết chính ở vùng rõ.
- **Ẩn chữ/logo/tên tài khoản kênh khác:** đẩy `OY` để tên kênh, logo, bình luận, phụ đề của nguồn rơi ra ngoài cửa sổ hoặc chìm dưới khung xanh. Chữ in sẵn mô tả sản phẩm (ví dụ *"Vải nỉ san hô"*, khối lượng) mà không có cảnh thay thì giữ nguyên.
- **Xử lý mặt người theo ngữ cảnh:**
  - Nếu hành động **gắn liền với khuôn mặt** (ăn cóc non giòn rụm, cạo râu, thoa son/skincare, mẫu mặc áo choàng sấy tóc như V2/V3/V4): giữ bố cục tự nhiên để thấy biểu cảm và thao tác thật (và ghi rõ vào mục cần xác nhận).
  - Nếu là mặt host/KOC kênh khác đang nói chuyện không cần thiết cho thao tác dùng món: đẩy `OY` cho mặt ra ngoài khung.

### Bước 5: Viết lời đọc (và tạo giọng nếu dùng Chế độ A)
Đọc `references/viet-loi.md` và `references/phan-tich-4-video-mau.md` trước khi viết.
1. Kiểm tra **lời dùng chung** từ bước 2 trước tiên.
2. Nếu tự viết, chọn **1 trong 3 tuyến giọng** hợp nhất với sản phẩm (từ 4 video mẫu):
   - **Tuyến 1 — Chị em sôi nổi, bắt trend** (V1 Bao lì xì, V2 Áo choàng tắm): nhanh, vần/đánh nỗi đau, nhấn số lượng + cảm giác + lợi ích.
   - **Tuyến 2 — Kể chuyện hài hước, cà khịa** (V3 Cóc non): hook gây tò mò/phản bác, kể trải nghiệm thật, tả vị giác/cảm giác cực sống động.
   - **Tuyến 3 — Review điềm tĩnh, bài toán kinh tế** (V4 Bộ dao cạo): chặn quyết định mua, phân tích nỗi tốn tiền khi mua lẻ, chứng minh độ tiện + tiết kiệm.
3. Nếu dùng **Chế độ A (Giọng AI)**: chạy `scripts/tao_giong.py` để tạo file giọng `.mp3` trước, lấy **thời lượng thực tế** của file giọng, rồi tinh chỉnh độ dài từng cảnh trong `canh.txt` cho khớp từng câu nói!
   ```powershell
   python <SKILL_DIR>/scripts/tao_giong.py loi-tts.txt giong.mp3 --preset nu-nhanh
   ```
   *(Preset có sẵn: `nu-nhanh` cho V1–V3, `nu-vua`, `nam-diu` cho V4. Script tự chuẩn hóa cách đọc `cm`, `size`, `65x145`, `kg` để không bị đọc lỗi như "sa-xi" hay "dấu nhân".)*
4. Nếu dùng **Chế độ C (Không tiếng)**: tính đúng `4 chữ/giây` để căn độ dài cảnh trong `canh.txt`.

### Bước 6: Vẽ thẻ chữ (`1080×1920` trong suốt)
```powershell
python <SKILL_DIR>/scripts/ve_the.py "Dòng tiêu đề 1" "Dòng tiêu đề 2" "Mô tả 3–6 dòng..." the-chu.png
```
- **Tiêu đề (2 dòng, tối đa ~28 ký tự/dòng):**
  - Mặc định viết **IN HOA** (như V1, V2, V4: hook vần, tên món + công dụng mạnh, hoặc tên món + con số lớn).
  - Thêm cờ `--no-upper` nếu dùng kiểu **câu chuyện/tò mò viết thường** (như V3: *"Mua cóc non trên mạng và / cái kết..."*).
- **Mô tả (3–6 dòng):** viết riêng, không chép nguyên lời đọc; có con số/kích thước thật nếu có; hỗ trợ xuống dòng rõ bằng `\n` cho dạng gạch ý ngắn (như V4) hoặc đoạn cuốn hút kèm emoji màu (như V3).
- Script tự kiểm tra tràn dòng cho cả tiêu đề (không đè lên mô tả) lẫn mô tả (không tràn khung xanh).

### Bước 7: Dựng video gốc, soát mắt & tạo dự án CapCut ("Giọng bé")
```powershell
# 1. Dựng video gốc 1080x1920 (khung xanh + thẻ chữ, lưu ngay trên máy):
python <SKILL_DIR>/scripts/dung.py nguon canh.txt the-chu.png ten-san-pham.mp4 --mute

# 2. Soát bản xuất cuối (bắt buộc):
python <SKILL_DIR>/scripts/soat.py ten-san-pham.mp4 canh.txt soat-canh.jpg soat-the.png

# 3. Đẩy thẳng thành dự án nháp trong CapCut Desktop (ghép sẵn nhạc tiktok.mp4 + thanh chữ kịch bản):
# (Chạy lệnh này với quyền ghi ngoài sandbox vào thư mục CapCut của máy)
python <SKILL_DIR>/scripts/tao_du_an_capcut.py ten-san-pham.mp4 loi-kich-ban.txt --name "RN-Ten-San-Pham"
```
Mở `soat-canh.jpg` (3 ô mỗi cảnh: đầu – giữa – cuối) và `soat-the.png` ra xem bằng mắt:
- Không cảnh nào bị nháy/dính khung của cảnh kế bên ở ô đầu hoặc ô cuối.
- Không sót tên tài khoản, logo, phụ đề kênh khác.
- Sản phẩm không bị cắt mất nhãn, không nằm quá cao bỏ trống giữa màn hình.
- Tiêu đề không đè mô tả, mô tả không tràn mép dưới khung xanh.
- Nếu có âm thanh: kiểm tra báo cáo `LUFS` (quanh `-14 LUFS`), không bị cắt cụt cuối câu.

Sai ở đâu sửa `canh.txt` hoặc thẻ chữ, dựng lại và soát lại đúng chỗ vừa sửa. Chỉ giao khi đã soát bản xuất cuối.

### Bước 8: Lưu về máy & Giao hàng
Lưu thẳng tệp MP4 và `loi-doc.md` ngay trên máy tính (trong thư mục dự án tại `d:\AFF\video-XX\`, không cần đẩy lên Google Drive), dẫn link tệp trên máy cho chủ kênh mở ngay, kèm tin nhắn trình bày gọn đúng cấu trúc `references/mau-giao-hang.md`. Luôn báo rõ: tổng số clip nguồn, tải được bao nhiêu, clip nào không dùng và vì sao.

---

## Thông số kỹ thuật cố định (tham chiếu)

- **Khung hình:** `1080×1920`, `30 fps`, `yuv420p`, `libx264 crf 20 preset slow`, `+faststart`, phóng hình `lanczos`.
- **Vùng video:** cửa sổ `1080×1230` đặt tại `y=0`, nền dưới `#D4F0EC`, phủ `assets/khung-linh.png` (rõ tới `y≈1085`, mờ hết ở `y≈1205`).
- **Thẻ chữ:** vùng `x 151–962`, `y 1257–1799`. Huy hiệu trái tim tâm `(175, 1283)`. Tiêu đề `#0F3FB5` (Liberation Serif Bold Italic, `39 px`, `x 270–950`, `y 1302`). Mô tả `#1C5560` (Inter Light Italic + emoji màu, `35 px`, `x 190–930`, `y 1402`).
- **Âm thanh (Chế độ A/B):** `AAC 128k 44.1kHz stereo`, chuẩn hóa tổng `-14 LUFS`, nhạc nền giảm còn `~14%` âm lượng dưới giọng đọc và nhỏ dần `0,8s` cuối video.

## Tệp tham khảo trong skill

- `references/phan-tich-4-video-mau.md`: giải phẫu chi tiết 4 video mẫu `@mua_do_tiem_em` (cấu trúc cảnh, tốc độ cắt, giọng đọc, thẻ chữ, kịch bản).
- `references/viet-loi.md`: quy tắc viết lời đọc (ưu tiên lời dùng chung, 3 tuyến kịch bản, chuẩn hóa chữ đọc TTS).
- `references/loi-da-gap.md`: tổng hợp lỗi đã bị chê từ v2 và bài học kỹ thuật v3.
- `references/mau-giao-hang.md`: mẫu tin nhắn giao hàng và file `loi-doc.md`.
- `references/vi-du-canh.txt`: mẫu file `canh.txt` chuẩn nhịp cắt động.
