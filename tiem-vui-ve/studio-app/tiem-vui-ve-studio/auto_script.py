"""Tu dong nghe tat ca clip nguon (faster-whisper), phat hien 'LOI DUNG CHUNG' (cau mo / bai loi
duoc >= 2 clip cung su dung), chat loc y ban hang lap lai nhieu nhat, tu loai bo loi hua qua da /
qua tang chua kiem chung, va soan tron bo:
  - Loi doc Affiliate lien 1 khoi (giong ke Tiem Vui Ve, ~140-175 chu ~ 25-30s)
  - 3 Phuong an cau mo (Hook) de chon 1 cham
  - Tieu de The Xanh (2 dong <= 28 ky tu) + Mo ta The Xanh
  - Chu thich + 8 Hashtag
  - Danh sach muc 'Can xac nhan truoc khi dang'
  - Ban chep loi chi tiet cua tung clip nguon!
"""
import difflib
import base64
import gc
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request

try:
    import runtime_guard as _rg
except ImportError:
    _rg = None

try:
    import security_store as _ss
except ImportError:
    _ss = None

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

_WHISPER_MODEL = None
_WHISPER_LOCK = threading.Lock()
_WHISPER_IDLE_TIMER = None
WHISPER_IDLE_UNLOAD_SEC = 180.0

_CACHE_LOCK = threading.Lock()
_TRANSCRIPT_CACHE = {}  # (abs_path, size, mtime_ns, hint_low, max_seconds) -> str
_GEMINI_CACHE = {}      # prompt_sha256 -> dict
_VISION_CACHE = {}      # (frame_sha256, hint) -> grounded visual product info

HALLUCINATION_PATTERNS = [
    r"hãy\s+subscribe",
    r"đăng\s+ký\s+kênh",
    r"nhấn\s+chuông",
    r"cảm\s+ơn\s+các\s+bạn\s+đã\s+xem",
    r"phụ\s+đề\s+bởi",
    r"amara\.org",
    r"thank\s+you\s+for\s+watching",
]

VISUAL_FILLER_PATTERNS = [
    r"\bnhìn\s+(nè|này|kìa|gần)\b",
    r"\bcoi\s+(nè|này)\b",
    r"\bxoay\s+(ngang|lại)\b",
    r"\bquay\s+(gần|lại)\b",
    r"\bthấy\s+chưa\b",
]

STOPWORDS_VI = {
    "là", "và", "của", "có", "cho", "trong", "này", "đó", "với", "được", "một", "những",
    "các", "mấy", "bà", "chị", "em", "anh", "tôi", "tui", "mình", "nha", "nhé", "nè", "ạ",
    "thì", "mà", "khi", "như", "vậy", "thôi", "luôn", "rất", "lắm", "nữa", "cũng", "đang",
    "đã", "sẽ", "không", "hay", "hoặc", "để", "vào", "ra", "lên", "xuống", "đi", "lại",
}


def _redact(msg: str, api_key: str = "") -> str:
    if _ss is not None:
        return _ss.redact_secrets(msg, api_key)
    out = str(msg or "")
    if api_key and len(api_key.strip()) >= 8:
        out = out.replace(api_key.strip(), "[REDACTED_KEY]")
    return out


def _schedule_whisper_idle_unload() -> None:
    global _WHISPER_IDLE_TIMER
    if _WHISPER_IDLE_TIMER is not None:
        _WHISPER_IDLE_TIMER.cancel()
    t = threading.Timer(WHISPER_IDLE_UNLOAD_SEC, unload_whisper_model)
    t.daemon = True
    t.start()
    _WHISPER_IDLE_TIMER = t


def unload_whisper_model() -> None:
    """Giai phong mo hinh Whisper khoi RAM (~260MB) khi khong su dung hoac truoc khi render FFmpeg."""
    global _WHISPER_MODEL, _WHISPER_IDLE_TIMER
    with _WHISPER_LOCK:
        if _WHISPER_IDLE_TIMER is not None:
            _WHISPER_IDLE_TIMER.cancel()
            _WHISPER_IDLE_TIMER = None
        if _WHISPER_MODEL is not None:
            _WHISPER_MODEL = None
            gc.collect()


def evict_session_cache(path_prefix: str) -> None:
    norm_pref = str(Path(path_prefix).resolve()).lower()
    with _CACHE_LOCK:
        dead = [k for k in _TRANSCRIPT_CACHE if k[0].lower().startswith(norm_pref)]
        for k in dead:
            _TRANSCRIPT_CACHE.pop(k, None)


def get_whisper_model():
    """Nap duy nhat 1 instance Whisper Small INT8 (khoa luong an toan, uu tien cache offline khong cho mang)."""
    global _WHISPER_MODEL
    with _WHISPER_LOCK:
        if _WHISPER_MODEL is None:
            from faster_whisper import WhisperModel
            # 6 luong tren CPU 8 luong (nhanh hon 4 luong ~22-27% tren i7-1165G7 ma van chua 2 luong cho he dieu hanh)
            cores = os.cpu_count() or 4
            cpu_thr = max(2, min(6, cores - 2)) if cores >= 4 else max(1, cores)
            try:
                _WHISPER_MODEL = WhisperModel(
                    "small",
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=cpu_thr,
                    num_workers=1,
                    local_files_only=True,
                )
            except Exception:
                _WHISPER_MODEL = WhisperModel(
                    "small",
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=cpu_thr,
                    num_workers=1,
                    local_files_only=False,
                )
        _schedule_whisper_idle_unload()
        return _WHISPER_MODEL


WHISPER_VI_FIXES = [
    (r"\b1\s+khủ\b", "một hũ"),
    (r"\bmột\s+khủ\b", "một hũ"),
    (r"\bkhủ\b", "hũ"),
    (r"\bchất\s+bà\s+hoảng\b", "chất bảo quản"),
    (r"\bmàu\s+thuộc\s+phẩm\b", "màu thực phẩm"),
    (r"\bcủa\s+hồng\b", "cổ họng"),
    (r"\bcủa\s+hộng\b", "cổ họng"),
    (r"\bhô\s+rác\s+ở\s+cổ\b", "khô rát ở cổ"),
    (r"\bdụ\s+ấm\s+cho\s+cô\s+thể\b", "giữ ấm cho cơ thể"),
    (r"\b10\s+lớn\s+tuổi\b", "người lớn tuổi"),
    (r"\b1-2\s+mũi\b", "một đến hai muỗng"),
    (r"\brác\s+hồng\b", "rát họng"),
    (r"\brác\s+họng\b", "rát họng"),
    (r"\bhác\s+sì\b", "hắt xì"),
    (r"\bsố\s+mũi\b", "sổ mũi"),
    (r"\bphan\s+1\b", "pha một"),
    (r"\b1\s+đến\s+2\s+mũi\b", "một đến hai muỗng"),
    (r"\bmật\s+ô\b", "mật ong"),
    (r"\btắc\s+gương\b", "tắc gừng"),
    (r"\bdòng\s+nói\b", "giọng nói"),
    (r"\bnước\s+ám\b", "nước ấm"),
]


