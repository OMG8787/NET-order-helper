"""依範本對照（defaults.TEMPLATE_MAP）把資料填進 Excel 範本，保留格式、公式與其他圖片。"""
import datetime as dt
import re
from pathlib import Path

import openpyxl
from openpyxl.cell.cell import MergedCell
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter
from PIL import Image

from . import calc
from .defaults import IMPROVE_COLORS
from .excel_acc import fill_accessories  # 副料（製單其它各項細節規定）
from .xlhelp import (_cols_for_width, _extend_print_area, _img_px, _place_item, _rows_for_height, item_layout,  # noqa: F401  共用底層（舊名照樣可用）
                     _top_left, add_image, setv, shifted_anchor)


class Report:
    def __init__(self):
        self.warnings, self.notes = [], []
        self.shifts = {}  # {工作表: (從第幾列起, 往下移幾列)}：插入列後，範本對照裡在下方的位置（截圖）要跟著移


_REF = re.compile(r"(?<![A-Za-z_!$\d.])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\w(])")


def _shift_formula(f, idx, n):
    """公式裡「同一工作表」的儲存格參照，列號 ≥ idx 的加 n（SUM(J20:J22) 在第 22 列前插 n 列 → SUM(J20:J22+n)）。
    引號內文字、其他工作表（有「!」）的參照不動。"""
    parts = re.split(r'("[^"]*")', f)
    out = []
    for p in parts:
        if p.startswith('"'):
            out.append(p)
            continue
        out.append(_REF.sub(lambda mm: mm.group(1) + mm.group(2) + mm.group(3)
                            + str(int(mm.group(4)) + n if int(mm.group(4)) >= idx else mm.group(4)), p))
    return "".join(out)


def insert_rows_keep(ws, idx, n, style_row, split_col=None):
    """在第 idx 列前插入 n 列，並把 openpyxl 的 insert_rows 不會處理的東西一起搬好：
    合併儲存格、列高、圖片位置、公式參照、列印範圍、分頁線。新列的格式：split_col（含）以左照 style_row，
    右邊照被往下推的那一列（含同一列的橫向合併，例如右側 ASSORTED 表），避免右側表格出現破洞。"""
    import copy
    from openpyxl.utils import range_boundaries
    if n <= 0:
        return
    max_col = ws.max_column
    pushed = idx  # 被往下推的那一列（插入前的編號）
    merges = [rg for rg in ws.merged_cells.ranges if rg.max_row >= idx]
    spans = [(rg.min_col, rg.max_col) for rg in merges if rg.min_row == rg.max_row == pushed
             and rg.min_col > (split_col or 0)]
    bounds = [(rg.min_col, rg.min_row, rg.max_col, rg.max_row) for rg in merges]
    for rg in merges:
        ws.unmerge_cells(str(rg))
    heights = {r: ws.row_dimensions[r].height for r in range(idx, ws.max_row + 1)}
    ws.insert_rows(idx, n)
    for (c1, r1, c2, r2) in bounds:  # 整塊在下方 → 往下移；跨過插入點 → 拉長
        r1n = r1 + n if r1 >= idx else r1
        ws.merge_cells(start_row=r1n, start_column=c1, end_row=r2 + n, end_column=c2)
    for r in sorted(heights, reverse=True):
        ws.row_dimensions[r + n].height = heights[r]
    src_h = ws.row_dimensions[style_row].height
    for r in range(idx, idx + n):
        ws.row_dimensions[r].height = src_h
        for c in range(1, max_col + 1):
            src = ws.cell(style_row if not split_col or c <= split_col else pushed + n, c)
            dst = ws.cell(r, c)
            if src.has_style and not isinstance(dst, MergedCell):
                dst._style = copy.copy(src._style)
        for c1, c2 in spans:
            ws.merge_cells(start_row=r, start_column=c1, end_row=r, end_column=c2)
    for row in ws.iter_rows():
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.value = _shift_formula(cell.value, idx, n)
    for img in ws._images:
        a = img.anchor
        for part in ("_from", "to"):
            m = getattr(a, part, None)
            if m is not None and hasattr(m, "row") and m.row >= idx - 1:  # 錨點是 0 起算
                m.row += n
    if ws.print_area:
        c1, r1, c2, r2 = range_boundaries(ws.print_area.split("!")[-1].replace("$", ""))
        ws.print_area = f"{get_column_letter(c1)}{r1}:{get_column_letter(c2)}{r2 + n if r2 >= idx else r2}"
    for brk in getattr(ws.row_breaks, "brk", []):
        if brk.id >= idx:
            brk.id += n


