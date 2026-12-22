"""複檢：比對兩次（或三次）AI 讀到的資料，找出不一樣的分頁，三次時逐項多數決。純函式，不呼叫 AI。

比對單位（「項目」）：
- 基本資料：每個欄位一項（貨號、品名…）。
- 尺碼・顏色・件數：每個尺碼一項（尺碼名對齊）、每個顏色一項（色號對齊，沒色號用色名）。
- 尺寸：每個部位一項（部位名對齊；同名部位依出現順序）。各次讀到的部位名寫法不同（下袖攏／下袖襱、
  上身長／上身長(前中→腰圍上剪接)）先用 align_parts 對成第一次的名字，不然會被當成兩個不同部位而一起被投票刪掉。
比對前把全形／半形、空白、大小寫統一，避免「16 1/2」和「16  1/2」被當成不同。
"""
import re
import unicodedata
from difflib import SequenceMatcher

from . import calc
from .defaults import BASIC_KEYS, SECTION_NAMES, SECTIONS

M_FIELDS = ("method", "original", "sample", "updated", "update_date", "grade")


def _n(v):
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, list):
        return "\n".join(_n(x) for x in v)
    return " ".join(unicodedata.normalize("NFKC", str(v if v is not None else "")).split()).lower()


# 部位名常見的異體字（掃描檔與手寫常混用）：比對時視為同一個字
_VARIANT = str.maketrans({"襱": "攏", "襠": "檔", "襬": "擺", "脅": "脇", "寛": "寬"})


def _part_key(p):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(p or "")).translate(_VARIANT)).lower()


def align_parts(ref, ms):
    """把 ms（另一次讀到的部位清單）的部位名對齊 ref（第一次的部位清單），回傳新清單（不改原物件）。
    只對「ref 裡還沒被同名對到」的部位：1. 異體字／全半形／空白統一後相同；2. 一邊是另一邊的開頭
    （上身長 ↔ 上身長(前中→腰圍上剪接)），且只有一個候選；3. 相似度互為最佳且至少 0.6。
    2026-12-07 71-85639：第 1 頁「下袖攏」、第 3 頁「下袖襱」，複檢後這兩列都不見。"""
    ms = [dict(m) for m in ms or []]
    exact = {m.get("part", "") for m in ref or []}
    free = [n for n in dict.fromkeys(m.get("part", "") for m in ref or []) if n and n not in {m.get("part", "") for m in ms}]
    loose = [m for m in ms if m.get("part", "") not in exact]

    def pick(rule):
        for m in loose:
            if m.get("part", "") in exact or not free:
                continue
            k = _part_key(m.get("part"))
            cands = [r for r in free if rule(k, _part_key(r))]
            if len(cands) == 1:
                m["part"] = cands[0]
                free.remove(cands[0])
                exact.add(cands[0])

    pick(lambda k, r: k == r)
    pick(lambda k, r: bool(k and r) and (k.startswith(r) or r.startswith(k)))
    ratio = lambda x, y: SequenceMatcher(None, _part_key(x), _part_key(y)).ratio()  # noqa: E731
    for m in loose:
        rest = [x for x in loose if x.get("part", "") not in exact]
        if m.get("part", "") in exact or not free:
            continue
        scores = sorted(((ratio(m.get("part"), r), r) for r in free), reverse=True)
        best = scores[0][1]
        tie = len(scores) > 1 and scores[1][0] == scores[0][0]  # 一樣像（胸圍 ↔ 胸圍平量／胸圍拉量）就不猜
        mine = max(rest, key=lambda x: ratio(x.get("part"), best))
        if scores[0][0] >= 0.6 and not tie and mine is m:
            m["part"] = best
            free.remove(best)
            exact.add(best)
    return ms


def _aligned(a, b):
    return dict(b or {}, measurements=align_parts((a or {}).get("measurements"), (b or {}).get("measurements")))


def _sv(m):
    return "、".join(sorted(f"{_n(x.get('size'))}={_n(x.get('value'))}" for x in m.get("size_values") or []))


def size_ctx(data):
    """(要生產的尺碼, 基準碼)：跳法只比對、檢查這些碼（劃掉的 4、6 碼 AI 亂填也不算落差）。"""
    sizes = [calc.size_name(s.get("name")) for s in calc.active_sizes((data or {}).get("sizes") or [])]
    return sizes, calc.size_name((data or {}).get("base_size") or "")


def _sv_active(m, sizes):
    """跳法簽名：只看要生產的尺碼（沒有尺碼清單時看全部）。"""
    if not sizes:
        return _sv(m)
    vals = calc.pdf_size_values(m)
    return "、".join(f"{s}={_n(vals.get(s, ''))}" for s in sizes) if vals else ""


def grading_suspect(data):
    """第一次讀完：有跳法的部位裡超過一半通不過檢查（至少 3 列）＝多半是橫躺的跳法表沒轉正或讀錯欄。"""
    sizes, base = size_ctx(data)
    rows = [m for m in (data or {}).get("measurements") or [] if calc.pdf_size_values(m)]
    return len(rows) >= 3 and sum(not sv_ok(m, sizes, base) for m in rows) * 2 > len(rows)


