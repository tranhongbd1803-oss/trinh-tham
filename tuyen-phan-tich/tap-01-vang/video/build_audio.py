"""Tạo giọng đọc từng đoạn, ghép thành một file tiếng và xuất mốc thời gian cho phần hình.

Dấu {a}, {b}... trong lời là mốc để hình xuất hiện đúng lúc đọc tới chữ ngay sau nó.
"""
import asyncio, json, os, re, subprocess, wave
import numpy as np
import edge_tts
import edge_tts.communicate as cm

VOICE = "vi-VN-HoaiMyNeural"
RATE = "+8%"
FPS = 30
SR = 48000
GAP = 0.32  # khoảng nghỉ giữa hai đoạn lời

if os.path.exists("/root/.ccr/ca-bundle.crt"):
    cm._SSL_CTX.load_verify_locations("/root/.ccr/ca-bundle.crt")
PROXY = os.environ.get("HTTPS_PROXY")

SEGS = [
    ("s1", "Cuối tháng 1 năm 2026, vàng thế giới lập đỉnh {a}năm nghìn sáu trăm mười một đô la một ao xơ. {b}Chỉ mười tháng sau, nó còn quanh {c}ba nghìn sáu trăm năm mươi đô. {d}Bốc hơi hơn một phần ba."),
    ("s2", "Ở Việt Nam, vàng miếng từng vượt {a}một trăm tám mươi tư triệu đồng một lượng. {b}Hôm nay, {c}một trăm ba mươi sáu triệu. {d}Ai mua một lượng ở đỉnh, giờ lỗ gần bằng {e}một chiếc xe máy."),
    ("s3", "Nếu đây là cổ phiếu, người ta đã bán tháo, đã thề không bao giờ quay lại. Nhưng với vàng thì lạ lắm. Bạn thử hỏi mẹ bạn xem có bán không. Mình đoán câu trả lời là: {a}Bán làm gì, để đấy."),
    ("s4", "Vậy tại sao một thứ {a}không đẻ ra lãi, {b}không trả cổ tức, {c}vừa rơi hơn ba mươi phần trăm, {d}mà người Việt vẫn không bỏ được?"),
    ("s5", "Trong video này, chúng ta sẽ đi từ {a}cái tủ quần áo của mẹ bạn, quay về {b}một buổi sáng tháng 9 năm 1985, ghé qua {c}nước Đức của một trăm năm trước, và kết thúc trong {d}hầm vàng của các ngân hàng trung ương."),
    ("s6", "Và bạn sẽ thấy: chuyện giữ vàng hóa ra không phải chuyện về vàng. {a}Nó là chuyện về trí nhớ."),
    ("c1", 2.4),
    ("s7", "Cùng nhìn vào một chỉ vàng, {x}hai thế hệ thấy hai thứ khác hẳn nhau. {a}Người trẻ thấy một tài sản nằm im. {b}Không sinh lời, {c}mua bán mất chênh lệch, {d}cất thì sợ trộm. {e}Bố mẹ thấy thứ duy nhất chưa từng phản bội mình."),
    ("s8", "{a}Cưới con, bố mẹ cho vàng. {b}Sinh cháu, ông bà cho vàng. {c}Và có một thời, người ta rao bán nhà không ghi giá bằng tiền, mà ghi bằng {d}cây vàng."),
    ("s9", "Chúng ta hay nghĩ đó là thói quen, là văn hóa. Nhưng văn hóa không tự nhiên mà có. {a}Một dân tộc chỉ định giá ngôi nhà bằng kim loại khi họ không còn tin vào tờ tiền. Và để hiểu vì sao, mình phải kể cho bạn nghe về một buổi sáng."),
    ("c2", 2.4),
    ("s10", "Sáng {a}14 tháng 9 năm 1985, người dân cả nước nghe {b}loa thông báo: {c}đổi tiền. {d}Mười đồng cũ lấy {e}một đồng mới."),
    ("s11", "Đây là một phần của cuộc tổng điều chỉnh {a}giá, {b}lương, {c}tiền. Mục tiêu là xóa bao cấp, đưa giá về sát thực tế. {d}Nhưng tiền được in ra nhiều hơn kế hoạch rất xa. Đến cuối năm 1985, lượng tiền lưu hành đã gấp {e}một phẩy bảy lần so với trước ngày đổi."),
    ("s12", "Và rồi giá cả bung ra. {a}Năm 1986, lạm phát ở Việt Nam lên khoảng {b}bảy trăm bảy mươi tư phần trăm."),
    ("s13", "Bạn hình dung thế này. {a}Tháng này bạn cất một khoản tiền đủ mua một tạ gạo. {b}Sang năm, cũng khoản đó, chỉ còn mua được {c}hơn chục cân. {d}Lương vừa tăng xong, vài tháng sau lại không đủ mua lương thực."),
    ("s14", "Trong cơn lốc đó, người ta nhận ra một điều. {a}Tờ tiền có thể bị đổi, bị mất giá. {b}Còn một chỉ vàng thì vẫn là một chỉ vàng."),
    ("s15", "Người sống qua buổi sáng ấy, hôm nay ở tuổi sáu mươi, bảy mươi. Đó chính là bố mẹ, ông bà của chúng ta. Họ rút ra một bài học không sách nào dạy: {a}tiền có thể thành giấy sau một đêm. Và họ mang bài học đó đi suốt bốn mươi năm. {b}Nhưng một ký ức có thật sự bám theo người ta lâu đến thế không? Có người đã đo."),
    ("end", 3.5),
]