def _boxed_cols(ws, row, cols):
    """cols 裡從左開始連續有框線的那幾欄（範本每組表格寬度不一定相同）；都沒有框線就全部算。"""
    out = []
    for c in cols:
        b = ws[f"{c}{row}"].border
        if not any(x is not None and x.style for x in (b.left, b.right, b.top, b.bottom)):
            break
        out.append(c)
    return out or list(cols)


def _clone_rows(ws, src, n, dst):
    """把 src 起的 n 列（格式、列高、列內合併、A 欄標題字）複製到 dst 起的 n 列；值只帶文字標題（如「規定尺寸」）。"""
    import copy
    for i in range(n):
        ws.row_dimensions[dst + i].height = ws.row_dimensions[src + i].height
        for c in range(1, ws.max_column + 1):
            a, b = ws.cell(src + i, c), ws.cell(dst + i, c)
            if isinstance(b, MergedCell):
                continue
            if a.has_style:
                b._style = copy.copy(a._style)
            if c == 1 and isinstance(a.value, str) and not isinstance(a, MergedCell):
                b.value = a.value
    for rg in list(ws.merged_cells.ranges):
        if src <= rg.min_row and rg.max_row < src + n:
            off = dst - src
            ws.merge_cells(start_row=rg.min_row + off, start_column=rg.min_col, end_row=rg.max_row + off, end_column=rg.max_col)


def _same_number_style(cell, ref):
    """把數值格的顯示格式與字型改成跟 ref 一樣（合併格的非左上格不動）。"""
    import copy
    if isinstance(cell, MergedCell) or cell is ref:
        return
    cell.number_format = ref.number_format
    cell.font = copy.copy(ref.font)


def _find_row(ws, text, col_from=1, col_to=None):
    for row in ws.iter_rows(min_col=col_from, max_col=col_to or ws.max_column):
        for c in row:
            if isinstance(c.value, str) and text in c.value:
                return c.row
    return None


def _clear(ws, coord):
    cell = ws[coord]
    if not isinstance(cell, MergedCell):
        cell.value = None
    else:
        tl = _top_left(ws, coord)
        if tl.coordinate == coord:
            tl.value = None


def _anchor_of(img):
    """圖片左上角 (欄, 列)，0 起算；剛 add_image 的圖錨點還是字串（如 "A20"）也換算；看不懂＝None。"""
    from openpyxl.utils import column_index_from_string
    from openpyxl.utils.cell import coordinate_from_string
    a = img.anchor
    if isinstance(a, str):
        try:
            col, row = coordinate_from_string(a)
        except ValueError:
            return None
        return column_index_from_string(col) - 1, row - 1
    try:
        return a._from.col, a._from.row
    except AttributeError:
        return None


def remove_images_at(ws, anchors):
    keep = []
    removed = 0
    for img in ws._images:
        pos = _anchor_of(img)
        if pos and list(pos) in [list(x) for x in anchors]:
            removed += 1
        else:
            keep.append(img)
    ws._images = keep
    return removed


def _sheet(wb, name, rep):
    if name not in wb.sheetnames:
        rep.warnings.append(f"範本裡沒有「{name}」工作表，已略過")
        return None
    return wb[name]


