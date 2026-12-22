"""畫面背後的動作：收檔、AI 辨識、AI 評語、截圖、輸出。server.py 只負責轉接。"""
import copy
import threading
import datetime as dt

from pathlib import Path

from . import accimg, ai, calc, defaults, excel_fill, glossary, imgsave, ingest, store, verify
from .remark import comment_examples, remarks_into_note, split_issues  # noqa: F401（評語範例；測試用 service.*）
from .pages import merge_size_values, rotate_pages  # noqa: F401（測試與舊呼叫仍用 service.rotate_pages）
from .usage import (RUN_TYPES, estimate_runs, learned_limits, record_limit_hit, stats_days, usage_forecast, usage_keep_days,  # noqa: F401（server／測試用 service.* 呼叫）
                    usage_stats, usage_summary)


def _log(job, msg):
    job["log"].append(f"{dt.datetime.now():%H:%M:%S} {msg}")


# ---------- 進度（讀取畫面的小招牌） ----------
# {工作 ID: {"steps": [{"id", "label", "state": pending|running|completed|skipped}], "note": 說明}}；畫面每秒來問一次
PROGRESS = {}


def progress_steps(settings, kind="extract"):
    """依設定決定進度格：辨識讀取 →（有開複檢）第 2 次檢查 → 有落差才第 3 次檢查 → 完成。"""
    if kind == "extract":
        steps = [("read", "辨識讀取")]
        if settings.get("verify_enabled"):
            steps += [("check2", "第 2 次檢查"), ("check3", "第 3 次檢查"), ("check4", "第 4 次檢查")]
    elif kind == "verify":
        steps = [("check2", "第 2 次檢查"), ("check3", "第 3 次檢查"), ("check4", "第 4 次檢查")]
    else:
        steps = [("read", {"basic": "重讀基本資料", "qty": "重讀尺碼・顏色・件數", "size": "重讀尺寸",
                           "comment": "撰寫評語", "acc": "讀取副料單"}.get(kind, "AI 處理"))]
    return [{"id": i, "label": l, "state": "pending"} for i, l in steps + [("done", "完成")]]


_TL = threading.local()  # 這個請求（執行緒）正在跑哪份工作的進度，call_ai 用來標「哪個模型使用中」


def _progress_model(job_id):
    """回傳給 ai._call 的 on_try：把目前嘗試的模型寫到進行中的那一格（畫面招牌顯示「模型 使用中」）。"""
    def on_try(prov, model, ki, n, name=""):
        if _stopped():  # 已停止的舊一輪不可改到新一輪的進度
            return
        for st in (PROGRESS.get(job_id) or {}).get("steps", []):
            if st["state"] == "running":
                st["model"] = model + (f" 金鑰{ki + 1}" + (f"（{name}）" if name else "") if n > 1 or name else "")
    return on_try if job_id else None


def set_progress(job_id, step=None, state="running", note=None, steps=None):
    """把 step 設成 state；設成 running 時，前面還沒完成的格子一律標成完成。"""
    p = PROGRESS.setdefault(job_id, {"steps": [], "note": ""})
    if steps is not None:  # 新的一輪：記開始時間，畫面才分得出是不是上一輪留下的進度
        import time
        p["steps"], p["started"] = steps, time.time()
        _TL.job = job_id
    seen = False
    for st in p["steps"]:
        if st["id"] == step:
            st["state"], seen = state, True
        elif not seen and state == "running" and st["state"] in ("pending", "running"):
            st["state"] = "completed"
    if note is not None:
        p["note"] = note


def call_ai(fn, settings, *args, **kw):
    """所有 AI 呼叫的唯一入口：帶入今天已用完額度的模型（跳過，可跨服務商、多支金鑰），
    呼叫後把新用完的記下來；成功就記用量（次數、token、回應標頭的剩餘額度）到 data/ai_usage.json。"""
    settings = dict(settings, _quota=store.load_quota())
    info = {"on_try": _progress_model(getattr(_TL, "job", None)), "stopped": _stopped}
    try:
        out = fn(settings, *args, info=info, **kw)
    finally:
        info.pop("on_try", None)
        info.pop("stopped", None)
        for prov, ex in (info.get("exhausted") or {}).items():
            store.mark_quota(prov, ex)
        for hit in info.get("limit_hits") or []:
            record_limit_hit(hit)
    if info.get("model"):
        store.add_usage(info["provider"], info.get("key_fp", ""), info["model"], info.get("usage"), info.get("rate"),
                        ai.quota_day(info["provider"]), keep_days=usage_keep_days(store.load_settings()))
    if _stopped():  # 等 AI 回應時按了停止：用量照記（已經花了），結果丟掉、不寫回工作
        raise ai.Cancelled("已停止")
    return out, info


def ai_note(info):
    """紀錄用的一句話：用了哪個服務商、哪個順位的模型、幾支金鑰的第幾支、多少 token、跳過了哪些。"""
    s = f"{info.get('provider', '')} 第{info.get('rank', 1)}個 {info.get('model')}".strip()
    if info.get("key_index") is not None:  # 每次都寫用哪支（使用者 2026-12-07：「需要紀錄現在用哪個KEY」）
        s += f" 金鑰{info['key_index'] + 1}" + (f"（{info['key_name']}）" if info.get("key_name") else "")
    u = info.get("usage") or {}
    if u.get("total"):
        s += f"，{u['total']:,} tokens（輸入 {u.get('input', 0):,}／輸出 {u.get('output', 0):,}）"
    if info.get("sec") is not None:  # 這次 AI 回應花幾秒（不含前面跳過、失敗的；使用者 2026-12-15 問「為何修改後讀這麼久」）
        s += f"，AI 回應 {info['sec']:.0f} 秒"
    if info.get("retries"):
        s += f"，重試 {info['retries']} 次"
    if info.get("skipped"):
        s += "；跳過 " + "、".join(info["skipped"])
    return s


