r"""Nhan xu ly thi giac may tinh nhe (OpenCV + NumPy + RapidOCR ONNX) cho Tiem Vui Ve Studio:
  1. Nhan dien khuon mat KOC noi chuyen suong (talking-head khong gioi thieu truc quan san pham) de loai bo.
  2. Xac dinh vung trong tam San pham + Ban tay + Thao tac chinh (Subject Box).
  3. Quet RapidOCR ONNX thong minh (2-3 fps ban dau, tang mat do ~5 fps khi nghi ngo co chu) + Cache ket qua.
  4. Phan biet chinh xac CHU CHEN TREN VIDEO (phu de, quang cao, gia ban, watermark, @account)
     voi CHU TU NHIEN TREN SAN PHAM / BAO BI / NHAN MAC (khong loai nham san pham co chu tren hop/nhan).
  5. Phan loai canh Nhom A (sach) / Nhom B (co the day sach chu ra ngoai vung 1080:1230 bang dich chuyen crop truoc,
     zoom nhe <= 1.2x sau ma van giu tron san pham & thao tac) / Nhom C (khong the xu ly -> loai bo tuyet doi).
"""
import gc
import math
import os
import re
import threading
from typing import List, Optional, Tuple

import cv2
import numpy as np

TARGET_RATIO = 1080.0 / 1230.0  # ~0.87804878
PREFERRED_MAX_ZOOM = 1.20
HARD_MAX_ZOOM = 1.26

_OCR_LOCK = threading.Lock()
_RAPID_OCR = None
_FACE_CASCADE = None

# Cac mau tu khoa quang cao / phu de / watermark / gia ban tren TikTok & Douyin
OVERLAY_KEYWORD_RE = re.compile(
    r"(@[a-z0-9_.\-]{2,}|tiktok|douyin|shopee|lazada|giỏ\s*hàng|gio\s*hang|góc\s*trái|goc\s*trai|"
    r"mua\s*ngay|đặt\s*hàng|dat\s*hang|freeship|miễn\s*ship|mien\s*ship|giảm\s*giá|giam\s*gia|"
    r"flash\s*sale|sale\s*\d*|voucher|ưu\s*đãi|uu\s*dai|trợ\s*giá|tro\s*gia|chốt\s*đơn|chot\s*don|"
    r"\b\d{2,4}\s*[kK]\b|\b\d+[.,]\d+\s*(đ|vnđ|vnd)\b|link\s*bio|bấm\s*vào|bam\s*vao|"
    r"mấy\s*bà|may\s*ba|chị\s*em|chi\s*em|mọi\s*người|moi\s*nguoi|các\s*bác|cac\s*bac|"
    r"cả\s*nhà|ca\s*nha|xem\s*hết|follow|theo\s*dõi|review|cực\s*kỳ|cuc\s*ky|siêu\s*rẻ|sieu\s*re)",
    re.IGNORECASE,
)

# Cac tu ngu phap phu de tieng Viet / tieng Trung thuong chen giua video (khong phai nhan thuong hieu bao bi)
SUBTITLE_GRAMMAR_RE = re.compile(
    r"([àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]|"
    r"[\u4e00-\u9fff]|"
    r"\b(khong|không|duoc|được|cuc|cực|sieu|siêu|rat|rất|luon|luôn|nha|nhe|nhé|qua|quá|dung|dùng|tot|tốt|ben|bền|dep|đẹp|chong|chống|dinh|dính|gia|giá|chi|chỉ)\b)",
    re.IGNORECASE,
)


