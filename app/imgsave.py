"""設定頁「儲存路徑」：Excel 與做好的圖片存到哪裡（路徑規則只在這裡）。
檔案資料夾 file_dir：output_dir；勾 file_subfolder＝output_dir\\單號\\（Excel 和圖片放進每一單自己的資料夾）。彙總.csv 一律在 output_dir。
圖片資料夾 image_mode：same＝與這一單的檔案資料夾相同；auto＝output_dir\\單號\\（只有圖片分單號，Excel 照檔案資料夾）；
custom＝指定資料夾（空白＝檔案資料夾\\圖片）。
圖片種類 image_kinds：remind＝加強提醒；general＝一般圖片（產樣照片＋圖文說明的圖，不含加強提醒）；all＝全部；none＝都不儲存（輸出 Excel 時不存圖，使用者 2026-12-07 要的選項）。"""
import datetime as dt
import shutil
from pathlib import Path

from . import ingest, store
from .xlhelp import item_images

KINDS = ("remind", "general", "all", "none")


def style_of(job):
    return str(job["data"].get("style_no") or job["id"])


def file_dir(s, style=""):
    """這一單的 Excel 存放資料夾。"""
    out = Path(s["output_dir"])
    return out / ingest._safe_name(style) if s.get("file_subfolder") and style else out


def image_dir(s, style=""):
    out = Path(s["output_dir"])
    mode = s.get("image_mode")
    if mode == "custom":
        return Path(s.get("image_dir") or out / "圖片")
    if mode == "auto":
        return out / ingest._safe_name(style) if style else out
    return file_dir(s, style)


def job_images(job, kinds):
    """這份工作要存的圖：[(原檔, 說明)]；說明＝提醒N／照片N／圖文N（N 與畫面上的編號相同）。"""
    jd, r = store.job_dir(job["id"]), job.get("review") or {}
    items = []
    if kinds in ("remind", "all"):
        for n, b in enumerate(r.get("reminders") or [], 1):  # 一項多張圖：提醒N-1、提醒N-2…；只有一張照舊叫提醒N
            imgs = item_images(b)
            items += [(jd / "blocks" / Path(it["image"]).name, f"提醒{n}" if len(imgs) == 1 else f"提醒{n}-{k}") for k, it in enumerate(imgs, 1)]
    if kinds in ("general", "all"):
        items += [(jd / "photos" / Path(p).name, f"照片{n}") for n, p in enumerate(job.get("photos") or [], 1)]
        items += [(jd / "blocks" / Path(b["image"]).name, f"圖文{n}") for n, b in enumerate(r.get("blocks") or [], 1) if b.get("image")]
    return [(p, label) for p, label in items if p.is_file()]


def copy_images(job, items, s):
    """複製成「單號_說明.副檔名」。同名且內容相同＝不重複存；同名但內容不同＝加時間，不覆蓋。回傳存檔路徑。"""
    style = style_of(job)
    d = image_dir(s, style)
    if not items:  # 沒有要存的（含「都不儲存」）：不建空資料夾
        return [], d
    d.mkdir(parents=True, exist_ok=True)
    paths = []
    for src, label in items:
        stem = ingest._safe_name(f"{style}_{label}" if label else style)
        out = d / f"{stem}{src.suffix}"
        if out.exists() and out.read_bytes() != src.read_bytes():
            out = d / f"{stem}_{dt.datetime.now():%m%d-%H%M%S}{src.suffix}"
        if not out.exists():
            shutil.copyfile(src, out)
        paths.append(out)
    return paths, d
