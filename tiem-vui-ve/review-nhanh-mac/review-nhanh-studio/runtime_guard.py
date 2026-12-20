"""Quan ly tien trinh con, gioi han timeout, don file tam an toan va ghi log xoay vong cho Review Nhanh Studio."""
import gc
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import security_store

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
TEMP_ROOT = Path(os.environ.get("RN_TEMP_DIR") or str(WORKSPACE_DIR / "temp")).resolve()
# Mac dinh: thu muc "DATA NGUON VIDEO" nam canh thu muc review-nhanh-studio (doi cho thu muc goc van chay)
_DEFAULT_SESSIONS_DIR = Path(__file__).resolve().parent.parent / "DATA NGUO\u0302\u0300N VIDEO"
SESSIONS_DIR = Path(os.environ.get("RN_SESSIONS_DIR") or str(_DEFAULT_SESSIONS_DIR)).resolve()
JOBS_TEMP_DIR = TEMP_ROOT / "jobs"
TEMP_ROOT.mkdir(parents=True, exist_ok=True)
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
JOBS_TEMP_DIR.mkdir(parents=True, exist_ok=True)
os.environ["RN_TEMP_DIR"] = str(TEMP_ROOT)
os.environ["RN_SESSIONS_DIR"] = str(SESSIONS_DIR)

# Gioi han log <= 512KB x 2 file = toi da 1MB, khong bao gio lam day o cung
LOG_PATH = TEMP_ROOT / "studio.log"
logger = logging.getLogger("rn_studio")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    rh = RotatingFileHandler(str(LOG_PATH), maxBytes=512 * 1024, backupCount=1, encoding="utf-8")
    rh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(rh)

_ACTIVE_PROCS = set()
_PROCS_LOCK = threading.Lock()
_SHUTTING_DOWN = threading.Event()
job_context = threading.local()


class JobCancelled(Exception):
    pass


def check_job_cancelled():
    event = getattr(job_context, "cancel_event", None)
    if event is not None and event.is_set():
        raise JobCancelled()


def log_info(msg: str, *secrets: str) -> None:
    logger.info(security_store.redact_secrets(msg, *secrets))


def log_error(msg: str, *secrets: str) -> None:
    logger.error(security_store.redact_secrets(msg, *secrets))


def _kill_pid_tree(pid: int) -> None:
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        else:
            os.killpg(pid, signal.SIGKILL)
    except Exception:
        pass


def run_subproc(
    cmd: list,
    timeout: float = 180.0,
    check: bool = True,
    text: bool = True,
    capture_output: bool = True,
) -> subprocess.CompletedProcess:
    """Chay tien trinh con (ffmpeg, ffprobe, powershell) co dang ky theo doi, timeout va tu huy cay tien trinh khi treo/tat server."""
    if _SHUTTING_DOWN.is_set():
        raise RuntimeError("Server đang đóng, đã hủy tiến trình con.")

    check_job_cancelled()
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    stdout_pipe = subprocess.PIPE if capture_output else subprocess.DEVNULL
    stderr_pipe = subprocess.PIPE if capture_output else subprocess.DEVNULL
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=stdout_pipe,
        stderr=stderr_pipe,
        creationflags=creationflags,
        start_new_session=(os.name != "nt"),
    )
    with _PROCS_LOCK:
        _ACTIVE_PROCS.add(proc)
    try:
        deadline = time.monotonic() + timeout
        while True:
            check_job_cancelled()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(cmd, timeout)
            try:
                out_b, err_b = proc.communicate(timeout=min(0.5, remaining))
                break
            except subprocess.TimeoutExpired:
                continue
    except subprocess.TimeoutExpired:
        _kill_pid_tree(proc.pid)
        try:
            proc.kill()
            proc.communicate(timeout=2)
        except Exception:
            pass
        raise RuntimeError(f"Tiến trình {os.path.basename(str(cmd[0]))} chạy quá thời gian ({int(timeout)}s) và đã được dừng an toàn.")
    except Exception:
        _kill_pid_tree(proc.pid)
        try:
            proc.kill()
        except Exception:
            pass
        raise
    finally:
        with _PROCS_LOCK:
            _ACTIVE_PROCS.discard(proc)

    if text:
        out_val = (out_b or b"").decode("utf-8", errors="replace") if out_b is not None else ""
        err_val = (err_b or b"").decode("utf-8", errors="replace") if err_b is not None else ""
    else:
        out_val = out_b or b""
        err_val = err_b or b""

    if check and proc.returncode != 0:
        detail = (err_val if isinstance(err_val, str) else err_val.decode("utf-8", errors="replace")).strip()
        raise RuntimeError(f"Lỗi thực thi {os.path.basename(str(cmd[0]))} (mã {proc.returncode}): {detail[:320]}")

    return subprocess.CompletedProcess(cmd, proc.returncode, out_val, err_val)


