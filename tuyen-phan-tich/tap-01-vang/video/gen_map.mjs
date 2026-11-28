// Vẽ sẵn đường viền bản đồ thành chuỗi SVG, khớp với ảnh nền vệ tinh cắt trong build_bg.py
// (phép chiếu trụ đều; mỗi bản đồ khai báo trong maps.json: kinh độ mép trái, vĩ độ mép trên, số vĩ độ phủ 1080px).
import fs from 'fs';
import { geoEquirectangular, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';
const topo = JSON.parse(fs.readFileSync('node_modules/world-atlas/countries-50m.json'));
const all = feature(topo, topo.objects.countries).features;
const maps = JSON.parse(fs.readFileSync('maps.json'));
const out = {};
for (const [k, m] of Object.entries(maps)) {
  const K = 1080 / m.latSpan;
  const proj = geoEquirectangular().scale(K * 180 / Math.PI).translate([0, 0]).clipExtent([[-50, -50], [1970, 1130]]);
  const o = proj([m.lon0, m.latTop]); proj.translate([-o[0], -o[1]]);
  const path = geoPath(proj);
  const t = all.find(f => f.properties.name === m.target);
  const near = all.filter(f => f !== t).map(f => path(f)).filter(Boolean);
  const pt = (lon, lat) => proj([lon, lat]).map(v => +v.toFixed(1));
  out[k] = { target: path(t), near: near.join(' '), pt: { hoangSa: pt(112.0, 16.5), truongSa: pt(114.2, 10.0), hanoi: pt(105.85, 21.03), moscow: pt(37.62, 55.75), berlin: pt(13.4, 52.52), dc: pt(-77.04, 38.9) } };
  console.log(k, path.bounds(t).map(b => b.map(Math.round)));
}
const v = out.vn;
fs.writeFileSync('build/map.js', 'window.MAPS=' + JSON.stringify(out) + ';window.MAP=' + JSON.stringify({ vn: v.target, near: v.near, hoangSa: v.pt.hoangSa, truongSa: v.pt.truongSa, hanoi: v.pt.hanoi }) + ';');
