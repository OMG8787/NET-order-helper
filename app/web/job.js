"use strict";
// 上傳、工作畫面、儲存、各分頁（基本資料／件數／尺寸／產樣與評語）。載入順序（index.html）：core.js → job.js → comment.js → actions.js → settings.js → help.js → app.js；全部共用同一個全域範圍。
// ---------- 上傳 ----------
// 拖入 PDF／圖片時詢問尺碼類型（大人／童裝／BABY）；檔名有寫類型就預先選好
function guessType(name) {
  const n = name.toUpperCase();
  if (n.includes("BABY") || n.includes("嬰")) return "baby";
  if (n.includes("童")) return "kid";
  if (n.includes("大人") || n.includes("大女") || n.includes("女裝") || n.includes("男裝")) return "adult";
  return "";
}
function askSizeType(fileName) {
  const types = Object.entries(S.settings.size_types || {});
  const guess = guessType(fileName);
  const dlg = $("#typeDlg");
  dlg.innerHTML = `<form method="dialog" class="typeForm"><h2>這份是哪一種尺碼？</h2>
    <p class="muted">${esc(fileName)}</p>
    <div class="typeBtns">${types.map(([k, v]) => `<button value="${k}" class="${k === guess ? "primary" : ""}">
      <b>${esc(v.label)}</b><small>${esc((v.sizes || []).join("、"))}</small></button>`).join("")}</div>
    ${guess ? `<p class="muted">已依檔名預先選「${esc(S.settings.size_types[guess].label)}」，確認後按該按鈕</p>` : ""}
    <div class="dlgbar"><button value="cancel">取消，不加入這個檔案</button></div></form>`;
  return new Promise((resolve) => {
    dlg.onclose = () => resolve(dlg.returnValue === "cancel" || !dlg.returnValue ? null : dlg.returnValue);
    dlg.returnValue = "";
    dlg.showModal();
  });
}
// 上傳一個檔：PDF／圖片先問尺碼類型；Excel＝設成範本。回傳新工作的 id（範本、略過、失敗＝null）
async function uploadOne(f) {
  let type = "";
  if (!/\.xls[xm]$/i.test(f.name)) {
    type = await askSizeType(f.name);
    if (!type) { toast(`已略過 ${esc(f.name)}`); return null; }
  }
  const res = await busy(`讀取 ${f.name}…`, () =>
    api(`/api/upload?name=${encodeURIComponent(f.name)}&type=${type}`, { method: "POST", body: f }));
  if (res?.template) toast(`已設定範本：${esc(res.template.split(/[\\/]/).pop())}`);
  return res?.job?.id || null;
}
async function uploadFiles(files) {
  // 一次拖多個檔（使用者 2026-12-07：一天 3～5 個 PDF 一次拉入、逐個框選後一起辨識）：全部加入、不自動辨識，
  // 先逐份調整截圖範圍，再按左邊日期旁的「一起辨識」（actions.js doBatchExtract）
  const many = files.filter((f) => !/\.xls[xm]$/i.test(f.name)).length > 1;
  const ids = [];
  for (const f of files) {
    const id = await uploadOne(f);
    await loadState();
    if (!id) continue;
    ids.push(id);
    if (many) continue;
    await openJob(id);
    if (S.settings.auto_extract && hasAnyKey(S.settings)) await doExtract();
    else if (!hasAnyKey(S.settings)) toast("還沒填 API Key，請手動輸入資料，或到「設定」填金鑰後按「AI 辨識」。");
  }
  if (!many || !ids.length) return;
  await openJob(ids[0]);
  toast(`已加入 ${ids.length} 份（左邊淺黃色＝還沒辨識）。逐份點開、調整左邊 PDF 上的截圖範圍後，按左邊日期旁的「▶ 一起辨識」依序辨識。`, false, 12000);
}
function setupDrop(el, handler) {
  el.addEventListener("dragover", (e) => { e.preventDefault(); e.stopPropagation(); el.classList.add("over"); });
  el.addEventListener("dragleave", (e) => { if (!el.contains(e.relatedTarget)) el.classList.remove("over"); });
  el.addEventListener("drop", (e) => { e.preventDefault(); e.stopPropagation(); el.classList.remove("over"); handler([...e.dataTransfer.files]); });
}

