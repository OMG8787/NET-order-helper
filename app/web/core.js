"use strict";
// 共用工具、API、載入狀態、上方標籤與右下角額度。載入順序（index.html）：core.js → job.js → comment.js → actions.js → settings.js → help.js → app.js；全部共用同一個全域範圍。
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const S = { settings: null, jobs: [], job: null, preview: null, page: 0, cropKey: null, tab: "basic" };
const CROP_COLORS = { style: "#e5484d", fabric: "#1f9d55", colors: "#1f6feb", sizechart: "#c26a00" };

// ---------- API ----------
async function api(path, opt = {}) {
  let r;
  try { r = await fetch(path, opt); } catch { serverGone(); throw Object.assign(new Error(GONE_MSG), { gone: true }); }
  const j = await r.json().catch(() => ({ error: `伺服器回應異常（${r.status}）` }));
  if (j.locked) checkUpdate();  // 程式因為有新版上鎖了：馬上跳更新畫面（被關掉也會再跳）
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
}
// 連不到背後的程式（黑色視窗被關掉、程式結束）：只留一則說明，不要每按一下就疊一則「Failed to fetch」
const GONE_MSG = "程式已經關閉，畫面連不到。請關掉這個視窗，重新開啟「NET製單助手」。";
let goneToast = null;
function serverGone() {
  if (goneToast?.isConnected) return;
  goneToast = toast(GONE_MSG, true, 24 * 3600 * 1000);
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) });

// 開著的 <dialog>（設定頁等）在瀏覽器最上層，提示與「處理中」要放進去才看得到，不然會被蓋住（使用者回報「儲存沒反應」）
function topHost(el) {
  const host = [...document.querySelectorAll("dialog[open]")].pop() || document.body;
  if (el.parentElement !== host) host.append(el);
}
function toast(msg, err = false, ms = 6000) {
  if (goneToast?.isConnected && String(msg).includes(GONE_MSG)) return goneToast;  // 程式已關閉的說明只留一則
  topHost($("#toast"));
  const d = document.createElement("div");
  if (err) d.className = "err";
  d.innerHTML = msg;
  $("#toast").append(d);
  setTimeout(() => d.remove(), ms);
  return d;
}
async function busy(text, fn) {
  $("#busyText").textContent = text;
  topHost($("#busy"));
  $("#busy").hidden = false;
  try { return await fn(); }
  catch (e) { toast(esc(e.message), true, 12000); }
  finally { $("#busy").hidden = true; }
}

// ---------- 新版：一定要更新才能繼續用 ----------
// 以前（使用者原話：「不要自動更新使用者端的版本，要詢問是否更新」）有「稍後」；
// 使用者 2026-12-15 改成：「如有版號需要更新要改成更新後才能繼續使用」→ 查到新版就蓋住整個畫面，只能按「現在更新」。
// 仍然不會自動下載：要使用者按；連不上 GitHub（查不到新版）時照常使用。原始碼執行（開發）不會查到新版。
async function checkUpdate() {
  if ($("#updBar")) return true;
  const u = await api("/api/update").catch(() => null);
  const a = u?.available;
  if (!a) return false;
  if ($("#updBar")) return true;  // 等回應時別的呼叫已經放了
  const bar = document.createElement("div");
  bar.id = "updBar";
  bar.className = "updBlock";
  // 小彩蛋（使用者 2026-12-15：「這只是開玩笑小彩蛋」）：按「否」兩次後只剩「是」；任何一個「是」都直接更新，不會收費
  const STAGES = [
    { title: "偵測到新版，是否更新", no: "否，將無法繼續使用" },
    { title: "選否依然要付費", no: "否，不可能付費" },
    { title: "沒得選!!!", no: "" }];
  bar.innerHTML = `<div class="updCard"><h2 id="updTitle"></h2>
    <p class="muted">新版 v${esc(a.version)}（目前 v${esc(u.current)}）。更新完才能繼續使用；設定、API Key、範本、名詞庫與工作紀錄都會保留。</p>
    ${a.notes ? `<pre class="updNotes">${esc(a.notes)}</pre>` : ""}
    <p class="note">剛才輸入的內容會自動存檔，更新後可以接著做。如果正在 AI 辨識，請等它跑完再按（按下去會中斷那一次辨識）。</p>
    <div class="row updBtns"><span class="spacer"></span><button type="button" class="updNo" id="updNo"></button><button type="button" class="updYes" id="updNow">是，付費解鎖</button></div>
    <p class="muted" id="updMsg"></p></div>`;
  $$("dialog[open]").forEach((d) => d.close());  // 設定等對話框在瀏覽器最上層，不關掉會蓋在更新畫面上面
  document.body.append(bar);
  let stage = 0;
  const show = () => {
    const st = STAGES[stage];
    $("#updTitle").textContent = st.title;
    $("#updNo").textContent = st.no;
    $("#updNo").hidden = !st.no;
    const card = $(".updCard", bar);
    card.classList.remove("updShake"); void card.offsetWidth; if (stage) card.classList.add("updShake");
    $("#updNow").focus();
  };
  show();
  $("#updNo").onclick = () => { stage = Math.min(stage + 1, STAGES.length - 1); show(); };
  $("#updNow").onclick = async () => {
    $("#updNo").hidden = true;
    $("#updNow").disabled = true;
    $("#updNow").textContent = "下載中…";
    $("#updMsg").textContent = "下載新版中（約 1 分鐘），請不要關閉視窗。（記得付費，我會盯著你😉）";
    try {
      await post("/api/update");
      $("#updMsg").textContent = "下載完成，程式會自動關閉並開啟新版。新視窗開好後，這個視窗可以關掉。";
      $("#updNow").textContent = "更新中…";
    } catch (e) {
      $("#updMsg").textContent = `更新失敗：${e.message}。請確認網路後再按一次。`;
      $("#updNow").disabled = false;
      $("#updNow").textContent = "再試一次";
    }
  };
  return true;
}

