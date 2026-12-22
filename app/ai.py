"""AI 串接：Claude / OpenAI / Gemini 三家，統一成 extract() 與 comment() 兩個入口。"""
import base64
import io
import json

from PIL import Image

from .defaults import SECTIONS

S = {"type": "string"}


def _obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _arr(item):
    return {"type": "array", "items": item}


EXTRACT_SCHEMA = _obj({
    "style_no": S, "product_name": S, "factory": S, "sales": S, "maker": S, "doc_date": S,
    "delivery_date": S, "confirm_date": S, "order_qty": S, "market": S, "category": S,
    "brand": S, "sample_no": S, "base_size": S, "fabric": S,
    "price_card": S, "main_label": S, "special_tag": S, "wash_label": S,
    "price_card_colors": S, "main_label_colors": S, "special_tag_colors": S,
    "sizes": _arr(_obj({"name": S, "ratio": S, "struck": {"type": "boolean"}})),
    "colors": _arr(_obj({"code": S, "name": S, "qty": S, "ratio": S, "swatch": S})),
    "measurements": _arr(_obj({"part": S, "method": S, "original": S, "sample": S,
                               "updated": S, "update_date": S, "note": S, "grade": S,
                               "size_values": _arr(_obj({"size": S, "value": S, "step": S}))})),
    "remarks": _arr(S),
    "doubts": _arr(_obj({"field": S, "reason": S})),
    "page_rotations": _arr(_obj({"page": S, "rotate": S})),
})

COMMENT_SCHEMA = _obj({"issues": _arr(S), "improve": _arr(S), "notice": _arr(S)})
# 評語：問題整理＋評語範例（使用者 2026-12-15）。規則放程式裡，使用者存過的評語提示詞也會帶上（同 STRIKE_RULE 的做法）
COMMENT_RULE = ("\n\n# 問題整理（程式附加）\n"
                "- issues：先把這一款的問題整理成短句清單，一條一個問題（來源：「產樣問題（使用者填）」、跟單人員檢查筆記、"
                "超出容許誤差的尺寸、通知單備註裡的做工要求）。這份清單會寫回使用者的「我的檢查筆記」，不要寫客套話。")
COMMENT_EXAMPLE_RULE = ("\n- 有「評語範例」時：「產樣問題」的每一個問題，到評語範例找簡述意思相同或相近的那組，"
                        "照它的範例內文改寫成這一款的句子；找不到對應範例的問題，照範例的語氣自己寫一句。"
                        "\n- 有「總範例」時：notice（注意事項）照總範例的開頭、語氣與結構，把上面這些句子統整起來，一行一條；"
                        "總範例裡已經換好的貨號、品名、人名照用。")

def _secs(section):
    """section 可以是一個分頁鍵或多個（複檢第 3／4 次把不一致的分頁合成一次讀，圖片只送一次）。"""
    return [section] if isinstance(section, str) else list(section or [])


def section_schema(section):
    keys = [k for s in _secs(section) for k in SECTIONS[s][1]] + ["doubts"]  # doubts 一律帶上
    return _obj({k: EXTRACT_SCHEMA["properties"][k] for k in keys})


class AIError(Exception):
    pass


class Cancelled(Exception):
    """使用者在等待畫面按了「停止」：這一輪不再呼叫 AI、結果不寫回。不是 AIError，複檢等流程的 except AIError 不會吞掉它。"""


def normalize_model(provider, name):
    """把使用者照網頁顯示名稱打的模型名轉成 API 用的 ID：'Gemini 3.8 Flash' → 'gemini-3.8-flash'。"""
    s = " ".join(str(name or "").split()).strip().strip("'\"").lower()
    if s.startswith("models/"):
        s = s[len("models/"):]
    s = s.replace(" ", "-")
    if provider == "anthropic":
        s = s.replace(".", "-")  # Claude 的 ID 用連字號：claude-opus-5-5
    return s


def _jpeg(path, long_edge=2000):
    im = Image.open(path).convert("RGB")
    im.thumbnail((long_edge, long_edge))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


BUSY_MARKERS = ("503", "UNAVAILABLE", "overloaded", "529", "high demand", "InternalServerError", "500 INTERNAL",
                "APIConnectionError", "ServerError")
# 等太久沒回應（逾時）：不在同一個模型重試，直接換下一個。使用者 2026-12-15 背景辨識跑了 1600 秒還沒完：
# 以前逾時算「忙碌」，同一個模型重試 3 次、每次最多等 AI_TIMEOUT，一個模型就可能卡 40 分鐘
TIMEOUT_MARKERS = ("APITimeoutError", "ReadTimeout", "WriteTimeout", "ConnectTimeout", "TimeoutException", "timed out",
                   "DEADLINE_EXCEEDED", "504")