def terminate_all_subprocesses() -> int:
    """Dung toan bo tien trinh con do ung dung tao ra khi tat server."""
    _SHUTTING_DOWN.set()
    with _PROCS_LOCK:
        procs = list(_ACTIVE_PROCS)
    killed = 0
    for p in procs:
        if p.poll() is None:
            _kill_pid_tree(p.pid)
            try:
                p.kill()
            except Exception:
                pass
            killed += 1
    return killed


def ensure_disk_space(target_dir: Path, min_free_mb: float = 500.0) -> float:
    """Kiem tra dung luong trong tren o dia truoc khi upload hoac render."""
    check_p = target_dir if target_dir.exists() else target_dir.parent
    usage = shutil.disk_usage(str(check_p))
    free_mb = usage.free / (1024 * 1024)
    if free_mb < min_free_mb:
        raise RuntimeError(
            f"Ổ đĩa chứa {check_p.anchor} chỉ còn trống {free_mb:.0f} MB (cần tối thiểu {min_free_mb:.0f} MB để xử lý an toàn)."
        )
    return free_mb


def safe_rmtree(target: Path, retries: int = 3) -> bool:
    """Chi cho phep xoa thu muc nam BEN TRONG D:\\AFF\\temp. Tra ve True neu thuc su da xoa sach."""
    try:
        rp = target.resolve()
    except OSError:
        return not target.exists()

    if rp == TEMP_ROOT or not security_store.is_path_within(rp, (TEMP_ROOT,)):
        log_error(f"TU CHOI XOA duong dan ngoai pham vi temp: {rp}")
        return False

    if not rp.exists():
        return True

    for attempt in range(retries):
        shutil.rmtree(rp, ignore_errors=True)
        if not rp.exists():
            return True
        gc.collect()
        time.sleep(0.12 * (attempt + 1))
    return not rp.exists()


def safe_unlink(target: Path) -> bool:
    """Chi cho phep xoa file le nam BEN TRONG D:\\AFF\\temp."""
    try:
        rp = target.resolve()
    except OSError:
        return True
    if not security_store.is_path_within(rp, (TEMP_ROOT,)):
        log_error(f"TU CHOI XOA FILE ngoai pham vi temp: {rp}")
        return False
    try:
        if rp.is_file() or rp.is_symlink():
            rp.unlink()
        return not rp.exists()
    except OSError:
        return False


def verify_output_mp4(mp4_path: Path, expect_audio: bool, expected_dur: float = 0.0) -> dict:
    """Kiem tra video thanh pham bang ffprobe: co luong video H.264 1080x1920, am thanh dung che do, thoi luong hop le."""
    if not mp4_path.is_file() or mp4_path.stat().st_size < 32 * 1024:
        raise RuntimeError("File video xuất ra bị rỗng hoặc quá nhỏ, không hợp lệ.")
    cp = run_subproc(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(mp4_path)],
        timeout=30.0,
        check=True,
    )
    info = json.loads(cp.stdout)
    dur = float(info.get("format", {}).get("duration") or 0.0)
    if dur < 1.0:
        raise RuntimeError(f"Thời lượng video thành phẩm không hợp lệ ({dur:.2f}s).")
    if expected_dur > 2.0 and abs(dur - expected_dur) > max(2.5, expected_dur * 0.15):
        raise RuntimeError(f"Thời lượng video xuất ra ({dur:.2f}s) lệch bất thường so với dự kiến ({expected_dur:.2f}s).")

    v_stream = None
    a_stream = None
    for s in info.get("streams", []):
        if s.get("codec_type") == "video" and v_stream is None:
            v_stream = s
        elif s.get("codec_type") == "audio" and a_stream is None:
            a_stream = s

    if not v_stream:
        raise RuntimeError("Video xuất ra bị thiếu luồng hình ảnh.")
    w = int(v_stream.get("width") or 0)
    h = int(v_stream.get("height") or 0)
    if (w, h) != (1080, 1920):
        raise RuntimeError(f"Độ phân giải đầu ra ({w}x{h}) không đúng chuẩn 1080x1920.")
    if expect_audio and not a_stream:
        raise RuntimeError("Chế độ có tiếng nhưng file xuất ra bị thiếu luồng âm thanh.")
    if not expect_audio and a_stream:
        raise RuntimeError("Chế độ không tiếng nhưng file xuất ra vẫn chứa luồng âm thanh.")

    nb_frames = int(v_stream.get("nb_frames") or 0)
    v_dur = float(v_stream.get("duration") or dur)
    return {"duration": dur, "video_duration": v_dur, "nb_frames": nb_frames, "width": w, "height": h, "has_audio": bool(a_stream)}


