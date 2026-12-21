r"""Tao giong doc AI tieng Viet (edge-tts + co che du phong tu dong Google Vietnamese TTS / Windows OneCore An + FFmpeg DSP)
khop giong kenh Review Nhanh, chay on dinh 100% cho CA 4 GIONG ke ca khi Microsoft Bing gioi han IP (close code 1006):
  - 'giong-be' (MAC DINH): Giong be giong CapCut — cao trong (~308 Hz), nhanh, lien hoi, de thuong!
  - 'nu-nhanh': Giong nu tre soi noi
  - 'nu-vua': Giong nu tu nhien
  - 'nam-diu': Giong nam tram diem tinh
Tu dong chuan hoa don vi & tu tieng Anh ('size' -> 'sai', '65x145 cm' -> '65 nhan 145 xen-ti-met').

Dung:
  python tao_giong.py <loi.txt> <out.mp3> [--preset giong-be|nu-nhanh|nu-vua|nam-diu]
"""
import threading
import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import runtime_guard as _rg
except ImportError:
    _rg = None

# Luu y quan trong:
# Microsoft Edge ReadAloud (speech.platform.bing.com) thuong ngat ket noi 'close code 1006, received: turn.start, response'
# khi SSML truyen pitch != '+0Hz' hoac rate cao (+24%). Do do TOAN BO 4 preset deu goi Edge TTS voi pitch='+0Hz' va rate on dinh,
# sau do xu ly chinh xac cao do & toc do bang bo loc DSP FFmpeg cuc bo (nhanh, on dinh va dong nhat chat am 100%).
PRESETS = {
    # VieNeu Truc Ly - Ban "thanh": nang tong 6%, lam sang am, nen nhe, doc sat nhip, toc do x1.15 sau khi nang tong
    "truc-ly-thanh": {
        "engine": "vieneu",          # giong Truc Ly THAT (VieNeu-TTS); chua cai VieNeu -> tu lui ve Edge HoaiMy
        "vieneu_voice": "Trúc Ly",
        "gender": "female",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+0%",
        "pitch": "+0Hz",
        "dsp": "aresample=44100,asetrate=44100*1.06,aresample=44100,atempo=1.085,highpass=f=110,treble=g=2.5:f=3200,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120:makeup=2,silenceremove=stop_periods=-1:stop_duration=0.11:stop_threshold=-38dB",
    },
    # Giong be chuan CapCut: nang formant + pitch 1.32x (+4.8 semitones) + cat khoang nghi lien hoi (GIU NGUYEN 100%)
    "giong-be": {
        "gender": "female",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+6%",
        "pitch": "+0Hz",
        "dsp": "aresample=44100,asetrate=44100*1.32,aresample=44100,atempo=0.90,silenceremove=stop_periods=-1:stop_duration=0.12:stop_threshold=-38dB,treble=g=2.5:f=3500",
    },
    # Giong nu tre soi noi: sang giong nhe (+4% formant/pitch ~ +5Hz) + nhip nhanh soi noi (+17% so voi goc)
    "nu-nhanh": {
        "gender": "female",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+6%",
        "pitch": "+0Hz",
        "dsp": "aresample=44100,asetrate=44100*1.035,aresample=44100,atempo=1.13,silenceremove=stop_periods=-1:stop_duration=0.14:stop_threshold=-38dB",
    },
    # Giong nu vua tu nhien: cao do tu nhien (+1.5% ~ +2Hz) + nhip vua phai (+12% so voi goc)
    "nu-vua": {
        "gender": "female",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+6%",
        "pitch": "+0Hz",
        "dsp": "aresample=44100,asetrate=44100*1.015,aresample=44100,atempo=1.045,silenceremove=stop_periods=-1:stop_duration=0.20:stop_threshold=-40dB",
    },
    # Giong nam tram diem tinh: giong nam + nhip +14% + cat khoang nghi gon
    "nam-diu": {
        "gender": "male",
        "voice": "vi-VN-NamMinhNeural",
        "rate": "+0%",
        "pitch": "+0Hz",
        "dsp": "aresample=44100,atempo=1.14,silenceremove=stop_periods=-1:stop_duration=0.18:stop_threshold=-38dB",
    },
}

# Tang so nay khi logic chia nhip/DSP thay doi de Studio khong dung lai voice cu.
EXPRESSIVE_VERSION = 6

