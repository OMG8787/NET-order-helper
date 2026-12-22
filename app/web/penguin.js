"use strict";
// AI 處理中的等待畫面：發光進度軌道＋各步驟招牌＋站在目前步驟下的小企鵝（可點、可餵魚）。
// Penguin.run({ steps, poll, task, onError, onComplete, onStop, stopLabel, sub, onBackground }) → 回傳 task() 的結果（失敗、停止、移到背景回 undefined）
//   onBackground(promise, t0)：有給才顯示「移到背景」；按下去等待畫面關掉，task 的 promise 與開始時間交給呼叫端自己等（使用者 2026-12-15：「移動到背景運作」）
//   t0：開始時間（毫秒）。從背景叫回等待畫面時傳原本的，秒數接著算（使用者 2026-12-15：「讀2百秒才縮小，但是他重新計算」）
//   steps：[{id, label, state}]，state＝pending｜running｜completed｜skipped｜failed
//   poll：進度網址（GET 回 {steps, note, started}）或回傳同格式的函式（示範用），每 0.7 秒更新一次；沒有就只顯示 steps
const Penguin = (() => {
  const SVG = `<svg class="pg" viewBox="0 0 120 150" aria-hidden="true">
    <ellipse class="pgShadow" cx="60" cy="144" rx="34" ry="5"/>
    <g class="pgBody">
      <ellipse cx="45" cy="137" rx="11" ry="6" fill="#ffb347"/><ellipse cx="75" cy="137" rx="11" ry="6" fill="#ffb347"/>
      <g class="pgFlipL"><ellipse cx="22" cy="100" rx="9" ry="20" transform="rotate(20 22 100)" fill="#7dbfe8"/></g>
      <g class="pgFlipR"><ellipse cx="98" cy="100" rx="9" ry="20" transform="rotate(-20 98 100)" fill="#7dbfe8"/></g>
      <ellipse class="pgBelly" cx="60" cy="98" rx="40" ry="42" fill="#8fcdf2" stroke="#6fb3de" stroke-width="2"/>
      <path d="M60 62 C40 56 26 70 30 86 C33 100 48 104 60 102 C72 104 87 100 90 86 C94 70 80 56 60 62Z" fill="#fff"/>
      <ellipse cx="60" cy="118" rx="22" ry="16" fill="#fff"/>
      <path class="pgWink" d="M41 82 q7 -7 14 0" stroke="#3b3b4f" stroke-width="3.2" fill="none" stroke-linecap="round"/>
      <g class="pgEye"><circle cx="73" cy="81" r="5.5" fill="#3b3b4f"/><circle cx="75" cy="79" r="1.8" fill="#fff"/></g>
      <ellipse cx="41" cy="93" rx="6" ry="3.5" fill="#ffb3c1" opacity=".75"/><ellipse cx="80" cy="93" rx="6" ry="3.5" fill="#ffb3c1" opacity=".75"/>
      <g class="pgBeak"><path d="M54 88 Q60 84 66 88 Q60 97 54 88Z" fill="#ffa63d"/></g>
      <g class="pgHat">
        <path d="M40 52 L60 4 L80 52Z" fill="#e8b46e" stroke="#c98f45" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M47 36 L68 18 M45 44 L72 26 M52 48 L76 38 M73 36 L52 18 M75 44 L48 26 M68 48 L44 38" stroke="#c98f45" stroke-width="1.2"/>
        <path d="M30 58 C28 46 40 40 48 44 C52 36 68 36 72 44 C80 40 92 46 90 58 C90 64 84 62 82 66 C80 70 74 64 70 66 C64 70 58 64 52 67 C46 70 42 62 38 64 C33 66 30 62 30 58Z" fill="#a8e8cf" stroke="#7fcfb0" stroke-width="1.5"/>
        <circle cx="44" cy="52" r="1.8" fill="#5b4033"/><circle cx="58" cy="47" r="1.8" fill="#5b4033"/><circle cx="70" cy="54" r="1.8" fill="#5b4033"/><circle cx="80" cy="50" r="1.8" fill="#5b4033"/>
      </g>
    </g></svg>`;
  const FISH = `<svg viewBox="0 0 40 24" width="34" height="20"><path d="M4 12 Q14 0 28 12 Q14 24 4 12Z" fill="#ff9f68"/><path d="M27 12 L38 4 L36 12 L38 20Z" fill="#ff7f50"/><circle cx="11" cy="10" r="1.8" fill="#333"/></svg>`;
  const TALK = ["AI 正在努力看 PDF～", "加油加油！", "摸摸頭好舒服 (〃▽〃)", "我在幫你盯著進度喔", "表格好多格，慢慢讀～", "冰淇淋帽子很好看吧？", "等等就好囉！"];
  const YUM = ["好好吃！", "再一條～", "嗯嗯嗯 (๑´ڡ`๑)", "謝謝你！", "是鮭魚耶！", "最愛小魚了 ♥"];
  const ICON = { completed: "✔", running: "", pending: "🔒", skipped: "—", failed: "!" };
  let root, eaten = 0, bubbleT, active = 0;  // active：目前佔用等待畫面的那一次（移到背景後，下一次可以馬上用）
  let toBg = null;  // 正在顯示、可以移到背景的那一次：叫它移到背景的函式（release 用）
  const STOP = Symbol("stop"), BG = Symbol("bg");
  const total = () => +localStorage.getItem("penguinFed") || 0;

  function build() {
    root = document.createElement("div");
    root.id = "aiRun";
    root.hidden = true;
    root.innerHTML = `<div class="prCard" role="dialog" aria-label="正在處理您的請求">
      <h2>正在處理您的請求</h2><p class="prSub">請稍候</p>
      <div class="prStage"><div class="prTrackBox"><div class="prLine"><div class="prFill"></div></div><div class="prSteps"></div></div>
        <div class="prLane"><div class="pgWrap" title="點我一下"><div class="pgBubble" hidden></div>${SVG}</div></div></div>
      <p class="prNote" aria-live="polite"></p>
      <div class="prBar"><button type="button" class="prFeed">🐟 餵小魚</button><span class="prFed"></span><span class="spacer"></span><span class="prTime"></span><button type="button" class="prBg" hidden>⇲ 移到背景</button><button type="button" class="prStop" hidden>■ 停止</button></div>
      <div class="prAsk" hidden><p>確定要取消嗎？已送出的這次 AI 照樣會算額度，結果不會寫入。<br><b>建議改成「移到背景」</b>：可以先做別的事，完成後會提醒你。</p>
        <div class="row"><button type="button" class="primary prAskBg">⇲ 移到背景</button><button type="button" class="danger prAskStop">確定取消</button><button type="button" class="prAskStay">繼續等</button></div></div></div>`;
    document.body.append(root);
    root.querySelector(".prFeed").onclick = feed;
    root.querySelector(".pgWrap").onclick = () => { act("wave", 1200); say(TALK[Math.floor(Math.random() * TALK.length)]); };
  }
  function act(cls, ms) {
    const p = root.querySelector(".pgWrap");
    p.classList.remove(cls); void p.offsetWidth; p.classList.add(cls);
    setTimeout(() => p.classList.remove(cls), ms);
  }
  function say(text, ms = 2200) {
    const b = root.querySelector(".pgBubble");
    b.textContent = text; b.hidden = false;
    clearTimeout(bubbleT); bubbleT = setTimeout(() => (b.hidden = true), ms);
  }
  function fedText() { root.querySelector(".prFed").textContent = eaten ? `這次吃了 ${eaten} 條・總共 ${total()} 條` : total() ? `總共吃過 ${total()} 條小魚` : ""; }
  function feed() {
    const btn = root.querySelector(".prFeed"), beak = root.querySelector(".pgBeak").getBoundingClientRect(), from = btn.getBoundingClientRect();
    const fish = document.createElement("div");
    fish.className = "prFish"; fish.innerHTML = FISH;
    fish.style.left = from.left + from.width / 2 - 17 + "px"; fish.style.top = from.top - 10 + "px";
    document.body.append(fish);
    const dx = beak.left + beak.width / 2 - (from.left + from.width / 2), dy = beak.top - from.top + 6;
    fish.animate([{ transform: "translate(0,0) rotate(0deg)" }, { transform: `translate(${dx / 2}px,${Math.min(dy, 0) - 80}px) rotate(-200deg)` },
      { transform: `translate(${dx}px,${dy}px) rotate(-360deg) scale(.5)` }], { duration: 700, easing: "ease-in" }).onfinish = () => {
      fish.remove();
      eaten++; localStorage.setItem("penguinFed", total() + 1); fedText();
      act("eat", 700);
      const h = document.createElement("span");
      h.className = "prHeart"; h.textContent = "♥";
      root.querySelector(".pgWrap").append(h);
      setTimeout(() => h.remove(), 1200);
      const full = eaten >= 8;
      root.querySelector(".pgWrap").classList.toggle("full", full);
      say(full ? "吃飽飽了，肚子圓滾滾～" : YUM[Math.floor(Math.random() * YUM.length)]);
    };
  }
  const h = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function render(steps, note) {
    const n = steps.length;
    let cur = steps.findIndex((s) => s.state === "running");
    if (cur < 0) cur = Math.max(0, steps.map((s) => s.state).lastIndexOf("completed"));
    const box = root.querySelector(".prStage");
    const prev = +box.style.getPropertyValue("--i");
    box.style.setProperty("--n", n);
    box.style.setProperty("--i", cur);
    if (box.dataset.ready && prev !== cur) { act("walk", 900); if (steps[cur]?.id === "check3") say("有地方不一樣，再看一次！"); }
    box.dataset.ready = 1;
    root.querySelector(".prSteps").innerHTML = steps.map((s) => `<div class="prStep" data-state="${s.state}">
      <div class="prSign"><span class="prIcon">${s.state === "running" ? '<i></i><i></i><i></i>' : ICON[s.state] || ""}</span><b>${h(s.label)}</b>
        ${s.model ? `<small class="prModel" title="${h(s.model)}">${h(s.model)}</small>` : ""}
        <small>${{ completed: "完成", running: s.model ? "使用中" : "進行中", pending: "等待中", skipped: "不需要", failed: "沒有完成" }[s.state] || ""}</small></div>
      <div class="prNode"></div></div>`).join("");
    if (note !== undefined) root.querySelector(".prNote").textContent = note;
  }
  async function run({ steps, poll, task, onError, onComplete, onStop, stopLabel, sub, onBackground, t0: start }) {
    if (!root) build();
    const me = ++active;
    const mine = () => active === me;  // 被下一次佔用後，舊的這一次不可再改畫面（使用者 2026-12-15：兩份輪流寫進來一直閃）
    let timer, poller, t0;
    root.querySelector(".prSub").textContent = sub || "請稍候";  // sub：副標（一起辨識時寫第幾份）
    // onStop(steps)：有給才顯示「停止」；按下去立刻結束等待（伺服器那邊由 onStop 通知作廢），回傳 undefined
    // stopLabel(steps)：依目前進度換按鈕文字（例如第 1 次讀完後＝「停在這裡」）
    const stopBtn = root.querySelector(".prStop");
    const label = () => { stopBtn.textContent = stopLabel?.(steps) || "■ 停止"; };
    stopBtn.hidden = !onStop; stopBtn.disabled = false; label();
    const bgBtn = root.querySelector(".prBg"), ask = root.querySelector(".prAsk");
    bgBtn.hidden = !onBackground; ask.hidden = true;
    let stopNow;
    const stopP = new Promise((r) => (stopNow = r));
    // 取消要再問一次（使用者 2026-12-15：「取消讀取(需要再次提醒，建議移動到背景)」）；不能移到背景的（一起辨識）照舊直接停
    // 「⏭ 停在這裡（用第 1 次結果）」不是取消，不用再問
    stopBtn.onclick = () => { if (onBackground && stopBtn.textContent === "■ 停止") { ask.hidden = false; return; } stopBtn.disabled = true; stopNow(STOP); };
    root.querySelector(".prAskStay").onclick = () => (ask.hidden = true);
    root.querySelector(".prAskStop").onclick = () => { ask.hidden = true; stopBtn.disabled = true; stopNow(STOP); };
    bgBtn.onclick = root.querySelector(".prAskBg").onclick = () => stopNow(BG);
    toBg = onBackground ? () => stopNow(BG) : null;
    steps = steps.map((s, i) => ({ ...s, state: i ? "pending" : "running" }));
    eaten = 0; fedText();
    root.querySelector(".pgWrap").classList.remove("full");
    delete root.querySelector(".prStage").dataset.ready;
    render(steps, "");
    root.hidden = false;
    t0 = start || Date.now();
    const tick = () => { if (mine()) root.querySelector(".prTime").textContent = `已等待 ${Math.round((Date.now() - t0) / 1000)} 秒`; };
    tick(); timer = setInterval(tick, 1000);
    const get = async () => (typeof poll === "function" ? poll() : (await fetch(poll)).json());  // 示範模式傳函式
    if (poll) poller = setInterval(async () => {
      try {
        const p = await get();
        if (mine() && p.steps?.length && (p.started || 0) * 1000 >= t0 - 3000) { steps = p.steps; render(steps, p.note); label(); }
      } catch { /* 下次再問 */ }
    }, 700);
    setTimeout(() => say("等待時可以點我，或餵我吃小魚喔！", 3500), 600);
    try {
      const job = task();
      job.catch(() => {});  // 移到背景或停止後才失敗：由呼叫端處理，不算未處理的錯誤
      const out = await Promise.race([job, stopP]);
      if (out === STOP) { await onStop?.(steps); return undefined; }
      if (out === BG) { onBackground(job, t0); return undefined; }
      clearInterval(poller);
      if (poll) {  // 最後再問一次：最後一兩格（例如複檢沒做完）可能在兩次輪詢之間才變
        try { const p = await get(); if (p.steps?.length && (p.started || 0) * 1000 >= t0 - 3000) steps = p.steps; } catch { /* 用手上的 */ }
      }
      const failed = steps.some((s) => s.state === "failed");
      render(steps.map((s) => ({ ...s, state: ["skipped", "failed"].includes(s.state) ? s.state : "completed" })), failed ? "有步驟沒有完成，請看畫面上方的提醒" : "完成！");
      act("happy", 900); say(failed ? "有一步沒做完，記得手動檢查喔！" : "完成囉！");
      if (failed) await new Promise((r) => setTimeout(r, 1200));
      await new Promise((r) => setTimeout(r, 900));
      onComplete?.(out);
      return out;
    } catch (e) {
      onError ? onError(e) : console.error(e);
    } finally {
      clearInterval(poller); clearInterval(timer);
      if (mine()) { root.hidden = true; toBg = null; }
    }
  }
  // 要用等待畫面前：正在顯示的那一次能移到背景就先移過去（回傳 true＝可以用）；不能移（例如一起辨識）回傳 false
  function release() {
    if (!root || root.hidden) return true;
    if (!toBg) return false;
    toBg();
    return true;
  }
  return { run, release, svg: SVG };
})();