def err_line(e, limit=300):
    """AI 錯誤訊息併成一行（多行時第 2 行起才是每一項的原因，不能只取第一行）。"""
    out = ""
    for x in (x.strip() for x in str(e).splitlines() if x.strip()):
        out += x if not out or out.endswith(("：", "；")) else "；" + x  # 「…都無法使用：」後面不再加「；」
    return out[:limit]


AI_KINDS = {"extract": "辨識", "reread": "轉正重讀", "verify": "複檢", "verify3": "複檢重讀", "comment": "評語",
            "basic": "重新辨識：基本資料", "qty": "重新辨識：尺碼・顏色・件數", "size": "重新辨識：尺寸", "acc": "讀取副料單", "rotate": "檢查頁面方向",
            "verify4": "複檢第 4 次", "terms": "字元最終檢查", "learn": "評語自主學習"}


# {工作 ID: 進行中那一輪的 (編號, 種類)}；按「停止」或同一份工作又開新的一輪，舊一輪就不再相符
ACTIVE = {}


def begin_run(job_id, run_type):
    """一次按鈕＝一次「讀取」：之後這個請求的 AI 呼叫都算在同一次（辨識＋轉正重讀＋複檢合計）。"""
    _TL.run = (f"{job_id}-{dt.datetime.now():%H%M%S%f}", run_type)
    _TL.job, _TL.t0 = job_id, dt.datetime.now()
    ACTIVE[job_id] = _TL.run


def run_took(job, what):
    """流程結束：紀錄從按下按鈕到完成（含複檢、重試、換金鑰）共幾秒（使用者 2026-12-07：「記錄流程共跑幾秒」）。"""
    if getattr(_TL, "t0", None) and getattr(_TL, "job", None) == job["id"]:
        _log(job, f"{what}：整個流程共 {(dt.datetime.now() - _TL.t0).total_seconds():.0f} 秒")


def _stopped():
    """這個請求（執行緒）的那一輪是否已被停止。不在任何一輪裡（例如測試直接呼叫）＝沒停止。"""
    run, job_id = getattr(_TL, "run", None), getattr(_TL, "job", None)
    return bool(run and job_id) and ACTIVE.get(job_id) != run


def cancel_run(job_id):
    """等待畫面的「停止」：作廢進行中的那一輪。正在等的 AI 呼叫無法中途切斷（最多等到逾時），
    但它回來後結果會丟掉，也不會再開始新的呼叫、不會存檔（免得蓋掉使用者之後手動改的）；畫面可以馬上重新辨識。
    階段性（使用者原話：「第一次辨識完畢我就不要繼續了」）：辨識那一輪已讀完第 1 次（存檔過）才停＝保留第 1 次結果，
    複檢標「尚未完成」，畫面照原本的方式提醒手動核對。回傳 kept＝是否保留了第 1 次結果。"""
    run = ACTIVE.pop(job_id, None)
    p = PROGRESS.get(job_id) or {}
    steps = p.get("steps", [])
    kept = bool(run) and run[1] == "extract" and any(s["id"] == "read" and s["state"] == "completed" for s in steps)
    if kept:
        job = store.load_job(job_id)
        if job is not None:
            job["verify"] = {"status": "pending", "at": f"{dt.datetime.now():%m-%d %H:%M}", "diffs": 0, "fixed": 0,
                             "unresolved": 0, "reason": "使用者在複檢途中按了停止"}
            _log(job, "使用者在複檢途中按了停止：保留第 1 次辨識結果，複檢尚未完成")
            store.save_job(job)
    if run and p:
        for s in steps:
            if s["state"] in ("running", "pending"):
                s["state"] = "skipped"
        p["note"] = "已停止：保留第 1 次辨識結果" if kept else "已停止"
    return {"ok": True, "stopped": bool(run), "kept": kept}


def record_ai(job, kind, info):
    """這份工作的 AI 使用紀錄（紀錄分頁顯示）：時間、用途、服務商、模型、金鑰、token；
    同時記進 data/ai_usage.json 的逐次紀錄，用來算「平均每次辨識用多少 tokens」。"""
    u = info.get("usage") or {}
    run, run_type = getattr(_TL, "run", None) or (f"{job['id']}-{kind}", "extract")
    store.add_call({"run": run, "job": job["id"], "type": run_type, "kind": kind, "prov": info.get("provider", ""), "model": info.get("model", ""),
                    "fp": info.get("key_fp", ""), "input": int(u.get("input") or 0), "output": int(u.get("output") or 0),
                    "total": int(u.get("total") or 0)}, usage_keep_days(store.load_settings()))
    job.setdefault("ai_calls", []).append({
        "time": f"{dt.datetime.now():%m-%d %H:%M:%S}", "kind": AI_KINDS.get(kind, kind),
        "provider": info.get("provider", ""), "model": info.get("model", ""), "rank": info.get("rank", 1),
        "key": (info.get("key_index") or 0) + 1 if (info.get("key_count") or 0) > 1 else "",
        "input": u.get("input", 0), "output": u.get("output", 0), "total": u.get("total", 0),
        "sec": round(info["sec"]) if info.get("sec") is not None else None})


