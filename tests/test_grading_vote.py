"""複檢投票會檢查尺寸跳法、橫頁沒轉正的補救（2026-12-07）。
使用者原話：「為何總是會有讀取錯誤 我要如何確認他第二次跟第三次一定正確」。
資料取自 71-85639 童裝（gemini-3.5-flash-lite）實際三次讀到的值：跳法表橫躺、兩碼之間夾差值欄；
尺碼 4、6 劃掉（X），生產 8～14，基準碼 8。原稿第 3 頁：腰圍 8=12 3/8、10=13 1/8、12=13 7/8、14=14 7/8。"""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app import ai, service, store, verify

SIZES = [{"name": "6", "ratio": "X", "struck": True}, {"name": "8", "ratio": "1"}, {"name": "10", "ratio": "0.8"},
         {"name": "12", "ratio": "0.7"}, {"name": "14", "ratio": "1"}, {"name": "4", "ratio": "X", "struck": True}]


def row(part, original, sample, sv, updated=""):
    return {"part": part, "method": "", "original": original, "sample": sample, "updated": updated, "update_date": "",
            "note": "", "grade": "", "size_values": [{"size": k, "value": v} for k, v in sv.items()]}


def data(*rows):
    return {"sizes": SIZES, "base_size": "8", "measurements": list(rows)}


# 三次實際讀到的值（4、6 是 AI 亂填的；第 3 次只讀尺寸那一頁）
WAIST = [row("腰圍", "12 3/8", "12 3/8", {"4": "12 3/8", "6": "13 1/8", "8": "13 7/8", "10": "14 1/4", "12": "14 3/4", "14": "14 7/8"}),
         row("腰圍", "12 3/8", "12 3/8", {"4": "12 3/8", "6": "13 1/8", "8": "13 7/8", "10": "13 1/8", "12": "13 7/8", "14": "14 7/8"}),
         row("腰圍", "12 3/8", "12 3/8", {"8": "12 3/8", "10": "13 1/8", "12": "13 7/8", "14": "14 7/8"})]
PULL = [row("腰圍拉量", "17 1/4", "17 1/4", {"4": "17 1/2", "6": "18 1/4", "8": "19", "10": "20", "12": "20", "14": "20"}, "17 1/2"),
        row("腰圍拉量", "17 1/4", "17 1/4", {"4": "17 1/2", "6": "18 1/4", "8": "18 1/4", "10": "18 1/4", "12": "19", "14": "20"}, "17 1/2"),
        row("腰圍拉量", "17 1/4", "17 1/4", {"8": "17 1/2", "10": "18 1/4", "12": "19", "14": "20"}, "17 1/2")]


def sv(m):
    return {x["size"]: x["value"] for x in m["size_values"]}