RETRY_DELAYS = (3, 8, 15)  # 秒；對方伺服器忙碌時的重試間隔（自訂）
AI_TIMEOUT = 600  # 秒；單次呼叫最久等多久，逾時就換下一支金鑰／模型（各家共用；google-genai 不設會無限等）
AI_TOTAL = 900  # 秒；整串使用順序（含重試、換金鑰／模型）超過這麼久就不再開始新的呼叫，直接報原因（自訂）


def _is_busy(msg):
    return _is_timeout(msg) or any(m.lower() in msg.lower() for m in BUSY_MARKERS)


def _is_timeout(msg):
    return any(m.lower() in msg.lower() for m in TIMEOUT_MARKERS)


def _friendly(provider, model, e):
    msg = f"{type(e).__name__}: {e}"
    if "AuthenticationError" in msg or "API key not valid" in msg or "PermissionDenied" in msg:
        return AIError(f"{provider} 的 API Key 無效或沒有權限，請到設定頁重新貼上")
    if "RateLimit" in msg or "429" in msg or "RESOURCE_EXHAUSTED" in msg:
        return AIError(f"{provider} 額度用完或請求太頻繁，請稍後再試或檢查帳戶餘額")
    if "NotFound" in msg or "404" in msg or "model name format" in msg or "model_not_found" in msg:
        return AIError(f"{provider} 找不到模型「{model}」，請到設定頁確認模型名稱（可用下拉選單選）")
    if _is_busy(msg):
        return AIError(f"{provider} 的模型「{model}」目前太忙（對方伺服器暫時滿載），已自動重試仍失敗。"
                       f"請過幾分鐘再按一次，或到設定頁換一個模型／設定備用模型")
    return AIError(f"{provider} 呼叫失敗：{msg[:400]}")


def model_order(settings, provider):
    """模型順位 1～4：順位 1 存在 models，順位 2 以後存在 backup_models（逗號分隔），去掉重複與空白。"""
    order = []
    first = (settings.get("models") or {}).get(provider, "")
    rest = str((settings.get("backup_models") or {}).get(provider, "")).split(",")
    for m in [first, *rest]:
        m = normalize_model(provider, m)
        if m and m not in order:
            order.append(m)
    return order


def _pacific_offset(utc):
    """美西時間與 UTC 的時差（小時）：夏令時間 3 月第 2 個週日 10:00 UTC 起、11 月第 1 個週日 09:00 UTC 止。"""
    from datetime import datetime, timedelta, timezone
    y = utc.year
    mar = datetime(y, 3, 8, tzinfo=timezone.utc)
    nov = datetime(y, 11, 1, tzinfo=timezone.utc)
    start = mar + timedelta(days=(6 - mar.weekday()) % 7, hours=10)
    end = nov + timedelta(days=(6 - nov.weekday()) % 7, hours=9)
    return -7 if start <= utc < end else -8


def quota_reset(provider, now=None):
    """每日額度的重置時間（Unix 秒）：Gemini 在美西時間午夜重置（官方 rate-limits 文件）；其他家用本機隔天 0 點。"""
    import time
    from datetime import datetime, timedelta, timezone
    now = time.time() if now is None else now
    if provider == "gemini":
        utc = datetime.fromtimestamp(now, timezone.utc)
        off = timedelta(hours=_pacific_offset(utc))
        local = utc + off
        nxt = datetime(local.year, local.month, local.day, tzinfo=timezone.utc) + timedelta(days=1)
        nxt = nxt - timedelta(hours=_pacific_offset(nxt - off))
        return nxt.timestamp()
    local = datetime.fromtimestamp(now)
    return (datetime(local.year, local.month, local.day) + timedelta(days=1)).timestamp()


def quota_day(provider, now=None):
    """這次呼叫算在哪一天的額度：Gemini 用美西日期（美西午夜重置），其他家用本機日期。"""
    import time
    from datetime import datetime, timedelta, timezone
    now = time.time() if now is None else now
    if provider == "gemini":
        utc = datetime.fromtimestamp(now, timezone.utc)
        return (utc + timedelta(hours=_pacific_offset(utc))).strftime("%Y-%m-%d")
    return datetime.fromtimestamp(now).strftime("%Y-%m-%d")


def _is_daily_quota(msg):
    m = msg.lower()
    quota = "429" in m or "resource_exhausted" in m or "ratelimit" in m or "rate_limit" in m
    return quota and ("perday" in m or "per day" in m or "per_day" in m or "daily" in m or "limit: 0" in m)


def _kind(msg):
    """把錯誤分成：auth（金鑰錯，換模型也沒用）、daily（今日額度用完）、rate（每分鐘太頻繁）、
    missing（找不到模型）、busy（對方忙碌）、other。"""
    if "AuthenticationError" in msg or "API key not valid" in msg or "PermissionDenied" in msg or "insufficient_quota" in msg:
        return "auth"
    if _is_daily_quota(msg):
        return "daily"
    if "RateLimit" in msg or "429" in msg or "RESOURCE_EXHAUSTED" in msg:
        return "rate"
    if "NotFound" in msg or "404" in msg or "model name format" in msg or "model_not_found" in msg:
        return "missing"
    if _is_timeout(msg):
        return "timeout"
    if _is_busy(msg):
        return "busy"
    return "other"


