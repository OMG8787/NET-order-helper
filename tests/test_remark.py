"""2026-12-15 使用者四項需求：評語範例（產樣問題→範例句→總範例→注意事項，AI 整理問題寫回檢查筆記）、
長褲／短褲跳碼表（含「幾碼後改跳」）與品名自動換尺碼類型。用假的 AI（不連網、不花費），資料寫到暫存資料夾。"""
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import ai, calc, defaults, service, store  # noqa: E402
from test_verify import BASE, TempStore  # noqa: E402


class TestCommentExamples(TempStore):
    def capture(self, reply):
        self.sent = []

        def f(key, model, system, text, imgs, schema, name):
            self.sent.append((name, text))
            return json.dumps(reply), {"usage": {"input": 10, "output": 5, "total": 15}, "rate": {}}
        ai._gemini = f

    def test_issues_and_examples_reach_ai_and_results_land(self):
        # 使用者原話例子：「袖口太緊」「此款袖口太緊導致......」、總範例「您好我是XXX這款{單號}衣服領口皺褶以及袖口太緊......」
        store.save_settings({"sender": "小王", "comment_example": "您好我是{使用者}，這款{單號}衣服領口皺褶以及袖口太緊……",
                             "comment_examples": [{"key": "袖口太緊", "text": "此款袖口太緊導致手不好穿過"},
                                                  {"key": "縫線外露", "text": "此款縫線外露，大貨請包光"}]})
        job = self.job(BASE)
        job["review"]["note"] = "舊筆記：帽沿不直"
        job["review"]["issues"] = "袖口太緊、領口太鬆、縫線外露"
        store.save_job(job)
        self.capture({"issues": ["袖口太緊", "領口太鬆", "縫線外露", "帽沿不直"], "improve": ["*袖口請放鬆"],
                      "notice": ["您好我是小王，這款 71-37-353 有以下問題：", "*此款袖口太緊導致手不好穿過"]})
        out = service.run_comments(job["id"])
        name, text = self.sent[0]
        self.assertEqual(name, "comments")
        self.assertIn('"產樣問題（使用者填）": [\n  "袖口太緊",', text)
        self.assertIn("您好我是小王，這款" + BASE["style_no"], text)  # {使用者}{單號} 已換好
        self.assertIn("此款縫線外露，大貨請包光", text)
        self.assertIn("問題整理（程式附加）", text)
        self.assertIn("有「總範例」時", text)
        self.assertIn("舊筆記：帽沿不直", text)  # 原本的筆記也送給 AI 整理
        self.assertEqual(out["review"]["note"], "袖口太緊\n領口太鬆\n縫線外露\n帽沿不直")  # AI 整理的問題寫回檢查筆記
        self.assertEqual(out["review"]["notice"][1], "*此款袖口太緊導致手不好穿過")  # 評語進注意事項
        self.assertEqual(out["review"]["issues"], "袖口太緊、領口太鬆、縫線外露")  # 使用者填的問題不動

    def test_no_examples_keeps_old_behavior(self):
        job = self.job(BASE)
        job["review"]["note"] = "使用者筆記"
        store.save_job(job)
        self.capture({"improve": ["*a"], "notice": ["*b"]})  # 舊版 AI 回覆沒有 issues
        out = service.run_comments(job["id"])
        text = self.sent[0][1]
        self.assertNotIn("評語範例（簡述", text)
        self.assertNotIn("有「總範例」時", text)
        self.assertEqual(out["review"]["note"], "使用者筆記")  # 沒整理出問題就不動筆記
        self.assertEqual(out["review"]["notice"], ["*b"])

    def test_background_edits_kept_when_comment_lands(self):
        # 使用者 2026-12-15：撰寫評語可「移動到背景運作」繼續改別的地方 → AI 回來時不可用開始時的舊資料蓋掉期間存的修改
        job = self.job(BASE)
        jid = job["id"]

        def f(key, model, system, text, imgs, schema, name):
            j = store.load_job(jid)  # 等 AI 的時候，畫面存了別的分頁的修改
            j["data"]["factory"] = "背景期間改的工廠"
            j["review"]["deviations"] = {"胸寬": "+1/4"}
            store.save_job(j)
            return json.dumps({"issues": ["袖口太緊"], "improve": ["*袖口放鬆"], "notice": ["*評語"]}), {"usage": {"total": 3}}
        ai._gemini = f
        out = service.run_comments(jid)
        self.assertEqual(out["data"]["factory"], "背景期間改的工廠")
        self.assertEqual(out["review"]["deviations"], {"胸寬": "+1/4"})
        self.assertEqual((out["review"]["note"], out["review"]["notice"]), ("袖口太緊", ["*評語"]))
        self.assertEqual(store.load_job(jid)["data"]["factory"], "背景期間改的工廠")  # 存檔也是合併後的
        self.assertIn("AI 回應", out["log"][-2])  # 紀錄寫每次 AI 回應幾秒（查「為何讀這麼久」）
        self.assertIsNotNone(out["ai_calls"][-1]["sec"])

    def test_split_issues(self):
        self.assertEqual(service.split_issues("袖口太緊、領口太鬆，縫線外露\n 帽沿不直 、"), ["袖口太緊", "領口太鬆", "縫線外露", "帽沿不直"])
        self.assertEqual(service.split_issues(None), [])


