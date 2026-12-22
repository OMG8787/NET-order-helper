"""收檔：PDF／ZIP／圖片 → 每頁一張 PNG。ZIP 裡的 xlsx 當成範本候選回報。"""
import io
import zipfile
from pathlib import Path

import pymupdf
from PIL import Image

IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}


def _safe_name(name):
    return "".join(ch for ch in Path(name).name if ch not in '<>:"/\\|?*').strip() or "file"


def ingest(src_path, pages_dir, dpi=200):
    """回傳 {"pages": [png 路徑...], "xlsx": [從 ZIP 取出的 xlsx 路徑...], "warnings": [...]}"""
    pages_dir = Path(pages_dir)
    pages_dir.mkdir(parents=True, exist_ok=True)
    result = {"pages": [], "xlsx": [], "warnings": []}
    _ingest_one(Path(src_path), pages_dir, dpi, result, depth=0)
    return result


def _next_png(pages_dir, result):
    return pages_dir / f"p{len(result['pages']) + 1:03d}.png"


def _ingest_one(path, pages_dir, dpi, result, depth):
    ext = path.suffix.lower()
    if ext == ".pdf":
        with pymupdf.open(path) as doc:
            for page in doc:
                out = _next_png(pages_dir, result)
                page.get_pixmap(dpi=dpi).save(out)
                result["pages"].append(str(out))
    elif ext in IMG_EXT:
        out = _next_png(pages_dir, result)
        Image.open(path).convert("RGB").save(out)
        result["pages"].append(str(out))
    elif ext == ".zip" and depth == 0:
        extract_dir = pages_dir.parent / "zip"
        extract_dir.mkdir(exist_ok=True)
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                name = info.filename
                try:  # 中文檔名在舊版壓縮軟體常是 cp950
                    if not (info.flag_bits & 0x800):
                        name = name.encode("cp437").decode("cp950")
                except (UnicodeEncodeError, UnicodeDecodeError):
                    pass
                target = extract_dir / _safe_name(name)  # 只取檔名，防止路徑穿越
                target.write_bytes(z.read(info))
                if target.suffix.lower() in (".xlsx", ".xlsm"):
                    result["xlsx"].append(str(target))
                else:
                    _ingest_one(target, pages_dir, dpi, result, depth + 1)
    elif ext in (".xlsx", ".xlsm"):
        result["xlsx"].append(str(path))
    else:
        result["warnings"].append(f"不支援的檔案：{path.name}")


def crop(page_png, rect, out_path):
    """rect = [x0,y0,x1,y1] 頁面比例。"""
    im = Image.open(page_png)
    w, h = im.size
    x0, y0, x1, y1 = rect
    box = (int(min(x0, x1) * w), int(min(y0, y1) * h), int(max(x0, x1) * w), int(max(y0, y1) * h))
    im.crop(box).save(out_path)
    return out_path
