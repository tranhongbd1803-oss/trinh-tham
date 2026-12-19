"""Phan loai clip mau bang may tinh (mien phi, khong goi AI ngoai): nhan, diem chat luong, phat hien trung.
Dung: python phan_loai.py clip.mp4  -> in JSON"""
import json, sys
import cv2
import numpy as np
import ocr_scene_engine as ose


def _frames(path, step_sec=1.5, max_n=24):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    dur = n / fps if fps else 0
    out = []
    t = 0.3
    while t < max(dur - 0.1, 0.4) and len(out) < max_n:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, fr = cap.read()
        if ok:
            out.append(fr)
        t += step_sec
    cap.release()
    return dur, w, h, out


def analyze_clip(path):
    dur, W, H, frames = _frames(path)
    if not frames:
        raise ValueError("khong doc duoc clip")
    casc = ose.get_face_cascade()
    face_hits, face_area, text_hits, sharp, bright, sigs = 0, [], 0, [], [], []
    for fr in frames:
        small = cv2.resize(fr, (320, int(320 * fr.shape[0] / fr.shape[1])))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        sharp.append(cv2.Laplacian(gray, cv2.CV_64F).var())
        bright.append(float(gray.mean()))
        if casc is not None:
            fs = casc.detectMultiScale(gray, 1.15, 5, minSize=(28, 28))
            if len(fs):
                face_hits += 1
                face_area.append(max(w * h for (_, _, w, h) in fs) / (gray.shape[0] * gray.shape[1]))
        try:
            ocr_in = cv2.resize(fr, (480, int(480 * fr.shape[0] / fr.shape[1])))
            boxes = ose.run_ocr_on_bgr(ocr_in)
            cover = sum((b["norm_bbox"][2] - b["norm_bbox"][0]) * (b["norm_bbox"][3] - b["norm_bbox"][1]) for b in boxes)
            if len(boxes) >= 2 or cover > 0.03:
                text_hits += 1
        except Exception:
            pass
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [8, 4], [0, 180, 0, 256]).flatten()
        sigs.append(hist / (hist.sum() + 1e-9))
    n = len(frames)
    face_frac, text_frac = face_hits / n, text_hits / n
    med_sharp, mean_bright = float(np.median(sharp)), float(np.mean(bright))
    tags = []
    if face_frac >= 0.4: tags.append("nguoi-ke")
    elif face_frac < 0.15: tags.append("can-canh")
    else: tags.append("hon-hop")
    if text_frac > 0.5: tags.append("nhieu-chu")
    if med_sharp < 60: tags.append("mo")
    if mean_bright < 60: tags.append("toi")
    if dur < 4: tags.append("ngan")
    if min(W, H) < 540: tags.append("do-phan-giai-thap")
    q = 100.0
    q -= 45 * text_frac
    q -= max(0, min(30, (150 - med_sharp) / 5))
    q -= 15 if mean_bright < 60 or mean_bright > 220 else 0
    q -= 10 if min(W, H) < 540 else 0
    q -= 10 if dur < 4 else 0
    sig = np.mean(sigs, axis=0)
    return {"dur": round(dur, 1), "w": W, "h": H, "tags": tags, "chat_luong": int(max(0, q)),
            "mat_nguoi": round(face_frac, 2), "chu": round(text_frac, 2), "net": int(med_sharp),
            "sig": [round(float(x), 4) for x in sig]}


if __name__ == "__main__":
    if sys.argv[1] == "--json":
        print(json.dumps(analyze_clip(sys.argv[2]), ensure_ascii=False))
    else:
        for p in sys.argv[1:]:
            r = analyze_clip(p); r.pop("sig")
            print(p, json.dumps(r, ensure_ascii=False))