# Ba muc nhịp/độ rõ. "clear" giảm pitch và tốc độ để giữ nguyên phụ âm tiếng Việt;
# "fast" giữ chất giọng TikTok cũ cho người dùng muốn nhịp thật nhanh.
VOICE_STYLE_DSPS = {
    "clear": {
        "truc-ly-thanh": "aresample=44100,asetrate=44100*1.06,aresample=44100,atempo=1.085,highpass=f=110,treble=g=2.2:f=3200,acompressor=threshold=-18dB:ratio=2.2:attack=10:release=120:makeup=1.8,silenceremove=stop_periods=-1:stop_duration=0.13:stop_threshold=-40dB",
        "giong-be": "aresample=44100,asetrate=44100*1.20,aresample=44100,atempo=0.98,silenceremove=stop_periods=-1:stop_duration=0.19:stop_threshold=-42dB",
        "nu-nhanh": "aresample=44100,asetrate=44100*1.02,aresample=44100,atempo=1.12,silenceremove=stop_periods=-1:stop_duration=0.19:stop_threshold=-42dB",
        "nu-vua": "aresample=44100,asetrate=44100*1.01,aresample=44100,atempo=1.08,silenceremove=stop_periods=-1:stop_duration=0.21:stop_threshold=-43dB",
        "nam-diu": "aresample=44100,atempo=1.11,silenceremove=stop_periods=-1:stop_duration=0.21:stop_threshold=-42dB",
    },
    "balanced": {
        "truc-ly-thanh": "aresample=44100,asetrate=44100*1.06,aresample=44100,atempo=1.085,highpass=f=110,treble=g=2.5:f=3200,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120:makeup=2,silenceremove=stop_periods=-1:stop_duration=0.11:stop_threshold=-38dB",
        "giong-be": "aresample=44100,asetrate=44100*1.25,aresample=44100,atempo=0.97,silenceremove=stop_periods=-1:stop_duration=0.15:stop_threshold=-40dB,treble=g=1.0:f=3500",
        "nu-nhanh": "aresample=44100,asetrate=44100*1.025,aresample=44100,atempo=1.15,silenceremove=stop_periods=-1:stop_duration=0.16:stop_threshold=-40dB",
        "nu-vua": "aresample=44100,asetrate=44100*1.012,aresample=44100,atempo=1.09,silenceremove=stop_periods=-1:stop_duration=0.20:stop_threshold=-42dB",
        "nam-diu": "aresample=44100,atempo=1.15,silenceremove=stop_periods=-1:stop_duration=0.19:stop_threshold=-40dB",
    },
    "fast": {key: value["dsp"] for key, value in PRESETS.items()},
}

FALLBACK_TEMPOS = {"clear": 1.24, "balanced": 1.24, "fast": 1.24}


def _match_original_pace(dsp: str, original_dsp: str) -> str:
    def effective_tempo(filters: str) -> float:
        rate = re.search(r"asetrate=44100\*([\d.]+)", filters)
        tempo = re.search(r"atempo=([\d.]+)", filters)
        return (float(rate[1]) if rate else 1.0) * float(tempo[1])

    correction = effective_tempo(original_dsp) / effective_tempo(dsp)
    original_pause_filter = re.search(r"silenceremove=[^,]+", original_dsp)[0]
    return re.sub(
        r"silenceremove=[^,]+",
        f"atempo={correction:.8f},{original_pause_filter}",
        dsp,
    )


def get_voice_config(preset: str, clarity_mode: str = "clear", speed_mult: float = 1.0) -> dict:
    preset_key = preset if preset in PRESETS else "giong-be"
    style = clarity_mode if clarity_mode in VOICE_STYLE_DSPS else "clear"
    try:
        spd = max(0.85, min(1.35, float(speed_mult or 1.0)))
    except (TypeError, ValueError):
        spd = 1.0
    cfg = dict(PRESETS[preset_key])
    cfg["dsp"] = VOICE_STYLE_DSPS[style][preset_key]
    if style != "fast":
        cfg["dsp"] = _match_original_pace(cfg["dsp"], PRESETS[preset_key]["dsp"])
    if abs(spd - 1.0) > 0.001:
        cfg["dsp"] = f"{cfg['dsp']},atempo={spd:.4f}"
    cfg["speed_mult"] = round(spd, 3)
    cfg["fallback_tempo"] = round(FALLBACK_TEMPOS[style] * spd, 4)
    return cfg


