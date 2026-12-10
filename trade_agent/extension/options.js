const $ = (id) => document.getElementById(id);
chrome.storage.local.get({ token: "", bridge: "http://127.0.0.1:8766" }).then((c) => {
  $("token").value = c.token; $("bridge").value = c.bridge;
});
$("save").onclick = async () => {
  await chrome.storage.local.set({ token: $("token").value.trim(), bridge: $("bridge").value.trim() });
  $("msg").textContent = "已保存";
};
