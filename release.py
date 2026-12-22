"""發佈新版到 GitHub（其他電腦開啟時會自動更新）：

    py -3 release.py 1.2.0 "這版改了什麼"          → 改版號、打包、壓縮、上傳 Release
    py -3 release.py 1.2.0 "說明" --no-build       → 用現有的 dist（剛打包過）

需要：gh 已登入（gh auth status）、app/version.py 的 UPDATE_REPO 填好「擁有者/repo」。
repo 是公開的：zip 只放程式與手冊，整個 data\\ 都不放（範本含人名、廠商；settings.json 含 API Key），上傳前會再檢查一次。
更新時 data\\ 本來就不覆蓋，各電腦沿用自己的範本與設定。
"""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "NET製單助手"
DIST = ROOT / "dist" / NAME
VERSION_FILE = ROOT / "app" / "version.py"
FORBIDDEN = ("settings.json", "ai_usage.json", "model_quota.json")


def set_version(ver):
    s = VERSION_FILE.read_text(encoding="utf-8")
    s = re.sub(r'^VERSION = ".*"$', f'VERSION = "{ver}"', s, flags=re.M)
    VERSION_FILE.write_text(s, encoding="utf-8")


def repo():
    m = re.search(r'^UPDATE_REPO = "(.*)"$', VERSION_FILE.read_text(encoding="utf-8"), flags=re.M)
    return m.group(1) if m else ""


def keep(rel):
    """zip 要不要放這個檔：data\\ 整個不放（公開 repo）。"""
    return not (rel.parts and rel.parts[0] == "data")


def make_zip(ver):
    out = ROOT / "dist" / f"NET-order-helper-{ver}.zip"  # GitHub 會把中文檔名改掉，用英文
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(DIST.rglob("*")):
            rel = f.relative_to(DIST)
            if f.is_file() and keep(rel):
                z.write(f, Path(NAME) / rel)
    with zipfile.ZipFile(out) as z:  # 再檢查一次：不能帶金鑰與紀錄
        bad = [n for n in z.namelist() if n.rsplit("/", 1)[-1] in FORBIDDEN or f"{NAME}/data/" in n]
    if bad:
        out.unlink()
        sys.exit(f"zip 裡有不該上傳的檔：{bad}")
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 1 or not re.fullmatch(r"\d+\.\d+\.\d+", args[0]):
        sys.exit(__doc__)
    ver, notes = args[0], (args[1] if len(args) > 1 else "")
    if not repo():
        sys.exit("請先在 app/version.py 填 UPDATE_REPO（例：帳號/NET-order-helper）")
    set_version(ver)
    if "--no-build" not in sys.argv:
        subprocess.run([sys.executable, str(ROOT / "build.py")], check=True)
    z = make_zip(ver)
    print("已壓縮：", z)
    subprocess.run(["gh", "release", "create", f"v{ver}", str(z), "--repo", repo(), "--title", f"v{ver}",
                    "--notes", notes or f"NET 製單助手 {ver}"], check=True)
    print(f"已發佈 v{ver}：其他電腦下次開啟程式會自動更新。")


if __name__ == "__main__":
    main()