def sv_ok(m, sizes, base):
    """這一列讀到的跳法通不通過程式檢查（calc.pdf_row_problem：基準碼＝打樣／原樣／更新值、尺碼越大不變小）。"""
    return bool(calc.pdf_size_values(m)) and bool(base) and not calc.pdf_row_problem(m, sizes or [base], base)


def items(data, section):
    """{項目鍵: (比對用簽名, 原物件, 顯示文字)}，依原本順序。"""
    out = {}
    data = data or {}
    if section == "basic":
        for k in BASIC_KEYS:
            v = data.get(k, [] if k == "remarks" else "")
            out[k] = (_n(v), v, "；".join(v) if isinstance(v, list) else str(v or "（空白）"))
    elif section == "qty":
        for s in data.get("sizes") or []:
            sig = f"{_n(s.get('ratio'))}|{_n(bool(s.get('struck')))}"
            out[f"尺碼 {_n(s.get('name'))}"] = (sig, s, f"比例 {s.get('ratio', '')}{'（劃掉）' if s.get('struck') else ''}")
        for c in data.get("colors") or []:
            key = f"顏色 #{_n(c.get('code'))}" if _n(c.get("code")) else f"顏色 {_n(c.get('name'))}"
            sig = f"{_n(c.get('name'))}|{_n(c.get('qty'))}|{_n(c.get('ratio'))}"
            out[key] = (sig, c, f"{c.get('name', '')} {c.get('qty', '')}".strip() or "（空白）")
    elif section == "size":
        seen = {}
        sizes, _ = size_ctx(data)
        for m in data.get("measurements") or []:
            part = _n(m.get("part"))
            seen[part] = seen.get(part, 0) + 1
            key = f"部位 {part}" + (f"（第{seen[part]}個）" if seen[part] > 1 else "")
            sig = "|".join(_n(m.get(f)) for f in M_FIELDS) + "|" + _sv_active(m, sizes)
            show = "／".join(str(m.get(f)) for f in ("original", "sample", "updated") if m.get(f)) or "（空白）"
            out[key] = (sig, m, show + (f"；跳法 {_sv_active(m, sizes)}" if m.get("size_values") else ""))
    return out


def diff(a, b):
    """兩次結果不一樣的地方：{分頁: [項目鍵…]}；完全一樣回傳 {}。"""
    out = {}
    b = _aligned(a, b)
    for sec in SECTIONS:
        ia, ib = items(a, sec), items(b, sec)
        keys = [k for k in list(ia) + [k for k in ib if k not in ia]
                if (ia.get(k) or (None,))[0] != (ib.get(k) or (None,))[0]]
        if keys:
            out[sec] = keys
    return out


def vote(a, b, c, section, d=None):
    """逐項多數決，回傳 (要寫回資料的欄位 dict, 仍不一致的項目 [(鍵, [各次顯示文字], 說明)])。
    a＝第一次（目前畫面上的資料），b＝複檢，c＝不一致分頁的第三次重讀，d＝三次都不同時的第四次重讀（可省略）。
    使用者定的規則（2026-12-07）：「看第三步驟是否讀取跟1或是2其中相同，如果讀取3次都不相同就再檢查一次，第四次依然錯誤就(顯示紅色)」
    → 任兩次相同就採用（票數多的優先，同票取較早的）；都不同就保留第一次、列為不一致。
    兩次以上都沒有的項目會拿掉、兩次以上都有而第一次沒有的會補上。
    例外：尺寸部位第一次有、後面都沒有 → 保留第一次並列不一致（多半是部位名寫法不同沒對到，刪掉會無聲少一列）。
    尺寸部位的數值與跳法分開投票；跳法有好幾組各兩次相同時，優先採用通過程式驗算的那組（基準碼、由小到大、兩碼差值）。"""
    reads = [a] + [_aligned(a, x) for x in (b, c, d) if x is not None]
    if section == "size":
        return _vote_size(reads)
    its = [items(x, section) for x in reads]
    keys = _keys(its)
    chosen, unresolved = {}, []
    for k in keys:
        sigs = [(it.get(k) or (None,))[0] for it in its]
        win = _winner(sigs)
        if win is None:  # 都不同：保留第一次
            if k in its[0]:
                chosen[k] = its[0][k][1]
            unresolved.append((k, [it[k][2] if k in it else "（沒讀到）" for it in its], ""))
        elif sigs[win] is not None:
            chosen[k] = its[win][k][1]
    if section == "basic":
        return {k: chosen.get(k, [] if k == "remarks" else "") for k in BASIC_KEYS}, unresolved
    return ({"sizes": [v for k, v in chosen.items() if k.startswith("尺碼 ")],
             "colors": [v for k, v in chosen.items() if k.startswith("顏色 ")]}, unresolved)


