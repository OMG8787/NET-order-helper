"use strict";
// 改進事項（圖＋紅字，資料鍵 reminders，舊名加強提醒）、評語圖文說明。載入順序（index.html）：core.js → job.js → comment.js → actions.js → settings.js → help.js → app.js；全部共用同一個全域範圍。
// ---------- 改進區（舊名改進圖、加強提醒）：一區多圖，每張圖可有自己的說明，另有整區說明（右側或下方）；寫進產樣改進事項區（最後一張產樣照片下方、注意事項上方） ----------
// 每區 {text: 整區說明, text_pos: right／below, color: red／black／blue, cell, ai, images: [{src: 原圖, image: 實際放進 Excel 的圖（編輯過＝標註後的圖）, marks, width, text: 這張圖的說明}]}
// 使用者 2026-12-08：「改進事項我希望同一格中可以放不只一張照片」；2026-12-09：「改進圖1可以改成改進區1…可以針對圖一放文字在右方或是下方／
// 圖一+圖二然後右方一起說明／下方圖一(文)+圖二(文)…自由搭配…可以選文的位置跟顏色」。Excel 裡圖由左往右並排，排不下換下一排；圖說明在該圖正下方
const REMIND_COLORS = [["red", "紅"], ["black", "黑"], ["blue", "藍"]];  // Excel 色碼在 defaults.IMPROVE_COLORS
const blockUrl = (p) => `/jobfile/${S.job.id}/blocks/${encodeURIComponent(String(p).split(/[\\/]/).pop())}`;
const markCount = (m) => (m.marks || []).filter((x) => x.t !== "erase").length;  // 橡皮擦的筆跡不算標註
// ---------- 共用：編輯工作裡任何一張圖（擷取／大小／標註；產樣照片、副料圖片、圖文說明用） ----------
// 使用者 2026-12-22：「只要使用圖片都要可以修改或是後製」。review.img_edits[編輯後的檔名]＝{src: 原圖路徑, marks, crop, scale}：
// 再編輯時從原圖重做（擷取範圍與標記都能再改）；全部拿掉＝用回原圖。改進區沿用自己的 src／marks（再加 crop／scale）。
const imgName = (p) => String(p || "").split(/[\\/]/).pop();
const jobImgUrl = (p) => `/jobfile/${S.job.id}/${String(p).split(/[\\/]/).slice(-2)[0] === "photos" ? "photos" : "blocks"}/${encodeURIComponent(imgName(p))}`;
async function editJobImage(cur, kind, tool) {
  const reg = (S.job.review.img_edits ||= {}), e = reg[imgName(cur)] || { src: cur };
  const res = await ImgEdit.open(jobImgUrl(e.src), e.marks || [], { crop: e.crop, scale: e.scale, tool });
  if (!res) return null;
  if (!res.marks.length && !res.crop && res.scale === 100) return e.src;  // 沒擷取、沒標註、沒縮小＝用回原圖
  const name = `${imgName(e.src).replace(/\.[^.]+$/, "").replace(/^(\d+_)+/, "")}_編輯.jpg`;
  const url = `/api/jobs/${S.job.id}/${kind === "photo" ? "photo" : "blockimg"}?name=${encodeURIComponent(name)}`;
  const j = await busy("存編輯後的圖…", () => api(url, { method: "POST", body: res.blob }));
  if (!j) return null;
  const path = kind === "photo" ? j.job.photos[j.job.photos.length - 1] : j.path;  // 照片：伺服器加在最後，呼叫端換回原位置
  reg[imgName(path)] = { src: e.src, marks: res.marks, crop: res.crop, scale: res.scale };
  return path;
}
const editLabel = (p) => (S.job.review.img_edits?.[imgName(p)] ? "（已編輯）" : "");
// ---------- 改進區逐行顏色 ----------
// 使用者 2026-12-22：「改進事項的文字可以有不同顏色嗎…可能我這一行要紅色 這一行黑色」。line_colors＝{這一行的文字: red／black／blue}，
// 沒選的行用整區的「文字顏色」；Excel 一行一格，各格照自己的顏色（excel_fill._place_improve_items）
const LINE_CSS = { red: "#d92d20", black: "#111111", blue: "#1e66f5" };
const remindLines = (b) => [...new Set([...(b.images || []).flatMap((m) => String(m.text || "").split("\n")), ...String(b.text || "").split("\n")]
  .map((x) => x.trim()).filter(Boolean))];
