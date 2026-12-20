r"""Ve the chu thanh PNG nen trong suot 1080x1920.
Tren Windows: dung WPF tich hop san (ho tro font tuy chinh + emoji, co timeout, cache ket qua va luu file tam trong D:\AFF\temp).
Tren Linux/macOS: tu dong fallback sang Python Playwright.

Dung:
  python ve_the.py "<dong tieu de 1>" "<dong tieu de 2>" "<mo ta>" <out.png> [--no-upper]
"""
import argparse
import hashlib
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import runtime_guard as _rg
except ImportError:
    _rg = None


def _get_temp_root() -> Path:
    env_p = os.environ.get("RN_TEMP_DIR")
    if env_p:
        p = Path(env_p)
        p.mkdir(parents=True, exist_ok=True)
        return p
    aff_tmp = Path(__file__).resolve().parents[4] / "temp"
    if aff_tmp.parent.exists():
        aff_tmp.mkdir(parents=True, exist_ok=True)
        return aff_tmp
    return Path(tempfile.gettempdir())


def _card_cache_key(assets_dir: Path, ps1_path: Path, dong1: str, dong2: str, mota: str, upper: bool) -> str:
    fonts_dir = assets_dir / "fonts"
    font_meta = []
    if fonts_dir.is_dir():
        for fp in sorted(fonts_dir.iterdir()):
            if fp.is_file():
                st = fp.stat()
                font_meta.append(f"{fp.name}:{st.st_size}:{st.st_mtime_ns}")
    ps1_mtime = ps1_path.stat().st_mtime_ns if ps1_path.is_file() else 0
    payload = json.dumps([dong1, dong2, mota, bool(upper), ps1_mtime, font_meta], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def render_windows_wpf(assets_dir: Path, dong1: str, dong2: str, mota: str, upper: bool, out_path: Path) -> None:
    ps1 = Path(__file__).resolve().parent / "ve_the_wpf.ps1"
    norm_mota = mota.replace("\\n", "\n")
    temp_root = _get_temp_root()
    cache_dir = temp_root / "cache_cards"
    cache_dir.mkdir(parents=True, exist_ok=True)

    sig = _card_cache_key(assets_dir, ps1, dong1, dong2, norm_mota, upper)
    cached_png = cache_dir / f"card_{sig}.png"
    if cached_png.is_file() and cached_png.stat().st_size > 512:
        if cached_png.resolve() != out_path.resolve():
            shutil.copy2(cached_png, out_path)
        return

    spec = {
        "dong1": dong1,
        "dong2": dong2,
        "mota": norm_mota,
        "upper": upper,
    }
    fd, spec_file = tempfile.mkstemp(prefix="_the_spec_", suffix=".json", dir=str(temp_root))
    os.close(fd)
    fd_png, tmp_png = tempfile.mkstemp(prefix="_the_out_", suffix=".png", dir=str(temp_root))
    os.close(fd_png)
    try:
        Path(spec_file).write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        cmd = [
            "powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass",
            "-File", str(ps1),
            "-AssetsDir", str(assets_dir),
            "-JsonSpecPath", spec_file,
            "-OutPng", tmp_png,
        ]
        if _rg is not None:
            p = _rg.run_subproc(cmd, timeout=35.0, check=False)
        else:
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creationflags)
            try:
                out_b, err_b = proc.communicate(timeout=35.0)
            except subprocess.TimeoutExpired:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                proc.kill()
                raise RuntimeError("PowerShell WPF vẽ thẻ chữ chạy quá thời gian (35s).")
            p = subprocess.CompletedProcess(
                cmd,
                proc.returncode,
                (out_b or b"").decode("utf-8", errors="replace"),
                (err_b or b"").decode("utf-8", errors="replace"),
            )

        if p.stderr:
            sys.stderr.write(p.stderr)
        if p.returncode != 0 or not os.path.isfile(tmp_png) or os.path.getsize(tmp_png) < 512:
            raise RuntimeError(f"WPF render thất bại (mã {p.returncode}): {p.stderr}")
        if p.stdout:
            print(p.stdout.strip())

        # Gioi han toi da 16 anh the chu trong cache
        existing = sorted(cache_dir.glob("card_*.png"), key=lambda x: x.stat().st_mtime)
        for old_p in existing[:-15]:
            try:
                old_p.unlink()
            except OSError:
                pass

        shutil.copy2(tmp_png, cached_png)
        shutil.move(tmp_png, str(out_path))
    finally:
        for fp in (spec_file, tmp_png):
            if os.path.exists(fp):
                try:
                    os.unlink(fp)
                except OSError:
                    pass


def render_playwright(assets_dir: Path, dong1: str, dong2: str, mota: str, upper: bool, out_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    temp_root = _get_temp_root()
    tpl = (assets_dir / "the-chu.html").read_text(encoding="utf-8")
    mota_html = "<br>".join(html.escape(line) for line in mota.replace("\\n", "\n").split("\n"))
    rendered = (
        tpl.replace("__TEXT_TRANSFORM__", "uppercase" if upper else "none")
        .replace("__DONG1__", html.escape(dong1))
        .replace("__DONG2__", html.escape(dong2))
        .replace("__MOTA__", mota_html)
    )
    fd, tmp_name = tempfile.mkstemp(prefix="_the_tam_", suffix=".html", dir=str(temp_root))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        tmp_path.write_text(rendered, encoding="utf-8")
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-gpu"], executable_path=(os.environ.get("TVV_CHROMIUM") or None))
            page = browser.new_page(viewport={"width": 1080, "height": 1920})
            page.goto(tmp_path.as_uri())
            page.wait_for_timeout(400)
            page.screenshot(path=str(out_path), omit_background=True)
            browser.close()
        print(f"Da ve the chu (Playwright): {out_path}")
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def main() -> None:
    ap = argparse.ArgumentParser(description="Ve the chu PNG 1080x1920 nen trong suot")
    ap.add_argument("dong1", help="Dong tieu de 1 (<=28 ky tu)")
    ap.add_argument("dong2", help="Dong tieu de 2 (<=28 ky tu)")
    ap.add_argument("mota", help="Mo ta 3-6 dong (ho tro \\n de xuong dong)")
    ap.add_argument("out", help="Duong dan tep PNG dau ra")
    ap.add_argument("--no-upper", action="store_true", help="Giu nguyen chu hoa/thuong cua tieu de (nhu V3)")
    args = ap.parse_args()

    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if sys.platform == "win32":
        render_windows_wpf(assets_dir, args.dong1, args.dong2, args.mota, not args.no_upper, out_path)
    else:
        render_playwright(assets_dir, args.dong1, args.dong2, args.mota, not args.no_upper, out_path)


if __name__ == "__main__":
    main()
