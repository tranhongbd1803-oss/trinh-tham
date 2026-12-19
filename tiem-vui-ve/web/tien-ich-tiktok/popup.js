chrome.storage.local.get(["url","pw"], (d) => { u.value = d.url || ""; p.value = d.pw || ""; });
s.onclick = () => chrome.storage.local.set({ url: u.value.trim().replace(/\/$/, ""), pw: p.value }, () => (m.textContent = "Đã lưu"));
