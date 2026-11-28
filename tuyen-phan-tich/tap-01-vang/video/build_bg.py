"""Dựng lớp nền bằng cảnh quay thật (Mixkit, miễn phí), chỉnh màu kiểu điện ảnh,
cắt theo mốc giọng đọc, rồi tách thành từng khung hình cho trang dựng.

  python build_bg.py <thư mục chứa clip>     # clip đặt tên <mã Mixkit>.mp4
"""
import json, os, subprocess, sys
CL = sys.argv[1]
TL = json.load(open("build/timeline.json"))
FPS = 30
MAPIMG = "node_modules/three-globe/example/img/earth-blue-marble.jpg"
WARM = "colorbalance=rs=.05:bs=-.06:rm=.03:bm=-.03:rh=.03:bh=-.04"
def grade(b=-0.10, sat=0.8, blur=0, bw=False, red=False, slow=1.5):
    f = [f"setpts={slow}*PTS", "fps=30", "scale=1920:1080:force_original_aspect_ratio=increase", "crop=1920:1080"]
    if blur: f.append(f"gblur=sigma={blur}")
    if bw: f += ["hue=s=0", "colorbalance=rs=.07:bs=-.08:rm=.05:bm=-.05", "eq=contrast=1.1:gamma=1.2:brightness=%s" % (b + 0.06)]
    else: f += [f"eq=contrast=1.06:saturation={sat}:brightness={b + 0.07}:gamma=1.2", WARM]
    if red: f.append("colorbalance=rs=.25:gs=-.1:bs=-.15:rm=.2:gm=-.08:bm=-.1")
    f.append("vignette=PI/7")
    return ",".join(f)
G = grade
# (cảnh, mốc đầu, mốc cuối, clip, giây bắt đầu trong clip, bộ lọc)  — mốc None = đầu/cuối cảnh
SHOTS = [
 ("s1", None, None, "2862", 0, G(-0.12, .8, 8)),
 ("s2", None, None, "20201", 0, G(-0.04, .95, 3, slow=2.2)),
 ("s3", None, "b", "47016", 2, G(-0.12, .7, 1)),
 ("s3", "b", "c", "34611", 0, G(-0.06, .9, 0, slow=1.3)),
 ("s3", "c", None, "11287", 1, G(-0.10, .75, 0, slow=1.2)),
 ("s4", None, None, "2862", 4, G(-0.14, .85, 2)),
 ("s5", None, None, "49291", 0, G(-0.06, .9, 14, slow=2.5)),
 ("s6", None, None, "49291", 1, G(-0.04, 1.0, 2, slow=2.5)),
 ("c1", None, None, "34611", 1, G(-0.08, .9, 12)),
 ("s7", None, None, ("20201", "11287"), 0, None),
 ("s8", None, "b", "5218", 1, G(-0.06, .9, 0)),
 ("s8", "b", "c", "34611", 2, G(-0.06, .9, 0, slow=1.3)),
 ("s8", "c", None, "20201", 2, G(-0.04, .8, 9, slow=2.5)),
 ("s9", None, "a", "44916", 2, G(-0.04, .95, 0)),
 ("s9", "a", "c", "30714", 3, G(-0.06, .8, 0)),
 ("s9", "c", None, "26294", 1, G(0.0, 0, 1, bw=True)),
 ("c2", None, None, "26294", 5, G(-0.04, 0, 8, bw=True)),
 ("s10", None, None, "MAP", 0, None),
 ("s11", None, "d", "46980", 2, G(-0.04, .4, 3)),
 ("s11", "d", None, "46981", 2, G(-0.04, .3, 4)),
 ("s12", None, None, "46981", 6, G(0.0, .3, 9, red=True)),
 ("s13", None, "b", "3816", 1, G(-0.10, .8, 2)),
 ("s13", "b", "d", "46354", 6, G(-0.08, .8, 0)),
 ("s13", "d", None, "15198", 3, G(-0.10, .7, 3)),
 ("s14", None, "b", "46980", 8, G(0.02, 0, 5, bw=True)),
 ("s14", "b", None, "2862", 2, G(-0.02, 1.0, 0)),
 ("s15", None, "c", "26294", 7, G(0.0, 0, 1, bw=True)),
 ("s15", "c", "a", "11287", 3, G(-0.10, .7, 0, slow=1.2)),
 ("s15", "a", "d", "46980", 12, G(0.02, 0, 5, bw=True)),
 ("s15", "d", "b", "34611", 1, G(-0.02, .9, 0, slow=1.6)),
 ("s15", "b", None, "49291", 2, G(-0.04, 1.0, 3, slow=2.5)),
 ("end", None, None, "49291", 3, G(-0.08, .9, 12, slow=2.5)),
]
def run(a): subprocess.run(["ffmpeg", "-v", "error", "-y"] + a, check=True)
os.makedirs("build/shots", exist_ok=True); os.makedirs("build/bg", exist_ok=True)
# ảnh nền bản đồ: cắt vùng Đông Nam Á từ ảnh vệ tinh, khớp phép chiếu trong gen_map.mjs
run(["-i", MAPIMG, "-vf", "crop=425:239:3058:722,scale=1920:1080:flags=lanczos,gblur=sigma=2.5,unsharp=7:7:0.8,eq=brightness=0.08:contrast=1.15:saturation=1.05:gamma=1.25,vignette=PI/7", "-frames:v", "1", "-q:v", "2", "build/mapbg.jpg"])
sc = {s["id"]: s for s in TL["scenes"]}
frame, lst = 0, []
for i, (sid, m0, m1, clip, ss, flt) in enumerate(SHOTS):
    s = sc[sid]
    t0 = s["start"] + (s["marks"][m0] if m0 else 0)
    t1 = s["start"] + s["marks"][m1] if m1 else s["end"]
    f0, f1 = round(t0 * FPS), round(t1 * FPS)
    n = f1 - f0
    if i == len(SHOTS) - 1: n += 2
    out = f"build/shots/{i:02d}.mp4"
    enc = ["-frames:v", str(n), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "30", out]
    if clip == "MAP":
        run(["-loop", "1", "-i", "build/mapbg.jpg", "-vf", "fps=30"] + enc)
    elif isinstance(clip, tuple):
        half = "setpts=2*PTS,fps=30,scale=-2:1080,crop=960:1080"
        fc = (f"[0:v]{half},eq=contrast=1.06:saturation=.95:brightness=.05:gamma=1.2,{WARM}[l];"
              f"[1:v]{half},eq=contrast=1.06:saturation=.9:brightness=.05:gamma=1.2,colorbalance=rs=.08:bs=-.1[r];[l][r]hstack,gblur=sigma=1.5,vignette=PI/7[v]")
        run(["-stream_loop", "-1", "-i", f"{CL}/{clip[0]}.mp4", "-stream_loop", "-1", "-ss", "1", "-i", f"{CL}/{clip[1]}.mp4", "-filter_complex", fc, "-map", "[v]"] + enc)
    else:
        run(["-stream_loop", "-1", "-ss", str(ss), "-i", f"{CL}/{clip}.mp4", "-vf", flt] + enc)
    lst.append(f"file '{i:02d}.mp4'")
    frame += n
open("build/shots/list.txt", "w").write("\n".join(lst))
run(["-f", "concat", "-safe", "0", "-i", "build/shots/list.txt", "-q:v", "3", "-start_number", "0", "build/bg/f%06d.jpg"])
print("frames", frame, "need", round(TL["duration"] * FPS))
