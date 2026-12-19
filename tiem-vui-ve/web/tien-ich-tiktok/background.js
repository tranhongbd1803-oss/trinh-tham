// Với mỗi link video: mở trang bằng phiên đăng nhập của anh, lấy địa chỉ file video, tải về, đẩy lên Kho.
async function cfg() { return chrome.storage.local.get(["url", "pw"]); }

async function layLinkFile(pageUrl) {
  const html = await (await fetch(pageUrl, { credentials: "include" })).text();
  const m = html.match(/<script id="__UNIVERSAL_DATA_FOR_HYDRATION__"[^>]*>(.*?)<\/script>/s);
  if (!m) throw new Error("không đọc được trang");
  const data = JSON.parse(m[1]);
  const item = data?.["__DEFAULT_SCOPE__"]?.["webapp.video-detail"]?.itemInfo?.itemStruct;
  const v = item?.video;
  const url = v?.playAddr || v?.downloadAddr || v?.bitrateInfo?.[0]?.PlayAddr?.UrlList?.[0];
  if (!url) throw new Error("không thấy link file");
  return { url, title: (item.desc || "video").slice(0, 100) };
}

async function luuMot(pageUrl, c) {
  const { url, title } = await layLinkFile(pageUrl);
  const f = await fetch(url, { credentials: "include", headers: {} });
  if (!f.ok) throw new Error("tải file lỗi " + f.status);
  const blob = await f.blob();
  const r = await fetch(c.url + "/api/videos", {
    method: "POST",
    headers: { authorization: "Bearer " + c.pw, "x-title": encodeURIComponent(title), "x-source-url": pageUrl },
    body: blob,
  });
  if (!r.ok) throw new Error("đẩy lên Kho lỗi " + r.status);
  return (await r.json()).trung ? "trung" : "moi";
}

chrome.runtime.onMessage.addListener((m, sender) => {
  if (m.type !== "luu") return;
  (async () => {
    const c = await cfg();
    const say = (t) => chrome.tabs.sendMessage(sender.tab.id, { type: "tien-do", text: t });
    if (!c.url || !c.pw) return say("Chưa cài địa chỉ/mật khẩu: bấm biểu tượng tiện ích để nhập.");
    let ok = 0, trung = 0, loi = 0;
    for (let i = 0; i < m.links.length; i++) {
      try { (await luuMot(m.links[i], c)) === "trung" ? trung++ : ok++; } catch (e) { loi++; console.warn(m.links[i], e); }
      say(`${i + 1}/${m.links.length} — mới ${ok}, trùng ${trung}, lỗi ${loi}`);
      await new Promise((r) => setTimeout(r, 1500));
    }
    say(`Xong: mới ${ok}, trùng ${trung}, lỗi ${loi}`);
  })();
});
