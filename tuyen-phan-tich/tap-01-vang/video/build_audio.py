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
    ("c1", "Chương một. Vàng trong tủ của mẹ."),
    ("s7", "Cùng nhìn vào một chỉ vàng, {x}hai thế hệ thấy hai thứ khác hẳn nhau. {a}Người trẻ thấy một tài sản nằm im. {b}Không sinh lời, {c}mua bán mất chênh lệch, {d}cất thì sợ trộm. {e}Bố mẹ thấy thứ duy nhất chưa từng phản bội mình."),
    ("s8", "{a}Cưới con, bố mẹ cho vàng. {b}Sinh cháu, ông bà cho vàng. {c}Và có một thời, người ta rao bán nhà không ghi giá bằng tiền, mà ghi bằng {d}cây vàng."),
    ("s9", "Chúng ta hay nghĩ đó là thói quen, là văn hóa. {b}Nhưng văn hóa không tự nhiên mà có. {a}Một dân tộc chỉ định giá ngôi nhà bằng kim loại khi họ không còn tin vào tờ tiền. {c}Và để hiểu vì sao, mình phải kể cho bạn nghe về một buổi sáng."),
    ("c2", "Chương hai. Buổi sáng mười bốn tháng chín, năm 1985."),
    ("s10", "Sáng {a}14 tháng 9 năm 1985, người dân cả nước nghe {b}loa thông báo: {c}đổi tiền. {d}Mười đồng cũ lấy {e}một đồng mới."),
    ("s11", "Đây là một phần của cuộc tổng điều chỉnh {a}giá, {b}lương, {c}tiền. Mục tiêu là xóa bao cấp, đưa giá về sát thực tế. {d}Nhưng tiền được in ra nhiều hơn kế hoạch rất xa. Đến cuối năm 1985, lượng tiền lưu hành đã gấp {e}một phẩy bảy lần so với trước ngày đổi."),
    ("s12", "Và rồi giá cả bung ra. {a}Năm 1986, lạm phát ở Việt Nam lên khoảng {b}bảy trăm bảy mươi tư phần trăm."),
    ("s13", "Bạn hình dung thế này. {a}Tháng này bạn cất một khoản tiền đủ mua một tạ gạo. {b}Sang năm, cũng khoản đó, chỉ còn mua được {c}hơn chục cân. {d}Lương vừa tăng xong, vài tháng sau lại không đủ mua lương thực."),
    ("s14", "Trong cơn lốc đó, người ta nhận ra một điều. {a}Tờ tiền có thể bị đổi, bị mất giá. {b}Còn một chỉ vàng thì vẫn là một chỉ vàng."),
    ("s15", "Người sống qua buổi sáng ấy, hôm nay ở tuổi sáu mươi, bảy mươi. {c}Đó chính là bố mẹ, ông bà của chúng ta. Họ rút ra một bài học không sách nào dạy: {a}tiền có thể thành giấy sau một đêm. {d}Và họ mang bài học đó đi suốt bốn mươi năm. {b}Nhưng một ký ức có thật sự bám theo người ta lâu đến thế không? Có người đã đo."),
    ("c3", "Chương ba. Vết hằn đo được."),
    ("s16", "Năm 2016, hai nhà kinh tế {a}Un-ri-cơ Man-men-đi-ơ và Xtê-phan Na-ghen công bố một nghiên cứu trên một tạp chí kinh tế hàng đầu, tên là: {b}Học từ trải nghiệm lạm phát."),
    ("s17", "Họ dùng dữ liệu khảo sát người tiêu dùng Mỹ qua hàng chục năm, và phát hiện một điều. {a}Khi dự đoán giá cả tương lai, con người không nhìn vào số liệu chung. {b}Họ nhìn vào những gì chính mình đã sống qua."),
    ("s18", "Đầu thập niên 1980, sau mười năm nước Mỹ lạm phát cao, {a}người dưới bốn mươi tuổi kỳ vọng lạm phát cao hơn {b}người trên sáu mươi, tới {c}hơn hai điểm phần trăm. {d}Cùng một nền kinh tế, cùng đọc một tờ báo. {e}Chỉ khác ở chỗ: với người trẻ, mười năm tồi tệ đó là gần như toàn bộ cuộc đời đi làm của họ."),
    ("s19", "Và vết hằn ấy phai rất chậm. {a}Trải nghiệm từ hai, ba mươi năm trước vẫn còn ảnh hưởng tới cách người ta nghĩ về đồng tiền."),
    ("s20", "Giờ bạn đặt nghiên cứu này cạnh buổi sáng năm 1985. {a}Người Mỹ chỉ trải qua lạm phát mười mấy phần trăm mà đã mang theo cả đời. {b}Bố mẹ chúng ta trải qua hơn bảy trăm phần trăm. {c}Vậy nên, cái tủ có vàng của mẹ không phải là mê tín. {d}Đó là một phản xạ sinh tồn, hoàn toàn hợp lý với những gì bà đã thấy."),
    ("s21", "Và không chỉ người Việt. {a}Năm 1923, nước Đức siêu lạm phát. Tới tháng 11, một đô la đổi được {b}bốn nghìn hai trăm tỷ mác. {c}Một trăm năm sau, khảo sát năm 2024 cho thấy gần {d}hai mươi tám triệu người Đức đang giữ hơn năm nghìn tấn vàng. {e}Lý do họ nêu nhiều nhất: chống lạm phát."),
    ("s22", "Hai dân tộc, hai châu lục, {a}cùng một vết sẹo, {b}cùng một cách chữa."),
    ("c4", "Chương bốn. Người mua vàng lớn nhất thế giới."),
    ("s23", "Đến đây bạn có thể nghĩ: ừ thì đó là chuyện của người già, của ký ức. {a}Nhưng mấy năm nay, người gom vàng hăng nhất thế giới lại là những tổ chức lạnh lùng và nhiều tiến sĩ kinh tế nhất: {b}các ngân hàng trung ương."),
    ("s24", "Tháng 2 năm 2022, sau khi chiến sự Ukraine nổ ra, {a}phương Tây đóng băng khoảng {b}ba trăm tỷ đô la dự trữ ngoại hối của Nga. {c}Tiền của một quốc gia, gửi ở nước ngoài, bị khóa sau một đêm."),
    ("s25", "Các ngân hàng trung ương khác nhìn thấy, và họ cũng rút ra bài học của riêng mình. {a}Trước đó, giai đoạn 2010 đến 2021, họ mua trung bình {b}bốn trăm bảy mươi ba tấn vàng mỗi năm. {c}Từ 2022, ba năm liền trên một nghìn tấn. {d}Năm 2025, giá cao kỷ lục, họ vẫn mua {e}tám trăm sáu mươi ba tấn."),
    ("s26", "Nghe có quen không? {a}Tài sản bằng giấy có thể bị người khác vô hiệu hóa. {b}Vàng nằm trong hầm của mình thì không. {c}Đó chính xác là logic của mẹ bạn năm 1985, chỉ khác ở quy mô."),
    ("s27", "Còn ở Việt Nam, năm 2025 người dân mua {a}ba mươi sáu phẩy một tấn vàng miếng, vàng nhẫn. Con số này giảm so với năm trước, {b}nhưng không phải vì hết muốn mua, mà vì không có hàng để mua. {c}Cũng năm đó, Nhà nước bỏ cơ chế độc quyền sản xuất vàng miếng sau hơn một thập kỷ. {d}Lượng vàng người dân đang giữ được ước tính bốn trăm đến năm trăm tấn, {e}dù thật ra không ai biết chính xác."),
    ("c5", "Chương năm. Mặt kia của vàng."),
    ("s28", "Nhưng nếu dừng ở đây thì video này thành quảng cáo cho tiệm vàng mất. {a}Mình phải kể nốt nửa còn lại."),
    ("s29", "Tháng 1 năm 1980, vàng lập đỉnh {a}tám trăm năm mươi đô la một ao xơ. {b}Ai mua ở đỉnh đó phải chờ tới năm 2008 mới thấy lại giá cũ. {c}Hai mươi tám năm. {d}Mà đó là chưa tính trượt giá."),
    ("s30", "Nên những người mua ở đỉnh hồi tháng 1 năm nay đang hỏi đúng câu hỏi ấy: {a}lần này mất bao lâu? {b}Câu trả lời trung thực là: không ai biết."),
    ("s31", "Điều lịch sử cho thấy là thế này. {a}Vàng làm rất tốt một việc: giữ giá trị qua những cú sốc lớn, khi đồng tiền hoặc hệ thống gặp chuyện. {b}Nhưng nó có thể đứng im, hoặc đi lùi suốt hàng chục năm khi thế giới yên ổn. {c}Nó giống bảo hiểm hơn là một cỗ máy làm giàu."),
    ("s32", "Và chính nghiên cứu ở chương ba cũng cảnh báo điều ngược lại: {a}ký ức không phải là dự báo. {b}Bố mẹ quá sợ lạm phát vì từng thấy bảy trăm bảy mươi tư phần trăm. {c}Còn thế hệ chỉ thấy vàng tăng suốt mấy năm vừa rồi thì lại dễ tin rằng vàng chỉ có lên. {d}Cả hai đều đang để một quãng đời của mình nói thay cho cả lịch sử."),
    ("s33", "Mình cũng phải nói rõ giới hạn của video này. {a}Nghiên cứu mình dẫn làm trên dữ liệu Mỹ. Mình mượn nó để soi chuyện Việt Nam, chứ chưa có ai đo chính xác vết hằn năm 1985 lên người Việt cả. {b}Và video này không khuyên bạn mua hay bán gì."),
    ("s34", "Điều mình muốn bạn mang về là một cách nhìn khác. {a}Lần tới thấy mẹ mở tủ, đếm lại mấy chỉ vàng dù giá đang rơi, bạn đừng vội nghĩ mẹ lạc hậu. {b}Mẹ không đầu tư. {c}Mẹ đang mua bảo hiểm cho một buổi sáng mà mẹ mong con mình không bao giờ phải thấy."),
    ("s35", "Còn bạn: nhà bạn có ai giữ vàng không, và người đó từng kể gì về hồi đổi tiền? {a}Kể mình nghe ở bình luận nhé."),
    ("end", 4.5),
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
        lead = int(1.0 * SPEED * sr) if sid.startswith("c") else 0   # chuyển chương: lặng 1 giây rồi mới đọc tên chương
        a = np.concatenate([np.zeros(lead, np.float32), a, np.zeros(int((PAUSE_SEG + (0.25 if lead else 0)) * sr), np.float32)])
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