REASON = {"daily": "今日額度用完", "rate": "請求太頻繁", "missing": "找不到這個模型", "busy": "對方伺服器忙碌", "timeout": "等太久沒有回應"}


def keys_of(settings, provider):
    """這家的 API Key 清單（依使用者排的順序）。舊設定是單一字串，也當成一支。"""
    v = (settings.get("api_keys") or {}).get(provider, "")
    items = v if isinstance(v, list) else [v]
    return [str(k).strip() for k in items if str(k or "").strip()]


def key_fp(key):
    """金鑰指紋（不可逆，8 碼）：額度用完標記與用量以「服務商＋金鑰＋模型」記，金鑰本身不寫進這些檔案。"""
    import hashlib
    return hashlib.sha1(str(key).encode("utf-8")).hexdigest()[:8]


def quota_key(model, key):
    return f"{model}#{key_fp(key)}"


def key_name(settings, key):
    """使用者幫金鑰取的名字（例：VIVI的金鑰）；settings["key_names"]＝{金鑰指紋: 名稱}，金鑰本身不當鍵。"""
    return str((settings.get("key_names") or {}).get(key_fp(key)) or "").strip()


def key_label(settings, ki, key):
    name = key_name(settings, key)
    return f"金鑰{ki + 1}" + (f"（{name}）" if name else "")


def chain_items(settings):
    """AI 使用順序：[(服務商, 模型, 金鑰指紋)]，照設定頁「AI 使用順序」由上而下（可跨服務商自由搭配）。
    ai_chain＝["gemini:gemini-2.5-flash", "gemini:gemini-2.5-flash#a1b2c3d4", ...]：「#指紋」＝這一項只用那一支金鑰
    （同一個模型可以配不同金鑰排在不同順位）；沒有「#」＝這家的金鑰依序全部試一次（舊設定照舊）。
    舊設定「服務商:順位」（如 gemini:2）自動換成該服務商第 2 個模型（models＋backup_models）。
    沒設定時＝有填金鑰的服務商依序用各自的模型清單（使用者原話：填誰的 API Key 就用誰，不用再勾選）。
    完全相同的項目只留第一個。"""
    out = []
    for it in settings.get("ai_chain") or []:
        prov, _, rest = str(it).partition(":")
        m, _, fp = rest.partition("#")
        prov, m, fp = prov.strip(), m.strip(), fp.strip()
        if m.isdigit():  # 舊設定：服務商:順位
            order = model_order(settings, prov)
            m = order[int(m) - 1] if 1 <= int(m) <= len(order) else ""
        else:
            m = normalize_model(prov, m)
        if prov and m and (prov, m, fp) not in out:
            out.append((prov, m, fp))
    if not out:
        out = [(p, m, "") for p in keyed_providers(settings) for m in model_order(settings, p)]
    return out


def chain_entries(settings):
    """使用順序裡的 (服務商, 模型)，不重複（用量表、反饋環境、複檢預設模型用；不管金鑰）。"""
    out = []
    for p, m, _ in chain_items(settings):
        if (p, m) not in out:
            out.append((p, m))
    return out


def chain(settings):
    """實際嘗試順序：[(服務商, 第幾個項目, 模型, 第幾支金鑰)]（金鑰 0 起算；沒填金鑰時是 None）。
    使用者原話：「先看模型順序，如果KEY失效就換下一支，如果下一支KEY失效就換下一個順位模型，如果是相同服務商就使用
    一號順位的KEY，有時KEY只是針對某模型失效，所以可以用最初那支KEY再試一次」→ 每個模型都從金鑰 1 重新輪一次。"""
    out = []
    for pos, (prov, m, fp) in enumerate(chain_items(settings), 1):
        fps = [key_fp(k) for k in keys_of(settings, prov)]
        if fp in fps:  # 這一項指定了金鑰：只用那一支
            out.append((prov, pos, m, fps.index(fp)))
        else:  # 沒指定（或指定的金鑰已經刪掉）：這家的金鑰依序全部試
            out += [(prov, pos, m, ki) for ki in range(len(fps))] if fps else [(prov, pos, m, None)]
    return out


def provider_models(settings, prov):
    """這家在使用順序裡的模型（照順序），再補上舊設定的模型清單；用量表用。"""
    out = [m for p, m in chain_entries(settings) if p == prov]
    return out + [m for m in model_order(settings, prov) if m not in out]


def keyed_providers(settings):
    """有填 API Key 的服務商：以前選過的那家排第一（舊設定相容），其餘照設定頁清單順序。
    一家都沒填時回傳以前選的那家，讓錯誤訊息能說「還沒有填 API Key」。"""
    names = list(settings.get("providers") or settings.get("api_keys") or {})
    first = settings.get("provider", "")
    order = ([first] if first else []) + [p for p in names if p != first]
    has = [p for p in order if keys_of(settings, p)]
    return has or ([first] if first else order[:1])


