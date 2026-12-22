"use strict";
// 設定頁「副料資料圖片路徑」與「評語自主學習」（使用者 2026-12-15）。跟其他設定一起按「儲存」；settings.js 呼叫這裡的函式。
// 伺服器端：app/accimg.py（依副料值找同名圖片）、app/learn.py（輸出 Excel 後整理新的評語範例）。
const ACC_IMG_FIELDS = { price_card: "價格卡", main_label: "主標", special_tag: "特殊掛卡", wash_label: "洗標" };  // 與 defaults.ACC_IMG_KEYS 相同

const aidRow = (r) => `<tr><td><select name="aid_key" style="width:auto">${Object.entries(ACC_IMG_FIELDS).map(([k, l]) =>
  `<option value="${k}" ${r.key === k ? "selected" : ""}>${l}</option>`).join("")}</select></td>
  <td><div class="row aidPick"><input name="aid_dir" value="${esc(r.dir || "")}" placeholder="按右邊「選擇資料夾…」，或貼上路徑（例：D:\\ABC\\價格卡、\\\\192.168.3.247\\公檔\\價卡）" style="flex:1">
    <button type="button" class="small" data-aidpick="folder">📁 選擇資料夾…</button><button type="button" class="small" data-aidpick="image" title="選資料夾裡任一張圖片，自動帶入它所在的資料夾與副檔名">🖼 選一張圖片…</button></div>
    <div class="aidStat muted"></div></td>
  <td><button type="button" class="small danger" data-delaid>刪</button></td></tr>`;

// 使用者 2026-12-15：「副料範本」區塊放在「副料資料圖片路徑」正下方（settings.js）；評語自主學習放在評語範例正下方
function accImgSettingsHtml(s) {
  return `<fieldset data-sec="acc_img"><legend>副料資料圖片路徑</legend>
      <p class="muted">副料（價格卡、主標、特殊掛卡、洗標）讀到的值＝圖片檔名：例如價格卡是「F002」，就到下面設定給價格卡的資料夾找「F002.png／F002.jpg…」，
        找到就放進那一欄的圖片（可以雙擊放大、移除）。值裡有編號就照編號找（例「吊折標 CL-283/CL-293」找 CL-283、CL-293 兩張），檔名後面接說明也對得到（例「CL-283吊摺標.jpg」）。沒設定資料夾的欄位不找圖。<br>
        資料夾可以是本機（例：D:\\ABC\\價格卡）或公司網路芳鄰（例：\\\\192.168.3.247\\公檔\\價卡），<b>只要這台電腦的檔案總管打得開就可以</b>；不是雲端網址。
        按「開啟編輯」後用「📁 選擇資料夾…」或「🖼 選一張圖片…」選，不用自己打；資料夾裡找不到會再往下找兩層子資料夾。</p>
      <div class="row"><b style="width:140px">副檔名</b><input name="acc_img_exts" value="${esc((s.acc_img_exts || []).join(","))}" placeholder="png,jpg,jpeg" style="flex:1">
        <span class="muted">逗號分隔，依序找；可以自己加（例：webp、bmp）</span></div>
      <table class="t aidTable"><tr><th style="width:120px">副料欄位</th><th>資料夾</th><th style="width:50px"></th></tr>
        ${(s.acc_img_dirs || []).map(aidRow).join("")}</table>
      <div class="row"><button type="button" class="small" id="btnAddAid">＋ 新增路徑</button><span class="muted">同一個欄位可以設多個資料夾，依序找。</span></div>
    </fieldset>`;
}

function learnSettingsHtml(s, provs) {
  const la = s.learn_ai || {};
  return `<fieldset data-sec="learn"><legend>評語自主學習</legend>
      <div class="row"><label class="chk"><input type="checkbox" name="learn_enabled" ${s.learn_enabled ? "checked" : ""}>
        開啟：輸出 Excel 後，AI 從這一款定稿的「注意事項」找出評語範例還沒有的狀況，自動加進上面的「評語範例」（會使用 AI 額度，預設關閉）</label></div>
      <div id="learnOpts" ${s.learn_enabled ? "" : "hidden"}>
        <div class="row"><b style="width:140px">學習用的 AI</b>
          <label class="chk"><input type="radio" name="learn_mode" value="same" ${s.learn_mode !== "custom" ? "checked" : ""}> 沿用主要 AI（使用順序與金鑰）</label>
          <label class="chk"><input type="radio" name="learn_mode" value="custom" ${s.learn_mode === "custom" ? "checked" : ""}> 另外設定服務商與模型</label></div>
        <div id="learnCustom" class="provBox" ${s.learn_mode === "custom" ? "" : "hidden"}>
          <div class="row"><b style="width:140px">服務商</b><select name="la_provider" style="width:auto">${provs.map(([k, v]) =>
            `<option value="${k}" ${(la.provider || "gemini") === k ? "selected" : ""}>${esc(v.label)}</option>`).join("")}</select></div>
          <div class="row"><b style="width:140px">模型</b><input name="la_model" value="${esc(la.model || "")}" placeholder="空白＝使用順序裡這家的第一個模型" style="flex:1"></div>
          <div class="row"><b style="width:140px">API Key</b><input name="la_key" type="password" placeholder="${esc(la.key || "空白＝用主要設定裡這家的金鑰")}" style="flex:1" autocomplete="off">
            ${la.key ? `<label class="chk"><input type="checkbox" name="la_clear"> 清除</label>` : ""}</div>
        </div>
        <p class="muted">同一份注意事項沒改就不會重複學；學到的範例可以在上面「評語範例」修改或刪除。結果寫在那一份的「紀錄」分頁。</p>
      </div>
    </fieldset>`;
}