# ---------- 製單 ----------
def fill_order(wb, data, settings, rep):
    m = settings["template_map"]["製單"]
    ws = _sheet(wb, m["sheet"], rep)
    if ws is None:
        return
    for coord, label in m["check_labels"].items():
        if label not in str(ws[coord].value or ""):
            rep.warnings.append(f"製單 {coord} 應該是「{label}」，範本可能不同版，請檢查輸出位置")
    c = m["cells"]
    setv(ws, c["factory_to"], data.get("factory") or None)
    if c.get("fm") and calc.fm_text(data, settings):  # 沒填使用者名稱就保留範本原本的 FM
        setv(ws, c["fm"], calc.fm_text(data, settings))
    setv(ws, c["date"], dt.datetime.combine(dt.date.today(), dt.time()))
    setv(ws, c["style_no"], data.get("style_no") or None)
    setv(ws, c["factory"], data.get("factory") or None)
    setv(ws, c["product_name"], data.get("product_name") or None)
    setv(ws, c["delivery_date"], data.get("delivery_date") or None)
    qty = data.get("order_qty")
    if calc.qty_value(qty):  # 「1600P」「1,600 PCS」也寫成數字；認不出來的照原字寫入
        qty = int(calc.qty_value(qty))
    setv(ws, c["order_qty"], qty or None)
    sample = " ".join(x for x in [data.get("brand", ""), data.get("sample_no", "")] if x).strip()
    setv(ws, c["sample_line"], f"■ 樣品編號：{sample}")

    cfg = calc.type_cfg(settings, data.get("size_type"))
    sizes = calc.listed_sizes(data.get("sizes", []), cfg)  # 比例「-」的碼也列（範例 BABY 80），只是沒有件數
    cols = m["size_cols"]
    if len(sizes) > len(cols):
        rep.warnings.append(f"尺碼有 {len(sizes)} 個，製單只有 {len(cols)} 欄，多的沒有寫入")
    codes = cfg.get("size_codes", {})
    for i, col in enumerate(cols):
        s = sizes[i] if i < len(sizes) else None
        ratio = calc.ratio_value(s["ratio"]) if s else 0
        setv(ws, f"{col}{m['ratio_row']}", ratio or None)
        setv(ws, f"{col}{m['size_row']}", s["name"] if s else None)
        code = codes.get(str(s["name"]).upper()) if s else None
        setv(ws, f"{col}{m['code_row']}", code)
        if s and not code:
            rep.warnings.append(f"尺碼 {s['name']} 沒有對應代碼（設定頁「尺碼類型」{cfg.get('label', '')}的代碼），製單代碼列留空")
    first, last = cols[0], cols[-1]
    setv(ws, f"{m['total_col']}{m['ratio_row']}", f"=SUM({first}{m['ratio_row']}:{last}{m['ratio_row']})")

    colors = data.get("colors", [])
    rows = list(m["color_rows"])
    if len(colors) > len(rows):  # 顏色比範本列數多：在最後一列前插入整列，下方內容、合計公式、圖片一起往下移
        extra = len(colors) - len(rows)
        idx = rows[-1]
        insert_rows_keep(ws, idx, extra, rows[-2] if len(rows) > 1 else rows[0],
                         split_col=openpyxl.utils.column_index_from_string(m["total_col"]))
        rows = rows[:-1] + list(range(idx, idx + extra + 1))
        rep.shifts[ws.title] = (idx, extra)
        rep.notes.append(f"顏色有 {len(colors)} 個，製單件數表多插入 {extra} 列，下方內容與圖片已一起往下移")
    bd = calc.breakdown(colors, data.get("sizes", []), settings.get("round_unit", 5))
    ratios = calc.color_ratios(colors)
    rep.notes.extend(bd["notes"])
    for i, r in enumerate(rows):
        col_ = colors[i] if i < len(colors) else None
        setv(ws, f"{m['color_code_col']}{r}", str(col_["code"]).lstrip("#") if col_ else None)
        setv(ws, f"{m['color_name_col']}{r}", col_["name"] if col_ else None)
        setv(ws, f"{m['color_ratio_col']}{r}", ratios[i] if col_ else None)
        qty_by_size = dict(zip(bd["sizes"], bd["rows"][i])) if col_ else {}
        for j, col in enumerate(cols):
            name = sizes[j]["name"] if j < len(sizes) else None
            setv(ws, f"{col}{r}", qty_by_size.get(name) if name else None)
        setv(ws, f"{m['total_col']}{r}", f"=SUM({first}{r}:{last}{r})" if col_ else None)
    total = sum(calc.qty_value(x.get("qty")) for x in colors)
    if qty and isinstance(qty, int) and total and int(total) != qty:
        rep.warnings.append(f"各色數量合計 {int(total)} 不等於訂單量 {qty}，請確認")


