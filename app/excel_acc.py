"""製單「其它各項細節規定」的副料：價格卡、主標、特殊掛卡、洗標，與依顏色分組的下一列（從 excel_fill.py 搬出，fill 時呼叫）。
使用者原話（2026-12-07）：「要讀的橫列區塊 1.主標 2.價格卡 3.特殊掛卡 …需要增加讀取color位置，如圖現在有兩個type"CL-283(白)"、
"CL-293(黑)"，對應上方顏色編號#003、#701、#602、"#900"，需要輸出成圖二這樣」→ 第一列「*主標：小女吊擺標 CL-283/CL-293」，
下一列「CL-283 #003/#701/#602」「CL-293 #900」（藍字）。童裝／BABY 通常只有一種，資料 <鍵>_colors 空白＝不寫第二列。"""
import re

from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Font
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.utils.cell import coordinate_from_string

from .xlhelp import _place_item, _top_left, setv, shifted_anchor

COLOR_SUFFIX = "_colors"  # data["main_label_colors"]＝「CL-283 #003/#701/#602；CL-293 #900」
BLUE = "FF0000FF"
GROUP_STEP = 6  # 範本沒有舊的分組格時，第二組起每組往右 6 欄（空白範本 主標 H36、N36）
LAST_COL = 23  # 往右最多到 W 欄（X 欄起是包裝褶法說明）


def _shift_cell(rep, sheet, coord):
    """範本格位（如 A35）：該工作表插入過列且在下方，就跟著往下移（同 shifted_anchor）。"""
    col, row = coordinate_from_string(coord)
    return f"{col}{shifted_anchor(rep, sheet, [0, row - 1])[1] + 1}"


def _find_label(ws, cell, name):
    """這一項在範本實際的格子：預設格的字以 name（或 *name）開頭就用它；否則在附近（上 5 列～下 15 列、A～Y 欄）找第一個；
    都沒有＝預設格（空白範本）。使用者的範本位置不一：71-15-204 主標 J35、特殊掛卡 J45；空白範本 H35、H47。"""
    def hit(c):
        return str(_top_left(ws, c).value or "").strip().lstrip("*").startswith(name)
    if hit(cell):
        return cell
    _, row = coordinate_from_string(cell)
    for r in range(max(1, row - 5), row + 16):
        for ci in range(1, 26):
            if hit(f"{get_column_letter(ci)}{r}"):
                return f"{get_column_letter(ci)}{r}"
    return cell


def _end_col(ws, row, ci):
    """這一項往右到哪一欄：同一列右邊下一個有字（不含舊的 # 分組）的格前一欄。"""
    for c in range(ci + 1, LAST_COL + 1):
        v = ws.cell(row, c).value
        if v not in (None, "") and "#" not in str(v):
            return c - 1
    return LAST_COL


def fill_color_groups(ws, label, groups):
    """清掉這一項上一款留下的 # 分組（同一列與下一列），再把 groups 寫在下一列（藍字）。回傳分組用了幾列（0＝沒寫）。"""
    col, row = coordinate_from_string(label)
    ci = column_index_from_string(col)
    end = _end_col(ws, row, ci)
    old = []
    for r in (row, row + 1):
        for c in range(ci + (r == row), end + 1):
            cell = ws.cell(r, c)
            if not isinstance(cell, MergedCell) and cell.value is not None and "#" in str(cell.value):
                if r == row + 1:
                    old.append(c)
                cell.value = None
    cols = sorted(old) or [ci]
    r, k, used = row + 1, 0, 0
    for g in groups:  # 放不下（超過這一項的範圍）就換到再下一列，不跑進旁邊那一項
        c = cols[k] if k < len(cols) else cols[-1] + GROUP_STEP * (k - len(cols) + 1)
        if c > end and k:
            r, k, c = r + 1, 0, cols[0]
        coord = f"{get_column_letter(c)}{r}"
        setv(ws, coord, g)
        cell = _top_left(ws, coord)
        f = cell.font
        cell.font = Font(name=f.name, size=f.size, bold=f.bold, italic=f.italic, color=BLUE)
        k, used = k + 1, r - row
    return used


def split_groups(text):
    return [x.strip() for x in re.split(r"[；;\n]", str(text or "")) if x.strip()]


def fill_accessories(wb, data, review, settings, rep):
    """製單「其它各項細節規定」下方：價格卡、主標、特殊掛卡、洗標（NET副料資料單讀到的文字，使用者可改）。
    使用者原話：「有給就匯入，沒給就空白，我自己配」「圖片可以新增，就會像是圖文說明這樣」。
    價格卡／主標沒有值＝只寫前綴（*價格卡：），特殊掛卡沒有值＝整格清空；洗標沒有值＝保留範本原本的字（固定寫法）。
    依顏色分組（<鍵>_colors）寫在下一列；有分組時圖片從再下一列開始。
    圖片：review["acc_images"]＝{欄位: [{image, cell, width}]}，cell 空白＝從範本對照 img 那格開始、往右接著放。"""
    m = settings["template_map"]["製單"]
    acc = m.get("accessories") or {}
    ws = wb[m["sheet"]] if m["sheet"] in wb.sheetnames else None
    if ws is None or not acc:
        return
    imgs = (review or {}).get("acc_images") or {}
    filled = []
    for key, slot in acc.items():
        val = str(data.get(key) or "").strip()
        name = slot.get("prefix", "").strip("*：: ")
        default = _shift_cell(rep, ws.title, slot["cell"])
        cell = _find_label(ws, default, name)
        if val:
            setv(ws, cell, slot.get("prefix", "") + val)
            filled.append(f"{name} {val}")
        elif key == "special_tag":
            setv(ws, cell, None)
        elif key != "wash_label":
            setv(ws, cell, slot.get("prefix") or None)
        grouped = 0
        if key != "wash_label":
            groups = split_groups(data.get(key + COLOR_SUFFIX))
            grouped = fill_color_groups(ws, cell, groups)
            if grouped:  # 圖片往下移 grouped 列
                filled.append(f"{name}依顏色 {'、'.join(groups)}")
        # 圖片位置跟著實際找到的格子走（範本 img 與文字格的相對位置）；img 空白＝文字的下一列
        # （舊設定的範本對照存在各台電腦，洗標的 img 是空白：照這條規則也有位置放）
        lc, lr = coordinate_from_string(cell)
        start = f"{lc}{lr + 1 + grouped}"
        if slot.get("img"):
            _, dr = coordinate_from_string(default)
            _, ir = coordinate_from_string(_shift_cell(rep, ws.title, slot["img"]))
            start = f"{lc}{lr + (ir - dr) + grouped}"
        nxt = {}
        col_px = 0
        for n, it in enumerate(imgs.get(key) or [], 1):
            it = dict(it)
            if not it.get("cell") and start:
                it["cell"] = _col_offset(ws, start, col_px)
            if _place_item(ws, it, n, f"{name}圖片", rep, nxt):
                col_px += max(60, min(int(it.get("width") or 220), 900)) + 8
    if filled:
        rep.notes.append("副料：" + "、".join(filled))


def _col_offset(ws, coord, px):
    """從 coord 往右 px 像素大約是哪一格（多張副料圖並排用）；欄寬 1 字元約 7 像素，沒設欄寬當 8.43。"""
    col, row = coordinate_from_string(coord)
    ci = column_index_from_string(col)
    while px > 0:
        w = ws.column_dimensions[get_column_letter(ci)].width or 8.43
        px -= w * 7
        ci += 1
    return f"{get_column_letter(ci)}{row}"