def clean_whisper_vi_text(text: str) -> str:
    t = text
    for pat, rep in WHISPER_VI_FIXES:
        t = re.sub(pat, rep, t, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", t).strip()


def is_hallucination(text: str) -> bool:
    low = text.lower().strip()
    if len(low) < 6:
        return True
    for pat in HALLUCINATION_PATTERNS:
        if re.search(pat, low):
            return True
    vi_chars = len(re.findall(r"[àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]", low))
    words = low.split()
    if len(words) >= 6 and vi_chars == 0:
        return True
    return False


def _extract_pcm16k(path: str, max_seconds: int) -> bytes:
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error",
        "-t", str(max_seconds), "-i", str(path),
        "-ac", "1", "-ar", "16000", "-f", "s16le", "-",
    ]
    if _rg is not None:
        cp = _rg.run_subproc(cmd, timeout=45.0, check=False, text=False)
        return cp.stdout if cp.returncode == 0 else b""
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    cp = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=45.0, check=False, creationflags=creationflags)
    return cp.stdout if cp.returncode == 0 else b""


def transcribe_clip_detailed(path: str, product_hint: str = "", max_seconds: int = 15) -> dict:
    """Chep loi kem moc thoi gian (start, end, text) cho tung doan de auto_cutter khop hinh anh voi loi thoai."""
    import numpy as np

    p_obj = Path(path).resolve()
    st = p_obj.stat()
    hint_key = (product_hint or "").strip().lower()
    cache_key = (str(p_obj), st.st_size, st.st_mtime_ns, hint_key, int(max_seconds))

    with _CACHE_LOCK:
        if cache_key in _TRANSCRIPT_CACHE:
            cached_val = _TRANSCRIPT_CACHE[cache_key]
            if isinstance(cached_val, dict):
                return {"text": cached_val["text"], "segments": list(cached_val["segments"])}
            return {"text": str(cached_val), "segments": []}

    try:
        raw = _extract_pcm16k(str(p_obj), max_seconds)
    except Exception:
        raw = b""

    if not raw or len(raw) < 3200:
        empty_res = {"text": "", "segments": []}
        with _CACHE_LOCK:
            _TRANSCRIPT_CACHE[cache_key] = empty_res
        return empty_res

    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    del raw

    init_prompt = (
        f"Review sản phẩm TikTok Shop tiếng Việt chuẩn chính tả{': ' + product_hint if product_hint else ''}. "
        "Mấy bà, chị em, giỏ hàng góc trái, chất lượng, thiết kế, thành phần tự nhiên, không chất bảo quản, màu thực phẩm."
    )
    parts = []
    timed_segs = []
    try:
        model = get_whisper_model()
        with _WHISPER_LOCK:
            segs, _ = model.transcribe(audio, language="vi", beam_size=4, vad_filter=True, initial_prompt=init_prompt)
            for s in segs:
                if _rg is not None:
                    _rg.check_job_cancelled()
                if getattr(s, "no_speech_prob", 0.0) > 0.68:
                    continue
                t = clean_whisper_vi_text(s.text.strip())
                if t and not is_hallucination(t):
                    parts.append(t)
                    timed_segs.append({
                        "start": round(float(getattr(s, "start", 0.0)), 2),
                        "end": round(float(getattr(s, "end", 0.0)), 2),
                        "text": t,
                    })
            _schedule_whisper_idle_unload()
    except Exception:
        return {"text": "", "segments": []}
    finally:
        del audio

    full = re.sub(r"\s+", " ", " ".join(parts)).strip()
    result_text = full if len(full.split()) >= 8 else ""
    res_obj = {"text": result_text, "segments": timed_segs if result_text else []}
    with _CACHE_LOCK:
        if len(_TRANSCRIPT_CACHE) > 128:
            _TRANSCRIPT_CACHE.clear()
        _TRANSCRIPT_CACHE[cache_key] = res_obj
    return {"text": res_obj["text"], "segments": list(res_obj["segments"])}


def transcribe_single_clip(path: str, product_hint: str = "", max_seconds: int = 15) -> str:
    return transcribe_clip_detailed(path, product_hint=product_hint, max_seconds=max_seconds)["text"]


def get_cached_timed_transcripts(clips: list, product_hint: str = "") -> dict:
    """Lay nhanh cac moc thoi gian loi thoai da cache trong phien ma khong can nap lai Whisper."""
    out = {}
    hint_key = (product_hint or "").strip().lower()
    with _CACHE_LOCK:
        for c in clips:
            try:
                p_obj = Path(c["path"]).resolve()
                st = p_obj.stat()
                for k, v in _TRANSCRIPT_CACHE.items():
                    if k[0] == str(p_obj) and k[1] == st.st_size and k[2] == st.st_mtime_ns:
                        if isinstance(v, dict) and v.get("segments"):
                            out[c["path"]] = list(v["segments"])
                            if k[3] == hint_key:
                                break
            except Exception:
                continue
    return out


def _capture_best_product_frame(clips: list) -> tuple:
    """Pick one sharp, normally exposed frame and return (jpeg_bytes, source_name, timestamp)."""
    import cv2

    best = None
    for c in clips:
        path = str(c.get("path") or "")
        if not path or not Path(path).is_file():
            continue
        cap = cv2.VideoCapture(path)
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            count = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
            dur = count / fps if fps > 0 and count > 0 else 0.0
            if dur <= 0.2:
                continue
            for ratio in (0.18, 0.32, 0.48, 0.64, 0.80):
                ts = max(0.05, min(dur - 0.05, dur * ratio))
                cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000.0)
                ok, frame = cap.read()
                if not ok or frame is None or frame.size == 0:
                    continue
                h, w = frame.shape[:2]
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                mean = float(gray.mean())
                sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                center = gray[h // 5: h * 4 // 5, w // 6: w * 5 // 6]
                detail = float(center.std()) if center.size else 0.0
                score = sharp + detail * 4.0 - abs(mean - 128.0) * 0.7
                if best is None or score > best[0]:
                    if w > 1280:
                        frame = cv2.resize(frame, (1280, max(2, int(h * 1280 / w))), interpolation=cv2.INTER_AREA)
                    enc_ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
                    if enc_ok:
                        best = (score, encoded.tobytes(), c.get("name") or Path(path).name, ts)
        finally:
            cap.release()
    if best is None:
        raise ValueError("Không chụp được khung hình rõ từ các clip để Gemini nhận diện sản phẩm.")
    return best[1], best[2], best[3]


def identify_product_with_gemini_vision(clips: list, api_key: str, product_hint: str = "") -> dict:
    """Use exactly one best video frame to identify a silent/music-only product clip."""
    clean_key = (api_key or "").strip()
    if not clean_key:
        raise ValueError("Clip chỉ có nhạc nên cần API Gemini để nhận diện sản phẩm từ hình ảnh.")

    jpeg_bytes, source_name, timestamp = _capture_best_product_frame(clips)
    frame_sig = hashlib.sha256(jpeg_bytes).hexdigest()
    hint = (product_hint or "").strip()
    cache_key = (frame_sig, hint.lower())
    with _CACHE_LOCK:
        if cache_key in _VISION_CACHE:
            return dict(_VISION_CACHE[cache_key])

    prompt = (
        "Bạn đang xem một khung hình chụp từ video bán hàng TikTok chỉ có nhạc. "
        "Hãy nhận diện đúng sản phẩm chính để biên kịch viết lời review. Chỉ mô tả những gì nhìn thấy rõ; "
        "không bịa thương hiệu, vật liệu, kích thước, số lượng, công dụng y tế, giá hoặc khuyến mãi. "
        + (f"Tên người dùng gợi ý (chỉ dùng nếu phù hợp hình): {hint}. " if hint else "") +
        "Trả về JSON thuần gồm: product_name (tên hàng cụ thể, ngắn gọn), visual_description "
        "(2-4 câu về hình dáng/cách dùng hoặc đặc điểm thấy rõ), confidence (high/medium/low)."
    )
    body = {
        "contents": [{"parts": [
            {"text": prompt},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(jpeg_bytes).decode("ascii")}},
        ]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.15},
    }
    payload = json.dumps(body).encode("utf-8")
    last_err = None
    for model_name in ("gemini-3.5-flash", "gemini-flash-latest", "gemini-3.5-flash-lite"):
        try:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
                data=payload,
                headers={"Content-Type": "application/json", "x-goog-api-key": clean_key},
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            txt = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.IGNORECASE)
            obj = json.loads(txt)
            product_name = re.sub(r"\s+", " ", str(obj.get("product_name") or "")).strip()
            visual_desc = re.sub(r"\s+", " ", str(obj.get("visual_description") or "")).strip()
            if len(product_name) < 3 or len(visual_desc.split()) < 5:
                raise ValueError("Gemini chưa nhận diện đủ rõ sản phẩm trong khung hình.")
            result = {
                "product_name": product_name[:120],
                "visual_description": visual_desc[:900],
                "confidence": str(obj.get("confidence") or "medium").lower(),
                "source_name": source_name,
                "timestamp": round(timestamp, 2),
            }
            with _CACHE_LOCK:
                if len(_VISION_CACHE) > 32:
                    _VISION_CACHE.clear()
                _VISION_CACHE[cache_key] = dict(result)
            return result
        except urllib.error.HTTPError as he:
            if he.code in (401, 403):
                raise RuntimeError("Gemini API Key không hợp lệ hoặc bị từ chối quyền truy cập.")
            last_err = f"HTTP {he.code}"
            if he.code == 429:
                time.sleep(1.0)
        except Exception as exc:
            last_err = _redact(str(exc), clean_key)
    raise RuntimeError(f"Gemini không nhận diện được sản phẩm từ ảnh ({_redact(str(last_err), clean_key)}).")


