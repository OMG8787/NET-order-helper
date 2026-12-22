"""Excel 底層工具：寫格子（合併格寫左上）、放圖、列高欄寬換算、列印範圍延伸、圖＋文一項的放置。
excel_fill 與 excel_acc 共用（從 excel_fill.py 原樣搬出，解兩者循環匯入）。"""
from pathlib import Path

from openpyxl.cell.cell import MergedCell
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter
from PIL import Image


def shifted_anchor(rep, sheet, anchor):
    """範本對照的圖片錨點（0 起算的 [欄, 列]），若該工作表插入過列且錨點在下方，就跟著往下移。"""
    idx, n = rep.shifts.get(sheet, (None, 0))
    if n and anchor[1] >= idx - 1:
        return [anchor[0], anchor[1] + n]
    return list(anchor)


def _top_left(ws, coord):
    cell = ws[coord]
    if isinstance(cell, MergedCell):
        for rng in ws.merged_cells.ranges:
            if coord in rng:
                return ws.cell(rng.min_row, rng.min_col)
    return cell


def setv(ws, coord, value):
    _top_left(ws, coord).value = value


def add_image(ws, path, anchor, max_wh):
    with Image.open(path) as im:
        w, h = im.size
    mw, mh = max_wh
    scale = min(mw / w, mh / h)
    img = XLImage(str(path))
    img.width, img.height = int(w * scale), int(h * scale)
    ws.add_image(img, f"{get_column_letter(anchor[0] + 1)}{anchor[1] + 1}")


def _extend_print_area(ws, last_col, last_row=None):
    """列印範圍延伸到 last_col／last_row（範本只印到 J，量法搬到 L 時要一起印；圖文說明放在範圍外也要印）。"""
    from openpyxl.utils import column_index_from_string, range_boundaries
    pa = ws.print_area
    if not pa:
        return
    rng = pa.split("!")[-1].replace("$", "")
    c1, r1, c2, r2 = range_boundaries(rng)
    c2, r2 = max(c2, column_index_from_string(last_col)), max(r2, last_row or 0)
    ws.print_area = f"{get_column_letter(c1)}{r1}:{get_column_letter(c2)}{r2}"


def _rows_for_height(ws, row, px):
    """從 row 開始往下，要幾列才放得下 px 高（列高單位 pt，1pt＝4/3 px；沒設定列高＝15pt）。"""
    n, used = 0, 0.0
    while used < px:
        h = ws.row_dimensions[row + n].height or 15
        used += h * 4 / 3
        n += 1
    return n


def _cols_for_width(ws, col_idx, px):
    """從 col_idx 開始往右，要幾欄才放得下 px 寬（欄寬單位約 7px；沒設定＝8.43）。"""
    n, used = 0, 0.0
    while used < px:
        w = ws.column_dimensions[get_column_letter(col_idx + n)].width or 8.43
        used += w * 7 + 5
        n += 1
    return n


def _img_px(b):
    """這一項圖片放進 Excel 的 (寬, 高) 像素；沒有圖＝None（_place_item 與預估列數共用同一個算法）。"""
    img = b.get("image") or ""
    if not img or not Path(img).exists():
        return None
    with Image.open(img) as im:
        w, h = im.size
    width = max(60, min(int(b.get("width") or 300), 900))
    return width, int(h * width / w)


def item_images(b):
    """這一項的圖：[{image, width, …}]。改進事項新格式 images（一項多張，使用者 2026-12-08：「改進事項我希望同一格中可以放不只一張照片」）；
    圖文說明、副料圖與舊資料是單張 image／width。"""
    if isinstance(b.get("images"), list):
        return [x for x in b["images"] if x.get("image")]
    return [{"image": b["image"], "width": b.get("width")}] if b.get("image") else []


def _print_last_col(ws):
    """列印範圍最右欄（1 起算）；沒設列印範圍＝工作表最右欄。多張圖並排時超過這欄就換下一排。"""
    from openpyxl.utils import range_boundaries
    if ws.print_area:
        return range_boundaries(ws.print_area.split("!")[-1].replace("$", ""))[2]
    return ws.max_column


def text_lines(t):
    return str(t or "").strip().splitlines()