def _fn(provider):
    return {"anthropic": _anthropic, "openai": _openai, "gemini": _gemini, "nvidia": _nvidia}.get(provider)


def _call(settings, system, text, images, schema, name, info=None, retry_delays=RETRY_DELAYS):
    """依「使用順序」逐一呼叫 AI（可跨服務商、多支金鑰）：對方忙碌（503）先等待重試；今日額度用完、太頻繁、
    找不到模型、金鑰錯誤就換下一支金鑰／下一個模型（金鑰可能只對某個模型失效，換模型時從金鑰 1 再試）；沒填金鑰就跳過這家。全部失敗才報錯並列出每一項的原因。
    settings["_quota"]＝{服務商: {"模型#金鑰指紋": 恢復時間}}，今天已用完的直接跳過；新用完的記在 info["exhausted"]
    （同格式），由呼叫端存檔。成功時 info 帶 usage（token）與 rate（回應標頭的剩餘額度）。"""
    import time
    order = chain(settings)
    if not order:
        raise AIError("設定頁的 AI 使用順序是空的，請至少選一個模型")
    info = {} if info is None else info
    info.setdefault("exhausted", {})
    quota = settings.get("_quota") or {}
    now = time.time()
    imgs = [_jpeg(p) for p in images]
    tried = []  # (標籤, 原因)
    last = None
    deadline = now + AI_TOTAL
    multi = len({o[0] for o in order}) > 1
    for step, (prov, rank, m, ki) in enumerate(order, 1):
        keys = keys_of(settings, prov)
        kname = key_name(settings, keys[ki]) if ki is not None else ""  # 不可叫 name（參數 name＝呼叫用途）
        tag = (f"{prov} " if multi else "") + f"第{rank}個 {m}" + (f" {key_label(settings, ki, keys[ki])}" if len(keys) > 1 or kname else "")
        fn = _fn(prov)
        if fn is None or ki is None:
            why = "不認得的 AI 服務" if fn is None else "還沒有填這家的 API Key"
            tried.append((tag, why))
            continue
        key = keys[ki]
        q = quota.get(prov, {})
        until = q.get(quota_key(m, key)) or q.get(m) or 0  # q.get(m)：舊版不分金鑰的紀錄
        if until > now:
            tried.append((tag, f"今日額度用完，{_hhmm(until)} 恢復"))
            continue
        if callable(info.get("on_try")):  # 讀取畫面：顯示現在用哪個模型（換順位／換金鑰時跟著變）
            info["on_try"](prov, m, ki, len(keys), kname)
        for attempt in range(len(retry_delays) + 1):
            if callable(info.get("stopped")) and info["stopped"]():  # 按了停止：不再開始新的呼叫（含重試、換金鑰／模型）
                raise Cancelled("已停止")
            if time.time() > deadline and tried:  # 已經試過別的還是沒結果：不再開始新的呼叫
                tried.append((tag, f"沒有試：整個流程已超過 {AI_TOTAL // 60} 分鐘"))
                break
            t_call = time.time()
            try:
                out = fn(key, m, system, text, imgs, schema, name)
                raw, meta = out if isinstance(out, tuple) else (out, {})  # 各家回傳 (文字, {usage, rate})
                info.update(provider=prov, model=m, rank=rank, step=step, fallback=step > 1, retries=attempt,
                            key_index=ki, key_count=len(keys), key_fp=key_fp(key), key_name=kname,
                            skipped=[f"{tg}：{why}" for tg, why in tried],
                            usage=meta.get("usage") or {}, rate=meta.get("rate") or {}, sec=time.time() - t_call)
                try:
                    return json.loads(raw)
                except json.JSONDecodeError as e:
                    raise AIError(f"AI 回傳的不是 JSON：{raw[:300]}") from e
            except AIError:
                raise
            except Exception as e:  # SDK 各自的錯誤類別，統一轉成中文訊息給畫面
                last = (m, e)
                kind = _kind(f"{type(e).__name__}: {e}")
                if kind in ("auth", "other"):
                    friendly = _friendly(prov, m, e)
                    if len(order) == 1:
                        raise friendly from e  # 只有這一個選擇：直接說原因
                    tried.append((tag, str(friendly).splitlines()[0]))
                    break
                if kind == "busy" and attempt < len(retry_delays) and time.time() < deadline:
                    time.sleep(retry_delays[attempt])
                    continue
                waited = time.time() - t_call  # 等了 5 秒以上才寫，紀錄看得出時間花在哪
                why = REASON[kind] + (f"（等了 {waited:.0f} 秒）" if waited >= 5 else "")
                if kind in ("daily", "rate"):  # 推算上限用：記下是哪個模型＋金鑰撞到上限，由 service 記當時用了多少
                    info.setdefault("limit_hits", []).append({"prov": prov, "model": m, "fp": key_fp(key), "kind": kind})
                if kind == "daily":
                    until = quota_reset(prov, now)
                    info["exhausted"].setdefault(prov, {})[quota_key(m, key)] = until
                    why += f"，{_hhmm(until)} 恢復"
                tried.append((tag, why))
                break  # 換下一個
    lines = "\n".join(f"{tg}：{why}" for tg, why in tried)
    err = AIError(f"AI 使用順序的 {len(order)} 個項目都無法使用：\n{lines}\n"
                  f"可以等恢復時間後再按一次，或到設定頁加入其他模型、金鑰或服務商")
    if last:
        raise err from last[1]
    raise err


