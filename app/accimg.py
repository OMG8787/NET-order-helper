"""副料資料圖片路徑：副料欄位的值（例：價格卡 F002）＝圖片檔名，到設定的資料夾找同名圖片放進副料圖片。

使用者原話（2026-12-15）：「設定區新增功能區塊"副料資料圖片路徑"，設置路徑然後去讀取該路徑下方讀取到相同檔名圖片，
如圖二"F002"就去找，然後副檔名可以設置，PNG/JPG等皆可{可以新增副檔名}，然後可以新增路徑區塊，例如可能價格卡是一個資料夾，
主標又是另一個資料夾…當他看到價格卡是讀取到F002就會直接去D/ABC/價格卡/F002.jpg拿出來，然後前端可以雙擊放大確認是否有錯，
錯誤可以刪改。沒設定的話就預設留空。」

設定：acc_img_dirs＝[{key: 副料欄位, dir: 資料夾}]（同一欄位可多個，依序找）、acc_img_exts＝副檔名清單（依序找）。
找到的圖複製到工作資料夾 blocks，標 auto（＝依路徑找到的）；值改了就換掉上次依路徑找到的那張，使用者自己放的圖不動。
"""
import datetime as dt
import difflib
import re
import os
import shutil
import unicodedata
from pathlib import Path

from . import defaults, store

BAD = re.compile(r'[\\/:*?"<>|]')  # 檔名不能有的字（也擋住「..\」之類跑到別的資料夾）


def exts(settings):
    out = []
    for e in settings.get("acc_img_exts") or []:
        e = str(e or "").strip().lstrip(".").lower()
        if e and not BAD.search(e) and e not in out:
            out.append(e)
    return out or list(defaults.default_settings()["acc_img_exts"])


def dirs(settings, key):
    return [str(r.get("dir") or "").strip() for r in settings.get("acc_img_dirs") or []
            if isinstance(r, dict) and r.get("key") == key and str(r.get("dir") or "").strip()]


def names(value):
    """要找的檔名：整格（例「F002」）；有括號說明的再試括號前那段（例「CL-283(白)」→「CL-283」）。"""
    v = str(value or "").strip()
    out = []
    for n in (v, re.split(r"[(（]", v)[0].strip()):
        if n and n not in out and not BAD.search(n) and n not in (".", ".."):
            out.append(n)
    return out


def codes(value):
    """整格對不到時，拆出裡面的編號一個一個找（使用者 2026-12-22 截圖：主標「吊折標 CL-283/CL-293」整格找不到）：
    用 / ， ; 、 空白 ＋ & 分開、括號內說明拿掉，留有數字的那幾段（#201 這類色號不算）。"""
    v = re.sub(r"[(（][^)）]*[)）]?", " ", str(value or ""))
    out = []
    for t in re.split(r"[/／,，;；、\s+＋&＆]+", v):
        t = t.strip()
        if len(t) >= 2 and re.search(r"\d", t) and not t.startswith(("#", "＃")) and not BAD.search(t) and t not in out:
            out.append(t)
    return out


DASH = re.compile(r"[‐‑‒–—―－﹣−]")


def norm(name):
    """比對用：全形轉半形、各種破折號當 -、去空白、不分大小寫（Windows 檔名本來就不分）。"""
    return re.sub(r"\s+", "", DASH.sub("-", unicodedata.normalize("NFKC", str(name)))).upper()


def _code_part(stem):
    """檔名去掉說明，只留開頭的編號：「CL-283吊摺標」「CL-281平標」（使用者 2026-12-22 公檔\\主標&價卡\\女裝 的實際檔名，
    說明直接接在編號後面）、「N-701-A18(棉麻素材)」「F002 女裝」「F002_1」→ 開頭連續的英數字與 -（CL-2830 仍是 CL-2830）。
    開頭不是英數字的檔名就切在括號、空白、底線前。"""
    t = DASH.sub("-", unicodedata.normalize("NFKC", stem.strip()))
    m = re.match(r"[A-Za-z0-9]+(?:[-.][A-Za-z0-9]+)*", t)
    return m.group(0) if m else re.split(r"[(（\[【\s_]", t)[0]


SUB_DEPTH = 2     # 第一層找不到時，往下找幾層子資料夾（使用者 2026-12-22 反映一直抓不到：圖常放在子資料夾）
SUB_MAX_DIRS = 300  # 子資料夾最多看幾個（網路芳鄰很大時不要卡住）


# 同一次找圖（attach／find／check_dir 開頭清掉）內共用：資料夾在不在、子資料夾清單、每個資料夾的檔名索引。
# 網路芳鄰列一次就好；每次重新開始就清掉，剛放進的圖、剛連上的資料夾馬上看得到。
_INDEX = {}

DIR_TIMEOUT = 8  # 網路芳鄰的電腦沒開／沒連上時，Windows 要等很久才回「不存在」；最多等這麼久