def get_ocr_engine():
    global _RAPID_OCR
    with _OCR_LOCK:
        if _RAPID_OCR is None:
            from rapidocr_onnxruntime import RapidOCR
            cores = os.cpu_count() or 4
            thr = max(2, min(4, cores // 2))
            try:
                _RAPID_OCR = RapidOCR(det_limit_side_len=416, use_cls=False, intra_threads=thr)
            except Exception:
                # Mot so phien ban rapidocr (vd 1.2.3) khong nhan cac tham so tren -> dung mac dinh
                _RAPID_OCR = RapidOCR()
        return _RAPID_OCR


def unload_ocr_engine() -> None:
    global _RAPID_OCR
    with _OCR_LOCK:
        if _RAPID_OCR is not None:
            _RAPID_OCR = None
            gc.collect()


def get_face_cascade():
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        xml_p = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.isfile(xml_p):
            _FACE_CASCADE = cv2.CascadeClassifier(xml_p)
    return _FACE_CASCADE


def run_ocr_on_bgr(bgr_img: np.ndarray) -> List[dict]:
    """Chay RapidOCR tren khung anh BGR, tra ve danh sach box chuan hoa [0..1]."""
    engine = get_ocr_engine()
    with _OCR_LOCK:
        raw_res, _ = engine(bgr_img, use_det=True, use_cls=False, use_rec=True)
    if not raw_res:
        return []

    h, w = bgr_img.shape[:2]
    boxes = []
    for item in raw_res:
        pts, txt, conf = item[0], str(item[1] or "").strip(), float(item[2] or 0.0)
        if conf < 0.45 or not txt:
            continue
        alnum = re.sub(r"[^a-zA-ZÀ-ỹ0-9\u4e00-\u9fff@%]", "", txt)
        if len(alnum) == 0 or (len(alnum) == 1 and conf < 0.80):
            continue

        xs = [float(p[0]) for p in pts]
        ys = [float(p[1]) for p in pts]
        x0 = max(0.0, min(xs))
        y0 = max(0.0, min(ys))
        x1 = min(float(w), max(xs))
        y1 = min(float(h), max(ys))
        if (x1 - x0) < 5 or (y1 - y0) < 5:
            continue

        dx = float(pts[1][0]) - float(pts[0][0])
        dy = float(pts[1][1]) - float(pts[0][1])
        angle = abs(math.degrees(math.atan2(dy, max(1e-5, abs(dx)))))

        boxes.append({
            "bbox": (x0, y0, x1, y1),
            "norm_bbox": (x0 / w, y0 / h, x1 / w, y1 / h),
            "text": txt,
            "conf": conf,
            "tilt_deg": round(angle, 2),
        })
    return boxes


def run_det_only_on_bgr(bgr_img: np.ndarray) -> List[dict]:
    """Chi chay buoc PHAT HIEN vung chu (DBNet, ~85ms) khong nhan dang ky tu (~10x nhanh hon det+rec).
    Dung cho quet mat do day; noi dung chu duoc ke thua tu cac frame da nhan dang day du cung vi tri."""
    engine = get_ocr_engine()
    with _OCR_LOCK:
        raw_res, _ = engine(bgr_img, use_det=True, use_cls=False, use_rec=False)
    if not raw_res:
        return []
    h, w = bgr_img.shape[:2]
    boxes = []
    for pts in raw_res:
        try:
            xs = [float(p[0]) for p in pts]
            ys = [float(p[1]) for p in pts]
        except (TypeError, IndexError):
            continue
        x0, y0 = max(0.0, min(xs)), max(0.0, min(ys))
        x1, y1 = min(float(w), max(xs)), min(float(h), max(ys))
        if (x1 - x0) < max(8.0, w * 0.035) or (y1 - y0) < max(5.0, h * 0.010):
            continue
        dx = float(pts[1][0]) - float(pts[0][0])
        dy = float(pts[1][1]) - float(pts[0][1])
        angle = abs(math.degrees(math.atan2(dy, max(1e-5, abs(dx)))))
        boxes.append({
            "bbox": (x0, y0, x1, y1),
            "norm_bbox": (x0 / w, y0 / h, x1 / w, y1 / h),
            "text": "",
            "conf": 1.0,
            "tilt_deg": round(angle, 2),
            "det_only": True,
        })
    return boxes


def _is_floating_stroked_or_banner_overlay(bgr_img: np.ndarray, bbox: Tuple[float, float, float, float]) -> bool:
    """Phan biet chu phu de chen ky thuat so (chu sang co vien den stroke outline hoac banner hop mau sac)
    voi chu in don sac tren nhan chai/hop bao bi san pham!
    """
    h, w = bgr_img.shape[:2]
    x0, y0, x1, y1 = [int(round(v)) for v in bbox]
    px0, py0 = max(0, x0 - 3), max(0, y0 - 3)
    px1, py1 = min(w, x1 + 3), min(h, y1 + 3)
    patch = bgr_img[py0:py1, px0:px1]
    if patch.size < 48:
        return False

    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)

    # 1. Dau hieu chu phu de vien stroke: Loi chu rat sang (Y>=230 hoac mau tuoi S>=140,V>=200)
    # BAO QUANH SAT 1-2px boi vien den nhan tao (Y<=32), trong khi nen ben ngoai box (outer ring) KHONG phai giay trang/den!
    bright_core = ((gray >= 230) | ((hsv[:, :, 1] >= 145) & (hsv[:, :, 2] >= 200))).astype(np.uint8)
    dark_stroke = (gray <= 34).astype(np.uint8)
    if bright_core.mean() >= 0.08 and dark_stroke.mean() >= 0.10:
        dilated_core = cv2.dilate(bright_core, np.ones((3, 3), np.uint8), iterations=1)
        halo_overlap = float((dilated_core & dark_stroke).sum()) / float(max(1, dark_stroke.sum()))
        # Kiem tra vung ngoai ria box (cach 6-12px): neu nen ngoai la anh video trung tinh (45 < mean < 210) -> chac chan la chu stroke noi!
        ox0, oy0 = max(0, x0 - 10), max(0, y0 - 10)
        ox1, oy1 = min(w, x1 + 10), min(h, y1 + 10)
        outer = cv2.cvtColor(bgr_img[oy0:oy1, ox0:ox1], cv2.COLOR_BGR2GRAY)
        outer_ring_vals = np.concatenate([outer[0, :], outer[-1, :], outer[:, 0], outer[:, -1]])
        outer_mean = float(outer_ring_vals.mean()) if outer_ring_vals.size else 128.0
        if halo_overlap >= 0.42 and (38.0 < outer_mean < 222.0):
            return True

    # 2. Banner hop mau ruc ro (do/vang/xanh neon chen quang cao: do bao hoa mau S cao dong deu o vien box)
    border_hsv = np.concatenate([hsv[0, :, :], hsv[-1, :, :], hsv[:, 0, :], hsv[:, -1, :]], axis=0)
    if border_hsv.shape[0] >= 8:
        b_bgr = np.concatenate([patch[0, :, :], patch[-1, :, :], patch[:, 0, :], patch[:, -1, :]], axis=0).astype(np.float32)
        if float(b_bgr.std(axis=0).mean()) < 9.0 and float(border_hsv[:, 1].mean()) > 130.0 and float(gray.std()) > 45.0:
            return True

    return False


def detect_nonblack_content_bounds(frames_bgr: List[np.ndarray]) -> Tuple[float, float, float, float]:
    """Phat hien vung hinh anh thuc su (loai tru vien den letterbox/pillarbox co san trong video nguon)
    de vung crop 1080:1230 luon lap day 100% hinh anh, khong bao gio dinh vien den."""
    if not frames_bgr:
        return (0.0, 0.0, 1.0, 1.0)
    mid = frames_bgr[len(frames_bgr) // 2]
    gray = cv2.cvtColor(mid, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]

    row_mean = gray.mean(axis=1)
    row_std = gray.std(axis=1)
    active_rows = np.where((row_mean > 11.0) | (row_std > 5.5))[0]

    col_mean = gray.mean(axis=0)
    col_std = gray.std(axis=0)
    active_cols = np.where((col_mean > 11.0) | (col_std > 5.5))[0]

    if len(active_rows) < h * 0.35 or len(active_cols) < w * 0.35:
        return (0.0, 0.0, 1.0, 1.0)

    y0 = float(active_rows[0]) / float(h)
    y1 = float(active_rows[-1] + 1) / float(h)
    x0 = float(active_cols[0]) / float(w)
    x1 = float(active_cols[-1] + 1) / float(w)

    if y0 < 0.02:
        y0 = 0.0
    else:
        y0 = min(0.35, y0 + 0.008)
    if y1 > 0.98:
        y1 = 1.0
    else:
        y1 = max(0.65, y1 - 0.008)
    if x0 < 0.02:
        x0 = 0.0
    else:
        x0 = min(0.35, x0 + 0.008)
    if x1 > 0.98:
        x1 = 1.0
    else:
        x1 = max(0.65, x1 - 0.008)
    return (round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4))


def estimate_subject_and_talking_head(frames_bgr: List[np.ndarray], excluded_norm_boxes: List[Tuple[float, float, float, float]] = None) -> dict:
    """Xac dinh:
      - Co phai canh KOC chi dung/ngoi noi chuyen khong gioi thieu truc quan san pham khong (is_talking_head).
      - Vung chua San pham + Ban tay + Thao tac chinh: subject_norm = (sx0, sy0, sx1, sy1) va core_norm = (cx0, cy0, cx1, cy1).
    """
    if not frames_bgr:
        return {
            "is_talking_head": False,
            "face_boxes_norm": [],
            "subject_norm": (0.22, 0.24, 0.78, 0.78),
            "core_norm": (0.32, 0.34, 0.68, 0.68),
            "action_energy": 0.0,
        }

    h, w = frames_bgr[0].shape[:2]
    grays = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in frames_bgr]
    mid_bgr = frames_bgr[len(frames_bgr) // 2]
    mid_gray = grays[len(grays) // 2]

    if len(grays) >= 2:
        diffs = [np.abs(grays[i + 1] - grays[i]) for i in range(len(grays) - 1)]
        mot_map = np.mean(diffs, axis=0)
    else:
        mot_map = np.zeros((h, w), dtype=np.float32)

    gx = cv2.Sobel(mid_gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(mid_gray, cv2.CV_32F, 0, 1, ksize=3)
    edge_map = np.hypot(gx, gy)

    ycrcb = cv2.cvtColor(mid_bgr, cv2.COLOR_BGR2YCrCb)
    cr, cb = ycrcb[:, :, 1], ycrcb[:, :, 2]
    skin_map = ((cr >= 135) & (cr <= 173) & (cb >= 77) & (cb <= 127)).astype(np.float32)

    is_talking_head = False
    face_boxes = []
    cascade = get_face_cascade()
    if cascade is not None:
        small_u8 = mid_gray.astype(np.uint8)
        detected = cascade.detectMultiScale(small_u8, scaleFactor=1.15, minNeighbors=4, minSize=(int(w * 0.14), int(w * 0.14)))
        if len(detected) > 0:
            for (fx, fy, fw, fh) in detected:
                face_boxes.append((fx, fy, fx + fw, fy + fh))
                face_area_r = (fw * fh) / float(w * h)
                face_cy_r = (fy + fh * 0.5) / float(h)
                below_y0 = min(h - 4, fy + fh)
                below_mot = float(mot_map[below_y0:, :].mean()) if below_y0 < h - 4 else 0.0
                face_mot = float(mot_map[fy : fy + fh, fx : fx + fw].mean())
                if face_area_r >= 0.085 and face_cy_r <= 0.56 and below_mot < 6.5:
                    is_talking_head = True
                elif face_area_r >= 0.032 and face_cy_r <= 0.54 and below_mot < max(4.5, face_mot * 1.40):
                    if face_mot < 12.0:
                        is_talking_head = True

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    center_prior = np.exp(-(((xx - w * 0.5) / (w * 0.42)) ** 2 + ((yy - h * 0.52) / (h * 0.44)) ** 2))
    # Khu nhieu nen tinh dong deu (tru muc trung vi cua edge_map) de tap trung vao San pham + Ban tay + Thao tac
    fg_edge = np.maximum(0.0, edge_map - float(np.percentile(edge_map, 55)))
    saliency = (fg_edge * 0.28 + mot_map * 4.2 + skin_map * (mot_map + 3.0) * 1.8) * (0.40 + 0.60 * center_prior)

    if excluded_norm_boxes:
        for (nx0, ny0, nx1, ny1) in excluded_norm_boxes:
            ix0, iy0 = max(0, int(nx0 * w) - 3), max(0, int(ny0 * h) - 3)
            ix1, iy1 = min(w, int(nx1 * w) + 3), min(h, int(ny1 * h) + 3)
            saliency[iy0:iy1, ix0:ix1] *= 0.08

    for (fx0, fy0, fx1, fy1) in face_boxes:
        if (fy0 + fy1) * 0.5 < h * 0.45:
            saliency[fy0:fy1, fx0:fx1] *= 0.20

    flat_s = saliency.flatten()
    thresh = float(np.percentile(flat_s, 86)) if flat_s.size > 0 else 0.0
    mask = saliency >= max(1e-3, thresh)
    ys_m, xs_m = np.where(mask)
    if len(xs_m) >= 16:
        weights = saliency[ys_m, xs_m]
        w_sum = float(weights.sum()) or 1.0
        scx = float((xs_m * weights).sum() / w_sum) / w
        scy = float((ys_m * weights).sum() / w_sum) / h

        raw_sx0 = float(np.percentile(xs_m, 18)) / w
        raw_sx1 = float(np.percentile(xs_m, 82)) / w
        raw_sy0 = float(np.percentile(ys_m, 18)) / h
        raw_sy1 = float(np.percentile(ys_m, 82)) / h

        hw = max(0.13, min(0.30, (raw_sx1 - raw_sx0) * 0.5))
        hh = max(0.11, min(0.26, (raw_sy1 - raw_sy0) * 0.5))
        sx0, sx1 = max(0.05, scx - hw), min(0.95, scx + hw)
        sy0, sy1 = max(0.05, scy - hh), min(0.95, scy + hh)

        chw = max(0.07, min(0.16, hw * 0.55))
        chh = max(0.06, min(0.14, hh * 0.55))
        cx0, cx1 = max(sx0, scx - chw), min(sx1, scx + chw)
        cy0, cy1 = max(sy0, scy - chh), min(sy1, scy + chh)
    else:
        sx0, sy0, sx1, sy1 = 0.24, 0.26, 0.76, 0.74
        cx0, cy0, cx1, cy1 = 0.34, 0.36, 0.66, 0.64

    return {
        "is_talking_head": is_talking_head,
        "face_boxes_norm": [
            (round(fx0 / w, 4), round(fy0 / h, 4), round(fx1 / w, 4), round(fy1 / h, 4))
            for fx0, fy0, fx1, fy1 in face_boxes
        ],
        "subject_norm": (round(sx0, 4), round(sy0, 4), round(sx1, 4), round(sy1, 4)),
        "core_norm": (round(cx0, 4), round(cy0, 4), round(cx1, 4), round(cy1, 4)),
        "action_energy": round(float(mot_map.mean()), 3),
    }


def adjust_crop_to_half_face(
    orig_w: int,
    orig_h: int,
    crop_sol: dict,
    face_boxes_norm: List[Tuple[float, float, float, float]],
    core_norm: Tuple[float, float, float, float],
    overlay_boxes: List[Tuple[float, float, float, float]],
    active_bounds: Tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0),
) -> Optional[dict]:
    """Day khung de moi canh review chi con toi da nua khuon mat.

    Uu tien day canh tren cua crop xuong qua tam mat (hop video doc), sau do
    moi thu day ngang. Neu khong dong thoi giu >=95% san pham/thao tac chinh
    va loai sach chu chen thi tra None de canh do bi loai.
    """
    if not face_boxes_norm:
        return dict(crop_sol)
    try:
        cw, ch, cx, cy = [int(v) for v in str(crop_sol["crop"]).split(":")]
    except Exception:
        return None

    nw, nh = cw / float(orig_w), ch / float(orig_h)
    old_rect = tuple(crop_sol.get("crop_norm") or (cx / orig_w, cy / orig_h, (cx + cw) / orig_w, (cy + ch) / orig_h))
    # Mat lon nhat la host chinh can day ra mep.
    face = max(face_boxes_norm, key=lambda b: max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]))
    fx0, fy0, fx1, fy1 = face
    fcx, fcy = (fx0 + fx1) * 0.5, (fy0 + fy1) * 0.5
    ccx = (core_norm[0] + core_norm[2]) * 0.5
    abx0, aby0, abx1, aby1 = active_bounds

    candidates = []
    # Cat nua tren khuon mat, giu tay/san pham thuong nam phia duoi.
    candidates.append((old_rect[0], fcy))
    # Voi video ngang/du khoang dich, cat nua mat tu canh trai/phai.
    if fcx <= ccx:
        candidates.append((fcx, old_rect[1]))
    else:
        candidates.append((fcx - nw, old_rect[1]))

    best = None
    best_score = -1e9
    for nx0, ny0 in candidates:
        nx0 = max(abx0, min(abx1 - nw, nx0))
        ny0 = max(aby0, min(aby1 - nh, ny0))
        ix = _even_int(nx0 * orig_w, 0, orig_w - cw)
        iy = _even_int(ny0 * orig_h, 0, orig_h - ch)
        rect = (ix / orig_w, iy / orig_h, (ix + cw) / orig_w, (iy + ch) / orig_h)
        if not _rect_inside_bounds(rect, active_bounds):
            continue
        if any(_rect_intersects(rect, ob, margin=0.012) for ob in overlay_boxes):
            continue
        core_kept = _rect_containment_ratio(rect, core_norm)
        if core_kept < 0.95:
            continue
        face_kept = _rect_containment_ratio(rect, face)
        # Phai con mot phan khuon mat de bo cuc khong bi cat cut vo nghia,
        # nhung tuyet doi khong duoc hien qua nua mat.
        if face_kept < 0.25 or face_kept > 0.55:
            continue
        move = abs(rect[0] - old_rect[0]) + abs(rect[1] - old_rect[1])
        score = core_kept * 3.0 - abs(face_kept - 0.50) - move
        if score > best_score:
            best_score = score
            best = (ix, iy, rect, face_kept, core_kept)

    if best is None:
        return None
    ix, iy, rect, face_kept, core_kept = best
    out = dict(crop_sol)
    out.update({
        "crop": f"{cw}:{ch}:{ix}:{iy}",
        "crop_norm": rect,
        "oy_pct": round((iy / float(max(1, orig_h - ch))) * 100.0, 1) if orig_h > ch else 50.0,
        "face_kept_ratio": round(face_kept, 3),
        "subject_kept_ratio": round(core_kept, 3),
        "note": f"{crop_sol.get('note', '')} | Đã đẩy khung chỉ giữ {int(round(face_kept * 100))}% khuôn mặt",
    })
    return out