def add_file(filename, content, size_type=""):
    """拖進來的檔案：xlsx 當範本，其餘建立新工作。"""
    safe = ingest._safe_name(filename)
    if safe.lower().endswith((".xlsx", ".xlsm")):
        tmp = store.DATA / "incoming" / safe
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(content)
        path = store.set_template(tmp)
        tmp.unlink(missing_ok=True)
        return {"template": path}
    store.cleanup_jobs(store.load_settings().get("keep_days", 7))
    job = store.new_job(safe)
    d = store.job_dir(job["id"])
    src = d / "source" / safe
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_bytes(content)
    settings = store.load_settings()
    res = ingest.ingest(src, d / "pages", settings.get("render_dpi", 200))
    job["pages"] = res["pages"]
    for w in res["warnings"]:
        _log(job, w)
    if res["xlsx"]:
        store.set_template(res["xlsx"][0])
        _log(job, f"ZIP 內的 Excel 已設為範本：{Path(res['xlsx'][0]).name}")
    job["data"]["size_type"] = size_type if size_type in settings.get("size_types", {}) else ""
    if job["data"]["size_type"]:
        _log(job, f"尺碼類型：{calc.type_cfg(settings, size_type).get('label')}")
    job["status"] = "待辨識" if job["pages"] else "沒有頁面"
    job["crops"] = {k: {"page": 0, "rect": v} for k, v in settings["crop_defaults"].items()}
    make_crops(job)
    store.save_job(job)
    return {"job": job}


def run_extract(job_id):
    job = store.load_job(job_id)
    settings = store.load_settings()
    if not job["pages"]:
        raise ai.AIError("這份工作沒有可辨識的頁面")
    size_type = job["data"].get("size_type", "")
    begin_run(job_id, "extract")
    set_progress(job_id, "read", steps=progress_steps(settings), note=f"AI 正在讀 {len(job['pages'])} 頁")
    data, info = call_ai(ai.extract, settings, job["pages"], type_hint(settings, size_type))
    record_ai(job, "extract", info)
    turned = rotate_pages(job, data.get("page_rotations"))
    if not turned and verify.grading_suspect(normalize(copy.deepcopy(data), size_type, settings)):
        turned = _ask_rotations(job, settings)  # 跳法大多對不上基準碼、AI 又沒說哪頁是橫的（實測 71-85639）：另外只問方向
    if turned:  # 橫的／倒的頁面轉正後，只拿那幾頁再讀一次尺寸跳法（實測 71-75104 橫向跳法表要轉正才讀得對）
        _log(job, f"第 {'、'.join(str(i + 1) for i in turned)} 頁方向不正，已自動轉正並重讀尺寸跳法")
        make_crops(job)
        try:
            again, info2 = call_ai(ai.extract, settings, [job["pages"][i] for i in turned],
                                   reread_hint(settings, size_type, data))
            merge_size_values(data, again)
            info["reread"] = info2.get("model", "")
            record_ai(job, "reread", info2)
        except ai.AIError as e:
            _log(job, f"轉正頁重讀失敗，尺寸跳法用第一次的結果：{e}")
    data = normalize(data, size_type, settings)
    fixes = gloss_fix(data, settings)
    data["doubts"] = refresh_grading_doubts(data)
    job["data"] = data
    job["status"] = "待檢查"
    _log(job, f"AI 辨識完成（{ai_note(info)}），存疑 {len(data.get('doubts', []))} 項")
    job["last_ai"] = info
    job.pop("verify", None)
    store.save_job(job)
    if settings.get("verify_enabled"):
        run_verify(job, settings)
    gloss_finish(job, settings, fixes)
    auto_size_type(job, settings)
    remarks_into_note(job["review"], job["data"])
    run_took(job, "AI 辨識" + ("＋複檢" if settings.get("verify_enabled") else ""))
    store.save_job(job)
    set_progress(job_id, "done", "completed", note="完成")
    return job


def reextract_section(job_id, section):
    """分頁上的「只重新辨識這一頁」：送全部頁面，但只要這個分頁的欄位，只覆蓋這個分頁的資料與存疑。"""
    if section not in defaults.SECTIONS:
        raise ValueError("沒有這個分頁")
    job = store.load_job(job_id)
    settings = store.load_settings()
    if not job["pages"]:
        raise ai.AIError("這份工作沒有可辨識的頁面")
    size_type = job["data"].get("size_type", "")
    begin_run(job_id, "section")
    set_progress(job_id, "read", steps=progress_steps(settings, section), note=f"只重讀「{defaults.SECTION_NAMES[section]}」")
    out, info = call_ai(ai.extract, settings, job["pages"], type_hint(settings, size_type), section=section)
    set_progress(job_id, "done", "completed", note="完成")
    record_ai(job, section, info)
    job["data"] = _apply_section(job["data"], out, section, size_type, settings)
    gloss_finish(job, settings)
    if section == "basic":
        auto_size_type(job, settings)
        remarks_into_note(job["review"], job["data"])
    name = defaults.SECTION_NAMES[section]
    _log(job, f"重新辨識「{name}」完成（{ai_note(info)}）")
    run_took(job, f"重新辨識「{name}」")
    job["last_ai"] = info
    store.save_job(job)
    return job


