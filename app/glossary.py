"""字元辨識：專有名詞庫（data/glossary.json）——讀完自動校正、收集新名詞、記錄使用者手改。

使用者原話（2026-12-09）：「"打覽高"、"打攬高"、"打纜高"都是同樣東西…圖二是"吊折標" 讀取成 "調擺標"。我希望可以之後讀到的表格
把欄位值都存下來…之後如果有讀到相關的就來比對，新的的話就加入資料庫」「如果使用者AI辨識完畢後有修改資料、字元等也需要記錄下來，
看是辨識錯誤還是因為字跡潦草，如果是字跡潦草可以當作例外狀況，如果非例外狀況就要校正，並寫入專有名詞list中」
答覆：「標準寫法是打攬高和吊折標，新名詞先列出來給使用者確認」。

做法（零額度在前、AI 在後）：
1. fix_data：名詞庫裡登記過的誤讀 → 標準寫法（程式比對，每次讀取、複檢每一次都套用，複檢就不會因為寫法不同而判成不一致）。
2. candidates：跟某個名詞只差一個字、又不是已知名詞的 → 交給最終檢查 AI 判斷（設定頁可另選金鑰／模型）；沒開就列黃色存疑。
3. record_seen：讀到的欄位值都記次數；「尺寸部位」整格是名詞，新的列進待確認清單（pending）。
4. track_edits：辨識後使用者手改的值記成一筆（改前／改後），設定頁分類「辨識錯誤」（寫進名詞庫）或「字跡潦草」（例外，不入庫）。

glossary.json：{"terms": [{term, aliases, fields}], "pending": [...], "edits": [...], "ignore": [...], "seen": {欄位: {值: 次數}},
"log": [自動校正紀錄]}。路徑跟著 store.DATA（測試會換掉）。
"""
import datetime as dt
import uuid
from difflib import SequenceMatcher

from . import defaults, store

KEEP = {"edits": 500, "log": 1000, "pending": 300}
SEEN_PER_FIELD = 300


def path():
    return store.DATA / "glossary.json"


def load():
    g = store._read(path(), None)
    if not isinstance(g, dict):
        g = {"terms": [dict(t, fields=[]) for t in defaults.GLOSS_SEED]}
    for k, v in (("terms", []), ("pending", []), ("edits", []), ("ignore", []), ("seen", {}), ("log", [])):
        if not isinstance(g.get(k), type(v)):
            g[k] = v
    return g


def save(g):
    for k, n in KEEP.items():
        g[k] = g[k][-n:]
    for f, vals in g["seen"].items():
        if len(vals) > SEEN_PER_FIELD:
            g["seen"][f] = dict(sorted(vals.items(), key=lambda x: -x[1])[:SEEN_PER_FIELD])
    store._write(path(), g)
    return g


def _now():
    return f"{dt.datetime.now():%Y-%m-%d %H:%M}"


# ---------- 欄位走訪 ----------
def values(data):
    """[(路徑, 欄位鍵, 值)]：路徑＝part#3、remarks#0、main_label…（設定與追蹤手改共用）。"""
    out = []
    data = data or {}
    for i, m in enumerate(data.get("measurements") or []):
        for f in ("part", "method"):
            out.append((f"{f}#{i}", f, str(m.get(f) or "")))
    for i, r in enumerate(data.get("remarks") or []):
        out.append((f"remarks#{i}", "remarks", str(r or "")))
    for f in defaults.GLOSS_FIELDS:
        if f not in ("part", "method", "remarks"):
            out.append((f, f, str(data.get(f) or "")))
    return out


def set_value(data, p, v):
    f, _, i = p.partition("#")
    if f in ("part", "method"):
        data["measurements"][int(i)][f] = v
    elif f == "remarks":
        data["remarks"][int(i)] = v
    else:
        data[f] = v


def label(field):
    return defaults.GLOSS_FIELDS.get(field, field)


# ---------- 校正 ----------
def _terms(g):
    return [t for t in g["terms"] if str(t.get("term") or "").strip()]


