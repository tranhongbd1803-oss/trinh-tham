// Tạo ảnh thumbnail 1280x720 cho một tập:  node thumb.cjs <thư mục tập>
// Đọc <tập>/dang-bai.json: { thumb: { canh: "s6", moc: "b", tre: 1, dong: ["LƯƠNG TĂNG", "MÀ VẪN"], nhan: "NGHÈO ĐI?", nho: "..." , bgDir: "build" } }
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const tap = path.resolve(process.argv[2]);
const d = JSON.parse(fs.readFileSync(path.join(tap, 'dang-bai.json'), 'utf8')).thumb;
const bdir = path.join(tap, d.bgDir || 'build');
const TL = JSON.parse(fs.readFileSync(path.join(bdir, 'timeline.json'), 'utf8'));
const sc = TL.scenes.find(s => s.id === d.canh);
const t = sc.start + (d.moc ? sc.marks[d.moc] : 0) + (d.tre || 0.5);
const frame = path.join(bdir, 'bg', 'f' + String(Math.floor(t * 30)).padStart(6, '0') + '.jpg');
const fonts = path.resolve(__dirname, 'fonts');
const ff = ['latin', 'vietnamese'].map(s => `@font-face{font-family:BVP;font-weight:900;src:url(file://${fonts}/be-vietnam-pro-${s}-900-normal.woff2)}@font-face{font-family:BVP;font-weight:500;font-style:italic;src:url(file://${fonts}/be-vietnam-pro-${s}-500-italic.woff2)}`).join('');
const html = `<html><head><meta charset="utf-8"><style>${ff}
body{margin:0;width:1280px;height:720px;font-family:BVP;color:#f6f2ea;overflow:hidden;background:#000}
img{position:absolute;inset:0;width:1280px;height:720px;object-fit:cover;filter:brightness(1.12) saturate(1.15) contrast(1.05)}
.g{position:absolute;inset:0;background:linear-gradient(90deg,#000e 0%,#000b 42%,#0002 75%)}
.t{position:absolute;left:56px;top:50%;transform:translateY(-50%);font-weight:900;text-transform:uppercase;font-size:${d.co || 104}px;line-height:1.14;text-shadow:0 4px 0 #000,0 10px 40px #000}
.h{display:inline-block;background:#FFB52E;color:#17120a;padding:0 22px 8px;border-radius:10px;text-shadow:none;margin-top:10px}
.n{position:absolute;left:60px;bottom:38px;font-style:italic;font-weight:500;font-size:34px;text-shadow:0 2px 8px #000}
.b{position:absolute;left:56px;top:40px;font-weight:900;font-size:30px;letter-spacing:2px;color:#FFB52E;text-shadow:0 2px 8px #000}
</style></head><body><img src="file://${frame}"><div class="g"></div>
<div class="b">${d.nhan_tren || ''}</div>
<div class="t">${d.dong.join('<br>')}<br><span class="h">${d.nhan}</span></div>
<div class="n">${d.nho || ''}</div></body></html>`;
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
  const tmp = path.join(bdir, 'thumb.html'); fs.writeFileSync(tmp, html);
  await p.goto('file://' + tmp); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(300);
  fs.mkdirSync(path.join(tap, 'out'), { recursive: true });
  await p.screenshot({ path: path.join(tap, 'out', 'thumbnail.jpg'), quality: 92 });
  await b.close(); console.log('ok', path.join(tap, 'out', 'thumbnail.jpg'));
})();
