// 設定頁「字元辨識」：讀完自動用名詞庫校正、最終檢查 AI、名詞庫／待確認新名詞／使用者手改紀錄、匯出校正檔與 API 紀錄。
// 使用者 2026-12-09：「多增加一個設定頁功能區塊，字元辨識…新名詞先列出來給使用者確認」「校正檔案、API紀錄…這邊做可匯出即可」
// 伺服器端：app/glossary.py（名詞庫）、service.gloss_finish（讀完校正）、/api/glossary。

// 設定表單裡的「字元辨識」（跟其他設定一起按「儲存」）
function glossSettingsHtml(s, provs) {
  const ga = s.gloss_ai || {};
  return `<fieldset data-sec="gloss"><legend>字元辨識</legend>
      <div class="row"><label class="chk"><input type="checkbox" name="gloss_enabled" ${s.gloss_enabled !== false ? "checked" : ""}> 每次讀取後自動用名詞庫校正（例：打覽高／打縫高 → 打攬高、吊擺標 → 吊折標；程式比對，不花額度）</label></div>
      <div class="row"><label class="chk"><input type="checkbox" name="gloss_check" ${s.gloss_check ? "checked" : ""}> 最終檢查：跟名詞只差一個字、程式不敢確定的，交給 AI 判斷（只送文字不送圖，很省）；沒勾＝列黃色存疑請你確認</label></div>
      <div id="glossOpts" ${s.gloss_check ? "" : "hidden"}>
        <div class="row"><b style="width:140px">最終檢查用的 AI</b>
          <label class="chk"><input type="radio" name="gloss_mode" value="same" ${s.gloss_mode !== "custom" ? "checked" : ""}> 沿用主要 AI</label>
          <label class="chk"><input type="radio" name="gloss_mode" value="custom" ${s.gloss_mode === "custom" ? "checked" : ""}> 另外設定模型與金鑰（可選比較聰明的模型）</label></div>
        <div id="glossCustom" class="provBox" ${s.gloss_mode === "custom" ? "" : "hidden"}>
          <div class="row"><b style="width:140px">服務商</b><select name="ga_provider" style="width:auto">${provs.map(([k, v]) =>
            `<option value="${k}" ${(ga.provider || "anthropic") === k ? "selected" : ""}>${esc(v.label)}</option>`).join("")}</select></div>
          <div class="row"><b style="width:140px">模型</b><input name="ga_model" value="${esc(ga.model || "")}" placeholder="空白＝使用順序裡這家的第一個模型" style="flex:1"></div>
          <div class="row"><b style="width:140px">API Key</b><input name="ga_key" type="password" placeholder="${esc(ga.key || "空白＝用主要設定裡這家的金鑰")}" style="flex:1" autocomplete="off">
            ${ga.key ? `<label class="chk"><input type="checkbox" name="ga_clear"> 清除</label>` : ""}</div>
        </div>
      </div>
      <p class="muted">名詞庫、待確認的新名詞、你辨識後手改的紀錄在下方「字元辨識：名詞庫與紀錄」。名詞庫的標準寫法也會提示給 AI，讀錯的機會更少。</p>
    </fieldset>
    <fieldset class="glossBox"><legend>字元辨識：名詞庫與紀錄（按鈕立即生效）</legend><div data-gloss><p class="muted">載入中…</p></div></fieldset>`;
}

// 表單值 → 送給 /api/settings 的欄位（settings.js collect 用）
function glossCollect(fd) {
  return { gloss_enabled: !!fd.get("gloss_enabled"), gloss_check: !!fd.get("gloss_check"), gloss_mode: fd.get("gloss_mode") || "same",
    gloss_ai: { provider: fd.get("ga_provider") || "anthropic", model: String(fd.get("ga_model") || "").trim(),
      key: String(fd.get("ga_key") || "").trim(), clear_key: !!fd.get("ga_clear") } };
}