def _hhmm(ts):
    """恢復時間用本機時間顯示（台灣時間），跨日加「明天」。"""
    from datetime import datetime
    t = datetime.fromtimestamp(ts)
    day = "明天 " if t.date() > datetime.now().date() else ""
    return f"{day}{t:%H:%M}"


def _anthropic(key, model, system, text, imgs, schema, name=None):
    import anthropic
    client = anthropic.Anthropic(api_key=key, timeout=AI_TIMEOUT)
    content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                            "data": base64.standard_b64encode(b).decode()}} for b in imgs]
    content.append({"type": "text", "text": text})
    kwargs = dict(model=model, max_tokens=16000, system=system,
                  messages=[{"role": "user", "content": content}],
                  output_config={"effort": "high", "format": {"type": "json_schema", "schema": schema}})
    if model.startswith(("claude-opus-5", "claude-fable-5", "claude-sonnet-5-5")):
        # 安全分類誤擋時由伺服器改用其他模型重跑（claude-api 技能建議的預設）
        raw = client.beta.messages.with_raw_response.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
    else:
        raw = client.messages.with_raw_response.create(**kwargs)  # with_raw_response：同時拿到額度標頭
    resp = raw.parse()
    if resp.stop_reason == "refusal":
        raise AIError("Claude 拒絕處理這份文件（refusal）")
    if resp.stop_reason == "max_tokens":
        raise AIError("AI 回覆超過長度上限，資料可能太多頁")
    u = resp.usage
    usage = _usage(u.input_tokens, u.output_tokens)
    return next(b.text for b in resp.content if b.type == "text"), {"usage": usage, "rate": rate_from_headers(raw.headers)}


def _openai(key, model, system, text, imgs, schema, name):
    import openai
    client = openai.OpenAI(api_key=key, timeout=AI_TIMEOUT)
    content = [{"type": "input_image", "image_url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}
               for b in imgs]
    content.append({"type": "input_text", "text": text})
    raw = client.responses.with_raw_response.create(
        model=model, instructions=system,
        input=[{"role": "user", "content": content}],
        text={"format": {"type": "json_schema", "name": name, "strict": True, "schema": schema}},
    )
    resp = raw.parse()
    u = resp.usage
    usage = _usage(u.input_tokens, u.output_tokens, u.total_tokens) if u else {}
    return resp.output_text, {"usage": usage, "rate": rate_from_headers(raw.headers)}


def _gemini(key, model, system, text, imgs, schema, name=None):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=AI_TIMEOUT * 1000))  # 毫秒
    parts = [types.Part.from_bytes(data=b, mime_type="image/jpeg") for b in imgs]
    parts.append(text)
    resp = client.models.generate_content(
        model=model, contents=parts,
        config=types.GenerateContentConfig(system_instruction=system, response_mime_type="application/json",
                                           response_json_schema=schema),
    )
    u = resp.usage_metadata
    usage = _usage(u.prompt_token_count, (u.candidates_token_count or 0) + (u.thoughts_token_count or 0),
                   u.total_token_count) if u else {}
    hdr = getattr(getattr(resp, "sdk_http_response", None), "headers", None) or {}
    return resp.text, {"usage": usage, "rate": rate_from_headers(hdr)}  # Gemini 官方沒有額度標頭，有才記


def _usage(inp, out, total=None):
    inp, out = int(inp or 0), int(out or 0)
    return {"input": inp, "output": out, "total": int(total or 0) or inp + out}


def _duration(s):
    """OpenAI 的重置時長字串：「1s」「6m0s」「1h2m3.5s」「250ms」→ 秒數；看不懂回傳 None。"""
    import re
    s = str(s or "").strip()
    if not s:
        return None
    parts = re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", s)
    if not parts or "".join(a + b for a, b in parts) != s:
        return None
    return sum(float(a) * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[b] for a, b in parts)


