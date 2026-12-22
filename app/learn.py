"""評語自主學習：輸出 Excel 後，從這一款定稿的「注意事項」整理出評語範例還沒有的狀況，自動加進設定 → 評語範例。

使用者原話（2026-12-15）：「評語自主學習區應該把遇到的狀況可以自動新增到設定檔(此功能預設關閉，因為會使用流量)
如果開啟的話可以填寫要使用哪個API或是模型，開啟後預設就是先使用原本在用的APIKEY」

什麼時候學：輸出 Excel 時（那時的注意事項是使用者改過、定稿的；在 AI 剛寫完時學只會學到 AI 自己的句子）。
在背景跑，不拖慢輸出；失敗只寫紀錄。同一份注意事項沒變就不重複學（job["learned"]）。
設定：learn_enabled（預設關）、learn_mode same／custom、learn_ai（另設服務商／模型／金鑰，金鑰空白＝用主要設定的）。
"""
import datetime as dt
import hashlib
import json
import threading

from . import ai, service, store

MAX_ADD = 5  # 一次最多加幾組（提示詞也這樣要求；多回的丟掉）


def _norm(k):
    return "".join(str(k or "").split()).lower()


def merge(existing, new):
    """新的範例接在後面；簡述（去空白、不分大小寫）已經有的不加。回傳 (合併後清單, 這次加的)。"""
    have = {_norm(e.get("key")) for e in existing if isinstance(e, dict)}
    added = []
    for e in new or []:
        k, t = str(e.get("key") or "").strip(), str(e.get("text") or "").strip()
        if k and t and _norm(k) not in have and len(added) < MAX_ADD:
            have.add(_norm(k))
            added.append({"key": k, "text": t})
    return list(existing) + added, added


def _sig(notice):
    return hashlib.sha1(json.dumps(notice, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def learn_job(job_id):
    """同步做一次（測試直接呼叫；平常由 start 開背景執行緒）。回傳這次加的範例。"""
    settings = store.load_settings()
    job = store.load_job(job_id)
    if job is None or not settings.get("learn_enabled"):
        return []
    notice = [str(x).strip() for x in (job.get("review") or {}).get("notice") or [] if str(x).strip()]
    if not notice or job.get("learned") == _sig(notice):
        return []
    ctx = {"定稿的注意事項": notice, "產樣問題": (job.get("review") or {}).get("issues", ""),
           "已有的評語範例": [{"簡述": e.get("key", ""), "範例內文": e.get("text", "")}
                         for e in settings.get("comment_examples") or [] if isinstance(e, dict)]}
    # 用量紀錄算在「評語自主學習」這一種（不呼叫 begin_run：那會把同一份工作正在跑的 AI 當成被停止）。
    # job 設 None＝不跟任何一輪綁在一起（不會被「停止」），也不會沿用這條執行緒上一輪留下的工作 ID；結束一定還原
    tl = service._TL
    saved = (getattr(tl, "run", None), getattr(tl, "job", None))
    tl.run, tl.job = (f"{job_id}-learn-{dt.datetime.now():%H%M%S%f}", "learn"), None
    try:
        return _learn(job_id, job, settings, notice, ctx)
    finally:
        tl.run, tl.job = saved


def _learn(job_id, job, settings, notice, ctx):
    use = service.custom_settings(settings, "learn_ai", "learn_mode") or settings
    try:
        out, info = service.call_ai(ai.learn_examples, use, ctx)
    except ai.AIError as e:
        job = store.load_job(job_id) or job
        service._log(job, f"評語自主學習失敗：{service.err_line(e)}")
        store.save_job(job)
        return []
    cur = store.load_settings()  # 等 AI 時使用者可能改過設定：用最新的合併
    merged, added = merge(cur.get("comment_examples") or [], out.get("examples"))
    if added:
        store.save_settings({"comment_examples": merged})
    job = store.load_job(job_id) or job
    service.record_ai(job, "learn", info)  # 用上面設的 run（評語自主學習）記用量
    job["learned"] = _sig(notice)
    service._log(job, f"評語自主學習（{service.ai_note(info)}）："
                 + (f"新增 {len(added)} 組評語範例：{'、'.join(e['key'] for e in added)}" if added else "沒有新的狀況"))
    store.save_job(job)
    return added


def start(job_id):
    """輸出 Excel 後呼叫：有開才在背景學（回傳是否有開始）。"""
    if not store.load_settings().get("learn_enabled"):
        return False
    threading.Thread(target=learn_job, args=(job_id,), daemon=True).start()
    return True
