"""Dựng lớp nền bằng cảnh quay thật (Mixkit, miễn phí), chỉnh màu kiểu điện ảnh,
cắt theo mốc giọng đọc, rồi tách thành từng khung hình cho trang dựng.

  python build_bg.py <thư mục tập> <thư mục chứa clip>     # clip đặt tên <mã Mixkit>.mp4
Danh sách cảnh nền nằm trong tap.json, mục "shots":
  [mã cảnh, mốc đầu, mốc cuối, clip, giây bắt đầu, [độ sáng, độ bão hòa, độ mờ, {"bw":1,"red":1,"slow":2}]]
  clip có thể là "MAP:vn" (bản đồ vệ tinh) hoặc ["a","b"] (chia đôi màn hình).
"""
import json, os, subprocess, sys
TAP, CL = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
TL = json.load(open(TAP + "/build/timeline.json"))
FPS = 30
MAPIMG = HERE + "/node_modules/three-globe/example/img/earth-blue-marble.jpg"
WARM = "colorbalance=rs=.05:bs=-.06:rm=.03:bm=-.03:rh=.03:bh=-.04"
def grade(b=-0.10, sat=0.8, blur=0, bw=False, red=False, slow=1.5):
    f = [f"setpts={slow}*PTS", "fps=30", "scale=1920:1080:force_original_aspect_ratio=increase", "crop=1920:1080"]
    if blur: f.append(f"gblur=sigma={blur}")
    if bw: f += ["hue=s=0", "colorbalance=rs=.07:bs=-.08:rm=.05:bm=-.05", "eq=contrast=1.1:gamma=1.2:brightness=%s" % (b + 0.06)]
    else: f += [f"eq=contrast=1.06:saturation={sat}:brightness={b + 0.07}:gamma=1.2", WARM]
    if red: f.append("colorbalance=rs=.25:gs=-.1:bs=-.15:rm=.2:gm=-.08:bm=-.1")
    f.append("vignette=PI/7")
    return ",".join(f)
def G(g):
    g = list(g or [-0.04, .9, 0]); o = g[3] if len(g) > 3 else {}
    return grade(g[0], g[1], g[2], bw=bool(o.get("bw")), red=bool(o.get("red")), slow=o.get("slow", 1.5))
SHOTS = [(s[0], s[1], s[2], tuple(s[3]) if isinstance(s[3], list) else s[3], s[4], None if (isinstance(s[3], list) or str(s[3]).startswith("MAP")) else G(s[5] if len(s) > 5 else None)) for s in json.load(open(TAP + "/tap.json", encoding="utf8"))["shots"]]
def run(a): subprocess.run(["ffmpeg", "-v", "error", "-y"] + a, check=True)
os.makedirs(TAP + "/build/shots", exist_ok=True); os.makedirs(TAP + "/build/bg", exist_ok=True); os.makedirs(HERE + "/build", exist_ok=True)
# ảnh nền bản đồ: cắt từ ảnh vệ tinh theo maps.json, khớp phép chiếu trong gen_map.mjs
MAPS = json.load(open(HERE + "/maps.json"))
for k, m in MAPS.items():
    if os.path.exists(HERE + f"/build/mapbg_{k}.jpg"): continue
    h = m["latSpan"] / 180 * 2048; w = h * 16 / 9
    x = (m["lon0"] + 180) / 360 * 4096; y = (90 - m["latTop"]) / 180 * 2048
    run(["-i", MAPIMG, "-vf", f"crop={w:.0f}:{h:.0f}:{x:.0f}:{y:.0f},scale=1920:1080:flags=lanczos,gblur=sigma=2,unsharp=7:7:0.8,eq=brightness=0.08:contrast=1.15:saturation=1.05:gamma=1.25,vignette=PI/7", "-frames:v", "1", "-q:v", "2", HERE + f"/build/mapbg_{k}.jpg"])
sc = {s["id"]: s for s in TL["scenes"]}
frame, lst = 0, []
for i, (sid, m0, m1, clip, ss, flt) in enumerate(SHOTS):
    s = sc[sid]
    t0 = s["start"] + (s["marks"][m0] if m0 else 0)
    t1 = s["start"] + s["marks"][m1] if m1 else s["end"]
    f0, f1 = round(t0 * FPS), round(t1 * FPS)
    n = f1 - f0
    if i == len(SHOTS) - 1: n += 2
    out = TAP + f"/build/shots/{i:03d}.mp4"
    enc = ["-frames:v", str(n), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-r", "30", out]
    if isinstance(clip, str) and clip.startswith("MAP"):
        run(["-loop", "1", "-i", HERE + "/build/mapbg_%s.jpg" % (clip.split(":")[1] if ":" in clip else "vn"), "-vf", "fps=30"] + enc)
    elif isinstance(clip, tuple):
        half = "setpts=2*PTS,fps=30,scale=960:1080:force_original_aspect_ratio=increase,crop=960:1080"
        fc = (f"[0:v]{half},eq=contrast=1.06:saturation=.95:brightness=.05:gamma=1.2,{WARM}[l];"
              f"[1:v]{half},eq=contrast=1.06:saturation=.9:brightness=.05:gamma=1.2,colorbalance=rs=.08:bs=-.1[r];[l][r]hstack,gblur=sigma=1.5,vignette=PI/7[v]")
        run(["-stream_loop", "-1", "-i", f"{CL}/{clip[0]}.mp4", "-stream_loop", "-1", "-ss", "1", "-i", f"{CL}/{clip[1]}.mp4", "-filter_complex", fc, "-map", "[v]"] + enc)
    else:
        run(["-stream_loop", "-1", "-ss", str(ss), "-i", f"{CL}/{clip}.mp4", "-vf", flt] + enc)
    lst.append(f"file '{i:03d}.mp4'")
    frame += n
open(TAP + "/build/shots/list.txt", "w").write("\n".join(lst))
run(["-f", "concat", "-safe", "0", "-i", TAP + "/build/shots/list.txt", "-q:v", "3", "-start_number", "0", TAP + "/build/bg/f%06d.jpg"])
print("frames", frame, "need", round(TL["duration"] * FPS))