class TestVoteChecksGrading(unittest.TestCase):
    """使用者定的規則：任兩次相同就採用；三次都不同 → 第 4 次；第 4 次跟前三次都不同＝紅色。"""

    def test_three_different_is_unresolved_keep_first(self):
        merged, unresolved = verify.vote(data(WAIST[0], PULL[0]), data(WAIST[1], PULL[1]), data(WAIST[2], PULL[2]), "size")
        self.assertEqual(sv(merged["measurements"][0]), sv(WAIST[0]))  # 不憑「只有一次通過檢查」就採用
        self.assertEqual([k for k, *_ in unresolved], ["部位 腰圍", "部位 腰圍拉量"])
        doubt = verify.unresolved_doubts("size", unresolved)[0]
        self.assertIn("複檢 3 次讀到不同", doubt["reason"])
        self.assertNotIn("level", doubt)  # 黃色
        self.assertNotIn("跳法 4=", doubt["reason"])  # 劃掉的碼不顯示、不比對
        self.assertNotIn("、6=", doubt["reason"])

    def test_fourth_read_matching_one_is_adopted(self):
        merged, unresolved = verify.vote(data(WAIST[0], PULL[0]), data(WAIST[1], PULL[1]), data(WAIST[2], PULL[2]), "size",
                                         data(dict(WAIST[2]), dict(PULL[1])))
        got = {m["part"]: sv(m) for m in merged["measurements"]}
        self.assertEqual(got["腰圍"], {"8": "12 3/8", "10": "13 1/8", "12": "13 7/8", "14": "14 7/8"})  # 第 3、4 次相同＝原稿
        self.assertEqual(got["腰圍拉量"], sv(PULL[1]))  # 第 2、4 次相同就採用（之後由驗算另外標黃）
        self.assertEqual(unresolved, [])

    def test_fourth_still_different_is_red(self):
        odd = row("腰圍", "12 3/8", "12 3/8", {"8": "12 3/8", "10": "13", "12": "14", "14": "15"})
        merged, unresolved = verify.vote(data(WAIST[0]), data(WAIST[1]), data(WAIST[2]), "size", data(odd))
        d = verify.unresolved_doubts("size", unresolved, "red")[0]
        self.assertEqual(d["level"], "red")
        self.assertIn("讀了 4 次都不同", d["reason"])
        self.assertIn("第4次", d["reason"])

    def test_struck_sizes_are_not_differences(self):
        a = row("腰圍", "12 3/8", "12 3/8", {"4": "9", "8": "12 3/8", "10": "13 1/8"})
        b = row("腰圍", "12 3/8", "12 3/8", {"6": "建議", "8": "12 3/8", "10": "13 1/8"})
        self.assertEqual(verify.diff(data(a), data(b)), {})

    def test_two_agree_no_doubt(self):
        good = WAIST[2]
        merged, unresolved = verify.vote(data(WAIST[0]), data(good), data(dict(good)), "size")
        self.assertEqual(sv(merged["measurements"][0]), sv(good))
        self.assertEqual(unresolved, [])

    def test_agreeing_but_failing_check_gets_yellow(self):
        """第 1、2 次錯得一樣（整排錯欄）：照規則採用，但驗算對不上另外標黃色並說明輸出改用跳碼表。"""
        merged, unresolved = verify.vote(data(WAIST[0]), data(dict(WAIST[0])), data(WAIST[2]), "size")
        self.assertEqual(unresolved, [])
        g = verify.grading_doubts(data(*merged["measurements"]))
        self.assertEqual(len(g), 1)
        self.assertIn("改用設定頁跳碼表", g[0]["reason"])
        self.assertEqual(g[0]["field"], "尺寸 部位 腰圍")

    def test_tie_prefers_group_passing_check(self):
        """四次裡兩兩相同（錯的一組、對的一組）：採用通過驗算的那組。"""
        merged, unresolved = verify.vote(data(WAIST[0]), data(dict(WAIST[0])), data(WAIST[2]), "size", data(dict(WAIST[2])))
        self.assertEqual(sv(merged["measurements"][0]), sv(WAIST[2]))

    def test_main_values_still_majority(self):
        a, b, c = (dict(WAIST[2], sample=s) for s in ("12 3/8", "12 3/8", "12 5/8"))
        merged, unresolved = verify.vote(data(a), data(b), data(c), "size")
        self.assertEqual(merged["measurements"][0]["sample"], "12 3/8")
        self.assertEqual(unresolved, [])

    def test_basic_fourth_read(self):
        a, b, c, d = ({"style_no": x} for x in ("71-85639", "71-85689", "71-85039", "71-85639"))
        merged, unresolved = verify.vote(a, b, c, "basic", d)
        self.assertEqual((merged["style_no"], unresolved), ("71-85639", []))
        merged, unresolved = verify.vote(a, b, c, "basic", {"style_no": "71-8S639"})
        self.assertEqual(merged["style_no"], "71-85639")  # 四次都不同：保留第一次
        self.assertEqual(verify.unresolved_doubts("basic", unresolved, "red")[0]["level"], "red")

    def test_grading_suspect(self):
        self.assertTrue(verify.grading_suspect(data(WAIST[0], PULL[0], dict(WAIST[0], part="腰圍2"))))
        self.assertFalse(verify.grading_suspect(data(WAIST[2], PULL[2], dict(WAIST[2], part="腰圍2"))))
        self.assertFalse(verify.grading_suspect(data(WAIST[0])))  # 不到 3 列不判斷