def _get_temp_root() -> Path:
    env_p = os.environ.get("RN_TEMP_DIR")
    if env_p:
        p = Path(env_p)
        p.mkdir(parents=True, exist_ok=True)
        return p
    aff_tmp = Path(__file__).resolve().parents[4] / "temp"
    if aff_tmp.parent.exists():
        aff_tmp.mkdir(parents=True, exist_ok=True)
        return aff_tmp
    return Path(tempfile.gettempdir())


def _run_cmd(cmd: list, timeout: float = 60.0) -> subprocess.CompletedProcess:
    if _rg is not None:
        return _rg.run_subproc(cmd, timeout=timeout, check=True)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=True,
        creationflags=creationflags,
    )


def normalize_for_tts(text: str) -> str:
    """Chuan hoa cac cum tu de bi TTS doc sai (nhu 'size' -> 'sa-xi', '65x145' -> '65 dau nhan 145')."""
    t = (text or "").strip()
    # Giu xuong dong: pipeline expressive dung no nhu mot nhip nghi tu nhien.
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b\ufeff]", " ", t)
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"(\d+)\s*[xX×]\s*(\d+)", r"\1 nhân \2", t)
    unit_rules = [
        (r"(\d+)\s*cm\b", r"\1 xen-ti-mét"),
        (r"(\d+)\s*mm\b", r"\1 mi-li-mét"),
        (r"(\d+)\s*ml\b", r"\1 mi-li"),
        (r"(\d+)\s*kg\b", r"\1 ký"),
        (r"(\d+)\s*g\b", r"\1 gam"),
        (r"(\d+)\s*-\s*(\d+)\s*k\b", r"\1 đến \2 nghìn"),
        (r"(\d+)\s*k\b", r"\1 nghìn"),
    ]
    for pat, rep in unit_rules:
        t = re.sub(pat, rep, t, flags=re.IGNORECASE)

    word_rules = [
        (r"\boversize\b", "ô-vơ-sai"),
        (r"\bsize\b", "sai"),
        (r"\bset\b", "sét"),
        (r"\bcombo\b", "com-bô"),
        (r"\bflash\s*sale\b", "phờ-lát seo"),
        (r"\bfreeship\b", "phờ-ri síp"),
        (r"\bdeal\b", "điu"),
        (r"\breview\b", "ri-viu"),
        (r"\bpicnic\b", "píc-níc"),
        (r"\bsexy\b", "xếch-xy"),
        (r"\bmini\b", "mi-ni"),
        (r"\btiktok\b", "tích tóc"),
    ]
    for pat, rep in word_rules:
        t = re.sub(pat, rep, t, flags=re.IGNORECASE)

    t = re.sub(r"[\U00010000-\U0010ffff]", "", t)
    t = re.sub(r"[^\S\n]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t


def _parse_expressive_segments(text: str) -> list:
    """Tach loi doc thanh cum co nhip rieng; / nghi nhe, // nghi ro."""
    marked = text.replace("\r\n", "\n").replace("\r", "\n")
    marked = re.sub(r"\s*//\s*", "\u241eLONG\u241e", marked)
    marked = re.sub(r"\s*/\s*", "\u241eSHORT\u241e", marked)
    marked = re.sub(r"\n+", "\u241eLINE\u241e", marked)
    marked = re.sub(r"(?<=[.!?\u2026;])\s+", "\u241eSENT\u241e", marked)
    pause_map = {"SHORT": 180, "LONG": 420, "LINE": 300, "SENT": 230}
    pieces = re.split(r"\u241e(SHORT|LONG|LINE|SENT)\u241e", marked)
    segments = []
    for piece in pieces:
        if not piece:
            continue
        if piece in pause_map:
            if segments:
                segments[-1]["pause_ms"] = max(segments[-1]["pause_ms"], pause_map[piece])
            continue
        spoken = piece.strip()
        if not spoken:
            continue
        kind, tempo, pitch = "normal", 1.0, 1.0
        if not segments:
            kind, tempo, pitch = "hook", 0.97, 1.012
        if spoken.endswith("?"):
            kind, tempo, pitch = "question", 0.96, 1.018
        elif spoken.endswith("!"):
            kind, tempo, pitch = "excited", 1.025, 1.012
        elif spoken.endswith(("...", "\u2026")):
            kind, tempo, pitch = "reflective", 0.94, 0.995
        segments.append({
            "text": spoken,
            "pause_ms": 260 if spoken.endswith((".", "!", "?", "\u2026")) else 160,
            "kind": kind,
            "tempo": tempo,
            "pitch": pitch,
        })
    if segments:
        segments[-1]["pause_ms"] = 0
    return segments


def probe_duration(path: str) -> float:
    p = _run_cmd(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        timeout=20.0,
    )
    dur = float(json.loads(p.stdout)["format"]["duration"])
    if dur <= 0.05:
        raise RuntimeError("File âm thanh tạo ra có thời lượng bằng 0.")
    return dur


def _split_tts_chunks(text: str, max_chars: int = 185) -> list:
    """Chia van ban dai thanh cac cum cau <= max_chars ky tu tai dau cau tu nhien."""
    sents = [s.strip() for s in re.split(r"(?<=[.!?…;])\s+", text) if s.strip()]
    if not sents:
        sents = [text.strip()]
    chunks = []
    cur = ""
    for s in sents:
        if len(s) > max_chars:
            # Tach tiep theo dau phay hoac khoang trang neu 1 cau qua dai
            words = s.split()
            for w in words:
                if len(cur) + len(w) + 1 <= max_chars:
                    cur = f"{cur} {w}".strip() if cur else w
                else:
                    if cur:
                        chunks.append(cur)
                    cur = w
        elif len(cur) + len(s) + 1 <= max_chars:
            cur = f"{cur} {s}".strip() if cur else s
        else:
            if cur:
                chunks.append(cur)
            cur = s
    if cur:
        chunks.append(cur)
    return chunks


async def _edge_stream_fast(text: str, out_mp3: str, voice: str, rate: str, pitch: str, first_chunk_timeout: float = 4.2) -> None:
    """Ket noi Edge TTS voi co che ngat nhanh (4.2s) neu gap node treo 1006 cua Microsoft."""
    import edge_tts

    comm = edge_tts.Communicate(
        text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        connect_timeout=6,
        receive_timeout=8,
        max_retries=0,
    )
    agen = comm.stream()
    buf = bytearray()
    try:
        first = await asyncio.wait_for(agen.__anext__(), timeout=first_chunk_timeout)
        if first.get("type") == "audio":
            buf.extend(first["data"])
        while True:
            try:
                msg = await asyncio.wait_for(agen.__anext__(), timeout=6.0)
                if msg.get("type") == "audio":
                    buf.extend(msg["data"])
            except StopAsyncIteration:
                break
        if len(buf) < 512:
            raise RuntimeError("Edge TTS trả về âm thanh rỗng.")
        Path(out_mp3).write_bytes(bytes(buf))
    finally:
        try:
            await asyncio.wait_for(agen.aclose(), timeout=1.5)
        except Exception:
            pass
        await asyncio.sleep(0.05)


def _try_edge_tts(text: str, raw_tmp: str, cfg: dict, max_attempts: int = 3) -> tuple:
    """Thu goi Edge TTS (toi da 3 lan nhanh, ~3-4s/lan). Tra ve (True, '') neu thanh cong, (False, ly_do) neu bi Microsoft chan 1006."""
    delays = (0.6, 1.2)
    last_err = None
    for attempt in range(1, max_attempts + 1):
        try:
            if os.path.exists(raw_tmp):
                try:
                    os.unlink(raw_tmp)
                except OSError:
                    pass
            # Neu doan van dai va lan 1 bi ngat 1006 -> chia thanh 2-3 cum cau ngan o lan thu tiep theo de vuot gioi han frame SSML
            if attempt >= 2 and len(text) > 260:
                sub_chunks = _split_tts_chunks(text, max_chars=240)
                temp_root = _get_temp_root()
                part_files = []
                list_file = temp_root / f"_edge_parts_{os.getpid()}.txt"
                try:
                    for idx, ch in enumerate(sub_chunks):
                        pf = temp_root / f"_edge_p_{os.getpid()}_{idx}.mp3"
                        asyncio.run(_edge_stream_fast(ch, str(pf), cfg["voice"], cfg["rate"], cfg["pitch"]))
                        part_files.append(pf)
                    list_file.write_text(
                        "\n".join(f"file '{str(p).replace(chr(92), '/')}'" for p in part_files),
                        encoding="utf-8",
                    )
                    _run_cmd(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", raw_tmp], timeout=25.0)
                finally:
                    for pf in part_files:
                        pf.unlink(missing_ok=True)
                    list_file.unlink(missing_ok=True)
            else:
                asyncio.run(_edge_stream_fast(text, raw_tmp, cfg["voice"], cfg["rate"], cfg["pitch"]))

            if os.path.isfile(raw_tmp) and os.path.getsize(raw_tmp) >= 512:
                return True, ""
        except (ValueError, TypeError, KeyError, ImportError):
            raise
        except Exception as e:
            last_err = e
            if attempt < max_attempts:
                time.sleep(delays[min(attempt - 1, len(delays) - 1)])
    return False, str(last_err or "Edge TTS closed 1006")


def _fallback_google_female_vi(text: str, raw_tmp: str, tempo: float = 1.10) -> None:
    """Du phong 100% mien phi cho giong NU (giong-be, nu-nhanh, nu-vua) khi Microsoft Edge TTS chan IP (code 1006).
    Dung giong nu tieng Viet chuan cua Google + can chinh nhip co so atempo=1.24 de khop 100% nhip HoaiMyNeural truoc khi qua DSP!
    """
    temp_root = _get_temp_root()
    chunks = _split_tts_chunks(text, max_chars=180)
    part_files = []
    list_file = temp_root / f"_gtts_list_{os.getpid()}.txt"
    joined_tmp = temp_root / f"_gtts_join_{os.getpid()}.mp3"
    try:
        for idx, ch in enumerate(chunks):
            part_bytes = None
            last_e = None
            for client in ("tw-ob", "gtx"):
                for retry_i in range(2):
                    try:
                        url = f"https://translate.googleapis.com/translate_tts?ie=UTF-8&tl=vi&client={client}&q={urllib.parse.quote(ch)}"
                        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                        with urllib.request.urlopen(req, timeout=12) as r:
                            data = r.read()
                        if data and len(data) > 256:
                            part_bytes = data
                            break
                    except Exception as e:
                        last_e = e
                        time.sleep(0.4 * (retry_i + 1))
                if part_bytes:
                    break
            if not part_bytes:
                raise RuntimeError(f"Không thể tải âm thanh giọng đọc dự phòng: {last_e}")
            pf = temp_root / f"_gtts_p_{os.getpid()}_{idx}.mp3"
            pf.write_bytes(part_bytes)
            part_files.append(pf)

        list_file.write_text(
            "\n".join(f"file '{str(p).replace(chr(92), '/')}'" for p in part_files),
            encoding="utf-8",
        )
        _run_cmd(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(joined_tmp)], timeout=30.0)
        # Can toc do giong nu co so Google (von doc cham ~2.9 chu/s) len 1.24x de khop khit nhip HoaiMyNeural (+6%) truoc khi qua DSP preset!
        _run_cmd(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(joined_tmp),
                "-af", f"silenceremove=stop_periods=-1:stop_duration=0.22:stop_threshold=-42dB,atempo={tempo:.3f}",
                "-b:a", "128k", str(raw_tmp),
            ],
            timeout=30.0,
        )
    finally:
        for pf in part_files:
            pf.unlink(missing_ok=True)
        list_file.unlink(missing_ok=True)
        joined_tmp.unlink(missing_ok=True)