def auto_size_type(job, settings):
    """品名／款型含長褲、短褲等關鍵字（calc.match_size_type）→ 尺碼類型自動改成那種（跳碼表跟著換）。
    只在「未選／大人」時換、每份工作只自動換一次（使用者手動改回去後重新辨識不會再被換掉）。回傳提示文字或 None。"""
    d = job["data"]
    if job.get("auto_type_done") or d.get("size_type") not in ("", calc.DEFAULT_TYPE):
        return None
    k = calc.match_size_type(settings, d.get("product_name"))
    if not k or k == d.get("size_type"):
        return None
    d["size_type"], job["auto_type_done"] = k, True
    msg = (f"品名「{d.get('product_name')}」→ 尺碼類型自動改用「{calc.type_cfg(settings, k).get('label', k)}」（跳碼表跟著換）；"
           f"不對的話到「基本資料」的尺碼類型改回來")
    _log(job, msg)
    return msg


def _apply_section(data, out, section, size_type, settings, extra_doubts=None):
    """把某個分頁的新結果寫回：只換這個分頁的欄位，舊存疑中屬於這個分頁的換成新的。"""
    new = dict(data)
    for k in defaults.SECTIONS[section][1]:
        if k in (out or {}):
            new[k] = out[k]
    keep = [d for d in data.get("doubts", []) if verify.doubt_section(d.get("field"), data) != section]
    new["doubts"] = keep + list((out or {}).get("doubts") or []) + list(extra_doubts or [])
    return normalize(new, size_type, settings)


def verify_settings(settings):
    return custom_settings(settings, "verify_ai", "verify_mode")


def custom_settings(settings, block, mode_key):
    """另設的 AI（複檢 verify_ai、字元辨識最終檢查 gloss_ai）：另外設定就只用那一組（金鑰空白＝用主要設定裡這家的金鑰；
    模型空白＝使用順序裡這家的第一個模型）；缺金鑰或模型、或沒選另外設定就回 None（＝沿用主要設定）。"""
    v = settings.get(block) or {}
    prov, key, model = v.get("provider", ""), str(v.get("key") or "").strip(), str(v.get("model") or "").strip()
    if settings.get(mode_key) != "custom" or prov not in defaults.PROVIDERS:
        return None
    keys = [key] if key else ai.keys_of(settings, prov)
    model = model or (ai.provider_models(settings, prov) or [""])[0]
    if not (keys and model):
        return None
    return dict(settings, api_keys={prov: keys}, models={prov: ai.normalize_model(prov, model)},
                backup_models={prov: ""}, ai_chain=[f"{prov}:{ai.normalize_model(prov, model)}"])


