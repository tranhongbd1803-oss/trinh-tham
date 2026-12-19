const { chromium } = require('playwright'); const fs = require('fs');
const dir = process.argv[2]; const C = JSON.parse(fs.readFileSync(dir + '/cfg.json')); const M = JSON.parse(fs.readFileSync(dir + '/moc.json'));
const FPS = 30; fs.mkdirSync(dir + '/f', { recursive: true });
const html = `<html><body style="margin:0"><div id="r" style="width:1080px;height:1920px;position:relative;overflow:hidden;font-family:'Inter Display','Inter',sans-serif;background:linear-gradient(180deg,${C.nen[0]} 0%,${C.nen[1]} 48%,${C.nen[2]} 100%)">
<div id="ray" style="position:absolute;inset:0;background:repeating-linear-gradient(100deg,rgba(255,255,255,.07) 0 60px,rgba(255,255,255,0) 60px 220px)"></div>
<svg id="sv" width="1080" height="1920" style="position:absolute;inset:0"></svg>
<div id="tx" style="position:absolute;left:70px;right:130px;top:300px;height:1100px;text-align:center;color:#fff"></div>
<div style="position:absolute;left:0;right:0;top:120px;text-align:center"><span style="background:rgba(255,255,255,.16);border:3px solid rgba(255,255,255,.55);color:#fff;font-weight:800;font-size:40px;padding:12px 34px;border-radius:999px">Cá Thiên Di</span></div>
</div></body></html>`;
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.setContent(html);
  await p.evaluate(([C, M]) => {
    const R = n => { let x = Math.sin(n * 127.1 + C.hat) * 43758.5; return x - Math.floor(x); };
    const ease = x => { x = Math.max(0, Math.min(1, x)); return 1 - Math.pow(1 - x, 3); };
    const pop = (t, t0, d = .32) => { const x = Math.max(0, Math.min(1, (t - t0) / d)); return x <= 0 ? 0 : 1 + .25 * Math.sin(x * Math.PI) * (1 - x) - (1 - ease(x)); };
    const fish = (x, y, s, c, flip, wag) => `<g transform="translate(${x} ${y}) scale(${flip ? -s : s} ${s})"><path d="M-46 0 L-78 ${-24 + wag} L-70 0 L-78 ${24 + wag} Z" fill="${c}"/><ellipse cx="0" cy="0" rx="52" ry="27" fill="${c}"/><path d="M-8 -24 Q8 -46 26 -22 Z" fill="${c}"/><circle cx="30" cy="-6" r="7" fill="#fff"/><circle cx="32" cy="-6" r="3.5" fill="#0b2545"/></g>`;
    const [t1, t2] = [M.cau2, M.het + .15];
    window.draw = t => {
      let g = '';
      for (let i = 0; i < 26; i++) { const sp = 60 + R(i) * 110, x = 40 + R(i + 50) * 1000 + Math.sin(t * 1.3 + i) * 18, y = 1980 - ((t * sp + R(i + 9) * 2100) % 2100), r = 6 + R(i + 3) * 16; g += `<circle cx="${x}" cy="${y}" r="${r}" fill="rgba(255,255,255,.10)" stroke="rgba(255,255,255,.45)" stroke-width="2.5"/>`; }
      for (let i = 0; i < 12; i++) { const sp = 130 + R(i + 20) * 120, sc = .5 + R(i + 30) * .45, dir = C.nguoc ? -1 : 1; let x = ((t * sp + R(i + 40) * 1400) % 1400) - 160; if (dir < 0) x = 1080 - x; g += fish(x, 1560 + R(i + 60) * 260 + Math.sin(t * 2 + i) * 14, sc, C.ca[i % C.ca.length], dir < 0, Math.sin(t * 14 + i) * 9); }
      // hai con cá lớn bơi lại gần nhau
      const k = ease((t - t1) / .8), yy = 1330 + Math.sin(t * 2) * 10;
      g += fish(-140 + (430 + 140) * k, yy, 1.7, C.caA, false, Math.sin(t * 12) * 10) + fish(1220 - (1220 - 650) * k, yy + Math.sin(t * 2 + 1) * 6, 1.7, C.caB, true, Math.sin(t * 12 + 2) * 10);
      if (t > t1 + .8) { const s = pop(t, t1 + .8) * (1 + .08 * Math.sin(t * 9)); g += `<g transform="translate(540 ${yy - 110}) scale(${s})"><path d="M0 26 C-50 -14 -24 -46 0 -18 C24 -46 50 -14 0 26Z" fill="#ff4d6d" stroke="#fff" stroke-width="5"/></g>`; }
      document.getElementById('sv').innerHTML = g;
      document.getElementById('ray').style.transform = `translateX(${Math.sin(t * .5) * 40}px)`;
      const L = (txt, sz0, col, sc, mt = 0, w = 900) => { const sz = Math.min(sz0, Math.floor(850 / (txt.length * .66))); return `<div style="white-space:nowrap;font-weight:${w};font-size:${sz}px;line-height:1.08;color:${col};margin-top:${mt}px;transform:scale(${sc});opacity:${Math.min(1, sc * 1.6)};text-shadow:0 6px 0 rgba(0,0,0,.25)">${txt}</div>`; };
      const card = (n, txt, sc) => `<div style="display:flex;align-items:center;gap:26px;background:#fff;border-radius:34px;padding:24px 30px;margin:24px auto 0;width:760px;transform:scale(${sc});opacity:${Math.min(1, sc * 1.6)};box-shadow:0 10px 0 rgba(0,0,0,.25)"><div style="flex:none;width:88px;height:88px;border-radius:50%;background:${C.nut};color:#fff;font-weight:900;font-size:54px;line-height:88px">${n}</div><div style="color:${C.chu};font-weight:800;font-size:58px;text-align:left">${txt}</div></div>`;
      let h = '';
      if (t < t1) h = `<div style="margin-top:170px">${L(C.h1[0], C.co || 190, '#fff', pop(t, .08))}${L(C.h1[1], C.co2 || 130, C.nhan, pop(t, .4), 18)}</div>`;
      else if (t < t2) h = `${L(C.h1[0], 120, C.nhan, pop(t, t1 - .3))}<div style="margin-top:30px">${card(1, C.the[0], pop(t, t1 + .05))}${card(2, C.the[1], pop(t, t1 + (t2 - t1) * .5))}</div>`;
      else h = `<div style="margin-top:60px">${L(C.ket[0], 150, '#fff', pop(t, t2))}${L(C.ket[1], 150, C.nhan, pop(t, t2 + .22), 8)}<div style="margin-top:70px;transform:scale(${pop(t, t2 + .6) * (1 + .04 * Math.sin(t * 7))})"><span style="background:${C.nut};color:#fff;font-weight:900;font-size:64px;padding:26px 46px;border-radius:999px;box-shadow:0 10px 0 rgba(0,0,0,.3)">+ Follow Cá Thiên Di</span></div><div style="margin-top:66px">${L(C.ket[2], 68, '#fff', pop(t, t2 + 1.0), 0, 800)}${L(C.ket[3], 68, '#fff', pop(t, t2 + 1.25), 10, 800)}</div></div>`;
      document.getElementById('tx').innerHTML = h;
    };
  }, [C, M]);
  const el = await p.$('#r'); const N = Math.round(M.T * FPS);
  for (let i = 0; i < N; i++) { await p.evaluate(t => window.draw(t), i / FPS); await el.screenshot({ path: `${dir}/f/${String(i).padStart(4, '0')}.jpg`, type: 'jpeg', quality: 93 }); }
  await b.close();
})();