def _fallback_windows_onecore_male_vi(text: str, raw_tmp: str) -> None:
    """Du phong 100% mien phi & offline cho giong NAM ('nam-diu') bang giong nam Microsoft An (Windows 11 OneCore vi-VN)."""
    ps1 = Path(__file__).resolve().parent / "onecore_tts.ps1"
    if not ps1.is_file():
        raise RuntimeError("Thiếu script giọng nam nội bộ onecore_tts.ps1.")
    temp_root = _get_temp_root()
    txt_p = temp_root / f"_onecore_txt_{os.getpid()}.txt"
    wav_p = temp_root / f"_onecore_wav_{os.getpid()}.wav"
    try:
        txt_p.write_text(text, encoding="utf-8")
        _run_cmd(
            [
                "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", str(ps1),
                "-TextPath", str(txt_p),
                "-OutWav", str(wav_p),
            ],
            timeout=35.0,
        )
        if not wav_p.is_file() or wav_p.stat().st_size < 1024:
            raise RuntimeError("Windows OneCore không tạo được dữ liệu âm thanh giọng nam.")
        _run_cmd(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(wav_p), "-b:a", "128k", str(raw_tmp)], timeout=30.0)
    finally:
        txt_p.unlink(missing_ok=True)
        wav_p.unlink(missing_ok=True)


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