def item_layout(ws, b, row, ci):
    """一項「圖＋文字」的排法（放置與預估列數共用）：圖由左往右並排，超過列印範圍就換到下一排（第一排要在右側留 3 欄給文字）；
    每張圖可有自己的說明（images[k].text），放在那張圖正下方（改進區，使用者 2026-12-09：「圖一+圖二 然後下方圖一(文)+圖二(文)」）；
    整區文字 text_pos＝right：在第一排最後一張圖的右側，否則在所有圖（含圖說明）下方。只有一張圖、沒有圖說明時與以前完全相同。
    範本 71-15-204 列印範圍 A～K：300px 的圖 2 張並排（A～H）、文字 I～K；第 3 張換下一排。
    回傳 (圖 [(路徑, 欄, 列, 寬, 高)], 圖說明 [(列, 欄, 行)], 文字起點 (列, 欄), 圖的最下列, 最右欄)。找不到檔案的圖略過。"""
    right_text = b.get("text_pos") == "right" and text_lines(b.get("text"))
    last = _print_last_col(ws)
    limit = last - (3 if right_text else 0)  # 第一排：右側留 3 欄給文字；之後的排用整個寬度
    places, caps, c, r, band_rows, first_end = [], [], ci, row, 0, None
    bottom, right = row, ci
    for it in item_images(b):
        px = _img_px(it)
        if not px:
            continue
        nc, nr = _cols_for_width(ws, c, px[0]), _rows_for_height(ws, r, px[1])
        if c > ci and c + nc - 1 > limit:  # 這一排放不下：換下一排
            if first_end is None:
                first_end = c
            r, c, band_rows, limit = r + band_rows, ci, 0, last
            nc, nr = _cols_for_width(ws, c, px[0]), _rows_for_height(ws, r, px[1])
        cap = text_lines(it.get("text"))
        places.append((it["image"], c, r, px[0], px[1]))
        if cap:
            caps.append((r + nr, c, cap))
        band_rows = max(band_rows, nr + len(cap))
        bottom, right = max(bottom, r + nr - 1 + len(cap)), max(right, c + nc - 1)
        c += nc
    if first_end is None:
        first_end = c
    if not places:
        return places, caps, (row, ci), row, ci
    if b.get("text_pos") == "right":  # 多張圖：文字區不把列印範圍再往右撐（只有一張圖照舊）
        text_right = first_end + 3 if len(places) == 1 else min(first_end + 3, max(last, first_end))
        return places, caps, (row, first_end), bottom, max(right, text_right)
    return places, caps, (bottom + 1, ci), bottom, right


def _place_item(ws, b, n, what, rep, nxt, color=None, line_color=None, line_runs=None):
    """放一項「圖＋文字」：b＝{image 或 images（每張可有 text＝圖說明）, text, cell, width, text_pos}；cell 空白＝接在這張工作表最下方（nxt 記下一項起點）。
    color＝文字用這個顏色（ARGB）粗體 12 號（改進事項，預設紅）；None＝範本原字型。
    line_color(這一行) → 這一行的顏色（ARGB），給逐行顏色用（改進區 line_colors）；回傳 None 就用 color。
    line_runs(這一行, 這一行的顏色) → [(文字, ARGB)…]：同一行裡部分文字不同色（改進區 line_segs），2 段以上寫成儲存格多色文字。回傳是否有放東西。"""
    from openpyxl.styles import Font
    from openpyxl.utils import column_index_from_string
    from openpyxl.utils.cell import coordinate_from_string
    from openpyxl.utils.exceptions import CellCoordinatesException
    text = str(b.get("text") or "").strip()
    imgs = item_images(b)
    missing = [it for it in imgs if not Path(it["image"]).exists()]
    if missing:
        rep.warnings.append(f"{what}第 {n} 項的圖片找不到，只放文字" if len(imgs) == 1
                            else f"{what}第 {n} 項有 {len(missing)} 張圖片找不到，" + ("只放文字" if len(missing) == len(imgs) else "其他照放"))
    has_img = len(missing) < len(imgs)
    if not has_img:  # 圖都找不到：各張圖的說明接在文字後面，不會不見
        text = "\n".join(text_lines(text) + [x for it in imgs for x in text_lines(it.get("text"))])
    if not text and not has_img:
        return False
    sheet = ws.title
    cell = str(b.get("cell") or "").strip().upper()
    try:
        col, row = coordinate_from_string(cell)
    except CellCoordinatesException:
        if cell:
            rep.warnings.append(f"{what}第 {n} 項的位置「{cell}」看不懂，改放在最下方")
        col, row = "A", nxt.get(sheet) or ws.max_row + 2
    ci = column_index_from_string(col)
    places, caps, (tr, tc), bottom, right = item_layout(ws, b, row, ci)  # tr, tc＝文字起點

    def put(r, c, line):
        coord = f"{get_column_letter(c)}{r}"
        if _top_left(ws, coord).value not in (None, ""):
            rep.warnings.append(f"{what}第 {n} 項：{sheet}!{coord} 原本有內容，已被覆蓋")
        setv(ws, coord, line)
        col = (line_color(line) if line_color else None) or color
        runs = line_runs(line, col) if line_runs and col else None
        if runs and len(runs) == 1:
            col = runs[0][1]
        if col:
            _top_left(ws, coord).font = Font(color=col, bold=True, size=12)
        if runs and len(runs) > 1:
            from openpyxl.cell.rich_text import CellRichText, TextBlock
            from openpyxl.cell.text import InlineFont
            _top_left(ws, coord).value = CellRichText([TextBlock(InlineFont(b=True, sz=12, color=c), t) for t, c in runs])

    for path, c, r, width, height in places:
        add_image(ws, path, [c - 1, r - 1], [width, height])
    for r, c, cap in caps:  # 每張圖自己的說明：在那張圖正下方
        for i, line in enumerate(cap):
            put(r + i, c, line)
    lines = text.splitlines() if text else []
    for i, line in enumerate(lines):
        put(tr + i, tc, line)
    if lines:
        bottom = max(bottom, tr + len(lines) - 1)
        right = max(right, tc + 3) if len(places) <= 1 else right  # 多張圖：文字區已在 item_layout 算好，不再往右撐列印範圍
    nxt[sheet] = bottom + 2
    _extend_print_area(ws, get_column_letter(right), bottom)
    return True
