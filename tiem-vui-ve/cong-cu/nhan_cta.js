const { chromium } = require('playwright');
(async () => { const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.setContent(`<body style="margin:0;background:transparent"><div style="position:absolute;left:44px;top:1668px;display:flex;align-items:center;gap:16px;background:#ffd166;color:#8f0d22;font-family:'Inter Display','Inter',sans-serif;font-weight:900;font-size:44px;padding:16px 30px 16px 22px;border-radius:999px;box-shadow:0 8px 22px rgba(0,0,0,.35);border:4px solid #fff">
  <svg viewBox="0 0 48 48" width="52" height="52"><path d="M40 8 L12 36 M12 16 V36 H32" fill="none" stroke="#8f0d22" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>
  Bấm giỏ hàng góc trái</div></body>`);
  await p.screenshot({ path: 'nhan-cta.png', omitBackground: true }); await b.close(); })();
