"""件數分配與尺寸規則：唯一來源，畫面預覽、Excel 輸出、CSV 都呼叫這裡。"""
import math
import re
import unicodedata

from . import fraction


def _num(v, default=0.0):
    try:
        if v is None or str(v).strip() == "":
            return default
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return default


_QTY_RE = re.compile(r"^(\d+(?:\.\d+)?)(?:P|PC|PCS|件|枚|片|SET|SETS|套)?$", re.I)


def qty_value(v):
    """件數：AI 常讀成「800P」「1,600 PCS」「８００件」，去掉單位與千分位後轉成數字；認不出來回傳 0。
    件數拆分、顏色比、訂單量、Excel 合計檢查都用這裡，不可在別處各自解析。"""
    m = _QTY_RE.match(_qty_text(v))
    return float(m.group(1)) if m else 0.0


def _qty_text(v):
    return unicodedata.normalize("NFKC", str(v if v is not None else "")).replace(",", "").replace(" ", "").strip()


def qty_unreadable(v):
    """有寫東西但認不出是件數（例如「八百」「約800」）。"""
    t = _qty_text(v)
    return bool(t) and not _QTY_RE.match(t)


def _round_half_up(x):
    return int(math.floor(x + 0.5))


def ratio_value(v):
    """下單比：手寫「017」「07」「.7」都是 0.7（通知單習慣把小數點寫成 1）。"""
    s = str(v if v is not None else "").strip().replace("。", ".").replace(" ", "")
    if s in ("017", "07", "0.7", ".7", "o17", "O17"):
        return 0.7
    if len(s) == 3 and s.startswith("01") and s[2].isdigit():  # 015 → 0.5 之類
        return float("0." + s[2])
    return _num(s)


def active_sizes(sizes):
    """要生產的尺碼：去掉被劃掉或比例為 0 的尺碼（尺寸表、件數用）。"""
    return [s for s in sizes if not s.get("struck") and ratio_value(s.get("ratio")) > 0 and str(s.get("name", "")).strip()]


def listed_sizes(sizes, cfg=None):
    """製單尺碼列要列出的尺碼：沒被劃掉的都列，比例「-」或空白也列（範例 BABY 80 碼）；
    有選尺碼類型時只列該類型的尺碼（範例 童裝 4 碼標 X 不列）。"""
    allowed = set((cfg or {}).get("sizes") or [])
    out = []
    for s in sizes:
        name = str(s.get("name", "")).strip()
        if not name or s.get("struck") or (allowed and name not in allowed):
            continue
        out.append(s)
    return out


DEFAULT_TYPE = "adult"


def type_cfg(settings, size_type):
    """尺碼類型設定（尺碼、代碼、基準碼、跳碼表）的唯一入口；沒選或找不到就用大人。"""
    types = (settings or {}).get("size_types") or {}
    return types.get(size_type or DEFAULT_TYPE) or types.get(DEFAULT_TYPE) or {}


def size_name(name, cfg=None):
    """統一尺碼寫法：去空白、轉大寫、去掉「CM／號／碼」（90cm→90、8號→8）。"""
    s = str(name if name is not None else "").strip().upper().replace(" ", "")
    for suf in ("CM", "號", "碼"):
        if s.endswith(suf) and s[:-len(suf)]:
            s = s[:-len(suf)]
    if s.replace(".", "").isdigit() and "." in s:
        s = "%g" % float(s)
    return s


def is_struck_ratio(v):
    """下單比寫 X／✗ 代表這碼不生產（範例 童裝 4 碼）。"""
    return str(v or "").strip().upper() in ("X", "✗", "✕", "×")


def size_label(base, cfg=None):
    """產樣表基準碼標籤：BABY 加「CM」（範例 90CM）。"""
    return f"{base}{(cfg or {}).get('label_suffix', '')}" if base else ""


def grade_expr(grade):
    """跳碼值轉成 Excel 公式可用的寫法：1/2 照寫；帶分數 1 3/4 → 1.75（Excel 公式不能寫 1 3/4）。"""
    g = str(grade or "").strip()
    if " " in g:
        v = fraction.parse(g)
        return ("%g" % v) if v is not None else g
    return g