// 使用中也一直看有沒有新版（問的是本機程式，GitHub 由 updater.py 每 5 分鐘查）；剛開啟時背景查詢要幾秒，先多問幾次
function watchUpdate() {
  for (const sec of [0, 3, 10]) setTimeout(() => checkUpdate(), sec * 1000);
  setInterval(() => checkUpdate(), 15 * 1000);
}

// ---------- 載入 ----------
async function loadState() {
  const j = await api("/api/state");
  S.settings = j.settings;
  S.jobs = j.jobs;
  S.version = j.version;  // 更新後導覽（help.js checkWhatsNew）比對 seen_version 用
  if (j.version) $("#appVer").textContent = "v" + j.version;
  renderHeader();
  renderJobs();
}
// 有填金鑰的服務商＝會使用的服務商（不用另外勾選）
const keyCount = (s, k) => (Array.isArray(s.api_keys?.[k]) ? s.api_keys[k].length : s.api_keys?.[k] ? 1 : 0);
const keyedProvs = (s) => Object.keys(s.providers).filter((k) => keyCount(s, k));
const hasAnyKey = (s) => keyedProvs(s).length > 0;
// 今日剩餘次數（有填每日免費次數才算得出來）：該服務商所有模型、所有金鑰加總
function remainText(s, k) {
  const u = s.usage?.[k];
  if (!u) return "";
  // 只算「AI 使用順序」裡這家的格子（usage_forecast），跟右下角的「全部約 M 份」同一個來源；不在順序裡的模型／金鑰不算
  const sl = (s.usage_forecast?.slots || []).filter((x) => x.prov === k && !x.exhausted && x.est !== null);
  if (sl.length) return `約可再讀 ${sl.reduce((a, x) => a + x.est, 0)} 份`;
  const rows = u.models.flatMap((m) => m.keys);
  const rem = rows.map((r) => r.remaining).filter((x) => x !== null && x !== undefined);
  return rem.length ? `今日剩 ${rem.reduce((a, x) => a + x, 0)} 次` : "";
}
function untilText(ts) {
  const sec = Math.max(0, ts - Date.now() / 1000), h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
  const d = new Date(ts * 1000);
  return `${d.toDateString() !== new Date().toDateString() ? "明天 " : ""}${d.toTimeString().slice(0, 5)}（還有 ${h ? h + " 小時 " : ""}${m} 分）`;
}
// 約可再讀幾份：不到 1 份但還能呼叫時說清楚（使用者 2026-12-18 看到「約 0 份」以為不能用；實際還是會先用這格）
const runsText = (est, left) => est !== 0 ? `約 ${est} 份` : left ? `不到 1 份（還可呼叫 ${left} 次）` : "不到 1 份";
// 照使用順序的一格（模型＋金鑰）顯示名稱
const slotName = (s, x) => `${x.model}${keyCount(s, x.prov) > 1 || x.name ? ` 金鑰${x.key}${x.name ? "（" + x.name + "）" : ""}` : ""}`;
// 右下角額度小提示：照「AI 使用順序」目前用到的那一格（模型＋金鑰），今天約再讀幾份就換下一順位、全部約可讀幾份、多久後重置
//   （預估在 usage.usage_forecast；Gemini 依美西午夜重置＝台灣冬令 16:00／夏令 15:00）
function renderQuota() {
  const s = S.settings, el = $("#quotaChip"), f = s?.usage_forecast;
  if (!s || !el) return;
  el.hidden = !f?.slots?.length;
  if (el.hidden) return;
  const cur = f.current !== null ? f.slots[f.current] : null;
  const parts = [];
  if (!cur) parts.push("使用順序的額度今天都用完了");
  else if (cur.est === null) parts.push(`<b>${esc(slotName(s, cur))}</b> 剩餘份數：用過後會自動估算`);
  else parts.push(`<b>${esc(slotName(s, cur))}</b> ${cur.est === 0 ? `剩${runsText(0, cur.left)}，用完` : `約再 ${cur.est} 份`}換下一順位`);
  if (f.total_files !== null) parts.push(`全部約 ${f.total_files} 份${f.unknown ? "以上" : ""}`);
  const reset = cur?.reset || f.slots[0].reset;
  if (reset) parts.push(esc(untilText(reset).replace("（", " 重置（")));
  el.innerHTML = parts.join(`<span class="qsep">｜</span>`);
  el.title = "照「AI 使用順序」估計今天還能讀幾份檔案（每份平均用量 ÷ 剩餘額度；按一下開設定看明細）";
}
function renderHeader() {
  renderQuota();
  const s = S.settings;
  const provs = keyedProvs(s);
  // 使用順序裡有金鑰的模型（前 3 個）＋每家剩餘額度
  const ch = (s.chain_resolved || []).map(chainParse).filter((c) => keyCount(s, c.p));
  const names = ch.slice(0, 3).map((c) => `${s.providers[c.p]?.label || c.p} ${c.m}`).join(" → ") + (ch.length > 3 ? ` …共 ${ch.length} 個` : "");
  const rem = provs.map((k) => (remainText(s, k) ? `${s.providers[k].label} ${remainText(s, k)}` : "")).filter(Boolean).join("，");
  $("#aiBadge").textContent = !provs.length ? "AI：還沒填 API Key" : !ch.length ? "AI：使用順序沒有可用的模型（請到設定加入）"
    : `AI：${names}${rem ? `（${rem}）` : ""}`;
  $("#aiBadge").title = $("#aiBadge").textContent;  // 太長被截斷時，滑鼠停著看全文
  const tpl = s.template_path ? s.template_path.split(/[\\/]/).pop() : "尚未設定（拖入 .xlsx）";
  $("#tplBadge").textContent = `範本：${tpl}`;
  $("#tplBadge").title = $("#tplBadge").textContent;
  renderHelper();
}
// 工作清單依建立日期分組；還沒辨識＝淺黃色（todo）、辨識過＝綠色（done）；每組可「一起辨識」還沒辨識的
const jobTodo = (j) => ["新檔", "待辨識"].includes(j.status);
const jobDone = (j) => !jobTodo(j) && j.status !== "沒有頁面";
function renderJobs() {
  const groups = [];
  for (const j of S.jobs) {
    const day = j.created.slice(0, 10);
    if (groups.at(-1)?.day !== day) groups.push({ day, jobs: [] });
    groups.at(-1).jobs.push(j);
  }
  const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  $("#jobList").innerHTML = groups.map(({ day, jobs }) => {
    const todo = jobs.filter(jobTodo).length;
    return `<div class="jobDay"><span>${day.slice(5).replace("-", "/")}${day === today ? "（今天）" : ""}</span>
      <small>${todo ? `未辨識 ${todo}／` : ""}共 ${jobs.length} 份</small>
      ${todo ? `<button class="small primary" data-batch="${day}" title="依序用 AI 辨識這天還沒辨識的 ${todo} 份">▶ 一起辨識 ${todo} 份</button>` : ""}</div>`
      + jobs.map((j) => `
    <div class="job ${jobTodo(j) ? "todo" : jobDone(j) ? "done" : ""} ${S.job && S.job.id === j.id ? "on" : ""}" data-id="${j.id}">
      <b>${esc(j.style_no || j.source)}</b>
      <small>${j.size_type ? `<span class="badge">${esc(S.settings.size_types?.[j.size_type]?.label || j.size_type)}</span> ` : ""}${esc(j.product_name)} ${esc(j.status)}${j.doubts ? `・存疑 ${j.doubts}` : ""}</small><br>
      <small>${esc(j.created.replace("T", " "))}</small>
    </div>`).join("");
  }).join("") || `<p class="muted" style="padding:10px">還沒有工作</p>`;
  $$(".job").forEach((el) => (el.onclick = () => openJob(el.dataset.id)));
  $$("[data-batch]").forEach((b) => (b.onclick = () => doBatchExtract(S.jobs.filter((j) => j.created.startsWith(b.dataset.batch) && jobTodo(j)))));
}

async function openJob(id) {
  const j = await api(`/api/jobs/${id}`);
  S.job = j.job;
  S.preview = j.preview;
  S.page = 0;
  S.cropKey = null;
  $("#empty").hidden = true;
  $("#jobView").hidden = false;
  renderJobs();
  renderJob();
}