# ---------- 尺寸表 ----------
def _copy_column_style(ws, src, dst, row_from, row_to):
    """量法欄搬到別欄時，把框線、字型、寬度一起帶過去。"""
    import copy
    for r in range(row_from, row_to):
        s, d = ws[f"{src}{r}"], ws[f"{dst}{r}"]
        if isinstance(d, MergedCell) or isinstance(s, MergedCell):
            continue
        if s.has_style:
            d._style = copy.copy(s._style)
    for rng in list(ws.merged_cells.ranges):  # 表頭 J5:J6 合併 → L5:L6 也合併
        if rng.min_col == rng.max_col == openpyxl.utils.column_index_from_string(src) and rng.min_row >= row_from \
                and rng.max_row < row_to and rng.max_row > rng.min_row:
            ws.merge_cells(f"{dst}{rng.min_row}:{dst}{rng.max_row}")
    w = ws.column_dimensions[src].width
    if w:
        ws.column_dimensions[dst].width = w


def base_size(data, settings):
    """基準尺碼：通知單有寫就用，沒寫用該尺碼類型的預設（大人 M、童裝 8、BABY 90）。"""
    cfg = calc.type_cfg(settings, data.get("size_type"))
    return calc.size_name(data.get("base_size") or cfg.get("base") or "M")


def _size_rows(data, settings):
    """尺寸表要寫的列：[(名稱, 量法, 基準值, 該部位資料)]。更新尺寸依 update_mode 決定單列或並列。"""
    base = base_size(data, settings)
    rows = []
    for m in data.get("measurements", []):
        if not calc.has_value(m):
            continue
        spec, upd = calc.spec_value(m), str(m.get("updated") or "").strip()
        if upd and spec and upd != spec and settings.get("update_mode") == "both":
            date = m.get("update_date") or "更新"
            rows.append((f"{m['part']}(原/打{base})", m.get("method", ""), spec, m))
            rows.append((f"{m['part']}({date}更新)", m.get("method", ""), upd, m))
        else:
            rows.append((m["part"], m.get("method", ""), calc.final_value(m), m))
    return rows


def size_rows(data, settings):
    """畫面預覽用：[(名稱, 量法, 基準值)]。"""
    return [r[:3] for r in _size_rows(data, settings)]