def color_ratios(colors):
    """顏色比＝各色數量／最大色數量（範例：1000、800 → 1、0.8）。"""
    qtys = [qty_value(c.get("qty")) for c in colors]
    top = max(qtys) if qtys else 0
    return [round(q / top, 4) if top else 0 for q in qtys]


def breakdown(colors, sizes, unit=5):
    """各色各碼件數。

    規則（依使用者範例 71-37-353 反推）：每格 = 該色數量 × 單碼比 ÷ 總尺寸比，
    四捨五入到 unit 的倍數（預設 5，即 294.1→295、205.9→205），
    再把尾差補到誤差最大的尺碼，讓每色合計剛好等於該色數量。
    回傳 {"rows": [[件數...]...], "notes": [說明...]}。
    """
    sz = active_sizes(sizes)
    ratios = [ratio_value(s.get("ratio")) for s in sz]
    total_ratio = sum(ratios)
    unit = max(1, int(unit or 1))
    rows, notes = [], []
    for c in colors:
        qty = _round_half_up(qty_value(c.get("qty")))
        if qty_unreadable(c.get("qty")):  # 有寫數量但看不懂，不可默默當成 0
            notes.append(f"#{c.get('code','')} {c.get('name','')}：數量「{c.get('qty')}」看不懂，件數先算 0，請改成數字（如 800）")
        if not total_ratio or not qty:
            rows.append([0] * len(sz))
            continue
        raw = [qty * r / total_ratio for r in ratios]
        vals = [_round_half_up(x / unit) * unit for x in raw]
        diff = qty - sum(vals)
        adjusted = []
        guard = 0
        while diff != 0 and guard < 1000:
            guard += 1
            sign = 1 if diff > 0 else -1
            step = unit if abs(diff) >= unit else 1
            # 補到「離理論值差最多」的尺碼
            k = max(range(len(vals)), key=lambda i: (raw[i] - vals[i]) * sign)
            vals[k] += sign * step
            diff -= sign * step
            adjusted.append(sz[k].get("name"))
        if adjusted:
            notes.append(f"#{c.get('code','')} {c.get('name','')}：四捨五入後合計不等於 {qty}，"
                         f"已調整 {'、'.join(dict.fromkeys(adjusted))} 使合計剛好 {qty}")
        rows.append(vals)
    return {"sizes": [s.get("name") for s in sz], "rows": rows, "notes": notes}


def spec_value(m):
    """規定尺寸：優先打樣值；打樣是勾勾（V）或空白就用原樣值。"""
    sample = str(m.get("sample") or "").strip()
    if sample and not fraction.is_check(sample):
        return sample
    return str(m.get("original") or "").strip()


def final_value(m):
    """最新確認尺寸：有日期更新就用更新值，否則用規定尺寸。"""
    upd = str(m.get("updated") or "").strip()
    return upd if upd else spec_value(m)


def has_value(m):
    return bool(final_value(m))


def pdf_size_key(name):
    """PDF 尺寸跳法表的欄名轉成尺碼：「2-90」「3/100」→ 90、100；「90cm」→ 90；「M」→ M。"""
    s = str(name or "").strip()
    for sep in ("-", "－", "/", "／", "~"):
        if sep in s:
            s = s.split(sep)[-1]
    return size_name(s)


def pdf_size_values(m):
    """通知單尺寸跳法表上，這個部位各尺碼寫的值：{尺碼: 值}（AI 讀出的 size_values）。"""
    out = {}
    for it in m.get("size_values") or []:
        key, val = pdf_size_key(it.get("size")), str(it.get("value") or "").strip()
        if key and val:
            out[key] = val
    return out


def pdf_value_ok(value, base_value):
    """PDF 某碼的值是否合理：和基準碼差在 2 倍內（AI 把兩碼間的差值「1/2」誤讀成尺寸時會差很多）。"""
    return value is not None and base_value is not None and value > 0 and base_value > 0         and 0.5 <= value / base_value <= 2