def classify_segment_text_boxes(
    frame_ocr_list: List[Tuple[np.ndarray, List[dict]]],
    prelim_subject_norm: Tuple[float, float, float, float],
    scene_motion: float,
) -> Tuple[List[Tuple[float, float, float, float]], List[str], List[str]]:
    """Phan biet CHU CHEN TREN VIDEO (overlay_norm_boxes) voi CHU TU NHIEN TREN BAO BI / SAN PHAM (packaging_texts)."""
    if not frame_ocr_list:
        return [], [], []

    sx0, sy0, sx1, sy1 = prelim_subject_norm
    all_occ = []
    for f_idx, (bgr, boxes) in enumerate(frame_ocr_list):
        for b in boxes:
            all_occ.append((f_idx, bgr, b))

    if not all_occ:
        return [], [], []

    karaoke_bands_y = []
    static_edge_watermark_keys = set()
    moving_label_keys = set()

    for i in range(len(all_occ)):
        fi, _, bi = all_occ[i]
        bx0, by0, bx1, by1 = bi["norm_bbox"]
        bcy = (by0 + by1) * 0.5
        bcx = (bx0 + bx1) * 0.5
        t_i = re.sub(r"\s+", "", bi["text"].lower())
        same_pos_frames = 0
        for j in range(len(all_occ)):
            if i == j:
                continue
            fj, _, bj = all_occ[j]
            if fi == fj:
                continue
            jx0, jy0, jx1, jy1 = bj["norm_bbox"]
            jcy = (jy0 + jy1) * 0.5
            jcx = (jx0 + jx1) * 0.5
            t_j = re.sub(r"\s+", "", bj["text"].lower())
            if len(t_i) >= 4 and t_i == t_j:
                moved = math.hypot(bcx - jcx, bcy - jcy) > 0.025
                resized = abs((bx1 - bx0) - (jx1 - jx0)) > 0.025
                if moved or resized:
                    moving_label_keys.add(i)
            if abs(bcy - jcy) < 0.055 and t_i != t_j and abs(len(t_i) - len(t_j)) >= 2:
                karaoke_bands_y.append(bcy)
            if abs(bcx - jcx) < 0.009 and abs(bcy - jcy) < 0.009 and t_i == t_j:
                same_pos_frames += 1
        if same_pos_frames >= 1 and scene_motion >= 2.2:
            if by0 < 0.22 or by1 > 0.78 or bx0 < 0.14 or bx1 > 0.86:
                static_edge_watermark_keys.add(i)

    overlay_boxes = []
    overlay_samples = []
    packaging_samples = []
    n_frames_total = len({fi for fi, _, _ in all_occ}) if all_occ else 0
    n_frames_scanned = len(frame_ocr_list)

    for idx_o, (fi, bgr, b) in enumerate(all_occ):
        nx0, ny0, nx1, ny1 = b["norm_bbox"]
        # Loc nhieu OCR: chuoi rat ngan (<= 2 ky tu) chi xuat hien loe te o 1 frame trong khi da quet >= 3 frame
        # (thuong la OCR doan nham van/soc tren than san pham) -> khong coi la chu chen.
        alnum_len = len(re.sub(r"[^a-zA-ZÀ-ỹ0-9\u4e00-\u9fff@%]", "", b["text"]))
        is_det_only = bool(b.get("det_only"))
        # 1 ky tu don le (vd OCR doan nham '自' tren soc/van than san pham) khong bao gio la phu de/quang cao thuc su
        if alnum_len <= 1 and not is_det_only:
            continue
        if alnum_len <= 2 and n_frames_scanned >= 3 and not is_det_only:
            bcx_n, bcy_n = (nx0 + nx1) * 0.5, (ny0 + ny1) * 0.5
            seen_frames = {
                fj for fj, _, bj in all_occ
                if abs((bj["norm_bbox"][0] + bj["norm_bbox"][2]) * 0.5 - bcx_n) < 0.03
                and abs((bj["norm_bbox"][1] + bj["norm_bbox"][3]) * 0.5 - bcy_n) < 0.03
            }
            if len(seen_frames) < max(2, int(math.ceil(n_frames_scanned * 0.35))):
                continue
        bw = nx1 - nx0
        bh = ny1 - ny0
        bcy = (ny0 + ny1) * 0.5
        txt = b["text"].strip()
        words = txt.split()
        inside_subject = (nx0 >= sx0 - 0.08 and nx1 <= sx1 + 0.08
                          and ny0 >= sy0 - 0.08 and ny1 <= sy1 + 0.08)
        strong_overlay = (
            OVERLAY_KEYWORD_RE.search(txt)
            or idx_o in static_edge_watermark_keys
            or (len(words) >= 3 and SUBTITLE_GRAMMAR_RE.search(txt))
        )
        # Compact lettering that changes perspective or travels with the
        # subject can be printed or embroidered even near a frame edge.
        if (
            not is_det_only
            and inside_subject
            and bw < 0.42
            and bh < 0.18
            and len(words) <= 4
            and not strong_overlay
            and (abs(b["tilt_deg"]) >= 6.0 or idx_o in moving_label_keys)
        ):
            if txt not in packaging_samples:
                packaging_samples.append(txt)
            continue

        is_overlay = False

        # 1. Tu khoa quang cao / @account / gia tien / CTA TikTok
        if OVERLAY_KEYWORD_RE.search(txt):
            is_overlay = True
        # 2. Nam o ria tren, ria duoi, ria trai hoac ria phai khung hinh (vung phu de / logo / watermark)
        elif ny0 < 0.16 or ny1 > 0.82 or nx0 < 0.12 or nx1 > 0.88:
            is_overlay = True
        # 3. Dong chu phu de trai ngang khung hinh (>= 44% be ngang hoac >= 4 tu co ngu phap phu de)
        elif bw >= 0.44 or (len(words) >= 3 and SUBTITLE_GRAMMAR_RE.search(txt) and b["tilt_deg"] < 4.5):
            is_overlay = True
        # 3b. Dong phu de can giua ngang khung hinh (>= 3 tu, nam thang, rong >= 28%) - ke ca khi OCR mat dau tieng Viet
        elif len(words) >= 3 and abs((nx0 + nx1) * 0.5 - 0.5) < 0.07 and bw >= 0.28 and b["tilt_deg"] < 3.0:
            is_overlay = True
        # 4. Chu tieng Trung Douyin hoac phu de tieng Viet co dau + vien stroke ky thuat so
        elif len(re.findall(r"[\u4e00-\u9fff]", txt)) >= 2:
            is_overlay = True
        # 5. Nam trong dai phu de chay (karaoke) hoac watermark tinh o goc
        elif any(abs(bcy - ky) < 0.055 for ky in karaoke_bands_y) or idx_o in static_edge_watermark_keys:
            is_overlay = True
        # 6. Chu phu de ky thuat so (chu sang co vien den stroke outline noi tren nen canh, hoac banner mau neon)
        elif _is_floating_stroked_or_banner_overlay(bgr, b["bbox"]) and b["tilt_deg"] < 4.5:
            is_small_clock = bool(re.match(r"^\d{1,2}[:.]\d{2}$", txt)) and bw < 0.22
            if not is_small_clock:
                is_overlay = True

        if not is_overlay:
            # Kiem tra chu in tren bao bi / nhan san pham: nam gon trong than san pham, kich thuoc gon
            if inside_subject and bw < 0.42 and bh < 0.18:
                if txt not in packaging_samples:
                    packaging_samples.append(txt)
                continue
            is_overlay = True

        if is_overlay:
            overlay_boxes.append((nx0, ny0, nx1, ny1))
            if txt not in overlay_samples:
                overlay_samples.append(txt)

    return overlay_boxes, overlay_samples[:6], packaging_samples[:6]


