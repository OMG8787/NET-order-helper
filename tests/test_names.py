"""常用工廠／業務清單比對、FM＝業務/使用者名稱（2026-12-07 使用者要求）。"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import openpyxl

from app import calc, excel_fill, service, store

ROOT = Path(__file__).resolve().parent.parent
FIX = json.loads((ROOT / "tests/fixtures/71-37-353.json").read_text(encoding="utf-8"))
EXPECTED = next(ROOT.glob("71-37-353_製單產樣尺寸表.xlsx"), None) or next((ROOT / "data/templates").glob("71-37-353_製單產樣尺寸表.xlsx"), None)
FACT = ["杰鑫", "佑明", "宏昌"]


class TestMatchName(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(calc.match_name("杰鑫", FACT), ("杰鑫", ""))
        self.assertEqual(calc.match_name("杰 鑫", FACT)[0], "杰鑫")
        self.assertEqual(calc.match_name("佑之明杰鑫", FACT)[0], "杰鑫")  # 舊工廠劃掉、後面寫新的：取最後出現的
        self.assertEqual(calc.match_name("杰森", FACT)[0], "杰鑫")  # 寫錯一個字
        self.assertEqual(calc.match_name("大發", FACT), ("大發", "讀到「大發」，不在常用清單裡，請確認"))
        self.assertEqual(calc.match_name("", FACT), ("", ""))
        self.assertEqual(calc.match_name("杰森", []), ("杰森", ""))  # 沒設清單＝照舊

    def test_tie_not_guessed(self):
        self.assertEqual(calc.match_name("大昌", ["大發", "宏昌"])[0], "大昌")  # 一樣像就不猜

    def test_apply_adds_doubt_once(self):
        s = {"factory_list": FACT, "sales_list": ["劉鈺宣"]}
        d = calc.apply_name_lists({"factory": "杰森", "sales": "鈺宣", "doubts": []}, s)
        self.assertEqual((d["factory"], d["sales"]), ("杰鑫", "劉鈺宣"))
        self.assertEqual([x["field"] for x in d["doubts"]], ["工廠", "業務"])
        calc.apply_name_lists(dict(d, factory="杰森"), s)  # 再整理一次（複檢會再 normalize）不重複加
        self.assertEqual(len(d["doubts"]), 2)

    def test_hint_goes_to_ai(self):
        s = dict(store.defaults.default_settings(), factory_list=["杰鑫"], sales_list=["劉鈺宣"])
        self.assertIn("杰鑫", service.type_hint(s, ""))
        self.assertIn("劉鈺宣", service.type_hint(s, "adult"))
        self.assertEqual(calc.names_hint(store.defaults.default_settings()), "")

    def test_fm_text(self):
        self.assertEqual(calc.fm_text({"sales": "劉鈺宣"}, {"sender": "蔡佳雯"}), "劉鈺宣/蔡佳雯")
        self.assertEqual(calc.fm_text({"sales": ""}, {"sender": "蔡佳雯"}), "蔡佳雯")
        self.assertEqual(calc.fm_text({"sales": "劉鈺宣"}, {"sender": ""}), "")


@unittest.skipUnless(EXPECTED, "沒有使用者成品 71-37-353")
class TestOrderHeaderMatchesUser(unittest.TestCase):
    """AI 讀到「鈺宣」（漏字）＋清單有「劉鈺宣」＋使用者名稱「蔡佳雯」→ TO／FM／廠商與使用者手工成品逐格相同。"""

    def test_to_fm_factory(self):
        tmp = Path(tempfile.mkdtemp())
        s = dict(store.defaults.default_settings(), output_dir=str(tmp), factory_list=["杰鑫"],
                 sales_list=["劉鈺宣"], sender="蔡佳雯")
        data = service.normalize(copy.deepcopy(FIX), None, s)
        self.assertEqual(data["sales"], "劉鈺宣")
        blank = tmp / "blank.xlsx"
        wb = openpyxl.load_workbook(EXPECTED)
        for c in ("B2", "E2", "H4"):
            excel_fill._clear(wb["製單"], c)
        wb.save(blank)
        out = tmp / "out.xlsx"
        excel_fill.fill(blank, out, {"data": data, "review": {}, "crop_files": {}, "photos": []}, s)
        got, exp = openpyxl.load_workbook(out)["製單"], openpyxl.load_workbook(EXPECTED)["製單"]
        self.assertEqual([got[c].value for c in ("B2", "E2", "H4")], [exp[c].value for c in ("B2", "E2", "H4")])

    def test_no_sender_keeps_template_fm(self):
        tmp = Path(tempfile.mkdtemp())
        s = dict(store.defaults.default_settings(), output_dir=str(tmp))
        out = tmp / "out.xlsx"
        excel_fill.fill(EXPECTED, out, {"data": service.normalize(copy.deepcopy(FIX), None, s), "review": {},
                                        "crop_files": {}, "photos": []}, s)
        self.assertEqual(openpyxl.load_workbook(out)["製單"]["E2"].value, "劉鈺宣/蔡佳雯")  # 範本原本的字


if __name__ == "__main__":
    unittest.main()
