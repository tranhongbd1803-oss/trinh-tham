// Tiệm Vui Vẻ Studio — Worker: kho video (R2), danh sách (D1), hàng chờ sản phẩm.
const J = (o, s = 200, h = {}) => new Response(JSON.stringify(o), { status: s, headers: { "content-type": "application/json", ...h } });
const CORS = {
  "access-control-allow-origin": "*",
  "access-control-allow-headers": "authorization,content-type,x-title,x-source-url",
  "access-control-allow-methods": "GET,POST,PATCH,DELETE,OPTIONS",
};
const uid = () => crypto.randomUUID().replace(/-/g, "").slice(0, 16);

async function sign(pw) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const s = await crypto.subtle.sign("HMAC", k, new TextEncoder().encode("tvv-session"));
  return [...new Uint8Array(s)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
function eq(a, b) { if (a.length !== b.length) return false; let r = 0; for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i); return r === 0; }

async function authed(req, env) {
  if (!env.APP_PASSWORD) return false;
  const auth = req.headers.get("authorization") || "";
  if (auth.startsWith("Bearer ") && eq(auth.slice(7), env.APP_PASSWORD)) return true;
  const ck = (req.headers.get("cookie") || "").match(/(?:^|; )tvv=([a-f0-9]+)/);
  return !!ck && eq(ck[1], await sign(env.APP_PASSWORD));
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const p = url.pathname;
    if (!p.startsWith("/api/")) return env.ASSETS.fetch(req);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    try {
      const r = await route(req, env, url, p);
      const h = new Headers(r.headers); for (const [k, v] of Object.entries(CORS)) h.set(k, v);
      return new Response(r.body, { status: r.status, headers: h });
    } catch (e) {
      return J({ loi: String(e.message || e) }, 500, CORS);
    }
  },
};

