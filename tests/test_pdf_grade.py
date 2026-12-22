"""通知單有「尺寸跳法」表時，尺寸表其他尺碼照 PDF 的差值推算；沒有才用設定頁跳碼表。
例：71-75104 BABY 荷葉緄花變化背心（2-90／3-100／4-110）。用 data/templates 的空白範本，不需要範例檔。"""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import calc, defaults, excel_fill, service  # noqa: E402

BLANK = ROOT / "data" / "templates" / "空白資料.xlsx"


def meas(part, original, values=None, grade=""):
    return {"part": part, "method": "", "original": original, "sample": "", "updated": "", "update_date": "",
            "note": "", "grade": grade, "size_values": [{"size": s, "value": v} for s, v in (values or [])]}


class TestRowChecks(unittest.TestCase):
    def test_shifted_column_rejected(self):
        """實測 71-75104 第 2 次：整排往左錯一欄（90 讀成 13 1/2，原樣是 13）→ 整列不用。"""
        m = meas("胸圍", "13", [("80", "13"), ("90", "13 1/2"), ("100", "13 1/2"), ("110", "14")])
        self.assertIn("對不上", calc.pdf_row_problem(m, ["90", "100", "110"], "90"))
        self.assertEqual(calc.size_grade(m, "胸圍", "110", "90", {"胸圍": "1/2"}, ["90", "100", "110"]), ("rule", "1/2"))

    def test_decreasing_rejected(self):
        m = meas("身長", "11 1/2", [("90", "11 1/2"), ("100", "12 1/2"), ("110", "12")])
        self.assertIn("變小", calc.pdf_row_problem(m, ["90", "100", "110"], "90"))

    def test_good_row(self):
        m = meas("身長", "11 1/2", [("90", "11 1/2"), ("100", "12 1/2"), ("110", "13 1/2")])
        self.assertEqual(calc.pdf_row_problem(m, ["90", "100", "110"], "90"), "")


