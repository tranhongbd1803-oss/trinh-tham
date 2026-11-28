"""Tạo giọng đọc (VieNeu, giọng "Quỳnh Anh", nhanh x1.15), ghép thành một file tiếng
và xuất mốc thời gian cho phần hình.

Dấu {a}, {b}... trong lời là mốc để hình xuất hiện đúng lúc đọc tới chữ ngay sau nó.
Mốc được dò bằng cách cho máy nghe lại file tiếng (faster-whisper) rồi gióng với lời.

  pip install vieneu faster-whisper "onnxruntime<1.23"
  python build_audio.py
"""
import difflib, json, os, re, subprocess, sys, unicodedata, wave
import numpy as np

VOICE = "Quỳnh Anh"
SPEED = 1.15
TEMP = 0.9          # cao hơn mặc định một chút để giọng có lên xuống
FPS = 30
PAUSE_SENT, PAUSE_SEG = 0.20, 0.36   # tính trên tiếng gốc, trước khi tăng tốc

SEGS = [
    ("s1", "Cuối tháng 1 năm 2026, vàng thế giới lập đỉnh {a}năm nghìn sáu trăm mười một đô la một ao xơ. {b}Chỉ mười tháng sau, nó còn quanh {c}ba nghìn sáu trăm năm mươi đô. {d}Bốc hơi hơn một phần ba."),
    ("s2", "Ở Việt Nam, vàng miếng từng vượt {a}một trăm tám mươi tư triệu đồng một lượng. {b}Hôm nay, {c}một trăm ba mươi sáu triệu. {d}Ai mua một lượng ở đỉnh, giờ lỗ gần bằng {e}một chiếc xe máy."),
    ("s3", "Nếu đây là cổ phiếu, người ta đã bán tháo, đã thề không bao giờ quay lại. {b}Nhưng với vàng thì lạ lắm. {c}Bạn thử hỏi mẹ bạn xem có bán không. Mình đoán câu trả lời là: {a}Bán làm gì, để đấy."),
    ("s4", "Vậy tại sao một thứ {a}không đẻ ra lãi, {b}không trả cổ tức, {c}vừa rơi hơn ba mươi phần trăm, {d}mà người Việt vẫn không bỏ được?"),
    ("s5", "Trong video này, chúng ta sẽ đi từ {a}cái tủ quần áo của mẹ bạn, quay về {b}một buổi sáng tháng 9 năm 1985, ghé qua {c}nước Đức của một trăm năm trước, và kết thúc trong {d}hầm vàng của các ngân hàng trung ương."),
    ("s6", "Và bạn sẽ thấy: chuyện giữ vàng hóa ra không phải chuyện về vàng. {a}Nó là chuyện về trí nhớ."),
    ("c1", 2.4),
    ("s7", "Cùng nhìn vào một chỉ vàng, {x}hai thế hệ thấy hai thứ khác hẳn nhau. {a}Người trẻ thấy một tài sản nằm im. {b}Không sinh lời, {c}mua bán mất chênh lệch, {d}cất thì sợ trộm. {e}Bố mẹ thấy thứ duy nhất chưa từng phản bội mình."),
    ("s8", "{a}Cưới con, bố mẹ cho vàng. {b}Sinh cháu, ông bà cho vàng. {c}Và có một thời, người ta rao bán nhà không ghi giá bằng tiền, mà ghi bằng {d}cây vàng."),
    ("s9", "Chúng ta hay nghĩ đó là thói quen, là văn hóa. {b}Nhưng văn hóa không tự nhiên mà có. {a}Một dân tộc chỉ định giá ngôi nhà bằng kim loại khi họ không còn tin vào tờ tiền. {c}Và để hiểu vì sao, mình phải kể cho bạn nghe về một buổi sáng."),
    ("c2", 2.4),
    ("s10", "Sáng {a}14 tháng 9 năm 1985, người dân cả nước nghe {b}loa thông báo: {c}đổi tiền. {d}Mười đồng cũ lấy {e}một đồng mới."),
    ("s11", "Đây là một phần của cuộc tổng điều chỉnh {a}giá, {b}lương, {c}tiền. Mục tiêu là xóa bao cấp, đưa giá về sát thực tế. {d}Nhưng tiền được in ra nhiều hơn kế hoạch rất xa. Đến cuối năm 1985, lượng tiền lưu hành đã gấp {e}một phẩy bảy lần so với trước ngày đổi."),
    ("s12", "Và rồi giá cả bung ra. {a}Năm 1986, lạm phát ở Việt Nam lên khoảng {b}bảy trăm bảy mươi tư phần trăm."),
    ("s13", "Bạn hình dung thế này. {a}Tháng này bạn cất một khoản tiền đủ mua một tạ gạo. {b}Sang năm, cũng khoản đó, chỉ còn mua được {c}hơn chục cân. {d}Lương vừa tăng xong, vài tháng sau lại không đủ mua lương thực."),
    ("s14", "Trong cơn lốc đó, người ta nhận ra một điều. {a}Tờ tiền có thể bị đổi, bị mất giá. {b}Còn một chỉ vàng thì vẫn là một chỉ vàng."),
    ("s15", "Người sống qua buổi sáng ấy, hôm nay ở tuổi sáu mươi, bảy mươi. {c}Đó chính là bố mẹ, ông bà của chúng ta. Họ rút ra một bài học không sách nào dạy: {a}tiền có thể thành giấy sau một đêm. {d}Và họ mang bài học đó đi suốt bốn mươi năm. {b}Nhưng một ký ức có thật sự bám theo người ta lâu đến thế không? Có người đã đo."),
    ("end", 3.5),
]