// 儲存前確認清單的項目（settings.js settingsFlat 用）
function glossFlat(b, add, pl) {
  add("gloss_enabled", "gloss", "讀取後自動校正", b.gloss_enabled);
  add("gloss_check", "gloss", "最終檢查（AI）", b.gloss_check);
  add("gloss_mode", "gloss", "最終檢查用的 AI", b.gloss_mode, b.gloss_mode === "custom" ? "另外設定" : "沿用主要 AI");
  add("gloss_ai.provider", "gloss", "最終檢查 AI 服務商", b.gloss_ai.provider, pl(b.gloss_ai.provider));
  add("gloss_ai.model", "gloss", "最終檢查模型", b.gloss_ai.model);
  add("gloss_ai.key", "gloss", "最終檢查 API Key", b.gloss_ai.clear_key ? "clear" : b.gloss_ai.key ? "new" : "", b.gloss_ai.clear_key ? "清除" : b.gloss_ai.key ? "填入新的金鑰" : "不變");
}

function glossSync(f) {
  $("#glossOpts", f).hidden = !$("[name=gloss_check]", f).checked;
  $("#glossCustom", f).hidden = $("[name=gloss_mode]:checked", f)?.value !== "custom";
}

const glossTermLines = (g) => g.terms.map((t) => t.term + (t.aliases?.length ? "=" + t.aliases.join("、") : "")).join("\n");

function glossBoxHtml(g) {
  const lb = (f) => g.labels?.[f] || f;
  const todo = g.edits.filter((e) => !e.status);
  const done = g.edits.filter((e) => e.status);
  const termOpts = g.terms.map((t) => `<option>${esc(t.term)}</option>`).join("");
  return `
    <h4 style="margin:4px 0">待確認的新名詞（${g.pending.length}）</h4>
    ${g.pending.length ? `<table class="t"><tr><th>位置</th><th>讀到</th><th>來源</th><th>這是…</th></tr>${g.pending.map((x, i) => `<tr>
      <td>${esc(lb(x.field))}</td><td><b>${esc(x.value)}</b></td><td class="muted">${esc(x.job || "")} ${esc(x.time || "")}</td>
      <td><button type="button" class="small" data-gp="${i}" data-act="add">新名詞，加入名詞庫</button>
        ${g.terms.length ? `<select data-gpterm="${i}" style="width:auto">${termOpts}</select><button type="button" class="small" data-gp="${i}" data-act="alias">是左邊這個詞的誤讀</button>` : ""}
        <button type="button" class="small" data-gp="${i}" data-act="ignore">不是名詞，不再問</button></td></tr>`).join("")}</table>`
      : `<p class="muted">沒有。AI 讀到名詞庫裡沒有的尺寸部位名稱時會列在這裡，請你決定要不要加入。</p>`}
    <h4 style="margin:12px 0 4px">你辨識後手改的字（待分類 ${todo.length}）</h4>
    ${todo.length ? `<table class="t"><tr><th>時間／單號</th><th>位置</th><th>AI 讀的 → 你改的</th><th>分類</th></tr>${todo.map((e) => `<tr data-eid="${esc(e.id)}">
      <td class="muted">${esc(e.time || "")}<br>${esc(e.job || "")}</td><td>${esc(e.label || lb(e.field))}</td>
      <td>${esc(e.before)}<br>→ <b>${esc(e.after)}</b></td>
      <td><div class="row">標準寫法 <input data-eterm value="${esc(e.seg_after || "")}" style="width:120px"> 誤讀 <input data-ealias value="${esc(e.seg_before || "")}" style="width:120px"></div>
        <button type="button" class="small" data-ecls="misread">辨識錯誤：寫進名詞庫</button>
        <button type="button" class="small" data-ecls="messy">字跡潦草：例外，不入庫</button></td></tr>`).join("")}</table>`
      : `<p class="muted">沒有。AI 辨識後你在畫面上改過的字（尺寸部位、量法、品名、主副料、備註、副料）會記在這裡。</p>`}
    ${done.length ? `<details><summary>已分類 ${done.length} 筆</summary><table class="t">${done.slice(-50).reverse().map((e) =>
      `<tr><td class="muted">${esc(e.time || "")}</td><td>${esc(e.label || lb(e.field))}</td><td>${esc(e.before)} → ${esc(e.after)}</td><td>${e.status === "misread" ? "辨識錯誤" : "字跡潦草"}</td></tr>`).join("")}</table></details>` : ""}
    <h4 style="margin:12px 0 4px">名詞庫（${g.terms.length} 個）</h4>
    <p class="muted" style="margin-top:0">一行一個：<b>標準寫法=誤讀1、誤讀2</b>（例：打攬高=打覽高、打纜高）。讀到誤讀會自動改成標準寫法。</p>
    <div class="row"><textarea data-gterms class="code" rows="6" style="flex:1">${esc(glossTermLines(g))}</textarea></div>
    <div class="row"><button type="button" data-gsave>儲存名詞庫</button>
      <span class="spacer"></span><button type="button" data-gexport title="不含設定與 API Key">匯出校正檔與 API 紀錄…</button></div>
    ${g.log.length ? `<details><summary>最近的自動校正（${g.log.length} 筆）</summary><table class="t">${g.log.slice(-30).reverse().map((x) =>
      `<tr><td class="muted">${esc(x.time)}</td><td>${esc(x.job)}</td><td>${esc(x.field)}</td><td>${esc(x.before)} → <b>${esc(x.after)}</b></td><td class="muted">${esc(x.how)}</td></tr>`).join("")}</table></details>` : ""}`;
}

