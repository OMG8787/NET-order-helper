"""打包成可攜版：py -3 build.py → dist\\NET製單助手\\（整個資料夾複製到別台電腦即可，不用裝 Python）。

只帶程式與範本，不帶這台電腦的 data\\settings.json（API Key）、工作紀錄與輸出檔。
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "NET製單助手"
DIST = ROOT / "dist" / NAME


def _running():
    """打包版還開著（任何位置的 NET製單助手.exe）：回傳程序數。"""
    r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {NAME}.exe", "/FO", "CSV", "/NH"],
                       capture_output=True, text=True, encoding="mbcs", errors="replace")
    return sum(1 for line in r.stdout.splitlines() if line.startswith(f'"{NAME}.exe"'))


def main():
    # 打包版開著時 PyInstaller 刪到一半就失敗，留下半個 dist（2026-12-07 實際發生：_internal\app 被刪、開著的畫面一重新整理就壞）
    if _running():
        sys.exit(f"請先關閉正在執行的「{NAME}」（右上角關閉或工作列結束）再打包，否則 dist 會被刪到一半。")
    # PyInstaller 會整個刪掉 dist\NET製單助手 重建；這台若用過打包版，裡面 data\ 有設定與金鑰，先搬走、打包完放回
    keep = ROOT / "build" / "_dist_data_keep"
    kept = (DIST / "data").exists()
    if kept:
        # 有檔案開在 Excel（~$ 鎖定檔）就先停：搬到一半刪不掉會留下半個 data（2026-12-07 實際發生，工作紀錄被刪後從備份補回）
        locked = [p for p in (DIST / "data").rglob("~$*")]
        if locked:
            sys.exit("請先關閉 Excel 裡開著的檔案再打包：" + "、".join(p.name[2:] for p in locked))
        shutil.rmtree(keep, ignore_errors=True)
        keep.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.move(str(DIST / "data"), str(keep))
        except OSError:
            shutil.copytree(keep, DIST / "data", dirs_exist_ok=True)  # move 會先完整複製再刪；刪到一半失敗就補回
            raise
    try:
        _build(attach_template=not kept)
    finally:
        if keep.exists():
            (DIST / "data").mkdir(parents=True, exist_ok=True)
            shutil.copytree(keep, DIST / "data", dirs_exist_ok=True)
            shutil.rmtree(keep, ignore_errors=True)
            print("已保留 dist 裡原本的 data（設定、金鑰、工作紀錄）")


def _build(attach_template=True):
    sep = ";"  # Windows 的 --add-data 分隔符號
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--name", NAME,
           "--add-data", f"{ROOT / 'app' / 'web'}{sep}app/web",
           "--add-data", f"{ROOT / 'app' / 'prompts'}{sep}app/prompts",
           "--collect-submodules", "google.genai",
           "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
           str(ROOT / "run_app.py")]
    subprocess.run(cmd, check=True)

    # 附上範本（目前設定的那份）。dist 已經有這台自己的 data（設定、範本）就不附：
    # 開發用的範本可能是填過資料的成品，塞進去會讓 dist 設定裡失效的舊範本路徑又生效、悄悄換掉使用者的範本
    # （2026-12-07 實際發生：輸出帶出 71-15-204 洋裝的舊照片）。發佈的 zip 本來就不含 data，不受影響。
    sys.path.insert(0, str(ROOT))
    from app import store
    tpl = store.load_settings().get("template_path")
    if not attach_template:
        print("dist 已有這台的 data，不附開發用的範本")
    elif tpl and Path(tpl).exists():
        (DIST / "data" / "templates").mkdir(parents=True, exist_ok=True)
        shutil.copy2(tpl, DIST / "data" / "templates" / Path(tpl).name)
        print("已附上範本：", Path(tpl).name)
    else:
        print("注意：沒有附範本，對方第一次使用要自己拖入 .xlsx")
    shutil.copy2(ROOT / "使用說明.txt", DIST / "使用說明.txt")
    # 操作手冊放在最外層，不開程式也能用瀏覽器看
    shutil.copy2(ROOT / "app" / "web" / "manual.html", DIST / "操作手冊.html")
    shutil.copytree(ROOT / "app" / "web" / "manual", DIST / "manual", dirs_exist_ok=True)
    print("完成：", DIST)


if __name__ == "__main__":
    main()
