"""副料（NET副料資料單）：從副料單圖片讀文字、常用副料範本（存在設定檔，可依品項分類）。

使用者原話（2026-12-07）：「PDF辨識完畢後，應該在圖二多一個按鈕，可以選擇放上如圖一這樣的副料圖，然後辨識文字，
如果是常用的副料範本，也可以將範本存入設定檔，匯出的時候一起會出這樣，然後可以副料品項，"成人童裝女童等"」。

範本＝settings["acc_templates"]＝[{category, name, price_card, main_label, special_tag, wash_label,
images: {欄位: [{image: data/acc_lib 裡的檔名, width, cell}]}}]；(category, name) 相同就覆蓋。
圖片另存 data/acc_lib（設定匯出時一起帶走，store.export_settings）。
"""
import datetime as dt
import shutil
from pathlib import Path

from . import ai, defaults, ingest, service, store


def lib_dir():
    return store.DATA / "acc_lib"


def _job_path(job_id, path):
    """畫面傳來的圖片路徑必須在這份工作的資料夾裡（不可讀任意檔案）。"""
    base = store.job_dir(job_id).resolve()
    p = Path(path or "").resolve()
    if base not in p.parents or not p.is_file():
        raise ValueError("找不到這張副料單圖片，請重新選擇")
    return p


def read_sheet(job_id, path):
    """「讀取副料單圖片」：AI 讀價格卡、主標、特殊掛卡、洗標，讀到的才覆蓋（讀不到的欄位保留原本的值）。"""
    job = store.load_job(job_id)
    if job is None:
        raise ValueError("找不到這份工作")
    img = _job_path(job_id, path)
    settings = store.load_settings()
    service.begin_run(job_id, "acc")
    service.set_progress(job_id, "read", steps=service.progress_steps(settings, "acc"), note="讀取副料單")
    out, info = service.call_ai(ai.read_acc, settings, [str(img)], hint=service.gloss_hint(settings))
    service.set_progress(job_id, "done", "completed", note="完成")
    service.record_ai(job, "acc", info)
    got = {k: str(out.get(k) or "").strip() for k in defaults.ACC_KEYS}
    filled = {k: v for k, v in got.items() if v}
    job["data"].update(filled)
    acc_fields = set(defaults.ACC_LABELS) | set(defaults.ACC_LABELS.values())  # 舊的副料存疑換成這次的
    doubts = [d for d in job["data"].get("doubts", []) if d.get("field") not in acc_fields]
    job["data"]["doubts"] = doubts + [d for d in out.get("doubts") or [] if d.get("field")]
    service.gloss_finish(job, settings, fields=list(filled))  # 名詞庫校正（例：吊擺標→吊折標），只動這次讀到的副料
    filled = {k: job["data"][k] for k in filled}
    names ="、".join(f"{defaults.ACC_LABELS[k]} {v}" for k, v in filled.items()) or "沒有讀到任何副料"
    service._log(job, f"讀取副料單圖片：{names}（{service.ai_note(info)}）")
    service.run_took(job, "讀取副料單")
    job["last_ai"] = info
    store.save_job(job)
    return job


# ---------- 副料範本 ----------
def templates(settings=None):
    return list((settings or store.load_settings()).get("acc_templates") or [])


def _find(tpls, category, name):
    return next((i for i, t in enumerate(tpls) if t.get("category", "") == category and t.get("name", "") == name), -1)


def save_template(job_id, category, name):
    """把這份工作目前的副料（文字＋圖片）存成範本；同品項同名稱＝覆蓋。圖片複製到 data/acc_lib。"""
    category, name = str(category or "").strip(), str(name or "").strip()
    if not name:
        raise ValueError("請填範本名稱")
    job = store.load_job(job_id)
    if job is None:
        raise ValueError("找不到這份工作")
    d = job["data"]
    tpl = {"category": category, "name": name, **{k: str(d.get(k) or "").strip() for k in defaults.ACC_KEYS}, "images": {}}
    lib = lib_dir()
    lib.mkdir(parents=True, exist_ok=True)
    for key, items in ((job.get("review") or {}).get("acc_images") or {}).items():
        for it in items or []:
            src = Path(it.get("image") or "")
            if not src.is_file():
                continue
            dst = lib / f"{dt.datetime.now():%Y%m%d%H%M%S%f}_{ingest._safe_name(src.name)}"
            shutil.copyfile(src, dst)
            tpl["images"].setdefault(key, []).append({"image": dst.name, "width": it.get("width") or 220, "cell": it.get("cell") or ""})
    tpls = templates()
    i = _find(tpls, category, name)
    if i >= 0:
        tpls[i] = tpl
    else:
        tpls.append(tpl)
    store.save_settings({"acc_templates": tpls})
    _clean_lib(tpls)
    return tpls


def delete_template(category, name):
    tpls = templates()
    i = _find(tpls, str(category or ""), str(name or ""))
    if i < 0:
        raise ValueError("找不到這個範本")
    tpls.pop(i)
    store.save_settings({"acc_templates": tpls})
    _clean_lib(tpls)
    return tpls


def apply_template(job_id, category, name):
    """把範本套到這份工作：四項文字全部換成範本的（範本空白＝清空），圖片換成範本的（複製到工作資料夾）。"""
    tpls = templates()
    i = _find(tpls, str(category or ""), str(name or ""))
    if i < 0:
        raise ValueError("找不到這個範本")
    t = tpls[i]
    job = store.load_job(job_id)
    if job is None:
        raise ValueError("找不到這份工作")
    for k in defaults.ACC_KEYS:
        job["data"][k] = str(t.get(k) or "")
    blocks = store.job_dir(job_id) / "blocks"
    blocks.mkdir(parents=True, exist_ok=True)
    imgs = {}
    for key, items in (t.get("images") or {}).items():
        for it in items or []:
            src = lib_dir() / Path(str(it.get("image") or "")).name
            if not src.is_file():
                continue
            dst = blocks / f"{dt.datetime.now():%H%M%S%f}_{src.name}"
            shutil.copyfile(src, dst)
            imgs.setdefault(key, []).append({"image": str(dst), "width": it.get("width") or 220, "cell": it.get("cell") or ""})
    job.setdefault("review", {})["acc_images"] = imgs
    label = f"{t['category']}／{t['name']}" if t.get("category") else t["name"]
    service._log(job, f"套用副料範本「{label}」")
    store.save_job(job)
    return job


def _clean_lib(tpls):
    """刪掉沒有任何範本在用的圖片（範本刪除或覆蓋後）。工作裡用的是複製出去的檔，不受影響。"""
    used = {Path(str(it.get("image") or "")).name for t in tpls for items in (t.get("images") or {}).values() for it in items or []}
    if lib_dir().exists():
        for p in lib_dir().iterdir():
            if p.is_file() and p.name not in used:
                p.unlink(missing_ok=True)
