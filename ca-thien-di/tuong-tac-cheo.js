const { chromium } = require('playwright');
const T = 12.5, FPS = 30;
const html = `<html><body style="margin:0"><div id="r" style="width:1080px;height:1920px;position:relative;overflow:hidden;font-family:'Inter Display','Inter',sans-serif;background:linear-gradient(180deg,#0aa3c2 0%,#0a6fb0 45%,#083a7a 100%)">
<div id="ray" style="position:absolute;inset:0;background:repeating-linear-gradient(100deg,rgba(255,255,255,.07) 0 60px,rgba(255,255,255,0) 60px 220px)"></div>
<svg id="sv" width="1080" height="1920" style="position:absolute;inset:0"></svg>
<div id="tx" style="position:absolute;left:70px;right:130px;top:330px;height:1100px;text-align:center;color:#fff"></div>
<div style="position:absolute;left:0;right:0;top:120px;text-align:center"><span style="background:rgba(255,255,255,.16);border:3px solid rgba(255,255,255,.55);color:#fff;font-weight:800;font-size:40px;padding:12px 34px;border-radius:999px">Cá Thiên Di</span></div>
</div></body></html>`;
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.setContent(html);
  await p.evaluate(() => {
    const R = n => { let x = Math.sin(n * 127.1) * 43758.5; return x - Math.floor(x); };
    const ease = x => { x = Math.max(0, Math.min(1, x)); return 1 - Math.pow(1 - x, 3); };
    const pop = (t, t0, d = .35) => { const x = Math.max(0, Math.min(1, (t - t0) / d)); return x <= 0 ? 0 : 1 + .25 * Math.sin(x * Math.PI) * (1 - x) - (1 - ease(x)); };
    const fish = (x, y, s, c, flip, wag) => `<g transform="translate(${x} ${y}) scale(${flip ? -s : s} ${s})"><path d="M-46 0 L-78 ${-24 + wag} L-70 0 L-78 ${24 + wag} Z" fill="${c}"/><ellipse cx="0" cy="0" rx="52" ry="27" fill="${c}"/><path d="M-8 -24 Q8 -46 26 -22 Z" fill="${c}"/><circle cx="30" cy="-6" r="7" fill="#fff"/><circle cx="32" cy="-6" r="3.5" fill="#0b2545"/></g>`;
    const S = [0, 1.3, 3.14, 6.68, 8.65, 99];
    window.draw = t => {
      let g = '';
      for (let i = 0; i < 26; i++) { const sp = 60 + R(i) * 110, x = 40 + R(i + 50) * 1000 + Math.sin(t * 1.3 + i) * 18, y = 1980 - ((t * sp + R(i + 9) * 2100) % 2100), r = 6 + R(i + 3) * 16; g += `<circle cx="${x}" cy="${y}" r="${r}" fill="rgba(255,255,255,.10)" stroke="rgba(255,255,255,.45)" stroke-width="2.5"/>`; }
      const gather = ease((t - S[3]) / 1.2), big = t >= S[3] && t < S[4];
      for (let i = 0; i < 16; i++) {
        const sp = 130 + R(i + 20) * 120, sc = .55 + R(i + 30) * .5;
        let x = ((t * sp + R(i + 40) * 1400) % 1400) - 160, y = 1480 + R(i + 60) * 330 + Math.sin(t * 2 + i) * 14;
        if (t >= S[3]) { const tx = 250 + (i % 4) * 150 + ((i >> 2) % 2) * 60 + (t - S[3]) * 40, ty = 1240 + (i >> 2) * 78 + Math.sin(t * 2 + i) * 8; x = x + (tx - x) * gather; y = y + (ty - y) * gather; }
        g += fish(x, y, sc, ['#ffd166', '#ff9f6e', '#ffe9a8', '#8fe3d0'][i % 4], false, Math.sin(t * 14 + i) * 9);
      }
      const lx = t < S[3] ? ((t * 95) % 1500) - 200 : 250 + (880 - 250) * 0 + 700 + (t - S[3]) * 40 - 80, ly = t < S[3] ? 1380 + Math.sin(t * 1.6) * 22 : 1350 + Math.sin(t * 2) * 10;
      g += fish(t < S[3] ? lx : Math.min(lx, 900), ly, 1.5, '#ff7a3d', false, Math.sin(t * 12) * 10);
      document.getElementById('sv').innerHTML = g;
      document.getElementById('ray').style.transform = `translateX(${Math.sin(t * .5) * 40}px)`;
      const L = (txt, sz, col, sc, mt = 0, w = 900) => `<div style="font-weight:${w};font-size:${sz}px;line-height:1.1;color:${col};margin-top:${mt}px;transform:scale(${sc});opacity:${Math.min(1, sc * 1.6)};text-shadow:0 6px 0 rgba(4,30,70,.35)">${txt}</div>`;
      const card = (n, txt, sc) => `<div style="display:flex;align-items:center;gap:26px;background:#fff;border-radius:34px;padding:22px 30px;margin:22px auto 0;width:760px;transform:scale(${sc});opacity:${Math.min(1, sc * 1.6)};box-shadow:0 10px 0 rgba(4,30,70,.3)"><div style="flex:none;width:84px;height:84px;border-radius:50%;background:#ff7a3d;color:#fff;font-weight:900;font-size:52px;line-height:84px">${n}</div><div style="color:#0b2f6b;font-weight:800;font-size:54px;text-align:left">${txt}</div></div>`;
      let h = '';
      if (t < S[1]) h = `<div style="margin-top:200px">${L('DỪNG LẠI', 170, '#fff', pop(t, .1))}${L('3 GIÂY ĐÃ!', 150, '#ffd166', pop(t, .45), 16)}</div>`;
      else if (t < S[2]) h = `<div style="margin-top:150px">${L('Kênh nhỏ', 80, '#fff', pop(t, S[1]), 0, 700)}${L('CÁ THIÊN DI', 150, '#ffd166', pop(t, S[1] + .25), 18)}${L('đang tìm', 80, '#fff', pop(t, S[1] + .8), 30, 700)}${L('bạn đồng hành', 96, '#fff', pop(t, S[1] + 1.0), 6)}</div>`;
      else if (t < S[3]) h = `${L('TƯƠNG TÁC CHÉO', 104, '#ffd166', pop(t, S[2]))}${card(1, 'Bấm theo dõi', pop(t, 3.35))}${card(2, 'Thả tim', pop(t, 4.05))}${card(3, 'Bình luận “đã ghé”', pop(t, 4.55))}<div style="margin-top:44px">${L('→ Mình ghé lại ngay!', 82, '#fff', pop(t, 5.4))}</div>`;
      else if (t < S[4]) h = `<div style="margin-top:120px">${L('Cá nhỏ', 110, '#fff', pop(t, S[3]))}${L('bơi cùng nhau', 110, '#fff', pop(t, S[3] + .3), 8)}${L('mới ra được', 84, '#fff', pop(t, S[3] + .9), 34, 700)}${L('BIỂN LỚN', 176, '#ffd166', pop(t, S[3] + 1.2), 8)}</div>`;
      else h = `<div style="margin-top:90px">${L('TƯƠNG TÁC', 150, '#fff', pop(t, S[4]))}${L('CHÉO NHA!', 150, '#ffd166', pop(t, S[4] + .25), 10)}<div style="margin-top:70px;transform:scale(${pop(t, S[4] + .9) * (1 + .04 * Math.sin(t * 7))})"><span style="background:#ff7a3d;color:#fff;font-weight:900;font-size:66px;padding:26px 50px;border-radius:999px;box-shadow:0 10px 0 rgba(4,30,70,.35)">+ Theo dõi Cá Thiên Di</span></div><div style="margin-top:70px">${L('Bình luận “đã ghé”', 70, '#fff', pop(t, S[4] + 1.5), 0, 800)}${L('mình ghé lại liền', 70, '#fff', pop(t, S[4] + 1.8), 10, 800)}</div></div>`;
      document.getElementById('tx').innerHTML = h;
    };
  });
  const el = await p.$('#r');
  for (let i = 0; i < T * FPS; i++) { await p.evaluate(t => window.draw(t), i / FPS); await el.screenshot({ path: `f/${String(i).padStart(4, '0')}.jpg`, type: 'jpeg', quality: 93 }); }
  await b.close(); console.log('xong');
})();