def norm_for_compare(text: str) -> str:
    t = text.lower()
    for p in ["mấy vợ", "các bác", "mấy chị", "chị em", "mọi người", "cả nhà", "mấy bà", "anh chị"]:
        t = t.replace(p, "")
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def similarity(a: str, b: str) -> float:
    na, nb = norm_for_compare(a), norm_for_compare(b)
    if not na or not nb:
        return 0.0
    seq_r = difflib.SequenceMatcher(None, na, nb).ratio()
    sa, sb = set(na.split()), set(nb.split())
    jac_r = len(sa & sb) / max(1, len(sa | sb))
    return 0.6 * seq_r + 0.4 * jac_r


def split_sentences(text: str) -> list:
    raw = re.split(r"(?<=[.!?…])\s+", text)
    out = []
    for s in raw:
        s = s.strip(" ,;:-")
        if not s:
            continue
        words = s.split()
        if len(words) > 36 and "," in s:
            sub_parts = [p.strip() for p in s.split(",") if p.strip()]
            buf = ""
            for sp in sub_parts:
                cand = f"{buf}, {sp}".strip(", ") if buf else sp
                if len(cand.split()) <= 26:
                    buf = cand
                else:
                    if buf:
                        out.append(buf)
                    buf = sp
            if buf:
                out.append(buf)
        else:
            out.append(s)
    valid = [s for s in out if len(s.split()) >= 6]
    if not valid and text.strip():
        valid = [text.strip()]
    return valid


def adapt_pronouns_to_channel(text: str) -> str:
    """Doi xung ho cua nguoi khac sang giong ke cua kenh Tiem Vui Ve: nguoi mua tu ke ("minh"), goi khan gia la "mong nguoi"/"ca nha"."""
    t = text
    replacements = [
        (r"\bmấy\s+con\s+vợ\b", "mọi người"),
        (r"\bmấy\s+vợ\b", "mọi người"),
        (r"\bmấy\s+bà\b", "mọi người"),
        (r"\bcác\s+bác\b", "mọi người"),
        (r"\bmấy\s+chị\s+ơi\b", "mọi người ơi"),
        (r"\bmấy\s+chị\b", "mọi người"),
        (r"\bnhà\s+tui\b", "nhà mình"),
        (r"\bnhà\s+tôi\b", "nhà mình"),
        (r"\bcho\s+tui\b", "cho mình"),
        (r"\bcho\s+tôi\b", "cho mình"),
        (r"\bcủa\s+tui\b", "của mình"),
        (r"\bcủa\s+tôi\b", "của mình"),
        (r"\btui\b", "mình"),
        (r"\btôi\b", "mình"),
        (r"\bạ\b", "nha"),
    ]
    for pat, rep in replacements:
        t = re.sub(pat, rep, t, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip()
    if t:
        t = t[0].upper() + t[1:]
    return t


def _stable_pick(seed: str, choices: list) -> str:
    """Chon bien the on dinh theo san pham, tranh moi video cung mot cau khuon."""
    if not choices:
        return ""
    norm_seed = re.sub(r"\s+", " ", (seed or "tiem-vui-ve").strip().lower())
    digest = hashlib.sha256(norm_seed.encode("utf-8")).digest()
    return choices[int.from_bytes(digest[:4], "big") % len(choices)]


def _audience_for_product(product_name: str) -> str:
    return _stable_pick(product_name + "|audience", [
        "cả nhà", "mọi người", "anh chị em", "các anh các chị",
    ])


def _deal_phrase_for_product(product_name: str) -> str:
    return _stable_pick(product_name + "|deal", [
        "đang có deal khá hời", "giá đang ngon", "đợt này săn được giá hời",
        "đang có ưu đãi ổn áp", "mức giá hiện tại khá dễ xuống tiền",
        "đang có deal đáng để nghía", "giá lúc này đang vừa túi tiền",
    ])


def _ensure_price_time_disclaimer(text: str) -> str:
    """Neu loi doc co nhac gia/deal thi bat buoc noi ro co the doi theo thoi diem."""
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return clean
    has_price = bool(re.search(
        r"\b(giá|deal|ưu đãi|khuyến mãi|giảm giá|trợ giá|vừa túi tiền|dễ xuống tiền)\b",
        clean,
        flags=re.IGNORECASE,
    ))
    has_disclaimer = bool(re.search(r"tùy\s+(?:từng\s+)?thời\s+điểm|có\s+thể\s+thay\s+đổi", clean, flags=re.IGNORECASE))
    if has_price and not has_disclaimer:
        clean = clean.rstrip(" .!?,;") + ". Mức giá và ưu đãi có thể thay đổi tùy thời điểm."
    return clean


def detect_product_name(transcripts: list, fallback: str = "") -> str:
    if fallback and fallback.strip():
        return fallback.strip()
    counts = {}
    pat = re.compile(
        r"\b((?:hũ|lọ|bộ|áo|bao|hộp|chai|máy|túi|khăn|dầu|son|kem|bếp|dao\s+cạo)\s+[a-zA-ZÀ-ỹ0-9]+(?:\s+[a-zA-ZÀ-ỹ0-9]+){1,4})",
        re.IGNORECASE,
    )
    for item in transcripts:
        seen_in_clip = set()
        for m in pat.finditer(item["text"]):
            phrase = m.group(1).strip().lower()
            phrase = re.split(r"\b(này|đó|nha|nhé|nè|trong|của|thì|mà|với|giá|đang|nhỏ|to|như|vậy|thôi|xinh)\b", phrase)[0].strip()
            if 3 <= len(phrase.split()) <= 6:
                seen_in_clip.add(phrase)
        for ph in seen_in_clip:
            counts[ph] = counts.get(ph, 0) + 1
    if counts:
        best = sorted(counts.items(), key=lambda x: (x[1], len(x[0])), reverse=True)[0][0]
        return best[0].upper() + best[1:]
    return "Sản phẩm hot TikTok"


def audit_and_clean_sentences(sentences: list, clip_label: str, warnings: list) -> list:
    """Loai bo cau rui ro (gia, qua tang, cam ket thuoc, disclaimer, ten shop rieng) va ghi vao warnings."""
    cleaned = []
    for s in sentences:
        low = s.lower()
        if "không phải là thuốc" in low or "thay thế thuốc chữa bệnh" in low:
            continue
        if any(k in low for k in ["giỏ hàng em để", "bấm vào giỏ hàng", "link mình để", "theo dõi kênh"]):
            continue
        if any(k in low for k in ["tặng kèm", "được tặng", "gửi tặng", "mua 1 tặng", "mua một tặng"]):
            warnings.append(f"{clip_label} có nhắc quà tặng kèm (\"{s[:65]}...\") — đã lược khỏi lời đọc để tránh sai giỏ hàng.")
            continue
        if re.search(r"\b\d+\s*(nghìn|ngàn|k\b|cành|đồng)", low) or "trợ giá" in low or "flash sale" in low:
            warnings.append(f"{clip_label} có nhắc mức giá/mã giảm (\"{s[:65]}...\") — đã bỏ khỏi lời đọc vì giá không phải ý bán ưu tiên.")
            continue
        if any(k in low for k in ["trị dứt", "chữa khỏi", "trị bệnh", "đặc trị", "chữa trị bệnh"]):
            warnings.append(f"{clip_label} có từ nhạy cảm y tế (\"{s[:60]}...\") — đã làm mềm tránh vi phạm chính sách TikTok.")
            s = re.sub(r"\b(trị dứt|chữa khỏi|đặc trị|chữa trị)\b", "hỗ trợ cải thiện", s, flags=re.IGNORECASE)
        for vf in VISUAL_FILLER_PATTERNS:
            s = re.sub(vf, "", s, flags=re.IGNORECASE)
        s = adapt_pronouns_to_channel(s)
        if re.match(r"^(Là|Thì|Mà|Nên|Vì)\s+", s):
            continue
        if len(s.split()) >= 6:
            cleaned.append(s)
    return cleaned


def find_consensus_keywords(transcripts: list) -> list:
    """Tim cac cum 2 tu xuat hien o >= 2 clip khac nhau (dac diem / cong dung duoc nhac nhieu nhat)."""
    df = {}
    for item in transcripts:
        words = [w for w in re.findall(r"[a-zA-ZÀ-ỹ0-9]+", item["text"].lower()) if w not in STOPWORDS_VI and len(w) > 1]
        bigrams = {f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)}
        for bg in bigrams:
            df[bg] = df.get(bg, 0) + 1
    ranked = [bg for bg, c in sorted(df.items(), key=lambda x: x[1], reverse=True) if c >= 2]
    return ranked[:18]


