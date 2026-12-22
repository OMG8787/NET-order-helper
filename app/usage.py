"""AI 用量統計：撞到上限紀錄與平均、最近 N 天平均用量（每份檔案）、估計還能讀幾份、照使用順序的預估、設定頁用量表。
從 service.py 原樣搬出（2026-12-08，service.py 已到 799 行）；service 照舊名匯入，外部呼叫 service.usage_summary 等不變。"""
from . import ai, defaults, store


RUN_TYPES = {"extract": "AI 辨識", "section": "只重新辨識一頁", "verify": "重新複檢", "comment": "AI 評語", "acc": "讀取副料單", "learn": "評語自主學習"}


ALL_DAYS = 36500  # usage_keep_days＝0（永久保留）時的統計天數＝全部紀錄


def usage_keep_days(settings):
    """API 用量紀錄保留天數（唯一來源：設定 usage_keep_days；0＝永久保留）。跟工作紀錄保留天數 keep_days 無關。"""
    try:
        return max(0, int(settings.get("usage_keep_days", defaults.default_settings()["usage_keep_days"])))
    except (TypeError, ValueError):
        return defaults.default_settings()["usage_keep_days"]


def stats_days(settings):
    """平均值的統計天數＝API 用量紀錄保留天數；永久保留時＝全部紀錄（ALL_DAYS）。"""
    return usage_keep_days(settings) or ALL_DAYS


def record_limit_hit(hit, now=None):
    """撞到上限時，記下這支金鑰＋模型當時已用多少（使用者原話：「當該模型使用到多少token或是多少次會遇到請求過多，
    就記錄下來然後回填，久了以後就可以大概抓平均」）。每日：今天累計；每分鐘：最近 60 秒。
    只算這個程式自己的用量；一次都還沒用過就撞到（別的程式或別台電腦用掉的）不記，免得把平均拉低。"""
    import time
    now = time.time() if now is None else now
    u = store.load_usage()
    prov, model, fp, kind = hit["prov"], hit["model"], hit["fp"], hit["kind"]
    if kind == "daily":
        d = ((u.get("days") or {}).get(ai.quota_day(prov, now)) or {}).get(f"{prov}|{fp}|{model}") or {}
        req, tok = d.get("requests", 0), d.get("total", 0)
    else:
        recent = [c for c in u.get("calls", []) if c.get("prov") == prov and c.get("model") == model
                  and c.get("fp") == fp and c.get("t", 0) > now - 60]
        req, tok = len(recent), sum(c.get("total", 0) for c in recent)
    if req <= 0:
        return None
    entry = {"prov": prov, "model": model, "fp": fp, "kind": kind, "requests": req, "tokens": tok}
    store.add_limit_hit(entry, now)
    return entry


def learned_limits(usage=None):
    """撞到上限紀錄推算的上限：{服務商: {模型: {"daily"|"rate": {"requests": 次數, "tokens": tokens, "n": 幾筆}}}}。
    取各筆的最大值（不是平均）：多台電腦共用同一支金鑰時，每台只記得自己用了多少，別台先用掉的會讓紀錄偏低，
    偏差只會往下，所以最大的那筆最接近真正上限（2026-12-18 使用者回報別台電腦推算成每日 2 次、實際已成功用 5 次）。
    每日上限另外不低於「任一金鑰單日實際成功用過」的次數與 tokens（成功過就代表上限至少這麼多）。"""
    usage = store.load_usage() if usage is None else usage
    groups = {}
    for h in usage.get("limit_hits", []):
        groups.setdefault((h.get("prov"), h.get("model"), h.get("kind")), []).append(h)
    seen = {}  # (服務商, 模型) → [單日最多次數, 單日最多 tokens]
    for day in (usage.get("days") or {}).values():
        for k, d in day.items():
            prov, _fp, model = (k.split("|", 2) + ["", ""])[:3]
            m = seen.setdefault((prov, model), [0, 0])
            m[0], m[1] = max(m[0], d.get("requests", 0)), max(m[1], d.get("total", 0))
    out = {}
    for (prov, model, kind), hs in groups.items():
        req, tok = max(h.get("requests", 0) for h in hs), max(h.get("tokens", 0) for h in hs)
        if kind == "daily":
            fr, ft = seen.get((prov, model), (0, 0))
            req, tok = max(req, fr), max(tok, ft)
        out.setdefault(prov, {}).setdefault(model, {})[kind] = {"requests": req, "tokens": tok, "n": len(hs)}
    return out