def fill_sizechart(wb, data, settings, rep):
    m = settings["template_map"]["尺寸表"]
    ws = _sheet(wb, m["sheet"], rep)
    if ws is None:
        return
    setv(ws, m["style_cell"], f"{m['style_prefix']}{data.get('style_no', '')}")
    end = _find_row(ws, m["end_marker"]) or (m["first_row"] + 15)
    slots = list(range(m["first_row"], end - 1))  # 結尾標記前留一列空白（同範例）
    rows = _size_rows(data, settings)
    if len(rows) > len(slots):  # 部位比範本列數多：在最後一列前插入整列，下方條文、截圖、列印範圍一起往下移
        extra = len(rows) - len(slots)
        idx = slots[-1]
        insert_rows_keep(ws, idx, extra, slots[-2] if len(slots) > 1 else slots[0])
        rep.shifts[ws.title] = (idx, extra)
        end += extra
        slots = list(range(m["first_row"], end - 1))
        rep.notes.append(f"尺寸表部位有 {len(rows)} 個，多插入 {extra} 列，下方內容與截圖已一起往下移")
    cfg = calc.type_cfg(settings, data.get("size_type"))
    sizes = [s["name"] for s in calc.active_sizes(data.get("sizes", []))]
    cols, method_col = m["size_cols"], m["method_col"]
    wide = m.get("size_cols_wide") or cols
    if len(sizes) > len(cols) and len(wide) > len(cols):  # 5 個尺碼：第 5 碼占用原本的量法欄，量法往後移
        cols, method_col = wide, m.get("method_col_wide") or method_col
        _copy_column_style(ws, m["method_col"], method_col, m["size_row"], end)
        _extend_print_area(ws, method_col)
    if len(sizes) > len(cols):
        rep.warnings.append(f"尺寸表只有 {len(cols)} 個尺碼欄，{'、'.join(sizes[len(cols):])} 沒有寫入")
    sizes = sizes[:len(cols)]
    base = base_size(data, settings)
    bi = sizes.index(base) if base in sizes else (len(sizes) - 1) // 2
    clear_cols = set(wide) | {m["name_col"], m["method_col"], m.get("method_col_wide") or m["method_col"]}
    for col in sorted(set(wide) | set(cols)):
        if col != method_col:
            setv(ws, f"{col}{m['size_row']}", None)
    for i, col in enumerate(cols):
        setv(ws, f"{col}{m['size_row']}", sizes[i] if i < len(sizes) else None)
    for col in {m["method_col"], m.get("method_col_wide") or m["method_col"]} - set(cols[:len(sizes)]):
        setv(ws, f"{col}{m['size_row']}", "量法" if col == method_col else None)
    rules = cfg.get("grade_rules")
    missing, from_pdf, suspects, bad_rows = [], [], [], []
    ref = ws[f"{m['size_cols'][1] if len(m['size_cols']) > 1 else m['size_cols'][0]}{m['first_row']}"]  # 範本第一列的數值格（分數格式）
    for k, r in enumerate(slots):
        for col in clear_cols:
            _clear(ws, f"{col}{r}")
        if k >= len(rows):
            continue
        for col in cols[:len(sizes)]:  # 每一碼的格子都用同一種格式：分數顯示（1 1/2），字色同範本第一列
            _same_number_style(ws[f"{col}{r}"], ref)
        name, method, value, meas = rows[k]
        setv(ws, f"{m['name_col']}{r}", name)
        setv(ws, f"{method_col}{r}", method or None)
        problem = calc.pdf_row_problem(meas, sizes, sizes[bi])
        if problem:
            bad_rows.append(f"{name}（{problem}）")
        else:
            suspects += [f"{name} {s}碼「{v}」" for s, v in calc.pdf_suspects(meas, sizes, sizes[bi])]
        for i in range(len(sizes)):
            col = cols[i]
            if i == bi:
                setv(ws, f"{col}{r}", value)
                continue
            ri = i + 1 if i < bi else i - 1  # 往基準碼方向的相鄰碼
            g = calc.size_grade(meas, name, sizes[i], sizes[bi], rules, sizes)
            if g is None:
                missing.append(name)
                continue
            kind, val = g
            if kind != "rule":
                from_pdf.append(name)
            if kind == "text":
                setv(ws, f"{col}{r}", val)
            elif kind == "pdf":  # 通知單的值 − 基準碼，直接接基準碼欄（一格讀錯不會連帶影響其他碼）
                setv(ws, f"{col}{r}", f"={cols[bi]}{r}{calc.delta_expr(val)}")
            elif val == "建議放縮" or not val[0].isdigit():
                setv(ws, f"{col}{r}", val)
            else:
                op = "-" if i < bi else "+"
                setv(ws, f"{col}{r}", f"={cols[ri]}{r}{op}{calc.grade_expr(val)}")
    missing, from_pdf = list(dict.fromkeys(missing)), list(dict.fromkeys(from_pdf))
    if from_pdf:
        rep.notes.append(f"尺寸表：{'、'.join(from_pdf)} 照通知單 PDF 的尺寸跳法推算，其他部位用設定頁跳碼表")
    if bad_rows:
        rep.warnings.append(f"尺寸表：通知單尺寸跳法 {'、'.join(dict.fromkeys(bad_rows))}，可能讀錯，這幾列改用跳碼表推算。"
                            f"請到「尺寸」分頁核對「PDF 尺寸跳法」後重新輸出")
    if suspects:
        rep.warnings.append(f"尺寸表：通知單尺寸跳法 {'、'.join(dict.fromkeys(suspects))} 和基準碼差太多，可能讀錯，"
                            f"這幾格改用跳碼表推算。請到「尺寸」分頁核對「PDF 尺寸跳法」後重新輸出")
    if missing:  # 跳碼表找不到的部位只會有基準碼，提醒使用者補跳碼
        rep.warnings.append(f"尺寸表：{'、'.join(missing)} 通知單沒有跳法、「{cfg.get('label', '')}」跳碼表也沒有設定，"
                            f"只填了基準碼 {base}，其他尺碼留空。請到設定頁「尺碼類型」補跳碼後重新輸出")


