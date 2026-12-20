"""Khao sat clip nguon: thong so, diem chuyen canh va bang anh 1 khung/giay (chay muot tren Windows).
Dung: python khao_sat.py <thu_muc_nguon> <thu_muc_ra>
"""
import glob
import json
import math
import os
import re
import subprocess
import sys


def get_fontfile() -> str:
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        os.path.join(os.path.dirname(__file__), "..", "assets", "fonts", "LiberationSerif-BoldItalic.ttf"),
    ]
    for p in candidates:
        p = os.path.abspath(p)
        if os.path.exists(p):
            return p.replace("\\", "/").replace(":", r"\:")
    return ""


def natural_key(path: str):
    name = os.path.basename(path)
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def probe_video(path: str):
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(p.stdout)
    dur = float(data["format"]["duration"])
    w = h = 0
    has_audio = False
    for s in data["streams"]:
        if s.get("codec_type") == "video" and w == 0:
            w, h = int(s["width"]), int(s["height"])
        elif s.get("codec_type") == "audio":
            has_audio = True
    return dur, w, h, has_audio


def main() -> None:
    if len(sys.argv) < 3:
        print("Dung: python khao_sat.py <thu_muc_nguon> <thu_muc_ra>")
        sys.exit(1)
    src_dir, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    clips = sorted(glob.glob(os.path.join(src_dir, "clip*.mp4")), key=natural_key)
    if not clips:
        print(f"Khong tim thay clip*.mp4 trong {src_dir}")
        sys.exit(1)

    font = get_fontfile()
    font_opt = f"fontfile='{font}':" if font else ""

    for f in clips:
        name = os.path.splitext(os.path.basename(f))[0]
        dur, w, h, has_audio = probe_video(f)
        sc = subprocess.run(
            ["ffmpeg", "-nostdin", "-i", f, "-vf", "select='gt(scene,0.12)',showinfo", "-an", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        cuts = [round(float(x), 2) for x in re.findall(r"pts_time:([0-9.]+)", sc.stderr)]
        audio_tag = "co-tieng" if has_audio else "khong-tieng"
        print(f"{name:8s} {dur:5.2f}s  {w}x{h}  [{audio_tag}]  diem-cat: {' '.join(f'{c:.2f}' for c in cuts)}")

        rows = max(1, math.ceil(dur / 14))
        vf = (
            f"fps=1,scale=-2:300,"
            f"drawtext={font_opt}text='%{{eif\\:t\\:d}}':fontsize=34:fontcolor=yellow:borderw=3:x=4:y=4,"
            f"tile=14x{rows}"
        )
        out_jpg = os.path.join(out_dir, f"{name}.jpg")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f, "-vf", vf, "-frames:v", "1", out_jpg], check=True)

    print(f"Da xuat bang anh (so vang = giay) vao: {out_dir}")


if __name__ == "__main__":
    main()
