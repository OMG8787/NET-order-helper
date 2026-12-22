"""Windows 選資料夾／選檔案視窗（設定頁「副料資料圖片路徑」用）。

使用者原話（2026-12-22）：「我可以點擊修改後，可以手動選擇資料夾、檔案，這樣電腦直接幫我判定路徑，因為現在是有大問題，
使用者不會使用導致無法卻調整路徑，一直抓不到，他不會打」
瀏覽器拿不到資料夾的完整路徑（安全限制），所以由本機伺服器開系統視窗（tkinter；Tk 8.6 在 Windows 用新式檔案總管視窗）。
伺服器只綁 127.0.0.1，視窗開在這台電腦上。一次只開一個（鎖住）。
"""
import threading
from pathlib import Path

_lock = threading.Lock()


def _start_dir(initial):
    p = Path(str(initial or "").strip())
    for c in (p, p.parent):
        try:
            if str(c) not in ("", ".") and c.is_dir():
                return str(c)
        except OSError:
            pass
    return ""


def _run(fn):
    """在這個執行緒建立隱藏的 Tk 視窗、開對話框、關掉；回傳選到的路徑（取消＝""）。"""
    import tkinter as tk
    if not _lock.acquire(blocking=False):
        raise RuntimeError("已經有一個選擇視窗開著，請先在那個視窗選好或取消")
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)  # 不然會開在程式視窗後面，看起來像沒反應
        try:
            return str(fn(root) or "")
        finally:
            root.destroy()
    finally:
        _lock.release()


def pick_folder(initial=""):
    from tkinter import filedialog
    out = _run(lambda root: filedialog.askdirectory(parent=root, title="選擇放副料圖片的資料夾",
                                                    initialdir=_start_dir(initial) or None, mustexist=True))
    return str(Path(out)) if out else ""  # tkinter 回傳斜線「/」，換成 Windows 寫法（網路芳鄰 \\電腦\資料夾 也對）


def pick_image(initial="", exts=()):
    from tkinter import filedialog
    pats = " ".join(f"*.{e}" for e in exts) or "*.*"
    out = _run(lambda root: filedialog.askopenfilename(parent=root, title="選資料夾裡任一張副料圖片",
                                                       initialdir=_start_dir(initial) or None,
                                                       filetypes=[("圖片", pats), ("所有檔案", "*.*")]))
    return str(Path(out)) if out else ""
