# Quy trình dựng một video affiliate Tiệm Vui Vẻ

Đầu vào: 4–5 video nguồn chủ kênh gửi (thường 576×1024, tải từ TikTok), tên sản phẩm, và có/không cần giọng đọc.
Đầu ra: 1 video 1080×1920, kèm chú thích + hashtag gửi dạng chữ trong tin nhắn.

Công thức nội dung: xem `HUONG-DAN.md`. File này chỉ ghi cách làm kỹ thuật.

## 0. Chuẩn bị môi trường (một lần mỗi máy)
```
pip install vieneu faster-whisper       # giọng đọc + nghe lại để kiểm tra
# ffmpeg, node + playwright đã có sẵn trên môi trường đám mây
```
Lần đầu VieNeu tải mô hình từ huggingface.co. Nếu onnxruntime báo "External data path escapes model directory":
thay các symlink trong `~/.cache/huggingface/hub/models--*/snapshots/*` bằng file thật (cp -L), rồi chạy với `HF_HUB_OFFLINE=1`.

## 1. Xem video nguồn
- Lấy thời lượng, làm bảng khung hình (ffmpeg `fps=N/D,scale=150:-1,tile=10x1`) để biết cảnh nào ở giây nào.
- Cho faster-whisper nghe từng video: video nào chỉ có nhạc, video nào có người nói (để chọn nhạc nền khi không lồng tiếng).
- Ghi lại chỗ có chữ/tên tài khoản in sẵn và mặt người để né khi cắt.

## 2. Giọng đọc (nếu có)
```python
import sys; sys.path.insert(0, 'kenh-noi-dung/cong-cu')
import giong_vieneu as g
g.LANG_CAU, g.LANG_DOAN = 0.08, 0.25           # nói liền hơi
g.doc(loi_thoai, "Trúc Ly", "goc.wav", "goc.srt")
```
Rồi làm "thanh" và tăng tốc x1.15:
```
ffmpeg -i goc.wav -af "asetrate=48000*1.06,aresample=48000,atempo=1.15,equalizer=f=250:t=o:w=1:g=-2.5,equalizer=f=3800:t=o:w=1.4:g=2,highshelf=f=7000:g=3,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3dB,loudnorm=I=-14:TP=-1.5" giong.wav
```
Mốc thời gian từng câu trong video = mốc trong `goc.srt` chia cho (1.06 × 1.15), cộng 0,25 giây trễ đầu.
Không dùng tiếng cảm thán rời ("Ưm!", "Ôi,") và không dùng `[cười]`.

## 3. Khung
```
node khung.js --mau do-tet --tieu-de "DÒNG 1|DÒNG 2" --mo-ta "2–3 dòng mô tả" --ra khung.png
```
Nhãn cuối video "Bấm giỏ hàng góc trái": `khung/nhan-cta.png` (tạo lại bằng `node cong-cu/nhan_cta.js`).

## 4. Cắt cảnh
Mỗi đoạn: phóng lên 1080×1920, cắt cửa sổ 1080×1230 (lệch dọc `y` chọn theo clip để giấu chữ gốc), tăng nhẹ màu và nét.
```
ffmpeg -nostdin -ss BAT_DAU -t DAI -i nguon.mp4 -an -vf "scale=1080:1920:flags=lanczos,crop=1080:1230:0:Y,eq=saturation=1.1:contrast=1.04,unsharp=5:5:0.6,fps=30,setsar=1,format=yuv420p" -c:v libx264 -preset fast -crf 18 segNN.mp4
```
12–15 đoạn, mỗi đoạn 2–3 giây, xếp khớp nội dung từng câu lời. Nối bằng concat (`-f concat -safe 0 -i ds.txt -c copy nen.mp4`).
Luôn dùng `-nostdin` khi gọi ffmpeg trong vòng lặp đọc file.