const DROP_HINT = "要辨識的 PDF／ZIP 或 Excel 範本，請拖到左上「把檔案拖到這裡」框；辨識結果區只收照片（加入產樣照片）。";
// 產樣照片上傳（產樣頁的照片框、整個辨識結果區拖入都走這裡）
async function addPhotos(files) {
  let n = 0;
  for (const f of files) {
    if (!f.type.startsWith("image/")) continue;
    const j = await busy(`上傳 ${f.name}…`, () => api(`/api/jobs/${S.job.id}/photo?name=${encodeURIComponent(f.name)}`, { method: "POST", body: f }));
    if (j) { S.job.photos = j.job.photos; n++; }
  }
  if (S.tab === "comment") renderTab();
  return n;
}
async function formDrop(files) {
  if (!S.job) return;
  const imgs = files.filter((f) => f.type.startsWith("image/"));
  if (!imgs.length) return toast(DROP_HINT);
  const n = await addPhotos(imgs);
  if (n) toast(`已加入 ${n} 張產樣照片${S.tab === "comment" ? "" : "（在「產樣與評語」頁下方）"}${files.length > imgs.length ? "；非圖片的檔案沒有加入，PDF 請拖到左上框" : ""}`);
}

// ---------- 工作畫面 ----------
function renderJob() {
  const j = S.job;
  $("#jobTitle").textContent = j.data.style_no ? `${j.data.style_no} ${j.data.product_name}` : j.source;
  const st = $("#jobStatus");
  st.textContent = j.status;
  st.className = "badge " + (j.status === "已輸出" ? "ok" : j.data.doubts?.length ? "warn" : "");
  renderPages();
  renderDoubts();
  renderTab();
  renderHelper();
  bgLock();
}

function renderPages() {
  const j = S.job;
  $("#pageTabs").innerHTML = j.pages.map((_, i) => `<button class="small ${i === S.page ? "on" : ""}" data-i="${i}">第${i + 1}頁</button>`).join("");
  $$("#pageTabs button").forEach((b) => (b.onclick = () => { S.page = +b.dataset.i; renderPages(); }));
  const labels = S.settings.template_map.images;
  $("#cropBtns").innerHTML = Object.keys(labels).map((k) =>
    `<button class="small ${S.cropKey === k ? "on" : ""}" data-k="${k}" style="border-color:${CROP_COLORS[k] || "#888"}">${esc(labels[k].label)}</button>`).join("");
  $$("#cropBtns button").forEach((b) => (b.onclick = () => {
    S.cropKey = S.cropKey === b.dataset.k ? null : b.dataset.k;
    if (S.cropKey) toast(`在左邊頁面上拖曳框出「${esc(labels[S.cropKey].label)}」範圍`, false, 3000);
    renderPages();
  }));
  const img = $("#pageImg");
  if (j.pages.length) {
    const rel = j.pages[S.page].split(/[\\/]/).slice(-2).join("/");
    img.src = `/jobfile/${j.id}/${rel}`;
  } else img.removeAttribute("src");
  $("#cropLayer").classList.toggle("drawing", !!S.cropKey);
  drawCrops();
}
function drawCrops() {
  const layer = $("#cropLayer");
  layer.querySelectorAll(".crop").forEach((e) => e.remove());
  const labels = S.settings.template_map.images;
  for (const [k, c] of Object.entries(S.job.crops || {})) {
    if (!c || c.page !== S.page) continue;
    const [x0, y0, x1, y1] = c.rect;
    const d = document.createElement("div");
    d.className = "crop";
    const col = CROP_COLORS[k] || "#888";
    Object.assign(d.style, { left: `${Math.min(x0, x1) * 100}%`, top: `${Math.min(y0, y1) * 100}%`,
      width: `${Math.abs(x1 - x0) * 100}%`, height: `${Math.abs(y1 - y0) * 100}%`, borderColor: col });
    d.innerHTML = `<span style="background:${col}">${esc(labels[k]?.label || k)}</span>`;
    layer.append(d);
  }
}
function setupCropDrawing() {
  const layer = $("#cropLayer");
  let start = null;
  const pos = (e) => { const r = layer.getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), Math.min(1, Math.max(0, (e.clientY - r.top) / r.height))]; };
  layer.addEventListener("mousedown", (e) => { if (!S.cropKey) return; start = pos(e); e.preventDefault(); });
  layer.addEventListener("mousemove", (e) => {
    if (!start) return;
    const p = pos(e);
    S.job.crops[S.cropKey] = { page: S.page, rect: [start[0], start[1], p[0], p[1]] };
    drawCrops();
  });
  window.addEventListener("mouseup", async () => {
    if (!start) return;
    start = null;
    const c = S.job.crops[S.cropKey];
    if (Math.abs(c.rect[2] - c.rect[0]) < 0.02 || Math.abs(c.rect[3] - c.rect[1]) < 0.02) return;
    S.cropKey = null;
    renderPages();
    await save({ crops: S.job.crops });
    toast("截圖範圍已更新");
  });
}