def _even_int(val: float, minimum: int = 2, maximum: int = 99999) -> int:
    iv = int(round(val))
    iv -= iv % 2
    return max(minimum, min(maximum - (maximum % 2), iv))


def _base_crop_dims(orig_w: int, orig_h: int) -> Tuple[int, int]:
    if orig_w / float(orig_h) <= TARGET_RATIO:
        cw = _even_int(orig_w, 2, orig_w)
        ch = _even_int(cw / TARGET_RATIO, 2, orig_h)
        if ch > orig_h:
            ch = _even_int(orig_h, 2, orig_h)
            cw = _even_int(ch * TARGET_RATIO, 2, orig_w)
    else:
        ch = _even_int(orig_h, 2, orig_h)
        cw = _even_int(ch * TARGET_RATIO, 2, orig_w)
        if cw > orig_w:
            cw = _even_int(orig_w, 2, orig_w)
            ch = _even_int(cw / TARGET_RATIO, 2, orig_h)
    return cw, ch


def _rect_intersects(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], margin: float = 0.0) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b[0] - margin, b[1] - margin, b[2] + margin, b[3] + margin
    return not (ax1 <= bx0 or ax0 >= bx1 or ay1 <= by0 or ay0 >= by1)


def _rect_containment_ratio(crop_r: Tuple[float, float, float, float], subj_r: Tuple[float, float, float, float]) -> float:
    cx0, cy0, cx1, cy1 = crop_r
    sx0, sy0, sx1, sy1 = subj_r
    area_s = max(1e-6, (sx1 - sx0) * (sy1 - sy0))
    ix0, iy0 = max(cx0, sx0), max(cy0, sy0)
    ix1, iy1 = min(cx1, sx1), min(cy1, sy1)
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    return ((ix1 - ix0) * (iy1 - iy0)) / area_s