def norm(w):
    w = unicodedata.normalize("NFC", w.lower())
    return re.sub(r"[^\w]", "", w)


def main():
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.makedirs("build/seg2", exist_ok=True)
    from vieneu import Vieneu
    tts = None
    sr = 48000
    chunks, scenes, t = [], [], 0.0
    for sid, body in SEGS:
        if isinstance(body, (int, float)):
            n = int(body * SPEED * sr)
            scenes.append({"id": sid, "t0": t, "t1": t + n / sr, "text": None})
            chunks.append(np.zeros(n, np.float32)); t += n / sr
            continue
        clean = re.sub(r"\{\w\}", "", body)
        cache = f"build/seg2/{sid}.npy"
        key = f"build/seg2/{sid}.txt"
        if os.path.exists(cache) and open(key, encoding="utf8").read() == clean + VOICE + str(TEMP):
            a = np.load(cache)
        else:
            tts = tts or Vieneu()
            parts = []
            for sent in re.findall(r"[^.!?]+[.!?]+", clean):
                x = np.asarray(tts.infer(sent.strip(), voice=VOICE, temperature=TEMP), dtype=np.float32).reshape(-1)
                nz = np.nonzero(np.abs(x) > 0.01)[0]
                x = x[max(0, nz[0] - int(0.03 * sr)): nz[-1] + int(0.08 * sr)] if len(nz) else x
                parts += [x, np.zeros(int(PAUSE_SENT * sr), np.float32)]
            a = np.concatenate(parts[:-1])
            np.save(cache, a); open(key, "w", encoding="utf8").write(clean + VOICE + str(TEMP))
            print(sid, round(len(a) / sr, 1), "s", flush=True)
        a = np.concatenate([a, np.zeros(int(PAUSE_SEG * sr), np.float32)])
        scenes.append({"id": sid, "t0": t, "t1": t + len(a) / sr, "text": body})
        chunks.append(a); t += len(a) / sr
    audio = np.concatenate(chunks)
    audio = audio / max(1e-6, np.max(np.abs(audio))) * 0.9
    with wave.open("build/voice_1x.wav", "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "build/voice_1x.wav", "-af", f"atempo={SPEED}", "build/voice_raw.wav"], check=True)

    # nghe lại để lấy thời điểm từng chữ
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "build/voice_raw.wav", "-ar", "16000", "-ac", "1", "build/voice_16k.wav"], check=True)
    with wave.open("build/voice_16k.wav") as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    segs, _ = model.transcribe(pcm, language="vi", word_timestamps=True, vad_filter=False)
    heard = [(norm(w.word), w.start) for s in segs for w in s.words if norm(w.word)]

    out = []
    for sc in scenes:
        s0, s1 = sc["t0"] / SPEED, sc["t1"] / SPEED
        marks = {}
        if sc["text"]:
            toks, mpos = [], {}
            for piece in re.split(r"(\{\w\})", sc["text"]):
                m = re.fullmatch(r"\{(\w)\}", piece)
                if m:
                    mpos[m.group(1)] = len(toks)
                else:
                    toks += [norm(x) for x in piece.split() if norm(x)]
            hw = [(w, ts) for w, ts in heard if s0 - 0.2 <= ts < s1]
            sm = difflib.SequenceMatcher(a=toks, b=[w for w, _ in hw], autojunk=False)
            pairs = [(blk.a + k, hw[blk.b + k][1]) for blk in sm.get_matching_blocks() for k in range(blk.size)]
            pairs = [(-1, s0)] + pairs + [(len(toks), s1 - PAUSE_SEG / SPEED)]
            for k, i in mpos.items():
                lo = max(p for p in pairs if p[0] <= i)
                hi = min(p for p in pairs if p[0] >= i)
                tt = lo[1] if hi[0] == lo[0] else lo[1] + (hi[1] - lo[1]) * (i - lo[0]) / (hi[0] - lo[0])
                marks[k] = round(max(0.0, tt - s0), 3)
            print(sc["id"], f"khớp {len(pairs) - 2}/{len(toks)} chữ", marks, flush=True)
        out.append({"id": sc["id"], "start": round(s0, 3), "end": round(s1, 3), "marks": marks})
    total = out[-1]["end"]
    json.dump({"fps": FPS, "duration": round(total, 3), "scenes": out}, open("build/timeline.json", "w"), ensure_ascii=False)
    open("build/timeline.js", "w").write("window.TL=" + json.dumps({"fps": FPS, "duration": round(total, 3), "scenes": out}, ensure_ascii=False) + ";")
    print("duration", round(total, 2))


if __name__ == "__main__":
    main()