// 同一行裡部分文字的顏色（使用者 2026-12-22：「請幫我完成某段文字可修改顏色的功能」）：line_segs＝{這一行的文字: [[起, 迄, 顏色]…]}
// （字元位置以去掉頭尾空白的那一行算；行的文字改了就對不上、那一行回到整行顏色）。Excel 用儲存格多色文字（xlhelp._place_item）。
function segRuns(len, base, segs) {  // → [[起, 迄, 顏色]…] 連續同色合併，涵蓋整行
  const a = Array(len).fill(base);
  (segs || []).forEach(([s, e, c]) => { for (let i = Math.max(0, s); i < Math.min(len, e); i++) a[i] = c; });
  const out = [];
  a.forEach((c, i) => (out.length && out[out.length - 1][2] === c ? (out[out.length - 1][1] = i + 1) : out.push([i, i + 1, c])));
  return out;
}
function addSeg(len, segs, s, e, c) {  // 套上一段顏色，回傳新的 segs（只存有指定的段）
  const a = Array(len).fill(null);
  [...(segs || []), [s, e, c]].forEach(([x, y, k]) => { for (let i = Math.max(0, x); i < Math.min(len, y); i++) a[i] = k; });
  const out = [];
  a.forEach((k, i) => { if (!k) return; const t = out[out.length - 1]; if (t && t[2] === k && t[1] === i) t[1] = i + 1; else out.push([i, i + 1, k]); });
  return out;
}
function selInLine(el) {  // 滑鼠在這一行文字裡選了哪幾個字：[起, 迄] 或 null
  const sel = getSelection();
  if (!sel.rangeCount || sel.isCollapsed) return null;
  const r = sel.getRangeAt(0);
  if (!el.contains(r.startContainer) || !el.contains(r.endContainer)) return null;
  const pre = document.createRange();
  pre.selectNodeContents(el);
  pre.setEnd(r.startContainer, r.startOffset);
  const s = pre.toString().length, e = s + r.toString().length;
  return e > s ? [s, e] : null;
}
function lineColorsHtml(b) {
  const lines = remindLines(b), lc = b.line_colors || {}, ls = b.line_segs || {}, def = b.color || "red";
  if (!lines.length) return `<div class="lineColors muted" data-lc>寫了說明文字後，這裡可以一行一行、或選幾個字改顏色。</div>`;
  return `<div class="lineColors" data-lc><div class="muted">每一行的顏色（沒選＝上面的「文字顏色」）。<b>只改幾個字</b>：先用滑鼠在下面那一行選取文字，再按那一行的顏色；沒選取＝整行。</div>${lines.map((l) => {
    const c = lc[l] || def, segs = ls[l] || [];
    const html = segRuns(l.length, c, segs).map(([s, e, k]) => `<span style="color:${LINE_CSS[k]}">${esc(l.slice(s, e))}</span>`).join("");
    return `<div class="lcRow"><span class="lcTxt" data-lctxt>${html}</span>${REMIND_COLORS.map(([k, lab]) =>
      `<button type="button" class="small lcBtn ${c === k && !segs.length ? "on" : ""}" data-lcset="${k}" data-line="${esc(l)}" style="color:${LINE_CSS[k]}">${lab}</button>`).join("")}
      ${segs.length ? `<button type="button" class="small lcBtn" data-lcclear data-line="${esc(l)}" title="清掉這一行的部分顏色">↺</button>` : ""}</div>`;
  }).join("")}</div>`;
}
function remindImgHtml(m, k) {
  return `<div class="rimg" data-mi="${k}"><img src="${blockUrl(m.image)}" title="按「編輯圖片」可加箭頭、框、文字"><br>
    <button class="small primary" data-redit>✎ 編輯圖片（擷取、標註）${m.crop ? "（已擷取）" : ""}${markCount(m) ? `（已標註 ${markCount(m)} 處）` : ""}</button>
    <button class="small" data-rsave title="複製一份到設定頁「圖片存檔資料夾」，檔名＝貨號_提醒N（多張＝提醒N-張次）">💾 存到圖片資料夾</button>
    <button class="small" data-rpick>換圖</button><button class="small danger" data-rnoimg>移除圖</button><br>
    <label>圖寬 <input type="number" data-rw value="${m.width || 300}" min="60" max="900" style="width:70px"> px</label>
    <textarea data-rcap rows="2" placeholder="圖 ${k + 1} 的說明（放在這張圖正下方；可空白）">${esc(m.text || "")}</textarea></div>`;
}
function remindersHtml(r) {
  const rl = r.reminders || [];
  const sel = (k, v, opts) => `<select data-rk="${k}">${opts.map(([o, l]) => `<option value="${o}" ${v === o ? "selected" : ""}>${l}</option>`).join("")}</select>`;
  return `<h3>改進事項：改進區（放在產樣照片下方、注意事項上方；一區可以放多張圖，每張圖可寫自己的說明，另有整區說明；文字粗體，顏色可選）</h3>
    <div class="blocks reminders">${rl.map((b, i) => `<div class="block remind" data-ri="${i}" data-color="${b.color || "red"}">
      <div class="bhead"><b>改進區 ${i + 1}</b>
        <label>儲存格 <input data-rk="cell" value="${esc(b.cell || "")}" placeholder="空白＝改進事項區" style="width:120px"></label>
        <label>整區說明放在 ${sel("text_pos", b.text_pos || "right", [["right", "圖的右側"], ["below", "所有圖下方"]])}</label>
        <label>文字顏色 ${sel("color", b.color || "red", REMIND_COLORS)}</label>
        <span class="spacer"></span>
        <button class="small" data-rmove="-1" ${i ? "" : "disabled"}>上移</button><button class="small" data-rmove="1" ${i < rl.length - 1 ? "" : "disabled"}>下移</button>
        <button class="small danger" data-rdel>刪除</button></div>
      <div class="bbody">
        <div class="bimg rimgs">${(b.images || []).map(remindImgHtml).join("")}
          <div class="photoDrop" data-rdrop>${(b.images || []).length ? "再加圖片：拖到這裡" : "把圖片拖到這裡（可一次多張）"}<br>或 <button class="small" data-radd1>選擇圖片…</button></div>
          <input type="file" accept="image/*" multiple data-rfile hidden></div>
        <div class="btext"><textarea data-rk="text" rows="4" placeholder="整區說明（所有圖一起說明；放在圖的右側或下方，上面可選；一行寫一格；可空白）">${esc(b.text || "")}</textarea>
          ${lineColorsHtml(b)}</div>
      </div></div>`).join("")}</div>
    <div class="row"><button class="small" data-radd>＋ 加一個改進區</button>
      <button class="small" data-rsaveall title="依設定頁「儲存路徑」的預設儲存圖片，一次存這一單的圖">💾 儲存本單圖片</button>
      <span class="muted">一區可以放多張圖（Excel 裡由左往右並排，排不下換下一排）；每張圖下方的框＝那張圖自己的說明（放在圖正下方），右邊的框＝整區一起說明（放在圖右側或所有圖下方）。可自由搭配：只寫整區說明、只寫圖說明、或兩種都寫。放進圖片後可按「編輯圖片」畫箭頭、方框、圓框、打字並選顏色。儲存格空白＝接在最後一張產樣照片下方、注意事項上方，放不下會自動插入列（注意事項整段往下移）。「AI 產生評語」的改進事項會放在第一項（只有文字）。</span></div>`;
}
function bindReminders() {
  const r = S.job.review;
  r.reminders = r.reminders || [];
  const item = (el) => r.reminders[+el.closest("[data-ri]").dataset.ri];
  const imgs = (el) => (item(el).images ||= []);
  const pic = (el) => imgs(el)[+el.closest("[data-mi]").dataset.mi];
  const send = (blob, name) => busy(`上傳 ${name}…`, () => api(`/api/jobs/${S.job.id}/blockimg?name=${encodeURIComponent(name)}`, { method: "POST", body: blob }));
  let replace = null;  // 「換圖」：下一次選的圖換掉這一張
  const upload = async (el, files) => {
    const fs = [...(files || [])];
    if (!fs.length) return;
    if (fs.some((f) => !f.type.startsWith("image/"))) toast("改進事項的圖只能放圖片檔，其他檔案略過", true);
    for (const f of fs.filter((x) => x.type.startsWith("image/"))) {
      const j = await send(f, f.name);
      if (!j) continue;
      const m = { src: j.path, image: j.path, marks: [], width: 300 };
      if (replace) { Object.assign(replace, { src: j.path, image: j.path, marks: [] }); replace = null; } else imgs(el).push(m);
    }
    replace = null;
    queueSave(); renderTab();
  };
  $("[data-radd]").onclick = () => { r.reminders.push({ images: [], text: "", cell: "", text_pos: "right", color: "red" }); queueSave(); renderTab(); };
  const relc = (el) => {
    const b = item(el), box = $("[data-lc]", el.closest("[data-ri]"));
    if (b.line_segs) {  // 部分顏色以字元位置記，行的文字改了就對不上：拿掉已經不存在的行（整行顏色 line_colors 留著，改回來還在）
      const now = new Set(remindLines(b));
      Object.keys(b.line_segs).forEach((k) => { if (!now.has(k)) delete b.line_segs[k]; });
    }
    if (box) box.outerHTML = lineColorsHtml(b);
  };
  $$("[data-rk]").forEach((el) => el.addEventListener(el.tagName === "SELECT" ? "change" : "input", () => {
    item(el)[el.dataset.rk] = el.value;
    if (el.dataset.rk === "color") el.closest("[data-ri]").dataset.color = el.value;
    if (el.dataset.rk === "text" || el.dataset.rk === "color") relc(el);
    queueSave();
  }));
  $$("[data-rcap]").forEach((el) => el.addEventListener("input", () => { pic(el).text = el.value; relc(el); queueSave(); }));
  // 按顏色鈕時不要讓瀏覽器把選取清掉（要用選取的範圍）
  $(".reminders")?.addEventListener("mousedown", (e) => { if (e.target.closest("[data-lcset], [data-lcclear]")) e.preventDefault(); });
  $(".reminders")?.addEventListener("click", (e) => {  // 逐行／部分文字顏色（區塊會重畫，所以掛在外層）
    const bt = e.target.closest("[data-lcset], [data-lcclear]");
    if (!bt) return;
    const b = item(bt), line = bt.dataset.line;
    if (bt.dataset.lcclear !== undefined) delete (b.line_segs ||= {})[line];
    else {
      const sel = selInLine($("[data-lctxt]", bt.closest(".lcRow")));
      if (sel) (b.line_segs ||= {})[line] = addSeg(line.length, b.line_segs[line], sel[0], sel[1], bt.dataset.lcset);
      else { (b.line_colors ||= {})[line] = bt.dataset.lcset; delete (b.line_segs ||= {})[line]; }  // 沒選取＝整行（清掉這行的部分顏色）
    }
    getSelection().removeAllRanges();
    relc(bt);
    queueSave();
  });
  $$("[data-rw]").forEach((el) => el.addEventListener("input", () => { pic(el).width = +el.value || 300; queueSave(); }));
  $$("[data-rdel]").forEach((b) => (b.onclick = () => {
    if (confirm("刪除這個改進區（圖和文字一起刪）？")) { r.reminders.splice(+b.closest("[data-ri]").dataset.ri, 1); queueSave(); renderTab(); }
  }));
  $$("[data-rmove]").forEach((b) => (b.onclick = () => {
    const i = +b.closest("[data-ri]").dataset.ri, j = i + +b.dataset.rmove;
    [r.reminders[i], r.reminders[j]] = [r.reminders[j], r.reminders[i]]; queueSave(); renderTab();
  }));
  $$("[data-rnoimg]").forEach((b) => (b.onclick = () => { imgs(b).splice(+b.closest("[data-mi]").dataset.mi, 1); queueSave(); renderTab(); }));
  const pick = (b) => $("[data-rfile]", b.closest("[data-ri]")).click();
  $$("[data-radd1]").forEach((b) => (b.onclick = () => { replace = null; pick(b); }));
  $$("[data-rpick]").forEach((b) => (b.onclick = () => { replace = pic(b); pick(b); }));
  $$("[data-rfile]").forEach((el) => (el.onchange = () => { const fs = replace ? [...el.files].slice(0, 1) : el.files; upload(el, fs); el.value = ""; }));
  $$("[data-rdrop]").forEach((el) => setupDrop(el, (files) => { replace = null; upload(el, files); }));
  // 做好的圖存一份到「圖片存檔資料夾」（設定頁 → 輸出）；檔名與「儲存本單圖片」相同：提醒N，多張＝提醒N-張次
  $$("[data-rsave]").forEach((b) => (b.onclick = async () => {
    const i = +b.closest("[data-ri]").dataset.ri, k = +b.closest("[data-mi]").dataset.mi, list = imgs(b), m = list[k];
    const label = list.length > 1 ? `提醒${i + 1}-${k + 1}` : `提醒${i + 1}`;
    const j = await busy("存圖片…", () => post(`/api/jobs/${S.job.id}/saveimg`, { name: String(m.image).split(/[\\/]/).pop(), label }));
    if (j) toast(`圖片已存到：${esc(j.path)}<br><button class="small" onclick="post('/api/open-images',{job_id:S.job.id})">開啟資料夾</button>`, false, 10000);
  }));
  $("[data-rsaveall]").onclick = async () => {
    await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
    const j = await busy("存圖片…", () => post(`/api/jobs/${S.job.id}/saveimgs`));
    if (!j) return;
    if (!j.paths.length) return toast(S.settings.image_kinds === "none" ? "設定頁「儲存路徑」→ 預設儲存圖片 選的是「都不儲存」，所以沒有存圖片；要存請改種類"
      : "沒有可以存的圖片（設定頁「儲存路徑」→ 預設儲存圖片 可改種類）", true);
    toast(`已存 ${j.paths.length} 張圖片到：${esc(j.dir)}<br><button class="small" onclick="post('/api/open-images',{job_id:S.job.id})">開啟資料夾</button>`, false, 10000);
  };
  // 編輯：永遠在原圖（src）上重畫標註，所以標註可以一直改，不會疊在已經畫過的圖上
  $$("[data-redit]").forEach((b) => (b.onclick = async () => {
    const it = pic(b), src = it.src || it.image;
    const res = await ImgEdit.open(blockUrl(src), it.marks || [], { crop: it.crop, scale: it.scale });
    if (!res) return;
    if (!res.marks.length && !res.crop && res.scale === 100) { Object.assign(it, { src, image: src, marks: [], crop: null, scale: 100 }); queueSave(); renderTab(); return; }
    const base = String(src).split(/[\\/]/).pop().replace(/\.[^.]+$/, "");
    const j = await send(res.blob, `${base}_標註.jpg`);
    if (j) { Object.assign(it, { src, image: j.path, marks: res.marks, crop: res.crop, scale: res.scale }); queueSave(); renderTab(); toast("編輯後的圖片已存好"); }
  }));
}