# ---------- 產樣 ----------
def fill_sample(wb, data, review, settings, rep):
    m = settings["template_map"]["產樣"]
    ws = _sheet(wb, m["sheet"], rep)
    if ws is None:
        return
    setv(ws, m["style_cell"], f"{m['style_prefix']}{data.get('style_no', '')}")
    label = calc.size_label(base_size(data, settings), calc.type_cfg(settings, data.get("size_type")))
    parts = [x for x in data.get("measurements", []) if calc.has_value(x)]
    blocks = [dict(b) for b in m["blocks"]]
    for b in blocks:  # 每組實際有框線的欄（範本第 2 組只有 C～I 7 欄，不能寫到框外）
        b["cols"] = _boxed_cols(ws, b["spec_row"], m["cols"])

    def need_blocks():
        n, left = 0, len(parts)
        while left > 0:
            left -= len(blocks[min(n, len(blocks) - 1)]["cols"])
            n += 1
        return n
    need = need_blocks()
    if need > len(blocks) and len(blocks) >= 2:  # 部位多：照最後一組的格式往下多複製幾組，下方條文、照片位置一起移
        stride = blocks[-1]["name_row"] - blocks[-2]["name_row"]
        idx0 = blocks[-1]["update_row"] + 1
        for _ in range(need - len(blocks)):
            last = blocks[-1]
            src = last["update_row"] - stride + 1  # 上一組（含前面的空白列）
            dst = last["update_row"] + 1
            insert_rows_keep(ws, dst, stride, src)
            _clone_rows(ws, src, stride, dst)
            blocks.append({k: (v + stride if k != "cols" else v) for k, v in last.items()})
        added = (need - len(m["blocks"])) * stride
        rep.shifts[ws.title] = (idx0, added)
        rep.notes.append(f"產樣表部位有 {len(parts)} 個，多加 {need - len(m['blocks'])} 組（{added} 列），下方內容與照片位置已一起往下移")
    cap = sum(len(b["cols"]) for b in blocks)
    if len(parts) > cap:
        rep.warnings.append(f"產樣表只有 {cap} 個部位欄，{len(parts) - cap} 個沒有寫入")
    devs = review.get("deviations", {})
    upds = review.get("update_notes", {})
    k = 0
    for b in blocks:
        setv(ws, f"{m['size_label_col']}{b['dev_row']}", label)
        for col in m["cols"]:
            if col not in b["cols"]:  # 框外的欄清空（上一款可能留下）
                for key in ("name_row", "method_row", "spec_row", "dev_row", "update_row"):
                    _clear(ws, f"{col}{b[key]}")
                continue
            p = parts[k] if k < len(parts) else None
            k += 1
            setv(ws, f"{col}{b['name_row']}", p["part"] if p else None)
            setv(ws, f"{col}{b['method_row']}", (p.get("method") or None) if p else None)
            setv(ws, f"{col}{b['spec_row']}", calc.spec_value(p) if p else None)
            setv(ws, f"{col}{b['dev_row']}", (devs.get(p["part"]) or None) if p else None)
            upd = None
            if p:
                upd = upds.get(p["part"]) or (str(p.get("updated") or "").strip() or None)
            setv(ws, f"{col}{b['update_row']}", upd)

    r_imp = _find_row(ws, m["improve_marker"])
    r_not = _find_row(ws, m["notice_marker"])
    if not (r_imp and r_not):
        rep.warnings.append("產樣找不到「改進事項／注意事項」標題，評語沒有寫入")
        return
    max_col = ws.max_column
    # 改進事項區：清掉舊款評語（保留右側「原樣／初樣」標籤欄）
    keep = set(m["keep_cols_in_improve"])
    for r in range(r_imp + 1, r_not):
        for ci in range(1, max_col + 1):
            col = get_column_letter(ci)
            if col not in keep:
                _clear(ws, f"{col}{r}")
    improve = [x for x in review.get("improve", []) if x.strip()]
    start = r_not - m["improve_lines"] - 1
    if len(improve) > m["improve_lines"]:
        rep.warnings.append(f"改進事項超過 {m['improve_lines']} 條，多的沒有寫入")
    for i, t in enumerate(improve[:m["improve_lines"]]):
        setv(ws, f"{m['improve_col']}{start + i}", t)
    # 注意事項區：清 E 欄之後的舊評語，保留 A 欄固定條文與結尾「請提供大貨布」
    r_end = _find_row(ws, m["notice_end_marker"]) or (r_not + 8)
    notice_ci = openpyxl.utils.column_index_from_string(m["notice_col"])
    for r in range(r_not + 1, r_end):
        for ci in range(notice_ci, max_col + 1):
            _clear(ws, f"{get_column_letter(ci)}{r}")
    notice = [x for x in review.get("notice", []) if x.strip()]
    slots = r_end - r_not - 1
    if len(notice) > slots:
        rep.warnings.append(f"注意事項超過 {slots} 條，多的沒有寫入")
    for i, t in enumerate(notice[:slots]):
        setv(ws, f"{m['notice_col']}{r_not + 1 + i}", t)


