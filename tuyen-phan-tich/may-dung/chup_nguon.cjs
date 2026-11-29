// Chụp trang nguồn quanh đúng câu trích, và ghi lại vị trí câu đó để video gạch chân / khoanh tròn.
//   node chup_nguon.cjs <thư mục tập>        # đọc <tập>/nguon.json: [{ "id": "nso", "url": "...", "tim": "9,2 triệu đồng/tháng", "ten": "Cục Thống kê" }, ...]
// Kết quả: <tập>/nguon/<id>.jpg và <tập>/nguon/snaps.js (window.SNAPS).
// "tim" phải là một đoạn chữ có thật trên trang; không thấy thì báo lỗi, không tự bịa ảnh.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const tap = path.resolve(process.argv[2]);
const list = JSON.parse(fs.readFileSync(path.join(tap, 'nguon.json'), 'utf8'));
const only = process.argv[3];
(async () => {
  const out = path.join(tap, 'nguon'); fs.mkdirSync(out, { recursive: true });
  const metaFile = path.join(out, 'snaps.json');
  const meta = fs.existsSync(metaFile) ? JSON.parse(fs.readFileSync(metaFile, 'utf8')) : {};
  const browser = await chromium.launch({ proxy: process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY } : undefined });
  const ctx = await browser.newContext({ viewport: { width: 1100, height: 1400 }, deviceScaleFactor: 2, locale: 'vi-VN' });
  for (const s of list) {
    if (only && s.id !== only) continue;
    if (!only && meta[s.id] && meta[s.id].url === s.url && meta[s.id].tim === s.tim && meta[s.id].w === (s.rong || 760) && fs.existsSync(path.join(out, s.id + '.jpg'))) continue;
    const page = await ctx.newPage();
    try {
      const resp = await page.goto(s.url, { waitUntil: 'domcontentloaded', timeout: 45000 });
      if (!resp || !resp.ok()) { console.log('LỖI', s.id, 'trang không mở được bằng trình duyệt (mã ' + (resp && resp.status()) + '), hãy chọn nguồn khác'); await page.close(); continue; }
      await page.waitForTimeout(2500);
      const r = await page.evaluate((needle) => {
        // bỏ thanh dính, cửa sổ nổi che nội dung
        for (const el of document.querySelectorAll('*')) { const p = getComputedStyle(el).position; if (p === 'fixed' || p === 'sticky') el.style.display = 'none'; }
        const norm = t => t.replace(/\s+/g, ' ');
        const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        let n, hit = null;
        while ((n = w.nextNode())) {
          const el = n.parentElement; if (!el || ['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(el.tagName)) continue;
          const i = n.nodeValue.indexOf(needle);
          if (i >= 0 && el.getClientRects().length) { hit = [n, i]; break; }
        }
        if (!hit) return { err: 'không thấy đoạn: ' + needle, title: document.title, sample: norm(document.body.innerText).slice(0, 300) };
        const range = document.createRange(); range.setStart(hit[0], hit[1]); range.setEnd(hit[0], hit[1] + needle.length);
        const rects = [...range.getClientRects()].map(b => ({ x: b.left + scrollX, y: b.top + scrollY, w: b.width, h: b.height }));
        // khối chứa: đoạn văn / ô bảng, rồi mở rộng ra cột bài viết
        let blk = hit[0].parentElement; while (blk && blk.getBoundingClientRect().width < 500 && blk.parentElement) blk = blk.parentElement;
        const bb = blk.getBoundingClientRect();
        const h1 = document.querySelector('h1'); const head = h1 ? h1.innerText.trim() : document.title;
        return { rects, col: { x: bb.left + scrollX, w: bb.width }, head, title: document.title, docH: document.documentElement.scrollHeight };
      }, s.tim);
      if (r.err) { console.log('LỖI', s.id, r.err, '|', r.title, '|', r.sample); await page.close(); continue; }
      const top = Math.min(...r.rects.map(b => b.y)), bot = Math.max(...r.rects.map(b => b.y + b.h));
      const W = s.rong || 760, Hh = s.cao || 300;
      const cx = (Math.min(...r.rects.map(b => b.x)) + Math.max(...r.rects.map(b => b.x + b.w))) / 2;
      const x = Math.round(Math.max(Math.max(0, r.col.x - 24), Math.min(cx - W / 2, Math.max(r.col.x - 24, r.col.x + r.col.w + 24 - W))));
      const y = Math.max(0, Math.round((top + bot) / 2 - Hh / 2));
      await page.screenshot({ path: path.join(out, s.id + '.jpg'), quality: 88, fullPage: true, clip: { x, y, width: W, height: Hh } });
      meta[s.id] = { url: s.url, tim: s.tim, ten: s.ten, host: new URL(s.url).host.replace(/^www\./, ''), head: r.head, w: W, h: Hh, rects: r.rects.map(b => ({ x: +(b.x - x).toFixed(1), y: +(b.y - y).toFixed(1), w: +b.w.toFixed(1), h: +b.h.toFixed(1) })) };
      console.log('ok', s.id, r.head.slice(0, 60), meta[s.id].rects.length, 'dòng');
    } catch (e) { console.log('LỖI', s.id, e.message.split('\n')[0]); }
    await page.close();
  }
  await browser.close();
  fs.writeFileSync(metaFile, JSON.stringify(meta, null, 1));
  fs.writeFileSync(path.join(out, 'snaps.js'), 'window.SNAPS=' + JSON.stringify(meta) + ';');
})();