// ---------- 評語圖文說明：每項可只有文字、只有圖、或圖＋文，自選工作表與儲存格 ----------
const BLOCK_SHEETS = ["產樣", "製單", "尺寸表"];
function blocksHtml(r) {
  const bl = r.blocks || [];
  const img = (p) => `/jobfile/${S.job.id}/blocks/${encodeURIComponent(p.split(/[\\/]/).pop())}`;
  return `<h3>圖文說明（自由加文字／圖片，選擇放在哪裡）</h3>
    <div class="blocks">${bl.map((b, i) => `<div class="block" data-bi="${i}">
      <div class="bhead"><b>第 ${i + 1} 項</b>
        <label>工作表 <select data-bk="sheet">${BLOCK_SHEETS.map((s) => `<option ${(b.sheet || "產樣") === s ? "selected" : ""}>${s}</option>`).join("")}</select></label>
        <label>儲存格 <input data-bk="cell" value="${esc(b.cell || "")}" placeholder="空白＝接在最下方" style="width:120px"></label>
        <span class="spacer"></span>
        <button class="small" data-bmove="-1" ${i ? "" : "disabled"}>上移</button><button class="small" data-bmove="1" ${i < bl.length - 1 ? "" : "disabled"}>下移</button>
        <button class="small danger" data-bdel>刪除</button></div>
      <div class="bbody">
        <div class="bimg">${b.image ? `<img src="${img(b.image)}"><br><label>圖寬 <input type="number" data-bk="width" value="${b.width || 300}" min="60" max="900" style="width:70px"> px</label>
          <button class="small primary" data-bedit>✎ 編輯圖片${editLabel(b.image)}</button> <button class="small danger" data-bnoimg>移除圖</button>` : `<div class="photoDrop" data-bdrop>把圖片拖到這裡<br>或 <button class="small" data-bpick>選擇圖片…</button></div>`}
          <input type="file" accept="image/*" data-bfile hidden></div>
        <div class="btext"><textarea data-bk="text" rows="4" placeholder="說明文字（可空白＝只放圖；一行寫一格）">${esc(b.text || "")}</textarea>
          ${b.image ? `<label>文字放在圖的 <select data-bk="text_pos"><option value="below" ${b.text_pos !== "right" ? "selected" : ""}>下方</option><option value="right" ${b.text_pos === "right" ? "selected" : ""}>右側</option></select></label>` : ""}</div>
      </div></div>`).join("")}</div>
    <div class="row"><button class="small" data-badd>＋ 加一項圖文說明</button>
      <span class="muted">儲存格例：產樣 M20、尺寸表 A30。空白＝接在該工作表最後一列下方，多項依序往下排；放在列印範圍外會自動延伸列印範圍。</span></div>`;
}
function bindBlocks() {
  const r = S.job.review;
  r.blocks = r.blocks || [];
  const blk = (el) => r.blocks[+el.closest("[data-bi]").dataset.bi];
  const upload = async (el, f) => {
    if (!f || !f.type.startsWith("image/")) return;
    const j = await busy(`上傳 ${f.name}…`, () => api(`/api/jobs/${S.job.id}/blockimg?name=${encodeURIComponent(f.name)}`, { method: "POST", body: f }));
    if (j) { blk(el).image = j.path; queueSave(); renderTab(); }
  };
  $("[data-badd]").onclick = () => { r.blocks.push({ text: "", image: "", sheet: "產樣", cell: "", width: 300, text_pos: "below" }); queueSave(); renderTab(); };
  $$("[data-bk]").forEach((el) => el.addEventListener(el.tagName === "SELECT" ? "change" : "input", () => {
    const k = el.dataset.bk;
    blk(el)[k] = k === "width" ? +el.value || 300 : el.value;
    queueSave();
  }));
  $$("[data-bdel]").forEach((b) => (b.onclick = () => { if (confirm("刪除這一項圖文說明？")) { r.blocks.splice(+b.closest("[data-bi]").dataset.bi, 1); queueSave(); renderTab(); } }));
  $$("[data-bmove]").forEach((b) => (b.onclick = () => {
    const i = +b.closest("[data-bi]").dataset.bi, j = i + +b.dataset.bmove;
    [r.blocks[i], r.blocks[j]] = [r.blocks[j], r.blocks[i]]; queueSave(); renderTab();
  }));
  $$("[data-bnoimg]").forEach((b) => (b.onclick = () => { blk(b).image = ""; queueSave(); renderTab(); }));
  $$("[data-bedit]").forEach((b) => (b.onclick = async () => {
    const it = blk(b), p = await editJobImage(it.image, "block");
    if (p) { it.image = p; queueSave(); renderTab(); }
  }));
  $$("[data-bpick]").forEach((b) => (b.onclick = () => $("[data-bfile]", b.closest("[data-bi]")).click()));
  $$("[data-bfile]").forEach((el) => (el.onchange = () => upload(el, el.files[0])));
  $$("[data-bdrop]").forEach((el) => setupDrop(el, (files) => upload(el, files[0])));
}