def usage_stats(settings, now=None):
    """最近 N 天（＝API 用量紀錄保留天數 usage_keep_days）的平均用量：每次讀取（一次按鈕，含複檢）平均幾 tokens、幾次 AI 呼叫；
    每個模型平均每次呼叫幾 tokens。紀錄超過 N 天就不算，所以平均會隨時間變。回傳 days＝保留天數（0＝永久保留、算全部紀錄）。"""
    import time
    now = time.time() if now is None else now
    days = stats_days(settings)
    calls = [c for c in store.load_usage().get("calls", []) if c.get("t", 0) > now - days * 86400]
    runs = {}
    for c in calls:
        r = runs.setdefault(c["run"], {"type": c.get("type", "extract"), "total": 0, "calls": 0})
        r["total"] += c.get("total", 0)
        r["calls"] += 1
    types = {}
    for r in runs.values():
        t = types.setdefault(r["type"], {"label": RUN_TYPES.get(r["type"], r["type"]), "runs": 0, "total": 0, "calls": 0,
                                         "min": None, "max": 0})
        t["runs"] += 1
        t["total"] += r["total"]
        t["calls"] += r["calls"]
        t["min"] = r["total"] if t["min"] is None else min(t["min"], r["total"])
        t["max"] = max(t["max"], r["total"])
    for t in types.values():
        t["avg_tokens"] = round(t["total"] / t["runs"])
        t["avg_calls"] = round(t["calls"] / t["runs"], 2)
    models = {}
    for c in calls:
        m = models.setdefault(f"{c.get('prov', '')}|{c.get('model', '')}", {"calls": 0, "total": 0})
        m["calls"] += 1
        m["total"] += c.get("total", 0)
    for m in models.values():
        m["avg_tokens"] = round(m["total"] / m["calls"]) if m["calls"] else 0
    total = sum(c.get("total", 0) for c in calls)
    files = {call_job(c) for c in calls}
    return {"days": usage_keep_days(settings), "since": min((c["t"] for c in calls), default=None), "calls": len(calls),
            "avg_call_tokens": round(total / len(calls)) if calls else None, "types": types, "models": models,
            # 每份檔案平均（使用者 2026-12-11：「數據只有4天，分別讀取檔案數量2、3、1、5個…總使用量除11，就是預計平均每次使用量」）：
            # 全部用量（辨識、複檢、重讀、評語、副料單都算）÷ 有用過 AI 的檔案數
            "files": len(files), "file_tokens": round(total / len(files)) if files else None,
            "file_calls": round(len(calls) / len(files), 2) if files else None}


def call_job(c):
    """逐次紀錄屬於哪一份工作（檔案）：新紀錄有 job；舊紀錄從 run（工作ID-時間 或 工作ID-用途）取。"""
    return c.get("job") or str(c.get("run", "")).rsplit("-", 1)[0]


