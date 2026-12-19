"""Tao giong doc cho Tiem Vui Ve.

Giong chinh: "Truc Ly" (VieNeu-TTS, chay tren may, khong can mang) da "lam thanh":
nang tong 6%, lam sang am, nen nhe, doc sat nhip. Neu may chua cai VieNeu thi tu dung
giong Microsoft Edge (edge-tts, can Internet) — app van chay, chi la giong khac.

Giao dien ham (app.py goi):
    get_voice_config(preset, clarity_mode) -> dict
    normalize_for_tts(text) -> str
    generate_voice(raw_text, out_mp3, preset, normalize, clarity_mode) -> dict
"""
import asyncio
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata
from pathlib import Path

EXPRESSIVE_VERSION = 3

# Toc do doc cuoi cung (sau khi nang tong) theo che do ro chu. "balanced" la cong thuc kenh (x1.15).
TEMPO = {"clear": 1.08, "balanced": 1.15, "fast": 1.22}

PRESETS = {
    "truc-ly": {"engine": "vieneu", "voice": "Trúc Ly", "pitch": 1.06, "label": "Giọng Trúc Ly (giọng kênh)",
                "fallback": "nu-vua"},
    "nu-nhanh": {"engine": "edge", "voice": "vi-VN-HoaiMyNeural", "rate": "+10%", "pitch": "+2Hz",
                 "label": "Giọng nữ trẻ sôi nổi"},
    "nu-vua": {"engine": "edge", "voice": "vi-VN-HoaiMyNeural", "rate": "+0%", "pitch": "+0Hz",
               "label": "Giọng nữ vừa tự nhiên"},
    "nam-diu": {"engine": "edge", "voice": "vi-VN-NamMinhNeural", "rate": "-3%", "pitch": "-2Hz",
                "label": "Giọng nam trầm điềm tĩnh"},
}
DEFAULT_PRESET = "truc-ly"

# ---- doc so / don vi / tu muon cho may doc dung --------------------------------------------------
_CHU_SO = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _doc_ba_chu_so(n: int, day_du: bool) -> str:
    tram, chuc, don = n // 100, (n // 10) % 10, n % 10
    out = []
    if tram or day_du:
        out.append(f"{_CHU_SO[tram]} trăm")
    if chuc == 0:
        if don:
            out.append(("lẻ " if (tram or day_du) else "") + _CHU_SO[don])
    elif chuc == 1:
        out.append("mười" + (" lăm" if don == 5 else (f" {_CHU_SO[don]}" if don else "")))
    else:
        t = f"{_CHU_SO[chuc]} mươi"
        if don == 1:
            t += " mốt"
        elif don == 4:
            t += " tư"
        elif don == 5:
            t += " lăm"
        elif don:
            t += f" {_CHU_SO[don]}"
        out.append(t)
    return " ".join(out)


def so_thanh_chu(n: int) -> str:
    if n < 0:
        return "âm " + so_thanh_chu(-n)
    if n < 10:
        return _CHU_SO[n]
    if n >= 1_000_000_000:
        return " ".join(_CHU_SO[int(c)] for c in str(n))
    parts = []
    for gia_tri, ten in ((1_000_000, "triệu"), (1000, "nghìn")):
        if n >= gia_tri:
            parts.append(f"{_doc_ba_chu_so(n // gia_tri, False)} {ten}")
            n %= gia_tri
    if n:
        parts.append(_doc_ba_chu_so(n, bool(parts)))
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


_TU_DOC = [  # (mau, thay) — chu thuong, so khop nguyen tu
    (r"\bst\s?25\b", "ét tê hai lăm"), (r"\b3d\b", "ba đê"), (r"\b2d\b", "hai đê"),
    (r"\bcombo\b", "com bô"), (r"\bkoc\b", "ca ô xê"), (r"\bkol\b", "ca ô eo"),
    (r"\bfomo\b", "phô mô"), (r"\bfreeship\b", "phi síp"), (r"\bsale\b", "sê"),
    (r"\bv(?:ũ|u) điệu\b", "vũ điệu"), (r"\bwifi\b", "wai phai"),
]
_DON_VI = [
    (r"(\d+(?:[.,]\d+)?)\s?(?:ml|mL|ML)\b", r"\1 mi li lít"), (r"(\d+(?:[.,]\d+)?)\s?kg\b", r"\1 ký"),
    (r"(\d+(?:[.,]\d+)?)\s?(?:g|gr)\b", r"\1 gam"), (r"(\d+(?:[.,]\d+)?)\s?cm\b", r"\1 xăng ti mét"),
    (r"(\d+(?:[.,]\d+)?)\s?%", r"\1 phần trăm"), (r"(\d+)\s?[kK]\b", r"\1 nghìn"),
    (r"(\d+)\s?[xX]\b", r"\1 lần"),
]
_EMOJI = re.compile("[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F\u200d]")