def run_verify(job, settings):
    """複檢：第 2 次全讀（另設的複檢 AI；失效就改用主要 AI）→ 逐項比對 → 不一致的分頁讀第 3 次 → 逐項多數決；
    三次都不同的列進黃色存疑。跑不完（額度用完等）就標「尚未檢查完畢」，畫面提醒要手動核對。結果放 job["verify"]。"""
    size_type = job["data"].get("size_type", "")
    hint = type_hint(settings, size_type)
    v = {"status": "pending", "at": f"{dt.datetime.now():%m-%d %H:%M}", "diffs": 0, "fixed": 0, "unresolved": 0}
    job["verify"] = v
    set_progress(job["id"], "check2", note="再讀一次，跟第一次比對")
    second = None
    custom = verify_settings(settings)
    for st, label in ((custom, "另設的複檢 AI"), (settings, "主要 AI")) if custom else ((settings, "主要 AI"),):
        try:
            second, info = call_ai(ai.extract, st, job["pages"], hint)
            record_ai(job, "verify", info)
            v["model2"] = ai_note(info)
            break
        except ai.AIError as e:
            v["reason"] = f"{label}無法使用：{err_line(e)}"
            _log(job, f"複檢：{v['reason']}" + ("，改用主要 AI" if st is custom else ""))
    if second is None:
        set_progress(job["id"], "check2", "failed", note="複檢沒有完成（" + v.get("reason", "") + "）")
        set_progress(job["id"], "check3", "skipped")  # 沒做第 3 次，不能顯示成完成
        set_progress(job["id"], "check4", "skipped")
        _log(job, "複檢沒有完成：尚未檢查完畢，需要手動檢查文件")
        return job
    second = normalize(second, size_type, settings)
    gloss_fix(second, settings)
    diffs = verify.diff(job["data"], second)
    v["diffs"] = sum(len(x) for x in diffs.values())
    v["sections"] = {defaults.SECTION_NAMES[k]: len(x) for k, x in diffs.items()}
    if not diffs:
        set_progress(job["id"], "check3", "skipped", note="兩次結果相同，不用第 3 次檢查")
        set_progress(job["id"], "check4", "skipped")
        v.update(status="done", reason="")
        _log(job, f"複檢完成：兩次結果相同（{v['model2']}）")
        return job
    _log(job, "複檢：兩次結果不同 " + "、".join(f"{k} {n} 項" for k, n in v["sections"].items()) + "，重讀這幾頁")
    set_progress(job["id"], "check3", note="有落差：" + "、".join(f"{k} {n} 項" for k, n in v["sections"].items()) + "，重讀這幾頁")
    pending, secs, votes, again = [], list(diffs), {}, []
    try:  # 不一致的分頁合成一次重讀：頁面圖片只送一次（實測每次呼叫的輸入約 7,900 tokens 幾乎都是圖片）
        raw, info = call_ai(ai.extract, settings, job["pages"], hint, section=secs)
        record_ai(job, "verify3", info)
        third = _reread(job["data"], raw, secs, size_type, settings)
        votes = {sec: verify.vote(job["data"], second, third, sec) for sec in secs}
        again = [sec for sec in secs if votes[sec][1]]
    except ai.AIError as e:
        pending = [defaults.SECTION_NAMES[s] for s in secs]
        v["reason"] = f"重讀「{'、'.join(pending)}」失敗：{err_line(e)}"
        job["data"]["doubts"] = list(job["data"].get("doubts", [])) + [
            {"field": f"{defaults.SECTION_NAMES[sec]} {k}", "reason": "複檢兩次讀到不同，第三次重讀沒有完成，請對照原稿"}
            for sec in secs for k in diffs[sec]]
    red = set()
    if again:  # 三次都不同：這些分頁再合成一次讀第 4 次，跟前三次任一次相同就採用；還是都不同＝紅色
        set_progress(job["id"], "check4", note="、".join(f"「{defaults.SECTION_NAMES[s]}」{len(votes[s][1])} 項" for s in again)
                     + "三次都不同，讀第 4 次")
        try:
            raw, info = call_ai(ai.extract, settings, job["pages"], hint, section=again)
            record_ai(job, "verify4", info)
            fourth = _reread(job["data"], raw, again, size_type, settings)
            for sec in again:
                votes[sec] = verify.vote(job["data"], second, third, sec, fourth)
            red = set(again)
        except ai.AIError as e:
            _log(job, f"複檢第 4 次讀取失敗，三次都不同的維持黃色：{err_line(e)}")
    for sec, (merged, unresolved) in votes.items():
        level = "red" if sec in red else ""
        before = len(verify.diff(job["data"], dict(job["data"], **merged)).get(sec, []))
        job["data"] = normalize(dict(job["data"], **merged, doubts=list(job["data"].get("doubts", []))
                                     + verify.unresolved_doubts(sec, unresolved, level)), size_type, settings)
        v["fixed"] += before
        v["unresolved" if not level else "red"] = v.get("unresolved" if not level else "red", 0) + len(unresolved)
    v["status"] = "pending" if pending else "done"
    if not pending:
        v["reason"] = ""
    job["data"]["doubts"] = refresh_grading_doubts(job["data"])
    for st in (PROGRESS.get(job["id"]) or {}).get("steps", []):
        if st["id"] == "check4":  # 讀過第 4 次＝完成；沒有三次都不同的項目＝不用第 4 次
            set_progress(job["id"], "check4", {"running": "completed", "pending": "skipped"}.get(st["state"], st["state"]))
    _log(job, f"複檢{'沒有全部完成' if pending else '完成'}：不一致 {v['diffs']} 項，依多數改了 {v['fixed']} 項，"
              f"三次都不同 {v['unresolved']} 項（黃色）、四次都不同 {v.get('red', 0)} 項（紅色）"
              + (f"；未完成：{'、'.join(pending)}" if pending else ""))
    return job


def _reread(data, raw, secs, size_type, settings):
    """第 3／4 次只讀了 secs 這幾個分頁：其他欄位沿用 data，整理後套用名詞庫。"""
    out = normalize(dict(data, **{k: raw.get(k, data.get(k)) for s in secs for k in defaults.SECTIONS[s][1]}), size_type, settings)
    gloss_fix(out, settings)
    return out


def verify_job(job_id):
    """畫面上的「重新複檢」：拿目前資料當第一次，再跑一次複檢。"""
    job = store.load_job(job_id)
    if not job["pages"]:
        raise ai.AIError("這份工作沒有可辨識的頁面")
    settings = store.load_settings()
    begin_run(job_id, "verify")
    set_progress(job_id, "check2", steps=progress_steps(settings, "verify"))
    run_verify(job, settings)
    gloss_finish(job, settings)
    remarks_into_note(job["review"], job["data"])
    run_took(job, "重新複檢")
    store.save_job(job)
    set_progress(job_id, "done", "completed", note="完成")
    return job


def normalize(data, size_type=None, settings=None):
    """整理 AI 回傳的資料：尺碼寫法統一（90cm→90）、X 比例當作不生產、依尺碼類型排序與補基準碼。"""
    base = store.empty_data()
    base.update({k: v for k, v in (data or {}).items() if k in base})
    if size_type:
        base["size_type"] = size_type
    cfg = calc.type_cfg(settings, base["size_type"]) if settings else {}
    for s in base["sizes"]:
        s["name"] = calc.size_name(s.get("name"))
        if calc.is_struck_ratio(s.get("ratio")):
            s["struck"] = True
        v = calc.ratio_value(s.get("ratio"))
        s["ratio"] = ("%g" % v) if v else str(s.get("ratio", ""))
    order = cfg.get("sizes") or []
    if order:
        base["sizes"].sort(key=lambda s: order.index(s["name"]) if s["name"] in order else len(order))
    for c in base["colors"]:
        c["code"] = str(c.get("code", "")).lstrip("#").strip()
    base["base_size"] = calc.size_name(base["base_size"]) or cfg.get("base") or "M"
    return calc.apply_name_lists(base, settings) if settings else base


def refresh_grading_doubts(data):
    """尺寸跳法驗算（verify.grading_doubts）的黃色存疑換成這次資料的結果（不重複、不殘留舊的）。"""
    return [d for d in data.get("doubts") or [] if d.get("kind") != "grading"] + verify.grading_doubts(data)