def score_selling_sentence(sent: str, consensus_bgs: list) -> float:
    low = sent.lower()
    score = 0.0
    for bg in consensus_bgs:
        if bg in low:
            score += 2.2
    if re.search(r"\d+", low):
        score += 1.5
    for kw in ["tự nhiên", "tiện", "nhanh", "dễ", "ấm", "mát", "giòn", "dày", "mềm", "thấm", "tiết kiệm", "cả nhà", "mỗi ngày", "không chứa", "cô đặc"]:
        if kw in low:
            score += 1.1
    wc = len(sent.split())
    if 9 <= wc <= 24:
        score += 1.5
    elif wc > 32:
        score -= 1.5
    return score


def build_card_and_caption(product_name: str, hook1: str, consensus_bgs: list, body_sentences: list) -> dict:
    p_clean = product_name.strip()
    p_upper = p_clean.upper()

    h_short = re.split(r"[,.;!?]", hook1)[0].strip()
    if 10 <= len(h_short) <= 27:
        d1 = h_short.upper()
    else:
        d1 = _stable_pick(p_clean + "|card1", [
            "MÓN NÀY ĐÁNG TIỀN NÈ", "DÙNG RỒI MỚI THẤY TIỆN",
            "NHỎ VẬY MÀ CÓ VÕ", "ĐANG CÓ DEAL KHÁ HỜI",
        ])

    if len(p_upper) <= 24:
        d2 = f"{p_upper} CÓ GÌ HAY?" if len(f"{p_upper} CÓ GÌ HAY?") <= 28 else f"{p_upper} ĐÁNG THỬ!"[:28]
    else:
        words = p_upper.split()
        acc = ""
        for w in words:
            if len((acc + " " + w).strip()) <= 26:
                acc = (acc + " " + w).strip()
            else:
                break
        d2 = (acc + "!")[:28]

    highlights = []
    for s in body_sentences:
        s_trim = s.rstrip(".!? ")
        if 10 <= len(s_trim.split()) <= 24 and len(s_trim) <= 115:
            highlights.append(s_trim)
        if len(highlights) >= 2 or sum(len(x) for x in highlights) >= 125:
            break
    if highlights:
        mota = ". ".join(highlights[:2]) + f". Chi tiết ở giỏ hàng góc trái nha {_audience_for_product(p_clean)}!"
    else:
        feat = ", ".join(consensus_bgs[:4]) if consensus_bgs else "tiện lợi, dễ dùng mỗi ngày"
        mota = f"{p_clean} nổi bật với {feat}. Có sẵn trong nhà dùng tới là thấy tiện. Chi tiết ở giỏ hàng góc trái nha {_audience_for_product(p_clean)}!"

    def to_tag(s: str) -> str:
        import unicodedata
        u = unicodedata.normalize("NFKD", s).replace("đ", "d").replace("Đ", "D")
        u = "".join(c for c in u if not unicodedata.combining(c))
        return re.sub(r"[^a-zA-Z0-9]", "", u).lower()

    tags = []
    main_tag = to_tag(p_clean)
    if main_tag:
        tags.append(f"#{main_tag[:24]}")
    for bg in consensus_bgs:
        tg = to_tag(bg)
        if len(tg) >= 5 and f"#{tg}" not in tags:
            tags.append(f"#{tg}")
        if len(tags) >= 6:
            break
    while len(tags) < 5:
        for extra in ["#dochatluong", "#tienichgiadinh", "#xuhuongtiktok", "#hanghotgiahoi", "#dealhoi"]:
            if extra not in tags:
                tags.append(extra)
                break
    tags.extend(["#tiemvuive", "#xuhuong"])

    caption = f"{h_short} — xem chi tiết {p_clean.lower()} ở giỏ hàng góc trái nha {_audience_for_product(p_clean)}! ✨ {' '.join(tags[:8])}"
    return {"dong1": d1[:28], "dong2": d2[:28], "mota": mota, "caption": caption}