class TestRemarksIntoNote(TempStore):
    """使用者 2026-12-15：「PDF讀取的時候順便把製單的備註寫到"我的檢查筆記裡面，這樣AI生成評語的時候可以一起加入原本備註」"""

    def test_block_on_top_and_replaced_on_reread(self):
        from app.remark import remarks_into_note
        r = {"note": ""}
        remarks_into_note(r, {"remarks": ["大貨請剪線頭", " ", "洗標車左側"]})
        self.assertEqual(r["note"], "【製單備註】\n大貨請剪線頭\n洗標車左側")
        r["note"] += "\n\n袖口太緊（我自己寫的）"
        remarks_into_note(r, {"remarks": ["大貨請剪線頭"]})  # 重讀：只換備註那段
        self.assertEqual(r["note"], "【製單備註】\n大貨請剪線頭\n\n袖口太緊（我自己寫的）")
        remarks_into_note(r, {"remarks": []})  # 沒有備註：拿掉那段，自己寫的留著
        self.assertEqual(r["note"], "袖口太緊（我自己寫的）")
        remarks_into_note(r, {"remarks": ["新備註"]})
        self.assertEqual(r["note"], "【製單備註】\n新備註\n\n袖口太緊（我自己寫的）")

    def test_extract_writes_remarks_into_note(self):
        data = copy.deepcopy(BASE)
        data["remarks"] = ["大貨請剪線頭", "洗標車左側"]
        self.fake([data])
        job = self.job()
        out = service.run_extract(job["id"])
        self.assertEqual(out["review"]["note"], "【製單備註】\n大貨請剪線頭\n洗標車左側")
        self.assertEqual(store.load_job(job["id"])["review"]["note"], out["review"]["note"])