async def synth(text, path):
    for attempt in range(4):
        try:
            c = edge_tts.Communicate(text, VOICE, rate=RATE, boundary="WordBoundary", proxy=PROXY)
            bounds = []
            with open(path, "wb") as f:
                async for ch in c.stream():
                    if ch["type"] == "audio":
                        f.write(ch["data"])
                    else:
                        bounds.append((ch["offset"] / 1e7, ch["text"]))
            return bounds
        except Exception as e:  # mạng chập chờn thì thử lại
            print("retry", attempt, e)
            await asyncio.sleep(2 * (attempt + 1))
    raise SystemExit("TTS failed")


def read_wav(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def main():
    os.makedirs("build/seg", exist_ok=True)
    t = 0.0
    scenes, chunks = [], []
    for sid, body in SEGS:
        if isinstance(body, (int, float)):
            scenes.append({"id": sid, "start": round(t, 3), "end": round(t + body, 3), "marks": {}})
            chunks.append(np.zeros(int(body * SR), np.float32))
            t += body
            continue
        marks_pos, clean, last = {}, "", 0
        for m in re.finditer(r"\{(\w)\}", body):
            clean += body[last:m.start()]
            marks_pos[m.group(1)] = len(clean)
            last = m.end()
        clean += body[last:]
        mp3, wav = f"build/seg/{sid}.mp3", f"build/seg/{sid}.wav"
        meta = f"build/seg/{sid}.json"
        if os.path.exists(meta) and json.load(open(meta))["text"] == clean + RATE:
            bounds = json.load(open(meta))["bounds"]
        else:
            bounds = asyncio.run(synth(clean, mp3))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp3, "-ar", str(SR), "-ac", "1", wav], check=True)
            json.dump({"text": clean + RATE, "bounds": bounds}, open(meta, "w"), ensure_ascii=False)
        a = read_wav(wav)
        # cắt khoảng lặng đuôi
        nz = np.nonzero(np.abs(a) > 0.01)[0]
        a = a[: min(len(a), nz[-1] + int(0.12 * SR))]
        # gióng chữ → vị trí ký tự → thời điểm
        cur, timed = 0, []
        for off, w in bounds:
            i = clean.find(w, cur)
            if i < 0:
                i = cur
            timed.append((i, off))
            cur = i + len(w)
        marks = {}
        for k, pos in marks_pos.items():
            cand = [off for i, off in timed if i >= pos - 1]
            marks[k] = round(cand[0] if cand else len(a) / SR, 3)
        dur = len(a) / SR + GAP
        scenes.append({"id": sid, "start": round(t, 3), "end": round(t + dur, 3), "marks": marks})
        chunks.append(np.concatenate([a, np.zeros(int(GAP * SR), np.float32)]))
        t += dur
    audio = np.concatenate(chunks)
    with wave.open("build/voice_raw.wav", "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    # biên độ theo từng khung hình để nhép miệng
    n = int(np.ceil(len(audio) / SR * FPS))
    hop = SR // FPS
    env = [float(np.sqrt(np.mean(audio[i * hop:(i + 1) * hop] ** 2) + 1e-9)) for i in range(n)]
    mx = np.percentile(env, 95)
    env = [round(min(1.0, e / mx), 2) for e in env]
    json_tl = json.dumps({"fps": FPS, "duration": round(t, 3), "scenes": scenes, "env": env}, ensure_ascii=False)
    open("build/timeline.js", "w").write("window.TL=" + json_tl + ";")
    print("duration", round(t, 2), "s;", len(scenes), "scenes")
    for s in scenes:
        print(s["id"], s["start"], s["end"], s["marks"])


if __name__ == "__main__":
    main()