def _spoken_word_count(text: str) -> int:
    try:
        import tao_giong
        norm = tao_giong.normalize_for_tts(text)
    except Exception:
        norm = text or ""
    return len(norm.split())


def _fit_script_to_word_budget(script_text: str, max_spoken_words: int) -> str:
    """Dam bao loi doc khong bao gio dai vuot qua dung luong kho canh doc lap (giu tron Hook dau + Y ban chinh + Cau chot CTA, khong cat cut giua cau)."""
    if not script_text or _spoken_word_count(script_text) <= max_spoken_words + 6:
        return script_text
    sents = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", script_text.strip()) if s.strip()]
    if len(sents) <= 2:
        return script_text
    hook_s = sents[0]
    cta_s = sents[-1]
    body_s = sents[1:-1]
    budget_body = max(10, max_spoken_words - _spoken_word_count(hook_s) - _spoken_word_count(cta_s))
    kept_body = []
    used_w = 0
    for s in body_s:
        sw = _spoken_word_count(s)
        if used_w + sw <= budget_body + 5 or not kept_body:
            kept_body.append(s)
            used_w += sw
        if used_w >= budget_body - 3:
            break
    return " ".join([hook_s] + kept_body + [cta_s]).strip()


def _parse_and_validate_gemini_json(raw_txt: str) -> dict:
    txt = (raw_txt or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
        txt = re.sub(r"\s*```$", "", txt)
    obj = json.loads(txt)
    if not isinstance(obj, dict):
        raise ValueError("Gemini trả về dữ liệu không phải JSON object.")
    script_val = str(obj.get("script") or "").strip()
    if len(script_val.split()) < 20:
        raise ValueError("Lời đọc Gemini trả về quá ngắn hoặc thiếu nội dung.")
    clean_obj = {}
    for k in ("script", "hook1", "hook2", "hook3", "dong1", "dong2", "mota", "caption"):
        val = obj.get(k)
        if not (isinstance(val, str) and val.strip()):
            clean_obj[k] = ""
        elif k == "caption":
            clean_obj[k] = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in val.strip().splitlines() if line.strip())
        else:
            clean_obj[k] = re.sub(r"\s+", " ", val.strip())
    return clean_obj