def _keys(its):
    out = []
    for it in its:
        out += [k for k in it if k not in out]
    return out


def _winner(sigs, prefer=None):
    """任兩次相同的那一組（None＝沒讀到也算一種結果）：票數最多的；同票時 prefer(第幾次) 為真的優先，再取較早的。
    都不同回傳 None。"""
    groups = {}
    for i, s in enumerate(sigs):
        groups.setdefault(s, []).append(i)
    best = [g for g in groups.values() if len(g) >= 2]
    if not best:
        return None
    best.sort(key=lambda g: (-len(g), not (prefer and prefer(g[0])), g[0]))
    return best[0][0]


def _vote_size(reads):
    sizes, base = size_ctx(reads[0])
    its = [items(x, "size") for x in reads]
    chosen, unresolved = {}, []
    main = lambda m: "|".join(_n(m.get(f)) for f in M_FIELDS)  # noqa: E731
    for k in _keys(its):
        rows = [it[k][1] if k in it else None for it in its]
        shows = [it[k][2] if k in it else "（沒讀到）" for it in its]
        if rows[0] is not None and all(r is None for r in rows[1:]):  # 第一次有、後面都沒有：保留並列不一致（部位名沒對到）
            chosen[k] = rows[0]
            unresolved.append((k, shows, ""))
            continue
        mw = _winner([main(r) if r is not None else None for r in rows])
        if mw is not None and rows[mw] is None:  # 多數都沒讀到這個部位：拿掉
            continue
        if mw is None and rows[0] is None:  # 第一次沒有、後面又各不同：不採用，列為不一致
            unresolved.append((k, shows, ""))
            continue
        row = dict(rows[0] if rows[0] is not None else rows[mw])
        if mw is not None:
            row.update({f: rows[mw].get(f, "") for f in M_FIELDS})
        ok = lambda i: rows[i] is not None and sv_ok(dict(rows[i], **{f: row.get(f, "") for f in M_FIELDS}), sizes, base)  # noqa: E731
        sw = _winner([_sv_active(r, sizes) if r is not None else None for r in rows], prefer=ok)
        src = sw if sw is not None and rows[sw] is not None else (0 if rows[0] is not None else mw)
        row["size_values"] = list(rows[src].get("size_values") or [])
        row["grade"] = rows[src].get("grade", row.get("grade", ""))
        chosen[k] = row
        if mw is None or sw is None:
            unresolved.append((k, shows, ""))
    return {"measurements": list(chosen.values())}, unresolved


def unresolved_doubts(section, unresolved, level=""):
    """仍不一致的項目轉成畫面上的存疑：第 3 次後＝黃色；第 4 次還是都不同＝紅色（level="red"）。"""
    name = SECTION_NAMES[section]
    out = []
    for k, shows, note in unresolved:
        n = len(shows)
        what = "／".join(f"第{i}次 {x}" for i, x in enumerate(shows, 1))
        head = f"讀了 {n} 次都不同（第 4 次也對不上，一定要對照原稿）：" if level == "red" else f"複檢 {n} 次讀到不同："
        tail = note or ("" if level == "red" else "請對照原稿")  # 紅色的開頭已寫「一定要對照原稿」
        d = {"field": f"{name} {k}", "reason": f"{head}{what}" + (f"，{tail}" if tail else "")}
        if level:
            d["level"] = level
        out.append(d)
    return out


def grading_doubts(data):
    """已採用的尺寸跳法通不過程式驗算（基準碼、由小到大、兩碼差值）的部位：黃色存疑＋原因；輸出時這些列改用設定頁跳碼表。"""
    sizes, base = size_ctx(data)
    out, seen = [], {}
    for m in (data or {}).get("measurements") or []:
        part = _n(m.get("part"))
        seen[part] = seen.get(part, 0) + 1
        if not calc.pdf_size_values(m) or not base:
            continue
        why = calc.pdf_row_problem(m, sizes or [base], base)
        if why:
            key = f"部位 {part}" + (f"（第{seen[part]}個）" if seen[part] > 1 else "")
            out.append({"field": f"尺寸 {key}", "reason": f"尺寸跳法驗算對不上（{why}），輸出時這一列改用設定頁跳碼表推算，請對照原稿", "kind": "grading"})
    return out


_QTY_WORDS = ("尺碼", "配比", "下單比", "顏色", "色號", "色名", "數量", "件數", "sizes", "colors")
_SIZE_WORDS = ("尺寸", "部位", "量法", "原樣", "打樣", "跳法", "跳碼", "measurements")


def doubt_section(field, data=None):
    f = str(field or "")
    if f.startswith(tuple(SECTION_NAMES.values())):
        return next(k for k, v in SECTION_NAMES.items() if f.startswith(v))
    if any(w in f for w in _QTY_WORDS):
        return "qty"
    parts = {str(m.get("part", "")) for m in (data or {}).get("measurements", []) if m.get("part")}
    if any(w in f for w in _SIZE_WORDS) or any(p and p in f for p in parts):
        return "size"
    return "basic"