def pdf_size_steps(m):
    """跳法表兩碼之間的差值：{尺碼: 往下一碼的差值文字}（AI 讀出的 size_values[].step；舊資料沒有）。"""
    out = {}
    for it in m.get("size_values") or []:
        key, st = pdf_size_key(it.get("size")), str(it.get("step") or "").strip()
        if key and st:
            out[key] = st
    return out


def pdf_step_problem(m, sizes):
    """逐碼驗算：下一碼 − 這一碼 要等於表上的差值（使用者 PDF 兩碼之間的紅字）；差值寫「建議」等文字時下一碼應該是空白。
    sizes＝要生產的尺碼（由小到大）。沒有讀到差值就不驗算，回傳 ""。"""
    vals, steps = pdf_size_values(m), pdf_size_steps(m)
    for a, b in zip(sizes, sizes[1:]):
        st = steps.get(size_name(a))
        if st is None:
            continue
        va, vb, sv = fraction.parse(vals.get(size_name(a))), fraction.parse(vals.get(size_name(b))), fraction.parse(st)
        if sv is None and vb is not None:
            return f"{a}→{b} 差值寫「{st}」，{b} 卻讀到 {vals.get(size_name(b))}"
        if sv is not None and va is not None and vb is not None and abs(vb - va - sv) > 1e-6:
            return f"{a}→{b} 差 {st}，但 {vals.get(size_name(a))}→{vals.get(size_name(b))} 對不上"
    return ""


def pdf_row_problem(m, sizes, base, check_steps=True):
    """整列 PDF 尺寸跳法能不能用：回傳問題說明，可用回傳 ""。
    1. 基準碼的值要等於原樣／打樣／更新值（對不上＝AI 讀錯欄，實測 71-75104 橫向頁整排錯一欄）
    2. 尺碼越大數值不可變小
    3. 有讀到兩碼之間的差值時，逐碼驗算要相符（實測 71-85639：AI 亂補的數字也能通過 1、2）"""
    vals = pdf_size_values(m)
    if not vals:
        return ""
    pb = fraction.parse(vals.get(size_name(base)))
    own = {fraction.parse(x) for x in (m.get("original"), m.get("sample"), m.get("updated"), spec_value(m))}
    own.discard(None)
    if pb is None or (own and pb not in own):
        return f"基準碼 {base} 是「{vals.get(size_name(base), '空白')}」，和原樣對不上"
    nums = [fraction.parse(vals.get(size_name(s))) for s in sizes]
    nums = [x for x in nums if x is not None]
    if any(b < a for a, b in zip(nums, nums[1:])):
        return "尺碼越大數值反而變小"
    return pdf_step_problem(m, sizes) if check_steps else ""  # sizes 不是相鄰的完整清單時不能驗算差值


def pdf_suspects(m, sizes, base):
    """PDF 尺寸跳法裡看起來讀錯的碼：[(尺碼, 讀到的值)]，輸出時提醒使用者。"""
    vals = pdf_size_values(m)
    pb = fraction.parse(vals.get(size_name(base)))
    out = []
    for s in sizes:
        v = vals.get(size_name(s))
        if s == base or v is None or fraction.parse(v) is None or pb is None:
            continue
        if not pdf_value_ok(fraction.parse(v), pb):
            out.append((s, v))
    return out