def compute_natural_subject_crop(
    orig_w: int,
    orig_h: int,
    subject_norm: Tuple[float, float, float, float],
    user_oy_pct: float = 58.0,
) -> Tuple[str, Tuple[float, float, float, float], float]:
    """Tinh vung crop 1.0x tu nhien dat san pham & thao tac chinh nam gon trong vung nhin ro phia tren khung do."""
    cw, ch = _base_crop_dims(orig_w, orig_h)
    nw, nh = cw / float(orig_w), ch / float(orig_h)

    sx0, sy0, sx1, sy1 = subject_norm
    scx = (sx0 + sx1) * 0.5
    scy = (sy0 + sy1) * 0.5

    if abs(float(user_oy_pct) - 58.0) > 1.5:
        nx0 = max(0.0, min(1.0 - nw, scx - nw * 0.5))
        ny0 = (1.0 - nh) * (max(0.0, min(100.0, float(user_oy_pct))) / 100.0)
    else:
        nx0 = max(0.0, min(1.0 - nw, scx - nw * 0.5))
        ny0 = max(0.0, min(1.0 - nh, scy - nh * 0.46))

    cx = _even_int(nx0 * orig_w, 0, orig_w - cw)
    cy = _even_int(ny0 * orig_h, 0, orig_h - ch)
    actual_norm = (cx / float(orig_w), cy / float(orig_h), (cx + cw) / float(orig_w), (cy + ch) / float(orig_h))
    eff_oy = round((cy / float(max(1, orig_h - ch))) * 100.0, 1) if orig_h > ch else 50.0
    return f"{cw}:{ch}:{cx}:{cy}", actual_norm, eff_oy