def rate_from_headers(headers, now=None):
    """從回應標頭整理「這段期間還剩多少」：{requests_remaining, requests_limit, requests_reset, tokens_…}，
    reset 一律轉成 Unix 秒。Claude：anthropic-ratelimit-*（重置是 RFC 3339 時間）；
    OpenAI／NVIDIA：x-ratelimit-*（重置是「6m0s」這種時長）。沒有標頭回傳 {}。"""
    import time
    from datetime import datetime
    now = time.time() if now is None else now
    h = {str(k).lower(): str(v) for k, v in dict(headers or {}).items()}
    out = {}
    for kind in ("requests", "tokens"):
        a = f"anthropic-ratelimit-{kind}-"
        o = "x-ratelimit-{}-" + kind
        rem, lim = h.get(a + "remaining") or h.get(o.format("remaining")), h.get(a + "limit") or h.get(o.format("limit"))
        if rem is not None and str(rem).strip().lstrip("-").isdigit():
            out[f"{kind}_remaining"] = int(rem)
        if lim is not None and str(lim).strip().isdigit():
            out[f"{kind}_limit"] = int(lim)
        if h.get(a + "reset"):
            try:
                out[f"{kind}_reset"] = datetime.fromisoformat(h[a + "reset"].replace("Z", "+00:00")).timestamp()
            except ValueError:
                pass
        elif h.get(o.format("reset")):
            sec = _duration(h[o.format("reset")])
            if sec is not None:
                out[f"{kind}_reset"] = now + sec
    return out


NVIDIA_URL = "https://integrate.api.nvidia.com/v1"


def _strip_json(s):
    """有些模型會把 JSON 包在 ```json …``` 裡，取出中間那段。"""
    s = (s or "").strip()
    if s.startswith("```"):
        s = s.split(chr(10), 1)[1] if chr(10) in s else s[3:]
        s = s.rsplit("```", 1)[0]
    a, b = s.find("{"), s.rfind("}")
    return s[a:b + 1] if a >= 0 and b > a else s