async function route(req, env, url, p) {
  const m = req.method;
  if (p === "/api/login" && m === "POST") {
    const { matkhau } = await req.json().catch(() => ({}));
    if (!env.APP_PASSWORD || !matkhau || !eq(matkhau, env.APP_PASSWORD)) return J({ loi: "Sai mật khẩu" }, 401);
    return J({ ok: true }, 200, { "set-cookie": `tvv=${await sign(env.APP_PASSWORD)}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=2592000` });
  }
  if (!(await authed(req, env))) return J({ loi: "Chưa đăng nhập" }, 401);

  if (p === "/api/ping") return J({ ok: true });

  // ---- KHO VIDEO ----
  if (p === "/api/videos" && m === "GET") {
    const { results } = await env.DB.prepare("SELECT id,title,source_url,size,created_at,info FROM videos ORDER BY created_at DESC LIMIT 1000").all();
    return J(results);
  }
  if (p === "/api/videos" && m === "POST") {
    const src = req.headers.get("x-source-url") || "";
    const title = decodeURIComponent(req.headers.get("x-title") || "") || "video";
    if (src) {
      const ex = await env.DB.prepare("SELECT id FROM videos WHERE source_url=?").bind(src).first();
      if (ex) return J({ id: ex.id, trung: true });
    }
    const id = uid(), key = `v/${id}.mp4`;
    const obj = await env.KHO.put(key, req.body, { httpMetadata: { contentType: "video/mp4" } });
    await env.DB.prepare("INSERT INTO videos(id,title,source_url,r2_key,size,created_at) VALUES(?,?,?,?,?,?)")
      .bind(id, title.slice(0, 200), src, key, obj.size, Date.now()).run();
    return J({ id, size: obj.size });
  }
  let mm;
  if ((mm = p.match(/^\/api\/videos\/([a-f0-9]+)$/))) {
    const id = mm[1];
    if (m === "GET") {
      const v = await env.DB.prepare("SELECT r2_key FROM videos WHERE id=?").bind(id).first();
      if (!v) return J({ loi: "Không thấy" }, 404);
      const range = req.headers.get("range");
      let opt; let start = 0, end;
      if (range) {
        const r = range.match(/bytes=(\d*)-(\d*)/);
        if (r) { const head = await env.KHO.head(v.r2_key); const size = head.size;
          if (r[1] === "") { start = Math.max(0, size - Number(r[2])); end = size - 1; } else { start = Number(r[1]); end = r[2] ? Math.min(Number(r[2]), size - 1) : size - 1; }
          opt = { range: { offset: start, length: end - start + 1 } };
          const o = await env.KHO.get(v.r2_key, opt);
          return new Response(o.body, { status: 206, headers: { "content-type": "video/mp4", "accept-ranges": "bytes", "content-range": `bytes ${start}-${end}/${size}`, "content-length": String(end - start + 1) } });
        }
      }
      const o = await env.KHO.get(v.r2_key);
      return new Response(o.body, { headers: { "content-type": "video/mp4", "accept-ranges": "bytes", "content-length": String(o.size) } });
    }
    if (m === "DELETE") {
      const v = await env.DB.prepare("SELECT r2_key FROM videos WHERE id=?").bind(id).first();
      if (v) await env.KHO.delete(v.r2_key);
      await env.DB.batch([env.DB.prepare("DELETE FROM items WHERE video_id=?").bind(id), env.DB.prepare("DELETE FROM videos WHERE id=?").bind(id)]);
      return J({ ok: true });
    }
  }

  // ---- PHÂN LOẠI (máy dựng chạy) ----
  if (p === "/api/analyze/next" && m === "GET") {
    const now = Date.now();
    const v = await env.DB.prepare("UPDATE videos SET an_at=? WHERE id=(SELECT id FROM videos WHERE info IS NULL AND (an_at IS NULL OR an_at<?) ORDER BY created_at LIMIT 1) RETURNING id").bind(now, now - 10 * 60 * 1000).first();
    return J({ video: v || null });
  }
  if ((mm = p.match(/^\/api\/videos\/([a-f0-9]+)\/info$/)) && m === "POST") {
    const info = await req.text();
    if (info.length > 4000) return J({ loi: "info quá dài" }, 400);
    await env.DB.prepare("UPDATE videos SET info=? WHERE id=?").bind(info, mm[1]).run();
    return J({ ok: true });
  }
  // ---- LINK TIKTOK (chia sẻ từ điện thoại) ----
  if (p === "/api/links" && m === "POST") {
    const { text = "" } = await req.json();
    const urls = [...new Set((text.match(/https?:\/\/[^\s"'<>]*tiktok\.com[^\s"'<>]*/gi) || []).map((u) => u.replace(/[.,)]+$/, "")))];
    if (!urls.length) return J({ loi: "Không thấy link TikTok" }, 400);
    let them = 0;
    for (const u of urls) { const r = await env.DB.prepare("INSERT OR IGNORE INTO links(id,url,created_at) VALUES(?,?,?)").bind(uid(), u, Date.now()).run(); them += r.meta.changes || 0; }
    return J({ them, tong: urls.length });
  }
  if (p === "/api/links" && m === "GET") {
    const { results } = await env.DB.prepare("SELECT id,url,status,error,video_id FROM links ORDER BY created_at DESC LIMIT 200").all();
    return J(results);
  }
  if (p === "/api/links/next" && m === "GET") {
    const l = await env.DB.prepare("UPDATE links SET status='dang-tai' WHERE id=(SELECT id FROM links WHERE status='moi' ORDER BY created_at LIMIT 1) RETURNING id,url").first();
    return J({ link: l || null });
  }
  if ((mm = p.match(/^\/api\/links\/([a-f0-9]+)$/)) && m === "PATCH") {
    const b = await req.json();
    await env.DB.prepare("UPDATE links SET status=?, error=?, video_id=? WHERE id=?").bind(b.status === "xong" ? "xong" : "loi", String(b.error || "").slice(0, 300), b.video_id || null, mm[1]).run();
    return J({ ok: true });
  }

  // ---- MÁY DỰNG (agent) ----
  if (p === "/api/render/next" && m === "GET") {
    const now = Date.now();
    const job = await env.DB.prepare(
      `UPDATE products SET status='dang-dung', claimed_at=?, error=NULL WHERE id=(
         SELECT id FROM products WHERE status='cho-dung' OR (status='dang-dung' AND claimed_at < ?) ORDER BY created_at LIMIT 1
       ) RETURNING id,name`).bind(now, now - 45 * 60 * 1000).first();
    if (!job) return J({ job: null });
    const { results } = await env.DB.prepare("SELECT i.video_id,v.title FROM items i JOIN videos v ON v.id=i.video_id WHERE i.product_id=? ORDER BY i.pos").bind(job.id).all();
    return J({ job: { id: job.id, name: job.name, clips: results } });
  }
  if ((mm = p.match(/^\/api\/products\/([a-f0-9]+)\/ket-qua$/))) {
    if (m === "POST") {
      const key = `r/${mm[1]}.mp4`;
      await env.KHO.put(key, req.body, { httpMetadata: { contentType: "video/mp4" } });
      const cap = decodeURIComponent(req.headers.get("x-caption") || "").slice(0, 2000);
      await env.DB.prepare("UPDATE products SET status='xong', result_key=?, caption=?, error=NULL WHERE id=?").bind(key, cap, mm[1]).run();
      return J({ ok: true });
    }
    if (m === "GET") {
      const r = await env.DB.prepare("SELECT result_key FROM products WHERE id=?").bind(mm[1]).first();
      if (!r || !r.result_key) return J({ loi: "Chưa có video" }, 404);
      const o = await env.KHO.get(r.result_key);
      return new Response(o.body, { headers: { "content-type": "video/mp4", "content-length": String(o.size), "content-disposition": `inline; filename="tiem-vui-ve-${mm[1]}.mp4"` } });
    }
  }
  if ((mm = p.match(/^\/api\/products\/([a-f0-9]+)\/loi$/)) && m === "POST") {
    const { loi = "" } = await req.json().catch(() => ({}));
    await env.DB.prepare("UPDATE products SET status='loi', error=? WHERE id=?").bind(String(loi).slice(0, 500), mm[1]).run();
    return J({ ok: true });
  }

  // ---- HÀNG CHỜ / SẢN PHẨM ----
  if (p === "/api/products" && m === "GET") {
    const { results } = await env.DB.prepare("SELECT id,name,status,created_at,caption,error,(result_key IS NOT NULL) AS co_video FROM products ORDER BY created_at DESC").all();
    const { results: its } = await env.DB.prepare("SELECT i.product_id,i.video_id,i.pos,v.title FROM items i JOIN videos v ON v.id=i.video_id ORDER BY i.pos").all();
    return J(results.map((pr) => ({ ...pr, clips: its.filter((x) => x.product_id === pr.id) })));
  }
  if (p === "/api/products" && m === "POST") {
    const { ten, video_ids = [] } = await req.json();
    if (!ten || !ten.trim()) return J({ loi: "Thiếu tên sản phẩm" }, 400);
    const id = uid();
    const st = [env.DB.prepare("INSERT INTO products(id,name,created_at) VALUES(?,?,?)").bind(id, ten.trim().slice(0, 120), Date.now())];
    video_ids.forEach((v, i) => st.push(env.DB.prepare("INSERT OR IGNORE INTO items(product_id,video_id,pos) VALUES(?,?,?)").bind(id, v, i)));
    await env.DB.batch(st);
    return J({ id });
  }
  if ((mm = p.match(/^\/api\/products\/([a-f0-9]+)$/))) {
    const id = mm[1];
    if (m === "PATCH") {
      const b = await req.json(); const st = [];
      if (b.ten) st.push(env.DB.prepare("UPDATE products SET name=? WHERE id=?").bind(String(b.ten).slice(0, 120), id));
      if (b.trang_thai && ["nhap", "cho-dung", "dang-dung", "xong", "loi"].includes(b.trang_thai)) st.push(env.DB.prepare("UPDATE products SET status=? WHERE id=?").bind(b.trang_thai, id));
      if (Array.isArray(b.video_ids)) { // đặt lại toàn bộ danh sách + thứ tự
        st.push(env.DB.prepare("DELETE FROM items WHERE product_id=?").bind(id));
        b.video_ids.forEach((v, i) => st.push(env.DB.prepare("INSERT OR IGNORE INTO items(product_id,video_id,pos) VALUES(?,?,?)").bind(id, v, i)));
      }
      if (st.length) await env.DB.batch(st);
      return J({ ok: true });
    }
    if (m === "DELETE") {
      await env.DB.batch([env.DB.prepare("DELETE FROM items WHERE product_id=?").bind(id), env.DB.prepare("DELETE FROM products WHERE id=?").bind(id)]);
      return J({ ok: true });
    }
  }
  if ((mm = p.match(/^\/api\/products\/([a-f0-9]+)\/them$/)) && m === "POST") {
    const { video_ids = [] } = await req.json();
    const row = await env.DB.prepare("SELECT COALESCE(MAX(pos),-1) AS mx FROM items WHERE product_id=?").bind(mm[1]).first();
    await env.DB.batch(video_ids.map((v, i) => env.DB.prepare("INSERT OR IGNORE INTO items(product_id,video_id,pos) VALUES(?,?,?)").bind(mm[1], v, row.mx + 1 + i)));
    return J({ ok: true });
  }
  return J({ loi: "Không có đường dẫn này" }, 404);
}
