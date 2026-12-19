#!/usr/bin/env python3
"""Ve lop CHU cua the Tiem Vui Ve (PNG 1080x1920 trong suot).

Lop nay chi co chu: 2 dong tieu de + mo ta. Khung do va the kem (khung-do-tet.png)
nam rieng trong assets/ va duoc dung.py chong len nhau.

Cach dung:  python ve_the.py "DONG 1" "DONG 2" "Mo ta ngan" ra.png [--no-upper]
Chu tu thu nho cho vua the: moi dong tieu de nam tren MOT hang, mo ta toi da 3 dong.
"""
import argparse
import html
import os
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONTS = ASSETS / "fonts"

# Toa do khop khung-do-tet.png (tiem-vui-ve/khung.js): the nam trong y 1210-1630.
TIEU_DE_TOP, TIEU_DE_LEFT, TIEU_DE_W, TIEU_DE_CO = 1262, 120, 840, 62
MO_TA_TOP, MO_TA_LEFT, MO_TA_W, MO_TA_CO = 1424, 124, 832, 35
MO_TA_MAX_DONG = 3
MAU_TIEU_DE, MAU_MO_TA = "#a50e25", "#6b3a12"


def _trang(d1: str, d2: str, mota: str) -> str:
    def esc(s):
        return html.escape(s or "", quote=False)
    f_black = (FONTS / "InterDisplay-Black.otf").as_uri()
    f_med = (FONTS / "InterDisplay-Medium.otf").as_uri()
    return f"""<html><head><meta charset="utf-8"><style>
@font-face{{font-family:'TVV';font-weight:900;src:url('{f_black}')}}
@font-face{{font-family:'TVV';font-weight:500;src:url('{f_med}')}}
body{{margin:0;background:transparent}}
#r{{width:1080px;height:1920px;position:relative;overflow:hidden;font-family:'TVV','Inter','Helvetica Neue',Arial,sans-serif}}
.t{{position:absolute;left:{TIEU_DE_LEFT}px;top:{TIEU_DE_TOP}px;width:{TIEU_DE_W}px;text-align:center;color:{MAU_TIEU_DE};
   font-weight:900;font-size:{TIEU_DE_CO}px;line-height:1.12;letter-spacing:-.01em}}
.t div{{white-space:nowrap;display:block}}
.m{{position:absolute;left:{MO_TA_LEFT}px;top:{MO_TA_TOP}px;width:{MO_TA_W}px;text-align:center;color:{MAU_MO_TA};
   font-weight:500;font-size:{MO_TA_CO}px;line-height:1.32}}
</style></head><body><div id="r">
<div class="t" id="t"><div>{esc(d1)}</div><div>{esc(d2)}</div></div>
<div class="m" id="m">{esc(mota)}</div></div></body></html>"""


_FIT_JS = f"""() => {{
  const t = document.getElementById('t'), m = document.getElementById('m');
  let s = {TIEU_DE_CO};
  const over = () => [...t.children].some(c => c.scrollWidth > {TIEU_DE_W} + 0.5);
  while (over() && s > 30) {{ s -= 2; t.style.fontSize = s + 'px'; }}
  let k = {MO_TA_CO};
  const maxH = () => k * 1.32 * {MO_TA_MAX_DONG} + 2;
  while (m.scrollHeight > maxH() && k > 24) {{ k -= 1; m.style.fontSize = k + 'px'; }}
  return [s, k];
}}"""


def ve_the(d1: str, d2: str, mota: str, out_png: str, upper: bool = True) -> tuple:
    from playwright.sync_api import sync_playwright
    if upper:
        d1, d2 = (d1 or "").upper(), (d2 or "").upper()
    out = Path(out_png)
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        # Mac: de trong (dung Chromium do bo cai dat tai). Co the tro sang Chrome co san bang bien TVV_CHROMIUM.
        exe = os.environ.get("TVV_CHROMIUM") or None
        b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"] if os.environ.get("TVV_NO_SANDBOX") else [])
        try:
            pg = b.new_page(viewport={"width": 1080, "height": 1920})
            pg.set_content(_trang(d1.strip(), d2.strip(), (mota or "").strip()))
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(150)
            co = pg.evaluate(_FIT_JS)
            pg.wait_for_timeout(80)
            pg.locator("#r").screenshot(path=str(out), omit_background=True)
        finally:
            b.close()
    return tuple(co)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dong1")
    ap.add_argument("dong2")
    ap.add_argument("mota")
    ap.add_argument("out")
    ap.add_argument("--no-upper", action="store_true")
    a = ap.parse_args()
    co = ve_the(a.dong1, a.dong2, a.mota, a.out, upper=not a.no_upper)
    print(f"OK {a.out} (co chu tieu de {co[0]}px, mo ta {co[1]}px)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