def fix_text(text, terms):
    """登記過的誤讀換成標準寫法；已經是標準寫法的那一段不動（誤讀是標準寫法的一部分時不會疊字）。回傳 (新字串, [(誤讀, 標準)])。"""
    hits = []
    for t in terms:
        term = t["term"]
        for a in sorted((x for x in t.get("aliases") or [] if x and x != term), key=len, reverse=True):
            if a not in text:
                continue
            parts = text.split(term)
            new = term.join(p.replace(a, term) for p in parts)
            if new != text:
                text = new
                hits.append((a, term))
    return text, hits


def known(g):
    out = set(g.get("ignore") or [])
    for t in _terms(g):
        out.add(t["term"])
        out.update(t.get("aliases") or [])
    return out


def fix_data(data, g=None):
    """整份資料套用名詞庫（就地修改）。回傳 [{path, field, before, after}]。"""
    g = g or load()
    terms = _terms(g)
    changes = []
    if not terms:
        return changes
    for p, f, v in values(data):
        if not v:
            continue
        new, hits = fix_text(v, terms)
        if hits:
            set_value(data, p, new)
            changes.append({"path": p, "field": f, "before": v, "after": new})
    return changes


def _near(a, b):
    """長度相同、只差一個字（至少 3 個字）。"""
    return len(a) == len(b) >= 3 and sum(x != y for x, y in zip(a, b)) == 1


def candidates(data, g=None):
    """跟名詞只差一個字、但不是已知名詞的片段：[{id, path, field, value, read, term}]（同一路徑同一片段只列一次）。"""
    g = g or load()
    terms, ok = _terms(g), known(g)
    out = []
    for p, f, v in values(data):
        if not v or v in ok:
            continue
        seen = set()
        for t in terms:
            term, n = t["term"], len(t["term"])
            for i in range(0, len(v) - n + 1):
                w = v[i:i + n]
                if w in ok or w in seen or not _near(w, term):
                    continue
                if sum(_near(w, x["term"]) for x in terms) != 1:  # 像兩個名詞就不猜
                    continue
                seen.add(w)
                out.append({"id": str(len(out) + 1), "path": p, "field": f, "value": v, "read": w, "term": term})
    return out


def apply_candidates(data, cands, chosen_ids):
    """把 AI（或使用者）判定是誤讀的片段換成名詞。回傳 [{path, field, before, after}]。"""
    out = []
    for c in cands:
        if c["id"] not in chosen_ids:
            continue
        cur = dict((p, v) for p, _, v in values(data)).get(c["path"], "")
        if c["read"] in cur:
            new = cur.replace(c["read"], c["term"])
            set_value(data, c["path"], new)
            out.append({"path": c["path"], "field": c["field"], "before": cur, "after": new})
    return out


def hint(g=None):
    """給 AI 的提示：常用專有名詞照這個寫法（只列名詞本身，幾十個字，很省）。"""
    names = [t["term"] for t in _terms(g or load())]
    return ("常用專有名詞（手寫或模糊時照這個寫法）：" + "、".join(names) + "。") if names else ""


def log_changes(g, job_label, changes, how):
    for c in changes:
        g["log"].append({"time": _now(), "job": job_label, "field": label(c["field"]), "before": c["before"],
                         "after": c["after"], "how": how})


# ---------- 收集讀到的值、新名詞 ----------
def record_seen(g, data, job_label):
    """讀到的值都記次數；整格是名詞的欄位（尺寸部位）不在名詞庫的列進待確認。回傳新列進待確認的數量。"""
    ok, added = known(g), 0
    pend = {(x["field"], x["value"]) for x in g["pending"]}
    for _, f, v in values(data):
        v = v.strip()
        if not v:
            continue
        bucket = g["seen"].setdefault(f, {})
        bucket[v] = bucket.get(v, 0) + 1
        if f in defaults.GLOSS_WHOLE and v not in ok and (f, v) not in pend:
            g["pending"].append({"field": f, "value": v, "job": job_label, "time": _now()})
            pend.add((f, v))
            added += 1
    return added


def _term_of(g, name):
    return next((t for t in g["terms"] if t.get("term") == name), None)