def size_grade(m, part, size, base, grade_rules, sizes=None):
    """尺寸表某一碼（非基準碼）怎麼推算。優先順序：
    1. PDF 尺寸跳法有這碼與基準碼的數值且合理 → ("pdf", 這碼 − 基準碼)，公式直接接基準碼欄
       PDF 這碼寫文字（如「建議」）→ ("text", 字)
    2. PDF 有整列的跳碼欄（m["grade"]；帶 ± 的是容許誤差，不算）→ ("rule", 跳碼)
    3. 設定頁該尺碼類型的跳碼表 → ("rule", 跳碼)，公式接往基準碼方向的相鄰碼
    都沒有回傳 None。"""
    vals = pdf_size_values(m) if not pdf_row_problem(m, sizes or [base, size], base, check_steps=bool(sizes)) else {}
    v = vals.get(size_name(size))
    if v is not None:
        pv = fraction.parse(v)
        if pv is None:
            return ("text", v)
        pb = fraction.parse(vals.get(size_name(base)))
        if pdf_value_ok(pv, pb):
            return ("pdf", pv - pb)
    g = str(m.get("grade") or "").strip()
    if g and "±" not in g and fraction.parse(g.lstrip("+")) is not None:
        return ("rule", g.lstrip("+"))
    g = find_grade(part, grade_rules)
    if not g:
        return None
    lo = hi = size
    if sizes and size in sizes and base in sizes:  # 這一碼和往基準碼方向的相鄰碼之間的那一跳
        i, bi = sizes.index(size), sizes.index(base)
        j = i + 1 if i < bi else i - 1
        lo, hi = sorted((sizes[i], sizes[j]), key=sizes.index)
    return ("rule", step_grade(g, lo, hi, sizes))


# 跳碼表的條件寫法（使用者 2026-12-15 附圖「1"(36碼後跳3/4")」，選「支援幾碼後改跳」）：
#   「1（XL起3/4）」＝這款尺碼有到 XL 時，跳到 XL 那一跳和之後都改跳 3/4（使用者：「長褲臀圍 如果尺寸有到XL 長褲的XL碼臀圍要改跳3/4"」
#     「短褲外長如果有到 XXL XXL要改跳1/4"」→ 表上 36 碼＝L、38 碼＝XL）；尺碼沒到那一碼就只用前面的值。
#   「1（36碼後3/4）」＝尺碼是數字時，從 36 碼跳到下一碼起改跳 3/4（數字尺碼用）。「不跳」＝0。
_COND_FROM = re.compile(r'^(.+?)[（(]\s*([A-Za-z0-9]+)\s*碼?\s*起\s*(?:改)?跳?\s*([^）)]+?)\s*[）)]$')
_COND_AFTER = re.compile(r'^(.+?)[（(]\s*(\d+(?:\.\d+)?)\s*碼\s*以?後\s*(?:改)?跳?\s*([^）)]+?)\s*[）)]$')


def grade_parts(grade):
    """跳碼值拆成 (平常的跳碼, [(條件種類, 哪一碼, 改跳多少)])；種類 from＝那一碼起、after＝數字碼數之後。
    引號（1"）去掉，「不跳」換成 0。"""
    g = str(grade or "").strip().replace('"', "").replace("”", "").replace("″", "")
    conds = []
    m = _COND_FROM.match(g)
    if m:
        g, conds = m.group(1).strip(), [("from", m.group(2).upper(), m.group(3).strip())]
    else:
        m = _COND_AFTER.match(g)
        if m:
            g, conds = m.group(1).strip(), [("after", float(m.group(2)), m.group(3).strip())]
    return ("0" if g == "不跳" else g), conds


def step_grade(grade, lo, hi, sizes=None):
    """lo→hi 這一跳（hi 是比較大的那一碼）用多少。from：hi 在這款尺碼順序裡是那一碼或之後就改跳（那一碼不在這款尺碼裡＝不改）；
    after：兩碼都是數字、lo ≥ 碼數且 hi ＞ 碼數就改跳。"""
    g, conds = grade_parts(grade)
    order = [size_name(s) for s in (sizes or [])]
    for kind, at, after in conds:
        if kind == "from":
            if at in order and size_name(hi) in order and order.index(size_name(hi)) >= order.index(at):
                g = after
            continue
        try:
            if float(str(lo)) >= at and float(str(hi)) > at:
                g = after
        except ValueError:  # S／M／L 這類尺碼沒有碼數可比
            pass
    return g


def match_size_type(settings, product_name):
    """品名／款型含某個尺碼類型的 match 關鍵字（例：「短褲WF」含「短褲」）→ 那個類型的鍵；沒有回傳 None。
    多個符合時取關鍵字最長的。"""
    name, best = str(product_name or ""), None
    for k, cfg in ((settings or {}).get("size_types") or {}).items():
        for w in cfg.get("match") or []:
            w = str(w).strip()
            if w and w in name and (best is None or len(w) > len(best[1])):
                best = (k, w)
    return best[0] if best else None


