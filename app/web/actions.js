"use strict";
// 反饋、AI 辨識／複檢／輸出等動作。載入順序（index.html）：core.js → job.js → comment.js → actions.js → settings.js → help.js → app.js；全部共用同一個全域範圍。
// ---------- 反饋：寫下問題＋截圖，存成 反饋\<時間>.md，可直接傳給管理程式的人 ----------
function setupFeedback() {
  const dlg = $("#fbDlg"), pics = [];
  const draw = () => {
    $("#fbPics").innerHTML = pics.map((src, i) => `<div><img src="${src}"><button class="small danger" data-i="${i}">✕</button></div>`).join("");
    $$("#fbPics button").forEach((b) => (b.onclick = () => { pics.splice(+b.dataset.i, 1); draw(); }));
  };
  const addFiles = (files) => [...files].filter((f) => f.type.startsWith("image/")).forEach((f) => {
    const r = new FileReader();
    r.onload = () => { pics.push(r.result); draw(); };
    r.readAsDataURL(f);
  });
  $("#btnFeedback").onclick = () => {
    $("#fbText").value = ""; pics.length = 0; draw();
    $("#fbJob").checked = !!S.job; $("#fbJob").disabled = !S.job;
    dlg.showModal(); $("#fbText").focus();
  };
  dlg.addEventListener("paste", (e) => addFiles([...(e.clipboardData?.files || [])]));
  $("#fbPick").onclick = () => $("#fbFile").click();
  $("#fbFile").onchange = (e) => { addFiles(e.target.files); e.target.value = ""; };
  $("#fbCancel").onclick = () => dlg.close();
  $("#fbOpen").onclick = () => post("/api/open-feedback");
  $("#fbSave").onclick = async () => {
    try {
      const r = await post("/api/feedback", { text: $("#fbText").value, kind: $("input[name=fbKind]:checked").value,
        job_id: $("#fbJob").checked && S.job ? S.job.id : "", images: pics });
      dlg.close();
      toast(`反饋已存好：${r.path}${r.images.length ? `（含 ${r.images.length} 張截圖）` : ""}。按「反饋」→「開啟反饋資料夾」可找到檔案，整個資料夾傳給管理程式的人即可。`, false, 10000);
    } catch (e) { toast(e.message, true); }
  };
}

