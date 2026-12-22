"""頁面方向與轉正後重讀的跳法合併（從 service.py 原樣搬來，service 仍以同名匯入）。"""
from pathlib import Path

from . import verify


def rotate_pages(job, rotations):
    """依 AI 回報的頁面方向把頁面圖轉正（順時針 90／180／270 度），回傳有轉的頁索引（0 起算）。"""
    from PIL import Image
    turned = []
    for r in rotations or []:
        try:
            i, deg = int(str(r.get("page")).strip()) - 1, int(str(r.get("rotate")).strip()) % 360
        except (TypeError, ValueError):
            continue
        if deg not in (90, 180, 270) or not 0 <= i < len(job.get("pages", [])) or i in turned:
            continue
        p = Path(job["pages"][i])
        with Image.open(p) as im:
            out = im.rotate(-deg, expand=True)  # PIL 是逆時針，負號＝順時針
        out.save(p)
        turned.append(i)
    return sorted(turned)


def merge_size_values(data, again):
    """把轉正後重讀的尺寸跳法（size_values、grade）併回第一次的結果；部位名稱相同才併，第一次沒有的部位整筆加入。"""
    again = verify._aligned(data, again)  # 轉正後讀到的部位名寫法可能不同（下袖襱／下袖攏），先對齊才不會多一列
    by_part = {}
    for m in data.setdefault("measurements", []):
        by_part.setdefault(m.get("part", ""), []).append(m)
    used = {}
    for m in (again or {}).get("measurements", []):
        if not m.get("size_values") and not m.get("grade"):
            continue
        part = m.get("part", "")
        k = used.get(part, 0)
        if part in by_part and k < len(by_part[part]):  # 同名部位（如兩個肩帶全長）依出現順序對應
            tgt = by_part[part][k]
            tgt["size_values"], tgt["grade"] = m.get("size_values", []), m.get("grade", "")
            used[part] = k + 1
        elif part not in by_part:
            data["measurements"].append(m)