# ---------- 字元辨識（名詞庫，glossary.py） ----------
def gloss_hint(settings):
    return glossary.hint() if settings.get("gloss_enabled", True) else ""


def gloss_fix(data, settings):
    """每一次讀取的結果都先用名詞庫校正（就地修改）；複檢比對前也套用，寫法不同不會被當成不一致。回傳校正清單。"""
    return glossary.fix_data(data) if settings.get("gloss_enabled", True) else []


def _job_label(job):
    return str(job["data"].get("style_no") or job.get("source") or job["id"])


def gloss_finish(job, settings, fixes=(), fields=None):
    """AI 讀完後：名詞庫校正 → 只差一個字的交給最終檢查 AI（有開才用；沒開或失敗＝黃色存疑）→ 記錄讀到的值、新名詞待確認
    → 記下「AI 讀完的值」給之後比對使用者手改。fields＝只處理這幾個欄位（讀取副料單只動副料四項）。"""
    data = job["data"]
    keep = lambda f: fields is None or f in fields  # noqa: E731
    if settings.get("gloss_enabled", True):
        g = glossary.load()
        fixes = [c for c in list(fixes) + glossary.fix_data(data, g) if keep(c["field"])]
        cands = [c for c in glossary.candidates(data, g) if keep(c["field"])]
        checked = []
        if cands and settings.get("gloss_check"):
            items = [{"id": c["id"], "欄位": glossary.label(c["field"]), "整格內容": c["value"], "讀到": c["read"],
                      "候選名詞": c["term"]} for c in cands]
            try:
                out, info = call_ai(ai.term_check, custom_settings(settings, "gloss_ai", "gloss_mode") or settings, items)
                record_ai(job, "terms", info)
                ids = {str(x) for x in out.get("fixes") or []}
                checked = glossary.apply_candidates(data, cands, ids)
                cands = [c for c in cands if c["id"] not in ids]
                _log(job, f"字元最終檢查（{ai_note(info)}）：{len(items)} 處相近字，改了 {len(checked)} 處")
            except ai.AIError as e:
                _log(job, f"字元最終檢查失敗，相近字改列存疑：{err_line(e)}")
        doubts = data.setdefault("doubts", [])
        for c in cands:
            d = {"field": glossary.label(c["field"]), "reason": f"讀到「{c['read']}」，可能是名詞庫的「{c['term']}」，請確認（{c['value']}）"}
            if d not in doubts:
                doubts.append(d)
        label = _job_label(job)
        glossary.log_changes(g, label, fixes, "名詞庫對照")
        glossary.log_changes(g, label, checked, "AI 最終檢查")
        sub = {k: v for k, v in data.items()} if fields is None else {k: data.get(k, "") for k in fields}
        new = glossary.record_seen(g, sub, label)
        glossary.save(g)
        if fixes:
            _log(job, "字元辨識：依名詞庫校正 " + "、".join(f"「{c['before']}」→「{c['after']}」" for c in fixes[:8])
                 + ("…" if len(fixes) > 8 else ""))
        if new:
            _log(job, f"字元辨識：{new} 個新名詞待確認（設定 → 字元辨識）")
    base = glossary.snapshot(data)
    if fields is not None:
        base = {p: v for p, v in (job.get("gloss_base") or {}).items() if p.partition("#")[0] not in fields} | \
               {p: v for p, v in base.items() if p.partition("#")[0] in fields}
    job["gloss_base"] = base
    found = accimg.attach(job, settings)  # 副料欄位讀到值後，到「副料資料圖片路徑」找同名圖片（沒設定資料夾＝不動）
    if found:
        _log(job, "副料圖片：" + "；".join(found))


def _ask_rotations(job, settings):
    try:
        out, info = call_ai(ai.page_rotations, settings, job["pages"])
        record_ai(job, "rotate", info)
    except ai.AIError as e:
        _log(job, f"檢查頁面方向失敗：{err_line(e)}")
        return []
    return rotate_pages(job, out.get("page_rotations"))


def reread_hint(settings, size_type, data):
    parts = "、".join(dict.fromkeys(m.get("part", "") for m in data.get("measurements", []) if m.get("part")))
    return (type_hint(settings, size_type) + "這幾頁已轉正，重點是把「尺寸跳法」表各尺碼的值讀進 size_values。"
            + (f"部位名稱請沿用：{parts}。" if parts else ""))


def type_hint(settings, size_type):
    """告訴 AI 這份是哪種尺碼類型、常用工廠與業務、名詞庫的專有名詞，手寫字比較不會看錯。"""
    names = calc.names_hint(settings) + gloss_hint(settings)
    if not size_type:
        return names
    cfg = calc.type_cfg(settings, size_type)
    return (f"這份是「{cfg.get('label', size_type)}」款，尺碼通常是 {'、'.join(cfg.get('sizes', []))}，"
            f"基準碼通常是 {cfg.get('base', '')}。sizes 的 name 只寫數字或字母（例：90，不要寫 90cm）；"
            f"標 X 或劃掉的尺碼 struck=true；比例寫「-」的照寫 ratio=\"-\"。" + names)


