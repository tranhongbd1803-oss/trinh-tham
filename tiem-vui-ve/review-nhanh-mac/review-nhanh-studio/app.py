r"""Review Nhanh Studio — Ung dung Web doc lap tren may tinh (giong CapCut thu gon)
chuyen dung de dung video Review Nhanh:
  1. Tai hang loat clip nguon len -> Ghi luong truc tiep xuong D:\AFF\temp, tu dong quet canh, cat sach, xen ke & can khung 1080:1230.
  2. Xem truoc truc tiep Khung xanh bac ha (co lop phu mo) + The chu (co tai su dung cache).
  3. Tao san 'Giong be' (giong CapCut) + ghep nhac nen tiktok.mp4 (12%) chuan -14 LUFS.
  4. Xuat ra file tam, kiem tra FFprobe hop le roi dua sang D:\AFF\output (khong ghi de file cu, tu don sach file tam).

Chay: python app.py   (mo http://127.0.0.1:8686)
"""
from contextlib import contextmanager
import gc
import hashlib
import json
import mimetypes
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import unicodedata
import concurrent.futures
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parent
WORKSPACE_DIR = STUDIO_DIR.parent
SKILL_DIR = WORKSPACE_DIR / ".agents" / "skills" / "review-nhanh-video-v3"
SCRIPTS_DIR = SKILL_DIR / "scripts"
ASSETS_DIR = SKILL_DIR / "assets"
OUTPUT_DIR = WORKSPACE_DIR / "output"
CONFIG_PATH = STUDIO_DIR / "config.json"
STUDIO_INSTANCE_ID = os.environ.get("RN_INSTANCE_ID") or "eea6361df92344b4"

sys.path.insert(0, str(SCRIPTS_DIR))
# Studio dat sau cung o vi tri uu tien de dung ban dung.py da nang cap;
# cac module chi co trong skill (tao_giong, ve_the...) van duoc tim thay.
sys.path.insert(0, str(STUDIO_DIR))

import runtime_guard  # noqa: E402
import security_store  # noqa: E402

TEMP_ROOT = runtime_guard.TEMP_ROOT
PROJECTS_DIR = runtime_guard.SESSIONS_DIR
JOBS_TEMP_DIR = runtime_guard.JOBS_TEMP_DIR
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

import auto_cutter  # noqa: E402
import auto_script  # noqa: E402
import dung  # noqa: E402
import tao_giong  # noqa: E402

# Giu cac phien da tai/phan tich du lau cho hang doi chay qua dem va sang hom sau duyet.
# Sau khi xuat thanh cong, tuy chon auto_clean_clips van don file nang ngay lap tuc.
SESSION_MAX_AGE_SEC = 24 * 3600
JOB_TTL_SEC = 45 * 60
MAX_FINISHED_JOBS = 50
ALLOWED_VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".mp4"}

JOBS = {}
JOBS_LOCK = threading.Lock()

# Chi cho phep 1 tac vu nang (Whisper phan tich hoac FFmpeg render) chay tai mot thoi diem
HEAVY_STATE_LOCK = threading.Lock()
ACTIVE_HEAVY_JOB_ID = None
ACTIVE_HEAVY_SIG = None  # (kind, session_id)

# Dem tham chieu phien dang duoc su dung de ngan xoa nham phien/file dang chay
SESSION_REF_LOCK = threading.Lock()
SESSION_REFS = {}


def set_windows_sleep_block(enabled: bool) -> bool:
    """Keep Windows awake while Studio runs, without forcing the display on."""
    if os.name != "nt":
        return False
    try:
        import ctypes

        es_continuous = 0x80000000
        es_system_required = 0x00000001
        flags = es_continuous | (es_system_required if enabled else 0)
        return bool(ctypes.windll.kernel32.SetThreadExecutionState(flags))
    except Exception as exc:
        runtime_guard.log_error(f"Khong the thay doi che do Sleep cua Windows: {exc}")
        return False


@contextmanager
def use_session(session_id: str):
    sid = security_store.sanitize_session_id(session_id)
    if sid:
        with SESSION_REF_LOCK:
            SESSION_REFS[sid] = SESSION_REFS.get(sid, 0) + 1
    try:
        yield sid
    finally:
        if sid:
            with SESSION_REF_LOCK:
                cur = SESSION_REFS.get(sid, 0) - 1
                if cur <= 0:
                    SESSION_REFS.pop(sid, None)
                else:
                    SESSION_REFS[sid] = cur


def is_session_busy(session_id: str) -> bool:
    sid = security_store.sanitize_session_id(session_id)
    if not sid:
        return False
    with SESSION_REF_LOCK:
        return SESSION_REFS.get(sid, 0) > 0


def sweep_old_sessions_and_jobs() -> None:
    """Giai phong du lieu JOBS cu khoi RAM; giu nguyen du lieu nguon & voice trong thu muc luu co dinh."""
    now = time.time()

    with JOBS_LOCK:
        stale_ids = [
            jid for jid, j in JOBS.items()
            if j.get("status") in ("done", "error", "cancelled") and now - j.get("updated_at", now) > JOB_TTL_SEC
        ]
        for jid in stale_ids:
            JOBS.pop(jid, None)
        finished = [
            (j.get("updated_at", 0.0), jid)
            for jid, j in JOBS.items()
            if j.get("status") in ("done", "error", "cancelled")
        ]
        if len(finished) > MAX_FINISHED_JOBS:
            finished.sort()
            for _, jid in finished[: len(finished) - MAX_FINISHED_JOBS]:
                JOBS.pop(jid, None)


def cleanup_startup_orphans(preserve_recent_sec: float = 0.0) -> None:
    """Don sach thu muc tac vu do dang va cac phien tam bi bo do tu lan chay truoc."""
    now = time.time()
    for d in list(JOBS_TEMP_DIR.iterdir()):
        runtime_guard.safe_rmtree(d)

    # Chinh sach luu tru gon: temp chi la noi xu ly, khong phai kho luu.
    # Giu lai hai thu muc he thong rong va file log nho dang mo; xoa cache,
    # file test, overlay, voice va moi thu muc trung gian bo lai.
    for item in list(TEMP_ROOT.iterdir()):
        if item in (PROJECTS_DIR, JOBS_TEMP_DIR, runtime_guard.LOG_PATH):
            continue
        if item.is_dir():
            runtime_guard.safe_rmtree(item)
        else:
            runtime_guard.safe_unlink(item)


def purge_render_caches() -> bool:
    """Xoa cache anh/the/voice sau render; thanh pham duy nhat nam trong output."""
    ok = True
    for name in ("cache_overlays", "cache_cards", "cache_tts_base"):
        ok = runtime_guard.safe_rmtree(TEMP_ROOT / name) and ok
    return ok


def slugify(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "video-review-nhanh")
    s = s.replace("đ", "d").replace("Đ", "D")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return (s[:64].strip("-")) or "video-review-nhanh"


def get_gemini_key(payload: dict) -> str:
    """Uu tien key vua nhap tren trang; neu bo trong thi lay tu Windows Credential Manager / DPAPI."""
    k = (payload.get("gemini_api_key") or "").strip()
    return k or security_store.migrate_and_get_api_key(CONFIG_PATH)


def update_job(job_id: str, **kwargs):
    now = time.time()
    with JOBS_LOCK:
        if kwargs.get("status") in ("running", "done") or "status" not in kwargs:
            runtime_guard.check_job_cancelled()
        if job_id not in JOBS:
            JOBS[job_id] = {"created_at": now, "cancel_event": threading.Event()}
        JOBS[job_id].update(kwargs)
        JOBS[job_id]["updated_at"] = now


def finish_cancelled_job(job_id: str):
    if runtime_guard.job_context.cancel_event.is_set():
        update_job(job_id, status="cancelled", step="Đã hủy tác vụ.")


def try_acquire_heavy_job(kind: str, session_id: str) -> tuple:
    """Khoa tac vu nang tai backend:
    - Neu cung (kind, session_id) dang chay -> tra ve (False, existing_job_id, True) de ket noi lai, chong bam trung.
    - Neu tac vu khac dang chay -> tra ve (False, active_job_id, False).
    - Neu ranh -> dang ky job_id moi va tra ve (True, new_job_id, False).
    """
    global ACTIVE_HEAVY_JOB_ID, ACTIVE_HEAVY_SIG
    sig = (kind, session_id or "")
    with HEAVY_STATE_LOCK:
        if ACTIVE_HEAVY_JOB_ID is not None:
            with JOBS_LOCK:
                cur_j = JOBS.get(ACTIVE_HEAVY_JOB_ID, {})
                still_running = cur_j.get("status") == "running"
            if still_running:
                if ACTIVE_HEAVY_SIG == sig and session_id:
                    return False, ACTIVE_HEAVY_JOB_ID, True
                return False, ACTIVE_HEAVY_JOB_ID, False
            ACTIVE_HEAVY_JOB_ID = None
            ACTIVE_HEAVY_SIG = None

        new_jid = uuid.uuid4().hex[:10]
        ACTIVE_HEAVY_JOB_ID = new_jid
        ACTIVE_HEAVY_SIG = sig
        update_job(new_jid, status="running", kind=kind, session_id=session_id, progress=4, step="Đang khởi tạo tác vụ...")
        return True, new_jid, False