// ---------- 動作 ----------
// 等待畫面示範：完全不連 AI、不花額度，照時間假裝跑完各步驟（約 20 秒）
// mode：空白＝有開複檢且有落差（4 格都走）；same＝兩次一樣（略過第 3 次）；fail＝複檢時額度用完；quick＝沒開複檢
function demoPenguin(mode = "") {
  const plan = { "": [["read", "辨識讀取", 6], ["check2", "第 2 次檢查", 6], ["check3", "第 3 次檢查", 6]],
    same: [["read", "辨識讀取", 6], ["check2", "第 2 次檢查", 6], ["check3", "第 3 次檢查", 0]],
    fail: [["read", "辨識讀取", 6], ["check2", "第 2 次檢查", -4], ["check3", "第 3 次檢查", 0]],
    quick: [["read", "辨識讀取", 8]] }[mode] || [];
  const notes = { read: "（示範）AI 正在讀 3 頁", check2: "（示範）再讀一次，跟第一次比對", check3: "（示範）有落差：尺碼・顏色・件數 1 項，重讀這幾頁" };
  const kp = keyedProvs(S.settings)[0];
  const demoModel = (kp && S.settings.models[kp]) || "gemini-2.5-flash";
  const total = plan.reduce((a, [, , sec]) => a + Math.abs(sec), 0), t0 = Date.now() / 1000;
  const progress = () => {
    let t = Date.now() / 1000 - t0, note = "", failed = false;
    const steps = plan.map(([id, label, sec]) => {
      if (failed) return { id, label, state: "skipped" };
      if (sec === 0) return { id, label, state: t >= 0 ? "skipped" : "pending" };  // 前一格做完才顯示「不需要」
      const d = Math.abs(sec);
      if (t < 0) return { id, label, state: "pending" };
      const st = t < d ? "running" : sec < 0 ? "failed" : "completed";
      if (st === "running") note = notes[id];
      if (st === "running" || st === "completed") return (t -= d, { id, label, state: st, model: demoModel + "（示範）" });
      if (st === "failed") { failed = true; note = "（示範）複檢沒有完成：今日額度用完"; }
      t -= d;
      return { id, label, state: st };
    });
    if (mode === "same" && steps[1].state === "completed") note = "（示範）兩次結果相同，不用第 3 次檢查";
    return { steps: [...steps, { id: "done", label: "完成", state: "pending" }], note, started: t0 };
  };
  return Penguin.run({ steps: plan.map(([id, label]) => ({ id, label })).concat([{ id: "done", label: "完成" }]), poll: progress,
    task: () => new Promise((r) => setTimeout(r, total * 1000 + 500)),
    // 停止、移到背景跟真的一樣可以按（示範只說明，不會真的在背景跑）
    stopLabel: (steps) => (steps.some((s) => s.id === "read" && s.state === "completed") ? "⏭ 停在這裡（用第 1 次結果）" : "■ 停止"),
    onStop: () => toast("（示範）真的處理時按「確定取消」，這次結果不會寫入、資料不變。"),
    onBackground: () => toast("（示範）真的處理時，等待畫面關掉、AI 在背景繼續跑：左下角顯示進度，相關欄位先鎖住，完成會跳通知。", false, 10000),
    onComplete: () => toast("示範結束（沒有使用 AI，也沒有改任何資料）。網址加 #penguin=same／fail／quick 可看其他情況。") });
}
// 等待畫面一開始的步驟（之後由伺服器 /progress 更新）：和 service.progress_steps 同一套
function aiSteps(kind) {
  const st = (id, label) => ({ id, label });
  const checks = [st("check2", "第 2 次檢查"), st("check3", "第 3 次檢查"), st("check4", "第 4 次檢查")];
  const steps = kind === "extract" ? [st("read", "辨識讀取"), ...(S.settings.verify_enabled ? checks : [])]
    : kind === "verify" ? checks
    : [st("read", { basic: "重讀基本資料", qty: "重讀尺碼・顏色・件數", size: "重讀尺寸", comment: "撰寫評語", acc: "讀取副料單" }[kind] || "AI 處理")];
  return [...steps, st("done", "完成")];
}
const KIND_LABEL = { extract: "AI 辨識", verify: "複檢", comment: "撰寫評語", acc: "讀取副料單", basic: "重讀基本資料", qty: "重讀尺碼・顏色・件數", size: "重讀尺寸" };
// opt：{ sub：副標, done(j)：完成後要做的事（前景、背景共用；有給才可以「移到背景」） }。
// 前景完成回傳 j；停止、失敗、移到背景回傳 undefined（背景完成時由 bgStart 呼叫 done）。
function aiTask(kind, path, body, opt = {}) {
  const id = S.job.id;
  if (BG.has(id)) { toast(`「${esc(BG.get(id).title)}」還在背景${esc(BG.get(id).label)}，完成後再試（同一份一次只能跑一個 AI 工作）`, true, 8000); return Promise.resolve(); }
  const title = S.job.data?.style_no || S.job.source || "這份工作";
  // 第 1 次辨識已讀完（進入複檢）＝停止時保留第 1 次結果；之前＝整次作廢（伺服器 cancel_run 用同一個判斷）
  const readDone = (steps) => kind === "extract" && steps.some((s) => s.id === "read" && s.state === "completed");
  return Penguin.run({ steps: aiSteps(kind), poll: `/api/jobs/${id}/progress`, task: () => post(path, body), sub: opt.sub,
    onError: (e) => toast(esc(e.message), true, 12000),
    stopLabel: (steps) => (readDone(steps) ? "⏭ 停在這裡（用第 1 次結果）" : "■ 停止"),
    onStop: () => cancelAi(id, kind),
    onBackground: opt.done && ((p, t0) => bgStart(id, kind, title, p, opt.done, t0)) })
    .then(async (j) => { if (j && opt.done) await opt.done(j); return j; });
}
// 伺服器作廢這一輪：還在等的 AI 回來後結果丟掉，不會再存檔
async function cancelAi(id, kind) {
  let r = {};
  try { r = await post(`/api/jobs/${id}/cancel`); } catch { /* 伺服器沒回也照樣結束等待 */ }
  if (r.kept && S.job?.id === id) {
    await afterAi(await api(`/api/jobs/${id}`));
    toast("已停在第 1 次辨識結果；複檢沒有做完，請對照文件手動檢查。", true, 10000);
  } else toast(`已停止。這次${KIND_LABEL[kind] || "AI 處理"}的結果不會寫入，可以直接重新按或換 AI 模型。`, false, 8000);
}
async function afterAi(j) {
  S.job = j.job;
  S.preview = j.preview;
  await loadState();
  renderJob();
}
const verifyMsg = () => S.job.verify?.status === "pending" ? "；⚠ 複檢尚未完成，請手動檢查文件" : S.job.verify ? `；已複檢${S.job.verify.fixed ? `，改正 ${S.job.verify.fixed} 項` : ""}` : "";
async function doExtract() {
  askNotify();
  const typeBefore = S.job.data.size_type || "";
  const j = await aiTask("extract", `/api/jobs/${S.job.id}/extract`, undefined, { done: (j) => extractDone(j, typeBefore) });
  if (j) notifyDone(S.job);  // 背景完成的由 bgStart 通知
}
async function extractDone(j, typeBefore) {
  await afterAi(j);
  typeChanged(typeBefore);
  const n = S.job.data.doubts?.length || 0, red = (S.job.data.doubts || []).filter((x) => x.level === "red").length;
  toast((n ? `辨識完成，有 ${n} 項存疑（${red ? `其中 ${red} 項紅色＝讀 4 次都不同，` : ""}黃色${red ? "／紅色" : ""}），請確認` : "辨識完成，請檢查各分頁")
    + verifyMsg(), S.job.verify?.status === "pending" || red > 0);
}
// 一起辨識（使用者 2026-12-07：一次拉入 3～5 個 PDF、逐個框選後一起跑，未辨識淺黃、跑完綠色）：
// 由舊到新依序打開每一份跑一般辨識（含複檢）；按停止或某一份失敗（多半額度用完）就停，剩下的維持淺黃色，之後可再按一次
async function doBatchExtract(jobs) {
  jobs = [...jobs].reverse();
  if (!jobs.length) return;
  if (!hasAnyKey(S.settings)) return toast("還沒填 API Key，請到「設定」填金鑰後再辨識。", true);
  if (!confirm(`要用 AI 依序辨識這 ${jobs.length} 份嗎？\n\n${jobs.map((j, i) => `${i + 1}. ${j.style_no || j.source}`).join("\n")}\n\n`
    + `每份約 30～90 秒${S.settings.verify_enabled ? "（有開複檢，會再多讀）" : ""}，會使用 AI 額度。截圖範圍請先調整好。\n中途按「停止」或某一份失敗就停在那裡，剩下的維持淺黃色。`)) return;
  askNotify();
  clearTimeout(saveTimer);
  if (S.job) await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
  const done = [];
  for (const [i, j] of jobs.entries()) {
    await openJob(j.id);
    // 一起辨識不能移到背景（下一份要接著在畫面上開）
    const r = await aiTask("extract", `/api/jobs/${j.id}/extract`, undefined, { sub: `一起辨識：第 ${i + 1}／${jobs.length} 份　${j.style_no || j.source}` });
    if (!r) break;
    await afterAi(r);
    notifyDone(S.job);
    done.push(S.job);
  }
  const doubts = done.reduce((a, x) => a + (x.data.doubts?.length || 0), 0);
  const red = done.reduce((a, x) => a + (x.data.doubts || []).filter((d) => d.level === "red").length, 0);
  const left = jobs.length - done.length;
  toast(`一起辨識：完成 ${done.length}／${jobs.length} 份${doubts ? `，共 ${doubts} 項存疑${red ? `（${red} 項紅色）` : ""}，請逐份確認` : ""}`
    + (left ? `；還有 ${left} 份沒辨識（淺黃色），可以再按一次「一起辨識」` : ""), left > 0 || red > 0, 12000);
}
async function doReextract(sec) {
  if (!confirm(`只重新辨識「${SECTION_NAMES[sec]}」這一頁？\n\n這一頁目前的內容（包含你手動改過的）會被 AI 新讀到的取代，其他分頁不動。會使用一次 AI 額度。`)) return;
  clearTimeout(saveTimer);
  await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
  await aiTask(sec, `/api/jobs/${S.job.id}/reextract`, { section: sec }, { done: async (j) => {
    await afterAi(j);
    toast(`「${SECTION_NAMES[sec]}」重新辨識完成，請對照 PDF 檢查`);
  } });
}
async function doVerify() {
  clearTimeout(saveTimer);
  await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
  await aiTask("verify", `/api/jobs/${S.job.id}/verify`, undefined, { done: verifyDone });
}
async function verifyDone(j) {
  await afterAi(j);
  toast(S.job.verify?.status === "pending" ? "複檢還是沒有完成：" + esc(S.job.verify.reason || "") : "複檢完成" + verifyMsg(), S.job.verify?.status === "pending");
}
async function doExport() {
  clearTimeout(saveTimer);
  await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
  const j = await busy("輸出 Excel 中…", () => post(`/api/jobs/${S.job.id}/export`));
  if (!j) return;
  S.job = j.job;
  renderJob();
  await loadState();
  const msg = [`已輸出：${esc(j.path.split(/[\\/]/).pop())}`, ...j.notes.map((n) => "・" + esc(n)), ...j.warnings.map((w) => "⚠ " + esc(w))].join("<br>");
  const t = toast(msg + `<br><button class="small" id="openNew">開啟檔案</button>`, false, 20000);
  $("#openNew", t).onclick = () => post("/api/open-file", { path: j.path });
}


