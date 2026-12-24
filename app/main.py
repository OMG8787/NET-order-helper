"""啟動：開本機伺服器，用 Edge 的 App 視窗開啟畫面（沒有 Edge 就用預設瀏覽器）。"""
import os
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app.server import make_server
    from app import updater
    from app.version import CLOSED
else:
    from .server import make_server
    from . import updater
    from .version import CLOSED

EDGE = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]


def open_window(url):
    for exe in EDGE:
        if os.path.exists(exe):
            subprocess.Popen([exe, f"--app={url}", "--window-size=1500,950"])
            return
    webbrowser.open(url)


def _cleanup():
    """開程式時刪掉超過保留天數的工作紀錄（設定頁「工作紀錄保留天數」，預設 7 天）。"""
    if __package__ in (None, ""):
        from app import store
    else:
        from . import store
    gone = store.cleanup_jobs(store.load_settings().get("keep_days", 7))
    if gone:
        print(f"已刪除 {len(gone)} 筆超過保留天數的工作紀錄（輸出的 Excel 不受影響）")


def main():
    print(f"NET 製單助手 版本 {updater.VERSION}")
    updater.restore_migration()  # 剛更新完：匯入更新前自動存的設定並刪掉那個檔
    updater.check_in_background()  # 打包版：背景查新版，畫面上方詢問要不要更新（不自動更新）
    port = int(os.environ.get("NET_PORT", "8731"))
    try:
        srv = make_server(port, CLOSED)
    except OSError:
        srv = make_server(0, CLOSED)  # 埠被占用就換一個
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"NET 製單助手已啟動：{url}\n關閉這個黑色視窗就會結束程式。")
    if not CLOSED:  # 暫時關閉中不刪工作紀錄（使用者看不到、也沒機會處理）
        _cleanup()
    if "--no-window" not in sys.argv:
        threading.Timer(0.5, open_window, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def run():
    """入口：啟動時出錯就把原因寫進 data\啟動錯誤.txt，並停住黑色視窗，不會一閃就關。"""
    try:
        main()
    except Exception:
        import datetime
        import traceback
        msg = traceback.format_exc()
        base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
        log = base / "data" / "啟動錯誤.txt"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:
                f.write(f"===== {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{msg}\n")
        except OSError:
            log = None
        print("\n程式啟動失敗，錯誤內容：\n" + msg)
        if log:
            print(f"已存到：{log}（把這個檔案或這個畫面截圖給管理程式的人）")
        try:
            input("\n按 Enter 關閉…")
        except EOFError:
            pass
        sys.exit(1)


if __name__ == "__main__":
    run()