def verify_rendered_frames_qa(
    mp4_path: Path,
    shots: list,
    total_dur: float,
    has_card_text: bool = True,
    exact_nb_frames: int = 0,
    check_ocr: bool = True,
    allow_soft_issues: bool = False,
) -> dict:
    """Hau kiem toan dien sau khi render (~23MB RAM, 1 luot FFmpeg duy nhat @ 270x480 BGR24):
      1. Trich xuat 3 frame (dau, giua, cuoi) cua TUNG CANH + KHUNG HINH CUOI CUNG (nb_frames - 1).
      2. Kiem tra con sot chu chen tu video nguon trong vung hien thi 1080x1230 phia tren khung xanh hay khong (RapidOCR).
      3. Kiem tra frame den, frame loi, nhay sang trang hoac cat lan sang phan canh khac o 2 dau canh.
      4. Kiem tra vung video 1080x1230 duoc lap day (khong co vien den letterbox/pillarbox) va vung giua co chi tiet san pham.
      5. Kiem tra KHUNG XANH BAC HA, LOP PHU MO va THE CHU hien thi day du cho den tan frame cuoi cung!
    """
    import numpy as np
    try:
        import ocr_scene_engine as _ose
    except ImportError:
        _ose = None

    if not shots or total_dur <= 0.5:
        return {"checked_frames": 0, "last_frame_ok": True, "bad_shots": {}}

    total_frames = exact_nb_frames if exact_nb_frames > 2 else max(3, int(round(total_dur * 30.0)))
    last_frame_idx = max(0, total_frames - 1)

    target_indices = set()
    shot_triplets = []
    cur_t = 0.0
    for s in shots:
        d = float(s[2])
        f_start = min(last_frame_idx, max(0, int(round(cur_t * 30.0)) + 1))
        f_mid = min(last_frame_idx, max(f_start, int(round((cur_t + d * 0.5) * 30.0))))
        f_end = min(last_frame_idx, max(f_start, int(round((cur_t + d) * 30.0)) - 2))
        shot_triplets.append((f_start, f_mid, f_end))
        target_indices.update((f_start, f_mid, f_end))
        cur_t += d

    target_indices.add(last_frame_idx)
    sorted_idx = sorted(target_indices)[:120]
    idx_to_pos = {fi: pos for pos, fi in enumerate(sorted_idx)}

    # 270x480 = dung 1/4 cua 1080x1920 (vung video ro phia tren lop phu mo la y: 0..272 ~ y=0..1088 tren 1080x1920)
    qw, qh = 270, 480
    frame_bytes = qw * qh * 3
    sel_expr = "+".join(f"eq(n\\,{fi})" for fi in sorted_idx)
    cp = run_subproc(
        [
            "ffmpeg", "-nostdin", "-v", "error",
            "-i", str(mp4_path),
            "-vf", f"select='{sel_expr}',scale={qw}:{qh}:flags=fast_bilinear",
            "-fps_mode", "passthrough",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
        ],
        timeout=45.0,
        check=True,
        text=False,
    )
    raw = cp.stdout or b""
    n_got = len(raw) // frame_bytes
    if n_got <= 0:
        raise RuntimeError("Hậu kiểm thất bại: Không thể trích xuất khung hình kiểm tra từ video vừa xuất.")

    arr_bgr = np.frombuffer(raw[: n_got * frame_bytes], dtype=np.uint8).reshape((n_got, qh, qw, 3))
    bad_shots = {}
    try:
        # 1. Kiem tra toan cuc: khong bi hong den hang loat
        vid_zone_means = arr_bgr[:, 8:265, 14:256, :].mean(axis=(1, 2, 3))
        bad_dark = int((vid_zone_means < 5.0).sum())
        if bad_dark > max(1, n_got // 4):
            raise RuntimeError(f"Hậu kiểm phát hiện {bad_dark}/{n_got} khung hình vùng video bị tối đen bất thường.")

        # 2. Kiem tra KHUNG XANH BAC HA + LOP PHU MO + THE CHU tren frame dau, giua va FRAME CUOI CUNG (BGR)!
        key_positions = sorted({0, n_got // 2, n_got - 1})
        for pos in key_positions:
            fr = arr_bgr[pos].astype(np.float32)
            # Vung nen khung duoi day (y: 447..471, x: 45..225 tren 270x480 ~ y=1788..1884 tren 1080x1920)
            frame_patch = fr[447:471, 45:225, :]
            mb, mg, mr = float(frame_patch[:, :, 0].mean()), float(frame_patch[:, :, 1].mean()), float(frame_patch[:, :, 2].mean())
            is_mint = (mg >= 185.0 and mb >= 180.0 and mr >= 150.0 and mg >= mr - 5.0)
            is_red = (mr >= 95.0 and mr > mg + 35.0 and mr > mb + 30.0)
            if not (is_mint or is_red):
                raise RuntimeError(
                    f"Hậu kiểm phát hiện mất khung tại mẫu khung #{pos + 1}/{n_got} (RGB={mr:.0f},{mg:.0f},{mb:.0f})."
                )

            # Vung lop phu mo chuyen tiep (y: 301..309 tren 270x480 ~ y=1204..1236 tren 1080x1920)
            blur_tail = fr[301:309, 38:232, :]
            bg_b, bg_g, bg_r = float(blur_tail[:, :, 0].mean()), float(blur_tail[:, :, 1].mean()), float(blur_tail[:, :, 2].mean())
            if not ((bg_g >= 170.0 and bg_b >= 165.0) or bg_r >= 110.0):
                raise RuntimeError(f"Hậu kiểm phát hiện mất lớp phủ mờ chuyển tiếp tại mẫu khung #{pos + 1}/{n_got}.")

            # Vung the chu (y: 315..410, x: 35..235 tren 270x480 ~ y=1260..1640 tren 1080x1920)
            if has_card_text:
                card_zone = fr[315:410, 35:235, :]
                # Nhan dien ca chu xanh (#0F3FB5/#1C5560) lan chu do/nau (#B91C1C/#451A03) tren nen kem
                ink_mask = (card_zone[:, :, 1] < 165.0) & (card_zone[:, :, 0] < 155.0)
                ink_ratio = float(ink_mask.mean())
                if ink_ratio < 0.004:
                    raise RuntimeError(f"Hậu kiểm phát hiện mất thẻ chữ tại mẫu khung #{pos + 1}/{n_got} (kể cả khung cuối).")

        # 3. Kiem tra chi tiet TUNG CANH: frame den/nhay, cat lan bien, vien den khong lap day, mat san pham, va OCR chu chen!
        for s_idx, (f_st, f_md, f_en) in enumerate(shot_triplets):
            p_st = idx_to_pos.get(f_st)
            p_md = idx_to_pos.get(f_md)
            p_en = idx_to_pos.get(f_en)
            valid_ps = [p for p in (p_st, p_md, p_en) if p is not None and p < n_got]
            if not valid_ps:
                continue

            mid_p = p_md if (p_md is not None and p_md < n_got) else valid_ps[len(valid_ps) // 2]
            win_mid = arr_bgr[mid_p, 0:272, :, :]
            mid_mean = float(win_mid.mean())
            mid_std = float(win_mid[42:238, 32:238, :].std())

            # a) Kiem tra frame den / chay trang / mat san pham (vung trung tam trong rong phang)
            if mid_mean < 9.0 or mid_mean > 249.0:
                bad_shots[s_idx] = "frame_black_or_white"
                continue
            if mid_std < 7.0:
                bad_shots[s_idx] = "missing_product_detail"
                continue

            # b) Kiem tra nhay hinh / cat lan sang phan canh khac o 2 dau canh (f_st hoac f_en den/trang dot ngot hoac lech cuc lon)
            edge_glitch = False
            for ep in (p_st, p_en):
                if ep is None or ep >= n_got or ep == mid_p:
                    continue
                w_ep = arr_bgr[ep, 0:272, :, :]
                ep_mean = float(w_ep.mean())
                if ep_mean < 8.0 or ep_mean > 250.0 or abs(ep_mean - mid_mean) > 95.0:
                    edge_glitch = True
                    break
            if edge_glitch:
                bad_shots[s_idx] = "boundary_flash_or_bleed"
                continue

            # c) Kiem tra lap day vung hien thi 1080x1230 (khong co vien den letterbox/pillarbox o 4 canh)
            if mid_mean > 28.0:
                top_strip = win_mid[2:12, 20:250, :]
                bot_strip = win_mid[258:268, 20:250, :]
                left_strip = win_mid[20:250, 2:10, :]
                right_strip = win_mid[20:250, 260:268, :]
                has_black_bar = any(
                    float(st_p.mean()) < 5.5 and float(st_p.std()) < 3.0
                    for st_p in (top_strip, bot_strip, left_strip, right_strip)
                )
                if has_black_bar:
                    bad_shots[s_idx] = "unfilled_black_border"
                    continue

            # d) Kiem tra RapidOCR xem con sot chu chen ky thuat so trong cua so video da render khong
            if check_ocr and _ose is not None:
                ocr_positions = sorted(set(valid_ps))
                windows = [arr_bgr[op, 0:272, :, :] for op in ocr_positions]
                subject = _ose.estimate_subject_and_talking_head(windows)
                _, residual_found, _ = _ose.classify_segment_text_boxes(
                    [(frame, _ose.run_ocr_on_bgr(frame)) for frame in windows],
                    prelim_subject_norm=subject["subject_norm"],
                    scene_motion=subject["action_energy"],
                )
                if residual_found:
                    bad_shots[s_idx] = f"residual_overlay_text:{','.join(residual_found[:2])}"

        if bad_shots and not allow_soft_issues:
            summary = "; ".join(f"cảnh #{k+1} ({v})" for k, v in list(bad_shots.items())[:4])
            raise RuntimeError(f"Hậu kiểm phát hiện cảnh chưa đạt chuẩn: {summary}")

        return {
            "checked_frames": int(n_got),
            "shots_verified": len(shots),
            "last_frame_index": int(last_frame_idx),
            "last_frame_ok": True,
            "bad_shots": bad_shots,
        }
    finally:
        if _ose is not None:
            _ose.unload_ocr_engine()
        del arr_bgr
        del raw


def next_unique_output_path(output_dir: Path, slug: str) -> Path:
    """Tao ten file MP4 khong bao gio ghi de video thanh pham cu trong D:\\AFF\\output."""
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%H%M%S")
    cand = output_dir / f"{slug}-{stamp}.mp4"
    if not cand.exists():
        return cand
    idx = 2
    while True:
        cand = output_dir / f"{slug}-{stamp}-{idx}.mp4"
        if not cand.exists():
            return cand
        idx += 1


def stream_multipart_to_disk(rfile, content_type: str, content_length: int, dst_dir: Path, max_bytes: int = 1500 * 1024 * 1024) -> tuple:
    """Doc multipart/form-data theo khoi nhi phan 128KB (cua so truot an toan 100% voi moi diem cat chunk)
    va ghi TRUC TIEP xuong D:\\AFF\\temp (dinh RAM < 1 MB ke ca khi tai len hang tram MB video).
    Tra ve: (fields_dict, files_list)
      files_list = [{"field": name, "filename": orig_name, "temp_path": Path, "size": int, "sha256": str}, ...]
    """
    if content_length <= 0:
        return {}, []
    if content_length > max_bytes:
        raise ValueError(f"Tổng dung lượng tải lên vượt quá giới hạn an toàn ({max_bytes // (1024 * 1024)} MB).")

    m_boundary = None
    for seg in content_type.split(";"):
        seg = seg.strip()
        if seg.lower().startswith("boundary="):
            m_boundary = seg.split("=", 1)[1].strip().strip('"')
            break
    if not m_boundary:
        raise ValueError("Yêu cầu upload thiếu boundary hợp lệ.")

    dst_dir.mkdir(parents=True, exist_ok=True)
    delim = b"--" + m_boundary.encode("ascii", errors="ignore")
    crlf_delim = b"\r\n" + delim
    lf_delim = b"\n" + delim
    chunk_size = 131072
    keep_tail = len(crlf_delim) + 8

    rem = content_length
    buf = bytearray()

    def fill_buffer(min_bytes: int = 1) -> None:
        nonlocal rem
        while len(buf) < min_bytes and rem > 0:
            part = rfile.read(min(chunk_size, rem))
            if not part:
                rem = 0
                break
            rem -= len(part)
            buf.extend(part)

    fields = {}
    saved_files = []

    try:
        fill_buffer(len(delim) + 64)
        start_idx = buf.find(delim)
        if start_idx < 0:
            return {}, []
        del buf[: start_idx + len(delim)]

        while True:
            fill_buffer(64)
            if buf.startswith(b"--"):
                break
            if buf.startswith(b"\r\n"):
                del buf[:2]
            elif buf.startswith(b"\n"):
                del buf[:1]

            # Doc phan header cua part (toi da 32KB)
            hdr_end = -1
            hdr_sep_len = 4
            while hdr_end < 0:
                idx_crlf = buf.find(b"\r\n\r\n")
                idx_lf = buf.find(b"\n\n")
                if idx_crlf >= 0 and (idx_lf < 0 or idx_crlf < idx_lf):
                    hdr_end = idx_crlf
                    hdr_sep_len = 4
                    break
                if idx_lf >= 0:
                    hdr_end = idx_lf
                    hdr_sep_len = 2
                    break
                if rem <= 0 or len(buf) > 32768:
                    break
                fill_buffer(len(buf) + 4096)

            if hdr_end < 0:
                break

            hdr_raw = bytes(buf[:hdr_end]).decode("utf-8", errors="replace")
            del buf[: hdr_end + hdr_sep_len]

            headers = {}
            for hline in hdr_raw.splitlines():
                if ":" in hline:
                    hk, hv = hline.split(":", 1)
                    headers[hk.strip().lower()] = hv.strip()

            cd = headers.get("content-disposition", "")
            field_name = ""
            filename = None
            for part_kv in cd.split(";"):
                part_kv = part_kv.strip()
                if part_kv.lower().startswith("name="):
                    field_name = part_kv.split("=", 1)[1].strip().strip('"')
                elif part_kv.lower().startswith("filename="):
                    filename = part_kv.split("=", 1)[1].strip().strip('"')

            is_file = filename is not None and filename != ""
            tmp_fp = None
            out_f = None
            hasher = None
            written = 0
            field_buf = bytearray()

            if is_file:
                fd, raw_p = tempfile.mkstemp(prefix="_up_", suffix=".part", dir=str(dst_dir))
                os.close(fd)
                tmp_fp = Path(raw_p)
                out_f = open(tmp_fp, "wb")
                hasher = hashlib.sha256()

            try:
                while True:
                    if len(buf) < chunk_size and rem > 0:
                        fill_buffer(min(chunk_size, len(buf) + rem))

                    pos = buf.find(crlf_delim)
                    sep_nl = 2
                    if pos < 0:
                        pos_lf = buf.find(lf_delim)
                        if pos_lf >= 0:
                            pos = pos_lf
                            sep_nl = 1

                    if pos >= 0:
                        if pos > 0:
                            with memoryview(buf) as mv_all:
                                with mv_all[:pos] as payload_slice:
                                    if is_file:
                                        out_f.write(payload_slice)
                                        hasher.update(payload_slice)
                                        written += pos
                                    else:
                                        field_buf.extend(payload_slice)
                        del buf[: pos + sep_nl + len(delim)]
                        break

                    if rem <= 0:
                        if buf:
                            if is_file:
                                out_f.write(buf)
                                hasher.update(buf)
                                written += len(buf)
                            else:
                                field_buf.extend(buf)
                            buf.clear()
                        break

                    flush_n = len(buf) - keep_tail
                    if flush_n > 0:
                        with memoryview(buf) as mv_all:
                            with mv_all[:flush_n] as payload_slice:
                                if is_file:
                                    out_f.write(payload_slice)
                                    hasher.update(payload_slice)
                                    written += flush_n
                                else:
                                    if len(field_buf) + flush_n > 256 * 1024:
                                        raise ValueError("Trường văn bản trong form vượt quá 256 KB.")
                                    field_buf.extend(payload_slice)
                        del buf[:flush_n]
            finally:
                if out_f is not None:
                    out_f.close()

            if is_file and tmp_fp is not None:
                saved_files.append({
                    "field": field_name,
                    "filename": os.path.basename(filename),
                    "temp_path": tmp_fp,
                    "size": written,
                    "sha256": hasher.hexdigest(),
                })
            elif field_name:
                fields[field_name] = bytes(field_buf).decode("utf-8", errors="replace")

            if rem <= 0 and not buf:
                break

        return fields, saved_files
    except Exception:
        for item in saved_files:
            safe_unlink(item["temp_path"])
        raise