// ---------- 辨識完成桌面通知（使用者 2026-12-15：「當完成辨識的時候桌面跳通知，"{單號}已經完成圖片辨識，請開始撰寫評語"」） ----------
// 用瀏覽器的 Notification（127.0.0.1 算安全來源，可以用）；第一次要使用者允許，所以在按「AI 辨識」時（使用者動作）先問
function askNotify() {
  if (S.settings?.notify_done !== false && "Notification" in window && Notification.permission === "default") {
    Notification.requestPermission().catch(() => {});
  }
}
async function notifyDone(job, test, text) {
  if (!test && S.settings?.notify_done === false) return;
  if (!("Notification" in window)) return test && toast("這個瀏覽器不支援桌面通知", true);
  if (Notification.permission === "default") await Notification.requestPermission().catch(() => {});
  if (Notification.permission !== "granted") {
    return test && toast("桌面通知被封鎖了：請按網址列（或視窗左上）的鎖頭圖示 →「通知」改成「允許」，再按一次「測試通知」。", true, 15000);
  }
  const n = new Notification("NET 製單助手", { body: text || `${job.data?.style_no || job.style_no || job.source || "這份工作"}已經完成圖片辨識，請開始撰寫評語`, tag: job.id || "test" });
  n.onclick = () => {  // 點通知：回到程式並打開那一份
    window.focus();
    if (job.id && S.job?.id !== job.id) openJob(job.id);
    n.close();
  };
}
// 辨識後依品名自動換了尺碼類型（service.auto_size_type）：提示一下
function typeChanged(before) {
  const now = S.job.data.size_type || "";
  if (now === before) return;
  const lb = S.settings.size_types?.[now]?.label || now;
  toast(`品名「${esc(S.job.data.product_name)}」→ 尺碼類型自動改用「${esc(lb)}」，跳碼表跟著換；不對的話到「基本資料」的尺碼類型改回來。`, false, 12000);
}

