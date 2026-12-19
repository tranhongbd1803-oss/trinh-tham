#!/usr/bin/env python3
"""Máy dựng Tiệm Vui Vẻ: hỏi Kho xem có sản phẩm "chờ dựng" không -> tải clip -> dựng bằng Studio -> đẩy video về Kho.
Chạy: TVV_URL=https://...workers.dev TVV_PASSWORD=... python agent.py   (hoặc đặt trong file .env cạnh agent.py)
Chỉ dùng thư viện chuẩn của Python. Studio (studio-app/tiem-vui-ve-studio/app.py) được tự bật nếu chưa chạy."""
import json, os, subprocess, sys, time, uuid, urllib.request, urllib.error, urllib.parse, tempfile, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
env_file = HERE / ".env"
if env_file.exists():
    for ln in env_file.read_text(encoding="utf-8").splitlines():
        if "=" in ln and not ln.strip().startswith("#"):
            k, v = ln.split("=", 1); os.environ.setdefault(k.strip(), v.strip())

URL = os.environ.get("TVV_URL", "").rstrip("/")
PW = os.environ.get("TVV_PASSWORD", "")
STUDIO_PORT = int(os.environ.get("TVV_STUDIO_PORT", "8686"))
STUDIO = f"http://127.0.0.1:{STUDIO_PORT}"
STUDIO_APP = Path(os.environ.get("TVV_STUDIO_APP", HERE.parent.parent / "studio-app" / "tiem-vui-ve-studio" / "app.py"))
POLL = int(os.environ.get("TVV_POLL_SEC", "20"))
RENDER_TIMEOUT = int(os.environ.get("TVV_RENDER_TIMEOUT", "1500"))
_proxy_off = urllib.request.build_opener(urllib.request.ProxyHandler({})) if os.environ.get("TVV_NO_PROXY_LOCAL") else None


def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)


def kho(path, method="GET", data=None, headers=None, timeout=120):
    h = {"Authorization": "Bearer " + PW}; h.update(headers or {})
    if isinstance(data, (dict, list)):
        data = json.dumps(data).encode(); h["content-type"] = "application/json"
    req = urllib.request.Request(URL + path, data=data, method=method, headers=h)
    return urllib.request.urlopen(req, timeout=timeout)


def studio_json(path, payload=None, timeout=60):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(STUDIO + path, data=data, headers={"content-type": "application/json"} if data else {})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # luôn gọi thẳng máy mình
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read())


def studio_up():
    try: studio_json("/api/health", timeout=5); return True
    except Exception: return False


_proc = None
def ensure_studio():
    global _proc
    if studio_up(): return
    log("Bật Studio…")
    env = dict(os.environ, RN_PORT=str(STUDIO_PORT), PYTHONUNBUFFERED="1")
    _proc = subprocess.Popen([sys.executable, str(STUDIO_APP), "--no-browser"], env=env, stdout=open(HERE / "studio.log", "ab"), stderr=subprocess.STDOUT)
    for _ in range(60):
        time.sleep(1)
        if studio_up(): return
    raise RuntimeError("Studio không bật được, xem studio.log")