def existing_comments(template_path, settings):
    """讀範本裡上一款的評語，給 AI 當語氣參考。"""
    try:
        wb = openpyxl.load_workbook(template_path)
    except Exception:
        return []
    m = settings["template_map"]["產樣"]
    if m["sheet"] not in wb.sheetnames:
        return []
    ws = wb[m["sheet"]]
    r_imp, r_end = _find_row(ws, m["improve_marker"]), _find_row(ws, m["notice_end_marker"])
    out = []
    if r_imp and r_end:
        for row in ws.iter_rows(min_row=r_imp + 1, max_row=r_end - 1):
            for c in row:
                if isinstance(c.value, str) and c.value.strip().startswith("*") and c.value not in out:
                    out.append(c.value.strip())
    return out


# ---------- 總入口 ----------
def fill(template_path, out_path, job, settings):
    rep = Report()
    wb = openpyxl.load_workbook(template_path)
    data, review = job.get("data", {}), job.get("review", {})
    fill_order(wb, data, settings, rep)
    fill_accessories(wb, data, review, settings, rep)
    fill_sizechart(wb, data, settings, rep)
    fill_sample(wb, data, review, settings, rep)

    imgs = settings["template_map"]["images"]
    for key, slot in imgs.items():
        if slot["sheet"] not in wb.sheetnames:
            continue
        ws = wb[slot["sheet"]]
        anchor = shifted_anchor(rep, slot["sheet"], slot["anchor"])  # 顏色多、插入列後，下方的截圖位置跟著移
        remove_images_at(ws, [anchor])
        path = (job.get("crop_files") or {}).get(key)
        if path and Path(path).exists():
            add_image(ws, path, anchor, slot["max"])
        else:
            rep.warnings.append(f"沒有「{slot['label']}」截圖，{slot['sheet']} 該位置留空")

    m = settings["template_map"]["產樣"]
    if m["sheet"] in wb.sheetnames:
        ws = wb[m["sheet"]]
        n_old = len(ws._images)
        ws._images = []  # 產樣照片是上一款的，一律清掉
        photos = [p for p in job.get("photos", []) if Path(p).exists()]
        slots = [shifted_anchor(rep, ws.title, a) for a in m["photo_slots"]]
        for p, anchor in zip(photos, slots):
            add_image(ws, p, anchor, m["photo_size"])
        if len(photos) > len(slots):
            rep.warnings.append(f"產樣照片超過 {len(slots)} 張，多的沒有放")
        if n_old and not photos:
            rep.notes.append(f"已清除產樣上一款的 {n_old} 張照片；這款還沒放照片")
    fill_blocks(wb, review, settings, rep)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return rep


# ---------- 評語圖文說明（設定頁開啟後才有） ----------


def _item_rows(ws, b, row, ci=1):
    """這一項從 row 開始要佔幾列（圖的高度、圖說明與文字行數；多張圖照 item_layout 並排／換排，與實際放置同一個算法）。"""
    lines = len(str(b.get("text") or "").strip().splitlines())
    places, _, (tr, _), bottom, _ = item_layout(ws, b, row, ci)
    if not places:
        return lines
    return max(bottom, tr + lines - 1) - row + 1


def _photos_bottom(ws, r_top, r_bottom):
    """r_top～r_bottom 之間已放的圖（產樣照片）最下緣在第幾列；沒有圖＝r_top（改進事項標題列）。"""
    bottom = r_top
    for img in ws._images:
        at = _anchor_of(img)
        row = at[1] + 1 if at else 0
        if r_top < row < r_bottom:
            bottom = max(bottom, row + _rows_for_height(ws, row, img.height) - 1)
    return bottom