def maybe_polish_with_gemini(
    api_key: str,
    product_name: str,
    transcripts: list,
    shared_info: str,
    draft_script: str,
    visual_scenes: list = None,
    target_words_range: tuple = (155, 180),
) -> dict:
    """Neu nguoi dung co GEMINI_API_KEY, dung Gemini chau chuot them (dong bo chat che voi kho canh hinh anh thuc te)."""
    clean_key = (api_key or "").strip()
    if not clean_key:
        return None
    min_w, max_w = target_words_range
    vis_block = ""
    if visual_scenes:
        vis_lines = [
            f"- Cảnh #{i} ({s.get('role','detail')}): {s.get('visual_desc','')} | Ý bán: {s.get('selling_point','')}"
            for i, s in enumerate(visual_scenes[:18], start=1)
        ]
        vis_block = (
            "\nKho cảnh hình ảnh thực tế đã chọn lọc từ tư liệu (CHỈ viết lời đọc về các đặc điểm/thao tác có thật trong bản chép lời "
            "và có thể minh họa bằng các cảnh dưới đây; KHÔNG viết về chi tiết mà tư liệu không thể minh họa):\n"
            + "\n".join(vis_lines) + "\n"
        )

    prompt = (
        "Bạn là copywriter bán hàng chuyên viết voice affiliate TikTok cho kênh 'Tiệm Vui Vẻ'. Giữ giọng nói đời thường như người thật, "
        "nhưng từng câu phải làm người xem muốn mua hơn: gợi đúng tình huống sử dụng, biến đặc điểm thành lợi ích cụ thể, tạo hình dung sau khi dùng/mặc và dẫn tự nhiên đến hành động mua. "
        "Câu văn phải có lực, giàu hình ảnh, nói trúng mong muốn của người mua; không viết kiểu giới thiệu sản phẩm, liệt kê tính năng hoặc nhận xét chung chung. "
        "Ngôn ngữ đời thường vừa đủ, không nhồi tiếng lóng. Luân phiên cách gọi khán giả theo ngữ cảnh như 'cả nhà', "
        "'mọi người', 'anh chị em', 'các anh các chị', 'các tình yêu', 'mấy bà'; không mặc định sản phẩm nào cũng dành cho nữ.\n\n"
        f"Sản phẩm: {product_name}\n"
        f"Phát hiện lời dùng chung: {shared_info}\n\n"
        "Bản chép lời TỰ ĐỘNG các clip nguồn (máy nghe nên CÓ NHIỀU LỖI CHÍNH TẢ ĐỒNG ÂM, ví dụ 'khủ'=hũ, "
        "'của hộng'=cổ họng, 'hác sì'=hắt xì, 'mũi'=muỗng — hãy tự hiểu đúng nghĩa và viết lại chuẩn chính tả):\n" +
        "\n".join(f"- Clip #{t['index']}: {t['text'][:600]}" for t in transcripts) +
        vis_block +
        "\n\nQUY TẮC BẮT BUỘC:\n"
        "1. Nếu có LỜI DÙNG CHUNG (>=2 clip chung câu mở), lấy Ý của câu mở đó làm câu đầu của script và hook1 nhưng PHẢI viết lại bằng lời của kênh, không chép nguyên văn người khác; xưng hô theo góc nhìn của người mua tự kể.\n"
        "2. Hình cho thấy CÁI GÌ, lời nói VÌ SAO NÊN MUA. Cấm câu chỉ đường cho mắt ('nhìn nè', 'coi nè', 'thấy chưa').\n"
        "   Công thức mỗi câu: chi tiết + 'nên/là/thì' + lợi ích. Tuyệt đối KHÔNG tả chi tiết/công dụng không có căn cứ trong tư liệu!\n"
        "3. Một ý bán chính xuyên suốt; mỗi câu 9-16 chữ, một câu một ý, câu ngắn xen câu vừa, đọc to nghe như người thật nói. Các câu phải móc nối thành một mạch thuyết phục, không đứng riêng như danh sách mô tả.\n"
        "4. Viết theo tư duy bán hàng: chạm nhu cầu hoặc nỗi ngại thật -> cho thấy sản phẩm giải quyết ra sao -> nói lợi ích người mua nhận được -> tạo một lý do hợp lý để hành động. Ưu tiên kết quả người mua cảm nhận/nhìn thấy thay vì các tính từ khen sản phẩm.\n"
        "5. CẤM câu vô thưởng vô phạt như 'đơn giản, trẻ trung', 'phù hợp đi chơi', 'giúp diện mạo sáng sủa', 'dễ phối đồ', 'cân nhắc sắm một chiếc' nếu không nói rõ chúng giúp người mua được gì trong tình huống cụ thể. CẤM lặp một lợi ích bằng nhiều cách và cấm nối hàng loạt tính từ.\n"
        "6. Không tiếng cảm thán rời ('Ôi', 'Ưm'), không tiếng cười, không văn quảng cáo sáo rỗng ('chất lượng cao', 'thiết kế tinh tế'). Không video nào cũng mở bằng 'Trời ơi'.\n"
        "7. Không bịa giá, KHÔNG tự bịa khối lượng/gram/ml/kích thước/số lượng nếu bản chép lời không nhắc con số đó, không hứa quà tặng, không 'trị dứt/chữa khỏi'. Thực phẩm/mỹ phẩm chỉ nói cảm nhận. KHÔNG ưu tiên nói giá/deal; dành dung lượng cho công dụng, cách dùng và lợi ích. Chỉ nhắc giá khi thật sự cần theo tư liệu, nói chung chung, không nêu con số và bắt buộc thêm câu 'Mức giá và ưu đãi có thể thay đổi tùy thời điểm.'\n"
        "8. Số viết bằng chữ như khi nói ('hai trăm mi-li', 'một ký'). Không dùng ký hiệu x, cm, ml, kg.\n"
        "9. Câu CUỐI CÙNG của script luôn là đúng câu: Bấm ngay vào giỏ hàng ở góc trái màn hình để đặt mua nha! (không đổi chữ, không thêm câu nào sau nó, không chốt yếu kiểu 'cân nhắc', 'tham khảo thêm').\n"
        f"10. Độ dài script khoảng {min_w}-{max_w} chữ (khớp khít dung lượng cảnh hình ảnh thực tế, luôn dưới 40 giây), liền 1 khối, không xuống dòng.\n"
        "11. hook2, hook3: 2 câu mở KHÁC KIỂU (chạm nỗi bực / nói ngược gây tò mò / kết quả trước), 8-14 chữ.\n"
        "12. dong1, dong2: tiêu đề thẻ, mỗi dòng <=26 ký tự, bám đúng lợi ích nổi bật của sản phẩm; tránh các tiêu đề khuôn như 'hot rần rần', 'xịn xò' nếu không có căn cứ.\n"
        "13. mota: 2-3 câu ngắn có thông số thật nếu có, KHÔNG chép lời đọc; câu kết và cách xưng hô phải tự nhiên, đa dạng + 1 emoji.\n"
        "14. caption: 2-3 phương án chú thích ngắn (mỗi phương án 1 dòng, đánh số 1., 2., 3., đều nhắc bấm giỏ hàng góc trái), xuống dòng rồi 1 bộ hashtag: 3-4 thẻ rộng + 3-4 thẻ đúng sản phẩm/món + 1-2 thẻ mùa vụ, viết liền không dấu, luôn có #tiemvuive #xuhuong.\n"
        "15. HOOK (câu đầu, nghe được trong 3-5 giây): phải có một chi tiết lạ/cụ thể làm người xem tò mò, và đổi KIỂU mỗi video: câu đối/vần kiểu 'X phải có A, Y phải có B', 'Giờ thì hiểu vì sao...', kết quả nói trước, hoặc một chi tiết thật lấy từ tư liệu. Không mở bằng lời chào hay giới thiệu sản phẩm.\n"
        "16. FOMO bằng khẳng định hoặc hình ảnh cụ thể ('ai cũng ăn rồi', 'nhà người ta có rồi'), KHÔNG kết bằng câu hỏi ngược cho người xem như 'còn bạn thì sao?', 'bạn thử chưa?'. Không bịa chuyện sắp hết hàng, còn ít suất, giảm giá.\n"
        "17. Kể như chính người mua đang kể chuyện nhà mình, dùng từ đệm thân mật vừa phải ('luôn á', 'nha'), không văn viết, không liệt kê tính năng.\n"
        "18. NGƯỜI NỔI TIẾNG / KOL / KOC: kiểm tra kỹ bản chép lời xem có nhắc tên người nổi tiếng, nghệ sĩ, hoa hậu, KOL, KOC, hot TikToker hay phim/show hot không. NẾU CÓ: khai thác góc đu trend theo ĐÚNG người đó ngay từ hook và lồng trong bài (người đó dùng/ăn/mặc mà rần rần, chậm tay là hết hàng). CHỈ dùng tên có thật trong bản chép lời, TUYỆT ĐỐI không tự bịa tên. Gọi đúng là KOL/KOC, không gọi 'người ta'.\n"
        "19. MẠCH KỂ gợi ý (chọn bước phù hợp sản phẩm): hook FOMO -> cầm/mở hộp/ngửi -> dùng thử/cắn nhai -> cách kết hợp/cách dùng hay -> dịp dùng (Tết, biếu, nhậu, đi làm...) -> lợi ích chốt -> câu kêu gọi cố định.\n\n"
        "Trả về đúng JSON thuần với các khóa: script, hook1, hook2, hook3, dong1, dong2, mota, caption."
    )

    prompt_sig = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    with _CACHE_LOCK:
        if prompt_sig in _GEMINI_CACHE:
            return dict(_GEMINI_CACHE[prompt_sig])

    req_body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.45},
    }
    payload_bytes = json.dumps(req_body).encode("utf-8")
    last_err = None
    for model_name in ("gemini-3.5-flash", "gemini-flash-latest", "gemini-3.5-flash-lite"):
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            req = urllib.request.Request(
                url,
                data=payload_bytes,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": clean_key,
                },
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                res_data = json.loads(resp.read().decode("utf-8"))
            candidates = res_data.get("candidates") or []
            if not candidates:
                raise ValueError("Gemini không trả về phương án văn bản nào.")
            txt = candidates[0]["content"]["parts"][0]["text"]
            parsed = _parse_and_validate_gemini_json(txt)
            with _CACHE_LOCK:
                if len(_GEMINI_CACHE) > 32:
                    _GEMINI_CACHE.clear()
                _GEMINI_CACHE[prompt_sig] = dict(parsed)
            return parsed
        except urllib.error.HTTPError as he:
            if he.code in (401, 403):
                raise RuntimeError("Gemini API Key không hợp lệ hoặc bị từ chối quyền truy cập.")
            if he.code == 429:
                last_err = "Vượt giới hạn tốc độ gọi Gemini API (HTTP 429)"
                time.sleep(1.0)
                continue
            last_err = f"HTTP {he.code}"
            continue
        except Exception as e:
            last_err = _redact(str(e), clean_key)
            continue
    raise RuntimeError(f"Gemini API tạm thời không phản hồi ({_redact(str(last_err), clean_key)})")