def release_heavy_job(job_id: str) -> None:
    global ACTIVE_HEAVY_JOB_ID, ACTIVE_HEAVY_SIG
    with HEAVY_STATE_LOCK:
        if ACTIVE_HEAVY_JOB_ID == job_id:
            ACTIVE_HEAVY_JOB_ID = None
            ACTIVE_HEAVY_SIG = None


def load_session_meta(s_dir: Path) -> dict:
    mp = s_dir / "session_meta.json"
    if mp.is_file():
        try:
            return json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"clips": [], "hashes": {}, "custom_voice": None, "custom_bgm": None}


def save_session_meta(s_dir: Path, meta: dict) -> None:
    s_dir.mkdir(parents=True, exist_ok=True)
    mp = s_dir / "session_meta.json"
    tmp_p = s_dir / "session_meta.tmp"
    tmp_p.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_p, mp)


def compute_card_sig(dong1: str, dong2: str, mota: str, upper: bool) -> str:
    khung_p = ASSETS_DIR / "khung-linh.png"
    k_mtime = khung_p.stat().st_mtime_ns if khung_p.exists() else 0
    raw = json.dumps([dong1 or "", dong2 or "", mota or "", bool(upper), k_mtime], ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def get_or_render_card(s_dir: Path, dong1: str, dong2: str, mota: str, upper: bool, need_composite: bool = False) -> tuple:
    """Tai su dung anh the chu PNG neu noi dung va thiet lap khong thay doi (khong goi PowerShell lap lai)."""
    s_dir.mkdir(parents=True, exist_ok=True)
    sig = compute_card_sig(dong1, dong2, mota, upper)
    sig_file = s_dir / "card_sig.txt"
    the_png = s_dir / "preview_the.png"
    comp_png = s_dir / "preview_card_full.png"

    cached_sig = sig_file.read_text(encoding="utf-8").strip() if sig_file.is_file() else ""
    if cached_sig != sig or not the_png.is_file() or the_png.stat().st_size == 0:
        cmd = [
            sys.executable,
            str(SCRIPTS_DIR / "ve_the.py"),
            dong1 or " ",
            dong2 or " ",
            mota or " ",
            str(the_png),
        ]
        if not upper:
            cmd.append("--no-upper")
        runtime_guard.run_subproc(cmd, timeout=45.0, check=True)
        runtime_guard.safe_unlink(comp_png)
        sig_file.write_text(sig, encoding="utf-8")

    if need_composite and (not comp_png.is_file() or comp_png.stat().st_size == 0):
        runtime_guard.run_subproc(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-i", str(ASSETS_DIR / "khung-linh.png"),
                "-i", str(the_png),
                "-filter_complex", "[0:v][1:v]overlay=0:0",
                "-frames:v", "1", str(comp_png),
            ],
            timeout=30.0,
            check=True,
        )
    return the_png, comp_png, sig


