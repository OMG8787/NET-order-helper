"use strict";
// 啟動（綁定按鈕、讀網址參數）。載入順序（index.html）：core.js → job.js → comment.js → actions.js → settings.js → help.js → app.js；全部共用同一個全域範圍。
// ---------- 啟動 ----------
// 沒被接住的錯誤也顯示出來（以前按鈕出錯只會寫在主控台，看起來像「沒反應」）
window.addEventListener("error", (e) => toast("程式錯誤：" + esc(e.message || e.error), true, 15000));
window.addEventListener("unhandledrejection", (e) => e.reason?.gone || toast("程式錯誤：" + esc(e.reason?.message || e.reason), true, 15000));
// 上鎖中（version.py 的 CLOSED 有字，或查到新版還沒更新；server.py 會只送 #closedMask，並拒絕其他所有功能）：這裡不綁任何功能；
// 只留新版檢查，查到新版時更新畫面會蓋在遮罩上面，才收得到重新開放的版本。
function closedMode() {
  for (const t of ["dragover", "drop"]) window.addEventListener(t, (e) => e.preventDefault());  // 拖檔案進來不要被瀏覽器打開
  watchUpdate();
}
window.addEventListener("DOMContentLoaded", async () => {
  if ($("#closedMask")) return closedMode();
  // 使用者要求：PDF／ZIP／範本只認左上的拖放框；辨識結果區（#form）整塊都可以拖照片＝加入產樣照片
  setupDrop($("#drop"), uploadFiles);
  setupDrop($("#form"), formDrop);
  document.body.addEventListener("dragover", (e) => e.preventDefault());  // 不攔的話瀏覽器會直接打開檔案
  document.body.addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files.length) toast(DROP_HINT); });
  $("#btnPick").onclick = () => $("#filePick").click();
  $("#filePick").onchange = (e) => uploadFiles([...e.target.files]);
  $("#btnSettings").onclick = openSettings;
  // 夜間模式：存在這台電腦的瀏覽器設定（localStorage），下次開啟沿用
  const themeBtn = () => ($("#btnTheme").textContent = document.documentElement.classList.contains("dark") ? "☀ 白天" : "🌙 夜間");
  $("#btnTheme").onclick = () => {
    const dark = document.documentElement.classList.toggle("dark");
    localStorage.setItem("theme", dark ? "dark" : "light");
    themeBtn();
  };
  themeBtn();
  // 設定有未存的變更時關掉整個視窗也要提醒
  window.addEventListener("beforeunload", (e) => {
    if ($("#settingsDlg").open && S.settingsDirty?.()) { e.preventDefault(); e.returnValue = ""; }
  });
  $("#btnHelp").onclick = () => toggleHelper();
  $("#btnHelpClose").onclick = () => toggleHelper(false);
  document.addEventListener("click", (e) => {
    if (e.target.id === "btnPenguinDemo") demoPenguin();
    if (e.target.id === "btnTourStart" || e.target.id === "btnTourStart2") { toggleHelper(false); startTour(); }
    if (e.target.id === "btnWhatsNew" || e.target.id === "btnWhatsNew2") replayWhatsNew();
  });
  $("#btnOpenOut").onclick = () => post("/api/open-output");
  setupFeedback();
  $("#quotaChip").onclick = openSettings;
  setInterval(renderQuota, 60 * 1000);  // 倒數每分鐘更新
  setInterval(() => { if (!document.hidden && !$("#settingsDlg").open) loadState().catch(() => {}); }, 5 * 60 * 1000);  // 剩餘次數每 5 分鐘重抓
  $("#btnExtract").onclick = doExtract;
  $("#btnExport").onclick = doExport;
  $$("#tabs button").forEach((b) => (b.onclick = () => { S.tab = b.dataset.tab; renderTab(); }));
  setupCropDrawing();
  await loadState();
  const news = await checkWhatsNew();  // 剛更新完：先跳「更新完畢」並帶到設定頁逐項確認新功能
  watchUpdate();
  if (!S.settings.template_path) toast("第一次使用：請把 Excel 範本 (.xlsx) 拖到左上「把檔案拖到這裡」框。");
  const h = new URLSearchParams(location.hash.slice(1));
  if (h.get("tab")) S.tab = h.get("tab");
  if (h.get("job")) await openJob(h.get("job")).catch(() => {});
  if (h.has("settings")) openSettings();
  if (h.has("penguin")) demoPenguin(h.get("penguin"));
  if (h.has("tour")) startTour(+h.get("tour") || 0);
  if (!news && (h.has("help") || (!h.has("nohelp") && !hasAnyKey(S.settings)))) toggleHelper(true);
});