def run_comments(job_id):
    job = store.load_job(job_id)
    settings = store.load_settings()
    begin_run(job_id, "comment")
    set_progress(job_id, "read", steps=progress_steps(settings, "comment"), note="AI 正在撰寫評語")  # 招牌顯示哪個模型使用中
    d, r = job["data"], job["review"]
    parts = []
    for m in d.get("measurements", []):
        if not calc.has_value(m):
            continue
        parts.append({"部位": m["part"], "規定尺寸": calc.spec_value(m), "更新尺寸": m.get("updated", ""),
                      "產樣誤差": r.get("deviations", {}).get(m["part"], ""),
                      "更新尺寸欄註記": r.get("update_notes", {}).get(m["part"], "")})
    ctx = {"貨號": d.get("style_no"), "品名": d.get("product_name"), "主副料": d.get("fabric"),
           "通知單備註": d.get("remarks", []), "尺寸與產樣誤差": parts,
           "容許誤差": "超過 ±1/2\" 要修回",
           "跟單人員檢查筆記": r.get("note", ""),
           "產樣問題（使用者填）": split_issues(r.get("issues", "")),
           "目前已寫的評語": {"improve": store.improve_texts(r), "notice": r.get("notice", [])},
           "範本既有評語（語氣參考，內容是上一款的，不要照抄）":
               excel_fill.existing_comments(settings.get("template_path"), settings) if settings.get("template_path") else []}
    ctx.update(comment_examples(settings, d))
    out, info = call_ai(ai.comment, settings, ctx)
    # 等 AI 時畫面可以「移到背景」繼續改別的分頁（使用者 2026-12-15）：重讀最新的工作，只寫評語那幾格，不蓋掉期間存的其他欄位
    job = store.load_job(job_id) or job
    r = job["review"]
    record_ai(job, "comment", info)
    if out.get("issues"):  # AI 先整理的問題清單寫回「我的檢查筆記」（畫面有「清除」鈕，免得下次又被當成輸入）
        r["note"] = "\n".join(x.strip() for x in out["issues"] if str(x).strip())
    r["notice"] = out.get("notice", [])
    store.improve_into_reminders(r, out.get("improve", []))  # 改進事項放進「圖＋紅字」第一項（換掉上次 AI 產生的）
    _log(job, f"AI 評語已產生（{ai_note(info)}）")
    run_took(job, "AI 評語")
    job["last_ai"] = info
    store.save_job(job)
    return job


def make_crops(job):
    d = store.job_dir(job["id"]) / "crops"
    d.mkdir(parents=True, exist_ok=True)
    files = {}
    for key, c in (job.get("crops") or {}).items():
        if c is None:
            continue
        pi = int(c.get("page", 0))
        if 0 <= pi < len(job["pages"]):
            files[key] = str(ingest.crop(job["pages"][pi], c["rect"], d / f"{key}.png"))
    job["crop_files"] = files


def update_job(job_id, patch):
    job = store.load_job(job_id)
    for k in ("data", "review", "crops", "photos"):
        if k in patch:
            job[k] = patch[k]
    if "crops" in patch:
        make_crops(job)
    if "status" in patch:
        job["status"] = patch["status"]
    if "data" in patch and job.get("gloss_base"):  # 辨識後使用者手改的字記下來（設定 → 字元辨識 分類）
        g = glossary.load()
        if glossary.track_edits(g, job_id, _job_label(job), job["gloss_base"], job["data"]):
            glossary.save(g)
    store.save_job(job)
    return job


def add_photo(job_id, filename, content):
    job = store.load_job(job_id)
    d = store.job_dir(job_id) / "photos"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{len(job['photos']) + 1:02d}_{ingest._safe_name(filename)}"
    n = 2
    while p.exists():  # 移除過照片後張數會變少，同名會蓋掉現有的照片（編輯後的照片也走這裡）
        p = d / f"{len(job['photos']) + 1:02d}_{n}_{ingest._safe_name(filename)}"
        n += 1
    p.write_bytes(content)
    job["photos"].append(str(p))
    store.save_job(job)
    return job


def add_block_image(job_id, filename, content):
    """圖文說明用的圖片：存到工作資料夾 blocks\，回傳路徑（由畫面放進 review.blocks）。"""
    if store.load_job(job_id) is None:
        raise ValueError("找不到這份工作")
    d = store.job_dir(job_id) / "blocks"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{dt.datetime.now():%H%M%S%f}_{ingest._safe_name(filename)}"
    p.write_bytes(content)
    return {"path": str(p), "name": p.name}


def save_image(job_id, name, label=""):
    """單張：加強提醒的「存到圖片資料夾」（只讀工作資料夾 blocks 裡的圖）。"""
    job = store.load_job(job_id)
    if job is None:
        raise ValueError("找不到這份工作")
    src = store.job_dir(job_id) / "blocks" / Path(str(name or "")).name  # 只取檔名，不能讀工作資料夾以外的檔
    if not src.is_file():
        raise ValueError("找不到這張圖片，請重新放一次圖")
    paths, d = imgsave.copy_images(job, [(src, label)], store.load_settings())
    _log(job, f"圖片已存到 {paths[0]}")
    store.save_job(job)
    return {"path": str(paths[0]), "dir": str(d)}


def image_folder(job_id=""):
    """圖片資料夾（「自動」模式要知道單號；沒開工作就給檔案資料夾）。會先建好。"""
    job = store.load_job(job_id) if job_id else None
    d = imgsave.image_dir(store.load_settings(), imgsave.style_of(job) if job else "")
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_images(job_id, kinds=""):
    """整單：照設定「預設儲存圖片」（或指定 kinds）存這份工作的圖。"""
    job = store.load_job(job_id)
    if job is None:
        raise ValueError("找不到這份工作")
    s = store.load_settings()
    kinds = kinds if kinds in imgsave.KINDS else s.get("image_kinds", "remind")
    paths, d = imgsave.copy_images(job, imgsave.job_images(job, kinds), s)
    if paths:
        _log(job, f"已存 {len(paths)} 張圖片到 {d}")
        store.save_job(job)
    return {"paths": [str(p) for p in paths], "dir": str(d)}


