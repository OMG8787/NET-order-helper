"""更新（只在打包版 exe）：開啟時與之後每 5 分鐘在背景查 GitHub 最新 Release，有新版就在畫面上方提示；使用者按「現在更新」
才下載 zip、關掉程式換檔、再自動開啟。

使用者原話：「我希望發佈到github，然後當我有新版發布時，另一台裝置開啟後發現版號不對就自動更新成新版」；
2026-12-07 改：「不要自動更新使用者端的版本，要詢問是否更新，現在是我發布他就自動讓使用者那邊更新，這樣會造成困擾」。
- 只換程式檔；data\\（API Key、工作紀錄、範本、用量紀錄）完全不動。
- 連不上網路、GitHub 沒回應、找不到 zip：照常開啟舊版，不擋使用。
- Release 的 tag＝v1.2.0，附件＝NET製單助手-1.2.0.zip（release.py 產生，zip 內最外層是 NET製單助手\\ 資料夾）。
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from .version import UPDATE_REPO, VERSION

API = "https://api.github.com/repos/{repo}/releases/latest"


def parse_version(v):
    """「v1.2.10」→ (1, 2, 10)；看不懂的部分當 0。"""
    out = []
    for x in str(v or "").strip().lstrip("vV").split("."):
        digits = "".join(c for c in x if c.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out + [0] * (3 - len(out)))[:3]


def is_newer(remote, local=VERSION):
    return parse_version(remote) > parse_version(local)


def latest(repo=UPDATE_REPO, timeout=4):
    """GitHub 最新 Release：{"version", "zip", "notes"}；沒設定 repo、連不上或沒有 zip 就回 None。"""
    if not repo:
        return None
    req = urllib.request.Request(API.format(repo=repo), headers={"Accept": "application/vnd.github+json",
                                                                 "User-Agent": "NET-order-helper-updater"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            rel = json.load(r)
    except Exception:
        return None
    asset = next((a for a in rel.get("assets") or [] if str(a.get("name", "")).lower().endswith(".zip")), None)
    if not asset:
        return None
    return {"version": str(rel.get("tag_name", "")).lstrip("vV"), "zip": asset.get("browser_download_url"),
            "notes": rel.get("body") or ""}


def _download(url, dst, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "NET-order-helper-updater"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dst, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            if total:
                print(f"\r  下載中… {got * 100 // total}%", end="", flush=True)
    print()


def _new_root(folder):
    """解壓後含 exe 的那層資料夾（zip 最外層可能多一層 NET製單助手\\）。"""
    exes = list(Path(folder).rglob("*.exe"))
    exes = [e for e in exes if e.parent.name != "_internal"]
    return exes[0].parent if exes else None


def write_script(src, app_dir, exe_name, pid, script, cleanup):
    """換檔批次檔：等舊程式結束 → robocopy 覆蓋（排除 data）→ 重新開啟 → 刪暫存資料夾 cleanup 與自己。"""
    lines = [
        "@echo off", "chcp 65001 >nul", "echo 正在更新 NET 製單助手，請稍候…",
        ":wait",
        f'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul && (timeout /t 1 /nobreak >nul & goto wait)',
        f'robocopy "{src}" "{app_dir}" /E /XD data /NFL /NDL /NJH /NJS /NP >nul',
        f'start "" "{Path(app_dir) / exe_name}"',
        f'rmdir /s /q "{cleanup}"',
        '(goto) 2>nul & del "%~f0"',
    ]
    Path(script).write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")


# ---------- 更新時自動搬設定 ----------
# 使用者原話（2026-12-09）：「如果更新的時候應該先自動匯出設定檔(含KEY)，然後存在固定位置，然後更新完畢後自動將剛剛儲存的設定檔匯入，
# 並且刪除，這樣就可以直接轉移設定檔，並且沒有痕跡。」換檔本來就保留 data\\；這份是保險（含校正檔與 API 紀錄），匯入後立刻刪除。
MIGRATE_FILE = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "NET製單助手" / "update_settings.json"


def save_migration(path=None):
    from . import glossary
    path = Path(path or MIGRATE_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(glossary.export_settings(True, VERSION), ensure_ascii=False), encoding="utf-8")
    return path


def restore_migration(path=None):
    """開啟時：有更新前存的設定檔就匯入，不論成功與否都刪掉（不留金鑰在外面）。回傳匯入摘要；沒有檔案回 None。"""
    path = Path(path or MIGRATE_FILE)
    if not path.is_file():
        return None
    from . import glossary
    try:
        r = glossary.import_settings(json.loads(path.read_text(encoding="utf-8")))
        print(f"已自動匯入更新前的設定（{r.get('from', '')}，API Key {r.get('keys', 0)} 支）")
        return r
    except Exception as e:  # 壞檔不擋開啟；data\\ 本來就保留，設定不會不見
        print(f"更新前的設定檔沒有匯入：{e}")
        return {"error": str(e)}
    finally:
        path.unlink(missing_ok=True)
        try:
            path.parent.rmdir()  # 空了才刪得掉
        except OSError:
            pass


# 背景查到的新版：{"version", "zip", "notes"}；沒有新版（或不是打包版、連不上）＝空。畫面經 /api/update 讀
AVAILABLE = {}


# 使用者 2026-12-24：「我希望5分鐘掃一次，這樣我這邊臨時更新，遠端也可以抓到，最多延遲五分鐘」
# 這裡 4 分半＋畫面每 15 秒來問一次（core.js watchUpdate）＝5 分鐘內跳出來
CHECK_SECONDS = 270


def latest_tag(repo=UPDATE_REPO, timeout=10):
    """最新版號（看 releases/latest 網址轉到哪個 tag）；連不上回空字串。
    不用 API：API 沒登入每個 IP 每小時只能查 60 次，同公司多台電腦共用一個 IP，每 5 分鐘查會超過。"""
    if not repo:
        return ""
    req = urllib.request.Request(f"https://github.com/{repo}/releases/latest", method="HEAD",
                                 headers={"User-Agent": "NET-order-helper-updater"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            url = r.geturl()
    except Exception:
        return ""
    return url.rsplit("/tag/", 1)[1].lstrip("vV") if "/tag/" in url else ""


def check_once():
    """查一次：有比目前（和已記下的）更新的版本就記在 AVAILABLE（不下載）。"""
    tag = latest_tag()
    if not is_newer(tag) or tag == AVAILABLE.get("version"):
        return
    rel = latest()
    if not rel or not is_newer(rel["version"]):  # API 次數用完或還沒同步：檔名固定（release.py make_zip），直接組網址，只是沒有更新說明
        rel = {"version": tag, "zip": f"https://github.com/{UPDATE_REPO}/releases/download/v{tag}/NET-order-helper-{tag}.zip", "notes": ""}
    AVAILABLE.update(rel)
    print(f"有新版 {rel['version']}（目前 {VERSION}），更新後才能繼續使用。")


def check_in_background():
    """打包版開啟時呼叫：背景查 GitHub，之後每 CHECK_SECONDS 秒再查（不下載、不擋開啟）。"""
    if not getattr(sys, "frozen", False):
        return None

    def run():
        while True:
            try:
                check_once()
            except Exception as e:  # 查一次失敗不能讓之後都不查
                print(f"檢查新版失敗，稍後再查：{e}")
            time.sleep(CHECK_SECONDS)
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


def apply_update(rel=None):
    """使用者按了「現在更新」：下載、解壓、啟動換檔批次檔（等本程式結束才換檔、換完自動開新版）。
    成功回傳 True（呼叫端要結束程式）；失敗丟例外（畫面顯示原因，照常用目前版本）。"""
    rel = rel or dict(AVAILABLE)
    if not getattr(sys, "frozen", False) or not rel.get("zip"):
        raise RuntimeError("目前沒有可以更新的新版")
    print(f"更新到 {rel['version']}（目前 {VERSION}）…")
    tmp = Path(tempfile.mkdtemp(prefix="net_update_"))
    z = tmp / "update.zip"
    _download(rel["zip"], z)
    with zipfile.ZipFile(z) as f:
        f.extractall(tmp / "new")
    root = _new_root(tmp / "new")
    if root is None:
        raise RuntimeError("更新檔裡找不到程式")
    app_dir = Path(sys.executable).resolve().parent
    save_migration()  # 換檔前先把設定（含金鑰）匯出到固定位置，新版開啟時自動匯入並刪掉
    script =Path(tempfile.gettempdir()) / f"net_update_{os.getpid()}.bat"  # 放在暫存資料夾外，才刪得掉暫存資料夾
    write_script(root, app_dir, Path(sys.executable).name, os.getpid(), script, tmp)
    subprocess.Popen(["cmd", "/c", str(script)], creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    print("下載完成，程式會自動關閉並開啟新版。")
    return True