function tabLog() {
  const j = S.job;
  $("#tab-log").innerHTML = `
    <h3>輸出的檔案</h3>${(j.outputs || []).map((p) => `<div class="row"><code>${esc(p)}</code><button class="small" data-open="${esc(p)}">開啟</button></div>`).join("") || `<p class="muted">還沒輸出</p>`}
    <h3>AI 使用紀錄</h3>${(j.ai_calls || []).length ? `<table class="t"><tr><th>時間</th><th>用途</th><th>服務商</th><th>模型</th><th>金鑰</th><th>輸入 tokens</th><th>輸出 tokens</th><th>合計</th><th>AI 回應</th></tr>
      ${j.ai_calls.map((c) => `<tr><td>${esc(c.time)}</td><td>${esc(c.kind)}</td><td>${esc(S.settings.providers[c.provider]?.label || c.provider)}</td><td>${esc(c.model)}${c.rank > 1 ? `<span class="muted">（使用順序第 ${c.rank} 個）</span>` : ""}</td>
        <td>${c.key ? "金鑰 " + c.key : ""}</td><td class="num">${fmtN(c.input)}</td><td class="num">${fmtN(c.output)}</td><td class="num"><b>${fmtN(c.total)}</b></td><td class="num">${c.sec != null ? c.sec + " 秒" : ""}</td></tr>`).join("")}
      <tr><th colspan="7">這份工作合計</th><th class="num">${fmtN(j.ai_calls.reduce((a, c) => a + (c.total || 0), 0))}</th><th></th></tr></table>
      <p class="muted">今天各模型還剩多少額度、何時重置：右上「設定」→「AI 服務」→「今日用量與剩餘額度」。</p>` : `<p class="muted">還沒有使用 AI</p>`}
    <h3>處理紀錄</h3><pre class="log">${esc((j.log || []).join("\n"))}</pre>
    <h3>這份工作</h3><div class="row"><button class="danger" id="btnDelJob">刪除這份工作</button><span class="muted">只刪程式內的紀錄與頁面圖，已輸出的 Excel 不會刪。</span></div>`;
  $$("[data-open]").forEach((b) => (b.onclick = () => post("/api/open-file", { path: b.dataset.open }).catch((e) => toast(esc(e.message), true))));
  $("#btnDelJob").onclick = async () => {
    if (!confirm("確定刪除這份工作？")) return;
    await api(`/api/jobs/${j.id}`, { method: "DELETE" });
    S.job = null;
    $("#jobView").hidden = true;
    $("#empty").hidden = false;
    await loadState();
  };
}