def preview(job_id):
    job = store.load_job(job_id)
    s = store.load_settings()
    d = job["data"]
    return {"breakdown": calc.breakdown(d.get("colors", []), d.get("sizes", []), s.get("round_unit", 5)),
            "color_ratios": calc.color_ratios(d.get("colors", [])),
            "order_qty": int(calc.qty_value(d.get("order_qty"))),
            "size_rows": excel_fill.size_rows(d, s),
            "spec": {m["part"]: calc.spec_value(m) for m in d.get("measurements", [])},
            # 產樣表會寫入的部位（與 excel_fill.fill_sample 同一條規則：有規定尺寸或有更新值）
            "sample_parts": [m["part"] for m in d.get("measurements", []) if calc.has_value(m)]}


def export(job_id):
    job = store.load_job(job_id)
    s = store.load_settings()
    tpl = s.get("template_path")
    if not tpl or not Path(tpl).exists():
        raise ValueError("還沒有設定 Excel 範本：把範本 .xlsx 拖進視窗即可")
    style = job["data"].get("style_no") or job["id"]
    name = ingest._safe_name(f"{style}.xlsx")  # 檔名＝貨號（使用者指定）
    out_dir = imgsave.file_dir(s, str(style))  # 設定「每個單號一個資料夾」＝output\單號\
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / name
    if out.exists():  # 不覆蓋已輸出的檔（可能已寄出或手改過），加時間
        out = out_dir / ingest._safe_name(f"{style}_{dt.datetime.now():%m%d-%H%M%S}.xlsx")
    rep = excel_fill.fill(tpl, out, job, s)
    store.append_csv(Path(s["output_dir"]) / "彙總.csv", store.csv_row(job, s, out, rep.notes))  # 彙總一律在最外層
    if s.get("image_on_export"):  # 設定「輸出 Excel 時自動儲存圖片」；存圖失敗不影響 Excel
        try:
            paths, d = imgsave.copy_images(job, imgsave.job_images(job, s.get("image_kinds", "remind")), s)
            if paths:
                rep.notes.append(f"圖片 {len(paths)} 張已存到 {d}")
                _log(job, f"已存 {len(paths)} 張圖片到 {d}")
        except OSError as e:
            rep.warnings.append(f"圖片沒有存成功：{e}")
    job["outputs"].append(str(out))
    job["status"] = "已輸出"
    _log(job, f"已輸出 {out.name}")
    store.save_job(job)
    return {"path": str(out), "warnings": rep.warnings, "notes": rep.notes, "job": job}


# ---------- 反饋 ----------
FEEDBACK_KINDS = ("問題", "建議", "其他")


def save_feedback(text, kind="問題", job_id="", images=None, now=None):
    """使用者反饋存成 反饋\\<時間>.md（截圖存成同名 _1.png…），給管理程式的人看。不寫入 API Key。"""
    import base64
    text = str(text or "").strip()
    if not text and not images:
        raise ValueError("請先寫下反饋內容")
    now = now or dt.datetime.now()
    folder = store.FEEDBACK
    folder.mkdir(parents=True, exist_ok=True)
    stem = now.strftime("%Y%m%d-%H%M%S")
    kind = kind if kind in FEEDBACK_KINDS else "其他"
    s = store.load_settings()
    lines = [f"# 反饋：{kind}（{now:%Y-%m-%d %H:%M}）", "",
             "## 內容", "", text or "（只有截圖）", ""]
    pics = []
    for k, data_url in enumerate(images or [], 1):
        head, _, b64 = str(data_url).partition(",")
        ext = "jpg" if "jpeg" in head else "png"
        name = f"{stem}_{k}.{ext}"
        (folder / name).write_bytes(base64.b64decode(b64))
        pics.append(name)
    if pics:
        lines += ["## 截圖", ""] + [f"![截圖{k}]({n})" for k, n in enumerate(pics, 1)] + [""]
    order = [f"{p} {m}" for p, m in ai.chain_entries(s)]
    lines += ["## 環境", "",
              f"- AI 使用順序：{'、'.join(order) or '未設定'}",
              f"- Excel 範本：{Path(s['template_path']).name if s.get('template_path') else '未設定'}",
              f"- 輸出資料夾：{s.get('output_dir', '')}", ""]
    job = store.load_job(job_id) if job_id else None
    if job:
        d = job.get("data", {})
        lines += ["## 當時開著的工作", "",
                  f"- 工作編號：{job['id']}（data\\jobs\\{job['id']}）",
                  f"- 檔案：{job.get('source', '')}；狀態：{job.get('status', '')}",
                  f"- 貨號：{d.get('style_no', '')}；尺碼類型：{d.get('size_type', '')}；"
                  f"尺碼：{'、'.join(x.get('name', '') for x in d.get('sizes', []))}",
                  f"- 輸出：{'、'.join(Path(o).name if isinstance(o, str) else str(o) for o in job.get('outputs', [])[-3:]) or '尚未輸出'}",
                  "", "### 最近紀錄", ""] + [f"- {x}" for x in job.get("log", [])[-12:]] + [""]
    path = folder / f"{stem}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"path": str(path), "images": pics}