class TestRotateMerge(unittest.TestCase):
    def test_rotate_pages(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            ps = []
            for i in range(3):
                p = Path(d) / f"p{i}.png"
                Image.new("RGB", (20, 40), "white").save(p)
                ps.append(str(p))
            job = {"pages": ps}
            got = service.rotate_pages(job, [{"page": "2", "rotate": "90"}, {"page": "3", "rotate": "180"},
                                             {"page": "1", "rotate": "0"}, {"page": "9", "rotate": "90"}])
            self.assertEqual(got, [1, 2])
            sizes = []
            for p in ps:
                with Image.open(p) as im:
                    sizes.append(im.size)
            self.assertEqual(sizes, [(20, 40), (40, 20), (20, 40)])

    def test_merge_size_values(self):
        data = {"measurements": [meas("胸圍", "13"), meas("肩帶全長", "5 1/2"), meas("肩帶全長", "8 1/2")]}
        again = {"measurements": [meas("胸圍", "", [("90", "13"), ("100", "13 1/2")]),
                                  meas("肩帶全長", "", [("90", "5 1/2")]), meas("肩帶全長", "", [("90", "8 1/2")]),
                                  meas("領寬", "", [])]}
        service.merge_size_values(data, again)
        ms = data["measurements"]
        self.assertEqual([len(m["size_values"]) for m in ms], [2, 1, 1])
        self.assertEqual(ms[2]["size_values"][0]["value"], "8 1/2")
        self.assertEqual(ms[0]["original"], "13")  # 原樣不被重讀蓋掉


class TestCalc(unittest.TestCase):
    def test_pdf_size_key(self):
        self.assertEqual([calc.pdf_size_key(x) for x in ("2-90", "3/100", "90cm", "M", " 4－110 ")],
                         ["90", "100", "90", "M", "110"])

    def test_priority(self):
        rules = {"胸圍": "1"}
        m = meas("胸圍", "13", [("2-90", "13"), ("3-100", "13 1/2"), ("4-110", "建議")])
        self.assertEqual(calc.size_grade(m, "胸圍", "100", "90", rules), ("pdf", 0.5))  # PDF 優先於跳碼表
        self.assertEqual(calc.size_grade(m, "胸圍", "110", "90", rules), ("text", "建議"))
        self.assertEqual(calc.size_grade(meas("胸圍", "13"), "胸圍", "100", "90", rules), ("rule", "1"))
        self.assertEqual(calc.size_grade(meas("胸圍", "13", grade="1/2"), "胸圍", "100", "90", rules), ("rule", "1/2"))
        # 帶 ± 的是容許誤差，不當跳碼（實測 Gemini 會把 ±1/4 放進 grade）
        self.assertEqual(calc.size_grade(meas("胸圍", "13", grade="±1/4"), "胸圍", "100", "90", rules), ("rule", "1"))

    def test_misread_value_falls_back(self):
        """實測 71-75104：AI 把 100 碼的 13 1/2 讀成旁邊的紅字 1/2 → 不採用，改用跳碼表並列為可疑。"""
        m = meas("胸圍", "13", [("90", "13"), ("3-100", "1/2"), ("4-110", "14")])
        self.assertEqual(calc.size_grade(m, "胸圍", "100", "90", {"胸圍": "1/2"}), ("rule", "1/2"))
        self.assertEqual(calc.size_grade(m, "胸圍", "110", "90", {}), ("pdf", 1.0))
        self.assertEqual(calc.pdf_suspects(m, ["90", "100", "110"], "90"), [("100", "1/2")])
        self.assertIsNone(calc.size_grade(meas("領寬", "5"), "領寬", "100", "90", {"胸圍": "1"}))

    def test_delta_expr(self):
        self.assertEqual([calc.delta_expr(x) for x in (0.5, -0.25, 0, 1.75)], ["+0.5", "-0.25", "", "+1.75"])


@unittest.skipUnless(BLANK.exists(), "data/templates/空白資料.xlsx 不在")
class TestFill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = defaults.default_settings()
        raw = {"style_no": "71-75104", "order_qty": "600", "base_size": "90",
               "sizes": [{"name": n, "ratio": "1", "struck": False} for n in ("90", "100", "110")],
               "colors": [{"code": "900", "name": "黑", "qty": "600", "ratio": "", "swatch": ""}],
               "measurements": [
                   meas("胸圍", "13", [("2-90", "13"), ("3-100", "13 1/2"), ("4-110", "14")]),
                   meas("前領深", "2 3/4", [("2-90", "2 1/2"), ("3-100", "2 3/4"), ("4-110", "2 3/4")]),
                   meas("肩帶全長", "5 1/2", [("2-90", "5 1/2"), ("3-100", "建議"), ("4-110", "建議")]),
                   meas("腰圍", "10"),       # PDF 沒跳法 → 用 BABY 跳碼表 1/2
                   meas("領內寬", "5"),      # 兩邊都沒有 → 只填基準碼並提醒
               ]}
        job = {"data": service.normalize(copy.deepcopy(raw), "baby", s), "review": {}, "crop_files": {}, "photos": []}
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / "out.xlsx"
            cls.rep = excel_fill.fill(BLANK, dst, job, s)
            wb = openpyxl.load_workbook(dst)
        cls.ws = wb[[n for n in wb.sheetnames if n.strip() == "尺寸表"][0]]
        cls.row = {cls.ws[f"A{r}"].value: r for r in range(7, 20) if cls.ws[f"A{r}"].value}

    def cells(self, part):
        r = self.row[part]
        return [self.ws[f"{c}{r}"].value for c in "BDF"], r

    def test_pdf_values_drive_formulas(self):
        v, r = self.cells("胸圍")
        self.assertEqual(v, ["13", f"=B{r}+0.5", f"=B{r}+1"])
        v, r = self.cells("前領深")  # PDF 基準碼 2 1/2 和原樣 2 3/4 對不上 → 整列不用 PDF（BABY 跳碼表也沒有 → 空）
        self.assertEqual(v, ["2 3/4", None, None])
        self.assertIn("前領深（基準碼 90", " ".join(self.rep.warnings))
        v, r = self.cells("肩帶全長")
        self.assertEqual(v, ["5 1/2", "建議", "建議"])

    def test_fallback_to_settings_rule(self):
        v, r = self.cells("腰圍")
        self.assertEqual(v, ["10", f"=B{r}+1/2", f"=D{r}+1/2"])

    def test_missing_warns(self):
        v, _ = self.cells("領內寬")
        self.assertEqual(v, ["5", None, None])
        w = " ".join(self.rep.warnings if hasattr(self.rep, "warnings") else [])
        self.assertIn("領內寬", w)
        self.assertNotIn("胸圍", w)


if __name__ == "__main__":
    unittest.main()