def _get_cached_base_path(temp_root: Path, text: str, cfg: dict) -> Path:
    cache_dir = temp_root / "cache_tts_base"
    cache_dir.mkdir(parents=True, exist_ok=True)
    key_raw = f"{cfg.get('engine','edge')}|{cfg.get('gender','female')}|{cfg['voice']}|{cfg['rate']}|{cfg['pitch']}|{text}"
    sig = hashlib.sha256(key_raw.encode("utf-8")).hexdigest()[:24]
    return cache_dir / f"base_{sig}.mp3"


def _prune_base_cache(cache_dir: Path, keep: int = 12) -> None:
    try:
        items = sorted(cache_dir.glob("base_*.mp3"), key=lambda x: x.stat().st_mtime)
        for old_p in items[:-keep]:
            old_p.unlink(missing_ok=True)
    except OSError:
        pass


def _synthesize_base(text: str, raw_tmp: str, cfg: dict, preset_key: str, force_engine: str = "") -> str:
    """Tao/copy voice goc cho mot cum loi va tra ve engine da dung."""
    temp_root = _get_temp_root()
    base_cache_p = _get_cached_base_path(temp_root, text, cfg)
    if base_cache_p.is_file() and base_cache_p.stat().st_size > 1024:
        shutil.copy2(base_cache_p, raw_tmp)
        return "cached-base"

    engine_used = "edge-tts"
    if cfg.get("engine") == "vieneu" and not force_engine and _vieneu_available():
        try:
            wav_tmp = raw_tmp + ".vieneu.wav"
            _tao_vieneu(text, cfg.get("vieneu_voice", "Trúc Ly"), wav_tmp)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", wav_tmp, "-ar", "44100", "-ac", "1", "-b:a", "192k", raw_tmp],
                           check=True, capture_output=True, timeout=120)
            os.remove(wav_tmp)
            if os.path.isfile(raw_tmp) and os.path.getsize(raw_tmp) > 1024:
                try:
                    shutil.copy2(raw_tmp, base_cache_p)
                except OSError:
                    pass
                return "vieneu-truc-ly"
        except Exception as e:
            if _rg is not None:
                _rg.log_info(f"VieNeu loi, dung Edge thay the: {str(e)[:160]}")
    if force_engine:
        ok_edge, edge_err = False, ""
    else:
        # Mot lan that bai se khoa fallback cho cac cum sau de tranh moi cau
        # lai cho Edge timeout.
        ok_edge, edge_err = _try_edge_tts(text, raw_tmp, cfg, max_attempts=2)
    if not ok_edge:
        if cfg.get("gender") == "male":
            _fallback_windows_onecore_male_vi(text, raw_tmp)
            engine_used = "onecore-vi-male"
        else:
            _fallback_google_female_vi(text, raw_tmp, float(cfg.get("fallback_tempo", 1.10)))
            engine_used = "google-vi-female"
        if _rg is not None and not force_engine:
            _rg.log_info(f"TTS fallback activated for preset={preset_key} -> {engine_used} (Edge reason: {edge_err[:120]})")
    if os.path.isfile(raw_tmp) and os.path.getsize(raw_tmp) > 1024:
        try:
            shutil.copy2(raw_tmp, base_cache_p)
            _prune_base_cache(base_cache_p.parent, keep=24)
        except OSError:
            pass
    return engine_used


