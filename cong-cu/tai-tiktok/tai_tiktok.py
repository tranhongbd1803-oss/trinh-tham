#!/usr/bin/env python3
"""Tải hàng loạt video TikTok (bản MP4 không logo) — dán tất cả link, bấm một lần.

Cài một lần:   pip install -U yt-dlp
Chạy:          python tai_tiktok.py          -> tự mở http://127.0.0.1:8765
Video lưu vào: thư mục Downloads/TikTok (trên Termux: bộ nhớ máy/Download/TikTok)
Chỉ dùng cho video bạn có quyền tải và đăng lại.
"""
import json, os, re, sys, threading, webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    sys.exit("Chưa có yt-dlp. Chạy lệnh:  pip install -U yt-dlp")

CONG = 8765
_termux = Path.home() / "storage" / "downloads"
THU_MUC = (_termux if _termux.exists() else Path.home() / "Downloads") / "TikTok"
THU_MUC.mkdir(parents=True, exist_ok=True)

VIEC = {}                       # link -> {"tt": trạng thái, "ct": chi tiết}
KHOA = threading.Lock()
THO = ThreadPoolExecutor(max_workers=3)
MAU_LINK = re.compile(r"https?://(?:[a-z0-9-]+\.)?tiktok\.com/[^\s\"'<>]+", re.I)


def dat(link, tt, ct=""):
    with KHOA:
        VIEC[link] = {"tt": tt, "ct": ct}


def tai(link):
    def tien_do(d):
        if d["status"] == "downloading":
            dat(link, "dang", (d.get("_percent_str") or "").strip())
    tuy_chon = {
        "outtmpl": str(THU_MUC / "%(uploader)s_%(id)s.%(ext)s"),
        # bản có logo của TikTok mang nhãn "watermarked" -> loại ra, lấy mp4 tốt nhất còn lại
        "format": "b[ext=mp4][format_note!*=watermark]/b[format_note!*=watermark]/b",
        "quiet": True, "no_warnings": True, "noprogress": True,
        "retries": 3, "progress_hooks": [tien_do], "windowsfilenames": True,
    }
    try:
        dat(link, "dang", "đang lấy thông tin")
        with yt_dlp.YoutubeDL(tuy_chon) as y:
            tt = y.extract_info(link, download=True)
            dat(link, "xong", os.path.basename(y.prepare_filename(tt)))
    except Exception as e:                                   # noqa: BLE001
        dat(link, "loi", re.sub(r"\x1b\[[0-9;]*m", "", str(e))[:200])