function renderDoubts() {
  const d = [...(S.job.data.doubts || [])].sort((a, b) => (b.level === "red") - (a.level === "red")), v = S.job.verify;  // 紅色排最前面
  const vbox = !v ? "" : v.status === "pending"
    ? `<div class="box vpending"><b>⚠ 尚未檢查完畢，需要手動檢查文件</b><div>${esc(v.reason || "複檢沒有跑完")}</div>
        <div class="row"><span class="muted">請對照左邊 PDF 逐項核對；額度恢復後也可以再跑一次複檢。</span><button class="small" id="btnReverify">重新複檢</button></div></div>`
    : "";
  // 使用者要求：存疑清單平常不展開（欄位已標黃色），按「查看」才顯示；複檢結果縮成同一行
  const vtext = v && v.status !== "pending" ? `✔ 已複檢：${v.diffs ? `兩次有 ${v.diffs} 項不同${v.fixed ? `，改正 ${v.fixed} 項` : ""}${v.unresolved ? `，${v.unresolved} 項三次都不同（黃色）` : ""}${v.red ? `，${v.red} 項四次都不同（紅色）` : ""}` : "兩次結果相同"}` : "";
  const nRed = d.filter((x) => x.level === "red").length;
  const line = d.length || vtext ? `<div class="dline">${vtext ? `<span class="vok" title="${esc(`${v.at || ""} ${String(v.model2 || "").split("，")[0]}`)}">${esc(vtext)}</span>` : ""}
      ${nRed ? `<span class="dcount red">⛔ ${nRed} 項讀 4 次都不同（欄位標紅色），一定要對照原稿</span>` : ""}
      ${d.length ? `<span class="dcount">⚠ AI 存疑 ${d.length} 項（欄位標黃色${nRed ? "／紅色" : ""}）</span><button class="small" id="btnDoubts">${S.doubtsOpen ? "收起" : "查看存疑點"}</button>` : ""}</div>` : "";
  $("#doubts").innerHTML = vbox + line + (d.length && S.doubtsOpen ? `<div class="box"><ul>${d.map((x) =>
    `<li class="${x.level === "red" ? "red" : ""}"><b>${x.level === "red" ? "⛔ " : ""}${esc(x.field)}</b>：${esc(x.reason)}</li>`).join("")}</ul></div>` : "");
  const b = $("#btnReverify");
  if (b) b.onclick = doVerify;
  const bd = $("#btnDoubts");
  if (bd) bd.onclick = () => { S.doubtsOpen = !S.doubtsOpen; renderDoubts(); };
}
const isDoubt = (...names) => (S.job.data.doubts || []).some((x) => names.some((n) => n && String(x.field).includes(n)));
// 欄位顏色：讀 4 次都不同＝紅色（level red），其他存疑＝黃色
const doubtCls = (...names) => {
  const hit = (S.job.data.doubts || []).filter((x) => names.some((n) => n && String(x.field).includes(n)));
  return !hit.length ? "" : hit.some((x) => x.level === "red") ? "doubt red" : "doubt";
};

