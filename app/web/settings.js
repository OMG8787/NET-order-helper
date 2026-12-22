"use strict";
// 設定頁（金鑰、使用順序、用量、匯出入、儲存確認）。載入順序（index.html）：core.js → job.js → comment.js → actions.js → settings.js → help.js → app.js；全部共用同一個全域範圍。
// ---------- 設定 ----------
// 使用順序每一列的模型下拉選單（建議清單＋線上清單＋自行輸入）
function modelSelect(k, v, s, cur, i) {
  const known = new Set(v.catalog.map(([id]) => id));
  const online = (s.online_models?.[k] || []).filter((id) => !known.has(id));
  const opt = (id, label) => `<option value="${esc(id)}" ${id === cur ? "selected" : ""}>${esc(label)}</option>`;
  const inList = !cur || known.has(cur) || online.includes(cur);
  return `<select data-cmodel="${i}">
    ${!v.catalog.length && !online.length && !cur ? `<option value="" selected>（先按下方「從 AI 公司取得最新模型清單」）</option>` : ""}
    <optgroup label="建議（能讀 PDF／圖片）">${v.catalog.map(([id, label]) => opt(id, `${label}　${id}`)).join("")}</optgroup>
    ${online.length ? `<optgroup label="線上清單（從 AI 公司取得）">${online.map((id) => opt(id, id)).join("")}</optgroup>` : ""}
    ${!inList ? `<optgroup label="目前設定">${opt(cur, cur)}</optgroup>` : ""}
    <option value="__custom__">其他（自行輸入）…</option></select>
    <input data-ccustom="${i}" placeholder="輸入模型 ID" hidden>`;
}
// 模型旁的提示：所有金鑰都用完＝今日額度用完；部分用完列出哪幾支
function quotaNote(s, k, m) {
  const row = s.usage?.[k]?.models.find((x) => x.model === m);
  const ex = (row?.keys || []).filter((r) => r.exhausted);
  if (!m || !ex.length) return "";
  const t = Math.max(...ex.map((r) => r.exhausted));
  const hm = untilText(t).replace(/（.*/, "");
  return `<span class="badge warn">${ex.length === row.keys.length ? "今日額度用完" : `金鑰 ${ex.map((r) => r.key + (r.name ? "（" + esc(r.name) + "）" : "")).join("、")} 今日額度用完`}，${hm} 恢復</span>`;
}
// 設定頁的「今日用量」表：每個模型 × 每支金鑰，今天用幾次、多少 token、剩幾次（填了每日免費次數才算）、何時重置
const fmtN = (n) => Number(n || 0).toLocaleString("en-US");
function rateText(r) {
  const out = [];
  if (r.requests_remaining !== undefined) out.push(`這段期間剩 ${fmtN(r.requests_remaining)}${r.requests_limit ? "／" + fmtN(r.requests_limit) : ""} 次`);
  if (r.tokens_remaining !== undefined) out.push(`剩 ${fmtN(r.tokens_remaining)} tokens`);
  const reset = r.requests_reset || r.tokens_reset;
  if (reset && reset > Date.now() / 1000) out.push(`${untilText(reset).replace(/^.*（還有 /, "").replace("）", "")}後恢復`);
  return out.join("，");
}
// 撞到上限（429）時記下的用量平均：每日／每分鐘約多少次、多少 tokens
function learnedText(m) {
  const L = m.learned || {}, d = L.daily, r = L.rate;
  const out = [];
  if (d) out.push(`每日約 ${fmtN(d.requests)} 次／${fmtN(d.tokens)} tokens（${d.n} 筆）`);
  if (r) out.push(`每分鐘約 ${fmtN(r.requests)} 次／${fmtN(r.tokens)} tokens（${r.n} 筆）`);
  return out.length ? `<div class="muted learned" title="遇到「今日額度用完／請求太頻繁」時記下當時用了多少，取最大的一筆，且不低於單日實際用過的量">推算上限：${out.join("；")}</div>` : "";
}
function usageTable(s, k) {
  const u = s.usage?.[k];
  if (!u) return `<p class="muted usageNote">填入金鑰並儲存後，這裡會顯示今天的用量。</p>`;
  const lim = s.free_limits?.[k] || {}, tlim = s.free_token_limits?.[k] || {};
  const est = (r) => r.exhausted ? `<span class="badge warn">今日已用完</span>` : r.est_runs !== null && r.est_runs !== undefined ? `<b>${runsText(r.est_runs, r.remaining)}</b>` : `<span class="muted">—</span>`;
  return `<table class="t usage"><tr><th>模型</th><th>每日免費次數</th><th>每日免費 tokens</th><th>金鑰</th><th>今天已用</th><th>tokens（輸入／輸出）</th><th>剩餘</th><th>約可再讀</th></tr>
    ${u.models.map((m, mi) => m.keys.map((r, ri) => `<tr>${ri ? "" : `<td rowspan="${m.keys.length}">${esc(m.model)}${learnedText(m)}</td>
      <td rowspan="${m.keys.length}"><input type="number" min="0" name="limit_${k}_${mi}" data-limit-model="${esc(m.model)}" value="${lim[m.model] ?? ""}" placeholder="${m.limit_src === "learned" ? "推算 " + m.limit : "不知道"}" style="width:76px"></td>
      <td rowspan="${m.keys.length}"><input type="number" min="0" step="1000" name="tlimit_${k}_${mi}" data-tlimit-model="${esc(m.model)}" value="${tlim[m.model] ?? ""}" placeholder="${m.token_limit_src === "learned" ? "推算 " + m.token_limit : "不知道"}" style="width:100px"></td>`}
      <td class="nw">金鑰 ${r.key}${r.name ? "（" + esc(r.name) + "）" : ""}</td><td class="num nw">${r.requests} 次</td><td class="num">${fmtN(r.total)}（${fmtN(r.input)}／${fmtN(r.output)}）</td>
      <td>${r.exhausted ? `<span class="badge warn">今日已用完</span>` : [r.remaining !== null && r.remaining !== undefined ? `${r.remaining} 次` : "", r.tokens_left !== null && r.tokens_left !== undefined ? `${fmtN(r.tokens_left)} tokens` : ""].filter(Boolean).join("<br>") || `<span class="muted">—</span>`}
        ${rateText(r.rate || {}) ? `<div class="muted">${esc(rateText(r.rate))}${r.est_short !== null && r.est_short !== undefined ? `，約可 ${r.est_short} 份` : ""}</div>` : ""}</td>
      <td class="num">${est(r)}</td></tr>`).join("")).join("")}</table>
    <p class="muted usageNote">每日額度重置：${untilText(u.reset)}${k === "gemini" ? "（Gemini 依美西時間午夜重置）" : ""}。「每日免費次數」「每日免費 tokens」請照 AI 公司網站上這個模型的每日上限填；不知道可空白——遇到「今日額度用完」時程式會記下當時用了多少，空白的格子就用這些紀錄推算（顯示「推算 N」）；「約可再讀」＝剩餘 ÷ 每份檔案的平均用量（見下方），是大約的份數。多台電腦共用同一支金鑰時，這裡只算得到本機用量（AI 公司是合併算的），剩餘會比實際多。</p></p>`;
}
// 照「AI 使用順序」每一格（模型＋金鑰）今天約可再讀幾份、目前用到哪格、全部約幾份（usage.usage_forecast）
function forecastTable(s) {
  const f = s.usage_forecast;
  if (!f?.slots?.length) return "";
  const cell = (x) => x.exhausted ? `<span class="badge warn">今日已用完</span>` : x.est === null ? `<span class="muted">不知道上限</span>` : runsText(x.est, x.left);
  return `<table class="t"><tr><th>順位</th><th>AI／模型＋金鑰</th><th>今天約可再讀</th></tr>
    ${f.slots.map((x, i) => `<tr${i === f.current ? ' class="cur"' : ""}><td class="num">${i + 1}${i === f.current ? "（目前）" : ""}</td>
      <td>${esc(s.providers[x.prov]?.label || x.prov)} ${esc(slotName(s, x))}</td><td class="num">${cell(x)}</td></tr>`).join("")}
    <tr><td></td><td><b>全部用完</b></td><td class="num"><b>${f.total_files === null ? "—" : `約 ${f.total_files} 份${f.unknown ? "以上" : ""}`}</b></td></tr></table>
    ${f.unknown ? `<p class="muted">有 ${f.unknown} 格不知道每日上限（沒填、也還沒撞到過上限），沒算進全部；填了「每日免費 tokens／次數」或撞到一次上限後就會算。</p>` : ""}`;
}
// 最近 N 天的平均用量（每次讀取都記；超過保留天數的紀錄會刪掉，所以平均會變動）
function statsBox(s) {
  const st = s.usage_stats;
  if (!st) return "";
  const rows = Object.values(st.types || {});
  const span = st.days ? `最近 ${st.days} 天` : "全部紀錄";  // days＝API 用量紀錄保留天數；0＝永久保留
  if (!rows.length) return `<div class="statsBox"><b>平均用量（${span}）</b><p class="muted">還沒有紀錄。辨識幾次之後，這裡會算出平均每次用多少 tokens，並估計免費額度約可再讀幾份檔案。</p></div>`;
  return `<div class="statsBox"><b>平均用量（${span}，共 ${st.calls} 次 AI 呼叫）</b>
    <table class="t"><tr><th>動作</th><th>次數</th><th>平均每次 tokens</th><th>平均每次呼叫 AI</th><th>最少～最多</th></tr>
    ${rows.map((t) => `<tr><td>${esc(t.label)}</td><td class="num">${t.runs}</td><td class="num"><b>${fmtN(t.avg_tokens)}</b></td><td class="num">${t.avg_calls} 次</td><td class="num">${fmtN(t.min)}～${fmtN(t.max)}</td></tr>`).join("")}</table>
    ${st.files ? `<p>平均<b>每份檔案</b>：<b>${fmtN(st.file_tokens)}</b> tokens、呼叫 AI ${st.file_calls} 次（共 ${st.files} 份檔案；全部用量含複檢、重讀、評語 ÷ 檔案數）</p>` : ""}
    ${forecastTable(s)}
    <p class="muted usageNote">每次讀取都會記錄；${st.days ? `紀錄只留最近 ${st.days} 天（＝「輸出」區的「API 用量紀錄保留天數」，第 ${st.days + 1} 天起刪掉最舊那天），所以平均值會隨時間變動` : "紀錄永久保留（「輸出」區的「API 用量紀錄保留天數」設 0），平均算全部紀錄"}。有開複檢時一次辨識會呼叫 AI 2～3 次，平均會比較高。</p></div>`;
}
// 金鑰清單：畫面只看得到遮罩，送回 [{keep: 原本第幾支, name} | {new: 新金鑰, name}]
// 名稱（使用者原話：「金鑰本身存入的時候要可以命名，這樣才知道此金鑰使用哪裡的，可以自由打"VIVI的金鑰"、"ABC專用"」）
const keyId = (x) => x.fp || x.id;  // 已存的用指紋、新填的用暫時編號（使用順序指定金鑰時對得回去）
const keyText = (x, j) => `金鑰 ${j + 1}${x.name ? "：" + x.name : ""}${x.mask ? "（" + x.mask.replace("已設定 ", "") + "）" : "（新）"}`;
function keyRows(k, list) {
  return list.map((x, i) => `<div class="keyRow" data-k="${k}" data-i="${i}"><b>金鑰 ${i + 1}</b>
    <input data-kname value="${esc(x.name || "")}" placeholder="名稱，例：VIVI的金鑰" maxlength="40" style="width:150px">
    ${x.new !== undefined ? `<input type="password" data-newkey="${k}_${i}" value="${esc(x.new)}" placeholder="貼上 API Key" autocomplete="off" style="flex:1;min-width:160px">`
      : `<span class="mask">${esc(x.mask)}</span>`}
    <button type="button" class="small" data-kmove="-1" ${i ? "" : "disabled"} title="往前（優先使用）">↑</button>
    <button type="button" class="small" data-kmove="1" ${i < list.length - 1 ? "" : "disabled"} title="往後">↓</button>
    <button type="button" class="small danger" data-kdel>刪除</button></div>`).join("")
    + `<button type="button" class="small" data-kadd="${k}">＋ 新增金鑰</button>`;
}
// AI 使用順序：每列＝服務商＋模型＋金鑰，存成 ai_chain＝["gemini:gemini-2.5-flash#金鑰指紋", ...]。
// 金鑰選「全部金鑰（依序）」＝這個模型從金鑰 1 輪到最後一支；選某一支＝這一項只用那支（同模型可配不同金鑰排在不同順位）。
function chainRows(s, list, keyState) {
  return list.map((c, i) => `<div class="rank chainRow" data-ci="${i}"><b>第 ${i + 1} 個</b>
    <select data-cprov="${i}">${Object.entries(s.providers).map(([k, v]) => `<option value="${k}" ${k === c.p ? "selected" : ""}>${esc(v.label)}${keyCount(s, k) ? "" : "（未填金鑰）"}</option>`).join("")}</select>
    ${modelSelect(c.p, s.providers[c.p] || { catalog: [] }, s, c.m, i)}
    <select data-ckey="${i}" title="這一項用哪一支金鑰">${(keyState[c.p] || []).length ? `<option value="">全部金鑰（依序）</option>` : `<option value="">（還沒有金鑰）</option>`}
      ${(keyState[c.p] || []).map((x, j) => `<option value="${esc(keyId(x))}" ${keyId(x) === c.k ? "selected" : ""}>${esc(keyText(x, j))}</option>`).join("")}</select>
    <button type="button" class="small" data-cmove="-1" ${i ? "" : "disabled"} title="往前（優先使用）">↑</button>
    <button type="button" class="small" data-cmove="1" ${i < list.length - 1 ? "" : "disabled"} title="往後">↓</button>
    <button type="button" class="small danger" data-cdel>刪除</button>${quotaNote(s, c.p, c.m)}</div>`).join("")
    + `<button type="button" class="small" data-cadd>＋ 新增模型</button>`;
}
// "服務商:模型"、"服務商:模型#金鑰指紋"（存檔）、"服務商:模型@第幾支"（送出時）
const chainParse = (x) => { const i = String(x).indexOf(":"), r = String(x).slice(i + 1).split(/[#@]/); return { p: String(x).slice(0, i), m: r[0], k: r[1] || "" }; };
const firstModel = (s, k) => s.providers[k]?.catalog?.[0]?.[0] || s.online_models?.[k]?.[0] || "";
const IMG_MODES = { same: "與檔案資料夾相同（和這一單的 Excel 放在一起）", auto: "自動：檔案資料夾\\單號\\（只有圖片分單號資料夾）", custom: "指定資料夾" };
const IMG_KINDS = { remind: "改進事項的圖", general: "一般圖片（產樣照片＋圖文說明，不含改進事項的圖）", all: "全部儲存", none: "都不儲存（輸出 Excel 時不存任何圖片）" };
const SEC_NAMES = { ai: "AI 服務", verify: "複檢", gloss: "字元辨識", names: "工廠與業務", save: "儲存路徑", out: "輸出", extract_prompt: "提示詞：辨識 PDF", comment_prompt: "提示詞：產生評語", comment_examples: "評語範例", acc_img: "副料資料圖片路徑", learn: "評語自主學習", size_types: "尺碼類型", template_map: "範本對照" };
// 把設定表單的值攤平成 {鍵: {sec, label, v, show}}，比對前後差異、列給使用者確認用
function settingsFlat(b, s) {
  const out = {};
  const short = (x) => { const t = typeof x === "boolean" ? (x ? "開" : "關") : Array.isArray(x) ? x.join("、") : String(x ?? ""); return t.length > 60 ? t.slice(0, 60) + "…" : t || "（空白）"; };
  const add = (k, sec, label, v, show) => (out[k] = { sec, label, v, show: show ?? short(v) });
  const pl = (k) => s.providers[k]?.label || k;
  for (const k of Object.keys(b.models)) {
    const ks = b.api_keys[k] || [];
    add(`key.${k}`, "ai", `${pl(k)} API Key`, ks.map((x) => [x.new !== undefined ? "new" : x.keep, x.name || ""]),
      ks.length ? ks.map((x, i) => `${i + 1}.${x.name ? x.name + " " : ""}${x.new !== undefined ? "新金鑰" : (s.api_keys[k] || [])[x.keep] || "原金鑰"}`).join("、") : "（沒有金鑰）");
    for (const [m, n] of Object.entries(b.free_limits[k] || {})) add(`limit.${k}.${m}`, "ai", `${pl(k)} ${m} 每日免費次數`, n, n === "" ? "（不知道）" : String(n));
    for (const [m, n] of Object.entries(b.free_token_limits[k] || {})) add(`tlimit.${k}.${m}`, "ai", `${pl(k)} ${m} 每日免費 tokens`, n, fmtN(n));
  }
  add("verify_enabled", "verify", "複檢文件", b.verify_enabled);
  add("verify_mode", "verify", "複檢用的 AI", b.verify_mode, b.verify_mode === "custom" ? "另外設定" : "沿用主要 AI");
  add("verify_ai.provider", "verify", "複檢 AI 服務商", b.verify_ai.provider, pl(b.verify_ai.provider));
  add("verify_ai.model", "verify", "複檢模型", b.verify_ai.model);
  add("verify_ai.key", "verify", "複檢 API Key", b.verify_ai.clear_key ? "clear" : b.verify_ai.key ? "new" : "", b.verify_ai.clear_key ? "清除" : b.verify_ai.key ? "填入新的金鑰" : "不變");
  glossFlat(b, add, pl);
  moreFlat(b, add, pl);
  const chainName = (c) => { const x = chainParse(c); return `${pl(x.p)} ${x.m}` + (x.k !== "" ? ` 金鑰${+x.k + 1}${b.api_keys[x.p]?.[+x.k]?.name ? "（" + b.api_keys[x.p][+x.k].name + "）" : ""}` : ""); };
  add("ai_chain", "ai", "AI 使用順序", b.ai_chain, b.ai_chain.length ? b.ai_chain.map(chainName).join(" → ") : "（空白）");
  add("auto_extract", "ai", "拖入 PDF 後自動辨識", b.auto_extract);
  add("factory_list", "names", "常用工廠", b.factory_list);
  add("sales_list", "names", "常用業務", b.sales_list);
  add("sender", "names", "使用者名稱（FM）", b.sender);
  add("output_dir", "save", "檔案資料夾", b.output_dir);
  add("file_subfolder", "save", "每個單號一個資料夾", b.file_subfolder);
  add("image_mode", "save", "圖片資料夾", b.image_mode, IMG_MODES[b.image_mode]);
  add("image_dir", "save", "指定的圖片資料夾", b.image_dir, b.image_dir || "（空白＝檔案資料夾\\圖片）");
  add("image_kinds", "save", "預設儲存圖片", b.image_kinds, IMG_KINDS[b.image_kinds]);
  add("image_on_export", "save", "輸出 Excel 時自動儲存圖片", b.image_on_export);
  add("round_unit", "out", "件數進位單位", b.round_unit);
  add("update_mode", "out", "日期更新尺寸", b.update_mode, b.update_mode === "both" ? "並列兩列" : "只放更新後的值");
  add("keep_days", "out", "工作紀錄保留天數", b.keep_days);
  add("usage_keep_days", "out", "API 用量紀錄保留天數", b.usage_keep_days, b.usage_keep_days ? `${b.usage_keep_days} 天` : "永久保留");
  add("comment_blocks", "out", "評語圖文說明", b.comment_blocks);
  add("notify_done", "out", "辨識完成通知", b.notify_done);
  add("comment_example", "comment_examples", "總範例", b.comment_example);
  add("comment_examples", "comment_examples", "範例", b.comment_examples, b.comment_examples.map((e) => e.key).join("、") || "（沒有）");
  add("render_dpi", "out", "頁面解析度 DPI", b.render_dpi);
  add("extract_prompt", "extract_prompt", "提示詞內容", b.extract_prompt, "（內容已修改）");
  add("comment_prompt", "comment_prompt", "提示詞內容", b.comment_prompt, "（內容已修改）");
  for (const [k, v] of Object.entries(b.size_types)) {
    const lb = s.size_types?.[k]?.label || k;
    add(`st.${k}.sizes`, "size_types", `${lb}：尺碼`, v.sizes);
    add(`st.${k}.base`, "size_types", `${lb}：基準碼`, v.base);
    add(`st.${k}.match`, "size_types", `${lb}：品名關鍵字`, v.match);
    // 代碼與跳碼逐行比對，確認清單才看得出改了哪一行
    for (const [c, x] of Object.entries(v.size_codes)) add(`st.${k}.codes.${c}`, "size_types", `${lb}：製單代碼 ${c}`, x);
    for (const [part, x] of Object.entries(v.grade_rules)) add(`st.${k}.grade.${part}`, "size_types", `${lb}：跳碼 ${part}`, x);
  }
  add("template_map", "template_map", "範本對照 JSON", b.template_map, "（內容已修改）");
  return out;
}
function openSettings(keep) {
  const s = S.settings;
  const provs = Object.entries(s.providers);
  const lines = (o) => Object.entries(o).map(([k, v]) => `${k}=${v}`).join("\n");
  $("#settingsForm").innerHTML = `
    <h2>設定</h2>
    <fieldset data-sec="ai"><legend>AI 服務</legend>
      <p class="muted" style="margin-top:0">每家 AI 只要貼金鑰並排好順序（金鑰 1、2…）；要用哪些模型、先後順序，統一在下方「AI 使用順序」設定。</p>
      ${provs.map(([k, v]) => `<div class="provBox ${keyCount(s, k) ? "on" : ""}"><div class="row"><b style="width:140px">${esc(v.label)}</b>
        <span class="muted">${keyCount(s, k) ? `已填 ${keyCount(s, k)} 支金鑰，會使用` : "沒有金鑰，不會使用"}</span></div>
        <div class="keys" data-keys="${k}"></div>
        ${keyCount(s, k) ? `<details class="usageBox" open><summary>今日用量與剩餘額度</summary>${usageTable(s, k)}</details>` : ""}
        ${Object.keys(s.quota?.[k] || {}).length ? `<div class="row" style="margin-left:148px"><button type="button" class="small" data-quota-reset="${k}">清除「今日額度用完」標記</button><span class="muted">（已加值或換了金鑰時用）</span></div>` : ""}
        </div>`).join("")}
      ${statsBox(s)}
      <h4 style="margin:12px 0 4px">AI 使用順序（可跨服務商自由搭配）</h4>
      <div class="chain" id="chainList"></div>
      <p class="muted">由上而下使用，例：Gemini 2.5 Flash → Gemini 2.5 Pro → Claude → OpenAI。<b>每個模型先用金鑰 1，失效（額度用完、太頻繁、金鑰錯誤）就換金鑰 2…；那家的金鑰都不行才換下一個模型，換到同一家的模型時又從金鑰 1 開始試</b>（金鑰有時只對某個模型失效）。右邊選某一支金鑰＝這一項只用那支（例：第 1 個 Flash＋VIVI的金鑰、第 3 個 Flash＋ABC專用）；「全部金鑰（依序）」＝照上面的輪法。</p>
      <p class="muted">對方忙碌會先自動重試。額度用完的「模型＋金鑰」當天自動跳過，隔天自動恢復（Gemini 在美西午夜重置，約台灣下午 3～4 點）。新增某家的第一支金鑰時，會自動把那家的建議模型加到最後。</p>
      <div class="row"><button type="button" id="btnTestKey">測試所有金鑰（極少量費用）</button>
        <button type="button" id="btnListModels">從 AI 公司取得最新模型清單</button>
        <label class="chk"><input type="checkbox" name="auto_extract" ${s.auto_extract ? "checked" : ""}> 拖入 PDF 後自動辨識</label></div>
      <p class="muted">API Key 只存在這台電腦的 data\\settings.json，不會上傳到 AI 服務以外的地方。每次辨識會依頁數產生費用。</p>
    </fieldset>
    <fieldset data-sec="verify"><legend>複檢</legend>
      <div class="row"><label class="chk"><input type="checkbox" name="verify_enabled" ${s.verify_enabled ? "checked" : ""}> 複檢文件：每次辨識完再讀一次比對，有不一樣的數據就重新讀取那一塊</label></div>
      <div id="verifyOpts" ${s.verify_enabled ? "" : "hidden"}>
        <div class="row"><b style="width:140px">複檢用的 AI</b>
          <label class="chk"><input type="radio" name="verify_mode" value="same" ${s.verify_mode !== "custom" ? "checked" : ""}> 沿用主要 AI</label>
          <label class="chk"><input type="radio" name="verify_mode" value="custom" ${s.verify_mode === "custom" ? "checked" : ""}> 另外設定模型與金鑰</label></div>
        <div id="verifyCustom" class="provBox" ${s.verify_mode === "custom" ? "" : "hidden"}>
          <div class="row"><b style="width:140px">服務商</b><select name="va_provider" style="width:auto">${provs.map(([k, v]) =>
            `<option value="${k}" ${(s.verify_ai?.provider || "gemini") === k ? "selected" : ""}>${esc(v.label)}</option>`).join("")}</select></div>
          <div class="row"><b style="width:140px">模型</b><input name="va_model" value="${esc(s.verify_ai?.model || "")}" placeholder="例：gemini-2.5-flash（空白＝使用順序裡這家的第一個模型）" style="flex:1"></div>
          <div class="row"><b style="width:140px">API Key</b><input name="va_key" type="password" placeholder="${esc(s.verify_ai?.key || "空白＝用主要設定裡這家的金鑰")}" style="flex:1" autocomplete="off">
            ${s.verify_ai?.key ? `<label class="chk"><input type="checkbox" name="va_clear"> 清除</label>` : ""}</div>
        </div>
        <p class="muted">流程：第 1 次辨識 → 第 2 次檢查（再讀一次比對）→ 有落差才第 3 次檢查（只重讀不同的區塊，任兩次相同的採用）→ 三次都不同才第 4 次檢查（跟前面任一次相同就採用，還是都不同的標成<b>紅色</b>）。另外設定的 AI 失效時，自動改用主要 AI。<b>額度剛好用完而沒檢查完時，畫面上方會顯示「尚未檢查完畢，需要手動檢查文件」</b>，可以等額度恢復後按「重新複檢」。複檢會多花 1～2 倍的 AI 用量。</p>
      </div>
    </fieldset>
    ${glossSettingsHtml(s, provs)}
    <fieldset data-sec="save"><legend>儲存路徑 <button type="button" class="small" onclick="post('/api/open-output')">開啟檔案資料夾</button></legend>
      <div class="row"><b style="width:140px">檔案資料夾</b><input name="output_dir" value="${esc(s.output_dir)}" style="flex:1"></div>
      <div class="row"><b style="width:140px">檔案名稱</b><span class="muted">單號.xlsx（例：71-75104.xlsx）；同名已存在會加時間，不覆蓋。</span></div>
      <div class="row"><b style="width:140px"></b><label class="chk"><input type="checkbox" name="file_subfolder" ${s.file_subfolder ? "checked" : ""}> 每個單號一個資料夾（Excel 存到 檔案資料夾\\單號\\單號.xlsx；彙總.csv 仍在檔案資料夾最外層）</label></div>
      <div class="row"><b style="width:140px">圖片資料夾</b><span class="radios">${Object.entries(IMG_MODES).map(([v, t]) =>
        `<label class="chk"><input type="radio" name="image_mode" value="${v}" ${(IMG_MODES[s.image_mode] ? s.image_mode : "same") === v ? "checked" : ""}> ${t}</label>`).join("")}</span></div>
      <div class="row" id="imgDirRow"><b style="width:140px"></b><input name="image_dir" value="${esc(s.image_dir || "")}" placeholder="指定的圖片資料夾；空白＝檔案資料夾\\圖片，例：D:\\共用\\提醒圖" style="flex:1"></div>
      <div class="row"><b style="width:140px">預設儲存圖片</b><span class="radios">${Object.entries(IMG_KINDS).map(([v, t]) =>
        `<label class="chk"><input type="radio" name="image_kinds" value="${v}" ${(s.image_kinds || "remind") === v ? "checked" : ""}> ${t}</label>`).join("")}</span></div>
      <div class="row"><b style="width:140px"></b><label class="chk"><input type="checkbox" name="image_on_export" ${s.image_on_export ? "checked" : ""}> 輸出 Excel 時自動儲存上面勾選的圖片</label></div>
      <div class="row"><span class="muted" style="margin-left:148px">圖片檔名＝單號_提醒1、單號_照片1、單號_圖文1；同一張再存不會重複，內容改過才另存一份（加時間）。「產樣與評語」也可以按「💾 儲存本單圖片」或單張「💾 存到圖片資料夾」。</span></div>
    </fieldset>
    <fieldset data-sec="names"><legend>工廠與業務</legend>
      <p class="muted">手寫的工廠、業務常被讀錯：AI 讀到的名字會跟清單比對，改成最像的那個；改過或對不上的會列進黃色存疑。一行一個（也可以用頓號分隔）。</p>
      <div class="row"><b style="width:140px">常用工廠</b><textarea name="factory_list" rows="3" style="flex:1" placeholder="例：杰鑫">${esc((s.factory_list || []).join("\n"))}</textarea><span class="muted" style="width:220px">製單的 TO 與「廠商」都填這個工廠</span></div>
      <div class="row"><b style="width:140px">常用業務</b><textarea name="sales_list" rows="3" style="flex:1" placeholder="例：劉鈺宣">${esc((s.sales_list || []).join("\n"))}</textarea><span class="muted" style="width:220px">通知單上「Sale」的人</span></div>
      <div class="row"><b style="width:140px">使用者名稱</b><input name="sender" value="${esc(s.sender || "")}" placeholder="例：蔡佳雯" style="width:200px"><span class="muted">製單 FM＝業務/使用者名稱（例：劉鈺宣/蔡佳雯）；空白＝FM 保留範本原本的字</span></div>
    </fieldset>
    <fieldset data-sec="out"><legend>輸出</legend>
      <div class="row"><b style="width:140px">Excel 範本</b><span>${esc(s.template_path || "尚未設定：把 .xlsx 拖進主畫面")}</span></div>
      <div class="row"><b style="width:140px">件數進位單位</b><input name="round_unit" type="number" min="1" value="${s.round_unit}" style="width:80px"><span class="muted">5＝四捨五入到 5 的倍數（範例檔做法）；1＝一般四捨五入</span></div>
      <div class="row"><b style="width:140px">日期更新尺寸</b><select name="update_mode" style="width:auto">
        <option value="replace" ${s.update_mode === "replace" ? "selected" : ""}>尺寸表只放更新後的值（範例檔做法）</option>
        <option value="both" ${s.update_mode === "both" ? "selected" : ""}>原/打M 與 更新後 並列兩列</option></select></div>
      <div class="row"><b style="width:140px">工作紀錄保留天數</b><input name="keep_days" type="number" min="0" value="${s.keep_days ?? 7}" style="width:80px"><span class="muted">超過天數沒動過的工作紀錄，開程式或拖入新檔時自動刪除（0＝不刪）。輸出的 Excel 與彙總表不會刪。</span></div>
      <div class="row"><b style="width:140px">API 用量紀錄保留天數</b><input name="usage_keep_days" type="number" min="0" value="${s.usage_keep_days ?? 90}" style="width:80px"><span class="muted">token 用量歷史（每次呼叫紀錄、每日用量）與「平均用量」的統計天數，跟工作紀錄分開（0＝永久保留）。</span></div>
      <div class="row"><b style="width:140px">辨識完成通知</b><label class="chk"><input type="checkbox" name="notify_done" ${s.notify_done !== false ? "checked" : ""}> 辨識完成時桌面跳通知「貨號 已經完成圖片辨識，請開始撰寫評語」</label><button type="button" class="small" id="btnTestNotify">測試通知</button></div>
      <div class="row"><b style="width:140px">評語圖文說明</b><label class="chk"><input type="checkbox" name="comment_blocks" ${s.comment_blocks ? "checked" : ""}> 開啟（評語分頁可自由加文字／圖片，並選擇放在哪個工作表、哪一格）</label></div>
      <div class="row"><b style="width:140px">頁面解析度 DPI</b><input name="render_dpi" type="number" min="100" max="400" value="${s.render_dpi}" style="width:80px"></div>
    </fieldset>
    <fieldset data-sec="extract_prompt"><legend>提示詞：辨識 PDF <button type="button" class="small" data-reset="extract_prompt">恢復預設</button></legend>
      <textarea class="prompt" name="extract_prompt">${esc(s.extract_prompt)}</textarea></fieldset>
    <fieldset data-sec="comment_prompt"><legend>提示詞：產生評語 <button type="button" class="small" data-reset="comment_prompt">恢復預設</button></legend>
      <textarea class="prompt" name="comment_prompt">${esc(s.comment_prompt)}</textarea></fieldset>
    <fieldset data-sec="comment_examples"><legend>評語範例</legend>
      <p class="muted">「產樣與評語」分頁填產樣問題（如「袖口太緊、領口太鬆」）後按「AI 產生評語」：AI 依問題找下面意思相近的簡述，照範例內文改寫，再照總範例統整成「注意事項」。</p>
      <label><b>總範例</b>（可寫 {單號}、{品名}、{使用者}，會換成這一款的貨號、品名與上面的使用者名稱）
        <textarea name="comment_example" rows="3" placeholder="例：您好我是{使用者}，這款{單號}衣服領口皺褶以及袖口太緊……">${esc(s.comment_example || "")}</textarea></label>
      <table class="t cxTable"><tr><th style="width:24%">簡述情況</th><th>範例內文</th><th style="width:50px"></th></tr>
        ${(s.comment_examples || []).map((e) => cxRow(e)).join("")}</table>
      <div class="row"><button type="button" class="small" id="btnAddCx">＋ 新增一組範例</button></div></fieldset>
    ${learnSettingsHtml(s, provs)}
    ${accImgSettingsHtml(s)}
    <fieldset class="accTplBox"><legend>副料範本（依品項分類；刪除立即生效）</legend>
      <p class="muted">常用的價格卡、主標、特殊掛卡、洗標組合（含圖片）。在工作的「基本資料 → 副料」按「存成範本…」新增，「套用範本」帶入。匯出設定時範本與圖片一起帶走。</p>
      <div data-acctpl></div>
    </fieldset>
    <fieldset data-sec="size_types"><legend>尺碼類型（拖入 PDF 時選擇） <button type="button" class="small" data-reset="size_types">全部恢復預設</button></legend>
      <p class="muted">每種類型各自的尺碼順序、基準碼、製單代碼、尺寸表跳碼。跳碼寫「部位=跳碼」，如「胸圍=1」「肩寬=1/2」「外長=1 3/4」；寫「建議」或「建議放縮」會照字寫入；「不跳」＝跟基準碼一樣；「1（XL起3/4）」＝尺碼有到 XL 時，XL 那一跳起改跳 3/4（數字尺碼可寫「1（36碼後3/4）」）；空白＝只填基準碼。辨識後品名含「品名含這些字」時，尺碼類型會自動換成那一種（只從未選／大人換）。</p>
      <div class="typeGrid">${Object.entries(s.size_types || {}).map(([k, v]) => `<div class="typeBox"><h4>${esc(v.label)}</h4>
        <label>尺碼（依序，逗號分隔）<input name="st_sizes_${k}" value="${esc((v.sizes || []).join(","))}"></label>
        <label>基準碼<input name="st_base_${k}" value="${esc(v.base || "")}"></label>
        <label>品名含這些字時自動用（逗號分隔）<input name="st_match_${k}" value="${esc((v.match || []).join(","))}" placeholder="例：長褲"></label>
        <label>製單代碼（尺碼=代碼）<textarea class="code" name="st_codes_${k}" style="min-height:90px">${esc(lines(v.size_codes || {}))}</textarea></label>
        <label>跳碼表（部位=跳碼）<textarea class="code" name="st_grade_${k}">${esc(lines(v.grade_rules || {}))}</textarea></label></div>`).join("")}</div></fieldset>
    <fieldset data-sec="template_map"><legend>進階：範本對照（JSON，換範本版型才需要改） <button type="button" class="small" data-reset="template_map">恢復預設</button></legend>
      <textarea class="code" name="template_map" style="min-height:240px">${esc(JSON.stringify(s.template_map, null, 1))}</textarea></fieldset>
    <div class="dlgbar"><button type="button" id="btnExportSettings" title="勾選要帶走的區塊（設定、API Key、範本、名詞庫、用量…）存成一個檔，帶到別台電腦匯入">匯出設定…</button><button type="button" id="btnImportSettings" title="讀入別台電腦匯出的設定檔，勾選要匯入的區塊；沒勾的不變">匯入設定…</button>
      <input type="file" id="importFile" accept=".json,application/json" hidden><span id="setDirty" class="muted"></span><span class="spacer"></span><button type="button" id="btnCancelSettings">取消</button><button type="button" class="primary" id="btnSaveSettings">儲存</button></div>`;
  const f = $("#settingsForm");
  // 金鑰清單的編輯狀態（畫面只有遮罩；新金鑰在儲存前只存在這裡）
  const keyState = Object.fromEntries(provs.map(([k]) => [k, (s.api_keys[k] || []).map((m, i) => {
    const fp = (s.key_fps?.[k] || [])[i] || "";
    return { keep: i, mask: m, fp, name: (s.key_names || {})[fp] || "" };
  })]));
  let newKeyNo = 0;
  const chainState = (s.chain_resolved || s.ai_chain || []).map(chainParse).filter((c) => c.p && c.m);
  const drawChain = () => {
    const box = $("#chainList", f);
    box.innerHTML = chainRows(s, chainState, keyState);
    $$("[data-cprov]", box).forEach((el) => (el.onchange = () => { const c = chainState[+el.dataset.cprov]; c.p = el.value; c.m = firstModel(s, el.value); c.k = ""; drawChain(); f.onchange(); }));
    $$("[data-ckey]", box).forEach((el) => (el.onchange = () => { chainState[+el.dataset.ckey].k = el.value; f.onchange(); }));
    $$("[data-cmodel]", box).forEach((el) => {
      const i = +el.dataset.cmodel, inp = $(`[data-ccustom="${i}"]`, box);
      const sync = () => { inp.hidden = el.value !== "__custom__"; if (el.value !== "__custom__") chainState[i].m = el.value; };
      el.onchange = () => { sync(); if (!inp.hidden) inp.focus(); };
      inp.oninput = () => { chainState[i].m = inp.value.trim(); };
      sync();
    });
    $$("[data-cmove]", box).forEach((b) => (b.onclick = () => {
      const i = +b.closest(".chainRow").dataset.ci, j = i + +b.dataset.cmove;
      [chainState[i], chainState[j]] = [chainState[j], chainState[i]]; drawChain(); f.onchange();
    }));
    $$("[data-cdel]", box).forEach((b) => (b.onclick = () => { chainState.splice(+b.closest(".chainRow").dataset.ci, 1); drawChain(); f.onchange(); }));
    $("[data-cadd]", box).onclick = () => {
      const k = chainState.at(-1)?.p || provs.find(([p]) => keyState[p].length)?.[0] || provs[0][0];
      chainState.push({ p: k, m: firstModel(s, k) }); drawChain(); f.onchange();
    };
  };
  const drawKeys = (k) => {
    const box = $(`[data-keys="${k}"]`, f);
    box.innerHTML = keyRows(k, keyState[k]);
    $$("[data-newkey]", box).forEach((el) => (el.oninput = () => { keyState[k][+el.closest(".keyRow").dataset.i].new = el.value; }));
    $$("[data-kname]", box).forEach((el) => {
      el.oninput = () => { keyState[k][+el.closest(".keyRow").dataset.i].name = el.value.trim(); };
      el.onchange = () => drawChain();  // 使用順序的金鑰選單跟著顯示新名稱
    });
    $$("[data-kmove]", box).forEach((b) => (b.onclick = () => {
      const i = +b.closest(".keyRow").dataset.i, j = i + +b.dataset.kmove, a = keyState[k];
      [a[i], a[j]] = [a[j], a[i]]; drawKeys(k); drawChain(); f.onchange();
    }));
    $$("[data-kdel]", box).forEach((b) => (b.onclick = () => {
      const i = +b.closest(".keyRow").dataset.i, x = keyState[k][i];
      if (x.new === undefined && !confirm(`刪除「金鑰 ${i + 1}（${x.mask}）」？（按「儲存」後才會真的刪掉）`)) return;
      keyState[k].splice(i, 1);
      chainState.forEach((c) => { if (c.p === k && c.k === keyId(x)) c.k = ""; });  // 指定這支的項目改回「全部金鑰」
      drawKeys(k); drawChain(); f.onchange();
    }));
    $("[data-kadd]", box).onclick = () => {
      keyState[k].push({ new: "", name: "", id: "new" + ++newKeyNo });
      if (!chainState.some((c) => c.p === k) && firstModel(s, k)) { chainState.push({ p: k, m: firstModel(s, k) }); drawChain(); }  // 填了誰的金鑰就用誰
      drawKeys(k); $$("[data-newkey]", box).pop().focus();
    };
  };
  const nameList = (t) => String(t || "").split(/[\n,，、]+/).map((x) => x.trim()).filter((x, i, a) => x && a.indexOf(x) === i);
  const parseLines =(t) => Object.fromEntries(t.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => { const i = l.indexOf("="); return i < 0 ? [l, ""] : [l.slice(0, i).trim(), l.slice(i + 1).trim()]; }));
  const collect = () => {
    // 鎖住（disabled）的欄位不會進 FormData，先暫時解鎖讀值再鎖回去，避免沒開編輯的區塊被存成空白
    const locked = $$("fieldset[disabled]", f);
    locked.forEach((x) => (x.disabled = false));
    const fd = new FormData(f);
    locked.forEach((x) => (x.disabled = true));
    const body = { models: {}, api_keys: {}, free_limits: JSON.parse(JSON.stringify(s.free_limits || {})),
      free_token_limits: JSON.parse(JSON.stringify(s.free_token_limits || {})),
      verify_enabled: !!fd.get("verify_enabled"), verify_mode: fd.get("verify_mode") || "same",
      verify_ai: { provider: fd.get("va_provider") || "gemini", model: String(fd.get("va_model") || "").trim(),
        key: String(fd.get("va_key") || "").trim(), clear_key: !!fd.get("va_clear") },
      auto_extract: !!fd.get("auto_extract"), output_dir: fd.get("output_dir"), image_dir: String(fd.get("image_dir") || "").trim(), image_mode: fd.get("image_mode") || "same", file_subfolder: !!fd.get("file_subfolder"),
      image_kinds: fd.get("image_kinds") || "remind", image_on_export: !!fd.get("image_on_export"), round_unit: +fd.get("round_unit") || 1,
      update_mode: fd.get("update_mode"), render_dpi: +fd.get("render_dpi") || 200,
      extract_prompt: fd.get("extract_prompt"), comment_prompt: fd.get("comment_prompt"),
      notify_done: !!fd.get("notify_done"), comment_example: String(fd.get("comment_example") || "").trim(),
      comment_examples: fd.getAll("cx_key").map((k, i) => ({ key: String(k).trim(), text: String(fd.getAll("cx_text")[i] || "").trim() })).filter((e) => e.key || e.text),
      keep_days: Math.max(0, +fd.get("keep_days") || 0), usage_keep_days: Math.max(0, Math.floor(+fd.get("usage_keep_days") || 0)), comment_blocks: !!fd.get("comment_blocks"), size_types: {},
      factory_list: nameList(fd.get("factory_list")), sales_list: nameList(fd.get("sales_list")), sender: String(fd.get("sender") || "").trim() };
    for (const [k, v] of Object.entries(s.size_types || {})) {
      body.size_types[k] = { ...v,
        sizes: String(fd.get(`st_sizes_${k}`) || "").split(/[,，、\s]+/).map((x) => x.trim().toUpperCase()).filter(Boolean),
        base: String(fd.get(`st_base_${k}`) || "").trim().toUpperCase(),
        size_codes: parseLines(fd.get(`st_codes_${k}`) || ""), grade_rules: parseLines(fd.get(`st_grade_${k}`) || ""),
        match: nameList(fd.get(`st_match_${k}`)) };
    }
    const sentKeys = (k) => keyState[k].filter((x) => x.new === undefined || x.new.trim());  // 送出的金鑰（空白的新金鑰不算）
    body.ai_chain = chainState.filter((c) => c.p && c.m && c.m !== "__custom__").map((c) => {
      const j = c.k ? sentKeys(c.p).findIndex((x) => keyId(x) === c.k) : -1;
      return `${c.p}:${c.m}` + (j >= 0 ? `@${j}` : "");
    }).filter((x, i, arr) => arr.indexOf(x) === i);
    body.backup_models = {};
    for (const [k] of provs) {
      // models／backup_models＝使用順序裡這家的模型（複檢「模型空白」、測試金鑰、舊版相容用）
      const order = body.ai_chain.map(chainParse).filter((c) => c.p === k).map((c) => c.m);
      body.models[k] = order[0] || "";
      body.backup_models[k] = order.slice(1).join(",");
      body.api_keys[k] = sentKeys(k).map((x) => (x.new !== undefined ? { new: x.new.trim(), name: x.name || "" } : { keep: x.keep, name: x.name || "" }));
      $$(`[name^="limit_${k}_"]`, f).forEach((el) => {
        const lim = (body.free_limits[k] ||= {});
        if (el.value === "") delete lim[el.dataset.limitModel]; else lim[el.dataset.limitModel] = Math.max(0, +el.value || 0);
      });
      $$(`[name^="tlimit_${k}_"]`, f).forEach((el) => {
        const lim = (body.free_token_limits[k] ||= {});
        if (el.value === "") delete lim[el.dataset.tlimitModel]; else lim[el.dataset.tlimitModel] = Math.max(0, +el.value || 0);
      });
    }
    body.template_map = JSON.parse(fd.get("template_map"));
    return Object.assign(body, glossCollect(fd), moreCollect(fd));
  };
  // ---- 鎖定編輯：每個區塊預設鎖住，按「開啟編輯」才能改；儲存前列出變更請使用者確認 ----
  if (keep !== true) S.setOpen = new Set();
  const setLock = (fs, open) => {
    fs.disabled = !open;
    fs.classList.toggle("editing", open);
    $$("legend [data-reset]", fs).forEach((b) => (b.disabled = !open));  // legend 內的鈕不受 fieldset disabled 影響
    const b = $("legend .editBtn", fs);
    b.textContent = open ? "鎖定" : "開啟編輯";
    open ? S.setOpen.add(fs.dataset.sec) : S.setOpen.delete(fs.dataset.sec);
  };
  $$("fieldset[data-sec]", f).forEach((fs) => {
    const lg = $("legend", fs);
    lg.insertAdjacentHTML("beforeend", ` <button type="button" class="small editBtn"></button><span class="secMark badge warn" hidden>已修改</span>`);
    $(".editBtn", lg).onclick = () => setLock(fs, fs.disabled);
    setLock(fs, S.setOpen.has(fs.dataset.sec));
  });
  provs.forEach(([k]) => drawKeys(k));
  drawChain();
  const syncImgDir = () => ($("#imgDirRow", f).hidden = (f.image_mode.value || "same") !== "custom");
  $$("[name=image_mode]", f).forEach((el) => el.addEventListener("change", syncImgDir));
  syncImgDir();
  // 複檢：勾選時問要沿用主要 AI 還是另外設定
  const syncVerify = () => {
    $("#verifyOpts", f).hidden = !$("[name=verify_enabled]", f).checked;
    $("#verifyCustom", f).hidden = $("[name=verify_mode]:checked", f)?.value !== "custom";
  };
  $("[name=verify_enabled]", f).addEventListener("change", (e) => {
    if (e.target.checked) {
      const custom = confirm("開啟複檢：要另外設定複檢用的模型與 API Key 嗎？\n\n按「確定」＝另外設定（另設的失效時會自動改用主要 AI）\n按「取消」＝沿用主要 AI");
      $(`[name=verify_mode][value=${custom ? "custom" : "same"}]`, f).checked = true;
    }
    syncVerify();
  });
  $$("[name=verify_mode]", f).forEach((r) => r.addEventListener("change", syncVerify));
  $$("[name=gloss_check], [name=gloss_mode]", f).forEach((r) => r.addEventListener("change", () => glossSync(f)));
  const base = settingsFlat(collect(), s);
  const changes = () => {
    let now;
    try { now = settingsFlat(collect(), s); } catch (e) { return [{ sec: "template_map", label: "範本對照", from: "", to: "（JSON 格式錯誤：" + e.message + "）" }]; }
    return Object.keys({ ...base, ...now }).filter((k) => JSON.stringify(base[k]?.v) !== JSON.stringify(now[k]?.v))
      .map((k) => ({ ...(now[k] || base[k]), from: base[k]?.show ?? "（新增）", to: now[k]?.show ?? "（刪除）" }));
  };
  const refreshDirty = () => {
    const c = changes(), secs = new Set(c.map((x) => x.sec));
    $$("fieldset[data-sec]", f).forEach((fs) => ($(".secMark", fs).hidden = !secs.has(fs.dataset.sec)));
    $("#setDirty").textContent = c.length ? `有 ${c.length} 項變更還沒儲存` : "";
    $("#btnSaveSettings").textContent = c.length ? `儲存（${c.length} 項變更）…` : "儲存";
    return c;
  };
  f.oninput = f.onchange = () => refreshDirty();
  $("#btnAddCx").onclick = () => { $(".cxTable tbody", f).insertAdjacentHTML("beforeend", cxRow({})); $$(".cxTable [name=cx_key]", f).pop().focus(); refreshDirty(); };
  $(".cxTable", f).addEventListener("click", (e) => {
    if (e.target.dataset.delcx === undefined) return;
    const tr = e.target.closest("tr");
    tr.parentNode.removeChild(tr);
    refreshDirty();
  });
  moreBind(f, refreshDirty);
  $("#btnTestNotify").onclick = () => notifyDone({ style_no: "71-12-215（測試）" }, true);
  S.settingsDirty = () => changes().length > 0;
  // 有變更就先列出來請使用者確認；回傳 true＝可以存
  const confirmChanges = (c) => new Promise((resolve) => {
    const bar = $(".dlgbar", f), old = bar.innerHTML;
    bar.innerHTML = `<div class="confirmBox"><b>請確認要儲存的變更（${c.length} 項）</b>
      <table class="t chg"><tr><th>區塊</th><th>項目</th><th>原本</th><th>改成</th></tr>${c.map((x) => `<tr><td>${esc(SEC_NAMES[x.sec] || x.sec)}</td><td>${esc(x.label)}</td><td>${esc(x.from)}</td><td>${esc(x.to)}</td></tr>`).join("")}</table>
      <div class="row"><span class="spacer"></span><button type="button" id="chgBack">返回修改</button><button type="button" class="primary" id="chgOk">確認儲存</button></div></div>`;
    const done = (v) => { bar.innerHTML = old; bindBar(); refreshDirty(); resolve(v); };
    $("#chgBack", bar).onclick = () => done(false);
    $("#chgOk", bar).onclick = () => done(true);
    $("#chgOk", bar).focus();
  });
  const saveNow = async () => {
    const j = await post("/api/settings", collect());
    S.settings = j.settings;
    renderHeader();
    if (S.job) renderJob();
  };
  const tryClose = () => {
    const c = changes();
    if (c.length && !confirm(`有 ${c.length} 項變更還沒儲存：\n${c.slice(0, 8).map((x) => "・" + (SEC_NAMES[x.sec] || "") + "／" + x.label).join("\n")}${c.length > 8 ? "\n…" : ""}\n\n確定不儲存直接關閉？（按「取消」回到設定繼續編輯）`)) return;
    $("#settingsDlg").close();
  };
  // 在按鈕列上顯示一個確認框（匯出選項、匯入摘要），按鈕回傳值
  // 回傳 [按鈕值, 勾選的 data-part 清單]（勾選框在按下按鈕、確認框收起前讀）
  const barAsk = (html, buttons) => new Promise((resolve) => {
    const bar = $(".dlgbar", f), old = bar.innerHTML;
    bar.innerHTML = `<div class="confirmBox">${html}<div class="row"><span class="spacer"></span>${buttons.map(([, label, cls], i) =>
      `<button type="button" data-ask="${i}" class="${cls || ""}">${esc(label)}</button>`).join("")}</div></div>`;
    $$("[data-ask]", bar).forEach((b) => (b.onclick = () => {
      const picks = $$("[data-part]", bar).filter((x) => x.checked).map((x) => x.dataset.part);
      bar.innerHTML = old; bindBar(); refreshDirty(); resolve([buttons[+b.dataset.ask][0], picks]);
    }));
    $$("[data-ask]", bar).pop().focus();
  });
  // 匯出／匯入的區塊勾選清單（區塊與名稱來自 server：store.EXPORT_PARTS）；only＝只列這些（匯入時＝檔案裡有的）
  const partBoxes = (only, checked) => `<div class="partList">${(S.settings.export_parts || [])
    .filter(([k]) => !only || only.includes(k))
    .map(([k, label]) => `<label><input type="checkbox" data-part="${k}" ${checked(k) ? "checked" : ""}> ${esc(label)}</label>`).join("")}</div>`;
  // 匯出：勾選的區塊存成 JSON（換電腦、或開發端只給金鑰與順序；更新版本不用，data 資料夾本來就保留）
  const doExport = async () => {
    if (changes().length) return toast("還有變更沒儲存，請先按「儲存」再匯出", true);
    const [go, parts] = await barAsk(`<b>匯出設定檔：勾選要放進檔案的區塊</b>${partBoxes(null, () => true)}
      <p class="note">勾了「API 金鑰」的檔案等於你的 AI 帳戶鑰匙：只複製到自己的電腦，<b>不要傳給別人、不要放公開的地方</b>。</p>`,
      [[false, "取消"], [true, "匯出", "primary"]]);
    if (!go) return;
    if (!parts.length) return toast("沒有勾任何區塊", true);
    const keys = parts.includes("keys");
    const j = await busy("匯出設定中…", () => post("/api/settings/export", { keys, parts }));
    if (!j) return;
    const d = new Date(), pad = (n) => String(n).padStart(2, "0");
    const all = parts.length === (S.settings.export_parts || []).length;
    const name = `NET製單助手設定_${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}${all ? "" : "_部分"}${keys ? "_含金鑰" : ""}.json`;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(j, null, 1)], { type: "application/json" }));
    link.download = name;
    document.body.append(link);
    link.click();
    link.parentNode.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    toast(`已匯出：${esc(name)}<br>存在「下載」資料夾。到另一台電腦：設定 →「匯入設定…」選這個檔。`, false, 12000);
  };
  const doImport = async (file) => {
    let obj;
    try { obj = JSON.parse(await file.text()); } catch { return toast("這個檔案不是設定檔（JSON 格式錯誤）", true); }
    if (obj?.format !== "NET製單助手設定") return toast("這不是 NET 製單助手匯出的設定檔", true);
    const nk = Object.values(obj.settings?.api_keys || {}).reduce((n, v) => n + (Array.isArray(v) ? v.filter(Boolean).length : v ? 1 : 0), 0);
    let has;  // 檔案裡有哪些區塊（判斷在 store.file_parts）
    try { has = (await post("/api/settings/import", { file: obj, peek: true })).parts; } catch (e) { return toast(esc(e.message), true); }
    if (!has.length) return toast("這個設定檔裡沒有可以匯入的區塊", true);
    const [ok, parts] = await barAsk(`<b>匯入設定檔：${esc(file.name)}</b>
      <ul><li>匯出時間：${esc(obj.exported_at || "不明")}（版本 ${esc(obj.app_version || "不明")}）</li>
      <li>API Key：${nk ? `${nk} 支（勾「API 金鑰」才會取代這台的金鑰）` : "不含（保留這台原本的金鑰）"}</li>
      <li>範本：${esc(obj.template?.name || "不含（保留這台原本的範本）")}</li></ul>
      <p>勾選要匯入的區塊（只列檔案裡有的）：</p>${partBoxes(has, () => true)}
      <p class="note">勾的設定區塊會被檔案<b>覆蓋</b>；<b>沒勾的區塊這台完全不變</b>。校正檔與 API 用量是合併，不會刪掉這台原有的。工作紀錄、輸出的 Excel 不受影響。</p>`,
      [[false, "取消"], [true, "匯入勾選的區塊", "primary"]]);
    if (!ok) return;
    if (!parts.length) return toast("沒有勾任何區塊，沒有匯入", true);
    const r = await busy("匯入設定中…", () => post("/api/settings/import", { file: obj, parts }));
    if (!r) return;
    S.settings = r.settings;
    renderHeader();
    if (S.job) renderJob();
    openSettings(true);
    toast(`已匯入設定（目前共 ${r.keys} 支 API Key）${r.notes.length ? "<br>" + r.notes.map((x) => "・" + esc(x)).join("<br>") : ""}<br>建議按「測試所有金鑰」確認可以用。`, false, 15000);
  };
  const bindBar = () => {
    $("#btnExportSettings").onclick = doExport;
    $("#btnImportSettings").onclick = () => { if (dropOk()) { $("#importFile").value = ""; $("#importFile").click(); } };
    $("#importFile").onchange = (e) => e.target.files[0] && doImport(e.target.files[0]);
    $("#btnCancelSettings").onclick = tryClose;
    $("#btnSaveSettings").onclick = async () => {
      const c = changes();
      if (!c.length) { $("#settingsDlg").close(); return toast("沒有變更，不用儲存"); }
      if (c.some((x) => x.to.startsWith("（JSON 格式錯誤"))) return toast("範本對照的 JSON 格式有誤，請先修正", true);
      if (!(await confirmChanges(c))) return;
      const btn = $("#btnSaveSettings");
      btn.disabled = true; btn.textContent = "儲存中…";
      let err = null;
      try {
        await saveNow();
      } catch (e) { err = e; }
      btn.disabled = false;
      if (!err) {
        $("#settingsDlg").close();
        return toast(`設定已儲存（${c.length} 項變更）`);
      }
      refreshDirty();
      toast("設定沒有存：" + esc(err.message), true, 20000);
      $("#setDirty").textContent = "⚠ 設定沒有存：" + err.message;  // 錯誤也寫在按鈕旁，不會漏看
    };
  };
  bindBar();
  $("#settingsDlg").oncancel = (e) => { e.preventDefault(); tryClose(); };  // Esc
  // 會立即儲存的按鈕（測試、取清單）：有其他變更先確認
  const saveFirst = async () => {
    const c = changes();
    if (c.length && !(await confirmChanges(c))) return false;
    try { if (c.length) await saveNow(); return true; } catch (e) { toast(esc(e.message), true); return false; }
  };
  // 會重畫設定頁的按鈕（恢復預設、清除額度標記）：有未存變更先提醒
  const dropOk = () => !changes().length || confirm("這個動作會重新載入設定頁，還沒儲存的變更會不見。要繼續嗎？");
  $("#btnTestKey").onclick = async () => {
    const b = collect();
    if (!provs.some(([k]) => b.api_keys[k].length)) return toast("請先在要用的 AI 按「＋ 新增金鑰」貼上金鑰", true);
    if (provs.some(([k]) => b.api_keys[k].length && !b.models[k])) return toast("有填金鑰的服務商請在「AI 使用順序」加入至少一個它的模型", true);
    if (!(await saveFirst())) return;
    const r = await busy("測試每一支金鑰（對方忙碌時會自動重試，可能要 1～2 分鐘）…", () => post("/api/test-key"));
    if (r) {
      const bad = r.results.filter((x) => !x.ok);
      toast(r.results.map((x) => `${x.ok ? "✔" : "✘"} ${esc(x.provider)} 金鑰 ${x.key}：${esc(x.note)}`).join("<br>"), bad.length > 0, 15000);
    }
    S.settings = (await api("/api/state")).settings;
    renderHeader();
  };
  $$("[data-quota-reset]", f).forEach((b) => { b.onclick = async () => {
    if (!dropOk()) return;
    S.settings = (await post("/api/quota/reset", { provider: b.dataset.quotaReset })).settings;
    openSettings(true);
    toast("已清除，下次會從使用順序第 1 個重新試");
  }; });
  $("#btnListModels").onclick = async () => {
    if (!(await saveFirst())) return;
    const j = await busy("向 AI 公司查詢可用模型…", () => post("/api/list-models"));
    if (!j) return;
    S.settings = (await api("/api/state")).settings;
    openSettings(true);  // 重畫，下拉選單會多出線上清單
    const got = Object.entries(j.models || {});
    toast(`已取得 ${got.map(([k, v]) => `${esc(S.settings.providers[k]?.label || k)} ${v.length} 個`).join("、")}可用模型，已加入下拉選單的「線上清單」`
      + (j.errors?.length ? `<br>⚠ ${j.errors.map(esc).join("<br>")}` : ""));
  };
  $$("[data-reset]", f).forEach((b) => (b.onclick = async () => {
    if (!dropOk() || !confirm("恢復成預設值？（這一項會立即儲存）")) return;
    S.settings = (await post("/api/settings/reset", { field: b.dataset.reset })).settings;
    openSettings(true);
    toast("已恢復預設並儲存");
  }));
  bindAccTplBox($("[data-acctpl]", f));
  bindGlossBox($("[data-gloss]", f));
  if (!$("#settingsDlg").open) $("#settingsDlg").showModal();
}


// 評語範例的一組（簡述情況、範例內文）
const cxRow = (e) => `<tr><td><input name="cx_key" value="${esc(e.key || "")}" placeholder="例：袖口太緊"></td>
  <td><textarea name="cx_text" rows="2" placeholder="例：此款袖口太緊導致手不好穿過，大貨請放鬆 1/4&quot;">${esc(e.text || "")}</textarea></td>
  <td><button type="button" class="small danger" data-delcx>刪</button></td></tr>`;
