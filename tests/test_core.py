"""核心規則與 Excel 輸出測試。執行：py -3 -m unittest discover -s tests -v（在專案根目錄）"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import ai, calc, excel_fill, fraction, service, store  # noqa: E402

FIX = json.loads((ROOT / "tests/fixtures/71-37-353.json").read_text(encoding="utf-8"))
EXPECTED = next(ROOT.glob("71-37-353_製單產樣尺寸表.xlsx"), None) or next((ROOT / "data/templates").glob("71-37-353_製單產樣尺寸表.xlsx"), None)  # 使用者手工完成的成品（根目錄沒有就用範本資料夾裡的同一份）
OLD_TPL = next(ROOT.glob("71-37-353_製單產樣尺寸表(原).xlsx"), None)


def settings():
    s = store.defaults.default_settings()
    s["output_dir"] = tempfile.mkdtemp()
    return s


class TestFraction(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(fraction.parse("16 1/2"), 16.5)
        self.assertEqual(fraction.parse("-1/4"), -0.25)
        self.assertEqual(fraction.parse("+3/4"), 0.75)
        self.assertEqual(fraction.parse("19"), 19)
        self.assertIsNone(fraction.parse("V"))
        self.assertIsNone(fraction.parse(""))

    def test_fmt(self):
        self.assertEqual(fraction.fmt(16.5), "16 1/2")
        self.assertEqual(fraction.fmt(5.375), "5 3/8")
        self.assertEqual(fraction.fmt(0.25, signed=True), "+1/4")
        self.assertEqual(fraction.fmt(-0.125), "-1/8")


class TestCalc(unittest.TestCase):
    def test_breakdown_matches_user_file(self):
        data = service.normalize(copy.deepcopy(FIX))
        bd = calc.breakdown(data["colors"], data["sizes"], 5)
        self.assertEqual(bd["rows"], [[205, 295, 295, 205], [165, 235, 235, 165]])  # 範例檔 D20:G21
        self.assertEqual(bd["notes"], [])

    def test_breakdown_unit1_keeps_total(self):
        bd = calc.breakdown([{"code": "1", "qty": "1003"}], [{"name": "S", "ratio": "1"}, {"name": "M", "ratio": "1"},
                                                              {"name": "L", "ratio": "1"}], 1)
        self.assertEqual(sum(bd["rows"][0]), 1003)

    def test_breakdown_unit5_odd_total(self):
        bd = calc.breakdown([{"code": "1", "qty": "1003"}], [{"name": "S", "ratio": "0.7"}, {"name": "M", "ratio": "1"},
                                                              {"name": "L", "ratio": "1"}, {"name": "XL", "ratio": "0.7"}], 5)
        self.assertEqual(sum(bd["rows"][0]), 1003)
        self.assertTrue(bd["notes"])

    def test_raw_017_without_normalize(self):
        bd = calc.breakdown(FIX["colors"], FIX["sizes"], 5)  # 手動輸入、沒經過 AI 正規化
        self.assertEqual(bd["rows"][0], [205, 295, 295, 205])

    def test_struck_size_excluded(self):
        sizes = [{"name": "S", "ratio": "1", "struck": True}, {"name": "M", "ratio": "1"}]
        self.assertEqual(calc.breakdown([{"qty": "100"}], sizes, 5)["rows"], [[100]])

    def test_spec_value_rule(self):
        self.assertEqual(calc.spec_value({"original": "16 1/2", "sample": "V"}), "16 1/2")
        self.assertEqual(calc.spec_value({"original": "5 3/8", "sample": "5 1/2"}), "5 1/2")
        self.assertEqual(calc.final_value({"original": "12", "sample": "V", "updated": "12 3/4"}), "12 3/4")

    def test_color_ratio(self):
        self.assertEqual(calc.color_ratios([{"qty": "1000"}, {"qty": "800"}]), [1, 0.8])

    def test_qty_value_units(self):
        # 使用者回報：AI 把數量讀成「800P」，件數全部算成 0
        for raw, want in [("800P", 800), ("800p", 800), ("1,600 PCS", 1600), ("800件", 800), ("８００Ｐ", 800),
                          ("800", 800), (800, 800), ("", 0), (None, 0), ("八百", 0), ("約800", 0), ("1 1/2", 0)]:
            self.assertEqual(calc.qty_value(raw), want, raw)

    def test_breakdown_qty_with_unit_same_as_plain(self):
        sizes = [{"name": "S", "ratio": "1.1"}, {"name": "M", "ratio": "1"}, {"name": "L", "ratio": "0.6"}]
        plain = calc.breakdown([{"qty": "800"}, {"qty": "800"}], sizes, 5)
        unit = calc.breakdown([{"code": "313", "qty": "800P"}, {"code": "701", "qty": "800P"}], sizes, 5)
        self.assertEqual(unit["rows"], plain["rows"])
        self.assertEqual([sum(r) for r in unit["rows"]], [800, 800])
        self.assertEqual(calc.color_ratios([{"qty": "800P"}, {"qty": "400 PCS"}]), [1, 0.5])

    def test_unreadable_qty_warns(self):
        sizes = [{"name": "S", "ratio": "1"}]
        bd = calc.breakdown([{"code": "313", "name": "淺粉紅", "qty": "八百"}], sizes, 5)
        self.assertEqual(bd["rows"], [[0]])
        self.assertTrue(any("八百" in n and "看不懂" in n for n in bd["notes"]))
        self.assertEqual(calc.breakdown([{"qty": "0"}, {"qty": ""}], sizes, 5)["notes"], [])  # 0 與空白不提醒

    def test_normalize_017(self):
        d = service.normalize(copy.deepcopy(FIX))
        self.assertEqual([s["ratio"] for s in d["sizes"]], ["0.7", "1", "1", "0.7"])
        self.assertEqual(d["colors"][0]["code"], "900")


class TestModelName(unittest.TestCase):
    def test_display_names(self):
        self.assertEqual(ai.normalize_model("gemini", "Gemini 3.8 Flash"), "gemini-3.8-flash")
        self.assertEqual(ai.normalize_model("gemini", "models/gemini-3.8-flash "), "gemini-3.8-flash")
        self.assertEqual(ai.normalize_model("openai", "GPT-6.2 Sol"), "gpt-6.2-sol")
        self.assertEqual(ai.normalize_model("anthropic", "Claude Opus 5.5"), "claude-opus-5-5")
        self.assertEqual(ai.normalize_model("anthropic", "claude-opus-5-5"), "claude-opus-5-5")


class TestBusyRetry(unittest.TestCase):
    """對方伺服器 503 忙碌：先重試，仍失敗就換備用模型；金鑰錯誤不重試。"""

    def setUp(self):
        self.orig = ai._gemini
        self.calls = []
        self.s = {"provider": "gemini", "api_keys": {"gemini": "k"}, "models": {"gemini": "Gemini 3.8 Flash"},
                  "backup_models": {"gemini": "gemini-4-hydrogen,gemini-3.8-flash"}}

    def tearDown(self):
        ai._gemini = self.orig

    def fake(self, plan):
        def f(key, model, *a, **k):
            self.calls.append(model)
            r = plan.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        ai._gemini = f

    def test_retry_then_ok(self):
        self.fake([Exception("503 UNAVAILABLE high demand"), '{"improve":[],"notice":[]}'])
        info = {}
        ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0, 0, 0))
        self.assertEqual(self.calls, ["gemini-3.8-flash", "gemini-3.8-flash"])
        self.assertEqual((info["model"], info["rank"], info["fallback"], info["retries"]), ("gemini-3.8-flash", 1, False, 1))

    def test_fallback_model(self):
        busy = Exception("503 UNAVAILABLE")
        self.fake([busy] * 4 + ['{"improve":[],"notice":[]}'])
        info = {}
        ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0, 0, 0))
        self.assertEqual(self.calls, ["gemini-3.8-flash"] * 4 + ["gemini-4-hydrogen"])  # 重複的備用模型不會再試
        self.assertTrue(info["fallback"])

    def test_all_busy_message(self):
        self.fake([Exception("503 UNAVAILABLE")] * 8)
        with self.assertRaises(ai.AIError) as cm:
            ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", retry_delays=(0, 0, 0))
        self.assertIn("對方伺服器忙碌", str(cm.exception))

    def test_bad_key_no_retry(self):
        """金鑰錯誤不重試同一個模型，但會換下一個模型再試（金鑰可能只對某模型失效）。"""
        self.fake([Exception("400 API key not valid")] * 2)
        with self.assertRaises(ai.AIError) as cm:
            ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", retry_delays=(0, 0, 0))
        self.assertEqual(self.calls, ["gemini-3.8-flash", "gemini-4-hydrogen"])
        self.assertIn("API Key 無效", str(cm.exception))


class TestModelRanks(unittest.TestCase):
    """模型順位 1～4：今日額度用完就換下一個並記下來，當天跳過，隔天自動恢復。"""

    DAILY = Exception("429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    OK = '{"improve":[],"notice":[]}'

    def setUp(self):
        self.orig = ai._gemini
        self.calls = []
        self.s = {"provider": "gemini", "api_keys": {"gemini": "k"}, "models": {"gemini": "gemini-a"},
                  "backup_models": {"gemini": "gemini-b, gemini-a ,gemini-c,gemini-d"}}

    def tearDown(self):
        ai._gemini = self.orig

    def fake(self, plan):
        def f(key, model, *a, **k):
            self.calls.append(model)
            r = plan.get(model, self.OK)
            if isinstance(r, Exception):
                raise r
            return r
        ai._gemini = f

    def test_order_dedup(self):
        self.assertEqual(ai.model_order(self.s, "gemini"), ["gemini-a", "gemini-b", "gemini-c", "gemini-d"])

    def test_daily_quota_moves_on_and_marks(self):
        self.fake({"gemini-a": self.DAILY})
        info = {}
        ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
        self.assertEqual(self.calls, ["gemini-a", "gemini-b"])
        self.assertEqual((info["model"], info["rank"]), ("gemini-b", 2))
        self.assertIn(ai.quota_key("gemini-a", "k"), info["exhausted"]["gemini"])
        self.assertIn("今日額度用完", info["skipped"][0])

    def test_skip_exhausted_today(self):
        import time
        self.fake({})
        s = dict(self.s, _quota={"gemini": {"gemini-a": time.time() + 3600, "gemini-b": time.time() - 1}})  # b 已過恢復時間
        info = {}
        ai._call(s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
        self.assertEqual(self.calls, ["gemini-b"])  # a 跳過、不呼叫；b 已恢復

    def test_rate_limit_moves_on_without_marking(self):
        self.fake({"gemini-a": Exception("429 RESOURCE_EXHAUSTED GenerateRequestsPerMinute")})
        info = {}
        ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
        self.assertEqual(info["model"], "gemini-b")
        self.assertEqual(info["exhausted"], {})

    def test_all_exhausted_message(self):
        self.fake({m: self.DAILY for m in ("gemini-a", "gemini-b", "gemini-c", "gemini-d")})
        info = {}
        with self.assertRaises(ai.AIError) as cm:
            ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
        self.assertIn("第4個 gemini-d", str(cm.exception))
        self.assertEqual(len(info["exhausted"]["gemini"]), 4)  # 失敗時也要記下來，呼叫端存檔

    def test_cross_provider_chain(self):
        """A1>A2>B1>C1>A3：Gemini 1、2 額度用完 → 換 Claude 順位 1（Claude 沒填金鑰就跳過 → OpenAI 順位 1）。"""
        calls = []
        orig = (ai._anthropic, ai._openai)

        def fake_for(prov):
            def f(key, model, *a, **k):
                calls.append((prov, model))
                return self.OK
            return f
        ai._anthropic, ai._openai = fake_for("anthropic"), fake_for("openai")
        try:
            self.fake({"gemini-a": self.DAILY, "gemini-b": self.DAILY})
            s = dict(self.s, ai_chain=["gemini:1", "gemini:2", "anthropic:1", "openai:1", "gemini:3"],
                     api_keys={"gemini": "k", "anthropic": "", "openai": "o"},
                     models={"gemini": "gemini-a", "anthropic": "claude-x", "openai": "gpt-y"}, backup_models=dict(self.s["backup_models"]))
            self.assertEqual([(o[0], o[1]) for o in ai.chain(s)],
                             [("gemini", 1), ("gemini", 2), ("anthropic", 3), ("openai", 4), ("gemini", 5)])
            self.assertEqual(ai.chain_entries(s), [("gemini", "gemini-a"), ("gemini", "gemini-b"), ("anthropic", "claude-x"),
                                                   ("openai", "gpt-y"), ("gemini", "gemini-c")])  # 舊設定「服務商:順位」換成模型
            info = {}
            ai._call(s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
            self.assertEqual(self.calls, ["gemini-a", "gemini-b"])
            self.assertEqual(calls, [("openai", "gpt-y")])
            self.assertEqual((info["provider"], info["step"]), ("openai", 4))
            self.assertIn("沒有填這家的 API Key", " ".join(info["skipped"]))
            self.assertEqual(set(info["exhausted"]["gemini"]), {ai.quota_key("gemini-a", "k"), ai.quota_key("gemini-b", "k")})
        finally:
            ai._anthropic, ai._openai = orig

    def test_bad_key_tries_same_key_on_next_model(self):
        """金鑰只對某個模型失效：換下一個模型時同一支金鑰再試一次。"""
        self.fake({"gemini-a": Exception("400 API key not valid")})
        s = dict(self.s, ai_chain=["gemini:gemini-a", "gemini:gemini-b"], api_keys={"gemini": "k"})
        info = {}
        ai._call(s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
        self.assertEqual(self.calls, ["gemini-a", "gemini-b"])
        self.assertEqual((info["model"], info["rank"]), ("gemini-b", 2))

    def test_model_chain_restarts_from_key1(self):
        """使用者原話：先看模型順序，KEY 失效換下一支，都失效換下一個模型，相同服務商從一號 KEY 開始。"""
        used = []
        orig = ai._openai

        def f(key, model, *a, **k):
            used.append((key, model))
            if model == "gemini-a" or (model == "gemini-b" and key == "k1"):
                raise Exception("403 PERMISSION_DENIED API key not valid")
            return self.OK
        ai._gemini = f
        ai._openai = lambda *a, **k: self.OK
        try:
            s = dict(self.s, ai_chain=["gemini:gemini-a", "openai:gpt-y", "gemini:gemini-b"],
                     api_keys={"gemini": ["k1", "k2"], "openai": ""})
            info = {}
            ai._call(s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
            self.assertEqual(used, [("k1", "gemini-a"), ("k2", "gemini-a"), ("k1", "gemini-b"), ("k2", "gemini-b")])
            self.assertEqual((info["model"], info["key_index"], info["rank"]), ("gemini-b", 1, 3))
        finally:
            ai._openai = orig

    def test_empty_chain_is_old_behaviour(self):
        self.assertEqual([o[2] for o in ai.chain(self.s)], ["gemini-a", "gemini-b", "gemini-c", "gemini-d"])

    def test_two_keys_same_model_first(self):
        """多支金鑰：同一模型先換金鑰，再換下一個順位；額度用完只標記那支金鑰。"""
        used = []

        def f(key, model, *a, **k):
            used.append((key, model))
            if key == "k1" and model == "gemini-a":
                raise self.DAILY
            return self.OK
        ai._gemini = f
        s = dict(self.s, api_keys={"gemini": ["k1", "k2"]})
        self.assertEqual([(o[2], o[3]) for o in ai.chain(s)][:3], [("gemini-a", 0), ("gemini-a", 1), ("gemini-b", 0)])
        info = {}
        ai._call(s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
        self.assertEqual(used, [("k1", "gemini-a"), ("k2", "gemini-a")])
        self.assertEqual((info["model"], info["key_index"]), ("gemini-a", 1))
        self.assertEqual(list(info["exhausted"]["gemini"]), [ai.quota_key("gemini-a", "k1")])
        self.assertIn("金鑰1", info["skipped"][0])

    def test_no_provider_choice_uses_keyed(self):
        """不用選服務商：有填金鑰的都會用（以前選的那家排第一）。"""
        s = {"provider": "anthropic", "providers": {"anthropic": {}, "openai": {}, "nvidia": {}, "gemini": {}},
             "api_keys": {"anthropic": "", "openai": "o", "gemini": "g"}, "models": {"openai": "gpt-y", "gemini": "gemini-a"},
             "backup_models": {}}
        self.assertEqual([(o[0], o[2]) for o in ai.chain(s)], [("openai", "gpt-y"), ("gemini", "gemini-a")])

    def test_gemini_reset_is_pacific_midnight(self):
        from datetime import datetime, timezone
        ts = lambda *a: datetime(*a, tzinfo=timezone.utc).timestamp()
        # 冬令（PST，UTC-8）：12/3 台灣 10:00＝12/3 02:00 UTC → 美西 12/2 18:00 → 美西 12/3 00:00＝12/3 08:00 UTC
        self.assertEqual(ai.quota_reset("gemini", ts(2026, 12, 3, 2)), ts(2026, 12, 3, 8))
        # 夏令（PDT，UTC-7）：7/1 20:00 UTC → 美西 7/1 13:00 → 美西 7/2 00:00＝7/2 07:00 UTC
        self.assertEqual(ai.quota_reset("gemini", ts(2026, 7, 1, 20)), ts(2026, 7, 2, 7))
        # 夏令結束當晚：11/1 06:00 UTC＝美西 10/31 23:00（PDT）→ 美西 11/1 00:00 仍是 PDT＝11/1 07:00 UTC
        self.assertEqual(ai.quota_reset("gemini", ts(2026, 11, 1, 6)), ts(2026, 11, 1, 7))


class TestQuotaStore(unittest.TestCase):
    def test_expired_entries_drop(self):
        import tempfile, time
        orig = store.QUOTA_FILE
        with tempfile.TemporaryDirectory() as d:
            store.QUOTA_FILE = Path(d) / "q.json"
            try:
                store.mark_quota("gemini", {"old": time.time() - 5, "new": time.time() + 99})
                self.assertEqual(list(store.load_quota()["gemini"]), ["new"])
                store.clear_quota("gemini")
                self.assertEqual(store.load_quota(), {})
            finally:
                store.QUOTA_FILE = orig


@unittest.skipUnless(EXPECTED, "缺少範例檔")
class TestExcel(unittest.TestCase):
    """用使用者手工成品當答案，逐格比對程式寫入的範圍。"""

    @classmethod
    def setUpClass(cls):
        cls.s = settings()
        job = {"data": service.normalize(copy.deepcopy(FIX)),
               "review": {"deviations": {"胸圍": "-1/4", "下擺": "-1/8", "肩寬": "+3/4", "袖攏": "+1/4", "身長": "+3/8",
                                         "領內寬": "+1/4", "前領深": "-1/4", "後領深": "-3/8", "袖長": "V",
                                         "袖口寬": "-1/8", "帽長": "-1/4", "帽寬": "-1/4", "帽繩長": "+1/2"},
                          "update_notes": {"肩寬": "修回", "身長": "修回", "後領深": "修回", "帽繩長": "修回"},
                          "improve": ["*打樣車線沒有彈力，大貨請務必用彈性線", "*後領請加單面布包光"],
                          "notice": ["*後領請加單面布包光"]},
               "crop_files": {}, "photos": []}
        # 先把程式負責寫的格子清空，確保比對到的值是程式寫的，不是範本殘留
        blank = Path(cls.s["output_dir"]) / "blank.xlsx"
        wb = openpyxl.load_workbook(EXPECTED)
        targets = {"製單": ["B2", "B4", "B5", "H4", "C6", "C8", "K14"]
                   + [f"{c}{r}" for r in range(17, 23) for c in "DEFGHJ"] + [f"{c}{r}" for r in (20, 21, 22) for c in "ABC"],
                   "尺寸表": ["A4"] + [f"{c}{r}" for r in range(7, 21) for c in "ABCDEFGHIJ"] + [f"{c}5" for c in "BDFH"],
                   "產樣": ["A4", "A8", "A14"] + [f"{c}{r}" for r in (5, 6, 7, 8, 9, 11, 12, 13, 14, 15) for c in "CDEFGHIJK"]}
        for sh, cells in targets.items():
            for c in cells:
                excel_fill._clear(wb[sh], c)
        wb.save(blank)
        cls.out = Path(cls.s["output_dir"]) / "out.xlsx"
        cls.rep = excel_fill.fill(blank, cls.out, job, cls.s)
        cls.got = openpyxl.load_workbook(cls.out)
        cls.exp = openpyxl.load_workbook(EXPECTED)

    def cmp(self, sheet, cells):
        diffs = []
        for c in cells:
            g, e = self.got[sheet][c].value, self.exp[sheet][c].value
            if str(g if g is not None else "") != str(e if e is not None else ""):
                diffs.append(f"{sheet}!{c} 程式={g!r} 成品={e!r}")
        self.assertEqual(diffs, [])

    def test_order_sheet(self):
        cells = ["B2", "B4", "B5", "H4", "C6", "C8", "K14", "J17", "J23"]
        cells += [f"{c}{r}" for r in (17, 18, 19, 20, 21, 22) for c in "ABCDEFGHJ"]
        self.cmp("製單", cells)

    def test_sizechart_sheet(self):
        self.cmp("尺寸表", ["A4"] + [f"{c}{r}" for r in range(5, 21) for c in "ABDFHJ"])

    def test_sample_sheet_sizes(self):
        self.cmp("產樣", ["A4"] + [f"{c}{r}" for r in (5, 6, 7, 8, 9, 11, 12, 13, 14, 15) for c in "ACDEFGHIJK"])

    def test_comments_written(self):
        ws = self.got["產樣"]
        self.assertEqual(ws["A63"].value, "*打樣車線沒有彈力，大貨請務必用彈性線")
        self.assertIsNone(ws["H70"].value)  # 舊評語已清
        self.assertEqual(ws["E72"].value, "*後領請加單面布包光")
        self.assertIsNone(ws["E73"].value)
        self.assertEqual(ws["E79"].value, "*請提供大貨布來確認，以免耽誤成衣交期。")  # 固定條文保留
        self.assertEqual(ws["A81"].value, self.exp["產樣"]["A81"].value)

    def test_static_images_kept(self):
        # 製單 12 張：4 張是每款截圖（未提供 → 移除），其餘 8 張說明圖保留
        self.assertEqual(len(self.got["製單"]._images), 12 - 3)
        self.assertEqual(len(self.got["產樣"]._images), 0)


@unittest.skipUnless(EXPECTED, "缺少範例檔")
class TestManyColors(unittest.TestCase):
    """使用者回報：實際有 10～15 色，製單只寫前 3 色、其他被切掉。顏色多時要插入列，下方內容不可被蓋到或跑版。"""

    @classmethod
    def setUpClass(cls):
        cls.s = settings()
        data = service.normalize(copy.deepcopy(FIX))
        data["colors"] = [{"code": str(100 + i), "name": f"色{i}", "qty": "100", "ratio": "", "swatch": ""} for i in range(12)]
        job = {"data": data, "review": {}, "crop_files": {}, "photos": []}
        out = Path(cls.s["output_dir"]) / "many.xlsx"
        cls.rep = excel_fill.fill(EXPECTED, out, job, cls.s)
        cls.ws = openpyxl.load_workbook(out)["製單"]
        cls.tpl = openpyxl.load_workbook(EXPECTED)["製單"]

    def test_all_colors_written(self):
        self.assertEqual([self.ws[f"A{r}"].value for r in range(20, 32)], [str(100 + i) for i in range(12)])
        self.assertEqual([self.ws[f"J{r}"].value for r in (20, 31)], ["=SUM(D20:H20)", "=SUM(D31:H31)"])
        self.assertFalse(any("沒有寫入" in w for w in self.rep.warnings))
        self.assertTrue(any("多插入 9 列" in n for n in self.rep.notes))

    def test_content_below_moved_not_overwritten(self):
        n = 9
        self.assertEqual(self.ws[f"I{23 + n}"].value, "總計")
        self.assertEqual(self.ws[f"J{23 + n}"].value, "=SUM(J20:J31)")  # 總計包含全部 12 色
        acc = {v["cell"] for v in self.s["template_map"]["製單"]["accessories"].values()}  # 副料格依資料改寫（test_acc 另測）
        for r in range(23, 62):  # 範本 23～61 列的所有文字都原樣出現在 +9 列
            for c in range(1, 22):
                v = self.tpl.cell(r, c).value
                if self.tpl.cell(r, c).coordinate in acc or "#" in str(v or ""):  # 副料依顏色分組（# 開頭）依資料改寫（test_acc）
                    continue
                if v is not None and not str(v).startswith("="):
                    self.assertEqual(self.ws.cell(r + n, c).value, v, f"{self.tpl.cell(r, c).coordinate}")

    def test_merges_heights_print_area_images(self):
        merged = {str(m) for m in self.ws.merged_cells.ranges}
        self.assertIn("A42:U43", merged)  # 範本 A33:U34
        self.assertIn("K31:L31", merged)  # 右側 ASSORTED 表最後一列（範本 K22:L22）
        self.assertIn("K25:L25", merged)  # 新插入的列也照右側表格合併，沒有破洞
        self.assertEqual(self.ws.row_dimensions[23 + 9].height, self.tpl.row_dimensions[23].height)
        self.assertTrue(self.ws.print_area.endswith("$U$70"))
        rows = sorted(excel_fill._anchor_of(i)[1] for i in self.ws._images)
        crops = {tuple(v["anchor"]) for v in self.s["template_map"]["images"].values() if v["sheet"] == "製單"}
        tpl_rows = sorted(r + (9 if r >= 21 else 0) for c, r in (excel_fill._anchor_of(i) for i in self.tpl._images)
                          if (c, r) not in crops)  # 每款截圖沒提供 → 移除（配比顏色要在移動後的位置被找到並移除）
        self.assertEqual(rows, tpl_rows)  # 範本原有圖片（第 39、41 列）跟著往下移
        self.assertEqual(excel_fill.shifted_anchor(self.rep, "製單", [0, 22]), [0, 31])  # 配比顏色截圖跟著移


@unittest.skipUnless(EXPECTED, "缺少範例檔")
class TestManySizeParts(unittest.TestCase):
    """使用者回報：尺寸讀到 16 個部位，尺寸表只寫 13 個（範本第 7～19 列），荷葉長、持出等被切掉；
    另外範本幾格是「文字」格式＋紅字，公式結果顯示成 1.5 而不是 1 1/2。"""

    @classmethod
    def setUpClass(cls):
        cls.s = settings()
        data = service.normalize(copy.deepcopy(FIX))
        cls.parts = [f"部位{i}" for i in range(16)]
        data["measurements"] = [{"part": p, "method": "", "original": f"{10 + i} 1/2", "sample": "V", "updated": "",
                                 "update_date": "", "note": "", "grade": "1/2", "size_values": []} for i, p in enumerate(cls.parts)]
        job = {"data": data, "review": {}, "crop_files": {}, "photos": []}
        out = Path(cls.s["output_dir"]) / "many_parts.xlsx"
        cls.rep = excel_fill.fill(EXPECTED, out, job, cls.s)
        cls.ws = openpyxl.load_workbook(out)["尺寸表"]
        cls.tpl = openpyxl.load_workbook(EXPECTED)["尺寸表"]

    def test_all_parts_written_and_marker_moved(self):
        m = self.s["template_map"]["尺寸表"]
        first = m["first_row"]
        self.assertEqual([self.ws[f"A{first + i}"].value for i in range(16)], self.parts)
        tpl_end = excel_fill._find_row(self.tpl, m["end_marker"])
        n = 16 - (tpl_end - 1 - first)
        self.assertEqual(excel_fill._find_row(self.ws, m["end_marker"]), tpl_end + n)  # 「●請貴司版師…」往下移，沒被蓋掉
        self.assertIsNone(self.ws[f"A{tpl_end + n - 1}"].value)  # 標記前仍留一列空白
        self.assertFalse(any("沒有寫入" in w for w in self.rep.warnings))
        self.assertTrue(any(f"多插入 {n} 列" in x for x in self.rep.notes))
        self.assertEqual(excel_fill.shifted_anchor(self.rep, "尺寸表", [8, 21]), [8, 21 + n])  # 尺寸表截圖跟著移

    def test_value_cells_use_fraction_format(self):
        first = self.s["template_map"]["尺寸表"]["first_row"]
        for r in range(first, first + 16):
            for c in "BDFH":
                cell = self.ws[f"{c}{r}"]
                if cell.value is not None:
                    self.assertEqual(cell.number_format, "# ?/?", cell.coordinate)  # 不再有「文字」格式顯示成 1.5


@unittest.skipUnless(EXPECTED, "缺少範例檔")
class TestManySampleParts(unittest.TestCase):
    """產樣表範本第 1 組 9 欄、第 2 組 7 欄＝16 個部位；25 個部位時要多複製 2 組，下方條文不被蓋到、不寫到框外。"""

    def test_extra_block(self):
        s = settings()
        data = service.normalize(copy.deepcopy(FIX))
        parts = [f"部位{i}" for i in range(25)]
        data["measurements"] = [{"part": p, "method": "", "original": "10", "sample": "V", "updated": "", "update_date": "",
                                 "note": "", "grade": "1/2", "size_values": []} for p in parts]
        out = Path(s["output_dir"]) / "many_sample.xlsx"
        rep = excel_fill.fill(EXPECTED, out, {"data": data, "review": {}, "crop_files": {}, "photos": []}, s)
        ws, tpl = openpyxl.load_workbook(out)["產樣"], openpyxl.load_workbook(EXPECTED)["產樣"]
        m = s["template_map"]["產樣"]
        b1, b2 = m["blocks"]
        stride = b2["name_row"] - b1["name_row"]
        # 第 1 組 9 欄（C～K）、第 2 組範本只有框線的 7 欄（C～I）；25 個部位＝9＋7＋7＋7 → 多 2 組，照第 2 組格式
        blocks = [(b1, m["cols"]), (b2, m["cols"][:7]), (b2, m["cols"][:7]), (b2, m["cols"][:7])]
        names = [ws[f"{c}{b['name_row'] + stride * max(0, i - 1)}"].value for i, (b, cols) in enumerate(blocks) for c in cols]
        self.assertEqual([x for x in names if x], parts)
        for c in ("J", "K"):  # 第 2 組框外不寫
            self.assertIsNone(ws[f"{c}{b2['name_row']}"].value)
        self.assertEqual(ws[f"A{b2['spec_row'] + 2 * stride}"].value, "規定尺寸")  # 新的組有標題
        self.assertIn(f"A{b2['name_row'] + stride}:B{b2['method_row'] + stride}", {str(x) for x in ws.merged_cells.ranges})
        marker = "*誤差尺請務必修回"
        self.assertEqual(excel_fill._find_row(ws, marker), excel_fill._find_row(tpl, marker) + 2 * stride)
        self.assertFalse(any("沒有寫入" in w for w in rep.warnings))

    def test_user_pants_23_parts(self):
        """使用者 71-12-223 褲子：23 個部位（含規定尺寸「取消」、更新「取消」），範本第 2 組 7 欄或 9 欄框線都要全部寫入。"""
        from openpyxl.styles import Border, Side
        names = ["腰圍", "腰圍2", "臀圍", "前檔", "後檔", "外長", "腿圍", "膝圍", "褲口寬", "腰頭高", "Lace高", "口袋寬",
                 "口袋長", "前褶深", "褶剪接距脇邊", "剪接距外脇", "腰頭鎖眼距", "腰繩單邊外露繩長",
                 "後袋排寬", "後袋排高", "後袋排距腰頭", "後袋排距後中", "褲口鎖眼距"]
        meas = []
        for p in names:
            orig = "取消" if p.startswith("後袋排") else "10"
            upd = "取消" if p == "褲口鎖眼距" else ""
            meas.append({"part": p, "method": "", "original": orig, "sample": "", "updated": upd, "update_date": "",
                         "note": "", "grade": "", "size_values": []})
        s = settings()
        m = s["template_map"]["產樣"]
        for wide in (False, True):
            tpl = EXPECTED
            if wide:  # 範本第 2 組也畫到 K 欄（9 欄）
                wb = openpyxl.load_workbook(EXPECTED)
                ws0, side = wb["產樣"], Side(style="thin")
                for c in ("J", "K"):
                    for r in range(m["blocks"][1]["name_row"], m["blocks"][1]["update_row"] + 1):
                        ws0[f"{c}{r}"].border = Border(left=side, right=side, top=side, bottom=side)
                tpl = Path(s["output_dir"]) / "wide_tpl.xlsx"
                wb.save(tpl)
            data = service.normalize(copy.deepcopy(FIX))
            data["measurements"] = copy.deepcopy(meas)
            out = Path(s["output_dir"]) / f"pants_{wide}.xlsx"
            rep = excel_fill.fill(tpl, out, {"data": data, "review": {}, "crop_files": {}, "photos": []}, s)
            ws = openpyxl.load_workbook(out)["產樣"]
            got = [ws.cell(r, c).value for r in range(1, ws.max_row + 1) for c in range(3, 12)]
            for p in names:
                self.assertIn(p, got, f"wide={wide} 缺 {p}")
            self.assertFalse(any("沒有寫入" in w for w in rep.warnings), rep.warnings)


@unittest.skipUnless(EXPECTED, "缺少範例檔")
class TestExcelQtyUnits(unittest.TestCase):
    """數量寫成「1000P」、訂單量寫成「1,800 PCS」時，製單工作表要和純數字逐格相同。"""

    def test_same_as_plain(self):
        s = settings()
        out = {}
        for tag, conv in (("plain", lambda q: q), ("unit", lambda q: f"{q}P")):
            data = service.normalize(copy.deepcopy(FIX))
            for c in data["colors"]:
                c["qty"] = conv(c["qty"])
            if tag == "unit":
                data["order_qty"] = f"{int(calc.qty_value(data['order_qty'])):,} PCS"
            job = {"data": data, "review": {}, "crop_files": {}, "photos": []}
            path = Path(s["output_dir"]) / f"{tag}.xlsx"
            rep = excel_fill.fill(EXPECTED, path, job, s)
            out[tag] = (openpyxl.load_workbook(path)["製單"], rep)
        a, b = out["plain"][0], out["unit"][0]
        diffs = [f"{c.coordinate} {c.value!r} != {b[c.coordinate].value!r}" for row in a.iter_rows() for c in row
                 if c.value != b[c.coordinate].value]
        self.assertEqual(diffs, [])
        self.assertEqual(out["unit"][1].warnings, out["plain"][1].warnings)


@unittest.skipUnless(OLD_TPL, "缺少舊範本")
class TestOtherTemplate(unittest.TestCase):
    """換一份列數不同的範本（原版：尺寸表多三列、產樣多副料評語）也要能填。"""

    def test_fill_old_layout(self):
        s = settings()
        job = {"data": service.normalize(copy.deepcopy(FIX)), "review": {"notice": ["*測試"]}, "crop_files": {}, "photos": []}
        out = Path(s["output_dir"]) / "old.xlsx"
        rep = excel_fill.fill(OLD_TPL, out, job, s)
        ws = openpyxl.load_workbook(out)["尺寸表"]
        self.assertEqual(ws["A7"].value, "胸圍")
        self.assertEqual(ws["A19"].value, "帽繩長")
        self.assertIsNone(ws["A20"].value)  # 舊款多出來的列已清空
        self.assertEqual(ws["A25"].value, "●請貴司版師確認以上跳法是否正確，若有問題請建議我司修正!")
        sp = openpyxl.load_workbook(out)["產樣"]
        self.assertEqual(sp["E79"].value, "*測試")
        self.assertIsNone(sp["E84"].value)  # 舊款的副料評語已清
        self.assertEqual(sp["E86"].value, "*請提供大貨布來確認，以免耽誤成衣交期。")
        self.assertFalse([w for w in rep.warnings if "沒有寫入" in w])


if __name__ == "__main__":
    unittest.main()