class TestPantsGrading(unittest.TestCase):
    def test_conditional_grade(self):
        # 使用者 2026-12-15：「長褲臀圍 如果尺寸有到XL 長褲的XL碼臀圍要改跳3/4"」「短褲外長如果有到 XXL XXL要改跳1/4"」
        self.assertEqual(calc.grade_parts("1（XL起3/4）"), ("1", [("from", "XL", "3/4")]))
        self.assertEqual(calc.grade_parts("1/2(XXL起改跳1/4)"), ("1/2", [("from", "XXL", "1/4")]))
        self.assertEqual(calc.grade_parts("不跳"), ("0", []))
        sizes = ["S", "M", "L", "XL", "XXL"]
        got = {s: calc.size_grade({}, "臀圍", s, "M", {"臀圍": "1（XL起3/4）"}, sizes) for s in sizes if s != "M"}
        self.assertEqual(got, {"S": ("rule", "1"), "L": ("rule", "1"), "XL": ("rule", "3/4"), "XXL": ("rule", "3/4")})
        got = {s: calc.size_grade({}, "外長", s, "M", {"外長": "1/2（XXL起1/4）"}, sizes) for s in sizes if s != "M"}
        self.assertEqual(got, {"S": ("rule", "1/2"), "L": ("rule", "1/2"), "XL": ("rule", "1/2"), "XXL": ("rule", "1/4")})
        # 尺碼沒到 XL：只用前面的 1；基準碼在 XL 以上時往下跳的 XL→L 那一跳也改
        self.assertEqual(calc.size_grade({}, "臀圍", "L", "M", {"臀圍": "1（XL起3/4）"}, ["S", "M", "L"]), ("rule", "1"))
        self.assertEqual(calc.size_grade({}, "臀圍", "L", "XL", {"臀圍": "1（XL起3/4）"}, sizes), ("rule", "3/4"))
        self.assertEqual(calc.size_grade({}, "腰頭寬", "L", "M", {"腰頭寬": "不跳"}, ["S", "M", "L"]), ("rule", "0"))

    def test_numeric_after_syntax_still_works(self):
        # 自訂跳碼表仍可寫「36碼後」：數字尺碼 36→38 起改跳
        self.assertEqual(calc.grade_parts('1"(36碼後跳3/4")'), ("1", [("after", 36.0, "3/4")]))
        sizes = ["30", "32", "34", "36", "38", "40"]
        got = {s: calc.size_grade({}, "臀圍", s, "34", {"臀圍": "1（36碼後3/4）"}, sizes) for s in sizes if s != "34"}
        self.assertEqual(got, {"30": ("rule", "1"), "32": ("rule", "1"), "36": ("rule", "1"), "38": ("rule", "3/4"),
                               "40": ("rule", "3/4")})

    def test_default_pants_tables_from_user_image(self):
        st = defaults.SIZE_TYPES
        self.assertEqual((st["pants"]["label"], st["shorts"]["label"]), ("長褲", "短褲"))
        self.assertEqual(st["pants"]["grade_rules"]["臀圍"], "1（XL起3/4）")
        self.assertEqual(st["pants"]["grade_rules"]["腰圍"], "1")  # 「36碼後跳3/4」被劃掉
        self.assertEqual(st["shorts"]["grade_rules"]["外長"], "1/2（XXL起1/4）")
        self.assertEqual(st["shorts"]["grade_rules"]["褲口"], "1/2")
        self.assertEqual(st["pants"]["grade_rules"]["褲口"], "1/2（XL起1/4）")
        self.assertNotIn("膝圍", st["shorts"]["grade_rules"])  # 短褲膝圍那格是空的
        self.assertEqual(calc.find_grade("腰帶寬", st["pants"]["grade_rules"]), "不跳")  # 取最長的關鍵字
        self.assertEqual(calc.find_grade("腰帶", st["pants"]["grade_rules"]), "2")

    def test_match_size_type(self):
        s = {"size_types": copy.deepcopy(defaults.SIZE_TYPES)}
        self.assertEqual(calc.match_size_type(s, "短褲WF"), "shorts")
        self.assertEqual(calc.match_size_type(s, "女長褲"), "pants")
        self.assertIsNone(calc.match_size_type(s, "短袖上衣"))