function renderPreviews() {
  const pv = S.preview;
  if (!pv) return;
  const q = $("#pvQty");
  if (q) {
    const b = pv.breakdown, cs = S.job.data.colors;
    const colTot = b.sizes.map((_, k) => b.rows.reduce((a, r) => a + (r[k] || 0), 0));
    q.innerHTML = `<table class="t"><tr><th>色號</th><th>色名</th><th>顏色比</th>${b.sizes.map((s) => `<th>${esc(s)}</th>`).join("")}<th>合計</th></tr>
      ${b.rows.map((r, i) => `<tr><td>${esc(cs[i]?.code)}</td><td>${esc(cs[i]?.name)}</td><td>${pv.color_ratios[i] ?? ""}</td>
        ${r.map((n) => `<td class="num">${n}</td>`).join("")}<td class="num"><b>${r.reduce((a, x) => a + x, 0)}</b></td></tr>`).join("")}
      <tr><th colspan="3">合計</th>${colTot.map((n) => `<th>${n}</th>`).join("")}<th><b>${colTot.reduce((a, x) => a + x, 0)}</b></th></tr></table>
      ${b.notes.map((n) => `<div class="note">${esc(n)}</div>`).join("")}
      ${(() => { const t = colTot.reduce((a, x) => a + x, 0), o = pv.order_qty || 0; return o && t !== o ? `<div class="note">件數合計 ${t} 不等於訂單量 ${o}，請確認各色數量。</div>` : ""; })()}`;
  }
  const z = $("#pvSize");
  if (z) z.innerHTML = `<table class="t"><tr><th>項目</th><th>量法</th><th>基準碼尺寸</th></tr>${pv.size_rows.map(([n, m, v]) =>
    `<tr><td>${esc(n)}</td><td>${esc(m)}</td><td>${esc(v)}</td></tr>`).join("")}</table>`;
  $$("[data-spec]").forEach((td) => { const m = S.job.data.measurements[+td.dataset.spec]; td.textContent = pv.spec[m?.part] ?? ""; });
}

// ---------- 副料（NET副料資料單）：價格卡、主標、特殊掛卡、洗標 ----------
// 使用者原話：「PDF 裡面會有一頁叫 NET副料資料單，如果有那張就自動讀取，如果沒有我就會自己配」「圖片可以新增，就會像是圖文說明這樣」
// 文字＝data.<鍵>（AI 讀，可改）；圖片＝review.acc_images.<鍵>＝[{image, cell, width}]，輸出到製單「其它各項細節規定」下方
const ACC = [["price_card", "價格卡", "例：K001、F002"], ["main_label", "主標", "例：CL-861、小女吊擺標 CL-283/CL-293"],
  ["special_tag", "特殊掛卡", "例：易破掛卡+移染掛卡；沒有就空白"], ["wash_label", "洗標", "例：白底印黑字；空白＝保留範本原本的字"]];