def delta_expr(delta):
    """差值寫成公式的運算：0.5 → '+0.5'、-0.25 → '-0.25'、0 → ''（＝基準碼）。"""
    if not delta:
        return ""
    return ("+" if delta > 0 else "-") + ("%g" % abs(delta))


def find_grade(part, grade_rules):
    """依部位名稱找跳碼值（設定頁的跳碼表，名稱包含即符合，取最長的關鍵字）。"""
    name = str(part or "")
    best = None
    for key, val in (grade_rules or {}).items():
        if key and key in name and (best is None or len(key) > len(best[0])):
            best = (key, val)
    return best[1] if best else ""


# ---------- 常用工廠／業務（手寫名稱對照清單） ----------
# 使用者原話：「工廠/廠商這邊都是相同的，幫我設置list…因為是手寫，有些字很醜會讀錯，所以用讀到的值跟這邊list比對」
NAME_LISTS = (("factory", "factory_list", "工廠"), ("sales", "sales_list", "業務"))


def name_list(settings, key):
    """設定裡的名稱清單（去空白、去重複，照使用者排的順序）。"""
    out = []
    for x in (settings or {}).get(key) or []:
        x = str(x).strip()
        if x and x not in out:
            out.append(x)
    return out


def match_name(raw, choices):
    """手寫名稱對照常用清單，回傳 (結果, 說明)。說明空白＝不用提醒（完全相同、清單空白或沒讀到）。
    1. 清單裡的名字出現在讀到的字裡（例：舊工廠劃掉再寫新的，讀成「佑之明杰鑫」）→ 取最後出現的那個；
    2. 否則取字元相似度最高、且至少一半相同的那個（同分不猜）；
    3. 都不像就保留讀到的字，提醒確認。"""
    from difflib import SequenceMatcher
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(raw or "")))
    if not text or not choices:
        return raw, ""
    if text in choices:
        return text, ""
    hits = sorted((text.rfind(c), len(c), c) for c in choices if c in text)
    if hits:
        name = hits[-1][2]
        return name, f"讀到「{raw}」，對照常用清單改成「{name}」"
    scores = sorted(((SequenceMatcher(None, text, c).ratio(), c) for c in choices), reverse=True)
    top, name = scores[0]
    if top >= 0.5 and (len(scores) == 1 or scores[1][0] < top):
        return name, f"讀到「{raw}」，最像常用清單的「{name}」，已改成它，請確認"
    return raw, f"讀到「{raw}」，不在常用清單裡，請確認"


def apply_name_lists(data, settings):
    """AI 讀到的工廠、業務對照設定頁的常用清單（只在整理 AI 結果時用；使用者手動改的不會被改）。
    有改名或對不上的列進存疑（同一句不重複加）。"""
    doubts = data.setdefault("doubts", [])
    for key, list_key, label in NAME_LISTS:
        val, why = match_name(data.get(key, ""), name_list(settings, list_key))
        data[key] = val
        if why and not any(d.get("field") == label and d.get("reason") == why for d in doubts):
            doubts.append({"field": label, "reason": why})
    return data


def names_hint(settings):
    """給 AI 的提示：工廠、業務通常是清單裡的其中一個，手寫字比較不會看錯。"""
    parts = [f"{label}通常是下列其中之一：{'、'.join(n)}" for _, list_key, label in NAME_LISTS
             if (n := name_list(settings, list_key))]
    return ("；".join(parts) + "。字跡像清單裡的名字就照清單寫；明顯不是清單裡的就照實際讀到的寫，並放進 doubts。") if parts else ""


def fm_text(data, settings):
    """製單的 FM＝讀到的業務＋「/」＋設定頁的使用者名稱（例：劉鈺宣/蔡佳雯）。使用者名稱空白＝不填（保留範本原本的字）。"""
    me = str((settings or {}).get("sender") or "").strip()
    if not me:
        return ""
    sales = str((data or {}).get("sales") or "").strip()
    return f"{sales}/{me}" if sales else me
