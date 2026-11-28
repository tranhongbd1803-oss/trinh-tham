// Vẽ sẵn đường viền bản đồ thành chuỗi SVG để trang dựng hình không cần tải thư viện.
import fs from 'fs';
import { geoMercator, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';
const topo = JSON.parse(fs.readFileSync('node_modules/world-atlas/countries-50m.json'));
const all = feature(topo, topo.objects.countries).features;
const vn = all.find(f => f.properties.name === 'Vietnam');
const W = 760, H = 980;
const proj = geoMercator().fitExtent([[70, 40], [W - 190, H - 40]], vn);
const path = geoPath(proj);
const near = all.filter(f => f !== vn && path.bounds(f)[0][0] < W + 400 && path.bounds(f)[1][0] > -400 && path.bounds(f)[0][1] < H + 300 && path.bounds(f)[1][1] > -300);
const pt = (lon, lat) => proj([lon, lat]).map(v => +v.toFixed(1));
const out = { w: W, h: H, vn: path(vn), near: near.map(f => path(f)).join(' '), hoangSa: pt(112.0, 16.5), truongSa: pt(114.2, 10.0), hanoi: pt(105.85, 21.03), hcm: pt(106.7, 10.78) };
fs.writeFileSync('build/map.js', 'window.MAP=' + JSON.stringify(out) + ';');
console.log(near.length, 'neighbours', out.hoangSa, out.truongSa, out.vn.length);