def _is_dir(base, timeout=None):
    """資料夾在不在：True／False；等太久回 None（網路芳鄰沒回應）。在另一個執行緒查，逾時就不等它。"""
    import threading
    key = ("dir", str(base).lower())
    if key in _INDEX:  # 同一次找圖內已查過（連不到的網路資料夾不要每個欄位都再等 8 秒）
        return _INDEX[key]
    box = {}

    def run():
        try:
            box["v"] = base.is_dir()
        except OSError:
            box["v"] = False
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(DIR_TIMEOUT if timeout is None else timeout)
    _INDEX[key] = box.get("v")
    return box.get("v")


def _entry_is(e, want_dir):
    try:
        return e.is_dir() if want_dir else e.is_file()
    except OSError:
        return False


def _subdirs(base):
    """base 底下 SUB_DEPTH 層內的子資料夾（廣度優先、名稱排序；打不開的略過）。同一次找圖內只列一次。"""
    key = ("sub", str(base).lower())
    if key in _INDEX:
        return _INDEX[key]
    out, level = [], [base]
    _INDEX[key] = out
    for _ in range(SUB_DEPTH):
        nxt = []
        for d in level:
            try:  # scandir：資料夾清單裡就有「是不是資料夾」，網路芳鄰不用每個再問一次
                with os.scandir(d) as it:
                    kids = sorted((Path(e.path) for e in it if _entry_is(e, True)), key=lambda c: c.name.lower())
            except OSError:
                continue
            for c in kids:
                if len(out) >= SUB_MAX_DIRS:
                    return out
                out.append(c)
                nxt.append(c)
        level = nxt
    return out




def _index(folder, settings):
    ex = exts(settings)
    key = str(folder).lower()
    hit = _INDEX.get(key)
    if hit and hit[0] == ex:
        return hit[1], hit[2]
    full, part = {}, {}
    try:
        with os.scandir(folder) as it:
            files = [Path(e.path) for e in it if Path(e.name).suffix.lstrip(".").lower() in ex and _entry_is(e, False)]
    except OSError:
        files = []
    # 同一個編號有好幾張（例 CL-283.png 與 CL-283吊摺標.jpg）：完全同名優先，再來副檔名照設定的順序、檔名排序
    files.sort(key=lambda c: (ex.index(c.suffix.lstrip(".").lower()), c.name.lower()))
    for c in files:
        full.setdefault(norm(c.stem), c)
        part.setdefault(norm(_code_part(c.stem)), c)
    _INDEX[key] = (ex, full, part)
    return full, part


def _find_in(folder, settings, value):
    """先找完全同名（例 F002.jpg），再找檔名去掉說明後同名的（例 F002(女裝).jpg、F002 價卡.png）。"""
    full, part = _index(folder, settings)
    for table in (full, part):
        for n in names(value):
            p = table.get(norm(n))
            if p:
                return p
    return None


def _folders(settings, key):
    """要找的資料夾依序：每個設定的資料夾本身，再來它們的子資料夾（最多 SUB_DEPTH 層）。"""
    bases = [Path(d) for d in dirs(settings, key)]
    bases = [b for b in bases if _is_dir(b)]  # 沒回應的網路資料夾跳過，不讓辨識卡住
    yield from bases
    for b in bases:
        yield from _subdirs(b)


def find(settings, key, value):
    """依序找每個資料夾：先找資料夾本身，找不到再找它的子資料夾（最多 SUB_DEPTH 層）。"""
    _INDEX.clear()
    folders = list(_folders(settings, key))
    for f in folders:
        hit = _find_in(f, settings, value)
        if hit:
            return hit
    return None


def find_all(settings, key, value):
    """整格找得到＝那一張；找不到就拆出編號（codes）各找一張（例「吊折標 CL-283/CL-293」→ CL-283、CL-293 兩張）。
    回傳 (找到的圖, 沒找到的編號)：只找到一部分時要告訴使用者缺哪個（不然只看到一張會以為都好了）。"""
    folders = list(_folders(settings, key))
    hit = next((h for f in folders if (h := _find_in(f, settings, value))), None)
    if hit:
        return [hit], []
    out, lost = [], []
    for v in codes(value):
        hit = next((h for f in folders if (h := _find_in(f, settings, v))), None)
        if not hit:
            lost.append(v)
        elif hit not in out:
            out.append(hit)
    return out, lost


def similar(settings, key, value, n=3):
    """找不到時給使用者看：資料夾裡檔名最像的幾個（例 F02、F002-B），方便看出是檔名不一樣還是真的沒有圖。"""
    stems = {}
    for f in _folders(settings, key):
        full, _ = _index(f, settings)
        for p in full.values():
            stems.setdefault(norm(_code_part(p.stem)), p.stem)
    out = []
    for v in names(value)[-1:] + codes(value):
        for k in difflib.get_close_matches(norm(v), list(stems), n=n, cutoff=0.6):
            if stems[k] not in out:
                out.append(stems[k])
    return out[:n]


