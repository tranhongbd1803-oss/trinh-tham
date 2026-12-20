"""Soat ban xuat cuoi: moi canh 3 khung (dau, giua, cuoi) + can canh vung the chu + thong so video & LUFS.
Dung: python soat.py <video.mp4> <canh.txt> <out_canh.jpg> <out_the.png>
"""
import json
import math
import re
import subprocess
import sys


def read_durations(canh_path: str):
    durs = []
    with open(canh_path, "r", encoding="utf-8-sig") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            durs.append(float(s.split()[2]))
    return durs


def main() -> None:
    if len(sys.argv) < 5:
        print("Dung: python soat.py <video.mp4> <canh.txt> <out_canh.jpg> <out_the.png>")
        sys.exit(1)

    video, canh, out_canh, out_the = sys.argv[1:5]
    durs = read_durations(canh)

    t = 0.0
    sel_parts = []
    for d in durs:
        a = round(t * 30)
        b = max(a, round((t + d) * 30) - 1)
        mid = (a + b) // 2
        sel_parts.extend([f"eq(n,{a})", f"eq(n,{mid})", f"eq(n,{b})"])
        t += d

    sel = "+".join(sel_parts)
    rows = max(1, math.ceil((len(durs) * 3) / 12))

    # Hien day du 1080x1920 cho moi o de thay luon khung xanh + lop phu mo + the chu o TAT CA cac canh!
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", video,
            "-vf", f"select='{sel}',scale=216:-2,tile=12x{rows}",
            "-fps_mode", "passthrough", "-frames:v", "1", out_canh,
        ],
        check=True,
    )
    # Kiem tra vung lop phu mo + the chu o ca 3 thoi diem: DAU (frame 5), GIUA, va CUOI video!
    total_frames = max(10, round(t * 30))
    f_start = 5
    f_mid = total_frames // 2
    f_end = max(f_start, total_frames - 3)
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", video,
            "-vf", f"select='eq(n,{f_start})+eq(n,{f_mid})+eq(n,{f_end})',crop=1080:870:0:1050,scale=420:-2,tile=3x1",
            "-fps_mode", "passthrough", "-frames:v", "1", out_the,
        ],
        check=True,
    )

    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", video],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(p.stdout)
    dur = float(info["format"]["duration"])
    print(f"Thong so ban xuat ({dur:.2f}s):")
    has_audio = False
    for s in info["streams"]:
        if s["codec_type"] == "video":
            print(f"  Video: {s['codec_name']} {s['width']}x{s['height']} fps={s['r_frame_rate']} pix={s.get('pix_fmt')}")
        elif s["codec_type"] == "audio":
            has_audio = True
            print(f"  Audio: {s['codec_name']} {s.get('sample_rate')}Hz ch={s.get('channels')}")

    if has_audio:
        ld = subprocess.run(["ffmpeg", "-nostdin", "-i", video, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
        idx = ld.stderr.rfind("Summary:")
        if idx != -1:
            m = re.search(r"I:\s*([-\d.]+)\s*LUFS", ld.stderr[idx:])
            if m:
                print(f"  Am luong tong (Integrated): {m.group(1)} LUFS")
    else:
        print("  Audio: KHONG TIENG (Che do C)")

    print(f"Mo {out_canh}: moi canh 3 o lien nhau (dau, giua, cuoi).")
    print(f"Mo {out_the}: kiem tieu de khong de mo ta va mo ta khong tran khung.")


if __name__ == "__main__":
    main()