def analyze_clips_and_generate_script(clips: list, product_name_hint: str = "", gemini_api_key: str = "", progress_cb=None) -> dict:
    """
    clips: [{"path": str, "name": str, "enabled": bool}, ...]
    Tra ve dict chua transcripts, shared_summary, script, hooks, dong1, dong2, mota, caption, warnings.
    """
    active = [c for c in clips if isinstance(c, dict) and c.get("enabled", True)]
    if not active:
        raise ValueError("Chưa có clip nào được bật để phân tích giọng!")

    transcripts = []
    timed_transcripts = {}
    for idx, c in enumerate(active, start=1):
        if progress_cb:
            progress_cb(idx, len(active) + 1, f"Đang nghe & chép lời clip {idx}/{len(active)} ({c.get('name', '')})...")
        det = transcribe_clip_detailed(c["path"], product_hint=product_name_hint)
        txt = det["text"]
        if det["segments"]:
            timed_transcripts[c["path"]] = det["segments"]
        if txt:
            transcripts.append({
                "index": idx,
                "name": c.get("name", f"clip{idx}"),
                "text": txt,
                "sentences": split_sentences(txt),
            })

    # Giai phong ngay RAM Whisper (~220MB) TRUOC KHI phan tich hinh anh canh (khong chay dong thoi Whisper & phan tich canh!)
    unload_whisper_model()

    vision_info = None
    if not transcripts:
        if progress_cb:
            progress_cb(len(active), len(active) + 1, "Clip chỉ có nhạc — đang chụp khung hình rõ nhất và nhờ Gemini nhận diện sản phẩm...")
        vision_info = identify_product_with_gemini_vision(active, gemini_api_key, product_name_hint)
        # Grounded visual facts enter the existing audit/script flow like a source transcript.
        transcripts.append({
            "index": 1,
            "name": f"Ảnh nhận diện từ {vision_info['source_name']} @ {vision_info['timestamp']:.1f}s",
            "text": vision_info["visual_description"],
            "sentences": split_sentences(vision_info["visual_description"]),
        })

    transcript_product_name = detect_product_name(transcripts, product_name_hint)

    # A clip can contain perfectly usable speech without ever saying the product name
    # (for example fashion clips that only talk about styling or travel).  Previously
    # that case skipped vision completely and leaked the generic fallback into the UI.
    # Treat the fallback as "not identified" and ask Gemini to look at the product.
    if (
        vision_info is None
        and transcript_product_name == "Sản phẩm hot TikTok"
        and (gemini_api_key or "").strip()
    ):
        if progress_cb:
            progress_cb(
                len(active),
                len(active) + 1,
                "Lời thoại chưa nói rõ tên hàng — đang nhờ Gemini nhìn hình để nhận diện sản phẩm...",
            )
        try:
            vision_info = identify_product_with_gemini_vision(active, gemini_api_key, product_name_hint)
        except Exception:
            # Speech analysis is still useful even if the optional visual lookup is
            # temporarily unavailable; keep the old fallback instead of aborting.
            vision_info = None

    product_name = (vision_info or {}).get("product_name") or transcript_product_name

    # Khao sat kho canh hinh anh thuc te de dong bo kich ban <-> hinh anh <-> thoi luong (uu tien 31-37.5s neu du tu lieu, ngan hon neu it tu lieu)
    visual_inv = None
    try:
        import auto_cutter
        if progress_cb:
            progress_cb(len(active), len(active) + 1, "Đang chấm điểm kho cảnh thực tế để đồng bộ hình ảnh và độ dài kịch bản...")
        def on_visual_progress(done_i, total_i):
            if progress_cb:
                frac_i = float(done_i) / max(1.0, float(total_i))
                progress_cb(
                    len(active) + frac_i,
                    len(active) + 1,
                    f"Dang quet chu va cham canh clip {done_i}/{total_i}...",
                )

        visual_inv = auto_cutter.analyze_visual_inventory(
            active,
            timed_transcripts=timed_transcripts,
            gemini_api_key=gemini_api_key,
            product_hint=product_name,
            progress_cb=on_visual_progress,
        )
    except Exception:
        visual_inv = None

    rec_dur = float(visual_inv["recommended_duration"]) if visual_inv else 29.0
    max_clean_dur = float(visual_inv.get("max_clean_duration", rec_dur)) if visual_inv else 32.0
    # Can so chu theo toc do doc thuc te (~4.8 - 5.3 chu/giay) de giong doc KHONG BAO GIO vuot qua dung luong canh doc lap (0 lap canh!)
    if max_clean_dur >= 34.0:
        # Du tu lieu sach: theo cong thuc kenh 170-195 chu ~ 35-40s o toc do x1.15
        min_script_words = 170
        max_script_words = 195
    elif max_clean_dur >= 30.8:
        min_script_words = max(152, min(175, int(round(rec_dur * 4.85))))
        max_script_words = min(192, max(min_script_words + 14, int(round(min(37.5, max_clean_dur * 0.94) * 5.15))))
    else:
        min_script_words = max(36, int(round(rec_dur * 4.35)))
        max_script_words = max(min_script_words + 8, int(round(max_clean_dur * 4.75)))
    body_budget_words = max(22, max_script_words - 30)
    consensus_bgs = find_consensus_keywords(transcripts)
    warnings = []

    # 1. Tim cau mo dung chung (Hook Clusters >= 2 clip)
    hooks_pool = []
    for t in transcripts:
        if t["sentences"]:
            h_txt = t["sentences"][0]
            if len(h_txt.split()) < 7 and len(t["sentences"]) >= 2:
                h_txt = h_txt + ". " + t["sentences"][1]
            hooks_pool.append({"clip_idx": t["index"], "name": t["name"], "hook": h_txt, "full": t["text"], "sentences": t["sentences"]})

    if not hooks_pool:
        hooks_pool.append({
            "clip_idx": transcripts[0]["index"],
            "name": transcripts[0]["name"],
            "hook": transcripts[0]["text"][:120],
            "full": transcripts[0]["text"],
            "sentences": [transcripts[0]["text"]],
        })

    used = set()
    clusters = []
    for i in range(len(hooks_pool)):
        if i in used:
            continue
        group = [hooks_pool[i]]
        used.add(i)
        for j in range(i + 1, len(hooks_pool)):
            if j in used:
                continue
            if similarity(hooks_pool[i]["hook"], hooks_pool[j]["hook"]) >= 0.56:
                group.append(hooks_pool[j])
                used.add(j)
        clusters.append(group)

    clusters.sort(key=lambda g: len(g), reverse=True)
    top_cluster = clusters[0]
    has_shared_hook = len(top_cluster) >= 2

    has_shared_full = False
    if has_shared_hook:
        full_sim = similarity(top_cluster[0]["full"], top_cluster[1]["full"])
        has_shared_full = full_sim >= 0.52

    if has_shared_hook:
        clip_nums = ", ".join(f"#{x['clip_idx']}" for x in top_cluster)
        if has_shared_full:
            shared_summary = f"🔥 Phát hiện CẢ BÀI LỜI DÙNG CHUNG ở {len(top_cluster)} clip ({clip_nums})! Đã ưu tiên giữ nguyên câu mở & chắt lọc khung bài đang bán chạy này."
        else:
            shared_summary = f"🔥 Phát hiện CÂU MỞ DÙNG CHUNG ở {len(top_cluster)} clip ({clip_nums})! Đã ưu tiên lấy đúng câu mở này làm Hook #1."
        winning_hook = adapt_pronouns_to_channel(top_cluster[0]["hook"]).rstrip(".!? ") + "."
    else:
        if vision_info:
            shared_summary = (
                f"🎵 Không phát hiện lời nói trong clip. Gemini đã nhận diện sản phẩm từ một khung hình rõ "
                f"({vision_info['source_name']} tại {vision_info['timestamp']:.1f}s, độ tin cậy {vision_info['confidence']}) "
                f"→ đã viết lời theo các chi tiết nhìn thấy, không tự bịa thông số."
            )
        else:
            shared_summary = f"Đã nghe {len(transcripts)}/{len(active)} clip có giọng đọc (không có 2 clip trùng nguyên câu mở) → đã tổng hợp các ý & từ khóa lặp lại nhiều nhất ({', '.join(consensus_bgs[:5]) or product_name})."
        scored_hooks = sorted(hooks_pool, key=lambda x: score_selling_sentence(x["hook"], consensus_bgs), reverse=True)
        winning_hook = adapt_pronouns_to_channel(scored_hooks[0]["hook"]).rstrip(".!? ") + "."

    # 2. Xay dung than bai Affiliate khop dung ngan sach hinh anh thuc te (body_budget_words)
    visual_keywords = set()
    if visual_inv and visual_inv.get("candidates"):
        for vc in visual_inv["candidates"]:
            visual_keywords.update(re.findall(r"[a-zA-ZÀ-ỹ0-9]{3,}", f"{vc.get('visual_desc','')} {vc.get('selling_point','')}".lower()))

    body_chosen = []
    if has_shared_full:
        best_src = max(top_cluster, key=lambda x: len(x["full"]))
        clean_sents = audit_and_clean_sentences(best_src["sentences"][1:], f"Clip #{best_src['clip_idx']}", warnings)
        cur_w = 0
        for s in clean_sents:
            if similarity(s, winning_hook) >= 0.6:
                continue
            sw = len(s.split())
            if cur_w + sw <= body_budget_words + 14:
                body_chosen.append(s.rstrip(".!? ") + ".")
                cur_w += sw
            if cur_w >= body_budget_words - 6:
                break
    else:
        all_candidates = []
        for t in transcripts:
            cs = audit_and_clean_sentences(t["sentences"][1:], f"Clip #{t['index']}", warnings)
            for pos, s in enumerate(cs):
                sc = score_selling_sentence(s, consensus_bgs)
                if visual_keywords:
                    s_toks = set(re.findall(r"[a-zA-ZÀ-ỹ0-9]{3,}", s.lower()))
                    sc += min(2.4, len(s_toks & visual_keywords) * 0.45)
                all_candidates.append((sc, pos, t["index"], s))

        all_candidates.sort(key=lambda x: x[0], reverse=True)
        cur_w = 0
        picked_items = []
        for sc, pos, c_idx, s in all_candidates:
            if similarity(s, winning_hook) >= 0.52:
                continue
            if any(similarity(s, prev_s) >= 0.48 for _, _, prev_s in picked_items):
                continue
            sw = len(s.split())
            if cur_w + sw <= body_budget_words + 12:
                picked_items.append((pos, c_idx, s.rstrip(".!? ") + "."))
                cur_w += sw
            if cur_w >= body_budget_words - 8:
                break
        picked_items.sort(key=lambda x: x[0])
        body_chosen = [x[2] for x in picked_items]

    classifiers = {"hũ", "lọ", "bộ", "áo", "bao", "hộp", "chai", "máy", "túi", "khăn"}
    first_w = product_name.split()[0].lower() if product_name.split() else ""
    unit_w = first_w if first_w in classifiers else "em"
    audience = _audience_for_product(product_name)
    cta = "Bấm ngay vào giỏ hàng ở góc trái màn hình để đặt mua nha!"
    final_script = " ".join([winning_hook] + body_chosen + [cta])
    final_script = re.sub(r"\s+", " ", final_script).strip()

    # 3. Ba phuong an cau mo
    alt_hooks = [winning_hook]
    for cl in clusters[1:]:
        cand_h = adapt_pronouns_to_channel(cl[0]["hook"]).rstrip(".!? ") + "."
        if all(similarity(cand_h, eh) < 0.5 for eh in alt_hooks):
            alt_hooks.append(cand_h)
        if len(alt_hooks) >= 3:
            break
    while len(alt_hooks) < 3:
        fallbacks = [
            f"Dùng thử {product_name.lower()} này rồi mới hiểu vì sao nhiều người mê độ tiện của nó.",
            f"Ai đang cần {product_name.lower()} thì xem kỹ mấy công dụng thực tế trong clip này.",
        ]
        for fb in fallbacks:
            if fb not in alt_hooks:
                alt_hooks.append(fb)
                if len(alt_hooks) >= 3:
                    break

    card_info = build_card_and_caption(product_name, winning_hook, consensus_bgs, body_chosen)

    # Tuy chon chau chuot them bang Gemini neu co API key (dong bo kho canh hinh anh & do dai)
    if gemini_api_key and gemini_api_key.strip():
        try:
            gem = maybe_polish_with_gemini(
                gemini_api_key,
                product_name,
                transcripts,
                shared_summary,
                final_script,
                visual_scenes=(visual_inv.get("candidates") if visual_inv else None),
                target_words_range=(min_script_words, max_script_words),
            )
            if gem and gem.get("script"):
                final_script = gem["script"]
                alt_hooks = [
                    gem.get("hook1") or alt_hooks[0],
                    gem.get("hook2") or alt_hooks[1],
                    gem.get("hook3") or alt_hooks[2],
                ]
                card_info["dong1"] = (gem.get("dong1") or card_info["dong1"])[:28]
                card_info["dong2"] = (gem.get("dong2") or card_info["dong2"])[:28]
                card_info["mota"] = gem.get("mota") or card_info["mota"]
                card_info["caption"] = gem.get("caption") or card_info["caption"]
        except Exception as e:
            warnings.append(f"Không gọi được Gemini API ({_redact(str(e), gemini_api_key)}) — đã dùng bộ tổng hợp kịch bản nội bộ.")

    # Kiem tra & co gon so chu doc thuc te (tinh ca so doc thanh chu) de khop dung kho canh doc lap, khong bao gio bi cut giong hay lap canh!
    # Hau kiem de Gemini/loi nguon khong dua mau cau cu tro lai toan bo video.
    deal_phrase = _deal_phrase_for_product(product_name)
    final_script = re.sub(r"giá\s+(?:đang\s+)?mềm\s+xèo", deal_phrase, final_script, flags=re.IGNORECASE)
    for key in ("mota", "caption"):
        card_info[key] = re.sub(
            r"giá\s+(?:đang\s+)?mềm\s+xèo", deal_phrase, card_info.get(key, ""), flags=re.IGNORECASE
        )
    if "HOT RẦN RẦN" in card_info.get("dong1", "").upper():
        card_info["dong1"] = _stable_pick(product_name + "|card1", [
            "MÓN NÀY ĐÁNG TIỀN NÈ", "DÙNG RỒI MỚI THẤY TIỆN", "NHỎ VẬY MÀ CÓ VÕ",
        ])
    final_script = _fit_script_to_word_budget(final_script, max_script_words)
    final_script = _ensure_price_time_disclaimer(final_script)

    uniq_warnings = []
    for w in warnings:
        if w not in uniq_warnings:
            uniq_warnings.append(w)
    if not uniq_warnings:
        uniq_warnings.append("Kiểm tra giỏ hàng đúng mẫu mã, khối lượng với các clip nguồn trước khi đăng.")

    return {
        "product_name": product_name,
        "shared_summary": shared_summary,
        "has_shared_hook": has_shared_hook,
        "consensus_keywords": consensus_bgs[:10],
        "script": final_script,
        "hooks": alt_hooks[:3],
        "dong1": card_info["dong1"],
        "dong2": card_info["dong2"],
        "mota": card_info["mota"],
        "caption": card_info["caption"],
        "warnings": uniq_warnings[:6],
        "transcripts": [{"index": t["index"], "name": t["name"], "text": t["text"]} for t in transcripts],
        "recommended_duration": round(rec_dur, 1),
    }