// ---------- 背景工作（使用者 2026-12-15：「移動到背景運作，然後鎖住相關欄位禁填，完成後要提醒。這樣就可以繼續操作，其他位置」） ----------
// {工作 ID: {kind, label, title, t0}}。同一份一次只能一個 AI 工作：伺服器 ACTIVE 以工作為單位，第二個會把第一個作廢。
const BG = new Map();
// 撰寫評語只鎖評語那一組（伺服器完成時重讀最新的工作、只寫這幾格，其他欄位照常可改）；其他種類會換掉整份資料＝整份鎖住、不存檔
const LOCK_PART = { comment: [".askBox", ".reminders", 'textarea[data-path="review.notice"]'] };
const bgLockAll = (id) => BG.has(id) && !LOCK_PART[BG.get(id).kind];
let bgTimer;
function bgStart(id, kind, title, p, done, t0) {
  askNotify();
  const t = { kind, title, label: KIND_LABEL[kind] || "AI 處理", t0: t0 || Date.now(), p };  // t0＝按下 AI 的時間（秒數接著算）
  BG.set(id, t);
  renderBg();
  bgLock();
  toast(`已移到背景：「${esc(title)}」${esc(t.label)}。完成前${LOCK_PART[kind] ? "評語那幾格" : "這一份"}不能改，可以先做別的事，完成會提醒你。`, false, 8000);
  const end = () => { if (BG.get(id) !== t) return false; BG.delete(id); renderBg(); return true; };  // 取消過的不處理
  p.then(async (j) => {
    if (!end()) return;
    if (S.job?.id === id) await done(j); else await loadState();
    bgLock();
    const what = kind === "extract" ? "辨識完成" : `${t.label}完成`;
    const msg = toast(`✔ 背景工作完成：「${esc(title)}」${what}${S.job?.id === id ? "" : ` <button class="small" data-bgopen="${id}">開啟</button>`}`, false, 20000);
    msg.classList.add("bgDone");
    notifyDone(j.job, false, kind === "extract" ? "" : `${title} ${what}，請檢查${kind === "comment" ? "注意事項" : "結果"}`);
  }, (e) => {
    if (!end()) return;
    bgRefresh(id);
    toast(`「${esc(title)}」背景${esc(t.label)}沒有完成：${esc(e.message)}`, true, 20000);
    notifyDone({ id }, false, `${title} ${t.label}沒有完成，請回到程式查看`);
  });
}
function renderBg() {
  let box = $("#bgTasks");
  if (!box) { box = document.createElement("div"); box.id = "bgTasks"; document.body.append(box); }
  const items = [...BG].filter(([, t]) => !t.fg);  // 叫回等待畫面的那一份不列
  box.hidden = !items.length;
  box.innerHTML = items.map(([id, t]) => `<div class="bgItem"><span class="bgSpin"></span><span><b>${esc(t.title)}</b> 背景${esc(t.label)}中 <span class="bgSec" data-t0="${t.t0}"></span></span>
    <button class="small" data-bgshow="${id}" title="打開這一份並叫回等待畫面（可以看進度、停止，或再移到背景）">開啟</button><button class="small danger" data-bgcancel="${id}">取消</button></div>`).join("");
  clearInterval(bgTimer);
  if (BG.size) bgTimer = setInterval(bgTick, 1000);
  bgTick();
}
function bgTick() { $$(".bgSec").forEach((el) => (el.textContent = `${Math.round((Date.now() - +el.dataset.t0) / 1000)} 秒`)); }
// 依目前開著的那一份上鎖（renderJob／renderTab 最後呼叫）
function bgLock() {
  $("#bgNote")?.remove();
  $$(".bgLocked").forEach((el) => el.classList.remove("bgLocked"));  // 截圖框、存疑區是固定元素，解鎖時要拿掉
  const t = S.job && BG.get(S.job.id);
  if (!$("#btnExtract")) return;
  $("#btnExtract").disabled = $("#btnExport").disabled = !!t;
  if (!t) return;
  const part = LOCK_PART[t.kind];
  const els = part ? part.flatMap((x) => $$(`#tab-comment ${x}`)) : [...$$("#form .tab"), $("#doubts"), $("#cropBtns"), $("#cropLayer")];
  els.filter(Boolean).forEach((el) => {
    el.classList.add("bgLocked");
    (el.matches("input,textarea,select,button") ? [el] : $$("input,textarea,select,button", el)).forEach((c) => (c.disabled = true));
  });
  $("#doubts").insertAdjacentHTML("beforebegin", `<div id="bgNote" class="bgNote">⏳ 背景${esc(t.label)}中（<span class="bgSec" data-t0="${t.t0}"></span>）：
    ${part ? "評語那一組（檢查筆記、產樣問題、改進區、注意事項）完成前不能改，其他欄位可以照常填" : "這一份完成前不能修改、輸出"}；可以先切到別份工作，完成會提醒你。
    <button class="small" data-bgshow="${S.job.id}">看進度</button> <button class="small danger" data-bgcancel="${S.job.id}">取消</button></div>`);
  bgTick();
}
// 背景工作的「開啟」（使用者 2026-12-15：「無法按下開啟」）：打開那一份、叫回等待畫面，秒數接著算；
// 完成、失敗照舊由 bgStart 處理（這裡只顯示進度），停止＝取消這次，移到背景＝再縮回左下角
async function bgShow(id) {
  const t = BG.get(id);
  if (!t || t.fg) return;
  // 等待畫面正開著另一份：先把那一份縮回背景（不然兩份的進度輪流寫進同一個畫面，一直閃）
  if (!Penguin.release()) return toast("目前的 AI 處理不能移到背景（一起辨識），請等它完成或停止後再開啟", true);
  if (S.job?.id !== id) await openJob(id);
  t.fg = true;
  renderBg();
  await Penguin.run({ steps: aiSteps(t.kind), poll: `/api/jobs/${id}/progress`, task: () => t.p, t0: t.t0, onError: () => {},
    onStop: async () => { if (BG.get(id) !== t) return; BG.delete(id); renderBg(); await cancelAi(id, t.kind); bgRefresh(id); },
    onBackground: () => { t.fg = false; renderBg(); } });
}
async function bgCancel(id) {
  const t = BG.get(id);
  if (!t || !confirm(`確定取消「${t.title}」的背景${t.label}？\n\n已送出的這次 AI 照樣會算額度，結果不會寫入。`)) return;
  BG.delete(id);
  renderBg();
  await cancelAi(id, t.kind);
  bgRefresh(id);
}
const bgRefresh = (id) => (S.job?.id === id ? renderJob() : bgLock());
document.addEventListener("click", (e) => {
  const o = e.target.closest("[data-bgopen]"), c = e.target.closest("[data-bgcancel]"), v = e.target.closest("[data-bgshow]");
  if (v) bgShow(v.dataset.bgshow);
  if (o) { o.closest(".bgDone")?.remove(); if (S.job?.id !== o.dataset.bgopen) openJob(o.dataset.bgopen); }
  if (c) bgCancel(c.dataset.bgcancel);
});