## 5. Ghép
Nền màu đỏ đậm → video cắt đặt ở trên cùng → phủ khung → nhãn CTA hiện 3–4 giây cuối → âm thanh.
```
ffmpeg -nostdin -f lavfi -i "color=c=0x8f0d22:s=1080x1920:r=30" -i nen.mp4 -i khung.png -i giong.wav -i sfx.wav -loop 1 -i khung/nhan-cta.png \
 -filter_complex "[0:v][1:v]overlay=0:0:shortest=1[b];[b][2:v]overlay=0:0[c];[5:v]format=rgba,fade=t=in:st=T_CTA:d=0.3:alpha=1[n];[c][n]overlay=0:0:enable='gte(t,T_CTA)'[v];[3:a]adelay=250:all=1,pan=stereo|c0=c0|c1=c0,apad=pad_dur=2[g];[g][4:a]amix=inputs=2:duration=shortest:normalize=0,alimiter=limit=0.9[a]" \
 -map "[v]" -map "[a]" -t TONG -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -c:a aac -ar 44100 -b:a 192k -movflags +faststart ra.mp4
```
- **Đồ ăn:** `sfx.wav` là tiếng ăn trong `am-thanh/` (nhai nhẹ làm nền mức −27 LUFS ở đoạn xé–nhai–chấm; tiếng cắn, mở lon, rót, cụng ly đặt đúng chữ bằng `adelay`).
- **Không lồng tiếng:** bỏ giọng, lấy nhạc của một video nguồn chỉ có nhạc (`loudnorm=I=-14`, mờ dần 1,4 giây cuối); giữ tốc độ bình thường.
- **Có lồng tiếng, không phải đồ ăn:** nhạc của video nguồn hạ xuống −27 LUFS làm nền.

## 6. Kiểm tra trước khi gửi
- So độ dài luồng hình và luồng tiếng (`ffprobe -show_entries stream=codec_type,duration`).
- Cho faster-whisper nghe 9 giây cuối để chắc câu chốt không bị cụt.
- Soi dải khung hình: không còn chữ lạ ở mép trên, không lộ tên tài khoản gốc.
- Gửi kèm 2–3 chú thích và bộ hashtag ngay trong tin nhắn.
- Nhắc chủ kênh: cảnh quay và nhạc là của video người khác (rủi ro bản quyền, TikTok có thể tắt tiếng).

## Video đã làm
| Sản phẩm | Kiểu | Độ dài |
|---|---|---|
| Thịt trâu gác bếp | giọng Trúc Ly x1.15 + tiếng ăn | 38,6 s |
| Khay mứt Tết 6 ngăn | không lồng tiếng, nhạc nguồn | 33,6 s |
| Bao lì xì Tết mini | giọng Trúc Ly x1.15 + nhạc nguồn nền | 25,6 s |
| Dầu sáp ong dầu thông đánh bóng đồ gỗ | giọng Trúc Ly x1.15, lời chủ kênh đưa, không nhạc (cả 4 nguồn đều có người nói) | 35,6 s |
| Khăn choàng len thổ cẩm | giọng Trúc Ly x1.15, khung đỏ Tết, không nhạc (chủ kênh tự thêm), ưu tiên cảnh quay sau lưng | 22,2 s |
| Bao lì xì cánh tay đưa tiền | 2 câu thoại đầu (5 s) + nhạc Tết của video nguồn: nhỏ khi nói, to dần sau đó | 20,2 s |
| Bao lì xì 3D | hook 2 câu (6,5 s) + nhạc Tết của video nguồn nhỏ rồi to | 22,2 s |
| Set quà Noel TUHU (2 bản: cận sản phẩm / mở bằng KOL) | hook 2 câu + nhạc của video nguồn nhỏ rồi to | 21,5 s và 22,4 s |
| Cơm cháy siêu chà bông | giọng Trúc Ly x1.15 + tiếng giòn lúc bẻ, không nhạc; nguồn là clip AI; bỏ cảnh múc thìa (chủ kênh chê lộ AI) | 14 s |
| Khăn choàng thổ cẩm – 2 bản nhân bản (đơn đầu tiên của kênh, 29/11/2026) | giọng đủ bài, hook khác, không nhạc | 21,9 s và 22,3 s |
| Kẹo dừa non cuộn bánh tráng vị lá dứa | giọng Trúc Ly x1.15 đủ bài, không nhạc; nguồn 4 clip AI 8 s (mỗi clip 2 cảnh, cắt ở giây ~3,8) | 15,9 s |
| Combo bánh tráng phơi sương full topping (Catsky) | giọng Trúc Ly x1.15 đủ bài, không nhạc; chỉ dùng 2 nguồn quay tay, bỏ 3 nguồn lộ mặt; bản 2 mỗi câu một cảnh | 25,9 s |
| Me dốt sấy dẻo muối ớt | giọng Trúc Ly x1.15 đủ bài, không nhạc; bỏ nguồn lộ mặt | 16,7 s |
| Mực cán tẩm gia vị Nha Trang | giọng đủ bài, mỗi câu một cảnh, có cảnh KOL ăn (chủ kênh yêu cầu), không nhạc | 22,8 s |
| Táo đỏ Tân Cương (Wakamono) | giọng đủ bài, mỗi câu một cảnh: sản phẩm → người ăn (già, trẻ) → cận chi tiết; nguồn lấy từ Drive | 25,5 s |
| Cơm cháy đáy nồi siêu chà bông (cảnh thật, nguồn Drive) | giọng đủ bài, hook "sao đắt vẫn mua", sản phẩm → người ăn → cận chi tiết | 25,2 s |