class TestStepCheck(unittest.TestCase):
    """兩碼之間的紅字差值逐碼驗算（71-85639 原稿：胸圍 13 1/4 +3/4→ 14 +3/4→ 14 3/4 +1→ 15 3/4；前片頂寬只有 8 碼，差值寫「建議」）。"""
    S = ["8", "10", "12", "14"]

    def chest(self, v10="14", v14="15 3/4"):
        vals = {"8": ("13 1/4", "3/4"), "10": (v10, "3/4"), "12": ("14 3/4", "1"), "14": (v14, "")}
        m = row("胸圍", "13 5/8", "13 1/4", {})
        m["size_values"] = [{"size": k, "value": v, "step": st} for k, (v, st) in vals.items()]
        return m

    def test_matches_original(self):
        from app import calc
        self.assertEqual(calc.pdf_row_problem(self.chest(), self.S, "8"), "")

    def test_wrong_value_caught(self):
        """第 3 次讀的 10 碼 13 3/4（原稿 14）：基準碼對、由小到大都通過，差值驗算抓得到。"""
        from app import calc
        self.assertIn("8→10", calc.pdf_row_problem(self.chest(v10="13 3/4"), self.S, "8"))

    def test_suggest_cell_filled_caught(self):
        from app import calc
        m = row("前片頂寬", "6 5/8", "6 5/8", {})
        m["size_values"] = [{"size": "8", "value": "6 5/8", "step": "建議"}, {"size": "10", "value": "6 3/4", "step": "建議"}]
        self.assertIn("建議", calc.pdf_row_problem(m, self.S, "8"))
        m["size_values"] = [{"size": "8", "value": "6 5/8", "step": "建議"}]  # 原稿：只有 8 碼
        self.assertEqual(calc.pdf_row_problem(m, self.S, "8"), "")

    def test_without_steps_old_behaviour(self):
        from app import calc
        self.assertEqual(calc.pdf_row_problem(WAIST[2], self.S, "8"), "")
        self.assertEqual(calc.size_grade(self.chest(v10="13 3/4"), "胸圍", "12", "8", {}), ("pdf", 1.5))  # 沒給完整尺碼清單不驗算差值

    def test_tie_prefers_group_passing_step_check(self):
        good, bad = self.chest(), self.chest(v10="13 3/4")
        merged, unresolved = verify.vote(data(bad), data(dict(bad)), data(good), "size", data(dict(good)))  # 兩組各兩次相同
        self.assertEqual(sv(merged["measurements"][0])["10"], "14")


class TestAskRotationWhenGradingFails(unittest.TestCase):
    """第一次讀到的跳法大多對不上、AI 又沒回報方向 → 另外只問方向 → 轉正 → 重讀跳法。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        orig = (store.DATA, store.JOBS, store.SETTINGS_FILE)
        self.addCleanup(lambda: setattr(store, "DATA", orig[0]) or setattr(store, "JOBS", orig[1])
                        or setattr(store, "SETTINGS_FILE", orig[2]))
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.tmp, self.tmp / "jobs", self.tmp / "s.json"
        store.save_settings({"verify_enabled": False})
        store.job_dir("J").mkdir(parents=True, exist_ok=True)
        self.page = self.tmp / "p3.png"
        Image.new("RGB", (200, 100), "white").save(self.page)
        store.save_job({"id": "J", "data": {"size_type": "kid"}, "log": [], "outputs": [], "photos": [], "review": {},
                        "pages": [str(self.page)]})
        for name in ("record_ai", "make_crops"):
            real = getattr(service, name)
            setattr(service, name, lambda *a, **k: None)
            self.addCleanup(setattr, service, name, real)

    def size(self):
        with Image.open(self.page) as im:
            return im.size

    def fake(self, rotations):
        calls = []
        first = data(WAIST[0], PULL[0], dict(WAIST[0], part="前檔"))
        again = data(WAIST[2], PULL[2], dict(WAIST[2], part="前檔"))

        def extract(settings, pages, hint="", info=None, section=None):
            calls.append("extract")
            return copy.deepcopy(dict(first if calls.count("extract") == 1 else again, page_rotations=[], doubts=[]))  # AI 每次回傳新資料

        def rot(settings, pages, info=None):
            calls.append("rotate")
            return {"page_rotations": rotations}
        for name, fn in (("extract", extract), ("page_rotations", rot)):
            real = getattr(ai, name)
            setattr(ai, name, fn)
            self.addCleanup(setattr, ai, name, real)
        return calls

    def test_rotates_and_rereads(self):
        calls = self.fake([{"page": "1", "rotate": "90"}])
        job = service.run_extract("J")
        self.assertEqual(calls, ["extract", "rotate", "extract"])
        self.assertEqual(self.size(), (100, 200))  # 已轉正
        waist = next(m for m in job["data"]["measurements"] if m["part"] == "腰圍")
        self.assertEqual(sv(waist), sv(WAIST[2]))
        self.assertTrue(any("方向不正" in x for x in job["log"]))

    def test_no_rotation_found_keeps_result(self):
        calls = self.fake([])
        service.run_extract("J")
        self.assertEqual(calls, ["extract", "rotate"])  # 只多問一次方向，不重讀
        self.assertEqual(self.size(), (200, 100))


if __name__ == "__main__":
    unittest.main()
