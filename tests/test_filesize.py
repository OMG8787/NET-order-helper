"""行數閘門：app\ 底下的程式檔不可超過 800 行（太大的檔每次修改都要整份讀，容易改壞也費 token）。
前端拆成多個一般 <script>，共用全域範圍：index.html 的載入順序要正確、頂層名稱不可重複。"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_LINES = 800
WEB = ROOT / "app" / "web"
MAIN_ORDER = ["core.js", "job.js", "comment.js", "actions.js", "settings.js", "glossary.js", "setmore.js", "help.js", "app.js"]


class TestFileSize(unittest.TestCase):
    def test_no_big_source_file(self):
        big = []
        for p in list((ROOT / "app").rglob("*.py")) + list(WEB.glob("*.js")):
            n = len(p.read_text(encoding="utf-8").splitlines())
            if n > MAX_LINES:
                big.append(f"{p.relative_to(ROOT)}：{n} 行")
        self.assertEqual(big, [], "超過 800 行，請照功能拆檔")

    def test_script_order(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        srcs = re.findall(r'<script src="/static/([^"]+)"', html)
        self.assertEqual([s for s in srcs if s in MAIN_ORDER], MAIN_ORDER)
        # 共用的小工具（imgedit／penguin／tour）要在主程式之前載入
        for lib in ("penguin.js", "tour.js", "imgedit.js"):
            self.assertLess(srcs.index(lib), srcs.index("core.js"), lib)
        for s in srcs:
            self.assertTrue((WEB / s).exists(), s)

    def test_no_duplicate_top_level_names(self):
        # 一般 <script> 之間重複宣告 const／let 會讓整頁壞掉
        seen = {}
        for name in MAIN_ORDER:
            for m in re.finditer(r"^(?:const|let|var|function|async function)\s+([A-Za-z_$][\w$]*)", (WEB / name).read_text(encoding="utf-8"), re.M):
                self.assertNotIn(m.group(1), seen, f"{m.group(1)} 在 {seen.get(m.group(1))} 和 {name} 都有宣告")
                seen[m.group(1)] = name


if __name__ == "__main__":
    unittest.main()