def check_dir(folder, settings):
    """設定頁每一列下面的提示：這台電腦打不打得開這個資料夾、裡面有幾張符合副檔名的圖片（含子資料夾，大約）。"""
    d = str(folder or "").strip()
    if not d:
        return {"ok": False, "msg": "還沒選資料夾"}
    base = Path(d)
    _INDEX.clear()
    there = _is_dir(base)
    if there is None:
        return {"ok": False, "msg": f"等了 {DIR_TIMEOUT} 秒沒有回應（放資料夾的電腦沒開、這台沒連上公司網路，或路徑打錯）"}
    if not there:
        why = "這是檔案，不是資料夾" if base.is_file() else "這台電腦打不開這個資料夾（路徑打錯、網路磁碟沒連上或沒有權限）"
        return {"ok": False, "msg": why}
    ex = set(exts(settings))
    def count(folder):
        try:
            return sum(1 for c in folder.iterdir() if c.suffix.lstrip(".").lower() in ex and c.is_file())
        except OSError:
            return 0
    top = count(base)
    subs = _subdirs(base)
    sub = sum(count(c) for c in subs)
    sample = ""
    try:
        sample = next((c.stem for c in sorted(base.iterdir()) if c.suffix.lstrip(".").lower() in ex), "")
    except OSError:
        pass
    if not top and not sub:
        return {"ok": False, "msg": f"資料夾打得開，但裡面沒有 {'、'.join(exts(settings))} 圖片（檢查副檔名）"}
    msg = f"找得到，有 {top} 張圖片" + (f"，子資料夾另有 {sub} 張" if sub else "") + (f"（例：{sample}）" if sample else "")
    return {"ok": True, "msg": msg, "count": top, "sub": sub}


def attach(job, settings, keys=None, force=False):
    """依副料欄位的值找圖片。回傳給紀錄／畫面的說明（沒設定資料夾的欄位不動、不說）。
    force＝值沒變也重找（畫面「依路徑找圖片」：使用者可能剛把圖放進資料夾）。"""
    rev = job.setdefault("review", {})
    imgs = rev.setdefault("acc_images", {})
    miss = rev.setdefault("acc_img_miss", {})  # 上次找不到的值：沒變就不重複寫紀錄
    notes = []
    _INDEX.clear()
    for key in keys or defaults.ACC_IMG_KEYS:
        if key not in defaults.ACC_IMG_KEYS or not dirs(settings, key):
            continue
        label = defaults.ACC_LABELS[key]
        val = str(job["data"].get(key) or "").strip()
        items = list(imgs.get(key) or [])
        auto = [it for it in items if it.get("auto")]
        if not force and auto and auto[0].get("for") == val and Path(auto[0].get("image") or "").is_file():
            continue  # 這個值已經找過、圖還在
        if not force and not auto and val and miss.get(key) == val:
            continue
        keep = [it for it in items if not it.get("auto")]
        hits, lost = find_all(settings, key, val) if val else ([], [])
        if hits:
            blocks = store.job_dir(job["id"]) / "blocks"
            blocks.mkdir(parents=True, exist_ok=True)
            for i, hit in enumerate(hits):
                dst = blocks / f"{dt.datetime.now():%H%M%S%f}_{i}_{hit.name}"  # 加序號：兩張同檔名（不同資料夾）不會互蓋
                shutil.copyfile(hit, dst)
                keep.insert(i, {"image": str(dst), "width": 220, "cell": "", "auto": True, "for": val, "src": str(hit)})
            miss.pop(key, None)
            notes.append(f"{label} {val} → " + "、".join(str(h) for h in hits) + "".join(
                f"；{c} 在設定的資料夾找不到圖片" + (f"（檔名相近的：{'、'.join(near)}）" if (near := similar(settings, key, c)) else "")
                for c in lost))
        elif val and not any(_is_dir(Path(d)) for d in dirs(settings, key)):
            miss[key] = val  # 設定的資料夾一個都連不到：說清楚是連不到，不是沒有圖
            notes.append(f"{label}「{val}」找不到圖片：設定的資料夾連不到（{'、'.join(dirs(settings, key))}；"
                         "放資料夾的電腦沒開、這台沒連上公司網路，或路徑改了）")
        elif val:
            miss[key] = val
            near = similar(settings, key, val)
            notes.append(f"{label}「{val}」在設定的資料夾找不到圖片（副檔名：{'、'.join(exts(settings))}）"
                         + (f"；資料夾裡檔名相近的：{'、'.join(near)}" if near else ""))
        else:
            miss.pop(key, None)
        imgs[key] = keep
    return notes