// 依顏色分組（大人同款多色、各色款式不同時；輸出在下一列藍字）。使用者 2026-12-07：「需要增加讀取color位置…對應上方顏色編號」
const ACC_COLORS = { price_card: "價格卡", main_label: "主標", special_tag: "特殊掛卡" };
function accHtml(d, r) {
  const imgs = r.acc_images || {};
  return `<h3>副料（NET副料資料單）</h3>
    <p class="muted">PDF 有「NET副料資料單」那一頁，AI 會讀價格卡、主標、特殊掛卡、洗標；沒有就空白，自己填。輸出到製單「其它各項細節規定」下方；圖片放在文字下面。</p>
    <div class="accBar">
      <button type="button" class="small" data-aread title="副料單是另外的檔案時：放截圖或照片，AI 只讀副料這幾項（會使用一次 AI 額度）">📄 讀取副料單圖片…</button>
      <input type="file" accept="image/*" data-areadfile hidden>
      ${(S.settings.acc_img_dirs || []).length ? `<button type="button" class="small" data-alookup title="依「設定 → 副料資料圖片路徑」，用價格卡／主標／特殊掛卡的值當檔名找圖片（剛把圖放進資料夾時按這個重找）">🔍 依路徑找圖片</button>` : ""}
      <span class="spacer"></span>
      <select data-atpl>${accTplOptions()}</select>
      <button type="button" class="small" data-aapply>套用範本</button>
      <button type="button" class="small" data-asave>存成範本…</button>
    </div>
    <div class="accSave" hidden>品項 <input data-scat list="accCats" placeholder="例：童裝" style="width:90px">
      <datalist id="accCats">${accCats().map((c) => `<option value="${esc(c)}">`).join("")}</datalist>
      名稱 <input data-sname style="width:220px"> <button type="button" class="small primary" data-sok>儲存範本</button> <button type="button" class="small" data-sx>取消</button>
      <span class="muted">文字和圖片都會存進設定；同品項同名稱＝覆蓋。</span></div>
    <div class="accList">${ACC.map(([k, l, ph]) => `<div class="accRow" data-acc="${k}">
      <label>${l}</label><div class="accVal"><input data-path="data.${k}" value="${esc(d[k] || "")}" placeholder="${ph}" class="${doubtCls(k, l)}">
      ${ACC_COLORS[k] ? `<input data-path="data.${k}_colors" value="${esc(d[k + "_colors"] || "")}" class="accColors ${doubtCls(k + "_colors", l + "依顏色")}"
        placeholder="依顏色（多色才填，輸出在下一列藍字）例：CL-283 #003/#701/#602；CL-293 #900" title="款式＋顏色編號，組與組用「；」分開；只有一種就空白">` : ""}</div>
      ${`<div class="accImgs">${(imgs[k] || []).map((it, i) => `<div class="accImg" data-ai="${i}">
          <img src="${blockUrl(it.image)}" data-zoom title="雙擊放大${it.auto ? `；依路徑找到：${esc(it.src || "")}` : ""}">
          ${it.auto ? `<span class="accAuto" title="${esc(it.src || "")}">依路徑：${esc((it.src || "").split(/[\\/]/).pop() || it.for || "")}</span>` : ""}<label>寬 <input type="number" data-ak="width" value="${it.width || 220}" min="60" max="900" style="width:64px"></label>
          <label>位置 <input data-ak="cell" value="${esc(it.cell || "")}" placeholder="自動" style="width:58px"></label>
          <button class="small" data-aedit title="擷取、調整大小、加標註">✎ 編輯${editLabel(it.image)}</button> <button class="small danger" data-adel>移除</button></div>`).join("")}
        <div class="photoDrop accDrop" data-adrop>拖圖片到這裡，或 <button class="small" data-apick>選擇圖片…</button></div>
        <input type="file" accept="image/*" multiple data-afile hidden></div>`}</div>`).join("")}</div>`;
}
// ---------- 副料範本（設定檔 acc_templates；app/acc.py）：依品項分類（成人、童裝、女童…） ----------
const accTpls = () => S.settings.acc_templates || [];
const accCats = () => [...new Set([...(S.settings.acc_categories || []), ...accTpls().map((t) => t.category).filter(Boolean)])];
const accTplLabel = (t) => [t.price_card && "價格卡 " + t.price_card, t.main_label && "主標 " + t.main_label, t.special_tag && "掛卡 " + t.special_tag].filter(Boolean).join("、");
function accTplOptions() {
  const groups = {};
  accTpls().forEach((t, i) => (groups[t.category || "未分類"] ||= []).push([t, i]));
  return `<option value="">${accTpls().length ? "選擇常用副料範本…" : "還沒有副料範本"}</option>` + Object.entries(groups).map(([c, l]) =>
    `<optgroup label="${esc(c)}">${l.map(([t, i]) => `<option value="${i}">${esc(t.name)}${accTplLabel(t) ? "（" + esc(accTplLabel(t)) + "）" : ""}</option>`).join("")}</optgroup>`).join("");
}
async function accRead(file) {
  if (!file || !file.type.startsWith("image/")) return toast("請選副料單的圖片（截圖或照片，jpg／png）", true);
  if (!confirm("用 AI 讀這張副料單圖片？\n\n讀到的價格卡、主標、特殊掛卡、洗標會填進副料欄位（讀不到的保留原本的）。會使用一次 AI 額度。")) return;
  clearTimeout(saveTimer);
  await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
  const up = await busy(`上傳 ${file.name}…`, () => api(`/api/jobs/${S.job.id}/blockimg?name=${encodeURIComponent(file.name)}`, { method: "POST", body: file }));
  if (!up) return;
  await aiTask("acc", `/api/jobs/${S.job.id}/accread`, { path: up.path }, { done: accReadDone });
}
async function accReadDone(j) {
  await afterAi(j);
  $(".accBar")?.scrollIntoView({ block: "start" });  // 畫面重畫會回到最上面：直接帶到副料區看結果
  const got = ACC.filter(([k]) => S.job.data[k]).map(([, l]) => l);
  toast(got.length ? `已讀取副料：${got.join("、")}，請對照副料單確認` : "這張圖沒有讀到副料，請確認是 NET副料資料單", !got.length);
}
async function accApply(i) {
  const t = accTpls()[i];
  if (!t) return toast("請先選一個範本", true);
  const has = ACC.some(([k]) => S.job.data[k]) || Object.values(S.job.review.acc_images || {}).some((l) => l.length);
  if (has && !confirm(`套用範本「${t.name}」？\n\n目前的副料文字和圖片會換成範本的。`)) return;
  clearTimeout(saveTimer);
  await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
  const j = await busy("套用範本…", () => post(`/api/jobs/${S.job.id}/accapply`, { category: t.category || "", name: t.name }));
  if (!j) return;
  S.job = j.job;
  renderTab();
  toast(`已套用副料範本「${esc(t.name)}」`);
}
async function accSave(cat, name) {
  if (!name) return toast("請填範本名稱", true);
  if (accTpls().some((t) => (t.category || "") === cat && t.name === name) && !confirm(`「${cat || "未分類"}」已經有「${name}」，要覆蓋嗎？`)) return;
  clearTimeout(saveTimer);
  await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
  const j = await busy("儲存範本…", () => post(`/api/jobs/${S.job.id}/accsave`, { category: cat, name }));
  if (!j) return;
  S.settings.acc_templates = j.templates;
  renderTab();
  toast(`已存成副料範本「${esc(cat ? cat + "／" : "")}${esc(name)}」，之後可在任何一單套用`);
}
// 設定頁「副料範本」：列出、刪除（立即生效，不經過「儲存設定」）
function accTplBoxHtml() {
  const l = accTpls();
  if (!l.length) return `<p class="muted">還沒有範本。到工作的「基本資料 → 副料」填好文字、加好圖片後按「存成範本…」。</p>`;
  return `<table class="t accTplT"><tr><th>品項</th><th>名稱</th><th>價格卡</th><th>主標</th><th>特殊掛卡</th><th>洗標</th><th>圖片</th><th></th></tr>
    ${l.map((t, i) => `<tr><td>${esc(t.category || "未分類")}</td><td>${esc(t.name)}</td>${ACC.map(([k]) => `<td>${esc(t[k] || "")}</td>`).join("")}
      <td>${Object.values(t.images || {}).flat().map((it) => `<img src="/acclib/${encodeURIComponent(it.image)}">`).join("")}</td>
      <td><button type="button" class="small danger" data-tdel="${i}">刪除</button></td></tr>`).join("")}</table>`;
}
function bindAccTplBox(box) {
  box.innerHTML = accTplBoxHtml();
  $$("[data-tdel]", box).forEach((b) => (b.onclick = async () => {
    const t = accTpls()[+b.dataset.tdel];
    if (!confirm(`刪除副料範本「${t.name}」？\n\n已經套用過的工作不受影響。`)) return;
    const j = await busy("刪除範本…", () => post("/api/acc-templates/delete", { category: t.category || "", name: t.name }));
    if (!j) return;
    S.settings.acc_templates = j.templates;
    bindAccTplBox(box);
    toast("已刪除範本");
  }));
}
function bindAcc() {
  const r = S.job.review;
  const rb = $("[data-aread]"), rf = $("[data-areadfile]");
  if (rb) {
    rb.onclick = () => rf.click();
    rf.onchange = (e) => { accRead(e.target.files[0]); e.target.value = ""; };
    setupDrop(rb, (fs) => accRead(fs[0]));
  }
  const sel = $("[data-atpl]");
  if (sel) {
    $("[data-aapply]").onclick = () => accApply(sel.value === "" ? -1 : +sel.value);
    $("[data-asave]").onclick = () => {
      const box = $(".accSave");
      box.hidden = false;
      const t = accTpls()[+sel.value];
      $("[data-scat]", box).value = t?.category || "";
      $("[data-sname]", box).value = t?.name || [S.job.data.main_label, S.job.data.price_card].filter(Boolean).join(" ＋ ");
      $("[data-sname]", box).focus();
    };
    $("[data-sx]").onclick = () => ($(".accSave").hidden = true);
    $("[data-sok]").onclick = () => accSave($("[data-scat]").value.trim(), $("[data-sname]").value.trim());
  }
  const list = (el) => ((r.acc_images ||= {})[el.closest("[data-acc]").dataset.acc] ||= []);
  const upload = async (el, files) => {
    for (const f of [...files].filter((x) => x.type.startsWith("image/"))) {
      const j = await busy(`上傳 ${f.name}…`, () => api(`/api/jobs/${S.job.id}/blockimg?name=${encodeURIComponent(f.name)}`, { method: "POST", body: f }));
      if (j) list(el).push({ image: j.path, cell: "", width: 220 });
    }
    queueSave(); renderTab();
  };
  $$("[data-adrop]").forEach((el) => setupDrop(el, (fs) => upload(el, fs)));
  $$("[data-apick]").forEach((b) => (b.onclick = () => b.closest(".accImgs").querySelector("[data-afile]").click()));
  $$("[data-afile]").forEach((inp) => (inp.onchange = (e) => { upload(inp, e.target.files); e.target.value = ""; }));
  $$("[data-ak]").forEach((el) => el.addEventListener("input", () => {
    const it = list(el)[+el.closest("[data-ai]").dataset.ai];
    it[el.dataset.ak] = el.dataset.ak === "width" ? +el.value || 220 : el.value.trim().toUpperCase();
    queueSave();
  }));
  $$("[data-adel]").forEach((b) => (b.onclick = () => {
    const key = b.closest("[data-acc]").dataset.acc, [it] = list(b).splice(+b.closest("[data-ai]").dataset.ai, 1);
    if (it?.auto) (r.acc_img_miss ||= {})[key] = it.for;  // 依路徑找到的被移除＝這個值不要再自動放回（值改了才重找）
    queueSave(); renderTab();
  }));
  $$(".accImg img[data-zoom]").forEach((im) => (im.ondblclick = () => zoomImg(im.src)));
  $$("[data-aedit]").forEach((b) => (b.onclick = async () => {
    const it = list(b)[+b.closest("[data-ai]").dataset.ai], p = await editJobImage(it.image, "block");
    if (p) { it.image = p; queueSave(); renderTab(); }
  }));
  const lk = $("[data-alookup]");
  if (lk) lk.onclick = () => accLookup(null, true);
  // 副料值改了（改完離開欄位）：有設定資料夾的欄位就用新的值找圖
  const dirKeys = new Set((S.settings.acc_img_dirs || []).map((x) => x.key));
  $$(".accRow").forEach((row) => {
    const k = row.dataset.acc, inp = $(`input[data-path="data.${k}"]`, row);
    if (inp && dirKeys.has(k)) inp.addEventListener("change", () => accLookup([k], false));
  });
}
// 副料資料圖片路徑（app/accimg.py）：先存檔，再請伺服器依值找圖；只換回副料圖片那幾格
async function accLookup(keys, force) {
  clearTimeout(saveTimer);
  await save({ data: S.job.data, review: S.job.review, photos: S.job.photos });
  const id = S.job.id;
  const j = await post(`/api/jobs/${id}/acclookup`, { keys, force }).catch((e) => { toast(esc(e.message), true); });
  if (!j || S.job?.id !== id) return;
  S.job.review.acc_images = j.job.review.acc_images;
  S.job.review.acc_img_miss = j.job.review.acc_img_miss;
  S.job.log = j.job.log;
  if (S.tab === "basic") renderTab();
  if (j.notes.length) toast(j.notes.map(esc).join("<br>"), j.notes.some((n) => n.includes("找不到")), 10000);
  else if (force) toast("沒有可找的：欄位是空白，或那個欄位沒有設定資料夾");
}
// 雙擊圖片放大（點一下或按 Esc 關閉）
function zoomImg(src) {
  const box = document.createElement("div");
  box.className = "zoomBox";
  box.innerHTML = `<img src="${esc(src)}" alt=""><span class="muted">點一下或按 Esc 關閉</span>`;
  const onKey = (e) => { if (e.key === "Escape") close(); };
  const close = () => { box.remove(); document.removeEventListener("keydown", onKey); };
  box.onclick = close;
  document.addEventListener("keydown", onKey);
  document.body.append(box);
}

