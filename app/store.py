"""設定與工作資料存放（data/ 資料夾，JSON 檔）。"""
import csv
import datetime as dt
import copy
import json
import shutil
import sys
import threading
import uuid
from pathlib import Path

from . import calc, defaults

# 打包成 exe 時，資料放在 exe 旁邊；原始碼執行時放在專案根目錄
ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
JOBS = DATA / "jobs"
SETTINGS_FILE = DATA / "settings.json"
FEEDBACK = ROOT / "反饋"  # 使用者反饋 .md（放在程式資料夾最上層，好找、好傳）
QUOTA_FILE = DATA / "model_quota.json"  # 今日額度用完：{AI 服務: {"模型#金鑰指紋": 恢復時間(Unix 秒)}}
USAGE_FILE = DATA / "ai_usage.json"  # AI 用量：{"days": {日期: {"服務商|指紋|模型": 次數與 token}}, "rate": {…: 標頭剩餘額度}}；保留天數＝設定 usage_keep_days
PATH_KEYS = ("template_path", "output_dir", "image_dir")
_lock = threading.Lock()


def to_rel(p):
    """程式資料夾內的路徑存成相對路徑，整個資料夾搬到別台電腦仍可用。"""
    if not p:
        return p
    try:
        return Path(p).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)  # 使用者自選的外部資料夾（如 D:\共用\輸出）保留原樣


def to_abs(p):
    if not p:
        return p
    q = Path(p)
    return str(q if q.is_absolute() else (ROOT / q).resolve())