def generate_voice(raw_text: str, out_mp3: str, preset: str = "giong-be", normalize: bool = True, clarity_mode: str = "clear", speed_mult: float = 1.0) -> dict:
    preset_key = (preset or "giong-be").strip()
    if preset_key not in PRESETS:
        raise ValueError(f"Chế độ giọng '{preset_key}' không hợp lệ.")
    clarity_mode = clarity_mode if clarity_mode in VOICE_STYLE_DSPS else "clear"
    cfg = get_voice_config(preset_key, clarity_mode, speed_mult=speed_mult)

    if not raw_text or not raw_text.strip():
        raise ValueError("Nội dung lời đọc đang trống, không thể tạo giọng!")
    text = normalize_for_tts(raw_text) if normalize else raw_text.strip()
    if not text or not re.search(r"[a-zA-ZÀ-ỹ0-9]", text):
        raise ValueError("Lời đọc sau chuẩn hóa không có chữ hợp lệ để phát âm!")

    out_path = Path(out_mp3).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    temp_root = _get_temp_root()

    segments = _parse_expressive_segments(text)
    if not segments:
        raise ValueError("Lá»i Ä‘á»c khÃ´ng cÃ³ cá»¥m tá»« nÃ o Ä‘á»ƒ phÃ¡t Ã¢m!")
    work_dir = Path(tempfile.mkdtemp(prefix="_tts_expr_", dir=str(temp_root)))
    engine_names = []
    try:
        concat_items = []
        forced_fallback = ""
        sentence_times = []   # moc thoi gian tung cum loi trong file giong cuoi (de cat canh dung luc het cau)
        cur_t = 0.0
        for idx, segment in enumerate(segments):
            raw_part = work_dir / f"raw_{idx:03d}.mp3"
            wav_part = work_dir / f"voice_{idx:03d}.wav"
            used_engine = _synthesize_base(segment["text"], str(raw_part), cfg, preset_key, forced_fallback)
            engine_names.append(used_engine)
            if used_engine in ("google-vi-female", "onecore-vi-male"):
                forced_fallback = used_engine
            filters = [cfg["dsp"]] if cfg.get("dsp") else []
            pitch = float(segment["pitch"])
            tempo = float(segment["tempo"])
            if abs(pitch - 1.0) > 0.0001:
                filters.extend([f"asetrate=44100*{pitch:.5f}", "aresample=44100", f"atempo={1.0 / pitch:.5f}"])
            if abs(tempo - 1.0) > 0.0001:
                filters.append(f"atempo={tempo:.5f}")
            filters.append("aformat=sample_rates=44100:sample_fmts=s16:channel_layouts=mono")
            _run_cmd(
                ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(raw_part), "-af", ",".join(filters), "-c:a", "pcm_s16le", str(wav_part)],
                timeout=45.0,
            )
            concat_items.append(wav_part)
            try:
                seg_d = probe_duration(str(wav_part))
            except Exception:
                seg_d = 0.0
            sentence_times.append({"text": segment["text"], "start": round(cur_t, 3), "end": round(cur_t + seg_d, 3)})
            cur_t += seg_d + int(segment["pause_ms"]) / 1000.0
            pause_ms = int(segment["pause_ms"])
            if pause_ms > 0:
                silence_part = work_dir / f"pause_{idx:03d}.wav"
                _run_cmd([
                    "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
                    "-i", "anullsrc=r=44100:cl=mono", "-t", f"{pause_ms / 1000:.3f}",
                    "-c:a", "pcm_s16le", str(silence_part),
                ], timeout=15.0)
                concat_items.append(silence_part)

        concat_file = work_dir / "concat.txt"
        concat_file.write_text(
            "\n".join(f"file '{str(p).replace(chr(92), '/')}'" for p in concat_items),
            encoding="utf-8",
        )
        joined_wav = work_dir / "joined.wav"
        _run_cmd(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(joined_wav)], timeout=45.0)
        _run_cmd(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(joined_wav), "-b:a", "128k", str(out_path)], timeout=45.0)
        dur = probe_duration(str(out_path))
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    words = len(raw_text.split())
    unique_engines = list(dict.fromkeys(engine_names))
    engine_used = unique_engines[0] if len(unique_engines) == 1 else "+".join(unique_engines)
    return {
        "path": str(out_path),
        "duration": dur,
        "words": words,
        "wps": words / dur if dur > 0 else 0,
        "normalized_text": text,
        "preset": preset_key,
        "engine": engine_used,
        "expressive": True,
        "segments": len(segments),
        "sentence_times": sentence_times,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Tao giong doc AI tieng Viet (co preset Giong be)")
    ap.add_argument("input_txt", help="Tep van ban chua loi doc (UTF-8)")
    ap.add_argument("out_mp3", help="Tep MP3 dau ra")
    ap.add_argument("--preset", choices=list(PRESETS.keys()), default="giong-be")
    ap.add_argument("--no-norm", action="store_true", help="Khong chuan hoa tu dong")
    args = ap.parse_args()

    raw_text = Path(args.input_txt).read_text(encoding="utf-8-sig").strip()
    res = generate_voice(raw_text, args.out_mp3, preset=args.preset, normalize=not args.no_norm)
    print(f"Da tao giong ({args.preset} / {res['engine']}): {res['path']}")
    print(f"  Thoi luong: {res['duration']:.2f}s | So chu: {res['words']} | Toc do: {res['wps']:.2f} chu/giay")


if __name__ == "__main__":
    main()