def compute_voice_sig(raw_text: str, preset: str, clarity_mode: str = "clear", speed_mult: float = 1.0) -> str:
    cfg = tao_giong.get_voice_config(preset, clarity_mode, speed_mult=speed_mult)
    norm = tao_giong.normalize_for_tts(raw_text)
    raw = json.dumps([norm, preset, clarity_mode, round(float(speed_mult or 1.0), 3), cfg, getattr(tao_giong, "EXPRESSIVE_VERSION", 1)], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


VOICE_DISPLAY_NAMES = {
    "truc-ly-thanh": "VieNeu Trúc Ly (Bản Thanh)",
    "giong-be": "Giọng bé",
    "nu-nhanh": "Giọng nữ trẻ sôi nổi",
    "nu-vua": "Giọng nữ vừa tự nhiên",
    "nam-diu": "Giọng nam trầm điềm tĩnh",
}


def _extract_tiktok_urls(raw_urls) -> list:
    if isinstance(raw_urls, str):
        candidates = re.findall(r"https?://[^\s\"'<>]+", raw_urls)
    elif isinstance(raw_urls, list):
        candidates = []
        for entry in raw_urls:
            candidates.extend(re.findall(r"https?://[^\s\"'<>]+", str(entry or "")))
    else:
        return []
    seen = set()
    clean = []
    for u in candidates:
        u_clean = u.strip().rstrip(".,;)]}")
        low = u_clean.lower()
        if not any(dom in low for dom in ("tiktok.com", "douyin.com")):
            continue
        if u_clean not in seen:
            seen.add(u_clean)
            clean.append(u_clean)
        if len(clean) >= 15:
            break
    return clean


_TIKWM_API_LOCK = threading.Lock()
_TIKWM_LAST_CALL = 0.0


def _fetch_tikwm_info(url: str, ua: str) -> dict:
    global _TIKWM_LAST_CALL
    api_url = f"https://www.tikwm.com/api/?url={urllib.parse.quote(url, safe='')}&hd=1"
    for attempt in range(2):
        with _TIKWM_API_LOCK:
            now = time.monotonic()
            wait = 1.25 - (now - _TIKWM_LAST_CALL)
            if wait > 0:
                time.sleep(wait)
            _TIKWM_LAST_CALL = time.monotonic()
            req = urllib.request.Request(api_url, headers={"User-Agent": ua, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                info = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(info, dict) and isinstance(info.get("data"), dict):
            return info
        msg = str((info or {}).get("msg", "")).lower() if isinstance(info, dict) else ""
        if attempt == 0 and ("limit" in msg or "second" in msg or (isinstance(info, dict) and info.get("code") == -1)):
            time.sleep(1.5)
            continue
        return info if isinstance(info, dict) else {}
    return {}


def _download_single_tiktok(url: str, stage_dir: Path, idx: int) -> tuple:
    """Tai 1 video TikTok khong watermark ve thu muc tam (uu tien tikwm API co gian cach rate-limit, du phong yt-dlp)."""
    ua = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    vid_id_m = re.search(r"/video/(\d+)", url)
    slug = vid_id_m.group(1) if vid_id_m else f"{idx:02d}_{uuid.uuid4().hex[:6]}"
    out_file = stage_dir / f"tiktok_{slug}.mp4"
    last_err = None

    # 1. Uu tien tikwm.com API (nhanh, khong watermark, gian cach 1.25s tranh rate limit 1 req/s)
    try:
        info = _fetch_tikwm_info(url, ua)
        data_obj = info.get("data") if isinstance(info, dict) else None
        mp4_url = None
        if isinstance(data_obj, dict):
            mp4_url = data_obj.get("hdplay") or data_obj.get("play") or data_obj.get("wmplay")
            if mp4_url and str(mp4_url).startswith("/"):
                mp4_url = "https://www.tikwm.com" + str(mp4_url)
            if data_obj.get("id"):
                slug = str(data_obj["id"])
                out_file = stage_dir / f"tiktok_{slug}.mp4"
        if mp4_url:
            vreq = urllib.request.Request(str(mp4_url), headers={"User-Agent": ua, "Referer": "https://www.tikwm.com/"})
            with urllib.request.urlopen(vreq, timeout=60) as vresp, open(out_file, "wb") as fout:
                shutil.copyfileobj(vresp, fout, length=262144)
            if out_file.is_file() and out_file.stat().st_size > 10000:
                return out_file, f"tiktok_{slug}.mp4"
    except Exception as exc:
        last_err = exc
        runtime_guard.safe_unlink(out_file)

    # 2. Du phong yt-dlp (ho tro ca link rut gon vt.tiktok.com, vm.tiktok.com, link moi)
    try:
        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--no-playlist", "--no-warnings", "--quiet",
            "-f", "mp4/best[ext=mp4]/best",
            "--merge-output-format", "mp4",
            "-o", str(out_file),
            url,
        ]
        runtime_guard.run_subproc(cmd, timeout=90.0, check=True)
        if out_file.is_file() and out_file.stat().st_size > 10000:
            return out_file, f"tiktok_{slug}.mp4"
    except Exception as exc:
        last_err = exc
        runtime_guard.safe_unlink(out_file)

    raise RuntimeError(f"Không tải được link TikTok ({last_err or 'lỗi không xác định'})")


def get_or_generate_session_voice(s_dir: Path, raw_text: str, preset: str, clarity_mode: str = "clear", speed_mult: float = 1.0) -> dict:
    """Tai su dung file giong da tao trong cung phien neu loi doc, preset, chuan hoa va DSP khong doi."""
    s_dir.mkdir(parents=True, exist_ok=True)
    safe_preset = re.sub(r"[^a-zA-Z0-9_-]", "", preset or "giong-be") or "giong-be"
    safe_clarity = clarity_mode if clarity_mode in ("clear", "balanced", "fast") else "clear"
    try:
        safe_speed = max(0.85, min(1.35, float(speed_mult or 1.0)))
    except (TypeError, ValueError):
        safe_speed = 1.0
    sig = compute_voice_sig(raw_text, safe_preset, safe_clarity, speed_mult=safe_speed)
    spd_tag = f"x{int(round(safe_speed * 100))}"
    meta_p = s_dir / f"preview_voice_{safe_preset}_{safe_clarity}_{spd_tag}_meta.json"
    out_mp3 = s_dir / f"preview_voice_{safe_preset}_{safe_clarity}_{spd_tag}.mp3"

    if meta_p.is_file() and out_mp3.is_file() and out_mp3.stat().st_size > 1024:
        try:
            m = json.loads(meta_p.read_text(encoding="utf-8"))
            if m.get("sig") == sig and float(m.get("duration") or 0) > 0.2 and m.get("sentence_times"):
                m["path"] = str(out_mp3)
                m["filename"] = out_mp3.name
                m["cached"] = True
                return m
        except Exception:
            pass

    res = tao_giong.generate_voice(raw_text, str(out_mp3), preset=safe_preset, normalize=True, clarity_mode=safe_clarity, speed_mult=safe_speed)
    res["sig"] = sig
    res["filename"] = out_mp3.name
    res["cached"] = False
    meta_p.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


def validate_session_media_path(raw_path: str, proj_dir: Path) -> Path:
    """Chi cho phep doc clip/audio nam trong thu muc tam cua phien hien tai."""
    if not raw_path:
        raise ValueError("Đường dẫn file trống.")
    p = Path(raw_path).resolve()
    if not security_store.is_path_within(p, (proj_dir,)):
        raise ValueError("Từ chối truy cập đường dẫn nằm ngoài phiên làm việc hiện tại.")
    if not p.is_file():
        raise FileNotFoundError(f"Không tìm thấy file tài nguyên trong phiên: {p.name} (phiên có thể đã được dọn, hãy tải clip lên lại).")
    return p



def _plan_shots(edit_mode, vres, clips, target_duration, pace="nhanh", progress_cb=None, script_text="",
                timed_transcripts=None, gemini_api_key="", product_hint="", must_cover_audio=False):
    """Chon cach cat canh: moi cau mot canh (neu co moc cau cua giong doc) hoac cach cu."""
    st = (vres or {}).get("sentence_times") or []
    if edit_mode == "moi-cau" and st and hasattr(auto_cutter, "plan_cuts_theo_cau"):
        return auto_cutter.plan_cuts_theo_cau(
            clips, st, total_dur=float(target_duration), voice_delay=float(dung.VOICE_START_DELAY_SEC),
            progress_cb=progress_cb, timed_transcripts=timed_transcripts,
            gemini_api_key=gemini_api_key, product_hint=product_hint,
        )
    return auto_cutter.plan_auto_cuts(
        clips, target_duration=target_duration, pace=pace, progress_cb=progress_cb, script_text=script_text,
        timed_transcripts=timed_transcripts, gemini_api_key=gemini_api_key, product_hint=product_hint,
        must_cover_audio=must_cover_audio,
    )


def run_render_job(job_id: str, payload: dict):
    runtime_guard.job_context.cancel_event = JOBS[job_id]["cancel_event"]
    raw_sid = payload.get("session_id") or ""
    sid = security_store.sanitize_session_id(raw_sid) or uuid.uuid4().hex[:10]
    work_dir = JOBS_TEMP_DIR / f"render_{job_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    api_key_used = ""
    try:
        sweep_old_sessions_and_jobs()
        runtime_guard.ensure_disk_space(OUTPUT_DIR, min_free_mb=500.0)
        runtime_guard.ensure_disk_space(TEMP_ROOT, min_free_mb=500.0)

        with use_session(sid):
            proj_dir = (PROJECTS_DIR / sid).resolve()
            proj_dir.mkdir(parents=True, exist_ok=True)

            title1 = (payload.get("dong1") or "").strip()
            title2 = (payload.get("dong2") or "").strip()
            mota = (payload.get("mota") or "").strip()
            upper = bool(payload.get("upper", True))
            script_text = (payload.get("script") or "").strip()
            voice_mode = (payload.get("voice_mode") or "giong-be").strip()
            voice_clarity = (payload.get("voice_clarity") or "clear").strip()
            if voice_clarity not in ("clear", "balanced", "fast"):
                voice_clarity = "clear"
            try:
                voice_speed = max(0.85, min(1.35, float(payload.get("voice_speed", 1.0) or 1.0)))
            except (TypeError, ValueError):
                voice_speed = 1.0
            custom_voice = (payload.get("custom_voice_path") or "").strip()
            use_bgm = bool(payload.get("use_bgm", True))
            # Mac dinh 12%; cho phep toi da 25%. Ducking trong dung.py se tu
            # ha nhac khi co loi thay vi ep nhac nho trong suot video.
            bgm_vol = max(0.0, min(0.25, float(payload.get("bgm_vol", 0.12))))
            bgm_start = max(0.0, float(payload.get("bgm_start", 0.0)))
            pace = "vua" if payload.get("pace") == "vua" else "nhanh"
            # Kieu dung: "moi-cau" = moi cau loi doc mot canh, cat dung luc het cau (kieu Tiem Vui Ve, mac dinh); "cu" = cach cu
            edit_mode = "cu" if payload.get("edit_mode") == "cu" else "moi-cau"
            vres = None
            raw_clips = [c for c in payload.get("clips", []) if isinstance(c, dict) and c.get("enabled", True)]
            product_name = (payload.get("product_name") or "").strip() or title1 or "review-nhanh"

            if not raw_clips:
                raise ValueError("Bạn chưa tải lên (hoặc đang tắt hết) các clip nguồn!")

            clips = []
            for c in raw_clips:
                valid_p = validate_session_media_path(c.get("path", ""), proj_dir)
                clips.append({
                    "path": str(valid_p),
                    "name": c.get("name") or valid_p.name,
                    "oy_pct": float(c.get("oy_pct", 58.0)),
                    "allow_product_face": payload.get("allow_product_face") is True,
                    "enabled": True,
                })

            auto_analysis = None
            api_key_used = get_gemini_key(payload)
            if not script_text and voice_mode not in ("mute", "custom"):
                update_job(job_id, status="running", progress=6, step="Đang tự động nghe các clip nguồn để tìm lời dùng chung & viết kịch bản...")

                def on_listen(idx_c, tot_c, msg_c):
                    pct_l = 6 + int(16 * idx_c / max(1, tot_c))
                    update_job(job_id, progress=pct_l, step=msg_c)

                auto_analysis = auto_script.analyze_clips_and_generate_script(
                    clips,
                    product_name_hint=product_name if (payload.get("product_name") or "").strip() else "",
                    gemini_api_key=api_key_used,
                    progress_cb=on_listen,
                )
                script_text = auto_analysis["script"]
                if not title1 and not title2:
                    title1 = auto_analysis["dong1"]
                    title2 = auto_analysis["dong2"]
                if not mota:
                    mota = auto_analysis["mota"]
                if not (payload.get("product_name") or "").strip():
                    product_name = auto_analysis["product_name"]
                if not (payload.get("caption") or "").strip():
                    payload["caption"] = auto_analysis["caption"]

            # Giai phong mo hinh Whisper khoi RAM (~260MB) truoc khi chay nhieu tien trinh FFmpeg render
            if hasattr(auto_script, "unload_whisper_model"):
                auto_script.unload_whisper_model()

            # Buoc 1: Tao giong doc / do thoi luong am thanh (toi thieu 30.5s de video luon >= 30s)
            MIN_VIDEO_DURATION_SEC = 30.5
            voice_path = None
            voice_dur = 0.0
            target_dur = max(MIN_VIDEO_DURATION_SEC, float(payload.get("mute_duration", 30.5)))
            if voice_mode == "mute":
                update_job(job_id, status="running", progress=15, step="Chế độ không tiếng — tính thời lượng (tối thiểu 30s)...")
                if script_text:
                    target_dur = max(MIN_VIDEO_DURATION_SEC, round(len(script_text.split()) / 4.2, 2))
            elif voice_mode == "custom":
                if not custom_voice:
                    raise ValueError("Bạn đang chọn chế độ tải file giọng sẵn có nhưng chưa tải file âm thanh lên!")
                valid_v = validate_session_media_path(custom_voice, proj_dir)
                update_job(job_id, status="running", progress=18, step="Đang đọc thời lượng file giọng bạn tải lên...")
                voice_path = str(valid_v)
                v_dur = dung.probe_duration(voice_path)
                if v_dur <= 0.2:
                    raise ValueError("File giọng tải lên không hợp lệ hoặc có thời lượng bằng 0.")
                voice_dur = float(v_dur)
                target_dur = max(MIN_VIDEO_DURATION_SEC, round(voice_dur + 0.35, 2))
            else:
                if not script_text:
                    raise ValueError("Vui lòng nhập Lời đọc kịch bản để tạo giọng đọc (hoặc chọn chế độ Không tiếng)!")
                v_label = VOICE_DISPLAY_NAMES.get(voice_mode, "Giọng bé")
                update_job(job_id, status="running", progress=12, step=f"Đang tạo {v_label} AI tiếng Việt (chuẩn hóa từ & nhịp liền hơi)...")
                vres = get_or_generate_session_voice(proj_dir, script_text, voice_mode, voice_clarity, speed_mult=voice_speed)
                voice_path = vres["path"]
                voice_dur = float(vres["duration"])
                target_dur = max(MIN_VIDEO_DURATION_SEC, round(voice_dur + 0.35, 2))

            # Buoc 2: Quet diem chuyen canh, cham diem kho canh & bien tap timeline khop mach loi doc
            update_job(job_id, status="running", progress=28, step=f"Đang chấm điểm & biên tập cảnh từ {len(clips)} clip khớp {target_dur:.1f}s...")

            def on_scan(done_i, total_i):
                pct = 28 + int(22 * done_i / max(1, total_i))
                update_job(job_id, progress=pct, step=f"Đang phân tích khung cảnh & kiểm tra biên cắt clip {done_i}/{total_i}...")

            cached_timed = auto_script.get_cached_timed_transcripts(clips, product_hint=product_name) if hasattr(auto_script, "get_cached_timed_transcripts") else {}
            shots = _plan_shots(edit_mode, vres,
                clips,
                target_duration=target_dur,
                pace=pace,
                progress_cb=on_scan,
                script_text=script_text,
                timed_transcripts=cached_timed,
                gemini_api_key=api_key_used,
                product_hint=product_name,
                must_cover_audio=(voice_mode != "mute"),
            )
            ed_report = auto_cutter.get_last_editorial_report() if hasattr(auto_cutter, "get_last_editorial_report") else {}

            # Neu tu lieu sach khong dinh chu ngan hon giong AI TTS -> tu dong co gon loi doc theo dung cau hoan chinh de khong cat cut giong va khong chen canh loi!
            planned_clean_dur = sum(float(s[2]) for s in shots)
            shortage_notice = ed_report.get("shortage_warning") or ""
            if (
                voice_mode not in ("mute", "custom")
                and script_text
                and planned_clean_dur >= 3.5
                and planned_clean_dur < (voice_dur + 0.1) - 1.4
                and hasattr(auto_script, "_fit_script_to_word_budget")
            ):
                fit_words = max(18, int(round((planned_clean_dur - 0.35) * 4.65)))
                fitted_script = auto_script._fit_script_to_word_budget(script_text, fit_words)
                if fitted_script and len(fitted_script.split()) < len(script_text.split()) - 3:
                    update_job(
                        job_id,
                        progress=48,
                        step=f"Tư liệu sạch đạt {planned_clean_dur:.1f}s — đang căn gọn lời đọc khớp thời lượng cảnh sạch...",
                    )
                    script_text = fitted_script
                    if auto_analysis is not None:
                        auto_analysis["script"] = script_text
                    vres = get_or_generate_session_voice(proj_dir, script_text, voice_mode, voice_clarity, speed_mult=voice_speed)
                    voice_path = vres["path"]
                    voice_dur = float(vres["duration"])
                    target_dur = max(MIN_VIDEO_DURATION_SEC, round(voice_dur + 0.30, 2))
                    shots = _plan_shots(edit_mode, vres,
                        clips,
                        target_duration=target_dur,
                        pace=pace,
                        script_text=script_text,
                        timed_transcripts=cached_timed,
                        gemini_api_key=api_key_used,
                        product_hint=product_name,
                        must_cover_audio=True,
                    )
                    ed_report = auto_cutter.get_last_editorial_report() if hasattr(auto_cutter, "get_last_editorial_report") else {}
                    shortage_notice = (
                        f"Tư liệu sạch không dính chữ đạt {sum(float(s[2]) for s in shots):.1f}s — đã tự căn gọn lời đọc khớp cảnh sạch."
                    )
                    ed_report["shortage_warning"] = shortage_notice

            # Dam bao video xuat ra LUON >= 30s (neu kho canh ngan hon 30.5s thi noi them cac canh dep o cuoi)
            if shots:
                cur_total_s = sum(float(s[2]) for s in shots)
                if cur_total_s < MIN_VIDEO_DURATION_SEC:
                    base_pool = list(shots)
                    guard_i = 0
                    while cur_total_s < MIN_VIDEO_DURATION_SEC and guard_i < 60:
                        cand_s = base_pool[guard_i % len(base_pool)]
                        if len(base_pool) >= 2 and cand_s[0] == shots[-1][0]:
                            cand_s = base_pool[(guard_i + 1) % len(base_pool)]
                        rem_s = MIN_VIDEO_DURATION_SEC - cur_total_s
                        use_d = round(min(float(cand_s[2]), max(1.0, rem_s)), 3)
                        shots.append((cand_s[0], cand_s[1], use_d, cand_s[3], cand_s[4]))
                        cur_total_s += use_d
                        guard_i += 1

            # Buoc 3: Ve the chu PNG 1080x1920 (tai su dung anh the trong phien neu khong doi)
            update_job(job_id, progress=54, step="Đang vẽ thẻ chữ trên khung đỏ Tiệm Vui Vẻ...")
            the_png, _, _ = get_or_render_card(proj_dir, title1, title2, mota, upper, need_composite=False)

            # Buoc 4: Chon nhac nen (va nhac outro o cuoi neu giong doc het truoc 30s)
            default_bgm_file = None
            for cand in (ASSETS_DIR / "bgm" / "vui-tuoi.mp3", ASSETS_DIR / "bgm" / "tiktok.mp4"):
                if cand.exists():
                    default_bgm_file = str(cand)
                    break

            bgm_path = None
            outro_bgm_path = None
            if use_bgm and voice_mode != "mute":
                custom_bgm = (payload.get("custom_bgm_path") or "").strip()
                if custom_bgm:
                    bgm_path = str(validate_session_media_path(custom_bgm, proj_dir))
                else:
                    bgm_path = default_bgm_file
            elif voice_mode != "mute" and voice_path and default_bgm_file:
                outro_bgm_path = default_bgm_file

            # Buoc 5: Ket xuat vao FILE TAM truoc, hau kiem OCR & sua rieng canh loi (neu co) roi moi chuyen sang D:\AFF\output
            candidate_mp4 = work_dir / "render_candidate.mp4"
            segs_workspace = work_dir / "segs"

            def on_seg(done_s, total_s):
                pct = 58 + int(35 * done_s / max(1, total_s))
                update_job(job_id, progress=pct, step=f"Đang cắt ghép & phủ khung mờ cảnh {done_s}/{total_s}...")

            res = dung.build_video(
                nguon_dir=str(proj_dir),
                shots=shots,
                the_chu_png=str(the_png),
                out_mp4=str(candidate_mp4),
                khung_png=str(ASSETS_DIR / "khung-linh.png"),
                mute=(voice_mode == "mute"),
                voice_path=voice_path,
                bgm_path=bgm_path,
                outro_bgm_path=outro_bgm_path,
                bgm_start=bgm_start,
                bgm_vol=bgm_vol,
                lufs=-14.0,
                max_voice_tempo={"clear": 1.09, "balanced": 1.12, "fast": 1.12}[voice_clarity],
                progress_cb=on_seg,
                segments_workspace=str(segs_workspace),
            )

            update_job(job_id, progress=95, step="Đang hậu kiểm chữ chèn OCR, 3 frame mỗi cảnh, frame cuối & âm thanh...")
            expect_audio = not (voice_mode == "mute" or (not voice_path and not bgm_path))
            verified = runtime_guard.verify_output_mp4(candidate_mp4, expect_audio=expect_audio, expected_dur=sum(s[2] for s in shots))
            has_card_txt = bool((title1 or "").strip() or (title2 or "").strip() or (mota or "").strip())
            qa_frames = runtime_guard.verify_rendered_frames_qa(
                candidate_mp4,
                shots=shots,
                total_dur=verified.get("video_duration") or verified.get("duration") or sum(s[2] for s in shots),
                has_card_text=has_card_txt,
                exact_nb_frames=verified.get("nb_frames", 0),
                check_ocr=True,
                allow_soft_issues=True,
            )

            # Neu hau kiem phat hien canh loi (sot chu chen / nhay bien / vien den): chi thay the hoac tinh lai crop CUA RIENG CANH DO (toi da 2 lan)!
            backup_queue = list(ed_report.get("backup_candidates") or [])
            repair_round = 0
            while qa_frames.get("bad_shots") and repair_round < 2 and hasattr(dung, "repair_segments_and_remux"):
                repair_round += 1
                bad_map = qa_frames["bad_shots"]
                replace_map = {}
                for b_idx, b_reason in bad_map.items():
                    if not (0 <= b_idx < len(shots)):
                        continue
                    old_clip, old_st, old_dur, old_crop, old_spd = shots[b_idx]
                    other_shots = [replace_map.get(i, shot) for i, shot in enumerate(shots) if i != b_idx]
                    backup_idx = next(
                        (i for i, candidate in enumerate(backup_queue)
                         if sum(s[0] == candidate["clip_path"] for s in other_shots) < 3),
                        None,
                    )
                    if backup_idx is not None:
                        bk = backup_queue.pop(backup_idx)
                        new_dur = round(max(0.45, min(float(bk["avail_dur"]), float(old_dur))), 3)
                        slack_bk = max(0.0, float(bk["avail_dur"]) - new_dur)
                        new_st = round(max(0.0, min(float(bk["seg_start"]) + slack_bk * 0.2, float(bk["clip_dur"]) - new_dur)), 3)
                        replace_map[b_idx] = (bk["clip_path"], new_st, new_dur, bk["crop"], 1.0)
                    else:
                        # Tinh lai vung crop thu hep 8% vao tam + lui bien 0.10s cho rieng canh nay
                        parts_c = [int(v) for v in old_crop.split(":")]
                        cw_o, ch_o, cx_o, cy_o = parts_c
                        nw_c = max(64, (int(round(cw_o * 0.92)) // 2) * 2)
                        nh_c = max(64, (int(round(ch_o * 0.92)) // 2) * 2)
                        nx_c = cx_o + ((cw_o - nw_c) // 4) * 2
                        ny_c = cy_o + ((ch_o - nh_c) // 4) * 2
                        tight_crop = f"{nw_c}:{nh_c}:{nx_c}:{ny_c}"
                        tight_dur = round(max(0.45, float(old_dur) - 0.16), 3)
                        tight_st = round(float(old_st) + 0.08, 3)
                        replace_map[b_idx] = (old_clip, tight_st, tight_dur, tight_crop, old_spd)

                if not replace_map:
                    break
                update_job(
                    job_id,
                    progress=97,
                    step=f"Đang tự động sửa riêng {len(replace_map)} cảnh chưa đạt hậu kiểm (lần {repair_round}/2)...",
                )
                rep_res = dung.repair_segments_and_remux(
                    replace_map=replace_map,
                    shots=shots,
                    nguon_dir=str(proj_dir),
                    the_chu_png=str(the_png),
                    khung_png=str(ASSETS_DIR / "khung-linh.png"),
                    segments_workspace=str(segs_workspace),
                    out_mp4=str(candidate_mp4),
                    mute=(voice_mode == "mute"),
                    voice_path=voice_path,
                    bgm_path=bgm_path,
                    outro_bgm_path=outro_bgm_path,
                    bgm_start=bgm_start,
                    bgm_vol=bgm_vol,
                    lufs=-14.0,
                    max_voice_tempo={"clear": 1.09, "balanced": 1.12, "fast": 1.12}[voice_clarity],
                )
                shots = rep_res["updated_shots"]
                res["shots"] = len(shots)
                verified = runtime_guard.verify_output_mp4(candidate_mp4, expect_audio=expect_audio, expected_dur=sum(s[2] for s in shots))
                qa_frames = runtime_guard.verify_rendered_frames_qa(
                    candidate_mp4,
                    shots=shots,
                    total_dur=verified.get("video_duration") or verified.get("duration") or sum(s[2] for s in shots),
                    has_card_text=has_card_txt,
                    exact_nb_frames=verified.get("nb_frames", 0),
                    check_ocr=True,
                    allow_soft_issues=True,
                )
            qa_frames["repair_rounds"] = repair_round

            out_mp4 = runtime_guard.next_unique_output_path(OUTPUT_DIR, slugify(product_name))
            with JOBS_LOCK:
                runtime_guard.check_job_cancelled()
                JOBS[job_id]["committing"] = True
            os.replace(str(candidate_mp4), str(out_mp4))
            if not out_mp4.is_file() or out_mp4.stat().st_size <= 0:
                raise RuntimeError(f"Không thể lưu file video thành phẩm vào thư mục {OUTPUT_DIR}.")

            out_name = out_mp4.name
            caption = (payload.get("caption") or "").strip()
            if not caption:
                tag_slug = slugify(product_name).replace("-", "")
                audience = auto_script._audience_for_product(product_name) if hasattr(auto_script, "_audience_for_product") else "cả nhà"
                caption = f"{title1} {title2} — xem chi tiết ở giỏ hàng góc trái nha {audience}! ✨ #{tag_slug} #tiemvuive #xuhuong"

        # Khong tu xoa clip nguon ngay khi render xong de nguoi dung co the xem truoc & tao lai video nhieu lan.
        # Clip nguon chi duoc xoa khi nguoi dung bam "Tai video ve may" hoac bam dau x xoa san pham trong Hang doi.
        want_clean = False
        work_cleaned = runtime_guard.safe_rmtree(work_dir)
        session_cleaned = False
        caches_cleaned = False

        if want_clean and session_cleaned and work_cleaned and caches_cleaned:
            done_msg = "Hoàn tất! Đã lưu video MP4 và dọn sạch toàn bộ file tạm."
        elif want_clean:
            done_msg = "Hoàn tất! Đã lưu video MP4 (một số file tạm đang bận sẽ tự dọn ở lần quét kế tiếp)."
        else:
            done_msg = "Hoàn tất! Đã lưu video MP4 thành công."
        if shortage_notice:
            done_msg = f"{done_msg} ({shortage_notice})"

        runtime_guard.log_info(f"Render OK job={job_id} out={out_name} dur={verified['duration']:.2f}s shots={res['shots']} clean={session_cleaned}")
        update_job(
            job_id,
            status="done",
            progress=100,
            step=done_msg,
            video_url=f"/output/{urllib.parse.quote(out_name)}",
            download_url=f"/download/{urllib.parse.quote(out_name)}",
            local_path=str(out_mp4),
            duration=round(verified["duration"], 2),
            shots_count=res["shots"],
            clips_used=len(clips),
            caption=caption,
            auto_analysis=auto_analysis,
            editorial_report=ed_report,
            qa_frames=qa_frames,
            cleaned_temp=bool(want_clean and session_cleaned),
        )
    except runtime_guard.JobCancelled:
        pass
    except Exception as e:
        clean_err = security_store.redact_secrets(str(e), api_key_used)
        runtime_guard.log_error(f"Render ERROR job={job_id}: {clean_err}", api_key_used)
        update_job(job_id, status="error", step=f"Lỗi: {clean_err}")
    finally:
        runtime_guard.safe_rmtree(work_dir)
        purge_render_caches()
        # Giu OCR qua ca pha chon canh + hau kiem de khong nap ONNX hai lan,
        # sau do tra lai RAM du job thanh cong hay gap loi.
        try:
            if hasattr(auto_cutter, "_ose") and hasattr(auto_cutter._ose, "unload_ocr_engine"):
                auto_cutter._ose.unload_ocr_engine()
        except Exception:
            pass
        release_heavy_job(job_id)
        finish_cancelled_job(job_id)
        gc.collect()


def run_analyze_job(job_id: str, payload: dict):
    runtime_guard.job_context.cancel_event = JOBS[job_id]["cancel_event"]
    raw_sid = payload.get("session_id") or ""
    sid = security_store.sanitize_session_id(raw_sid)
    api_key_used = ""
    try:
        sweep_old_sessions_and_jobs()
        runtime_guard.ensure_disk_space(TEMP_ROOT, min_free_mb=250.0)
        with use_session(sid):
            raw_clips = [c for c in payload.get("clips", []) if isinstance(c, dict) and c.get("enabled", True)]
            if not raw_clips:
                raise ValueError("Bạn hãy tải lên ít nhất 1 clip ở cột bên trái trước khi bấm Nghe phân tích!")

            clips = []
            if sid:
                proj_dir = (PROJECTS_DIR / sid).resolve()
                for c in raw_clips:
                    valid_p = validate_session_media_path(c.get("path", ""), proj_dir)
                    clips.append({"path": str(valid_p), "name": c.get("name") or valid_p.name,
                                  "enabled": True, "oy_pct": float(c.get("oy_pct", 58.0)),
                                  "allow_product_face": payload.get("allow_product_face") is True})
            else:
                for c in raw_clips:
                    valid_p = validate_session_media_path(c.get("path", ""), PROJECTS_DIR)
                    clips.append({"path": str(valid_p), "name": c.get("name") or valid_p.name,
                                  "enabled": True, "oy_pct": float(c.get("oy_pct", 58.0)),
                                  "allow_product_face": payload.get("allow_product_face") is True})

            def on_prog(idx_c, tot_c, msg_c):
                pct = 8 + int(82 * idx_c / max(1, tot_c))
                update_job(job_id, status="running", progress=pct, step=msg_c)

            api_key_used = get_gemini_key(payload)
            res = auto_script.analyze_clips_and_generate_script(
                clips,
                product_name_hint=payload.get("product_name", ""),
                gemini_api_key=api_key_used,
                progress_cb=on_prog,
            )
            if sid:
                proj_dir = (PROJECTS_DIR / sid).resolve()
                session_meta = load_session_meta(proj_dir)
                session_meta["analysis_result"] = res
                session_meta["product_name"] = res.get("product_name") or payload.get("product_name", "")
                session_meta["analysis_finished_at"] = time.time()
                save_session_meta(proj_dir, session_meta)
            update_job(job_id, status="done", progress=100, step="Đã phân tích xong giọng các clip!", result=res)
            runtime_guard.log_info(f"Analyze OK job={job_id} clips={len(clips)}")
    except runtime_guard.JobCancelled:
        pass
    except Exception as e:
        clean_err = security_store.redact_secrets(str(e), api_key_used)
        runtime_guard.log_error(f"Analyze ERROR job={job_id}: {clean_err}", api_key_used)
        update_job(job_id, status="error", step=f"Lỗi: {clean_err}")
    finally:
        release_heavy_job(job_id)
        finish_cancelled_job(job_id)
        gc.collect()


class StudioHandler(BaseHTTPRequestHandler):
    server_version = "ReviewNhanhStudio/3.1"

    def log_message(self, fmt, *args):
        pass

    def _check_access(self) -> bool:
        port = self.server.server_address[1]
        ok, msg = security_store.check_local_request(self.headers, port)
        if not ok:
            self.send_json({"ok": False, "error": msg}, 403)
            return False
        return True

    def send_json(self, obj: dict, code: int = 200):
        try:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def serve_file(self, file_path: Path, allowed_roots: tuple, download_name: str = None):
        if not security_store.is_path_within(file_path, allowed_roots) or not file_path.is_file():
            self.send_error(404, "File not found")
            return
        ctype, _ = mimetypes.guess_type(str(file_path))
        ctype = ctype or "application/octet-stream"
        size = file_path.stat().st_size

        try:
            range_hdr = self.headers.get("Range")
            if range_hdr and range_hdr.startswith("bytes=") and not download_name:
                m = re.match(r"bytes=(\d*)-(\d*)", range_hdr)
                if m:
                    start = int(m.group(1)) if m.group(1) else 0
                    end = int(m.group(2)) if m.group(2) else size - 1
                    if start >= size:
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{size}")
                        self.end_headers()
                        return
                    end = min(end, size - 1)
                    length = max(0, end - start + 1)
                    self.send_response(206)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.send_header("Content-Length", str(length))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    with open(file_path, "rb") as f:
                        f.seek(start)
                        rem = length
                        while rem > 0:
                            chunk = f.read(min(262144, rem))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            rem -= len(chunk)
                    return

            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            if download_name:
                safe_disp = urllib.parse.quote(download_name)
                self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{safe_disp}")
            self.end_headers()
            with open(file_path, "rb") as f:
                shutil.copyfileobj(f, self.wfile, length=262144)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def do_GET(self):
        if not self._check_access():
            return
        parsed = urllib.parse.urlparse(self.path)
        p = urllib.parse.unquote(parsed.path)

        if p in ("/", "/index.html"):
            return self.serve_file(STUDIO_DIR / "static" / "index.html", (STUDIO_DIR / "static",))
        if p == "/api/khung":
            return self.serve_file(ASSETS_DIR / "khung-linh.png", (ASSETS_DIR,))
        if p == "/api/health":
            return self.send_json({"ok": True, "output_dir": str(OUTPUT_DIR), "temp_dir": str(TEMP_ROOT)})
        if p == "/api/config":
            k = security_store.migrate_and_get_api_key(CONFIG_PATH)
            return self.send_json({
                "has_gemini_key": bool(k),
                "gemini_key_masked": security_store.mask_key(k),
                "studio_instance_id": STUDIO_INSTANCE_ID,
            })
        if p.startswith("/api/job/"):
            jid = re.sub(r"[^a-zA-Z0-9_-]", "", p.split("/api/job/", 1)[1])[:32]
            with JOBS_LOCK:
                data = dict(JOBS.get(jid, {"status": "not_found"}))
            data.pop("created_at", None)
            data.pop("updated_at", None)
            event = data.pop("cancel_event", None)
            data["cancel_requested"] = bool(event and event.is_set())
            data.pop("committing", None)
            return self.send_json(data)
        if p.startswith("/api/session/"):
            sid = security_store.sanitize_session_id(p.split("/api/session/", 1)[1])
            s_dir = (PROJECTS_DIR / sid).resolve() if sid else None
            meta = {"clips": [], "custom_voice": None, "analysis_result": None, "product_name": ""}
            if s_dir and s_dir.is_dir() and security_store.is_path_within(s_dir, (PROJECTS_DIR,)):
                loaded = load_session_meta(s_dir)
                valid_clips = [c for c in loaded.get("clips", []) if Path(c.get("path", "")).is_file()]
                cv = loaded.get("custom_voice")
                if cv and not Path(cv.get("path", "")).is_file():
                    cv = None
                meta = {
                    "clips": valid_clips,
                    "custom_voice": cv,
                    "analysis_result": loaded.get("analysis_result"),
                    "product_name": loaded.get("product_name", ""),
                }
            active_job = None
            with HEAVY_STATE_LOCK:
                ajid = ACTIVE_HEAVY_JOB_ID
            if ajid:
                with JOBS_LOCK:
                    j = JOBS.get(ajid)
                    if j and j.get("status") == "running" and (not sid or j.get("session_id") in (sid, "")):
                        active_job = {
                            "job_id": ajid,
                            "kind": j.get("kind"),
                            "session_id": j.get("session_id"),
                            "progress": j.get("progress", 0),
                            "step": j.get("step", ""),
                        }
            return self.send_json({
                "ok": True,
                "session_id": sid,
                "clips": meta["clips"],
                "custom_voice": meta["custom_voice"],
                "analysis_result": meta["analysis_result"],
                "product_name": meta["product_name"],
                "active_job": active_job,
            })
        if p.startswith("/output/"):
            fname = os.path.basename(p.split("/output/", 1)[1])
            return self.serve_file(OUTPUT_DIR / fname, (OUTPUT_DIR,))
        if p.startswith("/download/"):
            fname = os.path.basename(p.split("/download/", 1)[1])
            return self.serve_file(OUTPUT_DIR / fname, (OUTPUT_DIR,), download_name=fname)
        if p.startswith("/proj/"):
            rel = p.split("/proj/", 1)[1].lstrip("/\\")
            target = (PROJECTS_DIR / rel).resolve()
            return self.serve_file(target, (PROJECTS_DIR,))
        self.send_error(404)

    def read_json_body(self, max_bytes: int = 2 * 1024 * 1024) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0 or length > max_bytes:
            raise ValueError("Dữ liệu JSON gửi lên quá lớn hoặc không hợp lệ.")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_POST(self):
        if not self._check_access():
            return
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path

        try:
            if p == "/api/cancel-job":
                body = self.read_json_body()
                sid = security_store.sanitize_session_id(body.get("session_id") or "")
                jid = str(body.get("job_id") or "")
                with JOBS_LOCK:
                    job = JOBS.get(jid)
                    if not sid or not job or job.get("session_id") != sid:
                        return self.send_json({"ok": False, "error": "Không tìm thấy tác vụ của phiên này."}, 404)
                    if job.get("status") != "running" or job.get("committing"):
                        return self.send_json({"ok": False, "error": "Tác vụ đã kết thúc hoặc đang lưu video."}, 409)
                    job["cancel_event"].set()
                return self.send_json({"ok": True})

            if p == "/api/upload":
                ctype = self.headers.get("Content-Type", "")
                clen = int(self.headers.get("Content-Length", "0"))
                need_mb = max(500.0, (clen / (1024 * 1024)) * 2.2)
                runtime_guard.ensure_disk_space(TEMP_ROOT, min_free_mb=need_mb)

                stage_dir = JOBS_TEMP_DIR / f"up_{uuid.uuid4().hex[:10]}"
                try:
                    fields, saved_files = runtime_guard.stream_multipart_to_disk(self.rfile, ctype, clen, stage_dir)
                    session_id = security_store.sanitize_session_id(fields.get("session_id")) or uuid.uuid4().hex[:10]
                    kind = (fields.get("kind") or "clips").strip()
                    if kind not in ("clips", "voice", "bgm"):
                        raise ValueError("Loại tài nguyên tải lên không hợp lệ.")

                    with use_session(session_id):
                        s_dir = (PROJECTS_DIR / session_id).resolve()
                        nguon_dir = s_dir / "nguon"
                        thumbs_dir = s_dir / "thumbs"
                        nguon_dir.mkdir(parents=True, exist_ok=True)
                        thumbs_dir.mkdir(parents=True, exist_ok=True)

                        s_meta = load_session_meta(s_dir)
                        hash_map = s_meta.setdefault("hashes", {})
                        existing_nums = []
                        for ep in nguon_dir.glob("clip_*.*"):
                            m_num = re.match(r"clip_(\d+)", ep.stem)
                            if m_num:
                                existing_nums.append(int(m_num.group(1)))
                        next_num = (max(existing_nums) if existing_nums else 0) + 1

                        uploaded = []
                        for item in saved_files:
                            orig_name = item["filename"]
                            tmp_fp: Path = item["temp_path"]
                            sha = item["sha256"]
                            ext = os.path.splitext(orig_name)[1].lower()

                            if item["size"] <= 0:
                                runtime_guard.safe_unlink(tmp_fp)
                                raise ValueError(f"File '{orig_name}' bị rỗng (0 byte).")

                            if kind == "clips":
                                if ext not in ALLOWED_VIDEO_EXTS:
                                    runtime_guard.safe_unlink(tmp_fp)
                                    raise ValueError(f"Định dạng file '{orig_name}' không được hỗ trợ (chỉ nhận video MP4, MOV, MKV, WEBM, AVI).")

                                # Tai su dung ban sao clip neu cung file (sha256) da tai len trong phien nay!
                                prev_entry = hash_map.get(sha)
                                if prev_entry and Path(prev_entry.get("path", "")).is_file():
                                    runtime_guard.safe_unlink(tmp_fp)
                                    reused_item = dict(prev_entry)
                                    reused_item["name"] = orig_name
                                    uploaded.append(reused_item)
                                    continue

                                dst = nguon_dir / f"clip_{next_num:02d}{ext}"
                                next_num += 1
                                os.replace(str(tmp_fp), str(dst))
                                try:
                                    meta = auto_cutter.probe_clip(str(dst))
                                    if meta["duration"] < 0.3 or meta["width"] <= 0 or meta["height"] <= 0:
                                        raise ValueError("Thời lượng hoặc kích thước video không hợp lệ.")
                                except Exception:
                                    runtime_guard.safe_unlink(dst)
                                    raise ValueError(f"File video '{orig_name}' bị hỏng hoặc không đọc được luồng hình ảnh.")

                                thumb_name = f"{dst.stem}.jpg"
                                thumb_path = thumbs_dir / thumb_name
                                ts = min(1.0, max(0.0, meta["duration"] * 0.25))
                                runtime_guard.run_subproc(
                                    ["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{ts:.2f}", "-i", str(dst), "-frames:v", "1", "-vf", "scale=200:-2", str(thumb_path)],
                                    timeout=25.0,
                                    check=False,
                                )
                                clip_info = {
                                    "path": str(dst),
                                    "name": orig_name,
                                    "duration": round(meta["duration"], 1),
                                    "width": meta["width"],
                                    "height": meta["height"],
                                    "oy_pct": 58,
                                    "enabled": True,
                                    "thumb_url": f"/proj/{session_id}/thumbs/{thumb_name}",
                                }
                                hash_map[sha] = clip_info
                                s_meta.setdefault("clips", []).append(clip_info)
                                uploaded.append(clip_info)
                            else:
                                if ext not in ALLOWED_AUDIO_EXTS:
                                    runtime_guard.safe_unlink(tmp_fp)
                                    raise ValueError(f"Định dạng âm thanh '{orig_name}' không được hỗ trợ (chỉ nhận MP3, WAV, M4A, AAC, OGG, FLAC).")
                                dst = s_dir / (f"custom_voice{ext}" if kind == "voice" else f"custom_bgm{ext}")
                                os.replace(str(tmp_fp), str(dst))
                                try:
                                    dur = round(dung.probe_duration(str(dst)), 2)
                                    if dur <= 0.2:
                                        raise ValueError("Thời lượng âm thanh quá ngắn.")
                                except Exception:
                                    runtime_guard.safe_unlink(dst)
                                    raise ValueError(f"File âm thanh '{orig_name}' bị lỗi hoặc không đọc được.")
                                aud_info = {"path": str(dst), "name": orig_name, "duration": dur}
                                if kind == "voice":
                                    s_meta["custom_voice"] = aud_info
                                else:
                                    s_meta["custom_bgm"] = aud_info
                                uploaded.append(aud_info)

                        save_session_meta(s_dir, s_meta)
                        return self.send_json({"ok": True, "session_id": session_id, "items": uploaded})
                finally:
                    runtime_guard.safe_rmtree(stage_dir)

            if p == "/api/download-tiktok":
                body = self.read_json_body()
                session_id = security_store.sanitize_session_id(body.get("session_id")) or uuid.uuid4().hex[:10]
                urls = _extract_tiktok_urls(body.get("urls") or body.get("text") or "")
                if not urls:
                    return self.send_json({"ok": False, "error": "Chưa tìm thấy link TikTok hợp lệ nào (dán link dạng https://www.tiktok.com/... hoặc https://vt.tiktok.com/...)."}, status=400)

                JOBS_TEMP_DIR.mkdir(parents=True, exist_ok=True)
                stage_dir = JOBS_TEMP_DIR / f"dl_tiktok_{uuid.uuid4().hex[:10]}"
                stage_dir.mkdir(parents=True, exist_ok=True)
                try:
                    downloaded = []
                    failed = []
                    with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, len(urls))) as pool:
                        futs = {pool.submit(_download_single_tiktok, u, stage_dir, i): (i, u) for i, u in enumerate(urls, start=1)}
                        ordered = []
                        for fut in concurrent.futures.as_completed(futs):
                            idx_u, orig_url = futs[fut]
                            try:
                                fp, fname = fut.result()
                                ordered.append((idx_u, fp, fname, orig_url))
                            except Exception as exc:
                                failed.append({"url": orig_url, "error": str(exc)})
                        ordered.sort(key=lambda x: x[0])
                        downloaded = ordered

                    if not downloaded:
                        err_msg = failed[0]["error"] if failed else "Không tải được video nào."
                        return self.send_json({"ok": False, "error": f"Không tải được video TikTok nào ({err_msg})", "failed": failed}, status=400)

                    with use_session(session_id):
                        s_dir = (PROJECTS_DIR / session_id).resolve()
                        if not security_store.is_path_within(s_dir, (PROJECTS_DIR,)):
                            raise ValueError("Mã phiên làm việc không hợp lệ.")
                        nguon_dir = s_dir / "nguon"
                        thumbs_dir = s_dir / "thumbs"
                        nguon_dir.mkdir(parents=True, exist_ok=True)
                        thumbs_dir.mkdir(parents=True, exist_ok=True)

                        s_meta = load_session_meta(s_dir)
                        hash_map = s_meta.setdefault("hashes", {})
                        existing_nums = []
                        for ep in nguon_dir.glob("clip_*.*"):
                            m_num = re.match(r"clip_(\d+)", ep.stem)
                            if m_num:
                                existing_nums.append(int(m_num.group(1)))
                        next_num = (max(existing_nums) if existing_nums else 0) + 1

                        uploaded = []
                        for _, tmp_fp, orig_name, orig_url in downloaded:
                            try:
                                h = hashlib.sha256()
                                with open(tmp_fp, "rb") as rf:
                                    for chunk in iter(lambda: rf.read(262144), b""):
                                        h.update(chunk)
                                sha = h.hexdigest()

                                prev_entry = hash_map.get(sha)
                                if prev_entry and Path(prev_entry.get("path", "")).is_file():
                                    runtime_guard.safe_unlink(tmp_fp)
                                    reused_item = dict(prev_entry)
                                    reused_item["name"] = orig_name
                                    uploaded.append(reused_item)
                                    continue

                                dst = nguon_dir / f"clip_{next_num:02d}.mp4"
                                next_num += 1
                                os.replace(str(tmp_fp), str(dst))
                                meta = auto_cutter.probe_clip(str(dst))
                                if meta["duration"] < 0.3 or meta["width"] <= 0 or meta["height"] <= 0:
                                    runtime_guard.safe_unlink(dst)
                                    raise ValueError("Video tải về không hợp lệ.")

                                thumb_name = f"{dst.stem}.jpg"
                                thumb_path = thumbs_dir / thumb_name
                                ts = min(1.0, max(0.0, meta["duration"] * 0.25))
                                runtime_guard.run_subproc(
                                    ["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{ts:.2f}", "-i", str(dst), "-frames:v", "1", "-vf", "scale=200:-2", str(thumb_path)],
                                    timeout=25.0,
                                    check=False,
                                )
                                clip_info = {
                                    "path": str(dst),
                                    "name": orig_name,
                                    "duration": round(meta["duration"], 1),
                                    "width": meta["width"],
                                    "height": meta["height"],
                                    "oy_pct": 58,
                                    "enabled": True,
                                    "thumb_url": f"/proj/{session_id}/thumbs/{thumb_name}",
                                }
                                hash_map[sha] = clip_info
                                s_meta.setdefault("clips", []).append(clip_info)
                                uploaded.append(clip_info)
                            except Exception as exc:
                                failed.append({"url": orig_url, "error": str(exc)})

                        save_session_meta(s_dir, s_meta)
                        return self.send_json({"ok": True, "session_id": session_id, "items": uploaded, "failed": failed})
                finally:
                    runtime_guard.safe_rmtree(stage_dir)

            if p == "/api/split-clips":
                body = self.read_json_body()
                src_sid = security_store.sanitize_session_id(body.get("source_session_id"))
                dst_sid = security_store.sanitize_session_id(body.get("target_session_id")) or uuid.uuid4().hex[:10]
                raw_paths = body.get("paths") or []
                if not src_sid or not isinstance(raw_paths, list) or not raw_paths:
                    return self.send_json({"ok": False, "error": "Chưa chọn clip nào để tách thành sản phẩm mới."}, status=400)
                if src_sid == dst_sid:
                    dst_sid = uuid.uuid4().hex[:10]
                move_set = {str(Path(x).resolve()) for x in raw_paths if x}

                with use_session(src_sid), use_session(dst_sid):
                    src_dir = (PROJECTS_DIR / src_sid).resolve()
                    dst_dir = (PROJECTS_DIR / dst_sid).resolve()
                    if not (security_store.is_path_within(src_dir, (PROJECTS_DIR,)) and security_store.is_path_within(dst_dir, (PROJECTS_DIR,))):
                        return self.send_json({"ok": False, "error": "Mã phiên làm việc không hợp lệ."}, status=400)
                    dst_nguon = dst_dir / "nguon"
                    dst_thumbs = dst_dir / "thumbs"
                    dst_nguon.mkdir(parents=True, exist_ok=True)
                    dst_thumbs.mkdir(parents=True, exist_ok=True)

                    src_meta = load_session_meta(src_dir)
                    dst_meta = load_session_meta(dst_dir)
                    dst_hashes = dst_meta.setdefault("hashes", {})
                    src_hashes = src_meta.setdefault("hashes", {})

                    existing_nums = []
                    for ep in dst_nguon.glob("clip_*.*"):
                        m_num = re.match(r"clip_(\d+)", ep.stem)
                        if m_num:
                            existing_nums.append(int(m_num.group(1)))
                    next_num = (max(existing_nums) if existing_nums else 0) + 1

                    moved_items = []
                    kept_src_clips = []
                    for c in list(src_meta.get("clips") or []):
                        c_path = Path(c.get("path", "")).resolve()
                        if str(c_path) not in move_set or not c_path.is_file():
                            kept_src_clips.append(c)
                            continue
                        ext = c_path.suffix.lower() or ".mp4"
                        new_fp = dst_nguon / f"clip_{next_num:02d}{ext}"
                        next_num += 1
                        shutil.move(str(c_path), str(new_fp))

                        old_thumb = src_dir / "thumbs" / f"{c_path.stem}.jpg"
                        new_thumb_name = f"{new_fp.stem}.jpg"
                        new_thumb = dst_thumbs / new_thumb_name
                        if old_thumb.is_file():
                            shutil.move(str(old_thumb), str(new_thumb))

                        new_clip = dict(c)
                        new_clip["path"] = str(new_fp)
                        new_clip["enabled"] = True
                        new_clip["thumb_url"] = f"/proj/{dst_sid}/thumbs/{new_thumb_name}"
                        dst_meta.setdefault("clips", []).append(new_clip)
                        moved_items.append(new_clip)

                        # Cap nhat bang hash giua 2 phien
                        for hk, hv in list(src_hashes.items()):
                            if isinstance(hv, dict) and str(Path(hv.get("path", "")).resolve()) == str(c_path):
                                src_hashes.pop(hk, None)
                                dst_hashes[hk] = new_clip

                    if not moved_items:
                        return self.send_json({"ok": False, "error": "Không tìm thấy clip hợp lệ để tách sang sản phẩm mới."}, status=400)

                    src_meta["clips"] = kept_src_clips
                    save_session_meta(src_dir, src_meta)
                    save_session_meta(dst_dir, dst_meta)
                    return self.send_json({
                        "ok": True,
                        "source_session_id": src_sid,
                        "target_session_id": dst_sid,
                        "moved_items": moved_items,
                        "remaining_clips": kept_src_clips,
                    })

            if p == "/api/preview-card":
                body = self.read_json_body()
                sid = security_store.sanitize_session_id(body.get("session_id")) or "preview"
                with use_session(sid):
                    s_dir = (PROJECTS_DIR / sid).resolve()
                    _, _, sig = get_or_render_card(
                        s_dir,
                        body.get("dong1", ""),
                        body.get("dong2", ""),
                        body.get("mota", ""),
                        bool(body.get("upper", True)),
                        need_composite=True,
                    )
                return self.send_json({"ok": True, "card_url": f"/proj/{sid}/preview_card_full.png?v={sig}"})

            if p == "/api/preview-voice":
                body = self.read_json_body()
                sid = security_store.sanitize_session_id(body.get("session_id")) or "preview"
                text = (body.get("script") or "").strip()
                preset = (body.get("voice_mode") or "giong-be").strip()
                clarity_mode = (body.get("voice_clarity") or "clear").strip()
                try:
                    speed_mult = max(0.85, min(1.35, float(body.get("voice_speed", 1.0) or 1.0)))
                except (TypeError, ValueError):
                    speed_mult = 1.0
                if not text:
                    return self.send_json({"ok": False, "error": "Chưa có lời đọc để nghe thử!"}, 400)
                with use_session(sid):
                    s_dir = (PROJECTS_DIR / sid).resolve()
                    res = get_or_generate_session_voice(s_dir, text, preset, clarity_mode, speed_mult=speed_mult)
                mp3_fname = res.get("filename") or "preview_voice_giong-be.mp3"
                return self.send_json({
                    "ok": True,
                    "voice_url": f"/proj/{sid}/{mp3_fname}?v={res.get('sig', int(time.time()))}",
                    "duration": round(float(res["duration"]), 2),
                    "words": res["words"],
                    "wps": round(float(res["wps"]), 2),
                    "normalized": res["normalized_text"],
                    "cached": bool(res.get("cached", False)),
                })

            if p == "/api/clear-session":
                body = self.read_json_body()
                sid = security_store.sanitize_session_id(body.get("session_id"))
                if not sid:
                    return self.send_json({"ok": True, "cleaned": True})
                if is_session_busy(sid):
                    return self.send_json(
                        {"ok": False, "busy": True, "error": "Phiên này đang có tác vụ đang xử lý, vui lòng đợi xong rồi mới xóa!"},
                        409,
                    )
                target = (PROJECTS_DIR / sid).resolve()
                cleaned = runtime_guard.safe_rmtree(target)
                if cleaned and hasattr(auto_cutter, "evict_session_cache"):
                    auto_cutter.evict_session_cache(str(target))
                if cleaned and hasattr(auto_script, "evict_session_cache"):
                    auto_script.evict_session_cache(str(target))
                return self.send_json({"ok": cleaned, "cleaned": cleaned})

            if p == "/api/config":
                body = self.read_json_body()
                new_key = (body.get("gemini_api_key") or "").strip()
                security_store.set_stored_api_key(CONFIG_PATH, new_key)
                return self.send_json({
                    "ok": True,
                    "has_gemini_key": bool(new_key),
                    "gemini_key_masked": security_store.mask_key(new_key),
                })

            if p == "/api/analyze-voices":
                body = self.read_json_body()
                sid = security_store.sanitize_session_id(body.get("session_id"))
                runtime_guard.ensure_disk_space(TEMP_ROOT, min_free_mb=250.0)
                acquired, job_id, reused = try_acquire_heavy_job("analyze", sid)
                if not acquired:
                    if reused:
                        return self.send_json({"ok": True, "job_id": job_id, "reused": True})
                    return self.send_json(
                        {"ok": False, "busy": True, "job_id": job_id, "error": "Hệ thống đang xử lý một tác vụ khác, vui lòng đợi hoàn tất rồi thử lại!"},
                        409,
                    )
                update_job(job_id, status="running", progress=5, step="Đang nạp mô hình nghe tiếng Việt...")
                t = threading.Thread(target=run_analyze_job, args=(job_id, body), daemon=True)
                t.start()
                return self.send_json({"ok": True, "job_id": job_id})

            if p == "/api/render":
                body = self.read_json_body()
                sid = security_store.sanitize_session_id(body.get("session_id"))
                runtime_guard.ensure_disk_space(OUTPUT_DIR, min_free_mb=500.0)
                acquired, job_id, reused = try_acquire_heavy_job("render", sid)
                if not acquired:
                    if reused:
                        return self.send_json({"ok": True, "job_id": job_id, "reused": True})
                    return self.send_json(
                        {"ok": False, "busy": True, "job_id": job_id, "error": "Hệ thống đang bận dựng hoặc phân tích video khác, vui lòng đợi hoàn tất!"},
                        409,
                    )
                update_job(job_id, status="running", progress=5, step="Đang khởi tạo tiến trình dựng video...")
                t = threading.Thread(target=run_render_job, args=(job_id, body), daemon=True)
                t.start()
                return self.send_json({"ok": True, "job_id": job_id})

            if p == "/api/open-folder":
                if sys.platform == "darwin":
                    subprocess.Popen(["open", str(OUTPUT_DIR)])
                elif os.name == "nt":
                    subprocess.Popen(["explorer", str(OUTPUT_DIR)])
                else:
                    subprocess.Popen(["xdg-open", str(OUTPUT_DIR)])
                return self.send_json({"ok": True})

            self.send_error(404)
        except Exception as e:
            clean_err = security_store.redact_secrets(str(e))
            runtime_guard.log_error(f"API {p} error: {clean_err}")
            self.send_json({"ok": False, "error": clean_err}, 400)


def main():
    port = int(os.environ.get("RN_PORT", "8686"))
    no_browser = "--no-browser" in sys.argv
    url = f"http://127.0.0.1:{port}"
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), StudioHandler)
        srv.daemon_threads = True
    except OSError:
        print(f"Review Nhanh Studio da dang chay san tai: {url}")
        if not no_browser:
            webbrowser.open(url)
        return

    sleep_blocked = set_windows_sleep_block(True)
    if sleep_blocked:
        runtime_guard.log_info("Windows Sleep blocked while Studio is running (display may still turn off).")

    # Di chuyen API key van ban thuan cu (neu con) sang Credential Manager / DPAPI ngay khi khoi dong
    security_store.migrate_and_get_api_key(CONFIG_PATH)
    # Giu lai cac phien vua phan tich trong 12 gio gan nhat de khong mat cong phan tich khi khoi dong lai
    cleanup_startup_orphans(preserve_recent_sec=12 * 3600)
    runtime_guard.log_info(f"Server started on {url} | temp={TEMP_ROOT} | out={OUTPUT_DIR}")

    def _graceful_stop(signum=None, frame=None):
        threading.Thread(target=srv.shutdown, daemon=True).start()

    for sig_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig_obj = getattr(signal, sig_name, None)
        if sig_obj is not None:
            try:
                signal.signal(sig_obj, _graceful_stop)
            except Exception:
                pass

    print("======================================================")
    print(f"  REVIEW NHANH STUDIO dang chay tai: {url}")
    print(f"  Thu muc luu video xuat ra: {OUTPUT_DIR}")
    print(f"  Thu muc file tam (tu don): {TEMP_ROOT}")
    print("  (Giu cua so nay mo khi su dung; nhan Ctrl+C de tat)")
    print("======================================================")
    if not no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        print("\nDang dung cac tien trinh con va tat Review Nhanh Studio...")
        srv.server_close()
        killed = runtime_guard.terminate_all_subprocesses()
        if hasattr(auto_script, "unload_whisper_model"):
            auto_script.unload_whisper_model()
        # Dong Studio la ket thuc phien lam viec: xoa clip, voice, cache va hang doi
        # chua xuat. Video MP4 trong OUTPUT_DIR nam ngoai TEMP_ROOT nen duoc giu lai.
        cleanup_startup_orphans(preserve_recent_sec=12 * 3600)
        if sleep_blocked:
            set_windows_sleep_block(False)
        runtime_guard.log_info(f"Server stopped cleanly (terminated {killed} active child procs).")
        print("Da tat Review Nhanh Studio an toan.")


if __name__ == "__main__":
    main()