def add_alias(g, term, alias="", field=""):
    """名詞庫加一筆：term 沒有就新增；alias（誤讀）加進去；field 記在出現位置。"""
    term, alias = str(term or "").strip(), str(alias or "").strip()
    if not term:
        raise ValueError("請填標準寫法")
    for t in g["terms"]:  # 這個誤讀原本掛在別的名詞底下就搬過來
        if alias and t.get("term") != term and alias in (t.get("aliases") or []):
            t["aliases"].remove(alias)
    t = _term_of(g, term)
    if t is None:
        t = {"term": term, "aliases": [], "fields": []}
        g["terms"].append(t)
    if alias and alias != term and alias not in t.setdefault("aliases", []):
        t["aliases"].append(alias)
    if field and field not in t.setdefault("fields", []):
        t["fields"].append(field)
    return t


def resolve_pending(g, value, field, action, term=""):
    """待確認的新名詞：add＝加入名詞庫；alias＝是 term 的誤讀；ignore＝不是名詞，以後不再問。"""
    if action == "add":
        add_alias(g, value, "", field)
    elif action == "alias":
        add_alias(g, term, value, field)
    elif action == "ignore":
        if value not in g["ignore"]:
            g["ignore"].append(value)
    else:
        raise ValueError("不明的動作")
    g["pending"] = [x for x in g["pending"] if not (x["value"] == value and x["field"] == field)]
    return g


def set_terms(g, rows):
    """設定頁整份改名詞庫：rows＝[{term, aliases}]（fields 沿用原本的紀錄）。"""
    old = {t.get("term"): t for t in g["terms"]}
    new = []
    for r in rows or []:
        term = str(r.get("term") or "").strip()
        if not term or any(t["term"] == term for t in new):
            continue
        aliases = [a for a in dict.fromkeys(str(a).strip() for a in r.get("aliases") or []) if a and a != term]
        new.append({"term": term, "aliases": aliases, "fields": list((old.get(term) or {}).get("fields") or [])})
    g["terms"] = new
    return g


# ---------- 使用者手改 ----------
def snapshot(data):
    """AI 讀完（含自動校正）當下的值：之後使用者改了什麼就跟它比。"""
    return {p: v for p, _, v in values(data) if v}


def _segment(before, after):
    """改前／改後不一樣的那一段，前後補到至少 3 個字（「打縫高」→「打攬高」只差中間一字，也要整個詞）。"""
    sm = SequenceMatcher(None, before, after)
    ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
    if not ops:
        return before, after
    i1, i2, j1, j2 = ops[0][1], ops[-1][2], ops[0][3], ops[-1][4]
    cjk = lambda c: c >= "⺀"  # noqa: E731  中文字才補；空白、英數字、標點＝詞的邊界
    while i2 - i1 < 3 or j2 - j1 < 3:  # 先往右補（調折標、吊擺標 CL-283 → 吊擺標），右邊到邊界才往左
        if i2 < len(before) and j2 < len(after) and cjk(before[i2]):
            i2, j2 = i2 + 1, j2 + 1
        elif i1 > 0 and j1 > 0 and cjk(before[i1 - 1]):
            i1, j1 = i1 - 1, j1 - 1
        else:
            break
    return before[i1:i2], after[j1:j2]


def track_edits(g, job_id, job_label, base, data):
    """使用者存檔時：跟 AI 讀完的值（base）比，有改的記一筆待分類（同一份工作同一格只留一筆，改回原樣就拿掉）。
    尺寸列數變了（新增／刪除列）就不比 part／method，避免整排錯位被當成修改。回傳有沒有變動。"""
    if not base:
        return False
    cur = {p: (f, v) for p, f, v in values(data)}
    rows_same = sum(1 for p in base if p.startswith("part#")) == len((data or {}).get("measurements") or [])
    changed = False
    for p, before in base.items():
        if p.startswith(("part#", "method#")) and not rows_same:
            continue
        f, after = cur.get(p, (p.partition("#")[0], ""))
        rec = next((e for e in g["edits"] if e.get("job_id") == job_id and e.get("path") == p), None)
        if after.strip() and after != before:
            seg_b, seg_a = (before, after) if f in defaults.GLOSS_WHOLE else _segment(before, after)
            if rec is None:
                rec = {"id": uuid.uuid4().hex[:8], "job_id": job_id, "path": p, "status": ""}
                g["edits"].append(rec)
            elif rec.get("status"):
                continue  # 已經分類過的不再改
            if rec.get("after") != after:
                rec.update(time=_now(), job=job_label, field=f, label=label(f), before=before, after=after,
                           seg_before=seg_b, seg_after=seg_a)
                changed = True
        elif rec is not None and not rec.get("status"):
            g["edits"].remove(rec)
            changed = True
    return changed