async function bindGlossBox(box, g) {
  if (!box) return;
  if (!g) { try { g = await api("/api/glossary"); } catch (e) { box.innerHTML = `<p class="note">名詞庫讀取失敗：${esc(e.message)}</p>`; return; } }
  box.innerHTML = glossBoxHtml(g);
  const act = async (url, body, msg) => {
    const j = await busy("儲存中…", () => post(url, body));
    if (j) { bindGlossBox(box, j); toast(msg); }
  };
  $$("[data-gp]", box).forEach((b) => (b.onclick = () => {
    const x = g.pending[+b.dataset.gp], term = $(`[data-gpterm="${b.dataset.gp}"]`, box)?.value || "";
    act("/api/glossary/pending", { value: x.value, field: x.field, action: b.dataset.act, term },
      { add: `已加入名詞「${x.value}」`, alias: `「${x.value}」記成「${term}」的誤讀`, ignore: "以後不再問" }[b.dataset.act]);
  }));
  $$("[data-ecls]", box).forEach((b) => (b.onclick = () => {
    const tr = b.closest("tr"), term = $("[data-eterm]", tr).value.trim(), alias = $("[data-ealias]", tr).value.trim();
    if (b.dataset.ecls === "misread" && (!term || !alias)) return toast("請填標準寫法與誤讀", true);
    act("/api/glossary/edit", { id: tr.dataset.eid, status: b.dataset.ecls, term, alias },
      b.dataset.ecls === "misread" ? `已寫進名詞庫：${esc(alias)} → ${esc(term)}` : "已記為字跡潦草（例外）");
  }));
  $("[data-gsave]", box).onclick = () => {
    const rows = $("[data-gterms]", box).value.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
      const i = l.indexOf("=");
      return i < 0 ? { term: l, aliases: [] } : { term: l.slice(0, i).trim(), aliases: l.slice(i + 1).split(/[,，、\s]+/).filter(Boolean) };
    });
    act("/api/glossary/terms", { rows }, `名詞庫已儲存（${rows.length} 個）`);
  };
  $("[data-gexport]", box).onclick = async () => {
    const j = await busy("匯出中…", () => post("/api/glossary/export"));
    if (!j) return;
    const d = new Date(), pad = (n) => String(n).padStart(2, "0");
    const name = `NET製單助手_校正與API紀錄_${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}.json`;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(j, null, 1)], { type: "application/json" }));
    link.download = name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    toast(`已匯出：${esc(name)}（存在「下載」資料夾，不含設定與 API Key）。請把這個檔傳給管理程式的人。`, false, 12000);
  };
}