TRANG = """<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Tải TikTok hàng loạt</title>
<style>
:root{--nen:#fff7ec;--the:#fff;--chu:#3b1d12;--phu:#8a6a55;--nhan:#c8102e;--vien:#f0d9bd}
@media(prefers-color-scheme:dark){:root{--nen:#1c1412;--the:#2a1f1b;--chu:#fbeee0;--phu:#c5a892;--nhan:#ff5a6e;--vien:#4a372f}}
*{box-sizing:border-box}body{margin:0;background:var(--nen);color:var(--chu);font:16px/1.5 system-ui,sans-serif}
main{max-width:720px;margin:0 auto;padding:20px 16px 60px}h1{font-size:22px;margin:8px 0 4px}
p{color:var(--phu);margin:0 0 14px}
textarea{width:100%;min-height:190px;padding:12px;border:2px solid var(--vien);border-radius:14px;background:var(--the);color:var(--chu);font:15px/1.4 ui-monospace,monospace}
.hang{display:flex;gap:10px;margin:12px 0;flex-wrap:wrap}
button{flex:1;min-width:140px;padding:14px;border:0;border-radius:14px;font-size:17px;font-weight:700;cursor:pointer}
#tai{background:var(--nhan);color:#fff}#dan,#xoa{background:var(--the);color:var(--chu);border:2px solid var(--vien);flex:0 1 auto}
ul{list-style:none;padding:0;margin:14px 0}li{background:var(--the);border:1px solid var(--vien);border-radius:12px;padding:10px 12px;margin:8px 0;word-break:break-all;font-size:14px}
li b{display:block;font-size:15px}.xong b{color:#1c8a4b}.loi b{color:var(--nhan)}.dang b{color:#b36b00}
#tong{font-weight:700}
</style><main>
<h1>Tải TikTok hàng loạt</h1>
<p>Dán tất cả link (mỗi dòng một link, hoặc dán cả đoạn chữ lẫn link cũng được) rồi bấm <b>Tải tất cả</b>. Video MP4 không logo lưu vào: <b>__THU_MUC__</b></p>
<textarea id="o" placeholder="https://www.tiktok.com/@.../video/...&#10;https://vt.tiktok.com/..."></textarea>
<div class="hang"><button id="tai">Tải tất cả</button><button id="dan">Dán</button><button id="xoa">Xoá</button></div>
<div id="tong"></div><ul id="ds"></ul>
<script>
const o=document.getElementById('o'),ds=document.getElementById('ds'),tong=document.getElementById('tong');
const ten={cho:'Đang chờ',dang:'Đang tải',xong:'Xong',loi:'Lỗi'};
document.getElementById('dan').onclick=async()=>{try{o.value+=(o.value?'\\n':'')+await navigator.clipboard.readText()}catch(e){alert('Trình duyệt không cho đọc bộ nhớ tạm, bạn dán tay nhé.')}};
document.getElementById('xoa').onclick=()=>{o.value='';fetch('/xoa',{method:'POST'}).then(ve)};
document.getElementById('tai').onclick=async()=>{const r=await fetch('/tai',{method:'POST',body:o.value});const j=await r.json();if(!j.so)alert('Không thấy link TikTok nào trong ô.');ve()};
async function ve(){const j=await (await fetch('/tt')).json();const k=Object.entries(j);
 const d=x=>k.filter(([,v])=>v.tt==x).length;
 tong.textContent=k.length?`Xong ${d('xong')}/${k.length}`+(d('loi')?` · lỗi ${d('loi')}`:''):'';
 ds.replaceChildren(...k.map(([l,v])=>{const li=document.createElement('li');li.className=v.tt;const b=document.createElement('b');b.textContent=ten[v.tt]+(v.ct?' — '+v.ct:'');li.append(b,l);return li}))}
setInterval(ve,1000);ve();
</script></main></html>"""


class XuLy(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _gui(self, noi_dung, kieu="application/json"):
        du_lieu = noi_dung.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", kieu + "; charset=utf-8")
        self.send_header("Content-Length", str(len(du_lieu)))
        self.end_headers()
        self.wfile.write(du_lieu)

    def do_GET(self):
        if self.path == "/tt":
            with KHOA:
                self._gui(json.dumps(VIEC, ensure_ascii=False))
        else:
            self._gui(TRANG.replace("__THU_MUC__", str(THU_MUC)), "text/html")

    def do_POST(self):
        than = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "ignore")
        if self.path == "/xoa":
            with KHOA:
                for l in [l for l, v in VIEC.items() if v["tt"] in ("xong", "loi")]:
                    del VIEC[l]
            return self._gui("{}")
        moi = []
        for l in dict.fromkeys(m.rstrip(".,)") for m in MAU_LINK.findall(than)):
            with KHOA:
                if l in VIEC and VIEC[l]["tt"] != "loi":
                    continue
                VIEC[l] = {"tt": "cho", "ct": ""}
            moi.append(l)
            THO.submit(tai, l)
        self._gui(json.dumps({"so": len(moi)}))


if __name__ == "__main__":
    may_chu = ThreadingHTTPServer(("127.0.0.1", CONG), XuLy)
    dia_chi = f"http://127.0.0.1:{CONG}"
    print(f"Mở {dia_chi} trong trình duyệt. Video lưu vào {THU_MUC}. Bấm Ctrl+C để tắt.")
    threading.Timer(0.8, lambda: webbrowser.open(dia_chi)).start()
    try:
        may_chu.serve_forever()
    except KeyboardInterrupt:
        pass