// ---------- 儲存 ----------
let saveTimer = null;
function queueSave() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => save({ data: S.job.data, review: S.job.review, photos: S.job.photos }), 500);
}
async function save(patch) {
  if (bgLockAll(S.job.id)) return;  // 背景辨識中整份鎖住：不存，免得蓋掉 AI 寫回的結果
  try {
    const j = await post(`/api/jobs/${S.job.id}/save`, patch);
    S.job.crop_files = j.job.crop_files;
    S.preview = j.preview;
    renderPreviews();
    renderHelper();
    const item = S.jobs.find((x) => x.id === S.job.id);
    if (item && (item.style_no !== S.job.data.style_no)) { item.style_no = S.job.data.style_no; renderJobs(); }
  } catch (e) { toast("儲存失敗：" + esc(e.message), true); }
}
// 綁定：data-path="data.style_no" 之類
function bindInputs(root) {
  $$("[data-path]", root).forEach((el) => {
    el.addEventListener("input", () => {
      const path = el.dataset.path.split(".");
      let o = S.job;
      for (let i = 0; i < path.length - 1; i++) o = o[path[i]];
      const last = path[path.length - 1];
      if (el.type === "checkbox") o[last] = el.checked;
      else if (el.dataset.lines !== undefined) o[last] = el.value.split("\n").map((s) => s.trim()).filter(Boolean);
      else if (el.dataset.sv !== undefined) o[last] = parseSizeValues(el.value);
      else o[last] = el.value;
      queueSave();
    });
  });
}