def _place_improve_items(ws, review, settings, rep):
    """改進事項的「改進區」（資料鍵 reminders，舊名改進圖、加強提醒；文字顏色 color 空白＝紅）放進產樣改進事項區：接在最後一張產樣照片下方、注意事項上方，
    放不下就在注意事項前插入列（注意事項、列印範圍、下方圖片一起往下移）。項目自己填了儲存格的照那格。
    使用者原話（2026-12-07）：「要將文字改成"改進事項"並存放位置改為綠色改進事項的位置中」；文字與圖「合併成同一個」。"""
    m = settings["template_map"]["產樣"]
    r_not = _find_row(ws, m["notice_marker"])
    n_text = min(len([x for x in review.get("improve", []) if x.strip()]), m["improve_lines"])
    cur = r_not - m["improve_lines"] - 1 + n_text if r_not else None
    if cur is not None and not n_text:  # 沒有改進事項文字：接在最後一張產樣照片下方（使用者 2026-12-07：照片格沒用完時中間「都浪費了」）
        cur = min(cur, _photos_bottom(ws, _find_row(ws, m["improve_marker"]) or 0, r_not) + 2)
    placed, nxt = 0, {}
    for n, b in enumerate(review.get("reminders") or [], 1):
        b = dict(b, text_pos=b.get("text_pos") or "right")
        auto = not str(b.get("cell") or "").strip() and cur is not None
        if auto:
            b["cell"] = f"{m['improve_col']}{cur}"
            while (over := cur + _item_rows(ws, b, cur, openpyxl.utils.column_index_from_string(m["improve_col"])) - (r_not - 1)) > 0:  # 注意事項上方留一列空白
                insert_rows_keep(ws, r_not, over, r_not - 1)
                r_not += over
        color = IMPROVE_COLORS.get(b.get("color")) or IMPROVE_COLORS["red"]
        # 逐行顏色（使用者 2026-12-22：「可能我這一行要紅色 這一行黑色」）：line_colors＝{這一行的文字: red／black／blue}，沒選的行用整區顏色
        lc = {str(k).strip(): v for k, v in (b.get("line_colors") or {}).items()}
        ls = {str(k).strip(): v for k, v in (b.get("line_segs") or {}).items()}
        if _place_item(ws, b, n, "改進事項", rep, nxt, color=color,
                       line_color=lambda s, lc=lc: IMPROVE_COLORS.get(lc.get(str(s).strip())),
                       line_runs=lambda s, base, ls=ls: line_runs(s, base, ls.get(str(s).strip()))):
            placed += 1
            if auto:
                cur = nxt[ws.title]
    return placed


def line_runs(line, base, segs):
    """同一行裡部分文字的顏色（改進區 line_segs；使用者 2026-12-22：「某段文字可修改顏色」）→ [(文字, ARGB)…] 連續同色合併；
    segs＝[[起, 迄, red／black／blue]…]，位置以去掉頭尾空白的那一行算（畫面也這樣算）。沒有 segs 回 None。"""
    if not segs:
        return None
    core = str(line).strip()
    off = str(line).find(core) if core else 0
    cols = [base] * len(str(line))
    for seg in segs:
        try:
            s, e, c = int(seg[0]), int(seg[1]), IMPROVE_COLORS.get(seg[2])
        except (TypeError, ValueError, IndexError):
            continue
        for i in range(max(0, s), min(len(core), e)):
            if c:
                cols[off + i] = c
    out = []
    for ch, c in zip(str(line), cols):
        if out and out[-1][1] == c:
            out[-1][0] += ch
        else:
            out.append([ch, c])
    return [(t, c) for t, c in out]


def fill_blocks(wb, review, settings, rep):
    """把「圖文說明」逐項放進指定工作表與儲存格：可只有文字、只有圖、或圖＋文（文字在圖下方或右側）。
    沒指定位置＝接在該工作表最後一列下方，多項依序往下排。放在列印範圍外會自動延伸列印範圍。
    改進區（資料鍵 reminders，舊名加強提醒；一區多張圖並排、每張可有圖說明、整區文字在右側或下方、文字可選紅／黑／藍粗體）一律開啟，
    放產樣改進事項區（_place_improve_items）。"""
    nxt = {}
    sheet = settings["template_map"]["產樣"]["sheet"]
    rem = 0
    if review.get("reminders"):
        ws = _sheet(wb, sheet, rep)
        rem = _place_improve_items(ws, review, settings, rep) if ws is not None else 0  # 自己的排列紀錄：圖文說明照舊接在最下方
    if rem:
        rep.notes.append(f"已放入 {rem} 個改進區（改進事項的圖＋文字）")
    if not settings.get("comment_blocks"):
        return
    placed = 0
    for n, b in enumerate(review.get("blocks") or [], 1):
        ws = _sheet(wb, b.get("sheet") or sheet, rep)
        if ws is not None and _place_item(ws, b, n, "圖文說明", rep, nxt):
            placed += 1
    if placed:
        rep.notes.append(f"已放入 {placed} 項圖文說明")
