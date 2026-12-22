"""一次跑全部畫面走查（tests/ui/ui_*.py）：同時跑（各用不同埠）、每支最多 300 秒、沒跑出結果的自動重試一次，最後列總表。

用法：py -3 tests/ui/run_ui.py [只跑名稱含這些字的]   例：py -3 tests/ui/run_ui.py imgedit
需要 Microsoft Edge（無頭模式）與 websockets 套件。截圖存到暫存資料夾（每次印出位置）。
不在 unittest discover 裡（檔名不是 test_*），因為要開瀏覽器、比較慢。
"""
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMIT = 300


def run(path, shots):
    first = ""
    for attempt in (1, 2):
        t0 = time.time()
        try:
            p = subprocess.run([sys.executable, "-u", str(path), str(shots / path.stem)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=LIMIT, cwd=HERE.parents[1])
            out = p.stdout + p.stderr
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            out += f"\n（超過 {LIMIT} 秒）"
        m = re.search(r"(\d+)/(\d+) 通過", out)
        if m and (attempt == 2 or m.group(1) == m.group(2)):
            return path.stem, int(m.group(1)), int(m.group(2)), round(time.time() - t0), attempt, first + out
        # 第一次沒過：留下失敗的那幾行（重試過了也要看得到，偶發的問題才查得出來）
        first = "第一次：" + " / ".join([l for l in out.splitlines() if l.startswith("FAIL")] or out.strip().splitlines()[-3:]) + "\n"
    return path.stem, 0, 0, round(time.time() - t0), attempt, first + out


def cleanup():
    """關掉之前走查逾時沒收掉的無頭 Edge（只認 --headless=new 加 93xx 除錯埠，就是這些走查開的）；
    不關的話它會佔住除錯埠，下一次走查會連到舊頁面。"""
    if sys.platform != "win32":
        return
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -match '--headless=new' "
          "-and $_.CommandLine -match '--remote-debugging-port=93\\d\\d' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=60)


def main():
    cleanup()
    keys = sys.argv[1:]
    files = [f for f in sorted(HERE.glob("ui_*.py")) if not keys or any(k in f.stem for k in keys)]
    shots = Path(tempfile.mkdtemp(prefix="net_ui_"))
    t0 = time.time()
    with ThreadPoolExecutor(len(files)) as ex:
        res = list(ex.map(lambda f: run(f, shots), files))
    cleanup()
    bad = 0
    for name, ok, total, sec, attempt, out in res:
        flag = "OK " if total and ok == total else "NG "
        bad += flag == "NG "
        print(f"{flag}{name:16s} {ok}/{total}  {sec} 秒" + ("（重試後）" if attempt == 2 else ""))
        if attempt == 2 and out.startswith("第一次："):
            print("    " + out.splitlines()[0][:400])
        if flag == "NG ":
            fails = [l for l in out.splitlines() if l.startswith("FAIL")] or out.strip().splitlines()[-8:]
            print("    " + "\n    ".join(fails))
    print(f"共 {len(res)} 支，{bad} 支沒過；總共 {round(time.time() - t0)} 秒；截圖：{shots}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