def compute_default_display_crop(orig_w: int, orig_h: int, user_oy_pct: float = 58.0) -> Tuple[str, Tuple[float, float, float, float]]:
    """Tinh vung video hien thi mac dinh hien tai (chua dich chuyen ne chu) de xac dinh chinh xac Nhom A vs Nhom B."""
    cw, ch = _base_crop_dims(orig_w, orig_h)
    cx = _even_int((orig_w - cw) * 0.5, 0, orig_w - cw)
    slack_y = max(0, orig_h - ch)
    cy = _even_int(slack_y * (max(0.0, min(100.0, float(user_oy_pct))) / 100.0), 0, slack_y)
    rect = (cx / float(orig_w), cy / float(orig_h), (cx + cw) / float(orig_w), (cy + ch) / float(orig_h))
    return f"{cw}:{ch}:{cx}:{cy}", rect


def _rect_inside_bounds(rect: Tuple[float, float, float, float], bounds: Tuple[float, float, float, float], tol: float = 0.006) -> bool:
    rx0, ry0, rx1, ry1 = rect
    bx0, by0, bx1, by1 = bounds
    return (rx0 >= bx0 - tol) and (ry0 >= by0 - tol) and (rx1 <= bx1 + tol) and (ry1 <= by1 + tol)


def classify_and_solve_clean_crop(
    orig_w: int,
    orig_h: int,
    overlay_boxes: List[Tuple[float, float, float, float]],
    subject_norm: Tuple[float, float, float, float],
    core_norm: Tuple[float, float, float, float],
    user_oy_pct: float = 58.0,
    active_bounds: Tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0),
) -> dict:
    """Phan loai canh Nhom A / Nhom B / Nhom C va giai bai toan dich chuyen crop truoc -> zoom nhe <= 1.2x sau."""
    cur_disp_str, cur_disp_rect = compute_default_display_crop(orig_w, orig_h, user_oy_pct)
    nat_crop_str, nat_rect, nat_oy = compute_natural_subject_crop(orig_w, orig_h, subject_norm, user_oy_pct)
    safety_margin = 0.012

    hit_cur_disp = any(_rect_intersects(cur_disp_rect, ob, margin=safety_margin) for ob in overlay_boxes)
    hit_nat_disp = any(_rect_intersects(nat_rect, ob, margin=safety_margin) for ob in overlay_boxes)
    nat_in_bounds = _rect_inside_bounds(nat_rect, active_bounds)
    cur_in_bounds = _rect_inside_bounds(cur_disp_rect, active_bounds)

    if not overlay_boxes and nat_in_bounds:
        return {
            "group": "A",
            "pure_clean": True,
            "usable": True,
            "crop": nat_crop_str,
            "crop_norm": nat_rect,
            "zoom": 1.0,
            "oy_pct": nat_oy,
            "subject_kept_ratio": round(_rect_containment_ratio(nat_rect, subject_norm), 3),
            "note": "Nhóm A — Cảnh gốc sạch 100% không chữ chèn",
        }

    if overlay_boxes and not hit_cur_disp:
        if not hit_nat_disp and nat_in_bounds:
            return {
                "group": "A",
                "pure_clean": False,
                "usable": True,
                "crop": nat_crop_str,
                "crop_norm": nat_rect,
                "zoom": 1.0,
                "oy_pct": nat_oy,
                "subject_kept_ratio": round(_rect_containment_ratio(nat_rect, subject_norm), 3),
                "note": "Nhóm A — Cảnh sạch hoàn toàn trong vùng hiển thị hiện tại",
            }
        # Toan bo cua so 1080x1230 van la vung video hop le; 10% cuoi chi la
        # lop chuyen tiep mo, khong phai vung bi cat bo.
        clear_cur = cur_disp_rect
        # Core la san pham + thao tac chinh, con subject gom ca bong/ban tay va
        # nhieu chi tiet nen co the tran ra vung mo.  Ep subject 78% lam cac
        # overlay sat day bi loai oan du core van duoc giu tron ven.
        if cur_in_bounds and _rect_containment_ratio(clear_cur, core_norm) >= 0.95 and _rect_containment_ratio(clear_cur, subject_norm) >= 0.50:
            return {
                "group": "A",
                "pure_clean": False,
                "usable": True,
                "crop": cur_disp_str,
                "crop_norm": cur_disp_rect,
                "zoom": 1.0,
                "oy_pct": round(float(user_oy_pct), 1),
                "subject_kept_ratio": round(_rect_containment_ratio(clear_cur, subject_norm), 3),
                "note": "Nhóm A — Cảnh sạch hoàn toàn trong vùng hiển thị hiện tại",
            }

    cw_base, ch_base = _base_crop_dims(orig_w, orig_h)
    sx0, sy0, sx1, sy1 = subject_norm
    scx, scy = (sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5
    ab_x0, ab_y0, ab_x1, ab_y1 = active_bounds

    for zoom in (1.00, 1.05, 1.10, 1.15, 1.20, 1.25, HARD_MAX_ZOOM):
        if zoom > HARD_MAX_ZOOM + 1e-6:
            break
        cw = _even_int(cw_base / zoom, 64, orig_w)
        ch = _even_int(cw / TARGET_RATIO, 64, orig_h)
        if ch > orig_h:
            ch = _even_int(orig_h / zoom, 64, orig_h)
            cw = _even_int(ch * TARGET_RATIO, 64, orig_w)

        nw = cw / float(orig_w)
        nh = ch / float(orig_h)
        if nw > (ab_x1 - ab_x0) + 0.012 or nh > (ab_y1 - ab_y0) + 0.012:
            continue

        min_nx0 = max(0.0, ab_x0)
        max_nx0 = max(min_nx0, min(1.0 - nw, ab_x1 - nw))
        min_ny0 = max(0.0, ab_y0)
        max_ny0 = max(min_ny0, min(1.0 - nh, ab_y1 - nh))

        cand_xs = {min_nx0, max_nx0, max(min_nx0, min(max_nx0, scx - nw * 0.5))}
        cand_ys = {min_ny0, max_ny0, max(min_ny0, min(max_ny0, scy - nh * 0.46))}
        for step_f in np.linspace(0.0, 1.0, 9):
            cand_xs.add(round(min_nx0 + (max_nx0 - min_nx0) * float(step_f), 4))
            cand_ys.add(round(min_ny0 + (max_ny0 - min_ny0) * float(step_f), 4))

        for (ox0, oy0, ox1, oy1) in overlay_boxes:
            if oy0 - safety_margin - nh >= min_ny0 - 1e-4:
                cand_ys.add(max(min_ny0, min(max_ny0, oy0 - safety_margin - nh - 0.004)))
            if oy1 + safety_margin <= max_ny0 + 1e-4:
                cand_ys.add(max(min_ny0, min(max_ny0, oy1 + safety_margin + 0.004)))
            if ox0 - safety_margin - nw >= min_nx0 - 1e-4:
                cand_xs.add(max(min_nx0, min(max_nx0, ox0 - safety_margin - nw - 0.004)))
            if ox1 + safety_margin <= max_nx0 + 1e-4:
                cand_xs.add(max(min_nx0, min(max_nx0, ox1 + safety_margin + 0.004)))

        best_sol = None
        best_sol_score = -1e9

        for cand_nx in sorted(cand_xs):
            cx = _even_int(cand_nx * orig_w, 0, orig_w - cw)
            rx0, rx1 = cx / float(orig_w), (cx + cw) / float(orig_w)
            for cand_ny in sorted(cand_ys):
                cy = _even_int(cand_ny * orig_h, 0, orig_h - ch)
                ry0, ry1 = cy / float(orig_h), (cy + ch) / float(orig_h)
                rect = (rx0, ry0, rx1, ry1)

                if not _rect_inside_bounds(rect, active_bounds):
                    continue
                if any(_rect_intersects(rect, ob, margin=safety_margin) for ob in overlay_boxes):
                    continue

                # Giu gan tron vung san pham/thao tac chinh. Subject rong hon
                # (gom ca tay, bong va nen lien quan) chi can >= 50%; nguong
                # 78% cu khien chu sat canh duoi khong the day ra du crop 1.0x.
                clear_rect = rect
                core_kept = _rect_containment_ratio(clear_rect, core_norm)
                if core_kept < 0.95:
                    continue
                subj_kept = _rect_containment_ratio(clear_rect, subject_norm)
                if subj_kept < 0.50:
                    continue

                center_dist = abs(((rx0 + rx1) * 0.5) - scx) + abs((ry0 + (ry1 - ry0) * 0.46) - scy)
                sol_score = subj_kept * 3.0 + core_kept * 2.0 - center_dist * 1.4
                if sol_score > best_sol_score:
                    best_sol_score = sol_score
                    eff_oy = round((cy / float(max(1, orig_h - ch))) * 100.0, 1) if orig_h > ch else 50.0
                    is_clean_group_a = (not overlay_boxes) and (zoom <= 1.001)
                    mode_desc = "dịch khung 1.0x" if zoom <= 1.001 else f"dịch khung + zoom nhẹ {zoom:.2f}x"
                    best_sol = {
                        "group": "A" if is_clean_group_a else "B",
                        "pure_clean": len(overlay_boxes) == 0,
                        "usable": True,
                        "crop": f"{cw}:{ch}:{cx}:{cy}",
                        "crop_norm": rect,
                        "zoom": round(zoom, 2),
                        "oy_pct": eff_oy,
                        "subject_kept_ratio": round(subj_kept, 3),
                        "note": (
                            "Nhóm A — Đã căn sạch viền khung 1.0x"
                            if is_clean_group_a
                            else f"Nhóm B — Đã đẩy sạch chữ ra ngoài ({mode_desc}, giữ {int(subj_kept*100)}% vùng sản phẩm)"
                        ),
                    }

        if best_sol is not None:
            return best_sol

    return {
        "group": "C",
        "pure_clean": False,
        "usable": False,
        "crop": nat_crop_str,
        "crop_norm": nat_rect,
        "zoom": 1.0,
        "oy_pct": nat_oy,
        "subject_kept_ratio": 0.0,
        "note": "Nhóm C — Loại bỏ do chữ chèn đè lên sản phẩm/thao tác chính, không thể tách sạch trong ngưỡng zoom ≤ 1.2x",
    }


def detect_residual_overlay_in_rendered_window(bgr_window: np.ndarray) -> List[str]:
    """Hau kiem tren vung video da render (phan phia tren khung do):
    Phat hien xem con sot chu chen ky thuat so / phu de / watermark tu video nguon hay khong,
    nhung KHONG bao loi nham chu in tu nhien tren bao bi san pham o giua khung."""
    boxes = run_ocr_on_bgr(bgr_window)
    if not boxes:
        return []
    subj_info = estimate_subject_and_talking_head([bgr_window])
    ov_boxes, ov_texts, _ = classify_segment_text_boxes(
        [(bgr_window, boxes)],
        prelim_subject_norm=subj_info["subject_norm"],
        scene_motion=2.5,
    )
    return ov_texts if ov_boxes else []
