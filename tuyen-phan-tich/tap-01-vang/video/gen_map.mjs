// Vẽ sẵn đường viền bản đồ thành chuỗi SVG, khớp với ảnh nền vệ tinh cắt trong build_bg.py
// (phép chiếu trụ đều: 51,2 px mỗi độ, góc trên trái là kinh độ 88,77 – vĩ độ 26,54).
import fs from 'fs';
import { geoEquirectangular, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';
const topo = JSON.parse(fs.readFileSync('node_modules/world-atlas/countries-50m.json'));
const all = feature(topo, topo.objects.countries).features;
const vn = all.find(f => f.properties.name === 'Vietnam');
const K = 1920 / (425 / 4096 * 360);            // px mỗi độ
const lon0 = 3058 / 4096 * 360 - 180, lat0 = 90 - 722 / 2048 * 180;
const proj = geoEquirectangular().scale(K * 180 / Math.PI).translate([0, 0]);
const o = proj([lon0, lat0]); proj.translate([-o[0], -o[1]]);
const path = geoPath(proj);
const near = all.filter(f => { if (f === vn) return false; const b = path.bounds(f); return b[0][0] < 2100 && b[1][0] > -200 && b[0][1] < 1200 && b[1][1] > -200; });
const pt = (lon, lat) => proj([lon, lat]).map(v => +v.toFixed(1));
const out = { vn: path(vn), near: near.map(f => path(f)).join(' '), hoangSa: pt(112.0, 16.5), truongSa: pt(114.2, 10.0), hanoi: pt(105.85, 21.03) };
fs.writeFileSync('build/map.js', 'window.MAP=' + JSON.stringify(out) + ';');
console.log(path.bounds(vn), out.hoangSa, out.truongSa, out.hanoi);
