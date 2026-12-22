"""評語範例與產樣問題（使用者 2026-12-15）：
「我希望增加一個評語範例的設定…可以新增多組設定…"第一格簡述情況，第二格寫範例內文"…上面有一個總範例…
AI讀取問題後統整所有句子+總範例，生成評語…用"、"分隔，例如"袖口太緊、領口太鬆、縫線外露"，然後AI根據這些單詞去找對應句子最後統整。」
只整理要送給 AI 的資料，不呼叫 AI（呼叫在 service.run_comments）。"""
import re


def split_issues(text):
    """產樣評語分頁的「產樣問題」：用「、」（或逗號、換行）分隔的簡述，例「袖口太緊、領口太鬆、縫線外露」。"""
    return [x.strip() for x in re.split(r"[、,，;；\n]+", str(text or "")) if x.strip()]


def comment_examples(settings, data):
    """設定頁「評語範例」送給 AI 的部分：總範例換好 {單號}{品名}{使用者}、各組「簡述→範例內文」。沒設定就不送。"""
    out = {}
    total = str(settings.get("comment_example") or "").strip()
    if total:
        for k, v in (("{單號}", data.get("style_no")), ("{品名}", data.get("product_name")), ("{使用者}", settings.get("sender"))):
            total = total.replace(k, str(v or ""))
        out["總範例"] = total
    ex = [{"簡述": str(e.get("key", "")).strip(), "範例內文": str(e.get("text", "")).strip()}
          for e in settings.get("comment_examples") or [] if isinstance(e, dict) and str(e.get("key", "")).strip()]
    if ex:
        out["評語範例（簡述→範例內文）"] = ex
    return out


NOTE_MARK = "【製單備註】"


def remarks_into_note(review, data):
    """辨識讀到的「通知單備註」寫進「我的檢查筆記」最上面（使用者 2026-12-15：「PDF讀取的時候順便把製單的備註寫到
    "我的檢查筆記裡面，這樣AI生成評語的時候可以一起加入原本備註」）。格式：【製單備註】一行＋每條一行，空一行再接使用者筆記。
    重讀時只換掉上次寫的那一段（到第一個空行為止），使用者自己寫的不動；沒有備註就把上次那段拿掉。"""
    note = str(review.get("note") or "")
    if note.startswith(NOTE_MARK):
        cut = note.find("\n\n")
        note = "" if cut < 0 else note[cut + 2:]
    lines = [str(x).strip() for x in data.get("remarks") or [] if str(x).strip()]
    block = "\n".join([NOTE_MARK] + lines) if lines else ""
    review["note"] = block + ("\n\n" if block and note else "") + note
    return review
