"use strict";
// 新手教學：一步一步把畫面上的區塊框起來（其他地方變暗），小企鵝在旁邊說明。
// Tour.start(steps, {at, done, must, next})：steps＝[{sel, title, text, before}]；sel 找不到或沒給＝置中說明；before 可回傳 Promise（切分頁、開設定…）
// must＝不能跳過（沒有「結束教學」、Esc 不關，只能一步步按到完成；更新後導覽用）；next＝「下一步」按鈕文字
const Tour = (() => {
  let steps = [], i = 0, root, onEnd, must = false, nextText = "下一步";
  const h = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  function build() {
    root = document.createElement("div");
    root.id = "tour";
    root.innerHTML = `<div class="tourShade"></div><div class="tourHole"></div>
      <div class="tourBox" role="dialog" aria-live="polite"><div class="tourPg">${Penguin.svg}</div>
        <div class="tourBody"><div class="tourStep"></div><h3></h3><div class="tourText"></div>
          <div class="tourBar"><button type="button" class="small tourSkip">結束教學</button><span class="spacer"></span>
            <button type="button" class="tourPrev">上一步</button><button type="button" class="primary tourNext">下一步</button></div></div></div>`;
    root.querySelector(".tourSkip").onclick = end;
    root.querySelector(".tourPrev").onclick = () => go(i - 1);
    root.querySelector(".tourNext").onclick = () => (i < steps.length - 1 ? go(i + 1) : end());
    root.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); if (!must) end(); } });
  }
  // 設定頁是 <dialog>（瀏覽器最上層），教學要放進打開的那個 dialog 裡才看得到
  const host = () => [...document.querySelectorAll("dialog[open]")].pop() || document.body;

  async function go(n) {
    i = Math.max(0, Math.min(steps.length - 1, n));
    const st = steps[i];
    root.classList.add("moving");
    if (st.before) { try { await st.before(); } catch { /* 做不到就只顯示說明 */ } }
    await wait(60);
    const el = st.sel ? document.querySelector(st.sel) : null;
    const rr = el?.getBoundingClientRect();
    const show = el && !el.closest("[hidden]") && rr.width > 0 && rr.height > 0;
    if (show) { el.scrollIntoView({ block: "center", inline: "nearest" }); await wait(250); }
    if (root.parentElement !== host()) host().append(root);
    root.querySelector(".tourStep").textContent = `${i + 1} / ${steps.length}`;
    root.querySelector("h3").textContent = st.title;
    root.querySelector(".tourText").innerHTML = typeof st.text === "function" ? st.text() : st.text;  // 函式＝顯示當下才決定內容
    root.querySelector(".tourPrev").disabled = i === 0;
    root.querySelector(".tourNext").textContent = i === steps.length - 1 ? "完成" : nextText;
    root.querySelector(".tourSkip").hidden = must;
    place(show ? el : null);
    root.classList.remove("moving");
    st.after?.(root);
    root.querySelector(".tourNext").focus();
  }
  function place(el) {
    const hole = root.querySelector(".tourHole"), box = root.querySelector(".tourBox"), shade = root.querySelector(".tourShade");
    const W = innerWidth, H = innerHeight, bw = Math.min(440, W - 24);
    box.style.width = bw + "px";
    if (!el) {  // 置中說明
      hole.style.display = "none"; shade.style.display = "block";
      box.style.left = (W - bw) / 2 + "px"; box.style.top = Math.max(12, H / 2 - box.offsetHeight / 2) + "px";
      return;
    }
    shade.style.display = "none"; hole.style.display = "block";
    const r = el.getBoundingClientRect(), pad = 6;
    const x = Math.max(4, r.left - pad), y = Math.max(4, r.top - pad);
    Object.assign(hole.style, { left: x + "px", top: y + "px", width: Math.min(W - 8, r.right + pad) - x + "px", height: Math.min(H - 8, r.bottom + pad) - y + "px" });
    const bh = box.offsetHeight;
    let top = r.bottom + 14 + bh < H ? r.bottom + 14 : r.top - 14 - bh >= 0 ? r.top - 14 - bh : null;
    let left = Math.min(W - bw - 12, Math.max(12, r.left + r.width / 2 - bw / 2));
    if (top === null) {  // 上下都放不下：放在左右兩側
      top = Math.max(12, Math.min(H - bh - 12, r.top));
      left = r.right + 14 + bw < W ? r.right + 14 : Math.max(12, r.left - 14 - bw);
    }
    box.style.left = left + "px"; box.style.top = top + "px";
  }
  function end() {
    root?.remove();
    removeEventListener("resize", onResize);
    onEnd?.();
  }
  const onResize = () => go(i);
  function start(list, { at = 0, done, must: m = false, next = "下一步" } = {}) {
    if (!root) build();
    steps = list; onEnd = done; must = m; nextText = next;
    addEventListener("resize", onResize);
    go(at);
  }
  return { start, end, at: () => i };
})();