def classify(g, edit_id, status, term="", alias=""):
    """misread＝辨識錯誤：term／alias 寫進名詞庫；messy＝字跡潦草（例外，不入庫）。"""
    e = next((x for x in g["edits"] if x.get("id") == edit_id), None)
    if e is None:
        raise ValueError("找不到這筆修改紀錄")
    if status == "misread":
        add_alias(g, term or e.get("seg_after"), alias or e.get("seg_before"), e.get("field", ""))
    elif status != "messy":
        raise ValueError("不明的分類")
    e.update(status=status, done=_now())
    return g


# ---------- 匯出／匯入 ----------
PACK_FORMAT = "NET製單助手校正與API紀錄"


def export_settings(include_keys=True, app_version="", parts=None):
    """設定檔匯出＋校正檔（名詞庫與紀錄）＋API 紀錄（使用者：「校正檔案、API紀錄都要跟著設定檔匯出」）。
    parts＝勾選的區塊（store.EXPORT_PARTS；None＝全部）；沒勾的不放進檔案。"""
    out = store.export_settings(include_keys, app_version, parts)
    if "glossary" in out["parts"]:
        out["glossary"] = load()
    if "usage" in out["parts"]:
        out["ai_usage"] = store.load_usage()
    return out


def import_settings(obj, parts=None):
    """只匯入勾選的區塊（None＝檔案裡有的全部）；校正檔與 API 紀錄是合併，不刪這台原有的。"""
    r = store.import_settings(obj, parts)
    if "glossary" in r["parts"] and isinstance(obj.get("glossary"), dict):
        r["notes"].append(f"校正檔：名詞 {merge(obj['glossary'])} 個")
    n = store.merge_usage(obj.get("ai_usage")) if "usage" in r["parts"] else 0
    if n:
        r["notes"].append(f"API 紀錄 {n} 筆")
    return r


def export_pack(app_version=""):
    """只有校正檔＋API 紀錄（不含設定與金鑰），給使用者回傳開發者用。"""
    u = store.load_usage()
    return {"format": PACK_FORMAT, "app_version": app_version, "exported_at": _now(), "glossary": load(),
            "ai_usage": {k: u.get(k) for k in ("calls", "days", "limit_hits") if k in u}}


def merge(other):
    """匯入設定檔帶來的名詞庫：名詞與誤讀聯集、紀錄依內容去重合併。回傳合併後名詞數。"""
    if not isinstance(other, dict):
        return 0
    g = load()
    for t in other.get("terms") or []:
        if isinstance(t, dict) and str(t.get("term") or "").strip():
            add_alias(g, t["term"])
            for a in t.get("aliases") or []:
                add_alias(g, t["term"], a)
            for f in t.get("fields") or []:
                add_alias(g, t["term"], "", f)
    for k in ("pending", "edits", "log"):
        have = {repr(sorted(x.items())) for x in g[k] if isinstance(x, dict)}
        g[k] += [x for x in other.get(k) or [] if isinstance(x, dict) and repr(sorted(x.items())) not in have]
    g["ignore"] = list(dict.fromkeys(g["ignore"] + [x for x in other.get("ignore") or [] if isinstance(x, str)]))
    for f, vals in (other.get("seen") or {}).items():
        if isinstance(vals, dict):
            b = g["seen"].setdefault(f, {})
            for v, n in vals.items():
                b[v] = max(b.get(v, 0), int(n or 0))
    save(g)
    return len(g["terms"])