// ---------- 分頁 ----------
function renderTab() {
  $$("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === S.tab));
  $$(".tab").forEach((t) => (t.hidden = t.id !== `tab-${S.tab}`));
  ({ basic: tabBasic, qty: tabQty, size: tabSize, comment: tabComment, log: tabLog })[S.tab]();
  // 只在基本資料／件數／尺寸分頁顯示：只重讀這一塊，其他分頁不動
  if (SECTION_NAMES[S.tab] && S.job.pages.length) {
    $(`#tab-${S.tab}`).insertAdjacentHTML("afterbegin", `<div class="reBar"><span class="muted">這一頁讀錯很多？</span>
      <button class="small" id="btnReextract">只重新辨識這一頁</button></div>`);
    $("#btnReextract").onclick = () => doReextract(S.tab);
  }
  bgLock();  // 這一份有背景 AI 工作：鎖住相關欄位（actions.js）
}
const SECTION_NAMES = { basic: "基本資料", qty: "尺碼・顏色・件數", size: "尺寸" };
const BASIC = [
  ["style_no", "貨號"], ["product_name", "品名／款型"], ["factory", "工廠"], ["sales", "業務"],
  ["delivery_date", "成衣交期"], ["confirm_date", "確定交期日"], ["order_qty", "訂單量 PCS"], ["market", "市場"],
  ["brand", "樣衣品牌"], ["sample_no", "樣品編號"], ["category", "類別"], ["maker", "製表者"], ["doc_date", "製表日期"],
  ["base_size", "基準尺碼"],
];
function tabBasic() {
  const d = S.job.data;
  const types = Object.entries(S.settings.size_types || {});
  $("#tab-basic").innerHTML = `
    <div class="grid"><label>尺碼類型</label><select data-path="data.size_type" id="sizeType">
      <option value="" ${d.size_type ? "" : "selected"}>（未選，當大人）</option>
      ${types.map(([k, v]) => `<option value="${k}" ${d.size_type === k ? "selected" : ""}>${esc(v.label)}（${esc((v.sizes || []).join("、"))}）</option>`).join("")}
      </select><span class="muted" style="grid-column:span 2">決定製單尺碼代碼、基準碼與尺寸表跳碼</span></div>
    <div class="grid" style="margin-top:6px">${BASIC.map(([k, l]) => `<label>${l}</label>
      <input data-path="data.${k}" value="${esc(d[k])}" class="${doubtCls(k, l, l.split("／")[0])}">`).join("")}</div>
    <h3>主料・副料</h3><textarea data-path="data.fabric" rows="4">${esc(d.fabric)}</textarea>
    <h3>通知單備註（一行一條）</h3><textarea data-path="data.remarks" data-lines rows="5">${esc((d.remarks || []).join("\n"))}</textarea>
    ${accHtml(d, S.job.review)}`;
  bindInputs($("#tab-basic"));
  bindAcc();
}

function tabQty() {
  const d = S.job.data;
  $("#tab-qty").innerHTML = `
    <p class="muted editHint">✎ 表格每一格都可以直接點進去修改（AI 讀錯時改這裡），改完自動存檔，下方件數會重算。</p>
    <h3>尺碼與下單比</h3>
    <table class="t"><tr><th>尺碼</th><th>下單比</th><th>劃掉／不生產</th><th></th></tr>
    ${d.sizes.map((s, i) => `<tr><td><input data-path="data.sizes.${i}.name" value="${esc(s.name)}"></td>
      <td><input data-path="data.sizes.${i}.ratio" value="${esc(s.ratio)}" class="${doubtCls("配比", "下單比", "尺碼")}"></td>
      <td><input type="checkbox" data-path="data.sizes.${i}.struck" ${s.struck ? "checked" : ""} style="width:auto"></td>
      <td><button class="small danger" data-del="sizes" data-i="${i}">刪</button></td></tr>`).join("")}
    </table><div class="row"><button class="small" data-add="sizes">＋ 尺碼</button></div>
    <h3>顏色</h3>
    <table class="t"><tr><th>色號</th><th>色名</th><th>數量</th><th>布卡色序</th><th></th></tr>
    ${d.colors.map((c, i) => `<tr><td><input data-path="data.colors.${i}.code" value="${esc(c.code)}"></td>
      <td><input data-path="data.colors.${i}.name" value="${esc(c.name)}"></td>
      <td><input data-path="data.colors.${i}.qty" value="${esc(c.qty)}" class="${doubtCls("顏色", "數量", c.code)}"></td>
      <td><input data-path="data.colors.${i}.swatch" value="${esc(c.swatch)}"></td>
      <td><button class="small danger" data-del="colors" data-i="${i}">刪</button></td></tr>`).join("")}
    </table><div class="row"><button class="small" data-add="colors">＋ 顏色</button></div>
    <h3>各色各碼件數（自動計算，寫入製單）</h3><div id="pvQty"></div>
    <p class="muted">規則：數量 × 單碼比 ÷ 總尺寸比，四捨五入到 ${S.settings.round_unit} 的倍數，尾差補到誤差最大的尺碼，使每色合計等於該色數量（設定頁可改進位單位）。</p>`;
  bindInputs($("#tab-qty"));
  bindAddDel($("#tab-qty"));
  renderPreviews();
}
function bindAddDel(root) {
  const blank = { sizes: { name: "", ratio: "1", struck: false }, colors: { code: "", name: "", qty: "", ratio: "", swatch: "" },
    measurements: { part: "", method: "", original: "", sample: "", updated: "", update_date: "", note: "", grade: "", size_values: [] } };
  $$("[data-add]", root).forEach((b) => (b.onclick = () => { S.job.data[b.dataset.add].push({ ...blank[b.dataset.add] }); queueSave(); renderTab(); }));
  $$("[data-del]", root).forEach((b) => (b.onclick = () => { S.job.data[b.dataset.del].splice(+b.dataset.i, 1); queueSave(); renderTab(); }));
}

// 通知單尺寸跳法：[{size, value}] ↔ 「90=13、100=13 1/2」
function fmtSizeValues(a) { return (a || []).map((x) => `${x.size}=${x.value}`).join("、"); }
function parseSizeValues(t) {
  return String(t || "").split(/[、，,;；]/).map((p) => p.split(/[=＝:：]/)).filter((p) => p.length === 2 && p[0].trim() && p[1].trim())
    .map(([size, value]) => ({ size: size.trim(), value: value.trim() }));
}

function tabSize() {
  const d = S.job.data;
  const cols = [["part", "部位"], ["method", "量法"], ["original", "原樣"], ["sample", "打樣（V＝同原樣）"], ["updated", "日期更新值"], ["update_date", "更新日期"], ["note", "備註"]];
  $("#tab-size").innerHTML = `
    <h3>通知單尺寸表（照 PDF 原樣核對）</h3>
    <table class="t"><tr>${cols.map(([, l]) => `<th>${l}</th>`).join("")}<th title="通知單「尺寸跳法」表各尺碼的值，格式：90=13、100=13 1/2。有填就照這裡推算其他尺碼，沒填才用設定頁跳碼表">PDF 尺寸跳法</th><th>規定尺寸</th><th></th></tr>
    ${d.measurements.map((m, i) => `<tr>${cols.map(([k]) => `<td><input class="${k === "part" || k === "method" || k === "note" ? "l" : ""} ${doubtCls(m.part)}" data-path="data.measurements.${i}.${k}" value="${esc(m[k])}"></td>`).join("")}
      <td><input class="l" data-sv data-path="data.measurements.${i}.size_values" value="${esc(fmtSizeValues(m.size_values))}" placeholder="90=13、100=13 1/2"></td>
      <td class="num" data-spec="${i}"></td><td><button class="small danger" data-del="measurements" data-i="${i}">刪</button></td></tr>`).join("")}
    </table><div class="row"><button class="small" data-add="measurements">＋ 部位</button>
    <span class="muted">規定尺寸＝打樣值；打樣是 V 就用原樣值。沒有任何數值的部位不會寫進 Excel。「PDF 尺寸跳法」有填的部位，其他尺碼照通知單的差值推算；沒填才用設定頁「尺碼類型」的跳碼表。</span></div>
    <h3>寫入「尺寸表」工作表的列（基準碼 ${esc(d.base_size || "M")}，其他碼用跳碼公式）</h3><div id="pvSize"></div>`;
  bindInputs($("#tab-size"));
  bindAddDel($("#tab-size"));
  renderPreviews();
}

function tabComment() {
  const d = S.job.data, r = S.job.review;
  // 部位清單由後端給（calc.has_value：有規定尺寸或只有日期更新值的都算，跟輸出的 Excel 一致）
  const sp = new Set(S.preview?.sample_parts || []);
  const parts = d.measurements.filter((m) => sp.has(m.part));
  $("#tab-comment").innerHTML = `
    <h3>產樣量測（寫入「產樣」工作表）</h3>
    <table class="t"><tr><th>部位</th><th>規定尺寸</th><th>產樣誤差（如 -1/4、+3/8、V）</th><th>更新尺寸列（如 修回、12 3/4）</th></tr>
    ${parts.map((m) => `<tr><td>${esc(m.part)}</td><td>${esc(S.preview.spec[m.part] || "")}</td>
      <td><input data-dev="${esc(m.part)}" value="${esc(r.deviations?.[m.part] || "")}"></td>
      <td><input data-upd="${esc(m.part)}" value="${esc(r.update_notes?.[m.part] || "")}" placeholder="${esc(m.updated || "")}"></td></tr>`).join("")}
    </table>
    ${remindersHtml(r)}
    ${commentAskHtml(r)}
    <div class="list"><h3>注意事項（一行一條）</h3>
    <textarea data-path="review.notice" data-lines>${esc((r.notice || []).join("\n"))}</textarea></div>
    ${S.settings.comment_blocks ? blocksHtml(r) : ""}
    <h3>產樣照片（依序放進產樣工作表；上一款的照片會清掉）</h3>
    <div class="photoDrop" id="photoDrop">把照片拖到這裡</div>
    <div class="photos">${(S.job.photos || []).map((p, i) => `<div><img src="/jobfile/${S.job.id}/photos/${encodeURIComponent(p.split(/[\\/]/).pop())}"><br>
      <button class="small primary" data-editphoto="${i}" title="擷取（把旁邊裁掉）、調整大小、加標註">✂ 擷取／編輯${editLabel(p)}</button>
      <button class="small danger" data-delphoto="${i}">移除</button></div>`).join("")}</div>`;
  bindInputs($("#tab-comment"));
  $$("[data-dev]").forEach((el) => el.addEventListener("input", () => { S.job.review.deviations[el.dataset.dev] = el.value; queueSave(); }));
  $$("[data-upd]").forEach((el) => el.addEventListener("input", () => { S.job.review.update_notes[el.dataset.upd] = el.value; queueSave(); }));
  bindCommentAsk();
  $("#btnComments").onclick = async () => {
    clearTimeout(saveTimer);
    await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
    // 跟辨識走同一套（使用者 2026-12-15：撰寫評語也要「移動到背景運作」「取消讀取」，招牌顯示哪個模型使用中）
    await aiTask("comment", `/api/jobs/${S.job.id}/comments`, undefined, { done: commentDone });
  };
  setupDrop($("#photoDrop"), addPhotos);
  $$("[data-delphoto]").forEach((b) => (b.onclick = () => { S.job.photos.splice(+b.dataset.delphoto, 1); queueSave(); renderTab(); }));
  $$("[data-editphoto]").forEach((b) => (b.onclick = async () => {  // 使用者 2026-12-22：照片拍太遠時擷取小一點（comment.js editJobImage）
    const i = +b.dataset.editphoto, p = await editJobImage(S.job.photos[i], "photo", "crop");
    if (!p) return;
    S.job.photos[i] = p;
    clearTimeout(saveTimer);
    await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });  // 立刻存：伺服器已把新照片加在最後，沒存到 Excel 會多一張
    renderTab();
  }));
  bindReminders();
  if (S.settings.comment_blocks) bindBlocks();
}

