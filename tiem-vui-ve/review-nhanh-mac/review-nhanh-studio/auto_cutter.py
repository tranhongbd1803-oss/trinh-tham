r"""Bo bien tap, nhan dien phan canh tu nhien, loc chu chen OCR cuc bo va can khung thong minh cho Review Nhanh Studio:
Nguyen tac uu tien tuyet doi:
  UU TIEN CANH SACH (Nhom A) -> TIM CANH SACH THAY THE -> NEU KHONG CO MOI TU DONG CAN KHUNG DAY CHU (Nhom B) -> NEU KHONG XU LY DUOC THI LOAI BO (Nhom C).

Tieu chuan ky thuat & nghiep vu:
  1. Cat canh hoan chinh, tu nhien: phat hien chinh xac bien chuyen canh 30fps + tach canh dai tai diem lung (valley) ket thuc thao tac, khong cat may moc theo giay co dinh, khong cat ngang giua thao tac, khong sot frame canh ke truoc/sau.
  2. Chi giu canh co gia tri gioi thieu san pham (can canh, chat lieu/cau tao, thao tac thuc te, ket qua, tong the ro dep). Loai bo canh KOC chi dung/ngoi noi chuyen suong, canh mo/rung/toi/chay sang, canh trung goc may.
  3. Quet RapidOCR ONNX nhe cuc bo (2.5 fps ban dau, tang mat do 5.0 fps khi nghi ngo co chu, co cache) va phan biet chinh xac chu chen ky thuat so (phu de, quang cao, gia ban, watermark, @account) voi chu in tu nhien tren bao bi/nhan san pham.
  4. Tu dong dich chuyen vung crop 1.0x truoc, chi zoom nhe (uu tien <= 1.20x) khi dich chuyen khong du, giu co dinh vung crop trong suot 1 phan canh, luon lap day khung 1080x1230 khong vien den, khong keo gian meo hinh.
  5. Sap xep canh khop mach giong doc (Hook -> Than bai -> Tong the/Ket qua), khong ep xen ke deu may moc, khong lap lai canh va TUYET DOI KHONG dua canh Nhom C quay lai qua fallback.
"""
import base64
import gc
import concurrent.futures
import hashlib
import json
import math
import os
import re
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

import ocr_scene_engine as _ose

try:
    import runtime_guard as _rg
except ImportError:
    _rg = None

TARGET_RATIO = 1080.0 / 1230.0  # ~0.87804878
SCAN_FPS = 5.0                  # 0.20s/frame: lay mau buoc 2 (2.5fps) cho OCR so bo va buoc 1 (5.0fps) cho canh nghi co chu
SCAN_SHORT_SIDE = 288           # ~288x512 BGR: du sac net cho RapidOCR ONNX ma ton < 55MB RAM/clip
MAX_ANALYZE_SEC = 52.0
OCR_COARSE_STEP = 5             # 1.0 fps: quet tim dau hieu chu tren moi canh
OCR_DENSE_STEP = 2              # 2.5 fps: chi dung khi canh co dau hieu chu
MAX_OCR_SCENES_PER_CLIP = 10    # video cuoi thuong chi can <=3 canh/source

ROLE_DURATION_BOUNDS = {
    "hook": (1.80, 2.30, 2.85),          # (min, ideal, max) — du lau de bat mat
    "action_demo": (2.10, 2.75, 3.60),   # Tron ven thao tac + ket qua de nguoi xem kip tham
    "detail_proof": (1.85, 2.35, 3.00),  # Can canh chat lieu / cau tao / do ngon dep
    "overview_cta": (2.00, 2.60, 3.25),  # Tong the san pham / ket qua cuoi muot ma
}

_VISION_CURATE_CACHE: Dict[tuple, list] = {}

_CACHE_LOCK = threading.Lock()
_PROBE_CACHE: Dict[tuple, dict] = {}
_CLIP_LOCAL_CACHE: Dict[tuple, list] = {}
_OCR_FRAME_CACHE: Dict[tuple, list] = {}
_LAST_EDITORIAL_REPORT: dict = {}


def get_last_editorial_report() -> dict:
    with _CACHE_LOCK:
        return dict(_LAST_EDITORIAL_REPORT)


def _file_sig(path: str) -> tuple:
    p = Path(path).resolve()
    st = p.stat()
    return (str(p), st.st_size, st.st_mtime_ns)


def evict_session_cache(path_prefix: str) -> None:
    """Giai phong cache phan tich canh & cache OCR cua phien da don."""
    norm_pref = str(Path(path_prefix).resolve()).lower()
    with _CACHE_LOCK:
        for cache in (_PROBE_CACHE, _CLIP_LOCAL_CACHE, _OCR_FRAME_CACHE):
            dead = [k for k in cache if str(k[0]).lower().startswith(norm_pref)]
            for k in dead:
                cache.pop(k, None)


def _run_cmd(cmd: list, timeout: float = 90.0, check: bool = True, text: bool = True) -> subprocess.CompletedProcess:
    if _rg is not None:
        return _rg.run_subproc(cmd, timeout=timeout, check=check, text=text)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    cp = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout,
        check=check,
        creationflags=creationflags,
    )
    if text:
        return subprocess.CompletedProcess(
            cmd,
            cp.returncode,
            (cp.stdout or b"").decode("utf-8", errors="replace"),
            (cp.stderr or b"").decode("utf-8", errors="replace"),
        )
    return cp


def probe_clip(path: str) -> dict:
    sig = _file_sig(path)
    with _CACHE_LOCK:
        cached = _PROBE_CACHE.get(sig)
        if cached is not None:
            return dict(cached)

    p = _run_cmd(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        timeout=25.0,
        check=True,
    )
    info = json.loads(p.stdout)
    dur = float(info.get("format", {}).get("duration") or 0.0)
    w, h = 0, 0
    for s in info.get("streams", []):
        if s.get("codec_type") == "video":
            w, h = int(s.get("width") or 0), int(s.get("height") or 0)
            if dur <= 0 and s.get("duration"):
                dur = float(s["duration"])
            break
    if dur <= 0 or w <= 0 or h <= 0:
        raise ValueError(f"Clip '{os.path.basename(path)}' không có luồng hình ảnh hoặc thời lượng hợp lệ.")

    res = {"duration": dur, "width": w, "height": h}
    with _CACHE_LOCK:
        if len(_PROBE_CACHE) > 256:
            _PROBE_CACHE.clear()
        _PROBE_CACHE[sig] = dict(res)
    return res


def compute_crop_box(w: int, h: int, oy_pct: float = 58.0) -> str:
    """Tinh w:h:x:y dung ti le 1080:1230, luon lap day vung hien thi, khong vien den."""
    crop_str, _ = _ose.compute_default_display_crop(w, h, oy_pct)
    return crop_str


def _compute_dhash64(gray_2d: np.ndarray) -> int:
    """Tinh 64-bit difference hash (9x8) cuc nhanh."""
    if gray_2d.size == 0:
        return 0
    small = cv2.resize(gray_2d, (9, 8), interpolation=cv2.INTER_AREA)
    bits = (small[:, 1:] > small[:, :-1]).flatten()
    val = 0
    for b in bits:
        val = (val << 1) | int(b)
    return val