def normalize_for_tts(text: str) -> str:
    t = unicodedata.normalize("NFC", text or "")
    t = _EMOJI.sub(" ", t)
    t = re.sub(r"#\w+", " ", t)
    for pat, rep in _TU_DOC:  # tu muon chua so (ST25, 3D) phai doc truoc khi doi so thanh chu
        t = re.sub(pat, rep, t, flags=re.IGNORECASE)
    for pat, rep in _DON_VI:
        t = re.sub(pat, rep, t)
    t = re.sub(r"(\d+)[.,](\d+)", lambda m: f"{so_thanh_chu(int(m.group(1)))} phẩy {' '.join(_CHU_SO[int(c)] for c in m.group(2))}", t)
    t = re.sub(r"\d+", lambda m: so_thanh_chu(int(m.group(0))), t)
    t = re.sub(r"[“”\"]", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\s*\n\s*", "\n", t).strip()
    if t and t[-1] not in ".!?…":
        t += "."
    return t


def get_voice_config(preset: str, clarity_mode: str = "balanced") -> dict:
    p = PRESETS.get(preset) or PRESETS[DEFAULT_PRESET]
    cfg = {k: v for k, v in p.items() if k != "label"}
    cfg["tempo"] = TEMPO.get(clarity_mode, TEMPO["balanced"])
    cfg["vieneu_available"] = _vieneu_available()
    return cfg


# ---- dong co giong ----------------------------------------------------------------------------------
def _vieneu_available() -> bool:
    try:
        import importlib.util
        return importlib.util.find_spec("vieneu") is not None
    except Exception:
        return False


_VIENEU = None
_VIENEU_LOCK = threading.Lock()


def _get_vieneu():
    global _VIENEU
    with _VIENEU_LOCK:
        if _VIENEU is None:
            os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
            from vieneu import Vieneu
            _VIENEU = Vieneu()
        return _VIENEU


def _chia_cau(text: str) -> list:
    """-> [('cau', str) | ('lang', giay)] — nghi that giua cac cau va doan."""
    out = []
    for doan in re.split(r"\n\s*\n|\n", text.strip()):
        doan = doan.strip()
        if not doan:
            continue
        for cau in re.findall(r"[^.!?…]+[.!?…]+[\"”')]*|[^.!?…]+$", doan):
            cau = cau.strip()
            if re.search(r"\w", cau):
                out += [("cau", cau), ("lang", 0.08)]
        if out and out[-1][0] == "lang":
            out[-1] = ("lang", 0.25)
    return out


def _tao_vieneu(text: str, ten_giong: str, wav_out: str) -> None:
    import numpy as np
    tts = _get_vieneu()
    sr = tts.sample_rate
    khuc = []
    for kieu, v in _chia_cau(text):
        if kieu == "lang":
            khuc.append(np.zeros(int(sr * v), dtype=np.float32))
        else:
            a = np.asarray(tts.infer(v, voice=ten_giong), dtype=np.float32).reshape(-1)
            khuc.append(a)
    tts.save(np.concatenate(khuc) if khuc else np.zeros(1, dtype=np.float32), wav_out)


def _tao_edge(text: str, voice: str, rate: str, pitch: str, mp3_out: str) -> None:
    import edge_tts

    async def _run():
        await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(mp3_out)
    asyncio.run(_run())


def _ffmpeg(args: list, timeout: float = 120.0) -> None:
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y"] + args, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg loi khi xu ly giong: {(r.stderr or '')[-300:]}")


def _do_dai(path: str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, timeout=30)
    try:
        return float((r.stdout or "0").strip())
    except ValueError:
        return 0.0


def generate_voice(raw_text: str, out_mp3: str, preset: str = DEFAULT_PRESET, normalize: bool = True,
                   clarity_mode: str = "balanced") -> dict:
    p = PRESETS.get(preset) or PRESETS[DEFAULT_PRESET]
    text = normalize_for_tts(raw_text) if normalize else (raw_text or "").strip()
    if not re.search(r"\w", text):
        raise ValueError("Lời đọc trống, không tạo được giọng.")
    tempo = TEMPO.get(clarity_mode, TEMPO["balanced"])
    engine, canh_bao = p["engine"], ""
    if engine == "vieneu" and not _vieneu_available():
        canh_bao = "Chưa cài giọng Trúc Ly (VieNeu) nên đang dùng giọng Microsoft Edge thay thế."
        p, engine = PRESETS[p["fallback"]], "edge"
    out = Path(out_mp3)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="tvv_giong_"))
    try:
        if engine == "vieneu":
            try:
                raw = str(tmp / "goc.wav")
                _tao_vieneu(text, p["voice"], raw)
            except Exception as e:  # mo hinh chua tai xong / loi ONNX...
                canh_bao = f"Giọng Trúc Ly lỗi ({str(e)[:120]}), đã dùng giọng Microsoft Edge thay thế."
                p, engine = PRESETS[PRESETS["truc-ly"]["fallback"]], "edge"
        if engine == "edge":
            raw = str(tmp / "goc.mp3")
            _tao_edge(text, p["voice"], p.get("rate", "+0%"), p.get("pitch", "+0Hz"), raw)
        if engine == "vieneu":
            # cong thuc kenh: nang tong 6%, lam sang, nen nhe, doc sat nhip
            af = (f"asetrate=48000*{p['pitch']},aresample=48000,atempo={tempo},"
                  "equalizer=f=250:t=o:w=1:g=-2.5,equalizer=f=3800:t=o:w=1.4:g=2,highshelf=f=7000:g=3,"
                  "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3dB,loudnorm=I=-14:TP=-1.5")
        else:
            toc_do = max(1.0, tempo / 1.1)  # giong Edge da kha nhanh nen chi tang them it
            af = (f"highpass=f=70,atempo={toc_do:.3f},equalizer=f=3200:t=o:w=1.2:g=1.5,"
                  "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3dB,loudnorm=I=-14:TP=-1.5")
        _ffmpeg(["-i", raw, "-af", af, "-ar", "44100", "-ac", "1", "-b:a", "192k", str(out)])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    dur = _do_dai(str(out))
    words = len(text.split())
    return {
        "path": str(out), "duration": round(dur, 3), "words": words,
        "wps": round(words / dur, 3) if dur > 0 else 0.0, "normalized_text": text,
        "preset": preset, "engine": engine, "warning": canh_bao,
    }