// ---------- 檢查筆記＋產樣問題＋AI 產生評語（放在「注意事項」正上方，算一組；使用者 2026-12-15） ----------
// AI 先把問題整理寫進「我的檢查筆記」（有「清除」鈕，免得下次又被當成輸入），再依「設定 → 評語範例」把評語寫進注意事項
function commentAskHtml(r) {
  const keys = (S.settings.comment_examples || []).map((e) => e.key).filter(Boolean);
  return `<div class="askBox">
    <h3>我的檢查筆記（只在「AI 產生評語」時給 AI 參考；PDF 辨識讀到的通知單備註會自動放在最上面【製單備註】） <button type="button" class="small" id="btnClearNote" title="清空這一格；AI 產生評語時會把整理好的問題寫回這裡">清除</button></h3>
    <textarea data-path="review.note" rows="3" placeholder="例：袖口有點吃針、帽沿不直…">${esc(r.note)}</textarea>
    <h3>產樣問題（用「、」分隔）</h3>
    <input data-path="review.issues" id="issuesInput" value="${esc(r.issues || "")}" placeholder="例：袖口太緊、領口太鬆、縫線外露">
    <div class="issueChips">${keys.length ? `<span class="muted">點選加入：</span>${keys.map((k) => `<button type="button" class="small" data-issue="${esc(k)}">${esc(k)}</button>`).join("")}`
      : `<span class="muted">到「設定 → 評語範例」新增「簡述＋範例內文」後，這裡可以直接點選，AI 也會照範例的句子寫。</span>`}</div>
    <div class="row"><button id="btnComments">AI 產生評語</button><span class="muted">AI 先把問題整理寫進上面的檢查筆記，再依評語範例把評語寫進下方「注意事項」；產生後可直接改。</span></div></div>`;
}
function bindCommentAsk() {
  $("#btnClearNote").onclick = () => {
    const t = $('[data-path="review.note"]');
    t.value = "";
    t.dispatchEvent(new Event("input"));
  };
  $$("[data-issue]").forEach((b) => (b.onclick = () => {
    const el = $("#issuesInput");
    const cur = el.value.split(/[、,，\n]+/).map((x) => x.trim()).filter(Boolean);
    if (!cur.includes(b.dataset.issue)) cur.push(b.dataset.issue);
    el.value = cur.join("、");
    el.dispatchEvent(new Event("input"));
  }));
}

// AI 評語完成（前景或背景）：只換評語那一組，其他欄位用畫面上的（背景期間可能改過、還沒存）
function commentDone(j) {
  const n = j.job.review;
  S.job = { ...j.job, data: S.job.data, photos: S.job.photos,
    review: { ...S.job.review, note: n.note, notice: n.notice, reminders: n.reminders, improve: n.improve } };
  queueSave();
  if (["comment", "log"].includes(S.tab)) renderTab();
  toast("評語已產生：AI 整理的問題寫在「我的檢查筆記」，評語在「注意事項」，請檢查修改");
}