def estimate_runs(stats, tokens_left=None, requests_left=None):
    """依每份檔案的平均用量估計還能讀幾份檔案（大約）：tokens 剩餘 ÷ 每份平均 tokens、次數剩餘 ÷ 每份平均呼叫次數，取小的。
    還沒有紀錄回 None。"""
    est = []
    if tokens_left is not None and stats.get("file_tokens"):
        est.append(int(max(0, tokens_left) // stats["file_tokens"]))
    if requests_left is not None and stats.get("file_calls"):
        est.append(int(max(0, requests_left) // stats["file_calls"]))
    return min(est) if est else None


def usage_forecast(settings, summary):
    """照「AI 使用順序」一格一格（模型×金鑰）往下算：每格今天約可再讀幾份檔案、目前用到哪一格、全部用完約可讀幾份。
    使用者 2026-12-11：「計算今天還可以用幾次會進入下一個KEY順位，順便計算全部完大約可以讀取幾個檔案」。
    執行順序跟 ai 一樣：每一項先用指定的那支金鑰，沒指定＝這家的金鑰依序全部。summary＝usage_summary 的結果。"""
    slots, seen = [], set()
    for prov, m, fp in ai.chain_items(settings):
        keys = ai.keys_of(settings, prov)
        for ki, key in enumerate(keys):
            kfp = ai.key_fp(key)
            if (fp and kfp != fp) or (prov, m, kfp) in seen:
                continue
            seen.add((prov, m, kfp))
            mm = next((x for x in (summary.get(prov) or {}).get("models", []) if x["model"] == m), None)
            row = next((r for r in (mm or {}).get("keys", []) if r.get("fp") == kfp), None) or {}
            slots.append({"prov": prov, "model": m, "key": ki + 1, "name": ai.key_name(settings, key),
                          "est": row.get("est_runs"), "left": row.get("remaining"), "exhausted": bool(row.get("exhausted")),
                          "reset": (summary.get(prov) or {}).get("reset")})
    # 目前＝實際呼叫會用的那格：ai._call 只跳過被 AI 公司回「今日額度用完」的格子，不看預估（不到 1 份也會先用它）
    cur = next((i for i, s in enumerate(slots) if not s["exhausted"]), None)
    known = [s["est"] for s in slots if s["est"] is not None]
    return {"slots": slots, "current": cur, "now_files": slots[cur]["est"] if cur is not None else 0,
            "total_files": sum(known) if known else None,
            "unknown": sum(1 for s in slots if s["est"] is None and not s["exhausted"])}


def usage_summary(settings, now=None):
    """設定頁與上方 AI 標籤用的用量表：{服務商: {"reset": 每日重置時間, "models": [{model, limit, keys: [
    {key, requests, total, remaining, exhausted, rate}]}]}}。remaining＝每日免費次數 − 今天已用（沒填上限是 None）；
    沒填上限時改用撞到上限紀錄的平均（limit_src／token_limit_src＝"learned"）。"""
    import time
    now = time.time() if now is None else now
    u = store.load_usage()
    quota = store.load_quota()
    stats = usage_stats(settings, now)
    learned = learned_limits(u)
    out = {}
    for prov in defaults.PROVIDERS:
        keys = ai.keys_of(settings, prov)
        if not keys:
            continue
        day = (u.get("days") or {}).get(ai.quota_day(prov, now), {})
        limits = (settings.get("free_limits") or {}).get(prov) or {}
        tlimits = (settings.get("free_token_limits") or {}).get(prov) or {}
        models = []
        for m in ai.provider_models(settings, prov):
            lim, tlim = limits.get(m), tlimits.get(m)
            learn = (learned.get(prov) or {}).get(m) or {}
            daily = learn.get("daily") or {}
            # 自己沒填每日上限：用撞到上限的平均回填（推算值）
            lim_src = "user" if lim else ("learned" if daily.get("requests") else None)
            tlim_src = "user" if tlim else ("learned" if daily.get("tokens") else None)
            lim = lim or daily.get("requests") or None
            tlim = tlim or daily.get("tokens") or None
            rows = []
            for ki, key in enumerate(keys):
                fp = ai.key_fp(key)
                d = day.get(f"{prov}|{fp}|{m}") or {}
                req = d.get("requests", 0)
                ex = (quota.get(prov) or {}).get(ai.quota_key(m, key)) or (quota.get(prov) or {}).get(m)
                rate = (u.get("rate") or {}).get(f"{prov}|{fp}|{m}") or {}
                remaining = 0 if ex else (max(0, int(lim) - req) if lim else None)
                tok_left = 0 if ex else (max(0, int(tlim) - d.get("total", 0)) if tlim else None)
                est = 0 if ex else estimate_runs(stats, tok_left, remaining)
                short = None  # Claude／OpenAI 標頭回報的短期剩餘 tokens，換算成這段期間約可幾次
                if rate.get("tokens_remaining") is not None and (rate.get("tokens_reset") or 0) > now:
                    short = estimate_runs(stats, rate["tokens_remaining"])
                rows.append({"key": ki + 1, "fp": fp, "name": ai.key_name(settings, key), "requests": req, "input": d.get("input", 0), "output": d.get("output", 0),
                             "total": d.get("total", 0), "exhausted": ex or 0, "remaining": remaining,
                             "tokens_left": tok_left, "est_runs": est, "est_short": short, "rate": rate})
            models.append({"model": m, "limit": lim, "token_limit": tlim, "limit_src": lim_src, "token_limit_src": tlim_src,
                           "learned": learn, "keys": rows})
        out[prov] = {"reset": ai.quota_reset(prov, now), "models": models}  # 加總份數在 usage_forecast（只算使用順序裡的格子）
    return out
