// Chạy trong thư mục tập (nơi có index.html). Chụp từng khung hình.  node render.cjs stills 3.5,12   |   node render.cjs all [số luồng]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const url = 'file://' + path.resolve('index.html');
(async () => {
  const mode = process.argv[2];
  const browser = await chromium.launch();
  const open = async (scale) => { const p = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: scale }); p.on('pageerror', e => console.log('ERR', e.message)); await p.goto(url); await p.evaluate(() => window.ready); return p; };
  if (mode === 'stills') {
    const p = await open(0.5); fs.mkdirSync('build/chk', { recursive: true });
    for (const t of process.argv[3].split(',')) { await p.evaluate(t => seek(t, Math.floor(t * TL.fps)), +t); await p.screenshot({ path: `build/chk/t${(+t).toFixed(1).padStart(6, '0')}.jpg`, quality: 80 }); }
  } else {
    const n = +(process.argv[3] || 4); fs.mkdirSync('build/frames', { recursive: true });
    const p0 = await open(1); const { fps, duration } = await p0.evaluate(() => ({ fps: TL.fps, duration: TL.duration })); await p0.close();
    const total = Math.round(duration * fps);
    const F0 = +(process.argv[4] || 0), F1 = +(process.argv[5] || total);   // tùy chọn: chỉ chụp lại khung F0..F1
    await Promise.all(Array.from({ length: n }, async (_, w) => {
      const p = await open(1);
      for (let f = F0 + Math.floor((F1 - F0) * w / n); f < F0 + Math.floor((F1 - F0) * (w + 1) / n); f++) {
        await p.evaluate(([t, f]) => seek(t, f), [(f + 0.5) / fps, f]);
        await p.screenshot({ path: `build/frames/f${String(f).padStart(6, '0')}.jpg`, quality: 92 });
      }
    }));
    console.log('frames', total);
  }
  await browser.close();
})();