// 表單值 → 送給 /api/settings 的欄位（settings.js collect 用）
function moreCollect(fd) {
  const keys = fd.getAll("aid_key"), dirs = fd.getAll("aid_dir");
  return {
    acc_img_exts: String(fd.get("acc_img_exts") || "").split(/[,，、\s]+/).map((x) => x.trim().replace(/^\./, "").toLowerCase()).filter((x, i, a) => x && a.indexOf(x) === i),
    acc_img_dirs: keys.map((k, i) => ({ key: k, dir: String(dirs[i] || "").trim() })).filter((r) => r.dir),
    learn_enabled: !!fd.get("learn_enabled"), learn_mode: fd.get("learn_mode") || "same",
    learn_ai: { provider: fd.get("la_provider") || "gemini", model: String(fd.get("la_model") || "").trim(),
      key: String(fd.get("la_key") || "").trim(), clear_key: !!fd.get("la_clear") },
  };
}

// 儲存前確認清單的項目（settings.js settingsFlat 用）
function moreFlat(b, add, pl) {
  add("acc_img_exts", "acc_img", "副檔名", b.acc_img_exts);
  add("acc_img_dirs", "acc_img", "資料夾", b.acc_img_dirs.map((r) => r.key + "=" + r.dir),
    b.acc_img_dirs.map((r) => `${ACC_IMG_FIELDS[r.key] || r.key}：${r.dir}`).join("；") || "（沒有）");
  add("learn_enabled", "learn", "評語自主學習", b.learn_enabled);
  add("learn_mode", "learn", "學習用的 AI", b.learn_mode, b.learn_mode === "custom" ? "另外設定" : "沿用主要 AI");
  add("learn_ai.provider", "learn", "學習 AI 服務商", b.learn_ai.provider, pl(b.learn_ai.provider));
  add("learn_ai.model", "learn", "學習模型", b.learn_ai.model);
  add("learn_ai.key", "learn", "學習 API Key", b.learn_ai.clear_key ? "clear" : b.learn_ai.key ? "new" : "", b.learn_ai.clear_key ? "清除" : b.learn_ai.key ? "填入新的金鑰" : "不變");
}

// 使用者 2026-12-22：「可以手動選擇資料夾、檔案，這樣電腦直接幫我判定路徑…使用者不會使用導致無法卻調整路徑，一直抓不到，他不會打」
// 「選擇資料夾…」「選一張圖片…」由本機伺服器開 Windows 視窗（app/pickdlg.py）；每列下面即時顯示打不打得開、有幾張圖
const aidExts = (f) => String($("[name=acc_img_exts]", f).value || "").split(/[,，、\s]+/).map((x) => x.trim().replace(/^\./, "").toLowerCase()).filter(Boolean);
async function aidCheck(tr, f) {
  const inp = $("[name=aid_dir]", tr), st = $(".aidStat", tr);
  if (!inp || !st) return;
  if (!inp.value.trim()) { st.textContent = ""; return; }
  st.textContent = "檢查中…（網路芳鄰的資料夾第一次可能要等幾秒）";
  try {
    const r = await post("/api/acc-dir/check", { dir: inp.value, exts: aidExts(f) });
    st.textContent = (r.ok ? "✔ " : "✘ ") + r.msg;
    st.className = "aidStat " + (r.ok ? "ok" : "bad");
  } catch (e) { st.textContent = ""; }
}
async function aidPick(btn, f, refreshDirty) {
  const tr = btn.closest("tr"), inp = $("[name=aid_dir]", tr), kind = btn.dataset.aidpick;
  toast(kind === "image" ? "請在跳出的視窗選一張圖片（視窗可能在工作列閃爍）" : "請在跳出的視窗選資料夾（視窗可能在工作列閃爍）");
  let r;
  try { r = await post("/api/acc-dir/pick", { kind, dir: inp.value, exts: aidExts(f) }); } catch (e) { return toast(esc(e.message), true); }
  if (!r.dir) return;  // 按了取消
  inp.value = r.dir;
  const ex = $("[name=acc_img_exts]", f);
  if (r.ext && !aidExts(f).includes(r.ext)) { ex.value = [...aidExts(f), r.ext].join(","); toast(`副檔名加上「${esc(r.ext)}」`); }
  refreshDirty();
  await aidCheck(tr, f);
}
// 綁定按鈕與顯示切換（settings.js 打開設定頁時呼叫）
function moreBind(f, refreshDirty) {
  const sync = () => {
    $("#learnOpts", f).hidden = !$("[name=learn_enabled]", f).checked;
    $("#learnCustom", f).hidden = $("[name=learn_mode]:checked", f)?.value !== "custom";
  };
  $$("[name=learn_enabled], [name=learn_mode]", f).forEach((r) => r.addEventListener("change", sync));
  $("#btnAddAid").onclick = () => { $(".aidTable tbody", f).insertAdjacentHTML("beforeend", aidRow({})); $$(".aidTable [name=aid_dir]", f).pop().focus(); refreshDirty(); };
  $(".aidTable", f).addEventListener("click", (e) => {
    if (e.target.dataset.aidpick) return aidPick(e.target, f, refreshDirty);
    if (e.target.dataset.delaid === undefined) return;
    e.target.closest("tr").remove();
    refreshDirty();
  });
  $(".aidTable", f).addEventListener("change", (e) => { if (e.target.name === "aid_dir") aidCheck(e.target.closest("tr"), f); });
  $("[name=acc_img_exts]", f).addEventListener("change", () => $$(".aidTable tr", f).forEach((tr) => aidCheck(tr, f)));
  $$(".aidTable tr", f).forEach((tr) => aidCheck(tr, f));
}