Ghi chú: nếu faster-whisper báo `open() got an unexpected keyword argument 'metadata_errors'` (lệch phiên bản PyAV), giải mã tiếng bằng ffmpeg ra mảng numpy 16 kHz rồi đưa mảng vào `transcribe()`.

Ghi chú: tiêu đề dài trên 20 ký tự một dòng thì thêm `--co 54` cho khỏi rớt thành 3 dòng. Không ghép nhạc nền vào video (chủ kênh tự thêm trong TikTok, chốt 29/11/2026); không tải nhạc có bản quyền.
Ghi chú: `loudnorm` đẩy tiếng lên 192 kHz, nếu không ép `-ar 44100` thì file ra AAC 96 kHz — điện thoại/TikTok có thể không nhận (chủ kênh báo không đăng được, 29/11/2026). Luôn kiểm tra `sample_rate` của file cuối là 44100 hoặc 48000.

## Kiểu "thoại ngắn + nhạc" (chủ kênh yêu cầu 29/11/2026)
Giọng chỉ nói 1–2 câu đầu, phần sau để nhạc. Nhạc lấy từ một video nguồn chỉ có nhạc/bài hát; chuẩn hoá −14 LUFS rồi hạ còn 0,2 lần trong lúc có giọng, tăng dần về 1 trong 0,8 giây sau khi hết giọng (E = độ dài giọng + 0,45), mờ dần 1,2 giây cuối:
```
ffmpeg -i nguon.mp4 -vn -af "loudnorm=I=-14:TP=-1.5,volume='if(lt(t,E),0.2,if(lt(t,E+0.8),0.2+0.8*(t-E)/0.8,1))':eval=frame,afade=t=out:st=T-1.2:d=1.2" -ar 48000 -ac 2 nhac.wav
```
Trộn với giọng bằng `amix=inputs=2:duration=first:normalize=0` (giọng `apad=whole_dur=T`). Nhãn CTA hiện 4 giây cuối. Nếu chủ kênh nói tự ghép nhạc thì bỏ nhạc, chỉ để giọng.

Ghi chú: video nguồn hay có chữ mờ tên shop gốc (kiểu "Tiktok Shop …") đổi vị trí theo cảnh. Trước khi gửi, trích vài khung của từng đoạn, tăng tương phản (`eq=contrast=1.3`) để soi, rồi chỉnh `Y` cho chữ rơi ra ngoài cửa sổ cắt hoặc xuống dưới thẻ chữ (y ≥ 1220 của khung).

Ghi chú: nguồn nào đóng dấu "no reup" (chủ video cấm đăng lại) thì **không dùng** cả hình lẫn nhạc của nguồn đó, và báo cho chủ kênh. Chữ chú thích của video gốc thường nằm ở y ≈ 25–35% khung; cảnh cận sản phẩm cắt `Y=640` là né được phần lớn, nhưng vẫn phải soi lại từng đoạn.

Ghi chú: `cong-cu/dung_ban.sh` nhận `none` ở tham số nhạc để xuất bản chỉ có giọng (mặc định từ 29/11/2026).

Ghi chú: dựng kiểu "mỗi câu một cảnh" bằng `cong-cu/cat_theo_cau.py` (đọc `goc.srt` + `canh.txt` gồm các dòng `nguồn giây_bắt_đầu Y`, tự tính độ dài cảnh theo câu) và `cong-cu/ghep_theo_cau.sh <file_ra>`; chạy trong thư mục có `goc.srt`, `giong.wav`, `khung.png`, nguồn ở `../src/`.

Ghi chú: chủ kênh có thể gửi link thư mục Google Drive (phải bật "Bất kỳ ai có đường liên kết"). Lấy id file bằng công cụ Drive (search_files với parentId), rồi tải bằng `curl -L "https://drive.usercontent.google.com/download?id=<ID>&export=download&confirm=t"`; môi trường đã mở `drive.google.com` và `drive.usercontent.google.com`. Nếu file tải về là trang HTML "Sign-in" thì thư mục chưa bật chia sẻ.