def _hamming64(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def _compute_bgr_hist24(bgr_3d: np.ndarray) -> list:
    """Tinh histogram mau 24-bin (8 bin x 3 kenh) da chuan hoa L2."""
    if bgr_3d.size == 0:
        return [0.0] * 24
    feats = []
    for ch in range(3):
        hist = cv2.calcHist([bgr_3d], [ch], None, [8], [0, 256]).flatten()
        feats.extend(hist.astype(np.float32))
    vec = np.array(feats, dtype=np.float32)
    norm = float(np.linalg.norm(vec))
    if norm > 1e-6:
        vec /= norm
    return [round(float(x), 4) for x in vec]


def _hist_cosine(h1: list, h2: list) -> float:
    if not h1 or not h2:
        return 0.0
    a = np.array(h1, dtype=np.float32)
    b = np.array(h2, dtype=np.float32)
    return float(np.dot(a, b))


def _min_cross_hamming(c1: dict, c2: dict) -> int:
    hashes1 = (c1["dhash_start"], c1["dhash_mid"], c1["dhash_end"])
    hashes2 = (c2["dhash_start"], c2["dhash_mid"], c2["dhash_end"])
    return min(_hamming64(h1, h2) for h1 in hashes1 for h2 in hashes2)


def _is_visual_duplicate(c1: dict, c2: dict, strict: bool = False) -> bool:
    """Khu trung lap da khung hinh (start/mid/end dHash + 24-bin color histogram) de chan triet de canh lap goc quay."""
    min_ham = _min_cross_hamming(c1, c2)
    mid_ham = _hamming64(c1["dhash_mid"], c2["dhash_mid"])
    h_sim = _hist_cosine(c1["hist24"], c2["hist24"])
    for field, threshold in (("subject_hist24", 0.78), ("border_hist24", 0.72)):
        first, second = c1.get(field), c2.get(field)
        if first and second and any(first) and any(second):
            if _hist_cosine(first, second) < threshold:
                return False

    # Neu cung 1 clip va 2 doan nam sat nhau (< 1.0s) co mau sac va goc may tuong dong -> trung goc quay
    if c1.get("clip_path") == c2.get("clip_path"):
        gap = max(0.0, max(c1["seg_start"], c2["seg_start"]) - min(c1["seg_end"], c2["seg_end"]))
        if gap < 1.25 and min_ham <= 19 and h_sim >= 0.91:
            return True
        if min_ham <= 18 and mid_ham <= 24 and h_sim >= 0.94:
            return True

    if strict:
        return (min_ham <= 12 and h_sim >= 0.935) or (mid_ham <= 14 and h_sim >= 0.955)
    return (min_ham <= 10 and h_sim >= 0.945) or (min_ham <= 13 and mid_ham <= 14 and h_sim >= 0.962)


def _detect_raw_cut_points(path: str, duration: float) -> List[float]:
    """Phat hien chinh xac moc chuyen canh tren luong 30fps goc bang FFmpeg scene filter."""
    if duration < 1.1:
        return [0.0, round(duration, 3)]
    scan_dur = min(duration, MAX_ANALYZE_SEC)
    dec_threads = str(max(2, min(4, (os.cpu_count() or 4) // 2)))
    sc = _run_cmd(
        [
            "ffmpeg", "-nostdin", "-threads", dec_threads,
            "-t", f"{scan_dur:.2f}",
            "-i", str(path),
            "-vf", "select='gt(scene,0.105)',showinfo",
            "-an", "-f", "null", "-",
        ],
        timeout=75.0,
        check=False,
    )
    cuts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", sc.stderr or "")]
    pts = [0.0]
    for c in sorted(cuts):
        if 0.22 < c < scan_dur - 0.22 and (c - pts[-1]) >= 0.35:
            pts.append(round(c, 3))
    pts.append(round(scan_dur, 3))
    return pts


def _decode_scan_frames_bgr(path: str, duration: float, orig_w: int, orig_h: int) -> Tuple[Optional[np.ndarray], int, int]:
    """Giai ma 1 luot duy nhat clip o ~288x512 BGR @ 5.0fps de dung chung cho:
      - Kiem tra bien cat 2 dau & duong cong chuyen dong thao tac (valley splitting)
      - Phat hien talking-head & toa do san pham/tay
      - Quet RapidOCR ONNX 2 cap mat do (2.5fps -> 5.0fps) ma khong giai ma video lan 2!
    """
    if orig_w <= orig_h:
        sw = SCAN_SHORT_SIDE
        sh = max(64, int(round(sw * orig_h / max(1, orig_w))))
        sh -= sh % 2
    else:
        sh = SCAN_SHORT_SIDE
        sw = max(64, int(round(sh * orig_w / max(1, orig_h))))
        sw -= sw % 2

    scan_dur = min(duration, MAX_ANALYZE_SEC)
    dec_threads = str(max(2, min(4, (os.cpu_count() or 4) // 2)))
    cp = _run_cmd(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-threads", dec_threads,
            "-t", f"{scan_dur:.2f}",
            "-i", str(path),
            "-vf", f"fps={SCAN_FPS},scale={sw}:{sh}:flags=fast_bilinear",
            "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
        ],
        timeout=75.0,
        check=False,
        text=False,
    )
    raw = cp.stdout or b""
    frame_bytes = sw * sh * 3
    n_frames = len(raw) // frame_bytes if frame_bytes > 0 else 0
    if n_frames <= 0:
        return None, sw, sh
    # Copy sang mang rieng va giai phong buffer stdout ngay de tiet kiem RAM
    arr = np.frombuffer(raw[: n_frames * frame_bytes], dtype=np.uint8).reshape((n_frames, sh, sw, 3)).copy()
    del raw
    return arr, sw, sh


def _scan_scene_and_frames(path: str, duration: float, orig_w: int, orig_h: int):
    """Chay song song 2 lan doc FFmpeg doc lap, khong thay doi du lieu dau ra.

    Chi bat tren may >= 6 CPU logic va clip >= 4 giay. Day khong phai song
    song theo clip/OCR, nen gioi han toi da dung 2 tac vu va khong tang dot
    bien RAM. Co co moi truong de tat nhanh neu driver/codec cu gap van de.
    """
    can_parallel = (
        duration >= 4.0
        and (os.cpu_count() or 1) >= 6
        and os.environ.get("RN_DISABLE_PARALLEL_SCAN") != "1"
    )
    if not can_parallel:
        return (
            _detect_raw_cut_points(path, duration),
            _decode_scan_frames_bgr(path, duration, orig_w, orig_h),
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="rn-scan") as pool:
        cut_future = pool.submit(_detect_raw_cut_points, path, duration)
        frame_future = pool.submit(_decode_scan_frames_bgr, path, duration, orig_w, orig_h)
        return cut_future.result(), frame_future.result()


def _refine_two_ended_boundaries(
    frames_bgr: Optional[np.ndarray],
    raw_a: float,
    raw_b: float,
    is_clip_start: bool,
    is_clip_end: bool,
    clip_dur: float,
) -> Tuple[float, float]:
    """Cat sach 2 dau phan canh: lui bien an toan >= 0.16s tai diem chuyen canh va kiem tra bien do sang/mau
    de KHONG BAO GIO de sot frame cua phan canh truoc/sau hoac nhay den/trang."""
    span = raw_b - raw_a
    if span < 0.60:
        return round(max(0.0, raw_a), 3), round(min(clip_dur, raw_b), 3)

    buf_head = 0.08 if is_clip_start else (0.17 if span >= 1.30 else min(0.15, span * 0.18))
    buf_tail = 0.10 if is_clip_end else (0.18 if span >= 1.30 else min(0.15, span * 0.18))
    a = max(0.0, raw_a + buf_head)
    b = min(clip_dur, raw_b - buf_tail)

    if frames_bgr is None or len(frames_bgr) < 4 or (b - a) < 0.95:
        return round(a, 3), round(max(a + 0.35, b), 3)

    n_f = len(frames_bgr)
    # Quet lui vao trong toi da 3 buoc (0.12s/buoc) neu sat bien con nhay chuyen canh hoac fade den/trang
    for _ in range(3):
        if b - a < 1.05:
            break
        ia = min(n_f - 2, max(0, int(round(a * SCAN_FPS))))
        diff_head = float(np.abs(frames_bgr[ia + 1].astype(np.int16) - frames_bgr[ia].astype(np.int16)).mean())
        y_head = float(frames_bgr[ia].mean())
        if diff_head > 19.5 or y_head < 16.0 or y_head > 246.0:
            a = round(a + 0.12, 3)
        else:
            break

    for _ in range(3):
        if b - a < 1.05:
            break
        ib = min(n_f - 1, max(1, int(round(b * SCAN_FPS))))
        diff_tail = float(np.abs(frames_bgr[ib].astype(np.int16) - frames_bgr[ib - 1].astype(np.int16)).mean())
        y_tail = float(frames_bgr[ib].mean())
        if diff_tail > 19.5 or y_tail < 16.0 or y_tail > 246.0:
            b = round(b - 0.12, 3)
        else:
            break

    return round(a, 3), round(max(a + 0.35, min(clip_dur, b)), 3)


def _split_long_scene_at_action_valleys(
    frames_bgr: Optional[np.ndarray],
    seg_a: float,
    seg_b: float,
) -> List[Tuple[float, float]]:
    """Voi canh quay lien tuc dai (> 4.2s): KHONG cat may moc theo so giay co dinh!
    Tim cac diem lung chuyen dong (local motion valleys — khoanh khac tay vua hoan tat 1 thao tac va dung nhe de thay ket qua)
    cach nhau 1.75s..3.85s de moi phan canh luon tron ven tu luc bat dau thao tac den khi thay ket qua."""
    total_len = seg_b - seg_a
    if total_len <= 4.25 or frames_bgr is None or len(frames_bgr) < 6:
        return [(round(seg_a, 3), round(seg_b, 3))]

    i0 = min(len(frames_bgr) - 2, max(0, int(round(seg_a * SCAN_FPS))))
    i1 = min(len(frames_bgr), max(i0 + 2, int(round(seg_b * SCAN_FPS))))
    sub = frames_bgr[i0:i1]
    h, w = sub.shape[1:3]
    # Tinh nang luong chuyen dong trong vung trung tam san pham/tay (20%..85% khung hinh)
    cy0, cy1 = int(h * 0.18), max(int(h * 0.18) + 4, int(h * 0.86))
    cx0, cx1 = int(w * 0.12), max(int(w * 0.12) + 4, int(w * 0.88))
    grays = [cv2.cvtColor(f[cy0:cy1, cx0:cx1], cv2.COLOR_BGR2GRAY).astype(np.float32) for f in sub]
    raw_mot = np.array([float(np.abs(grays[k + 1] - grays[k]).mean()) for k in range(len(grays) - 1)], dtype=np.float32)
    if raw_mot.size < 6:
        return [(round(seg_a, 3), round(seg_b, 3))]

    kernel = np.array([0.25, 0.50, 0.25], dtype=np.float32)
    smooth_mot = np.convolve(raw_mot, kernel, mode="same")

    intervals = []
    cur_start = seg_a
    min_chunk = 1.80
    max_chunk = 3.75

    while (seg_b - cur_start) > 4.20:
        win_a = cur_start + min_chunk
        win_b = min(seg_b - 1.35, cur_start + max_chunk)
        if win_b <= win_a + 0.15:
            break

        ka = max(0, min(len(smooth_mot) - 1, int(round((win_a - seg_a) * SCAN_FPS))))
        kb = max(ka + 1, min(len(smooth_mot), int(round((win_b - seg_a) * SCAN_FPS)) + 1))

        # Uu tien diem valley co chuyen dong thap SAU mot dinh thao tac (de khach kip nhin thay ket qua thao tac)
        best_k = ka
        best_valley_val = 1e9
        for k in range(ka, kb):
            pre_peak = float(smooth_mot[max(0, k - 5) : k + 1].max()) if k >= 1 else float(smooth_mot[k])
            # Diem valley tot = chuyen dong tai k thap, nhung truoc do da co thao tac ro (pre_peak cao)
            valley_cost = float(smooth_mot[k]) - min(2.5, pre_peak * 0.18)
            if valley_cost < best_valley_val:
                best_valley_val = valley_cost
                best_k = k

        split_t = round(seg_a + (best_k + 0.5) / SCAN_FPS, 3)
        if split_t - cur_start >= 1.25:
            intervals.append((round(cur_start, 3), round(split_t - 0.04, 3)))
            cur_start = round(split_t + 0.04, 3)
        else:
            break

    if seg_b - cur_start >= 1.10:
        intervals.append((round(cur_start, 3), round(seg_b, 3)))
    elif intervals:
        prev_a, _ = intervals[-1]
        intervals[-1] = (prev_a, round(seg_b, 3))
    else:
        intervals.append((round(seg_a, 3), round(seg_b, 3)))

    return intervals


def _get_cached_frame_ocr(clip_sig: tuple, frame_idx: int, frame_bgr: np.ndarray) -> List[dict]:
    if _rg is not None:
        _rg.check_job_cancelled()
    key = (clip_sig[0], clip_sig[1], clip_sig[2], int(frame_idx))
    with _CACHE_LOCK:
        cached = _OCR_FRAME_CACHE.get(key)
    if cached is not None:
        return list(cached)

    boxes = _ose.run_ocr_on_bgr(frame_bgr)
    with _CACHE_LOCK:
        if len(_OCR_FRAME_CACHE) > 2400:
            _OCR_FRAME_CACHE.clear()
        _OCR_FRAME_CACHE[key] = list(boxes)
    return boxes


def _measure_crop_visual_features(
    seg_frames_bgr: np.ndarray,
    crop_norm: Tuple[float, float, float, float],
) -> dict:
    """Do do net, anh sang, chuyen dong thao tac va dHash/Hist24 NGAY TRONG VUNG CROP 1080:1230 DA GIAI."""
    n_f, sh, sw, _ = seg_frames_bgr.shape
    rx0, ry0, rx1, ry1 = crop_norm
    # Vung nhin ro phia tren lop phu mo (~89% phia tren cua 1080:1230)
    clear_ry1 = ry0 + (ry1 - ry0) * 0.89
    x0 = max(0, min(sw - 4, int(round(rx0 * sw))))
    x1 = max(x0 + 4, min(sw, int(round(rx1 * sw))))
    y0 = max(0, min(sh - 4, int(round(ry0 * sh))))
    y1 = max(y0 + 4, min(sh, int(round(clear_ry1 * sh))))

    sub_crops = seg_frames_bgr[:, y0:y1, x0:x1, :]
    grays = [cv2.cvtColor(sub_crops[i], cv2.COLOR_BGR2GRAY).astype(np.float32) for i in range(n_f)]
    mid_i = n_f // 2
    mid_bgr = sub_crops[mid_i]
    mid_gray = grays[mid_i]

    if n_f >= 2:
        diffs = [np.abs(grays[i + 1] - grays[i]) for i in range(n_f - 1)]
        mot_map = np.mean(diffs, axis=0)
    else:
        diffs = []
        mot_map = np.zeros_like(mid_gray)

    ch_h, ch_w = mid_gray.shape[:2]
    fy0, fy1 = int(ch_h * 0.16), max(int(ch_h * 0.16) + 2, int(ch_h * 0.90))
    fx0, fx1 = int(ch_w * 0.10), max(int(ch_w * 0.10) + 2, int(ch_w * 0.90))
    focus_mot = float(mot_map[fy0:fy1, fx0:fx1].mean())
    global_mot = float(mot_map.mean())
    if diffs:
        step_mots = [float(d[fy0:fy1, fx0:fx1].mean()) for d in diffs]
        static_ratio = float(sum(1 for m in step_mots if m < 1.15) / len(step_mots))
    else:
        static_ratio = 1.0

    lap = cv2.Laplacian(mid_gray, cv2.CV_32F)
    sharpness = float(lap.var()) if lap.size > 0 else 0.0
    gx = cv2.Sobel(mid_gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(mid_gray, cv2.CV_32F, 0, 1, ksize=3)
    focus_edge = float(np.hypot(gx[fy0:fy1, fx0:fx1], gy[fy0:fy1, fx0:fx1]).mean())

    brightness = float(mid_gray.mean())
    contrast = float(mid_gray.std())

    ycrcb = cv2.cvtColor(mid_bgr, cv2.COLOR_BGR2YCrCb)
    cr, cb = ycrcb[:, :, 1], ycrcb[:, :, 2]
    skin_ratio = float(((cr >= 135) & (cr <= 173) & (cb >= 77) & (cb <= 127)).mean())

    return {
        "brightness": round(brightness, 2),
        "contrast": round(contrast, 2),
        "sharpness": round(sharpness, 2),
        "focus_motion": round(focus_mot, 2),
        "global_motion": round(global_mot, 2),
        "static_ratio": round(static_ratio, 3),
        "focus_edge": round(focus_edge, 2),
        "skin_ratio": round(skin_ratio, 3),
        "dhash_start": _compute_dhash64(grays[0].astype(np.uint8)),
        "dhash_mid": _compute_dhash64(mid_gray.astype(np.uint8)),
        "dhash_end": _compute_dhash64(grays[-1].astype(np.uint8)),
        "hist24": _compute_bgr_hist24(mid_bgr),
    }


def _score_product_value_and_role(st: dict, seg_dur: float, pos_ratio: float, text_group: str, zoom: float) -> Tuple[bool, float, str, str]:
    """Cham diem gia tri gioi thieu san pham va phan loai vai tro canh (hook / action_demo / detail_proof / overview_cta)."""
    bright = st["brightness"]
    contrast = st["contrast"]
    sharp = st["sharpness"]
    f_mot = st["focus_motion"]
    g_mot = st["global_motion"]
    s_ratio = float(st.get("static_ratio", 0.0))
    skin = st["skin_ratio"]

    if bright < 24.0 or bright > 242.0 or contrast < 11.2 or sharp < 26.0:
        return False, 0.0, "detail_proof", "Loại do cảnh mờ, quá tối hoặc cháy sáng"

    # Loai bo canh dung yen giong anh tinh / freeze frame (khong co chuyen dong video thuc)
    if (f_mot < 1.35 and g_mot < 1.25) or s_ratio >= 0.72:
        return False, 0.0, "detail_proof", "Loại do cảnh đứng yên giống ảnh tĩnh (không có chuyển động video)"

    if g_mot > 20.0 and g_mot > f_mot * 1.30 and sharp < 95.0:
        return False, 0.0, "detail_proof", "Loại do camera rung lắc mạnh làm nhòe sản phẩm"

    sharp_score = min(3.4, math.log1p(max(0.0, sharp)) * 0.50)
    contrast_score = min(1.8, contrast / 28.0)
    bright_score = 1.2 if 50.0 <= bright <= 208.0 else 0.55
    motion_bonus = 1.15 if (f_mot >= 2.8 and s_ratio < 0.25) else (-2.2 if (f_mot < 2.0 or s_ratio >= 0.45) else 0.35)

    # Phan loai vai tro theo thao tac su dung, can canh chi tiet va bo cuc tong the
    if f_mot >= 3.4 and (skin >= 0.025 or f_mot >= 4.8) and seg_dur >= 1.25:
        role = "action_demo"
        val_bonus = min(3.2, 1.45 + f_mot * 0.22 + skin * 3.8)
        role_desc = "Cảnh thao tác sử dụng sản phẩm thực tế và kết quả trực quan"
    elif pos_ratio <= 0.24 and f_mot >= 2.2:
        role = "hook"
        val_bonus = 2.25
        role_desc = "Cảnh mở đầu trực quan thu hút chú ý vào sản phẩm"
    elif 1.8 <= f_mot <= 5.0 and sharp >= 100.0 and pos_ratio >= 0.58 and s_ratio < 0.35:
        role = "overview_cta"
        val_bonus = 1.85
        role_desc = "Cảnh quay tổng thể sản phẩm có chuyển động mượt, rõ nét"
    else:
        role = "detail_proof"
        val_bonus = 1.55 + min(1.3, st["focus_edge"] * 0.045)
        role_desc = "Cận cảnh chi tiết chất liệu, cấu tạo và độ hoàn thiện sản phẩm"

    # Uu tien nhe cho canh Nhom A (khong can zoom) so voi Nhom B
    clean_bonus = 0.65 if text_group == "A" else max(0.0, 0.25 - (zoom - 1.0) * 1.1)
    score = round(sharp_score + contrast_score + bright_score + val_bonus + clean_bonus + motion_bonus, 2)
    if score < 3.0:
        return False, score, role, "Loại do thiếu chi tiết trực quan về sản phẩm"
    return True, score, role, role_desc


def _try_find_clean_subspan(
    per_frame_overlays: List[Tuple[int, List[Tuple[float, float, float, float]]]],
    seg_i0: int,
    seg_i1: int,
    orig_w: int,
    orig_h: int,
    subject_norm: Tuple[float, float, float, float],
    core_norm: Tuple[float, float, float, float],
    user_oy: float,
    active_bounds: Tuple[float, float, float, float],
) -> Optional[Tuple[int, int, dict]]:
    """Neu 1 phan canh dai chi bi dinh chu phu de pop-up o 1 doan ngan dau/cuoi,
    tach lay doan con lien tuc >= 1.30s (>= 7 frame @ 5fps) SACH HOAN TOAN (Nhom A) hoac can khung sach (Nhom B)."""
    n_len = seg_i1 - seg_i0
    min_frames = 7  # >= 1.40s
    if n_len < min_frames + 2:
        return None

    ov_map = {fi: boxes for fi, boxes in per_frame_overlays}
    # Tim day con lien tuc dai nhat khong co overlay_boxes
    best_run = None
    run_start = None
    for fi in range(seg_i0, seg_i1):
        has_ov = bool(ov_map.get(fi))
        if not has_ov:
            if run_start is None:
                run_start = fi
        else:
            if run_start is not None and (fi - run_start) >= min_frames:
                if best_run is None or (fi - run_start) > (best_run[1] - best_run[0]):
                    best_run = (run_start, fi)
            run_start = None
    if run_start is not None and (seg_i1 - run_start) >= min_frames:
        if best_run is None or (seg_i1 - run_start) > (best_run[1] - best_run[0]):
            best_run = (run_start, seg_i1)

    if best_run is not None:
        sol = _ose.classify_and_solve_clean_crop(
            orig_w, orig_h, [], subject_norm, core_norm, user_oy_pct=user_oy, active_bounds=active_bounds
        )
        if sol["usable"]:
            return best_run[0], best_run[1], sol
    return None


def _limit_face_candidates_per_source(
    candidates: List[dict], rejected_notes: List[str], clip_idx: int,
    *, talking_only: bool = False,
) -> List[dict]:
    """Keep one speaking shot when faces are allowed, otherwise one face shot."""
    limited_field = "is_talking_head" if talking_only else "has_face"
    face_candidates = [c for c in candidates if c.get(limited_field)]
    if len(face_candidates) <= 1:
        return candidates
    best_face = max(
        face_candidates,
        key=lambda x: (
            1 if x["text_group"] == "A" else 0,
            1 if x.get("pure_clean") else 0,
            float(x.get("local_score", 0.0)),
            float(x.get("sharpness", 0.0)),
        ),
    )
    kept = []
    for c in candidates:
        if c.get(limited_field) and c["uid"] != best_face["uid"]:
            rejected_notes.append(
                f"Clip #{clip_idx} ({c['seg_start']:.1f}s-{c['seg_end']:.1f}s): loại để mỗi source chỉ giữ 1 cảnh có mặt người"
            )
            continue
        kept.append(c)
    return kept


def _analyze_single_clip_local(clip_info: dict, clip_idx: int) -> Tuple[List[dict], List[str]]:
    """Phan tich 1 clip nguon:
      1. Tim bien chuyen canh 30fps + tach thao tac dai theo valley chuyen dong.
      2. Loc so bo canh mo/toi/rung & canh KOC talking-head TRUOC khi chay OCR.
      3. Quet RapidOCR 2.5fps -> 5.0fps (khi co chu), tach chu chen vs chu bao bi, phan nhom A / B / C.
      4. Loai bo tuyet doi Nhom C, luu cache ket qua theo (file_sig, user_oy).
    """
    path = clip_info["path"]
    clip_name = clip_info.get("name", f"clip{clip_idx}")
    user_oy = float(clip_info.get("oy_pct", 58.0))
    allow_product_face = clip_info.get("allow_product_face") is True
    sig = _file_sig(path)
    cache_key = (sig[0], sig[1], sig[2], round(user_oy, 1), allow_product_face)

    with _CACHE_LOCK:
        if cache_key in _CLIP_LOCAL_CACHE:
            cached_cands, cached_rej = _CLIP_LOCAL_CACHE[cache_key]
            return (
                [dict(x, clip_index=clip_idx, clip_name=clip_name) for x in cached_cands],
                list(cached_rej),
            )

    meta = probe_clip(path)
    dur = meta["duration"]
    orig_w, orig_h = meta["width"], meta["height"]

    raw_pts, decoded = _scan_scene_and_frames(path, dur, orig_w, orig_h)
    frames_bgr, sw, sh = decoded

    candidates = []
    rejected_notes = []
    try:
        raw_intervals = []
        for i in range(len(raw_pts) - 1):
            ra, rb = raw_pts[i], raw_pts[i + 1]
            a, b = _refine_two_ended_boundaries(
                frames_bgr,
                ra,
                rb,
                is_clip_start=(i == 0),
                is_clip_end=(i == len(raw_pts) - 2),
                clip_dur=dur,
            )
            if (b - a) < 0.80:
                continue
            sub_spans = _split_long_scene_at_action_valleys(frames_bgr, a, b)
            raw_intervals.extend(sub_spans)

        if not raw_intervals and dur >= 0.75:
            safe_a = round(min(0.12, dur * 0.08), 3)
            safe_b = round(max(safe_a + 0.45, dur - min(0.12, dur * 0.08)), 3)
            raw_intervals.append((safe_a, min(round(dur, 3), safe_b)))

        # Xem toan bo clip bang phep do OpenCV rat nhe, sau do moi OCR sau cac
        # canh co tiem nang nhat. Khong co ly do OCR 20-40 canh/source khi
        # timeline chi nen lay toi da khoang 3 canh tu source do.
        if frames_bgr is not None and len(raw_intervals) > MAX_OCR_SCENES_PER_CLIP:
            ranked_intervals = []
            n_tot_rank = len(frames_bgr)
            for int_i, (ra, rb) in enumerate(raw_intervals):
                mid_i = min(n_tot_rank - 1, max(0, int(round(((ra + rb) * 0.5) * SCAN_FPS))))
                gray_i = cv2.cvtColor(frames_bgr[mid_i], cv2.COLOR_BGR2GRAY)
                bright_i = float(gray_i.mean())
                contrast_i = float(gray_i.std())
                sharp_i = float(cv2.Laplacian(gray_i, cv2.CV_32F).var())
                exposure_pen = abs(bright_i - 132.0) * 0.20
                cheap_score = sharp_i * 0.055 + contrast_i * 0.32 - exposure_pen + min(3.0, rb - ra)
                bucket_i = min(2, int(3.0 * ((ra + rb) * 0.5) / max(1.0, min(dur, MAX_ANALYZE_SEC))))
                ranked_intervals.append((cheap_score, bucket_i, int_i, ra, rb))

            chosen_ids = set()
            # Giu toi da 3 canh tot nhat o moi phan dau/giua/cuoi de khong chi
            # tap trung vao mot doan cua video dai.
            for bucket_i in range(3):
                bucket_rows = sorted(
                    (r for r in ranked_intervals if r[1] == bucket_i),
                    key=lambda r: r[0],
                    reverse=True,
                )
                chosen_ids.update(r[2] for r in bucket_rows[:3])
            for row in sorted(ranked_intervals, key=lambda r: r[0], reverse=True):
                if len(chosen_ids) >= MAX_OCR_SCENES_PER_CLIP:
                    break
                chosen_ids.add(row[2])
            raw_intervals = [iv for int_i, iv in enumerate(raw_intervals) if int_i in chosen_ids]

        for sa, sb in raw_intervals:
            seg_dur = round(sb - sa, 3)
            if seg_dur < 0.75:
                continue
            pos_ratio = ((sa + sb) * 0.5) / max(1.0, dur)

            if frames_bgr is None or len(frames_bgr) == 0:
                continue

            n_tot = len(frames_bgr)
            i0 = min(n_tot - 1, max(0, int(math.floor((sa + 0.04) * SCAN_FPS))))
            i1 = min(n_tot, max(i0 + 1, int(math.ceil((sb - 0.04) * SCAN_FPS))))
            seg_frames = frames_bgr[i0:i1]
            if len(seg_frames) == 0:
                continue

            # Buoc A: Loc so bo do sang / do net co ban TRUOC khi goi OCR de tiet kiem CPU
            mid_g = cv2.cvtColor(seg_frames[len(seg_frames) // 2], cv2.COLOR_BGR2GRAY)
            pre_bright = float(mid_g.mean())
            pre_std = float(mid_g.std())
            pre_lap = float(cv2.Laplacian(mid_g, cv2.CV_32F).var())
            if pre_bright < 22.0 or pre_bright > 244.0 or pre_std < 10.5 or pre_lap < 20.0:
                rejected_notes.append(f"Clip #{clip_idx} ({sa:.1f}s-{sb:.1f}s): loại sơ bộ do cảnh mờ/tối/cháy sáng")
                continue

            # Buoc B: Nhan dien KOC talking-head & vien den co san trong video nguon.
            # Khong loai talking-head tai day: moi canh co mat deu phai di qua
            # buoc day crop con nua mat ben duoi, tru khi nguoi dung cho phep
            # hien toan mat.
            sample_list = [seg_frames[k] for k in sorted({0, len(seg_frames) // 2, len(seg_frames) - 1})]
            prelim_subj = _ose.estimate_subject_and_talking_head(sample_list)

            active_bounds = _ose.detect_nonblack_content_bounds(sample_list)

            # Buoc C: OCR thich ung. Quet 1fps tren TOAN BO canh; neu thay chu
            # moi tang len 2.5fps. Van xem tat ca clip/canh nhung khong goi ONNX
            # 5 lan moi giay mot cach lang phi.
            coarse_indices = sorted(
                set(range(i0, i1, OCR_COARSE_STEP)) | {i0, (i0 + i1 - 1) // 2, max(i0, i1 - 1)}
            )
            ocr_by_idx: Dict[int, List[dict]] = {}
            any_text_detected = False
            for fi in coarse_indices:
                bxs = _get_cached_frame_ocr(sig, fi, frames_bgr[fi])
                ocr_by_idx[fi] = bxs
                if bxs:
                    any_text_detected = True

            # Neu nghi co chu -> tang len 2.5fps. Chi khi can cat cuu mot canh
            # Nhom C o ben duoi moi quet day 5fps de tim chinh xac doan sach.
            if any_text_detected:
                for fi in range(i0, i1, OCR_DENSE_STEP):
                    if fi not in ocr_by_idx:
                        ocr_by_idx[fi] = _get_cached_frame_ocr(sig, fi, frames_bgr[fi])

            ordered_fis = sorted(ocr_by_idx.keys())
            frame_ocr_pairs = [(frames_bgr[fi], ocr_by_idx[fi]) for fi in ordered_fis]
            overlay_boxes, overlay_texts, packaging_texts = _ose.classify_segment_text_boxes(
                frame_ocr_pairs,
                prelim_subject_norm=prelim_subj["subject_norm"],
                scene_motion=prelim_subj["action_energy"],
            )

            if overlay_boxes:
                refined_subj = _ose.estimate_subject_and_talking_head(
                    [seg_frames[k] for k in range(0, len(seg_frames), max(1, len(seg_frames) // 5))],
                    excluded_norm_boxes=overlay_boxes,
                )
            else:
                refined_subj = prelim_subj

            crop_sol = _ose.classify_and_solve_clean_crop(
                orig_w,
                orig_h,
                overlay_boxes=overlay_boxes,
                subject_norm=refined_subj["subject_norm"],
                core_norm=refined_subj["core_norm"],
                user_oy_pct=user_oy,
                active_bounds=active_bounds,
            )

            # Neu ca doan bi xep Nhom C nhung thuc chat chi dinh phu de pop-up o ria dau/cuoi -> thu cat lay doan con sach >= 1.40s
            if (
                not crop_sol["usable"]
                and any_text_detected
                and (i1 - i0) >= 9
                and os.environ.get("RN_ENABLE_DENSE_OCR_RESCUE") == "1"
            ):
                for fi in range(i0, i1):
                    if fi not in ocr_by_idx:
                        ocr_by_idx[fi] = _get_cached_frame_ocr(sig, fi, frames_bgr[fi])
                per_frame_ov = []
                for fi in range(i0, i1):
                    ov_f, _, _ = _ose.classify_segment_text_boxes(
                        [(frames_bgr[fi], ocr_by_idx.get(fi, []))],
                        prelim_subject_norm=refined_subj["subject_norm"],
                        scene_motion=refined_subj["action_energy"],
                    )
                    per_frame_ov.append((fi, ov_f))
                rescued = _try_find_clean_subspan(
                    per_frame_ov,
                    i0,
                    i1,
                    orig_w,
                    orig_h,
                    refined_subj["subject_norm"],
                    refined_subj["core_norm"],
                    user_oy,
                    active_bounds,
                )
                if rescued is not None:
                    ri0, ri1, r_sol = rescued
                    sa = round(max(sa, ri0 / SCAN_FPS + 0.04), 3)
                    sb = round(min(sb, ri1 / SCAN_FPS - 0.04), 3)
                    if sb - sa >= 1.20:
                        seg_dur = round(sb - sa, 3)
                        seg_frames = frames_bgr[ri0:ri1]
                        crop_sol = r_sol
                        overlay_texts = []
                        overlay_boxes = []

            face_boxes = list(refined_subj.get("face_boxes_norm") or [])
            if crop_sol["usable"] and face_boxes and not allow_product_face:
                face_crop = _ose.adjust_crop_to_half_face(
                    orig_w,
                    orig_h,
                    crop_sol,
                    face_boxes,
                    refined_subj["core_norm"],
                    overlay_boxes,
                    active_bounds=active_bounds,
                )
                if face_crop is None:
                    crop_sol = dict(crop_sol, usable=False)
                    rejected_notes.append(
                        f"Clip #{clip_idx} ({sa:.1f}s-{sb:.1f}s): loại cảnh có mặt người vì không thể chỉ giữ nửa mặt mà vẫn giữ trọn sản phẩm/thao tác"
                    )
                else:
                    crop_sol = face_crop

            if not crop_sol["usable"]:
                sample_ov = ", ".join(overlay_texts[:2]) if overlay_texts else "chữ chèn đè sản phẩm"
                rejected_notes.append(
                    f"Clip #{clip_idx} ({sa:.1f}s-{sb:.1f}s): LOẠI NHÓM C ({sample_ov}) — không thể tách chữ mà vẫn giữ trọn sản phẩm"
                )
                continue

            # Buoc D: Do chat luong & dHash ngay trong vung crop sach da giai
            vis_st = _measure_crop_visual_features(seg_frames, crop_sol["crop_norm"])
            mid_frame = seg_frames[len(seg_frames) // 2]
            height, width = mid_frame.shape[:2]
            x0, y0, x1, y1 = crop_sol["crop_norm"]
            sx0, sy0, sx1, sy1 = refined_subj["core_norm"]
            subject_patch = mid_frame[
                int(max(y0, sy0) * height):int(min(y1, sy1) * height),
                int(max(x0, sx0) * width):int(min(x1, sx1) * width),
            ]
            crop_frame = mid_frame[int(y0 * height):int(y1 * height), int(x0 * width):int(x1 * width)]
            border_width = max(1, crop_frame.shape[1] // 6)
            border_pixels = np.concatenate(
                (crop_frame[:, :border_width], crop_frame[:, -border_width:]), axis=1,
            )
            ok_q, q_score, role, role_desc = _score_product_value_and_role(
                vis_st, seg_dur, pos_ratio, crop_sol["group"], crop_sol["zoom"]
            )
            if not ok_q:
                rejected_notes.append(f"Clip #{clip_idx} ({sa:.1f}s-{sb:.1f}s): {role_desc}")
                continue

            min_d, ideal_d, max_d = ROLE_DURATION_BOUNDS.get(role, (1.05, 1.45, 2.0))
            uid = hashlib.sha1(
                f"{sig[0]}|{sig[1]}|{sa:.3f}|{sb:.3f}|{crop_sol['crop']}".encode("utf-8")
            ).hexdigest()[:14]

            pkg_note = f" (giữ tự nhiên nhãn bao bì: {', '.join(packaging_texts[:2])})" if packaging_texts else ""
            candidates.append({
                "uid": uid,
                "clip_path": path,
                "clip_index": clip_idx,
                "clip_name": clip_name,
                "clip_dur": dur,
                "orig_w": orig_w,
                "orig_h": orig_h,
                "seg_start": sa,
                "seg_end": sb,
                "avail_dur": seg_dur,
                "pos_ratio": round(pos_ratio, 3),
                "text_group": crop_sol["group"],          # "A" hoac "B" (Nhom C da bi loai tuyet doi)
                "pure_clean": bool(crop_sol["pure_clean"]),
                "zoom": crop_sol["zoom"],
                "oy_pct": crop_sol["oy_pct"],
                "crop": crop_sol["crop"],
                "crop_norm": crop_sol["crop_norm"],
                "subject_norm": refined_subj["subject_norm"],
                "core_norm": refined_subj["core_norm"],
                "overlay_boxes": overlay_boxes,
                "overlay_samples": overlay_texts,
                "packaging_samples": packaging_texts,
                "has_face": bool(face_boxes),
                "is_talking_head": bool(prelim_subj["is_talking_head"] or refined_subj["is_talking_head"]),
                "face_kept_ratio": float(crop_sol.get("face_kept_ratio", 0.0)),
                "local_score": q_score,
                "editorial_score": q_score,
                "role": role,
                "ideal_dur": round(min(seg_dur, ideal_d), 2),
                "visual_desc": role_desc,
                "reason_kept": f"{crop_sol['note']}{pkg_note} | Nét {vis_st['sharpness']:.0f}, thao tác {vis_st['focus_motion']:.1f}",
                "focus_motion": vis_st["focus_motion"],
                "sharpness": vis_st["sharpness"],
                "brightness": vis_st["brightness"],
                "skin_ratio": vis_st["skin_ratio"],
                "dhash_start": vis_st["dhash_start"],
                "dhash_mid": vis_st["dhash_mid"],
                "dhash_end": vis_st["dhash_end"],
                "hist24": vis_st["hist24"],
                "subject_hist24": _compute_bgr_hist24(subject_patch),
                "border_hist24": _compute_bgr_hist24(border_pixels),
                "usable": True,
            })
    finally:
        del frames_bgr

    # Moi source chi duoc giu toi da 1 canh con mat nguoi. Chon canh sach,
    # net va co gia tri ban hang cao nhat; cac canh mat khac loai de tranh lap KOC.
    candidates = _limit_face_candidates_per_source(
        candidates, rejected_notes, clip_idx, talking_only=allow_product_face,
    )

    # Khu trung lap cuc bo trong cung 1 clip: LUON UU TIEN GIU CANH NHOM A SACH TRUOC NHOM B!
    candidates.sort(key=lambda x: (0 if x["text_group"] == "A" else 1, 0 if x["pure_clean"] else 1, -x["local_score"]))
    dedup_clip = []
    for c in candidates:
        dup_of = next((kept for kept in dedup_clip if _is_visual_duplicate(c, kept, strict=False)), None)
        if dup_of is not None:
            rejected_notes.append(
                f"Clip #{clip_idx} ({c['seg_start']:.1f}s-{c['seg_end']:.1f}s): loại do trùng góc máy trong cùng clip với đoạn {dup_of['seg_start']:.1f}s"
            )
            continue
        dedup_clip.append(c)
    dedup_clip.sort(key=lambda x: x["seg_start"])

    with _CACHE_LOCK:
        if len(_CLIP_LOCAL_CACHE) > 96:
            _CLIP_LOCAL_CACHE.clear()
        _CLIP_LOCAL_CACHE[cache_key] = ([dict(x) for x in dedup_clip], list(rejected_notes[:30]))
    return dedup_clip, rejected_notes


def _attach_whisper_speech_cues_and_selling_points(candidates: List[dict], timed_transcripts: dict) -> None:
    """Gan moc loi thoai Whisper trung khop thoi gian [seg_start..seg_end] de hieu y ban hang ma canh dang minh hoa."""
    for c in candidates:
        segs = timed_transcripts.get(c["clip_path"]) or []
        overlapped = []
        for ts in segs:
            ov = min(c["seg_end"], ts["end"]) - max(c["seg_start"], ts["start"])
            if ov >= 0.25 and ts.get("text"):
                overlapped.append(ts["text"].strip())
        speech_cue = " ".join(overlapped).strip()[:160]
        c["speech_cue"] = speech_cue
        if speech_cue:
            c["selling_point"] = f"Minh họa trực quan cho ý: {speech_cue[:100]}"
        else:
            c["selling_point"] = f"{c['visual_desc']} (Clip #{c['clip_index']} @ {c['seg_start']:.1f}s)"


def _text_tokens(s: str) -> set:
    return {w for w in re.findall(r"[a-zA-ZÀ-ỹ0-9]+", (s or "").lower()) if len(w) > 1}


def _selling_point_overlap(sp_a: str, sp_b: str) -> float:
    ta, tb = _text_tokens(sp_a), _text_tokens(sp_b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(1, min(len(ta), len(tb)))


def _extract_candidate_thumb(cand: dict, tw: int = 216, th: int = 246) -> Optional[np.ndarray]:
    """Trich 1 frame giua cua ung vien dung theo khung crop 1080:1230 de Gemini Vision soi truc tiep."""
    try:
        mid_t = (float(cand["seg_start"]) + float(cand["seg_end"])) * 0.5
        crop = str(cand.get("crop") or "")
        vf = f"crop={crop},scale={tw}:{th}:flags=fast_bilinear" if crop else f"scale={tw}:{th}:flags=fast_bilinear"
        cp = _run_cmd(
            [
                "ffmpeg", "-nostdin", "-v", "error",
                "-ss", f"{max(0.0, mid_t):.3f}", "-i", str(cand["clip_path"]),
                "-frames:v", "1", "-vf", vf,
                "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
            ],
            timeout=15.0,
            check=False,
            text=False,
        )
        raw = cp.stdout or b""
        need = tw * th * 3
        if len(raw) < need:
            return None
        return np.frombuffer(raw[:need], dtype=np.uint8).reshape((th, tw, 3)).copy()
    except Exception:
        return None


def _curate_candidates_with_gemini_vision(
    usable_pool: List[dict],
    product_hint: str,
    gemini_api_key: str,
    rejected_notes: List[str],
) -> Tuple[List[dict], bool]:
    """Dung Gemini Vision soi truc tiep tung canh: loai canh sai san pham / nguoi la / goc xau,
    cham diem tham my (1-10) va mo ta noi dung canh de ghep khop loi dan."""
    clean_key = (gemini_api_key or "").strip()
    if not clean_key or not usable_pool:
        return usable_pool, False

    max_eval = min(24, len(usable_pool))
    eval_cands = usable_pool[:max_eval]
    rest_cands = usable_pool[max_eval:]

    tw, th = 216, 246
    thumbs = []
    valid_indices = []
    for i, c in enumerate(eval_cands):
        im = _extract_candidate_thumb(c, tw=tw, th=th)
        if im is not None:
            lbl = f"#{len(valid_indices) + 1}"
            cv2.rectangle(im, (4, 4), (62, 34), (15, 15, 15), -1)
            cv2.putText(im, lbl, (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (0, 255, 255), 2, cv2.LINE_AA)
            thumbs.append(im)
            valid_indices.append(i)

    if len(thumbs) < 2:
        return usable_pool, False

    cols = min(6, len(thumbs))
    rows = (len(thumbs) + cols - 1) // cols
    sheet = np.zeros((rows * th, cols * tw, 3), dtype=np.uint8)
    for k, im in enumerate(thumbs):
        r, col = divmod(k, cols)
        sheet[r * th : (r + 1) * th, col * tw : (col + 1) * tw] = im

    ok_enc, jpg_buf = cv2.imencode(".jpg", sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
    if not ok_enc:
        return usable_pool, False
    jpg_bytes = jpg_buf.tobytes()
    cache_key = (hashlib.sha256(jpg_bytes).hexdigest()[:24], (product_hint or "").strip().lower())

    verdicts = None
    with _CACHE_LOCK:
        if cache_key in _VISION_CURATE_CACHE:
            verdicts = list(_VISION_CURATE_CACHE[cache_key])

    if verdicts is None:
        prod_label = (product_hint or "").strip() or "sản phẩm chính xuất hiện nhiều nhất trong các ô ảnh"
        prompt = (
            f"Bạn là đạo diễn dựng video bán hàng TikTok khó tính. Dưới đây là bảng gồm {len(thumbs)} khung hình đánh số #1 đến #{len(thumbs)} "
            f"cho sản phẩm mục tiêu: '{prod_label}'.\n\n"
            "Hãy soi KỸ từng ô ảnh và đánh giá:\n"
            "1. keep = false (LOẠI NGAY) nếu ô ảnh rơi vào BẤT KỲ lỗi nào sau đây:\n"
            "   - KHÔNG có sản phẩm mục tiêu, hoặc là sản phẩm KHÁC / người lạ không liên quan / cảnh nói chuyện không khoe sản phẩm.\n"
            "   - Góc quay xấu, mờ nhòe, lộn xộn, bị cắt cụt xấu, thiếu thẩm mỹ, không tôn được vẻ đẹp/độ ngon của sản phẩm.\n"
            "   - Chứa chữ chèn lớn/logo đè lên sản phẩm.\n"
            "2. keep = true CHỈ khi ảnh thấy RÕ sản phẩm mục tiêu và đẹp mắt, đáng lên video.\n"
            "3. beauty (1..10): 9-10 = rất đẹp, tôn dáng/ngon mắt, ánh sáng đẹp; 7-8 = rõ đẹp; 5-6 = tạm; <=4 = xấu.\n"
            "4. role: chọn 1 trong ['hook', 'action_demo', 'detail_proof', 'overview_cta'].\n"
            "5. desc: mô tả ngắn tiếng Việt (6-12 chữ) đúng những gì đang diễn ra trong ảnh để khớp lời dẫn.\n\n"
            "Trả về ĐÚNG JSON thuần dạng mảng: "
            "[{\"id\": 1, \"keep\": true, \"beauty\": 8, \"role\": \"action_demo\", \"desc\": \"...\"}, ...]"
        )
        req_body = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpg_bytes).decode("ascii")}},
                ]
            }],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        payload_bytes = json.dumps(req_body).encode("utf-8")
        for model_name in ("gemini-3.5-flash", "gemini-flash-latest", "gemini-3.5-flash-lite"):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                req = urllib.request.Request(
                    url,
                    data=payload_bytes,
                    headers={"Content-Type": "application/json", "x-goog-api-key": clean_key},
                )
                with urllib.request.urlopen(req, timeout=45) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                cands_g = res_data.get("candidates") or []
                if not cands_g:
                    continue
                txt = cands_g[0]["content"]["parts"][0]["text"].strip()
                if txt.startswith("```"):
                    txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
                    txt = re.sub(r"\s*```$", "", txt)
                parsed = json.loads(txt)
                if isinstance(parsed, dict) and isinstance(parsed.get("scenes"), list):
                    parsed = parsed["scenes"]
                if isinstance(parsed, list) and parsed:
                    verdicts = parsed
                    with _CACHE_LOCK:
                        if len(_VISION_CURATE_CACHE) > 24:
                            _VISION_CURATE_CACHE.clear()
                        _VISION_CURATE_CACHE[cache_key] = list(verdicts)
                    break
            except Exception:
                continue

    if not verdicts:
        return usable_pool, False

    v_map = {}
    for v in verdicts:
        if isinstance(v, dict) and "id" in v:
            try:
                v_map[int(v["id"])] = v
            except Exception:
                pass

    kept = []
    fallback_rejected = []
    for k, orig_i in enumerate(valid_indices, start=1):
        c = dict(eval_cands[orig_i])
        v = v_map.get(k)
        if not v:
            kept.append(c)
            continue
        is_keep = bool(v.get("keep", True))
        beauty = max(1.0, min(10.0, float(v.get("beauty", 6))))
        role_v = str(v.get("role") or "").strip()
        if role_v in ROLE_DURATION_BOUNDS:
            c["role"] = role_v
            min_d, ideal_d, max_d = ROLE_DURATION_BOUNDS[role_v]
            c["min_d"] = min_d
            c["ideal_dur"] = min(c["avail_dur"], ideal_d)
            c["max_d"] = max_d
        desc_v = str(v.get("desc") or "").strip()
        if desc_v:
            c["visual_desc"] = desc_v
        c["vision_beauty"] = beauty
        c["editorial_score"] = round(beauty * 1.45 + float(c.get("local_score", 5.0)) * 0.35, 2)
        if is_keep and beauty >= 5.0:
            kept.append(c)
        else:
            rejected_notes.append(
                f"Clip #{c['clip_index']} ({c['seg_start']:.1f}s-{c['seg_end']:.1f}s): Gemini Vision loại (điểm đẹp {beauty:.0f}/10 — {desc_v or 'sai sản phẩm hoặc góc chưa đẹp'})"
            )
            fallback_rejected.append(c)

    if len(kept) >= 4:
        return kept + rest_cands, True
    fallback_rejected.sort(key=lambda x: -float(x.get("vision_beauty", 0.0)))
    return kept + fallback_rejected[: max(0, 5 - len(kept))] + rest_cands, True


def analyze_visual_inventory(
    clips: list,
    timed_transcripts: dict = None,
    gemini_api_key: str = "",
    product_hint: str = "",
    progress_cb=None,
) -> dict:
    """Phan tich toan bo kho canh sach (Nhom A & Nhom B), khu trung lap uu tien canh sach Nhom A,
    loai bo tuyet doi Nhom C va tinh dung luong tu lieu sach thuc te."""
    active = [c for c in clips if isinstance(c, dict) and c.get("enabled", True)]
    if not active:
        raise ValueError("Chưa có clip nguồn nào được bật!")

    timed_transcripts = timed_transcripts or {}
    all_cands = []
    rejected_notes = []
    for idx, c in enumerate(active, start=1):
        cands, rej = _analyze_single_clip_local(c, idx)
        all_cands.extend(cands)
        rejected_notes.extend(rej)
        if progress_cb:
            progress_cb(idx, len(active))

    # Khong unload RapidOCR tai day: cung job con dung chinh engine nay cho
    # hau kiem frame thanh pham. Giu lai tranh nap ONNX lan hai (ket qua OCR,
    # mat do quet va thuat toan chon canh hoan toan khong thay doi).
    # app.run_render_job se giai phong engine trong finally khi job ket thuc.

    _attach_whisper_speech_cues_and_selling_points(all_cands, timed_transcripts)

    # Khu trung lap XUYEN QUA CAC CLIP: Sap xep Nhom A len truoc Nhom B de canh sach luon thang va thay the canh dinh chu!
    all_cands.sort(
        key=lambda x: (
            0 if x["text_group"] == "A" else 1,
            0 if x["pure_clean"] else 1,
            x["zoom"],
            -x["editorial_score"],
        )
    )

    usable_pool = []
    for c in all_cands:
        dup_of = next((k for k in usable_pool if _is_visual_duplicate(c, k, strict=True)), None)
        if dup_of is not None:
            rejected_notes.append(
                f"Clip #{c['clip_index']} ({c['seg_start']:.1f}s-{c['seg_end']:.1f}s, Nhóm {c['text_group']}): "
                f"loại do đã có cảnh {'sạch Nhóm A' if dup_of['text_group'] == 'A' else 'tốt hơn'} ở Clip #{dup_of['clip_index']} ({dup_of['seg_start']:.1f}s) thay thế"
            )
            continue

        usable_pool.append(dict(c))

    # Dung Gemini Vision soi truc tiep khung hinh de loai canh sai san pham / nguoi la / goc xau va cham diem tham my
    usable_pool, used_vision = _curate_candidates_with_gemini_vision(
        usable_pool, product_hint=product_hint, gemini_api_key=gemini_api_key, rejected_notes=rejected_notes
    )

    group_a_pool = [c for c in usable_pool if c["text_group"] == "A"]
    group_b_pool = [c for c in usable_pool if c["text_group"] == "B"]

    natural_sum_a = sum(float(c.get("ideal_dur", 1.5)) for c in group_a_pool)
    max_clean_a = sum(float(c["avail_dur"]) for c in group_a_pool)
    natural_sum_all = sum(float(c.get("ideal_dur", 1.5)) for c in usable_pool)
    max_clean_all = sum(float(c["avail_dur"]) for c in usable_pool)

    if max_clean_all >= 30.8 and len(usable_pool) >= 10:
        rec_duration = round(min(37.5, max(31.5, min(max_clean_all * 0.90, natural_sum_all * 1.12))), 1)
    elif max_clean_all > 0:
        rec_duration = round(min(37.5, max(4.0, min(max_clean_all * 0.92, natural_sum_all * 1.08))), 1)
    else:
        rec_duration = 0.0

    gc.collect()
    return {
        "candidates": usable_pool,
        "group_a_count": len(group_a_pool),
        "group_b_count": len(group_b_pool),
        "max_clean_a_duration": round(max_clean_a, 2),
        "natural_a_duration": round(natural_sum_a, 2),
        "rejected_notes": rejected_notes[:35],
        "used_vision": used_vision,
        "natural_duration": round(natural_sum_all, 2),
        "max_clean_duration": round(max_clean_all, 2),
        "recommended_duration": rec_duration,
    }


def _split_script_beats(script_text: str) -> List[str]:
    if not script_text or not script_text.strip():
        return []
    return [s.strip() for s in re.split(r"(?<=[.!?…])\s+", script_text.strip()) if s.strip()]


def plan_auto_cuts(
    clips: list,
    target_duration: float,
    pace: str = "nhanh",
    progress_cb=None,
    script_text: str = "",
    timed_transcripts: dict = None,
    gemini_api_key: str = "",
    product_hint: str = "",
    precomputed_inventory: dict = None,
    must_cover_audio: bool = False,
) -> list:
    """Lap timeline bien tap theo thu tu uu tien nghiem ngat:
      1. Uu tien tuyet doi canh sach Nhom A: Neu kho canh Nhom A du phu thoi luong, 100% video chi dung Nhom A!
      2. Chi khi Nhom A thieu thoi luong (hoac khong co canh sach thay the) moi lay bo sung canh Nhom B da can khung day sach chu (uu tien 1.0x shift truoc zoom <= 1.2x).
      3. Tuyet doi khong bao gio lay canh Nhom C, khong lap lai canh cu, khong tang toc may moc.
      4. Neu tong tu lieu sach (A + B) ngan hon yeu cau, ghi nhan ro shortage_warning de he thong dieu chinh hoac thong bao minh bach.
    """
    global _LAST_EDITORIAL_REPORT
    if not clips:
        raise ValueError("Chưa có clip nguồn nào!")

    if must_cover_audio:
        effective_target = max(2.0, float(target_duration))
    else:
        effective_target = min(39.4, max(2.0, float(target_duration)))

    inv = precomputed_inventory or analyze_visual_inventory(
        clips,
        timed_transcripts=timed_transcripts,
        gemini_api_key=gemini_api_key,
        product_hint=product_hint,
        progress_cb=progress_cb,
    )
    all_usable = [dict(c) for c in inv["candidates"] if c.get("usable", True) and c.get("text_group") in ("A", "B")]
    if not all_usable:
        raise ValueError(
            "Không tìm được phân cảnh sạch hợp lệ nào từ video nguồn (toàn bộ cảnh đều dính chữ chèn đè lên sản phẩm hoặc quá mờ/rung). "
            "Vui lòng thêm clip nguồn sạch hơn!"
        )

    pace_mult = 1.0 if pace == "nhanh" else 1.20
    for c in all_usable:
        min_d, ideal_d, max_d = ROLE_DURATION_BOUNDS.get(c["role"], (1.05, 1.45, 2.05))
        c["min_d"] = round(min(c["avail_dur"], min_d), 3)
        c["max_d"] = round(min(c["avail_dur"], max_d * pace_mult), 3)
        c["plan_d"] = round(min(c["max_d"], max(c["min_d"], float(c.get("ideal_dur", ideal_d)) * pace_mult)), 3)
        c["stretch_cap"] = round(min(c["avail_dur"], max(c["max_d"], 3.55 if c["role"] == "action_demo" else 2.55)), 3)

    # Keep every usable angle available, including scenes already reframed
    # to remove overlays. Ranking still prefers clean original crops.
    active_pool = all_usable

    # 1. Chon canh Mo dau (Hook: uu tien Nhom A -> role hook/action_demo -> diem cao)
    hooks_ranked = sorted(
        active_pool,
        key=lambda x: (
            1 if x["text_group"] == "A" else 0,
            1.0 if x["role"] == "hook" else (0.75 if x["role"] == "action_demo" else 0.2),
            x["editorial_score"],
        ),
        reverse=True,
    )
    opening_shot = hooks_ranked[0]
    remaining = [c for c in active_pool if c["uid"] != opening_shot["uid"]
                 and not _is_visual_duplicate(c, opening_shot, strict=False)]

    # 2. Chon canh Ket thuc (Tong the / Ket qua san pham: uu tien Nhom A -> overview_cta/action_demo)
    closing_shot = None
    if len(remaining) >= 2:
        cta_ranked = sorted(
            remaining,
            key=lambda x: (
                1 if x["text_group"] == "A" else 0,
                1.0 if x["role"] == "overview_cta" else (0.65 if x["role"] in ("action_demo", "detail_proof") else 0.2),
                0.35 if x["clip_index"] != opening_shot["clip_index"] else 0.0,
                x["editorial_score"],
            ),
            reverse=True,
        )
        closing_shot = cta_ranked[0]
        remaining = [c for c in remaining if c["uid"] != closing_shot["uid"]]

    # 3. Chon Than bai khop mach cau giong doc (luon uu tien Nhom A truoc Nhom B)
    beats = _split_script_beats(script_text)
    body_beats = beats[1:-1] if len(beats) >= 3 else beats[1:]
    budget_for_body = effective_target - opening_shot["plan_d"] - (closing_shot["plan_d"] if closing_shot else 0.0)

    selected_body = []
    avail_rem = list(remaining)

    source_counts = {opening_shot["clip_index"]: 1}
    if closing_shot:
        source_counts[closing_shot["clip_index"]] = source_counts.get(closing_shot["clip_index"], 0) + 1

    def _source_penalty(cand: dict) -> float:
        used_n = source_counts.get(cand["clip_index"], 0)
        return (0.0, 0.75, 2.25, 5.0)[min(used_n, 3)]

    def _eligible_body() -> list:
        picked = [opening_shot] + selected_body + ([closing_shot] if closing_shot else [])
        distinct = [c for c in avail_rem
                    if source_counts.get(c["clip_index"], 0) < 3
                    and not any(_is_visual_duplicate(c, old, strict=False) for old in picked)]
        return [c for c in distinct if source_counts.get(c["clip_index"], 0) < 2] or distinct

    def _take_body(cand: dict) -> None:
        selected_body.append(cand)
        avail_rem.remove(cand)
        source_counts[cand["clip_index"]] = source_counts.get(cand["clip_index"], 0) + 1

    ACTION_BEAT_HINTS = {
        "mặc", "phối", "mang", "đi", "xỏ", "cầm", "mở", "xé", "cắn", "nhai", "ăn", "chấm",
        "pha", "rót", "uống", "kéo", "gấp", "lau", "rửa", "bôi", "thoa", "xịt", "thử", "dùng", "đeo",
    }
    DETAIL_BEAT_HINTS = {
        "chất", "vải", "form", "phom", "mũi", "quai", "đế", "màu", "đường", "may", "khóa",
        "hạt", "miếng", "giòn", "thơm", "mềm", "dày", "mịn", "nhẹ", "bóng", "chi", "tiết",
    }

    for beat in body_beats:
        if not avail_rem or sum(x["plan_d"] for x in selected_body) >= budget_for_body + 0.65:
            break
        beat_toks = _text_tokens(beat)
        wants_action = bool(beat_toks & ACTION_BEAT_HINTS)
        wants_detail = bool(beat_toks & DETAIL_BEAT_HINTS)

        def _beat_match_key(cand: dict) -> tuple:
            cand_toks = _text_tokens(f"{cand.get('selling_point','')} {cand.get('visual_desc','')} {cand.get('speech_cue','')}")
            overlap = len(beat_toks & cand_toks) / max(1.0, math.sqrt(max(1, len(beat_toks))))
            role_b = 0.0
            if wants_action and cand["role"] == "action_demo":
                role_b = 1.45
            elif wants_detail and cand["role"] == "detail_proof":
                role_b = 1.15
            elif cand["role"] == "action_demo":
                role_b = 0.65
            else:
                role_b = 0.20
            live_b = 0.55 if float(cand.get("focus_motion", 0.0)) >= 2.8 else -0.50
            clean_tier = 1 if cand["text_group"] == "A" else 0
            return (clean_tier, cand["editorial_score"] * 0.45 + overlap * 5.5 + role_b + live_b - _source_penalty(cand))

        eligible = _eligible_body()
        if not eligible:
            break
        chosen = max(eligible, key=_beat_match_key)
        _take_body(chosen)

    # Bo sung them canh gia tri cao neu van con ngan sach thoi luong (uu tien Nhom A tuyet doi & canh co chuyen dong)
    while avail_rem and sum(x["plan_d"] for x in selected_body) < budget_for_body - 0.40:
        # Uu tien toi da 3 canh/source. Neu moi source deu da cham tran ma van
        # thieu thoi luong thi moi noi mem, khong hy sinh do dai video/giong doc.
        eligible = _eligible_body()
        if not eligible:
            break
        chosen = max(
            eligible,
            key=lambda x: (
                1 if x["text_group"] == "A" else 0,
                x["editorial_score"] + (0.85 if x["role"] == "action_demo" else 0.0) + (0.5 if float(x.get("focus_motion", 0.0)) >= 2.8 else 0.0) - _source_penalty(x),
                -x["zoom"],
            ),
        )
        _take_body(chosen)

    # Giu dung thu tu khop mach loi dan (chi doi vi tri ke can neu 2 canh dung sat nhau qua giong nhau)
    ordered_body = []
    pool_body = list(selected_body)
    prev_s = opening_shot
    while pool_body:
        best_i = 0
        best_adj = -1e9
        for idx_p, cand in enumerate(pool_body):
            ham = _min_cross_hamming(prev_s, cand)
            diff_clip_b = 0.35 if cand["clip_path"] != prev_s["clip_path"] else 0.0
            sim_pen = -3.8 if ham <= 13 else 0.0
            rhythm_b = 0.25 if cand["role"] != prev_s["role"] else 0.0
            # Phat manh neu nhay coc xa khoi thu tu cau loi dan (-idx_p * 1.35)
            val = diff_clip_b + sim_pen + rhythm_b - idx_p * 1.35
            if val > best_adj:
                best_adj = val
                best_i = idx_p
        chosen_next = pool_body.pop(best_i)
        ordered_body.append(chosen_next)
        prev_s = chosen_next

    timeline = [opening_shot] + ordered_body + ([closing_shot] if closing_shot else [])

    # 4. Can chinh thoi luong tu nhien theo noi dung canh (toc do giu nguyen 1.0x, khong ep cung 1 so giay)
    cur_total = sum(x["plan_d"] for x in timeline)
    if cur_total > effective_target + 0.08:
        while len(timeline) > 2 and sum(x["min_d"] for x in timeline) > effective_target:
            body_indices = list(range(1, len(timeline) - (1 if closing_shot else 0)))
            if not body_indices:
                break
            # Neu can bo bot canh: bo canh Nhom B truoc, sau do moi bo detail_proof diem thap!
            drop_i = min(
                body_indices,
                key=lambda ii: (
                    1 if timeline[ii]["text_group"] == "A" else 0,
                    1 if timeline[ii]["role"] == "action_demo" else 0,
                    timeline[ii]["editorial_score"],
                ),
            )
            timeline.pop(drop_i)

        min_sum = sum(x["min_d"] for x in timeline)
        plan_sum = sum(x["plan_d"] for x in timeline)
        if plan_sum > effective_target and plan_sum > min_sum:
            ratio = max(0.0, (effective_target - min_sum) / max(0.01, plan_sum - min_sum))
            for x in timeline:
                x["plan_d"] = round(x["min_d"] + (x["plan_d"] - x["min_d"]) * ratio, 3)

    elif cur_total < effective_target - 0.08:
        cap_sum = sum(x["stretch_cap"] for x in timeline)
        if cap_sum >= effective_target:
            need = effective_target - cur_total
            room = max(0.01, cap_sum - cur_total)
            for x in timeline:
                add = need * ((x["stretch_cap"] - x["plan_d"]) / room)
                x["plan_d"] = round(min(x["stretch_cap"], x["plan_d"] + add), 3)
        else:
            for x in timeline:
                x["plan_d"] = x["stretch_cap"]
            # Lay them cac canh DOC LAP SACH con du trong all_usable (A truoc, B sau; KHONG BAO GIO lap canh hoac lay Nhom C!)
            used_uids = {t["uid"] for t in timeline}
            extra_clean = sorted(
                [dict(c) for c in all_usable if c["uid"] not in used_uids],
                key=lambda z: (0 if z["text_group"] == "A" else 1, z["zoom"], -z["editorial_score"]),
            )
            for cand_u in extra_clean:
                if sum(x["plan_d"] for x in timeline) >= effective_target - 0.12:
                    break
                clip_use_n = sum(1 for t in timeline if t["clip_index"] == cand_u["clip_index"])
                if clip_use_n >= 3:
                    continue
                if any(_is_visual_duplicate(cand_u, shot, strict=False) for shot in timeline):
                    continue
                rem_need = round(effective_target - sum(x["plan_d"] for x in timeline), 3)
                cand_u["plan_d"] = round(min(cand_u["avail_dur"], max(cand_u["min_d"], min(cand_u["stretch_cap"], rem_need))), 3)
                used_uids.add(cand_u["uid"])
                ins_pos = max(1, len(timeline) - (1 if closing_shot else 0))
                timeline.insert(ins_pos, cand_u)

            # Neu van thieu < 15% thoi luong, mo rong toi avail_dur sach thuc te cua tung canh (toc do van 1.0x tu nhien)
            if sum(x["plan_d"] for x in timeline) < effective_target - 0.10:
                for x in timeline:
                    if sum(t["plan_d"] for t in timeline) >= effective_target - 0.05:
                        break
                    extra_room = round(max(0.0, x["avail_dur"] - x["plan_d"]), 3)
                    if extra_room > 0:
                        take = round(min(extra_room, effective_target - sum(t["plan_d"] for t in timeline)), 3)
                        x["plan_d"] = round(x["plan_d"] + take, 3)

    # Tinh chinh sai so le mili-giay de khop muot voi thoi luong giong doc
    diff_rem = round(effective_target - sum(x["plan_d"] for x in timeline), 3)
    if 0.015 < abs(diff_rem) <= 1.5:
        for x in reversed(timeline):
            if abs(diff_rem) <= 0.01:
                break
            max_allow = round(x["avail_dur"], 3)
            min_allow = min(0.80, max_allow)
            if diff_rem > 0:
                take = round(min(diff_rem, max(0.0, max_allow - x["plan_d"])), 3)
                if take > 0:
                    x["plan_d"] = round(x["plan_d"] + take, 3)
                    diff_rem = round(diff_rem - take, 3)
            else:
                take = round(min(-diff_rem, max(0.0, x["plan_d"] - min_allow)), 3)
                if take > 0:
                    x["plan_d"] = round(x["plan_d"] - take, 3)
                    diff_rem = round(diff_rem + take, 3)

    # Xuat shots [(clip_path, start, dur, crop_str, speed)] + danh sach canh du phong sach cho Hau kiem
    final_shots = []
    report_shots = []
    used_uids_final = {x["uid"] for x in timeline}

    for idx_s, x in enumerate(timeline, start=1):
        dur_s = round(max(0.30, min(x["avail_dur"], x["plan_d"])), 3)
        slack_t = max(0.0, x["avail_dur"] - dur_s)
        # Canh thao tac lay tu dau thao tac (offset nho 15%) de khach thay tron ven bat dau -> ket qua
        offset_t = round(min(0.40, slack_t * (0.15 if x["role"] in ("hook", "action_demo") else 0.30)), 3)
        st_s = round(max(0.0, min(x["seg_start"] + offset_t, x["clip_dur"] - dur_s)), 3)
        speed_s = 1.0

        final_shots.append((x["clip_path"], st_s, dur_s, x["crop"], speed_s))
        report_shots.append({
            "shot": idx_s,
            "uid": x["uid"],
            "clip_path": x["clip_path"],
            "clip_index": x["clip_index"],
            "clip_name": x["clip_name"],
            "start": st_s,
            "end": round(st_s + dur_s, 3),
            "duration": dur_s,
            "avail_dur": x["avail_dur"],
            "seg_start": x["seg_start"],
            "seg_end": x["seg_end"],
            "orig_w": x["orig_w"],
            "orig_h": x["orig_h"],
            "crop": x["crop"],
            "text_group": x["text_group"],
            "zoom": x["zoom"],
            "oy_pct": round(x["oy_pct"], 1),
            "role": x["role"],
            "visual_desc": x.get("visual_desc", ""),
            "selling_point": x.get("selling_point", ""),
            "reason_kept": x.get("reason_kept", ""),
            "score": x["editorial_score"],
            "subject_norm": x["subject_norm"],
            "core_norm": x["core_norm"],
            "overlay_boxes": x["overlay_boxes"],
        })

    backup_pool = sorted(
        [c for c in all_usable if c["uid"] not in used_uids_final
         and not any(_is_visual_duplicate(c, x, strict=True) for x in timeline)],
        key=lambda z: (0 if z["text_group"] == "A" else 1, z["zoom"], -z["editorial_score"]),
    )
    backup_serialized = [
        {
            "uid": b["uid"],
            "clip_path": b["clip_path"],
            "clip_index": b["clip_index"],
            "clip_name": b["clip_name"],
            "seg_start": b["seg_start"],
            "seg_end": b["seg_end"],
            "avail_dur": b["avail_dur"],
            "clip_dur": b["clip_dur"],
            "crop": b["crop"],
            "text_group": b["text_group"],
            "zoom": b["zoom"],
            "role": b["role"],
            "score": b["editorial_score"],
        }
        for b in backup_pool[:16]
    ]

    actual_total = round(sum(s[2] for s in final_shots), 2)
    shortage_warning = ""
    if actual_total < effective_target - 0.65:
        shortage_warning = (
            f"Tư liệu sạch không dính chữ hiện có đạt tối đa {actual_total:.1f}s "
            f"(ngắn hơn mức {effective_target:.1f}s yêu cầu) — đã giữ nguyên 100% cảnh sạch, tuyệt đối không chèn cảnh dính chữ lỗi."
        )

    used_clip_indices = sorted({r["clip_index"] for r in report_shots})
    all_clip_indices = list(range(1, len(clips) + 1))
    unused_clips = [i for i in all_clip_indices if i not in used_clip_indices]
    group_a_used = sum(1 for r in report_shots if r["text_group"] == "A")
    group_b_used = sum(1 for r in report_shots if r["text_group"] == "B")
    source_usage = {}
    for r in report_shots:
        source_usage[r["clip_index"]] = source_usage.get(r["clip_index"], 0) + 1

    report_data = {
        "used_vision": bool(inv.get("used_vision", False)),
        "ocr_local": True,
        "total_duration": actual_total,
        "target_requested": round(target_duration, 2),
        "recommended_duration": inv["recommended_duration"],
        "max_clean_duration": inv["max_clean_duration"],
        "shots_count": len(final_shots),
        "group_a_shots": group_a_used,
        "group_b_shots": group_b_used,
        "clips_contributed": used_clip_indices,
        "clips_skipped": unused_clips,
        "source_usage": source_usage,
        "shortage_warning": shortage_warning,
        "shots": report_shots,
        "backup_candidates": backup_serialized,
        "rejected_notes": inv["rejected_notes"],
    }
    with _CACHE_LOCK:
        _LAST_EDITORIAL_REPORT = report_data

    if _rg is not None:
        _rg.log_info(
            f"OCR Smart Cut planned: {len(final_shots)} shots (A={group_a_used}, B={group_b_used}), "
            f"dur={actual_total}s/{effective_target:.2f}s, clips_used={used_clip_indices}"
        )
    return final_shots


# ============================================================================
# KIEU TIEM VUI VE: MOI CAU MOT CANH (cat dung luc het cau, canh minh hoa dung y cau)
# ============================================================================
TVV_MIN_SHOT = 1.5     # khong co canh nao ngan hon 1.5s
TVV_MAX_SHOT = 3.8     # cau dai hon -> tach 2 canh


_TVV_FACE_CACHE: Dict[tuple, bool] = {}
_TVV_FACE_DET = None


def _tvv_has_person(c: dict) -> bool:
    """Do mat nguoi bang YuNet (OpenCV DNN) tren 3 khung trong dung vung cat. Haar cu nhan nham hoa van do an thanh mat."""
    global _TVV_FACE_DET
    key = (c["clip_path"], round(c["seg_start"], 2), c["crop"])
    if key in _TVV_FACE_CACHE:
        return _TVV_FACE_CACHE[key]
    found = bool(c.get("is_talking_head"))
    try:
        import cv2 as _cv2
        model = Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"
        if model.is_file():
            if _TVV_FACE_DET is None:
                _TVV_FACE_DET = _cv2.FaceDetectorYN.create(str(model), "", (320, 320), 0.7, 0.3, 50)
            w, h, x, y = [int(float(v)) for v in str(c["crop"]).split(":")[:4]]
            cap = _cv2.VideoCapture(c["clip_path"])
            hits = 0
            try:
                for fr in (0.25, 0.5, 0.75):
                    cap.set(_cv2.CAP_PROP_POS_MSEC, (c["seg_start"] + c["avail_dur"] * fr) * 1000.0)
                    ok, f = cap.read()
                    if not ok or f is None:
                        continue
                    im = f[max(0, y):y + h, max(0, x):x + w]
                    if im.size == 0:
                        continue
                    _TVV_FACE_DET.setInputSize((im.shape[1], im.shape[0]))
                    _, faces = _TVV_FACE_DET.detect(im)
                    if faces is not None and len(faces):
                        hits += 1
            finally:
                cap.release()
            found = found or hits >= 2
        else:
            found = found or bool(c.get("has_face"))
    except Exception:
        found = found or bool(c.get("has_face"))
    _TVV_FACE_CACHE[key] = found
    if len(_TVV_FACE_CACHE) > 2000:
        _TVV_FACE_CACHE.clear()
    return found


def _tvv_build_beats(sentence_times: list, voice_delay: float, total_dur: float) -> List[dict]:
    """Doi moc cau trong file giong thanh cac 'nhip canh' [t0, t1] tren video."""
    starts = []
    for i, st in enumerate(sentence_times):
        t = voice_delay + float(st.get("start", 0.0))
        starts.append((0.0 if i == 0 else t, str(st.get("text", ""))))
    beats = []
    for i, (t0, txt) in enumerate(starts):
        t1 = starts[i + 1][0] if i + 1 < len(starts) else total_dur
        if t1 - t0 > 0.05:
            beats.append({"t0": t0, "t1": t1, "text": txt})
    # Gop nhip qua ngan vao nhip truoc (hoac nhip sau neu la nhip dau)
    merged = []
    for b in beats:
        if merged and (b["t1"] - b["t0"]) < TVV_MIN_SHOT:
            merged[-1]["t1"] = b["t1"]
            merged[-1]["text"] += " " + b["text"]
        else:
            merged.append(dict(b))
    if len(merged) >= 2 and (merged[0]["t1"] - merged[0]["t0"]) < TVV_MIN_SHOT:
        merged[1]["t0"] = merged[0]["t0"]
        merged[1]["text"] = merged[0]["text"] + " " + merged[1]["text"]
        merged.pop(0)
    # Tach nhip qua dai thanh nhieu canh deu nhau (~2.5-3.2s)
    out = []
    for b in merged:
        d = b["t1"] - b["t0"]
        n = max(1, int(math.ceil(d / 3.2))) if d > TVV_MAX_SHOT else 1
        for k in range(n):
            out.append({"t0": b["t0"] + d * k / n, "t1": b["t0"] + d * (k + 1) / n, "text": b["text"], "part": k})
    return out


def plan_cuts_theo_cau(
    clips: list,
    sentence_times: list,
    total_dur: float,
    voice_delay: float = 0.5,
    progress_cb=None,
    timed_transcripts: dict = None,
    gemini_api_key: str = "",
    product_hint: str = "",
    precomputed_inventory: dict = None,
) -> list:
    """Moi cau loi doc = 1 canh (cau dai = 2 canh). Thu tu noi dung theo cong thuc kenh:
    cau mo = canh san pham dep nhat; nua dau = canh nguoi an/ke (co mat) neu co; nua sau = can canh san pham;
    cau chot = canh tong the. Trong moi nhom, uu tien canh ma nguoi trong clip goc dang noi dung y cua cau."""
    global _LAST_EDITORIAL_REPORT
    if not clips:
        raise ValueError("Chưa có clip nguồn nào!")
    if not sentence_times:
        raise ValueError("Thiếu mốc thời gian câu của giọng đọc.")
    inv = precomputed_inventory or analyze_visual_inventory(
        clips, timed_transcripts=timed_transcripts, gemini_api_key=gemini_api_key,
        product_hint=product_hint, progress_cb=progress_cb,
    )
    pool = [dict(c) for c in inv["candidates"] if c.get("usable", True) and c.get("text_group") in ("A", "B")]
    if not pool:
        raise ValueError("Không tìm được phân cảnh sạch hợp lệ nào từ video nguồn. Vui lòng thêm clip nguồn sạch hơn!")
    if timed_transcripts:
        try:
            _attach_whisper_speech_cues_and_selling_points(pool, timed_transcripts)
        except Exception:
            pass

    # Noi cac doan lien ke cung 1 canh quay (cung clip, cung khung cat, sat nhau) -> canh dai hon khi cau can
    by_clip: Dict[str, list] = {}
    for c in pool:
        by_clip.setdefault(c["clip_path"], []).append(c)
    nxt: Dict[str, dict] = {}
    for lst in by_clip.values():
        lst.sort(key=lambda z: z["seg_start"])
        for x, y in zip(lst, lst[1:]):
            if 0 <= y["seg_start"] - x["seg_end"] <= 0.12 and y["crop"] == x["crop"]:
                nxt[x["uid"]] = y
    for c in pool:
        ext, cur, chain = c["avail_dur"], c, []
        while cur["uid"] in nxt and ext < 4.0:
            cur = nxt[cur["uid"]]
            chain.append(cur)
            ext += cur["avail_dur"] + max(0.0, cur["seg_start"] - (chain[-2]["seg_end"] if len(chain) > 1 else c["seg_end"]))
        c["_ext_avail"] = round(min(ext, 4.0), 3)
        c["_chain"] = chain

    beats = _tvv_build_beats(sentence_times, voice_delay, total_dur)
    n = len(beats)
    timeline = []      # (cand, dur)
    used = []
    src_count: Dict[int, int] = {}
    carry = 0.0

    for c in pool:
        c["_person"] = _tvv_has_person(c)
    has_faces = any(c["_person"] for c in pool)

    def _kind(i: int) -> str:
        # Cong thuc kenh: san pham dep (mo) -> nguoi an/ke (giua) -> can canh chi tiet -> tong the (chot)
        if i == 0:
            return "mo"
        if i == n - 1:
            return "chot"
        p = (beats[i]["t0"] + beats[i]["t1"]) / 2.0 / max(0.1, total_dur)
        if p < 0.2:
            return "mo"
        if p < 0.62 and has_faces:
            return "nguoi"
        return "can"

    for i, b in enumerate(beats):
        kind = _kind(i)
        beat_toks = _text_tokens(b["text"])
        remaining = round(b["t1"] - b["t0"] + carry, 3)   # phan le cua cau truoc (<0.8s) nhap vao day
        carry = 0.0
        guard = 0
        # Lap day DUNG khoang thoi gian cua cau nay (co the 2 canh neu canh ngan) -> diem chuyen cau khong bao gio lech
        while remaining > 0.05 and guard < 4:
            guard += 1
            need = remaining
            prev = timeline[-1][0] if timeline else None

            def _score(c: dict) -> float:
                sc = c["editorial_score"] * 0.5 + (3.0 if c["text_group"] == "A" else 0.0)
                face = bool(c.get("_person"))
                if kind == "mo":
                    sc += 2.0 if c["role"] in ("hook", "overview_cta") else 0.0
                    sc += -2.5 if face else 0.0
                    sc += 0.8 if float(c.get("focus_motion", 0.0)) >= 2.8 else 0.0
                elif kind == "nguoi":
                    sc += 4.0 if face else 0.0
                    sc += 1.0 if c["role"] == "action_demo" else 0.0
                elif kind == "can":
                    sc += 2.0 if not face else -2.5
                    sc += 1.2 if c["role"] in ("detail_proof", "action_demo") else 0.0
                else:  # chot
                    sc += 2.0 if c["role"] == "overview_cta" else (1.0 if c["role"] == "detail_proof" else 0.0)
                    sc += 0.5 if not face else 0.0
                cue = _text_tokens(f"{c.get('speech_cue','')} {c.get('visual_desc','')}")
                if beat_toks and cue:
                    sc += 4.0 * len(beat_toks & cue) / max(1.0, math.sqrt(len(beat_toks)))
                sc -= (0.0, 0.8, 2.2, 5.0)[min(src_count.get(c["clip_index"], 0), 3)]
                if prev is not None and c["clip_path"] == prev["clip_path"]:
                    sc -= 1.0
                if min(c["_ext_avail"], need) < TVV_MIN_SHOT <= need:
                    sc -= 3.0   # tranh canh ngan duoi 1.5s
                left = need - c["_ext_avail"]
                if left > 0.05:
                    # canh ngan hon cau: phat nhe neu phan con lai du dai cho 1 canh nua, phat nang neu de lai mau vun
                    sc -= 1.5 if left >= 1.2 else 5.0
                return sc

            used_ids = {u["uid"] for u in used}
            free = [c for c in pool if c["uid"] not in used_ids
                    and not any(_is_visual_duplicate(c, u, strict=False) for u in used)]
            if not free:
                free = [c for c in pool if c["uid"] not in used_ids]
            if not free:
                break
            best = max(free, key=_score)
            dur = round(min(best["_ext_avail"], need), 3)
            left = round(need - dur, 3)
            if 0.05 < left < 0.8 and i + 1 < n:
                # khong tao canh vun: canh sau bat dau som hon mot chut (truoc khi cau moi cat len)
                carry = left
                left = 0.0
            timeline.append((best, dur))
            used.append(best)
            # danh dau cac doan lien ke da bi canh nay "an" vao
            span_end = best["seg_start"] + dur
            for ch in best.get("_chain", []):
                if ch["seg_start"] < span_end:
                    used.append(ch)
            src_count[best["clip_index"]] = src_count.get(best["clip_index"], 0) + 1
            remaining = left
        if remaining > 0.05:
            carry += remaining
    if carry > 0.05 and timeline:
        # phan le cuoi cung: noi vao canh cuoi neu con du, khong thi them canh moi o duoi
        c0, d0 = timeline[-1]
        cap0 = c0.get("_ext_avail", c0["avail_dur"])
        add = min(carry, max(0.0, cap0 - d0))
        if add > 0:
            timeline[-1] = (c0, round(d0 + add, 3))
            carry = round(carry - add, 3)

    if carry > 0.05 and timeline:
        # Phan thieu cuoi (het canh dai): them canh doc lap con lai o cuoi, KHONG keo dai canh truoc (giu diem chuyen cau)
        for c in pool:
            if carry <= 0.05:
                break
            if c["uid"] in {u["uid"] for u in used} or any(_is_visual_duplicate(c, u, strict=False) for u in used):
                continue
            d = round(min(c["avail_dur"], max(TVV_MIN_SHOT, carry)), 3)
            timeline.append((c, d))
            used.append(c)
            carry = round(carry - d, 3)

    final_shots, report_shots = [], []
    for idx_s, (x, dur_s) in enumerate(timeline, start=1):
        cap = x.get("_ext_avail", x["avail_dur"])
        dur_s = round(max(0.30, min(cap, dur_s)), 3)
        slack_t = max(0.0, x["avail_dur"] - dur_s)
        offset_t = round(min(0.40, slack_t * (0.15 if x["role"] in ("hook", "action_demo") else 0.30)), 3)
        st_s = round(max(0.0, min(x["seg_start"] + offset_t, x["clip_dur"] - dur_s)), 3)
        final_shots.append((x["clip_path"], st_s, dur_s, x["crop"], 1.0))
        report_shots.append({
            "shot": idx_s, "uid": x["uid"], "clip_path": x["clip_path"], "clip_index": x["clip_index"],
            "clip_name": x["clip_name"], "start": st_s, "end": round(st_s + dur_s, 3), "duration": dur_s,
            "avail_dur": x["avail_dur"], "seg_start": x["seg_start"], "seg_end": x["seg_end"],
            "orig_w": x["orig_w"], "orig_h": x["orig_h"], "crop": x["crop"], "text_group": x["text_group"],
            "zoom": x["zoom"], "oy_pct": round(x["oy_pct"], 1), "role": x["role"],
            "visual_desc": x.get("visual_desc", ""), "selling_point": x.get("selling_point", ""),
            "reason_kept": x.get("reason_kept", ""), "score": x["editorial_score"],
            "subject_norm": x["subject_norm"], "core_norm": x["core_norm"], "overlay_boxes": x["overlay_boxes"],
            "beat_text": beats[min(idx_s - 1, n - 1)]["text"][:80] if idx_s - 1 < n else "",
        })
    used_uids = {u["uid"] for u in used}
    backup = sorted([c for c in pool if c["uid"] not in used_uids],
                    key=lambda z: (0 if z["text_group"] == "A" else 1, z["zoom"], -z["editorial_score"]))
    actual_total = round(sum(s[2] for s in final_shots), 2)
    shortage = ""
    if actual_total < total_dur - 0.65:
        shortage = (f"Tư liệu sạch không dính chữ chỉ đủ {actual_total:.1f}s / {total_dur:.1f}s giọng đọc — "
                    "nên thêm clip sạch hơn.")
    used_idx = sorted({r["clip_index"] for r in report_shots})
    report = {
        "mode": "moi-cau-mot-canh",
        "used_vision": bool(inv.get("used_vision", False)), "ocr_local": True,
        "total_duration": actual_total, "target_requested": round(total_dur, 2),
        "recommended_duration": inv["recommended_duration"], "max_clean_duration": inv["max_clean_duration"],
        "shots_count": len(final_shots),
        "group_a_shots": sum(1 for r in report_shots if r["text_group"] == "A"),
        "group_b_shots": sum(1 for r in report_shots if r["text_group"] == "B"),
        "clips_contributed": used_idx,
        "clips_skipped": [i for i in range(1, len(clips) + 1) if i not in used_idx],
        "source_usage": {k: sum(1 for r in report_shots if r["clip_index"] == k) for k in used_idx},
        "shortage_warning": shortage, "shots": report_shots,
        "backup_candidates": [{
            "uid": b["uid"], "clip_path": b["clip_path"], "clip_index": b["clip_index"], "clip_name": b["clip_name"],
            "seg_start": b["seg_start"], "seg_end": b["seg_end"], "avail_dur": b["avail_dur"], "clip_dur": b["clip_dur"],
            "crop": b["crop"], "text_group": b["text_group"], "zoom": b["zoom"], "role": b["role"], "score": b["editorial_score"],
        } for b in backup[:16]],
        "rejected_notes": inv["rejected_notes"],
    }
    with _CACHE_LOCK:
        _LAST_EDITORIAL_REPORT = report
    if _rg is not None:
        _rg.log_info(f"TVV moi-cau-mot-canh: {len(final_shots)} canh / {n} nhip, dur={actual_total}s/{total_dur:.2f}s")
    return final_shots
