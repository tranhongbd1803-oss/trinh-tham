"""Tai video TikTok tu link (yt-dlp truoc, du phong tikwm). Chi tra ve file co hinh."""
import json, re, shutil, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

LINK_RE = re.compile(r"https?://[^\s\"'<>]*tiktok\.com[^\s\"'<>]*", re.I)


def tach_link(text: str) -> list:
    out = []
    for u in LINK_RE.findall(text or ""):
        u = u.rstrip(".,);")
        if u not in out:
            out.append(u)
    return out


def co_video(path) -> bool:
    try:
        o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type",
                            "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=30).stdout
        return "video" in o
    except Exception:
        return False


def tai_link(url: str, out_path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    loi = []
    try:
        p = subprocess.run([sys.executable, "-m", "yt_dlp", "-f", "bv*+ba/b", "--merge-output-format", "mp4",
                            "--no-playlist", "-o", str(out), url], capture_output=True, text=True, timeout=240)
        if out.exists() and co_video(out):
            return out
        loi.append("yt-dlp: " + (p.stderr or "").strip().splitlines()[-1:][0] if p.stderr else "yt-dlp: không có hình")
    except Exception as e:
        loi.append(f"yt-dlp: {e}")
    out.unlink(missing_ok=True)
    try:
        api = "https://www.tikwm.com/api/?url=" + urllib.parse.quote(url, safe="")
        d = json.loads(urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
        play = (d.get("data") or {}).get("play")
        if not play:
            raise RuntimeError(d.get("msg") or "không có link tải")
        if play.startswith("/"):
            play = "https://www.tikwm.com" + play
        with urllib.request.urlopen(urllib.request.Request(play, headers={"User-Agent": "Mozilla/5.0"}), timeout=240) as r, open(out, "wb") as o:
            shutil.copyfileobj(r, o)
        if co_video(out):
            return out
        loi.append("tikwm: file không có hình")
    except Exception as e:
        loi.append(f"tikwm: {e}")
    out.unlink(missing_ok=True)
    raise RuntimeError(" | ".join(loi))
