// Nút nổi trên TikTok: gom các link video đang hiện trên trang (Yêu thích / Đã lưu / kênh) rồi gửi cho background.
(function () {
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;right:12px;bottom:12px;z-index:99999;background:#a50e25;color:#fff;padding:10px 12px;border-radius:12px;font:13px system-ui;box-shadow:0 2px 10px #0006;max-width:260px";
  box.innerHTML = '<button id="tvv-go" style="background:#fff;color:#a50e25;border:0;border-radius:8px;padding:6px 10px;font-weight:700;cursor:pointer">🧧 Lưu cả trang vào Kho</button><div id="tvv-msg" style="margin-top:6px">Cuộn xuống để TikTok tải hết video rồi bấm.</div>';
  document.body.appendChild(box);
  const msg = (t) => (document.getElementById("tvv-msg").textContent = t);
  document.getElementById("tvv-go").onclick = () => {
    const links = [...new Set([...document.querySelectorAll('a[href*="/video/"]')].map((a) => a.href.split("?")[0]))];
    if (!links.length) return msg("Không thấy video nào trên trang này.");
    msg(`Đang gửi ${links.length} video…`);
    chrome.runtime.sendMessage({ type: "luu", links });
  };
  chrome.runtime.onMessage.addListener((m) => { if (m.type === "tien-do") msg(m.text); });
})();