def _nvidia(key, model, system, text, imgs, schema, name=None):
    """NVIDIA build.nvidia.com（OpenAI 相容 chat.completions）。JSON 格式用 nvext.guided_json 限制
    （NVIDIA NIM 文件 Structured Generation）；模型不支援時改成只靠提示詞要求 JSON。"""
    import openai
    client = openai.OpenAI(api_key=key, base_url=NVIDIA_URL, timeout=AI_TIMEOUT)
    content = [{"type": "text", "text": text}]
    content += [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}}
                for b in imgs]
    sys_msg = (system + "\n\n只回傳一個符合以下 JSON Schema 的 JSON 物件，不要其他文字：\n"
               + json.dumps(schema, ensure_ascii=False))
    kw = dict(model=model, max_tokens=16000, temperature=0.2,
              messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": content}])
    try:
        raw = client.chat.completions.with_raw_response.create(extra_body={"nvext": {"guided_json": schema}}, **kw)
    except openai.BadRequestError as e:
        if "nvext" not in str(e) and "guided" not in str(e):
            raise
        raw = client.chat.completions.with_raw_response.create(**kw)
    resp = raw.parse()
    u = resp.usage
    usage = _usage(u.prompt_tokens, u.completion_tokens, u.total_tokens) if u else {}
    return _strip_json(resp.choices[0].message.content), {"usage": usage, "rate": rate_from_headers(raw.headers)}


# 副料規則放在程式裡（不放提示詞）：使用者存過的提示詞不會自動更新，放這裡舊設定也讀得到
ACC_RULE = ("若有一頁標題是「NET副料資料單」：price_card＝價格卡那一列的代碼（例 K001、F002）；"
            "main_label＝主標那一列的代碼，有顏色就加括號（例 CL-861、CL-283/CL-293(白)）；"
            "special_tag＝特殊掛卡（例 易破掛卡+移染掛卡、No.2防縮率+No.5移染掛卡，多個用 + 連接）；"
            "wash_label＝洗標（例 白底印黑字）。只寫代碼或名稱，不要寫尺寸、位置等說明。"
            "價格卡、主標、特殊掛卡三列除了「規格」欄，也要看右邊「COLOR」欄（每一欄對應表頭的顏色編號，例 #003米白、#701淺藍）："
            "COLOR 欄各色出現兩種以上不同的款式（例 #003/#701/#602 是 CL-283(白)、#900 是 CL-293(黑)）時，"
            "該列的值＝規格名稱＋所有款式代碼（去掉括號顏色，用 / 連接，例 main_label＝小女吊折標 CL-283/CL-293），"
            "並在 <鍵>_colors 依款式分組寫顏色編號：款式代碼＋空格＋顏色編號用 / 連接，組與組用全形「；」（例 main_label_colors＝CL-283 #003/#701/#602；CL-293 #900）；"
            "COLOR 欄只有一種（或空白、只寫顏色名如「白色」）＝<鍵>_colors 填空字串（童裝、BABY 通常如此）。"
            "沒有這一頁、或這一列空白，該欄填空字串，不要從別頁推測。")


# 劃掉改寫的規則放在程式裡（使用者存過的提示詞不會自動更新）。使用者 2026-12-09：「有些文字或是數字會寫完後劃掉，旁邊再寫一個新的，
# 那可能是量測錯誤或寫錯字，然後邊補一個正確的，但是現在他會讀取到表格的，並沒有檢測到他被劃掉改新的」
STRIKE_RULE = ("手寫更正：任何一格裡的文字或數字被劃掉（橫線、斜線、雙線、塗黑、打 X、圈起來劃掉）後，在旁邊、上方或下方另寫了新的值"
               "＝原本量錯或寫錯、改成新的：只填新的值，不要填被劃掉的舊值，也不要把新舊值寫在一起（例：「12 1/2」被劃掉、旁邊寫「13」→ 填 13）；"
               "一格裡有好幾個值時，先看清楚哪些有劃線，劃掉的一律不算。"
               "每一處更正都在 doubts 記一筆：field＝那一格（尺寸寫「部位名 哪一欄」，例「胸圍 打樣」），reason＝「原寫 X 劃掉，改為 Y」；"
               "只有劃掉、沒寫新值＝該格填空字串並記 doubts；分不清哪個是被劃掉的舊值時，填你判斷較可能的新值，兩個都寫進 doubts。"
               "尺碼整欄劃掉不生產仍照 struck=true 的規則。")


# 跳法表的差值規則放在程式裡（使用者存過的提示詞不會自動更新）。step 讓程式驗算每一碼（calc.pdf_row_problem）
GRADE_RULE = ("尺寸跳法表若每兩個尺碼欄之間夾一欄紅／藍色小字（兩碼差值，如 3/4、1、0、建議）：那欄不是尺碼，"
              "把它放進左邊那一碼的 step（＝往右下一碼要加多少，照格子寫，例 \"3/4\"、\"建議\"）；value 只放尺碼欄本身的黑字；"
              "尺碼欄空白就 value 留空（不要自己推算或補數字）；沒有差值欄就 step 留空。"
              "整張表要逐列對準左邊的部位名，表上的部位順序可能和尺寸表不同，不要錯列。")


def extract(settings, page_images, hint="", info=None, section=None):
    """辨識通知單。section＝basic／qty／size（或其中幾個的清單）時只讀那些分頁的欄位（分頁上的「只重新辨識這一頁」與複檢重讀用）。"""
    text = "請辨識以上每一頁，依格式回傳 JSON。" + ("\n" + hint if hint else "") + "\n" + STRIKE_RULE
    secs = _secs(section)
    if not secs or "basic" in secs:
        text += "\n" + ACC_RULE
    if not secs or "size" in secs:
        text += "\n" + GRADE_RULE
    if secs:
        text += f"\n這次只需要讀「{'」與「'.join(SECTIONS[s][0] for s in secs)}」，請特別仔細逐字核對原稿；其他欄位不用回傳。"
        return _call(settings, settings["extract_prompt"], text, page_images, section_schema(secs), f"extract_{'_'.join(secs)}", info)
    return _call(settings, settings["extract_prompt"], text, page_images, EXTRACT_SCHEMA, "extraction", info)


def page_rotations(settings, page_images, info=None):
    """只問每一頁的文字方向（第一次辨識沒回報、但尺寸跳法對不上時用）：回傳 {"page_rotations": [{page, rotate}]}。"""
    schema = _obj({"page_rotations": EXTRACT_SCHEMA["properties"]["page_rotations"]})
    text = ("只判斷以上每一頁的文字方向，不用讀內容。文字不是正常方向的頁放進 page_rotations：page＝第幾頁（從 1 起算，照附圖順序），"
            "rotate＝這頁要順時針轉幾度文字才會變正（\"90\"、\"180\"、\"270\"）。表格標題由下往上讀（字頭朝左）→ \"90\"；"
            "上下顛倒 → \"180\"；由上往下讀（字頭朝右）→ \"270\"。方向正常的頁不要列；全部正常就回空陣列。")
    return _call(settings, "你是掃描文件的版面檢查助手，只回傳 JSON。", text, page_images, schema, "rotate", info)


def read_acc(settings, images, info=None, hint=""):
    """「讀取副料單圖片」：只讀 NET副料資料單的價格卡、主標、特殊掛卡、洗標（使用者自己放的截圖或照片）。
    hint＝名詞庫的常用專有名詞（glossary.hint）。"""
    from .defaults import ACC_KEYS
    schema = _obj({**{k: S for k in ACC_KEYS}, "doubts": EXTRACT_SCHEMA["properties"]["doubts"]})
    text = ("這張圖是成衣的「NET副料資料單」（可能是截圖或照片，可能歪斜）。依格式回傳 JSON。\n" + ACC_RULE.replace("若有一頁標題是「NET副料資料單」：", "")
            + "\n看不清楚、或手寫劃掉的，寫進 doubts（field 用 價格卡／主標／特殊掛卡／洗標／主標依顏色 等）。\n" + STRIKE_RULE
            + ("\n" + hint if hint else ""))
    return _call(settings, "你是成衣副料單的辨識助手，只依圖片內容回傳 JSON，不要猜。", text, images, schema, "acc", info)


def comment(settings, context, page_images=None, info=None):
    rule = COMMENT_RULE + (COMMENT_EXAMPLE_RULE if context.get("評語範例（簡述→範例內文）") or context.get("總範例") else "")
    text = ("以下是這一款的資料（JSON）：\n" + json.dumps(context, ensure_ascii=False, indent=1) + rule
            + "\n\n請依格式回傳評語 JSON。")
    return _call(settings, settings["comment_prompt"], text, page_images or [], COMMENT_SCHEMA, "comments", info)


LEARN_SCHEMA = _obj({"examples": _arr(_obj({"key": S, "text": S}))})


def learn_examples(settings, context, info=None):
    """評語自主學習（使用者 2026-12-15，app/learn.py）：從這一款定稿的注意事項，整理出評語範例還沒有的狀況。
    只送文字、不送圖。回傳 {"examples": [{"key": 簡述, "text": 範例內文}]}。"""
    text = ("以下是一款成衣產樣後，跟單人員最後定稿的評語（注意事項），以及設定裡已經有的「評語範例」（簡述→範例內文）。\n"
            + json.dumps(context, ensure_ascii=False, indent=1)
            + "\n找出定稿評語裡提到、但評語範例還沒有的狀況，每個狀況回傳一組："
              "key＝簡述情況（2～8 個字，例「袖口太緊」）；text＝範例內文（照定稿評語的句子與語氣，"
              "把這一款特有的貨號、顏色、日期換成通用寫法，尺寸數字可保留）。"
              "已有意思相同或相近的簡述就不要回；客套話、問候、署名不算狀況。最多 5 組，沒有就回空清單。")
    return _call(settings, "你是成衣跟單的評語整理助手，只回傳 JSON。", text, [], LEARN_SCHEMA, "learn", info)


def term_check(settings, items, info=None):
    """字元辨識的最終檢查（只送文字、不送圖，很省）：items＝[{id, 欄位, 整格內容, 讀到, 候選名詞}]。
    回傳 {"fixes": [id…]}＝判定「讀到」是「候選名詞」的誤讀（手寫、形近字）的那幾筆。"""
    schema = _obj({"fixes": _arr(S)})
    text = ("以下是成衣生產通知單（掃描、常有手寫）用 OCR 讀到的片段，每筆附一個名詞庫裡的標準專有名詞（只差一個字）。\n"
            + json.dumps(items, ensure_ascii=False, indent=1)
            + "\n逐筆判斷「讀到」是不是「候選名詞」被讀錯（形近字、手寫潦草、同音錯字）："
              "是＝把 id 放進 fixes；「讀到」本身就是另一個合理的成衣用語（例：前肩帶長 與 後肩帶長 都對）＝不要放。拿不準就不要放。")
    return _call(settings, "你是成衣製單的用字校對，只回傳 JSON。", text, [], schema, "terms", info)


def test_key(settings, info=None):
    """用一個極短請求確認金鑰可用（會產生極少量費用）。"""
    return _call(settings, "只回傳 JSON。", "回傳 {\"improve\":[\"ok\"],\"notice\":[]}", [], COMMENT_SCHEMA, "ping", info)


# 不能拿來讀通知單的模型（語音、圖片生成、向量…），從線上清單濾掉
_SKIP = ("tts", "live", "image", "embedding", "audio", "transcribe", "translate", "lyria", "genie", "omni", "imagen",
         "veo", "robotics", "decision", "deep-research", "antigravity", "computer-use", "whisper", "dall-e", "realtime",
         "search", "moderation", "codex", "banana", "aqa", "learnlm", "gemma")


def list_models(settings, provider=None):
    """用該服務商的金鑰向 AI 公司查詢可用模型 ID（列模型不會產生生成費用）。"""
    provider = provider or settings.get("provider", "anthropic")
    ks = keys_of(settings, provider)
    key = ks[0] if ks else ""
    if not key:
        raise AIError("還沒有填這家 AI 的 API Key（設定頁）")
    try:
        if provider == "gemini":
            from google import genai
            ids = []
            client = genai.Client(api_key=key)  # 要保留參照，否則分頁讀到一半連線就被回收關閉
            for m in client.models.list():
                actions = getattr(m, "supported_actions", None) or []
                if actions and "generateContent" not in actions:
                    continue
                ids.append(m.name.removeprefix("models/"))
        elif provider == "openai":
            import openai
            client = openai.OpenAI(api_key=key)
            ids = [m.id for m in client.models.list()]
        elif provider == "nvidia":
            import openai
            client = openai.OpenAI(api_key=key, base_url=NVIDIA_URL)
            ids = [m.id for m in client.models.list()]
        elif provider == "anthropic":
            import anthropic
            client = anthropic.Anthropic(api_key=key)
            ids = [m.id for m in client.models.list(limit=100)]
        else:
            raise AIError(f"不認得的 AI 服務：{provider}")
    except AIError:
        raise
    except Exception as e:
        raise _friendly(provider, "", e) from e
    return sorted({i for i in ids if not any(s in i.lower() for s in _SKIP)}, reverse=True)