def _read(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


# ---------- 設定 ----------
def load_settings():
    s = defaults.default_settings()
    saved = _read(SETTINGS_FILE, {})
    for k, v in saved.items():
        if isinstance(v, dict) and isinstance(s.get(k), dict) and k not in ("template_map", "grade_rules", "size_codes", "size_types"):
            s[k].update(v)
        else:
            s[k] = v
    _migrate(s, saved)
    if not s.get("output_dir"):
        s["output_dir"] = "output"
    for k in PATH_KEYS:
        s[k] = to_abs(s[k])
    if s["template_path"] and not Path(s["template_path"]).exists():
        s["template_path"] = ""  # 舊電腦的路徑、或範本檔被刪掉：這台找不到就當作沒設定
    if not s.get("template_path"):  # 沒設定時，用 data/templates 裡唯一的範本（打包時附上的那份）；Excel 開著時的 ~$ 暫存檔不算
        tpls = sorted(p for p in (DATA / "templates").glob("*.xls[xm]") if not p.name.startswith("~$")) \
            if (DATA / "templates").exists() else []
        if len(tpls) == 1:
            s["template_path"] = str(tpls[0])
    return s


def _fill_missing(dst, src):
    """把預設值裡新增的鍵補進已存的設定（不覆蓋使用者改過的值）。"""
    for k, v in src.items():
        if k not in dst:
            dst[k] = copy.deepcopy(v)
        elif isinstance(v, dict) and isinstance(dst[k], dict):
            _fill_missing(dst[k], v)


def _migrate(s, saved):
    """舊版設定升級：範本對照補新鍵；舊的 grade_rules／size_codes 搬進「大人」類型。"""
    d = defaults.default_settings()
    _fill_missing(s["template_map"], d["template_map"])
    for t, cfg in d["size_types"].items():  # 只補缺的類型與欄位，不把使用者刪掉的跳碼／代碼補回來
        cur = s["size_types"].setdefault(t, copy.deepcopy(cfg))
        for k, v in cfg.items():
            cur.setdefault(k, copy.deepcopy(v))
    adult = s["size_types"].setdefault("adult", copy.deepcopy(d["size_types"]["adult"]))
    if "size_types" not in saved:
        if isinstance(saved.get("grade_rules"), dict):
            adult["grade_rules"] = saved["grade_rules"]
        if isinstance(saved.get("size_codes"), dict):
            adult["size_codes"] = saved["size_codes"]
    s.pop("grade_rules", None)
    s.pop("size_codes", None)


def save_settings(new):
    with _lock:
        cur = load_settings()
        cur.update(new)
        disk = dict(cur)
        for k in PATH_KEYS:
            disk[k] = to_rel(disk[k])
        _write(SETTINGS_FILE, disk)
    return cur


# ---------- 設定檔匯出／匯入（換電腦用；更新版本不用，data\ 本來就保留） ----------
EXPORT_FORMAT = "NET製單助手設定"
NOT_EXPORTED = ("template_path",)  # 這台電腦的路徑，換電腦沒意義（範本另外整份帶）
CUSTOM_AI = ("verify_ai", "gloss_ai", "learn_ai")  # 另設的 AI（複檢、字元辨識最終檢查、評語自主學習）：各有一支自己的金鑰
# 匯出／匯入可勾選的區塊（唯一來源；畫面勾選清單、server、測試都用這裡）：鍵 → (畫面名稱, 屬於它的設定鍵)
# 使用者 2026-12-11：「我希望可以勾選匯出區塊，然後匯入的時候，可以選擇要覆蓋的區塊，因為現在我是開發端，金鑰跟順序先填好，
#   但是使用者才有真正的使用量數據以及真正的字串修改的值，如果我為了給新的KEY就會覆蓋她的資料」
# CUSTOM_AI 的 key 屬於「金鑰」，其餘欄位屬於「AI 服務與順序」。新增設定鍵要放進其中一區（tests 會擋）。
EXPORT_PARTS = {
    "keys": ("API 金鑰與金鑰名稱", ("api_keys", "key_names")),
    "ai": ("AI 服務、模型與使用順序、複檢、字元辨識、每日免費額度",
           ("provider", "models", "backup_models", "online_models", "ai_chain", "auto_extract", "verify_enabled",
            "verify_mode", "verify_ai", "gloss_enabled", "gloss_check", "gloss_mode", "gloss_ai",
            "free_limits", "free_token_limits", "learn_enabled", "learn_mode", "learn_ai")),
    "prompts": ("提示詞與評語範例", ("extract_prompt", "comment_prompt", "comment_example", "comment_examples")),
    "sizes": ("尺碼類型與跳碼表、範本對照、截圖範圍", ("size_types", "template_map", "crop_defaults")),
    "general": ("輸出與存圖、使用者名稱、常用工廠／業務、其他一般設定",
                ("render_dpi", "round_unit", "update_mode", "comment_blocks", "keep_days", "output_dir", "file_subfolder",
                 "image_mode", "image_dir", "image_kinds", "image_on_export", "sender", "factory_list", "sales_list",
                 "usage_keep_days", "notify_done")),
    "template": ("Excel 範本檔", ()),
    "acc": ("副料範本（含圖片）、副料圖片路徑", ("acc_templates", "acc_img_exts", "acc_img_dirs")),
    "glossary": ("校正檔：名詞庫與修改紀錄（合併，不刪這台原有的）", ()),
    "usage": ("API 用量紀錄（合併，不刪這台原有的）", ()),
}


def _pick_parts(parts, include_keys=True):
    """要匯出的區塊：parts＝None 表示全部；include_keys=False 再拿掉金鑰（相容舊的「含／不含 API Key」）。"""
    ps = list(EXPORT_PARTS) if parts is None else [p for p in EXPORT_PARTS if p in parts]
    return [p for p in ps if include_keys or p != "keys"]


def export_settings(include_keys=True, app_version="", parts=None):
    """勾選的區塊（設定＋範本檔 base64＋副料圖片＋推算上限紀錄）存成一個 JSON 檔帶到別台電腦。
    沒勾的區塊不放進檔案；沒勾「金鑰」時連複檢／字元辨識另設 AI 的金鑰也清空。"""
    import base64
    import datetime
    parts = _pick_parts(parts, include_keys)
    s = load_settings()
    keep = {k for p in parts for k in EXPORT_PARTS[p][1]}
    out = {k: copy.deepcopy(v) for k, v in s.items() if k in keep}
    if out.get("output_dir") and to_rel(out["output_dir"]) == "output":
        out["output_dir"] = "output"  # 預設的輸出資料夾存相對路徑，換電腦也對
    for k in CUSTOM_AI:
        if "keys" not in parts and k in out:
            out[k] = dict(out[k], key="")
        elif "keys" in parts and k not in out:  # 只勾金鑰沒勾 AI：只帶金鑰本身
            out[k] = {"key": (s.get(k) or {}).get("key", "")}
    tpl = None
    if "template" in parts and s.get("template_path") and Path(s["template_path"]).is_file():
        p = Path(s["template_path"])
        tpl = {"name": p.name, "data": base64.b64encode(p.read_bytes()).decode("ascii")}
    if tpl is None:  # 這台沒有範本檔：不列這一區，匯入端才不會出現勾了也沒東西的選項
        parts = [p for p in parts if p != "template"]
    lib = {}  # 副料範本的圖片（data/acc_lib）一起帶走
    for t in out.get("acc_templates") or []:
        for items in (t.get("images") or {}).values():
            for it in items or []:
                p = DATA / "acc_lib" / Path(str(it.get("image") or "")).name
                if p.is_file():
                    lib[p.name] = base64.b64encode(p.read_bytes()).decode("ascii")
    return {"format": EXPORT_FORMAT, "format_version": 2, "app_version": app_version,
            "exported_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "has_keys": "keys" in parts,
            "parts": parts, "settings": out, "template": tpl,
            "limit_hits": load_usage().get("limit_hits", []) if "usage" in parts else [], "acc_lib": lib}


def file_parts(obj):
    """檔案裡有哪些區塊。新檔看 parts 欄；舊檔（format_version 1，沒有 parts）依內容判斷。"""
    s = obj.get("settings") or {}
    if isinstance(obj.get("parts"), list):
        return [p for p in EXPORT_PARTS if p in obj["parts"]]
    has = {p for p, (_, ks) in EXPORT_PARTS.items() if ks and p != "keys" and any(k in s for k in ks)}
    if any(key_list(v) for v in (s.get("api_keys") or {}).values()):  # 舊檔不含金鑰時 api_keys 是空字串
        has.add("keys")
    if isinstance(obj.get("template"), dict) and obj["template"].get("data"):
        has.add("template")
    if isinstance(obj.get("glossary"), dict):
        has.add("glossary")
    if obj.get("ai_usage") or obj.get("limit_hits"):
        has.add("usage")
    return [p for p in EXPORT_PARTS if p in has]


def import_settings(obj, parts=None):
    """匯入 export_settings 的檔案，只動勾選的區塊（parts＝None 表示檔案裡有的全部），沒勾的區塊這台完全不變。
    勾了金鑰但檔案沒帶金鑰就保留這台的；範本存進 data\\templates；輸出資料夾在這台不存在就保留這台的；
    推算上限紀錄合併。回傳摘要給畫面顯示，r["parts"]＝實際匯入的區塊（校正檔與用量由 glossary.import_settings 接著處理）。"""
    import base64
    if not isinstance(obj, dict) or obj.get("format") != EXPORT_FORMAT or not isinstance(obj.get("settings"), dict):
        raise ValueError("這不是 NET 製單助手匯出的設定檔")
    avail = file_parts(obj)
    chosen = avail if parts is None else [p for p in avail if p in parts]
    allowed = {k for p in chosen for k in EXPORT_PARTS[p][1]}
    new = {k: v for k, v in obj["settings"].items() if k in allowed}
    cur = load_settings()
    notes = []
    if "keys" not in avail:
        notes.append("檔案不含 API Key，保留這台原本的金鑰")
    if "keys" in chosen:
        if not any(key_list(v) for v in (new.get("api_keys") or {}).values()):  # 檔案不含金鑰：保留這台的
            new.pop("api_keys", None)
            notes.append("檔案不含 API Key，保留這台原本的金鑰")
        if isinstance(new.get("key_names"), dict):  # 金鑰名稱用指紋當鍵：合併，不弄丟這台取過的名字
            new["key_names"] = dict(cur.get("key_names") or {}, **new["key_names"])
    for k in CUSTOM_AI:  # 設定欄位跟著「AI」區塊、金鑰跟著「金鑰」區塊，各自決定
        va = obj["settings"].get(k) if isinstance(obj["settings"].get(k), dict) else {}
        base = dict(va) if "ai" in chosen and va else dict(cur.get(k) or {})
        fkey = str(va.get("key") or "").strip()
        base["key"] = fkey if "keys" in chosen and fkey else (cur.get(k) or {}).get("key", "")
        if "ai" in chosen or "keys" in chosen:
            new[k] = base
    od = str(new.get("output_dir") or "")
    if od and od != "output" and not Path(od).parent.exists():
        new.pop("output_dir")
        notes.append(f"輸出資料夾「{od}」在這台不存在，保留原本的設定")
    idir = str(new.get("image_dir") or "")
    if idir and not Path(to_abs(idir)).parent.exists():
        new.pop("image_dir")
        notes.append(f"圖片存檔資料夾「{idir}」在這台不存在，保留原本的設定")
    tpl = obj.get("template") if "template" in chosen else None
    if isinstance(tpl, dict) and tpl.get("name") and tpl.get("data"):
        data = base64.b64decode(tpl["data"])
        folder = DATA / "templates"
        folder.mkdir(parents=True, exist_ok=True)
        name = Path(str(tpl["name"])).name  # 只取檔名，不讓檔案寫到別的資料夾
        dst = folder / name
        if dst.exists() and dst.read_bytes() != data:  # 同名但內容不同：另存，不蓋掉這台的
            dst = folder / f"{dst.stem}（匯入）{dst.suffix}"
        dst.write_bytes(data)
        new["template_path"] = str(dst)
        notes.append(f"範本：{dst.name}")
    lib = obj.get("acc_lib") if "acc" in chosen else None
    if isinstance(lib, dict) and lib:
        folder = DATA / "acc_lib"
        folder.mkdir(parents=True, exist_ok=True)
        for name, b64 in lib.items():
            (folder / Path(str(name)).name).write_bytes(base64.b64decode(b64))
    if new.get("acc_templates"):
        notes.append(f"副料範本 {len(new['acc_templates'])} 個")
    hits = obj.get("limit_hits") if "usage" in chosen else None
    if isinstance(hits, list) and hits:
        with _lock:
            u = _read(USAGE_FILE, {})
            have = {(h.get("t"), h.get("prov"), h.get("model"), h.get("kind")) for h in u.get("limit_hits", [])}
            add = [h for h in hits if isinstance(h, dict) and (h.get("t"), h.get("prov"), h.get("model"), h.get("kind")) not in have]
            u["limit_hits"] = u.get("limit_hits", []) + add
            _write(USAGE_FILE, u)
        if add:
            notes.append(f"推算上限紀錄 {len(add)} 筆")
    s = save_settings(new)
    nkeys = sum(len(key_list(v)) for v in s.get("api_keys", {}).values())
    return {"settings": s, "notes": notes, "keys": nkeys, "parts": chosen,
            "from": obj.get("exported_at", ""), "app_version": obj.get("app_version", "")}


# ---------- 今日額度用完的模型 ----------
def load_quota():
    """只回傳還沒到恢復時間的紀錄；過了恢復時間自動失效（隔天重置）。"""
    import time
    now = time.time()
    raw = _read(QUOTA_FILE, {})
    return {p: {m: t for m, t in ms.items() if t > now} for p, ms in raw.items() if isinstance(ms, dict)}


def mark_quota(provider, exhausted):
    if not exhausted:
        return
    with _lock:
        q = load_quota()
        q.setdefault(provider, {}).update(exhausted)
        _write(QUOTA_FILE, q)


def clear_quota(provider=None):
    with _lock:
        q = load_quota()
        if provider:
            q.pop(provider, None)
        else:
            q = {}
        _write(QUOTA_FILE, q)


def key_list(v):
    """API Key 欄位統一成清單（舊設定是單一字串）。"""
    items = v if isinstance(v, list) else [v]
    return [str(k).strip() for k in items if str(k or "").strip()]


def mask(k):
    return ("已設定 …" + k[-4:]) if k else ""


def resolve_key_items(current, items):
    """設定頁送回的每一項各是哪一支金鑰（對不到＝""），順序與 items 相同；名稱、使用順序的「第幾支」靠它對回金鑰。"""
    cur = key_list(current)
    out = []
    for it in items or []:
        if isinstance(it, dict) and "keep" in it:
            try:
                k = cur[int(it["keep"])]
            except (ValueError, IndexError, TypeError):
                k = ""
        else:
            k = str((it or {}).get("new", "") if isinstance(it, dict) else it).strip()
            if k.startswith("已設定"):
                k = ""
        out.append(k)
    return out


def merge_keys(current, items):
    """設定頁送回的金鑰清單（依畫面上的順序）：{"keep": 原本第幾支} 保留原值、{"new": "金鑰"} 新填（可帶 name）；
    沒列到的就是刪掉。畫面只看得到遮罩，所以原值一律從 current 取。"""
    if isinstance(items, str):  # 舊版畫面：單一字串，空白或遮罩＝保留
        v = items.strip()
        return key_list(current) if not v or v.startswith("已設定") else [v]
    out = []
    for k in resolve_key_items(current, items):
        if k and k not in out:
            out.append(k)
    return out


# ---------- AI 用量 ----------
def add_usage(provider, fp, model, usage, rate, day, now=None, keep_days=0):
    """記一次成功的 AI 呼叫：當天次數＋1、token 累加；有回應標頭的剩餘額度就存最新一筆。
    keep_days＞0：每日用量只留最近 keep_days 個日期（設定 usage_keep_days）；0＝全部保留。"""
    import time
    k = f"{provider}|{fp}|{model}"
    with _lock:
        u = _read(USAGE_FILE, {})
        days = u.setdefault("days", {})
        d = days.setdefault(day, {}).setdefault(k, {"requests": 0, "input": 0, "output": 0, "total": 0})
        d["requests"] += 1
        for f in ("input", "output", "total"):
            d[f] += int((usage or {}).get(f) or 0)
        if rate:
            u.setdefault("rate", {})[k] = dict(rate, at=time.time() if now is None else now)
        for old in (sorted(days)[:-int(keep_days)] if keep_days and int(keep_days) > 0 else []):
            days.pop(old)
        _write(USAGE_FILE, u)


def add_call(entry, keep_days, now=None):
    """每次 AI 呼叫記一筆（算平均用）：{t, run, type, kind, prov, model, fp, input, output, total}。
    只留最近 keep_days 天（設定 usage_keep_days，跟工作紀錄保留天數無關：保留 90 天＝第 91 天刪掉第 1 天）；0＝全部保留。"""
    import time
    now = time.time() if now is None else now
    with _lock:
        u = _read(USAGE_FILE, {})
        calls = [c for c in u.get("calls", []) if not keep_days or keep_days <= 0 or c.get("t", 0) > now - keep_days * 86400]
        calls.append(dict(entry, t=now))
        u["calls"] = calls
        _write(USAGE_FILE, u)


LIMIT_HITS_KEEP = 50  # 每個「服務商|模型|種類」最多留幾筆撞到上限的紀錄


def add_limit_hit(entry, now=None):
    """記一次「撞到上限」（429 今日額度用完／每分鐘太頻繁）：{t, prov, model, fp, kind, requests, tokens}，
    requests／tokens＝撞到時這支金鑰這個模型已用了多少（每日＝今天累計；每分鐘＝最近 60 秒）。久了就能平均出大約上限。"""
    import time
    with _lock:
        u = _read(USAGE_FILE, {})
        hits = u.get("limit_hits", [])
        hits.append(dict(entry, t=time.time() if now is None else now))
        group = lambda h: (h.get("prov"), h.get("model"), h.get("kind"))
        g = group(hits[-1])
        same = [h for h in hits if group(h) == g]
        drop = {id(h) for h in same[:-LIMIT_HITS_KEEP]}
        u["limit_hits"] = [h for h in hits if id(h) not in drop]
        _write(USAGE_FILE, u)


def load_usage():
    return _read(USAGE_FILE, {})


def merge_usage(other):
    """匯入設定檔帶來的 API 紀錄：逐次紀錄（calls）依時間去重合併、每日用量（days）缺的日期補上。回傳新增筆數。"""
    if not isinstance(other, dict):
        return 0
    with _lock:
        u = _read(USAGE_FILE, {})
        have = {(c.get("t"), c.get("run"), c.get("kind")) for c in u.get("calls", [])}
        add = [c for c in other.get("calls") or [] if isinstance(c, dict) and (c.get("t"), c.get("run"), c.get("kind")) not in have]
        u["calls"] = sorted(u.get("calls", []) + add, key=lambda c: c.get("t", 0))
        days = u.setdefault("days", {})
        for d, v in (other.get("days") or {}).items():
            if d not in days and isinstance(v, dict):
                days[d] = v
        _write(USAGE_FILE, u)
    return len(add)


def public_settings(s):
    """給畫面看的設定：API Key 只回傳遮罩（末四碼），每家一個清單。"""
    out = dict(s)
    out["api_keys"] = {k: [mask(x) for x in key_list(v)] for k, v in s.get("api_keys", {}).items()}
    for k in CUSTOM_AI:
        va = dict(s.get(k) or {})
        va["key"] = mask(str(va.get("key") or "").strip())
        out[k] = va
    out["providers"] = defaults.PROVIDERS
    out["quota"] = load_quota()
    return out


def set_template(src):
    dst_dir = DATA / "templates"
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / Path(src).name
    if Path(src).resolve() != dst.resolve():
        shutil.copy2(src, dst)
    save_settings({"template_path": str(dst)})
    return str(dst)


# ---------- 工作 ----------
def job_dir(job_id):
    return JOBS / job_id


def new_job(filename):
    # 帶到毫秒：一次拖多個檔時同一秒建好幾份，清單（依 ID 排序）與「一起辨識」才會照拖入順序
    job_id = dt.datetime.now().strftime("%Y%m%d-%H%M%S%f")[:-3] + "-" + uuid.uuid4().hex[:4]
    job = {"id": job_id, "created": dt.datetime.now().isoformat(timespec="seconds"),
           "source": filename, "status": "新檔", "pages": [], "data": empty_data(),
           "review": {"deviations": {}, "update_notes": {}, "improve": [], "notice": [], "note": ""},
           "crops": {}, "crop_files": {}, "photos": [], "outputs": [], "log": []}
    save_job(job)
    return job


def empty_data():
    return {k: "" for k in ["style_no", "product_name", "factory", "sales", "maker", "doc_date", "delivery_date",
                            "confirm_date", "order_qty", "market", "category", "brand", "sample_no", "base_size",
                            "fabric", "size_type", "price_card", "main_label", "special_tag", "wash_label",
                            "price_card_colors", "main_label_colors", "special_tag_colors"]} | {"sizes": [], "colors": [], "measurements": [], "remarks": [], "doubts": []}


def load_job(job_id):
    job = _read(job_dir(job_id) / "job.json", None)
    if job:
        improve_into_reminders(job.setdefault("review", {}))
        reminder_images(job["review"])
    return job


def reminder_images(review):
    """改進事項一項可放多張圖（使用者 2026-12-08：「改進事項我希望同一格中可以放不只一張照片」）：
    每項的圖放在 images＝[{src, image, marks, width}]；舊資料的單張 src／image／marks／width 搬進 images。"""
    for b in review.get("reminders") or []:
        if not isinstance(b.get("images"), list):
            one = {k: b[k] for k in ("src", "image", "marks", "width") if k in b}
            b["images"] = [dict({"src": one.get("image", ""), "marks": [], "width": 300}, **one)] if b.get("image") else []
        for k in ("src", "image", "marks", "width"):
            b.pop(k, None)
    return review


def improve_into_reminders(review, ai_lines=None):
    """「改進事項（一行一條）」區塊已拿掉，只留「改進事項：圖＋紅字」（reminders）。使用者原話（2026-12-07）：
    「"改進事項（一行一條，放在產樣照片下方）"這區塊可以刪除，因為已經有下方"改進事項：圖＋紅字…"這樣就夠了」。
    舊資料的 improve 文字併成 reminders 第一項純文字（ai＝True）；ai_lines＝AI 評語新產生的改進事項，換掉上一次 AI 產生的那一項。"""
    lines = [str(x) for x in (review.get("improve") or []) if str(x).strip()]
    items = list(review.get("reminders") or [])
    if ai_lines is not None:
        items = [b for b in items if not b.get("ai")]
        lines += [str(x) for x in ai_lines if str(x).strip()]
    if lines:
        items = [{"text": "\n".join(lines), "ai": True}] + items
    review["reminders"], review["improve"] = items, []
    return review


def improve_texts(review):
    """改進事項的文字（給 AI 參考、彙總 CSV）：reminders 每一區的整區文字與各張圖的說明。"""
    out = []
    for b in (review or {}).get("reminders") or []:
        out += [t for t in [str(b.get("text") or "").strip()] + [str(m.get("text") or "").strip() for m in b.get("images") or []] if t]
    return out


def save_job(job):
    with _lock:
        _write(job_dir(job["id"]) / "job.json", job)


def list_jobs():
    out = []
    if JOBS.exists():
        for d in sorted(JOBS.iterdir(), reverse=True):
            j = _read(d / "job.json", None)
            if j:
                out.append({"id": j["id"], "created": j["created"], "source": j["source"], "status": j["status"],
                            "style_no": j["data"].get("style_no", ""), "product_name": j["data"].get("product_name", ""),
                            "doubts": len(j["data"].get("doubts", [])), "size_type": j["data"].get("size_type", "")})
    return out


def cleanup_jobs(keep_days, now=None):
    """刪除超過保留天數沒有動過的工作紀錄（data/jobs 底下整個資料夾）；輸出的 Excel 在 output，不刪。
    keep_days ≤ 0 不刪。以 job.json 最後修改時間判斷（改資料存檔、AI 辨識、輸出都會更新；只是點開來看不算）。回傳刪掉的工作 ID。"""
    import time
    try:
        days = float(keep_days)
    except (TypeError, ValueError):
        return []
    if days <= 0 or not JOBS.exists():
        return []
    limit = (time.time() if now is None else now) - days * 86400
    gone = []
    for d in JOBS.iterdir():
        f = d / "job.json"
        if d.is_dir() and f.exists() and f.stat().st_mtime < limit:
            shutil.rmtree(d, ignore_errors=True)
            gone.append(d.name)
    return gone


def delete_job(job_id):
    d = job_dir(job_id)
    if d.exists() and d.parent == JOBS:
        shutil.rmtree(d)


# ---------- CSV 彙總 ----------
CSV_FIELDS = ["輸出時間", "貨號", "品名", "工廠", "業務", "交期", "訂單量", "樣衣", "尺碼比", "顏色與件數",
              "四捨五入調整", "AI存疑", "改進事項", "注意事項", "審核備註", "Excel檔", "來源檔"]


def csv_row(job, settings, xlsx_path, notes):
    d, r = job["data"], job["review"]
    sizes = calc.active_sizes(d.get("sizes", []))
    bd = calc.breakdown(d.get("colors", []), d.get("sizes", []), settings.get("round_unit", 5))
    colors = []
    for c, row in zip(d.get("colors", []), bd["rows"]):
        colors.append(f"#{c.get('code','')}{c.get('name','')} " + "/".join(f"{s}{n}" for s, n in zip(bd["sizes"], row))
                      + f" 計{sum(row)}")
    return {
        "輸出時間": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "貨號": d.get("style_no", ""), "品名": d.get("product_name", ""), "工廠": d.get("factory", ""),
        "業務": d.get("sales", ""), "交期": d.get("delivery_date", ""), "訂單量": d.get("order_qty", ""),
        "樣衣": f"{d.get('brand','')} {d.get('sample_no','')}".strip(),
        "尺碼比": " : ".join(f"{s['name']}={s['ratio']}" for s in sizes),
        "顏色與件數": "；".join(colors), "四捨五入調整": "；".join(notes),
        "AI存疑": "；".join(f"{x.get('field','')}:{x.get('reason','')}" for x in d.get("doubts", [])),
        "改進事項": "\n".join(improve_texts(r)), "注意事項": "\n".join(r.get("notice", [])),
        "審核備註": r.get("note", ""), "Excel檔": str(xlsx_path), "來源檔": job.get("source", ""),
    }


def append_csv(path, row):
    path = Path(path)
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:  # utf-8-sig：Excel 直接開不會亂碼
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
