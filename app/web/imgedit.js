"use strict";
// 圖片編輯器（產樣照片、副料圖片、圖文說明、改進區都用）：擷取（裁切）與大小、在照片上畫箭頭、方框、圓框、打字，可選顏色與粗細；
// 橡皮擦（粗細可調）只擦標記，不擦照片。
// ImgEdit.open(圖片網址, 既有標記, {crop, scale, tool}) → Promise<{marks, crop, scale, blob}>（取消＝null）。
// 使用者 2026-12-22：「產樣照片那邊可以新增一個擷取照片的功能嗎…照片拍得太遠 我想要擷取小一點 把旁邊的擷掉一點
//   就是只要使用圖片都要可以修改或是後製，擷取功能如圖，希望還有調整大小等」→ crop＝{x, y, w, h}（原圖像素，null＝整張）、
//   scale＝輸出大小百分比（10～100）。永遠從原圖重做，擷取範圍與標記都可以一直改。
// 標記用「原圖像素」座標存起來（marks），下次打開還能接著改；輸出時畫在原圖上（最長邊超過 2000px 會縮小）。
const ImgEdit = (() => {
  const COLORS = [["#e53935", "紅"], ["#1e66f5", "藍"], ["#2e9d48", "綠"], ["#f5b800", "黃"], ["#111111", "黑"], ["#ffffff", "白"]];
  const TOOLS = [["crop", "✂ 擷取／大小"], ["arrow", "➜ 箭頭"], ["rect", "▭ 方框"], ["ellipse", "◯ 圓框"], ["text", "T 文字"], ["erase", "⌫ 橡皮擦"]];
  const RATIOS = [["", "自由"], ["img", "原比例"], ["1", "1:1"], ["0.75", "3:4"], ["1.3333", "4:3"]];  // 寬÷高
  const HINTS = {
    crop: "拖曳畫出要留下的範圍（框外會被擷掉）；拖框內移動、拖四角與四邊的白色把手調整大小；上方可固定比例。「大小」滑桿調整輸出的圖片尺寸。",
    erase: "「橡皮擦」拖過的地方擦掉標記（照片不會被擦），粗細用滑桿調。",
  };
  const HINT = "在圖上拖曳畫箭頭／方框／圓框；選「文字」後點一下圖片輸入文字（Enter 完成，Shift+Enter 換行）。";
  // 使用者 2026-12-09：「編輯圖片的功能新增橡皮擦工具，可以調整粗細」。橡皮擦＝{t:"erase", w:直徑（原圖像素）, pts:[[x,y]…]}，
  // 跟其他標記一起存在 marks（可復原、下次打開接著改）；畫在標記圖層上用 destination-out，只擦掉它之前畫的標記。
  const ERASE_MIN = 4, ERASE_MAX = 120, ERASE_DEF = 30;  // 滑桿單位：原圖長邊的千分之幾
  const SIZES = [[1, "細"], [2, "中"], [3.5, "粗"]];
  const MAX_OUT = 2000;

  // 依原圖大小決定線寬與字級（同一個「中」在大圖小圖看起來差不多粗）
  const unit = (img) => Math.max(img.naturalWidth, img.naturalHeight) / 400;

  function drawMark(ctx, m, u) {
    ctx.save();
    ctx.strokeStyle = ctx.fillStyle = m.c;
    ctx.lineWidth = Math.max(1, m.w * u * 1.6);
    ctx.lineCap = ctx.lineJoin = "round";
    if (m.t === "rect") {
      ctx.strokeRect(Math.min(m.x1, m.x2), Math.min(m.y1, m.y2), Math.abs(m.x2 - m.x1), Math.abs(m.y2 - m.y1));
    } else if (m.t === "ellipse") {
      ctx.beginPath();
      ctx.ellipse((m.x1 + m.x2) / 2, (m.y1 + m.y2) / 2, Math.abs(m.x2 - m.x1) / 2 || 1, Math.abs(m.y2 - m.y1) / 2 || 1, 0, 0, Math.PI * 2);
      ctx.stroke();
    } else if (m.t === "arrow") {
      const ang = Math.atan2(m.y2 - m.y1, m.x2 - m.x1), head = Math.max(10, ctx.lineWidth * 4.5);
      ctx.beginPath(); ctx.moveTo(m.x1, m.y1);
      ctx.lineTo(m.x2 - Math.cos(ang) * head * 0.6, m.y2 - Math.sin(ang) * head * 0.6); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(m.x2, m.y2);
      ctx.lineTo(m.x2 - head * Math.cos(ang - 0.45), m.y2 - head * Math.sin(ang - 0.45));
      ctx.lineTo(m.x2 - head * Math.cos(ang + 0.45), m.y2 - head * Math.sin(ang + 0.45));
      ctx.closePath(); ctx.fill();
    } else if (m.t === "text") {
      const size = Math.max(12, m.w * u * 9);
      ctx.font = `bold ${size}px "Microsoft JhengHei", sans-serif`;
      ctx.textBaseline = "top";
      // 白字加深色描邊、其他顏色加白色描邊，照片上才看得清楚
      ctx.lineWidth = Math.max(2, size / 7);
      ctx.strokeStyle = m.c.toLowerCase() === "#ffffff" ? "#000000" : "#ffffff";
      String(m.s).split("\n").forEach((line, i) => {
        ctx.strokeText(line, m.x1, m.y1 + i * size * 1.25);
        ctx.fillText(line, m.x1, m.y1 + i * size * 1.25);
      });
    }
    ctx.restore();
  }

  function eraseStroke(ctx, m) {
    ctx.save();
    ctx.globalCompositeOperation = "destination-out";
    ctx.lineWidth = m.w;
    ctx.lineCap = ctx.lineJoin = "round";
    ctx.beginPath();
    (m.pts || []).forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    if ((m.pts || []).length === 1) ctx.lineTo(m.pts[0][0] + 0.01, m.pts[0][1]);  // 只點一下也擦一個圓點
    ctx.stroke();
    ctx.restore();
  }

  // 照片 → 標記圖層（標記＋橡皮擦）疊上去。縮放 k；(ox, oy)＝從原圖哪一點開始畫（擷取時＝擷取框左上角）；layer 是重複使用的暫存畫布
  function paint(target, img, list, u, k, w, h, layer, ox = 0, oy = 0, bg = null) {
    target.setTransform(1, 0, 0, 1, 0, 0);
    target.clearRect(0, 0, w, h);
    if (bg) { target.fillStyle = bg; target.fillRect(0, 0, w, h); }  // 輸出 JPG 沒有透明：透明的地方鋪白（副料 logo 常是透明 PNG，不然會變黑底）
    target.setTransform(k, 0, 0, k, -ox * k, -oy * k);
    target.drawImage(img, 0, 0);
    if (!list.length) return;
    layer.width = w; layer.height = h;
    const lc = layer.getContext("2d");
    lc.setTransform(k, 0, 0, k, -ox * k, -oy * k);
    list.forEach((m) => (m.t === "erase" ? eraseStroke(lc, m) : drawMark(lc, m, u)));
    target.setTransform(1, 0, 0, 1, 0, 0);
    target.drawImage(layer, 0, 0);
  }

  function open(src, marks = [], opts = {}) {
    return new Promise((resolve) => {
      const dlg = document.createElement("dialog");
      dlg.id = "imgEditDlg";
      dlg.innerHTML = `<div class="ieBar">
          <span class="ieGroup">${TOOLS.map(([k, l]) => `<button type="button" data-tool="${k}" class="${k === (opts.tool || "arrow") ? "on" : ""}">${l}</button>`).join("")}</span>
          <span class="ieGroup ieCrop" hidden>${RATIOS.map(([r, l], i) => `<button type="button" data-ratio="${r}" class="${i ? "" : "on"}">${l}</button>`).join("")}
            <button type="button" data-act="nocrop" title="不擷取，用整張圖">整張</button></span>
          <span class="ieGroup ieSize" hidden><label>大小 <input type="range" data-scale min="10" max="100" step="5" value="${opts.scale || 100}" style="width:110px;vertical-align:middle">
            <span class="ieSizeTxt"></span></label></span>
          <span class="ieGroup ieColors">${COLORS.map(([c, l], i) => `<button type="button" data-color="${c}" title="${l}" class="ieSwatch ${i ? "" : "on"}" style="background:${c}"></button>`).join("")}</span>
          <span class="ieGroup ieSizes">${SIZES.map(([w, l], i) => `<button type="button" data-size="${w}" class="${i === 1 ? "on" : ""}">${l}</button>`).join("")}</span>
          <span class="ieGroup ieErase" hidden><label>橡皮擦粗細 <input type="range" data-erase min="${ERASE_MIN}" max="${ERASE_MAX}" value="${ERASE_DEF}" style="width:120px;vertical-align:middle"></label></span>
          <span class="ieGroup"><button type="button" data-act="undo" title="Ctrl+Z">↶ 復原</button><button type="button" data-act="clear">全部清除</button></span>
          <span class="spacer"></span>
          <button type="button" data-act="cancel">取消</button><button type="button" class="primary" data-act="done">完成</button></div>
        <div class="ieHint muted"></div>
        <div class="ieStage"><canvas></canvas><textarea class="ieText" rows="1" hidden></textarea></div>`;
      document.body.append(dlg);
      const cv = dlg.querySelector("canvas"), ctx = cv.getContext("2d"), ta = dlg.querySelector(".ieText"), stage = dlg.querySelector(".ieStage");
      const img = new Image();
      const list = (marks || []).map((m) => ({ ...m }));
      let tool = opts.tool || "arrow", color = COLORS[0][0], size = 2, drag = null, scale = 1, u = 1, eraseW = ERASE_DEF, hover = null;
      let crop = opts.crop ? { ...opts.crop } : null, ratio = null, cdrag = null, outPct = +opts.scale || 100;
      const layer = document.createElement("canvas"), eraseInput = dlg.querySelector("[data-erase]");
      const eraseDia = () => eraseW * Math.max(img.naturalWidth, img.naturalHeight) / 1000;  // 原圖像素

      const finish = (v) => { dlg.close(); dlg.remove(); resolve(v); };
      const toImg = (e) => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) / scale, (e.clientY - r.top) / scale]; };
      // ---- 擷取 ----
      const IW = () => img.naturalWidth, IH = () => img.naturalHeight;
      const area = () => crop || { x: 0, y: 0, w: IW(), h: IH() };
      function outSize() {  // 輸出尺寸：擷取範圍 × 大小%（最長邊超過 MAX_OUT 先縮）
        const a = area(), k = Math.min(1, MAX_OUT / Math.max(a.w, a.h)) * outPct / 100;
        return { w: Math.max(1, Math.round(a.w * k)), h: Math.max(1, Math.round(a.h * k)), k };
      }
      function sizeText() {
        const a = area(), o = outSize();
        dlg.querySelector(".ieSizeTxt").textContent = `${outPct}%（${o.w} x ${o.h} px）`;
        return `${Math.round(a.w)} x ${Math.round(a.h)}` + (o.w !== Math.round(a.w) ? ` → ${o.w} x ${o.h}` : "");
      }
      function clampCrop(c) {
        let { x, y, w, h } = c;
        if (w < 0) { x += w; w = -w; }
        if (h < 0) { y += h; h = -h; }
        x = Math.max(0, x); y = Math.max(0, y);
        w = Math.min(w, IW() - x); h = Math.min(h, IH() - y);
        if (ratio) {  // 固定比例：超出邊界時兩邊一起縮
          const w2 = Math.min(w, h * ratio);
          w = w2; h = w2 / ratio;
        }
        return { x, y, w, h };
      }
      function fitRatio(r) {  // 套用比例：在目前範圍（沒有就整張）中央取最大的框
        const a = area();
        let w = a.w, h = w / r;
        if (h > a.h) { h = a.h; w = h * r; }
        crop = { x: a.x + (a.w - w) / 2, y: a.y + (a.h - h) / 2, w, h };
      }
      const HANDLES = ["nw", "n", "ne", "e", "se", "s", "sw", "w"];
      function handlePos(hd, c) {
        const cx = hd.includes("w") ? c.x : hd.includes("e") ? c.x + c.w : c.x + c.w / 2;
        const cy = hd.includes("n") ? c.y : hd.includes("s") ? c.y + c.h : c.y + c.h / 2;
        return [cx, cy];
      }
      function hitCrop(x, y) {  // 回傳把手代號、"in"（框內）或 null
        if (!crop) return null;
        const tol = 12 / scale;
        for (const hd of HANDLES) {
          const [hx, hy] = handlePos(hd, crop);
          if (Math.abs(x - hx) <= tol && Math.abs(y - hy) <= tol) return hd;
        }
        return x > crop.x && x < crop.x + crop.w && y > crop.y && y < crop.y + crop.h ? "in" : null;
      }
      const CURSORS = { nw: "nwse-resize", se: "nwse-resize", ne: "nesw-resize", sw: "nesw-resize", n: "ns-resize", s: "ns-resize", e: "ew-resize", w: "ew-resize", in: "move" };
      function drawCrop() {
        const label = sizeText();
        if (!crop && tool !== "crop") return;
        const a = area(), X = a.x * scale, Y = a.y * scale, W = a.w * scale, H = a.h * scale;
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.save();
        ctx.fillStyle = tool === "crop" ? "rgba(0,0,0,.55)" : "rgba(0,0,0,.35)";
        ctx.beginPath(); ctx.rect(0, 0, cv.width, cv.height); ctx.rect(X, Y, W, H); ctx.fill("evenodd");
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5; ctx.strokeRect(X, Y, W, H);
        if (tool === "crop") {
          ctx.strokeStyle = "rgba(255,255,255,.45)"; ctx.lineWidth = 1;  // 三等分線
          ctx.beginPath();
          for (const f of [1 / 3, 2 / 3]) { ctx.moveTo(X + W * f, Y); ctx.lineTo(X + W * f, Y + H); ctx.moveTo(X, Y + H * f); ctx.lineTo(X + W, Y + H * f); }
          ctx.stroke();
          ctx.strokeStyle = "#fff"; ctx.lineWidth = 4; ctx.lineCap = "square";
          const L = Math.min(22, W / 3, H / 3);
          for (const hd of HANDLES) {
            const [hx, hy] = handlePos(hd, a).map((v) => v * scale);
            ctx.beginPath();
            if (hd.length === 2) {  // 四角：L 形
              const dx = hd.includes("w") ? 1 : -1, dy = hd.includes("n") ? 1 : -1;
              ctx.moveTo(hx + dx * L, hy); ctx.lineTo(hx, hy); ctx.lineTo(hx, hy + dy * L);
            } else if (hd === "n" || hd === "s") { ctx.moveTo(hx - L / 2, hy); ctx.lineTo(hx + L / 2, hy); }
            else { ctx.moveTo(hx, hy - L / 2); ctx.lineTo(hx, hy + L / 2); }
            ctx.stroke();
          }
          ctx.font = "13px 'Microsoft JhengHei', sans-serif";  // 下方中間顯示尺寸（像附圖的 771 x 1300）
          const tw = ctx.measureText(label).width + 14, lx = Math.min(cv.width - tw - 4, Math.max(4, X + W / 2 - tw / 2)), ly = Math.min(cv.height - 28, Y + H - 34);
          ctx.fillStyle = "rgba(20,20,20,.75)"; ctx.fillRect(lx, ly, tw, 24);
          ctx.fillStyle = "#fff"; ctx.textBaseline = "middle"; ctx.fillText(label, lx + 7, ly + 12);
        }
        ctx.restore();
      }
      function render(extra) {
        paint(ctx, img, [...list, ...(extra ? [extra] : [])], u, scale, cv.width, cv.height, layer);
        drawCrop();
        if (tool === "erase" && hover) {  // 橡皮擦範圍預覽（虛線圓）
          ctx.setTransform(1, 0, 0, 1, 0, 0);
          ctx.save();
          ctx.setLineDash([4, 3]);
          ctx.strokeStyle = "#555";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.arc(hover[0] * scale, hover[1] * scale, Math.max(2, eraseDia() * scale / 2), 0, Math.PI * 2);
          ctx.stroke();
          ctx.restore();
        }
      }
      function fit() {
        const maxW = Math.min(1100, innerWidth - 80), maxH = innerHeight - 190;
        scale = Math.min(1, maxW / img.naturalWidth, maxH / img.naturalHeight);
        cv.width = Math.round(img.naturalWidth * scale);
        cv.height = Math.round(img.naturalHeight * scale);
        render();
      }
      function commitText() {
        if (ta.hidden) return;
        const t = ta.value.replace(/\s+$/, "");
        if (t) list.push({ t: "text", c: color, w: size, x1: +ta.dataset.x, y1: +ta.dataset.y, s: t });
        ta.hidden = true; ta.value = "";
        render();
      }
      img.onload = () => { u = unit(img); fit(); setTool(tool); };
      img.onerror = () => { toast?.("圖片讀不到，無法編輯", true); finish(null); };
      img.src = src;

      cv.addEventListener("pointerdown", (e) => {
        if (tool === "crop") {
          const [x, y] = toImg(e), hit = hitCrop(x, y);
          if (hit === "in") cdrag = { mode: "move", dx: x - crop.x, dy: y - crop.y };
          else if (hit) cdrag = { mode: "resize", hd: hit, s: { ...crop } };
          else { cdrag = { mode: "new", x0: x, y0: y }; crop = { x, y, w: 0, h: 0 }; }
          try { cv.setPointerCapture(e.pointerId); } catch { /* 同下 */ }
          return;
        }
        if (tool === "text") {
          commitText();
          const [x, y] = toImg(e), r = cv.getBoundingClientRect(), sr = stage.getBoundingClientRect();
          Object.assign(ta.style, { left: r.left - sr.left + stage.scrollLeft + x * scale + "px", top: r.top - sr.top + stage.scrollTop + y * scale + "px",
            color, fontSize: Math.max(12, size * u * 9 * scale) + "px" });
          ta.dataset.x = x; ta.dataset.y = y;
          ta.hidden = false;
          setTimeout(() => ta.focus(), 0);
          return;
        }
        const [x, y] = toImg(e);
        drag = tool === "erase" ? { t: "erase", w: eraseDia(), pts: [[x, y]] } : { t: tool, c: color, w: size, x1: x, y1: y, x2: x, y2: y };
        try { cv.setPointerCapture(e.pointerId); } catch { /* 合成事件或觸控筆離開時可能失敗，不影響畫圖 */ }
      });
      cv.addEventListener("pointermove", (e) => {
        hover = toImg(e);
        if (tool === "crop") {
          const [x, y] = hover;
          if (!cdrag) { cv.style.cursor = CURSORS[hitCrop(x, y)] || "crosshair"; return; }
          if (cdrag.mode === "move") {
            crop.x = Math.max(0, Math.min(IW() - crop.w, x - cdrag.dx));
            crop.y = Math.max(0, Math.min(IH() - crop.h, y - cdrag.dy));
          } else if (cdrag.mode === "new") {
            let w = x - cdrag.x0, h = y - cdrag.y0;
            if (ratio) h = Math.sign(h || 1) * Math.abs(w) / ratio;
            crop = clampCrop({ x: cdrag.x0, y: cdrag.y0, w, h });
          } else {
            const s0 = cdrag.s, hd = cdrag.hd;
            let l = s0.x, t = s0.y, r = s0.x + s0.w, b = s0.y + s0.h;
            if (hd.includes("w")) l = x;
            if (hd.includes("e")) r = x;
            if (hd.includes("n")) t = y;
            if (hd.includes("s")) b = y;
            if (ratio) {
              if (hd === "n" || hd === "s") r = l + Math.abs(b - t) * ratio;
              else if (hd.includes("n")) t = b - Math.abs(r - l) / ratio;
              else b = t + Math.abs(r - l) / ratio;
            }
            crop = clampCrop({ x: Math.min(l, r), y: Math.min(t, b), w: Math.abs(r - l), h: Math.abs(b - t) });
          }
          render();
          return;
        }
        if (drag?.t === "erase") drag.pts.push(hover);
        else if (drag) [drag.x2, drag.y2] = hover;
        if (drag || tool === "erase") render(drag);
      });
      cv.addEventListener("pointerleave", () => { hover = null; if (!drag) render(); });
      cv.addEventListener("pointerup", () => {
        if (cdrag) {
          cdrag = null;
          if (crop && (crop.w * scale < 8 || crop.h * scale < 8)) crop = null;  // 只點一下＝不擷取
          render();
          return;
        }
        if (!drag) return;
        if (drag.t === "erase") { if (list.length) list.push(drag); }  // 沒有標記時擦了也沒東西
        else if (Math.hypot(drag.x2 - drag.x1, drag.y2 - drag.y1) * scale > 4) list.push(drag);  // 只點一下不算
        drag = null; render();
      });
      ta.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); commitText(); }
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); ta.hidden = true; ta.value = ""; }
        ta.rows = Math.max(1, ta.value.split("\n").length + (e.key === "Enter" && e.shiftKey ? 1 : 0));
      });
      ta.addEventListener("blur", commitText);
      const pick = (attr, set) => dlg.querySelectorAll(`[data-${attr}]`).forEach((b) => (b.onclick = () => {
        commitText();
        dlg.querySelectorAll(`[data-${attr}]`).forEach((x) => x.classList.toggle("on", x === b));
        set(b.dataset[attr]);
      }));
      function setTool(v) {
        tool = v;
        cv.style.cursor = v === "text" ? "text" : v === "erase" ? "none" : "crosshair";
        dlg.querySelector(".ieErase").hidden = v !== "erase";  // 橡皮擦用滑桿調粗細，細／中／粗是畫筆的
        dlg.querySelector(".ieSizes").hidden = v === "erase" || v === "crop";
        dlg.querySelector(".ieColors").hidden = v === "erase" || v === "crop";
        dlg.querySelector(".ieCrop").hidden = dlg.querySelector(".ieSize").hidden = v !== "crop";
        dlg.querySelector(".ieHint").textContent = HINTS[v] || HINT;
        render();
      }
      pick("tool", setTool);
      pick("ratio", (v) => {
        ratio = v === "img" ? IW() / IH() : +v || null;
        if (ratio) fitRatio(ratio);
        render();
      });
      dlg.querySelector('[data-act="nocrop"]').onclick = () => { crop = null; render(); };
      const scaleInput = dlg.querySelector("[data-scale]");
      scaleInput.oninput = () => { outPct = +scaleInput.value; render(); };
      eraseInput.oninput = () => { eraseW = +eraseInput.value; render(); };
      pick("color", (v) => (color = v));
      pick("size", (v) => (size = +v));
      dlg.addEventListener("keydown", (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && ta.hidden) { e.preventDefault(); list.pop(); render(); }
      });
      dlg.addEventListener("cancel", (e) => { e.preventDefault(); if (ta.hidden) finish(null); });
      dlg.querySelector('[data-act="undo"]').onclick = () => { commitText(); list.pop(); render(); };
      dlg.querySelector('[data-act="clear"]').onclick = () => { if (list.length && confirm("清除這張圖上所有標記？")) { list.length = 0; render(); } };
      dlg.querySelector('[data-act="cancel"]').onclick = () => finish(null);
      dlg.querySelector('[data-act="done"]').onclick = () => {
        commitText();
        const o = outSize(), a = area(), out = document.createElement("canvas");
        out.width = o.w; out.height = o.h;
        paint(out.getContext("2d"), img, list, u, o.k, out.width, out.height, document.createElement("canvas"), a.x, a.y, "#ffffff");
        const c = crop && { x: Math.round(crop.x), y: Math.round(crop.y), w: Math.round(crop.w), h: Math.round(crop.h) };
        out.toBlob((blob) => finish({ marks: list, crop: c, scale: outPct, blob }), "image/jpeg", 0.92);
      };
      dlg.showModal();
    });
  }
  return { open, drawMark, paint };
})();