def multipart_upload(session_id, files):
    b = "----tvv" + uuid.uuid4().hex
    parts = []
    for k, v in (("session_id", session_id), ("kind", "clips")):
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for f in files:
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="files"; filename="{f.name}"\r\nContent-Type: video/mp4\r\n\r\n'.encode())
        parts.append(f.read_bytes()); parts.append(b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(STUDIO + "/api/upload", data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=600) as r:
        return json.loads(r.read())


def lam_viec(job):
    pid, name = job["id"], job["name"]
    tmp = Path(tempfile.mkdtemp(prefix="tvv_job_"))
    try:
        files = []
        for i, c in enumerate(job["clips"], 1):
            fp = tmp / f"clip{i:02d}.mp4"
            with kho(f"/api/videos/{c['video_id']}", timeout=300) as r, open(fp, "wb") as o:
                shutil.copyfileobj(r, o)
            files.append(fp)
        log(f"[{name}] đã tải {len(files)} clip")
        ensure_studio()
        sid = "job" + pid[:8]
        up = multipart_upload(sid, files)
        clips = [{"path": it["path"], "name": it["name"], "enabled": True} for it in up["items"]]
        if not clips: raise RuntimeError("Studio không nhận clip nào")
        r = studio_json("/api/render", {
            "session_id": sid, "clips": clips, "product_name": name,
            "voice_mode": os.environ.get("TVV_VOICE", "truc-ly"), "voice_clarity": "balanced",
            "pace": os.environ.get("TVV_PACE", "cham"), "use_bgm": False, "upper": True,
        })
        if not r.get("ok"): raise RuntimeError(r.get("error") or "Studio từ chối dựng")
        jid = r["job_id"]; t0 = time.time(); last = ""
        while True:
            j = studio_json(f"/api/job/{jid}")
            if j.get("step") != last: last = j.get("step"); log(f"[{name}] {j.get('progress')}% {last}")
            if j["status"] == "done": break
            if j["status"] in ("error", "not_found", "cancelled"): raise RuntimeError(j.get("step") or j["status"])
            if time.time() - t0 > RENDER_TIMEOUT: raise RuntimeError("Dựng quá lâu, đã bỏ")
            time.sleep(4)
        dur = float(j.get("duration") or 0)
        if dur < float(os.environ.get("TVV_MIN_DURATION", "12")):
            raise RuntimeError(f"Chỉ dựng được {dur:.1f}s vì clip nguồn dính chữ/logo ở vùng cắt (app bỏ hết cảnh có chữ). Thêm clip sạch hơn rồi gửi dựng lại.")
        out = Path(j["local_path"])
        if not out.is_file(): raise RuntimeError("Không thấy file kết quả")
        with open(out, "rb") as f:
            kho(f"/api/products/{pid}/ket-qua", "POST", f.read(), {"x-caption": urllib.parse.quote(j.get("caption") or "")}, timeout=600).read()
        log(f"[{name}] XONG ({j.get('duration')}s)")
    except Exception as e:
        log(f"[{name}] LỖI: {e}")
        try: kho(f"/api/products/{pid}/loi", "POST", {"loi": str(e)}).read()
        except Exception as e2: log("không báo lỗi được:", e2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def co_video(path):
    try:
        o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=30).stdout
        return "video" in o
    except Exception:
        return False


def tai_link(url, out_dir):
    """Tải 1 link TikTok về mp4 (có hình). Thử yt-dlp trước, rồi tikwm. Trả về đường dẫn file hoặc ném lỗi."""
    out = Path(out_dir) / "tai.mp4"
    try:
        subprocess.run([sys.executable, "-m", "yt_dlp", "-f", "bv*+ba/b", "--merge-output-format", "mp4", "--no-playlist",
                        "-o", str(out), url], capture_output=True, timeout=180)
        if out.exists() and co_video(out):
            return out
    except Exception as e:
        log("yt-dlp lỗi:", e)
    out.unlink(missing_ok=True)
    api = "https://www.tikwm.com/api/?url=" + urllib.parse.quote(url, safe="")
    d = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
    play = (d.get("data") or {}).get("play")
    if not play:
        raise RuntimeError("không lấy được link tải (yt-dlp và tikwm đều thất bại)")
    if play.startswith("/"): play = "https://www.tikwm.com" + play
    with urllib.request.urlopen(urllib.request.Request(play, headers={"User-Agent": "Mozilla/5.0"}), timeout=180) as r, open(out, "wb") as o:
        shutil.copyfileobj(r, o)
    if not co_video(out):
        raise RuntimeError("file tải về không có hình")
    return out


def xu_ly_link():
    l = json.loads(kho("/api/links/next").read()).get("link")
    if not l: return False
    tmp = Path(tempfile.mkdtemp(prefix="tvv_link_"))
    try:
        f = tai_link(l["url"], tmp)
        r = json.loads(kho("/api/videos", "POST", f.read_bytes(), {"x-title": urllib.parse.quote(l["url"].rsplit("/", 2)[-2][:40] if "/video/" in l["url"] else "tiktok"), "x-source-url": l["url"]}, timeout=600).read())
        kho(f"/api/links/{l['id']}", "PATCH", {"status": "xong", "video_id": r.get("id")}).read()
        log("đã lưu vào Kho:", l["url"])
    except Exception as e:
        log("link lỗi:", l["url"], e)
        kho(f"/api/links/{l['id']}", "PATCH", {"status": "loi", "error": str(e)}).read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return True


def phan_tich_mot():
    v = json.loads(kho("/api/analyze/next").read()).get("video")
    if not v: return False
    tmp = Path(tempfile.mkdtemp(prefix="tvv_an_"))
    try:
        fp = tmp / "c.mp4"
        with kho(f"/api/videos/{v['id']}", timeout=300) as r, open(fp, "wb") as o:
            shutil.copyfileobj(r, o)
        p = subprocess.run([sys.executable, str(STUDIO_APP.parent / "phan_loai.py"), "--json", str(fp)], capture_output=True, text=True, timeout=600, cwd=str(STUDIO_APP.parent))
        info = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
        json.loads(info)
        kho(f"/api/videos/{v['id']}/info", "POST", info.encode()).read()
        log("đã phân loại", v["id"])
    except Exception as e:
        log("phân loại lỗi:", e)
        kho(f"/api/videos/{v['id']}/info", "POST", json.dumps({"dur": 0, "tags": ["loi-doc-file"], "chat_luong": 0, "sig": []}).encode()).read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return True


def main():
    if not URL or not PW: sys.exit("Thiếu TVV_URL hoặc TVV_PASSWORD")
    log("Máy dựng đang chờ việc tại", URL)
    while True:
        try:
            job = json.loads(kho("/api/render/next").read()).get("job")
            if job: lam_viec(job); continue
            if xu_ly_link(): continue
            if phan_tich_mot(): continue
        except urllib.error.HTTPError as e:
            log("Kho trả lỗi", e.code)
        except Exception as e:
            log("Chưa nối được Kho:", e)
        time.sleep(POLL)


if __name__ == "__main__":
    main()
