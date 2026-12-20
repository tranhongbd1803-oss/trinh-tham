"""Trich khung hinh co luoi 10% de chon do lech doc (OY) cho tung canh (chay muot tren Windows).
Dung: python khung_luoi.py <thu_muc_nguon> <out.jpg> "clip giay" "clip giay" ...
Vi du: python khung_luoi.py nguon luoi.jpg "3 6.2" "3 8.7" "5 0.3"
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile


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


def main() -> None:
    if len(sys.argv) < 4:
        print('Dung: python khung_luoi.py <thu_muc_nguon> <out.jpg> "clip giay" ...')
        sys.exit(1)

    src_dir, out_jpg = sys.argv[1], sys.argv[2]
    specs = sys.argv[3:]
    font = get_fontfile()
    font_opt = f"fontfile='{font}':" if font else ""
    tmp = tempfile.mkdtemp(prefix="luoi_")

    try:
        for idx, spec in enumerate(specs, start=1):
            parts = spec.split()
            if len(parts) != 2:
                raise ValueError(f"Sai cu phap '{spec}' (can dang 'clip giay', vd '3 6.2')")
            clip_num, ts = parts
            clip_path = os.path.join(src_dir, f"clip{clip_num}.mp4")
            label = f"c{clip_num} {ts}"
            vf = (
                f"scale=180:320,drawgrid=w=18:h=32:t=1:c=cyan@0.5,"
                f"drawtext={font_opt}text='{label}':fontsize=20:fontcolor=yellow:borderw=2:x=3:y=3"
            )
            frame_out = os.path.join(tmp, f"f_{idx:03d}.png")
            subprocess.run(
                ["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", ts, "-i", clip_path, "-frames:v", "1", "-vf", vf, frame_out],
                check=True,
            )

        n = len(specs)
        cols = min(n, 13)
        rows = math.ceil(n / cols)
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-framerate", "1", "-i", os.path.join(tmp, "f_%03d.png"),
                "-vf", f"tile={cols}x{rows}", "-frames:v", "1", out_jpg,
            ],
            check=True,
        )
        print(f"Da tao {out_jpg} ({n} khung).")
        print("Moi o luoi = 10% chieu cao khung goc. Cua so cat cao 64% khung goc (656/1024); vung ro la 56% phia tren cua so.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