class TestAutoSizeType(TempStore):
    def test_old_settings_get_pants_types(self):
        store._write(store.SETTINGS_FILE, {"size_types": {"adult": copy.deepcopy(defaults.SIZE_TYPES["adult"])}})
        s = store.load_settings()
        self.assertIn("pants", s["size_types"])
        self.assertEqual(s["size_types"]["adult"]["match"], [])

    def test_switch_once_from_adult_only(self):
        s = store.load_settings()
        job = {"data": {"size_type": "", "product_name": "短褲WF"}, "log": []}
        self.assertIn("短褲", service.auto_size_type(job, s))
        self.assertEqual(job["data"]["size_type"], "shorts")
        job["data"]["size_type"] = "adult"  # 使用者手動改回大人，再辨識一次不會又被換掉
        self.assertIsNone(service.auto_size_type(job, s))
        kid = {"data": {"size_type": "kid", "product_name": "短褲"}, "log": []}
        self.assertIsNone(service.auto_size_type(kid, s))  # 自己選童裝就不換

    def test_extract_switches_size_type(self):
        data = copy.deepcopy(BASE)
        data["product_name"] = "短褲WF"
        self.fake([data])
        job = self.job()
        out = service.run_extract(job["id"])
        self.assertEqual(out["data"]["size_type"], "shorts")
        self.assertTrue(any("短褲" in x for x in [str(e) for e in out.get("log", [])]))


if __name__ == "__main__":
    unittest.main()


class TestPantsExcel(unittest.TestCase):
    """長褲／短褲跳碼表寫進使用者的空白範本（範例/空白資料.xlsx）尺寸表的公式。"""

    def fill(self, size_type, sizes, base, parts):
        import tempfile
        import openpyxl
        from app import excel_fill
        blank = Path(__file__).resolve().parent.parent / "範例" / "空白資料.xlsx"
        if not blank.exists():
            self.skipTest("沒有範例/空白資料.xlsx")
        s = {**defaults.default_settings(), "template_path": str(blank)}
        raw = {"style_no": "71-12-215", "product_name": "短褲WF", "base_size": base,
               "sizes": [{"name": x, "ratio": "1"} for x in sizes],
               "colors": [{"code": "001", "name": "黑", "qty": "300", "ratio": "", "swatch": ""}],
               "measurements": [{"part": p, "method": "", "original": v, "sample": "", "updated": "", "update_date": "", "note": ""}
                                for p, v in parts]}
        job = {"data": service.normalize(copy.deepcopy(raw), size_type, s), "review": {}, "crop_files": {}, "photos": []}
        dst = Path(tempfile.mkdtemp()) / "out.xlsx"
        excel_fill.fill(blank, dst, job, s)
        ws = openpyxl.load_workbook(dst)["尺寸表"]
        return {ws[f"A{r}"].value: r for r in range(7, 30) if ws[f"A{r}"].value}, ws

    def test_shorts_letter_sizes(self):
        rows, ws = self.fill("shorts", ["S", "M", "L"], "M", [("外長", "15"), ("腰頭寬", "1 1/2"), ("前立壓線長", "5")])
        r = rows["外長"]
        self.assertEqual((ws[f"B{r}"].value, ws[f"F{r}"].value), (f"=D{r}-1/2", f"=D{r}+1/2"))  # S／M／L 不看「XXL起」
        r = rows["腰頭寬"]
        self.assertEqual(ws[f"F{r}"].value, f"=D{r}+0")  # 不跳＝跟基準碼一樣
        self.assertEqual(ws[f"F{rows['前立壓線長']}"].value, "工廠建議")

    def test_letter_sizes_switch_from_xl(self):
        sizes = ["S", "M", "L", "XL", "XXL"]
        rows, ws = self.fill("pants", sizes, "M", [("臀圍", "40")])
        r = rows["臀圍"]
        self.assertEqual([ws[f"{c}{r}"].value for c in "BFHJ"], [f"=D{r}-1", f"=D{r}+1", f"=F{r}+3/4", f"=H{r}+3/4"])
        rows, ws = self.fill("shorts", sizes, "M", [("外長", "15")])
        r = rows["外長"]
        self.assertEqual([ws[f"{c}{r}"].value for c in "BFHJ"], [f"=D{r}-1/2", f"=D{r}+1/2", f"=F{r}+1/2", f"=H{r}+1/4"])
