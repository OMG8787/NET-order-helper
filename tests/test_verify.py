"""複檢、分頁重新辨識、多支金鑰、AI 用量：用假的 AI（不連網、不花費），資料寫到暫存資料夾。"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import ai, service, store, verify  # noqa: E402

BASE = {"style_no": "71-1", "product_name": "背心", "order_qty": "600", "sizes": [{"name": "90", "ratio": "1", "struck": False},
        {"name": "100", "ratio": "1", "struck": False}], "colors": [{"code": "313", "name": "淺粉紅", "qty": "300", "ratio": "", "swatch": ""}],
        "measurements": [{"part": "胸圍", "method": "", "original": "13", "sample": "V", "updated": "", "update_date": "",
                          "note": "", "grade": "", "size_values": []}], "remarks": [], "doubts": []}


def variant(**kw):
    d = copy.deepcopy(BASE)
    for k, v in kw.items():
        if k == "qty":
            d["colors"][0]["qty"] = v
        elif k == "chest":
            d["measurements"][0]["original"] = v
        else:
            d[k] = v
    return d


class TempStore(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.orig = (store.DATA, store.JOBS, store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE, ai._gemini)
        store.DATA, store.JOBS = self.tmp, self.tmp / "jobs"
        store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE = self.tmp / "s.json", self.tmp / "q.json", self.tmp / "u.json"
        store.save_settings({"api_keys": {"gemini": ["k1"]}, "provider": "gemini", "models": {"gemini": "gemini-a"},
                             "backup_models": {"gemini": ""}, "ai_chain": []})
        self.calls = []

    def tearDown(self):
        store.DATA, store.JOBS, store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE, ai._gemini = self.orig

    def fake(self, replies):
        """replies：依呼叫順序回傳的 dict（或 Exception）。"""
        def f(key, model, system, text, imgs, schema, name):
            self.calls.append(name)
            r = replies.pop(0)
            if isinstance(r, Exception):
                raise r
            return json.dumps(r), {"usage": {"input": 1000, "output": 200, "total": 1200}, "rate": {}}
        ai._gemini = f

    def job(self, data=None):
        job = store.new_job("a.pdf")
        p = store.job_dir(job["id"]) / "pages" / "p1.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        from PIL import Image
        Image.new("RGB", (10, 10), "white").save(p)
        job["pages"] = [str(p)]
        if data:
            job["data"] = service.normalize(copy.deepcopy(data))
        store.save_job(job)
        return job


class TestCompare(unittest.TestCase):
    def test_same_after_normalize(self):
        a = variant(chest="16 1/2")
        b = variant(chest="16  1/2")
        b["style_no"] = "７１-1"  # 全形
        self.assertEqual(verify.diff(a, b), {})

    def test_diff_sections(self):
        d = verify.diff(BASE, variant(qty="800", chest="14"))
        self.assertEqual(d, {"qty": ["顏色 #313"], "size": ["部位 胸圍"]})

    def test_vote_majority_and_unresolved(self):
        merged, un = verify.vote(variant(qty="300"), variant(qty="800"), variant(qty="800"), "qty")
        self.assertEqual(merged["colors"][0]["qty"], "800")  # 第 2、3 次相同 → 採用
        self.assertEqual(un, [])
        merged, un = verify.vote(variant(chest="13"), variant(chest="14"), variant(chest="15"), "size")
        self.assertEqual(merged["measurements"][0]["original"], "13")  # 三次都不同 → 保留第一次
        self.assertEqual(un[0][0], "部位 胸圍")
        self.assertIn("複檢 3 次讀到不同", verify.unresolved_doubts("size", un)[0]["reason"])

    def test_vote_add_and_remove_items(self):
        two = variant()
        two["colors"].append({"code": "701", "name": "淺藍", "qty": "300", "ratio": "", "swatch": ""})
        merged, _ = verify.vote(BASE, two, copy.deepcopy(two), "qty")
        self.assertEqual([c["code"] for c in merged["colors"]], ["313", "701"])  # 兩次都有 → 補上
        merged, _ = verify.vote(two, BASE, copy.deepcopy(BASE), "qty")
        self.assertEqual([c["code"] for c in merged["colors"]], ["313"])  # 兩次都沒有 → 拿掉

    def test_doubt_section(self):
        self.assertEqual(verify.doubt_section("顏色 #313 數量"), "qty")
        self.assertEqual(verify.doubt_section("胸圍", BASE), "size")
        self.assertEqual(verify.doubt_section("成衣交期"), "basic")
        self.assertEqual(verify.doubt_section("尺寸 部位 胸圍"), "size")


class TestKeys(unittest.TestCase):
    def test_merge_keys(self):
        cur = ["aaa111", "bbb222"]
        self.assertEqual(store.merge_keys(cur, [{"keep": 1}, {"keep": 0}]), ["bbb222", "aaa111"])  # 排序
        self.assertEqual(store.merge_keys(cur, [{"keep": 0}, {"new": "ccc333"}]), ["aaa111", "ccc333"])  # 刪第 2 支、加新的
        self.assertEqual(store.merge_keys(cur, [{"new": "已設定 …b222"}, {"new": " "}]), [])
        self.assertEqual(store.merge_keys("old", ""), ["old"])  # 舊版畫面：空白＝保留
        self.assertEqual(store.merge_keys("old", "new1"), ["new1"])

    def test_public_masks(self):
        out = store.public_settings({"api_keys": {"gemini": ["aaaa1234", "bbbb5678"], "openai": "zz9999"},
                                     "verify_ai": {"key": "vvvv0000"}})
        self.assertEqual(out["api_keys"], {"gemini": ["已設定 …1234", "已設定 …5678"], "openai": ["已設定 …9999"]})
        self.assertEqual(out["verify_ai"]["key"], "已設定 …0000")


class TestUsage(TempStore):
    def test_usage_recorded_and_remaining(self):
        self.fake([variant()])
        job = self.job()
        store.save_settings({"free_limits": {"gemini": {"gemini-a": 20}}})
        service.run_extract(job["id"])
        job = store.load_job(job["id"])
        self.assertEqual(job["ai_calls"][0]["total"], 1200)
        self.assertIn("1,200 tokens", " | ".join(job["log"][-4:]))  # 字元辨識可能多一行紀錄
        u = service.usage_summary(store.load_settings())["gemini"]
        row = u["models"][0]
        self.assertEqual((row["model"], row["limit"], row["keys"][0]["requests"], row["keys"][0]["remaining"]),
                         ("gemini-a", 20, 1, 19))
        self.assertGreater(u["reset"], 0)


class TestAverage(TempStore):
    def test_rolling_window_and_run_average(self):
        day = 86400
        t0 = 1_800_000_000
        # 第 1 天：一次辨識 2 次呼叫（含複檢）共 3000；第 3 天：一次辨識 1 次呼叫 1000
        for run, t, tot in (("r1", t0, 1000), ("r1", t0, 2000), ("r2", t0 + 2 * day, 1000)):
            store.add_call({"run": run, "type": "extract", "kind": "extract", "prov": "gemini", "model": "gemini-a",
                            "total": tot}, 7, now=t)
        st = service.usage_stats({"usage_keep_days": 7}, now=t0 + 3 * day)
        ex = st["types"]["extract"]
        self.assertEqual((ex["runs"], ex["avg_tokens"], ex["avg_calls"]), (2, 2000, 1.5))
        self.assertEqual(st["models"]["gemini|gemini-a"]["avg_tokens"], 1333)
        # 第 8 天：第 1 天的紀錄不算了，平均只剩第 3 天那次
        st = service.usage_stats({"usage_keep_days": 7}, now=t0 + 7 * day + 1)
        self.assertEqual((st["types"]["extract"]["runs"], st["types"]["extract"]["avg_tokens"]), (1, 1000))
        # 寫入新紀錄時，超過 7 天的會從檔案刪掉
        store.add_call({"run": "r3", "type": "extract", "prov": "gemini", "model": "gemini-a", "total": 500}, 7, now=t0 + 8 * day)
        self.assertEqual([c["run"] for c in store.load_usage()["calls"]], ["r2", "r3"])

    def test_usage_retention_separate_from_job_retention(self):
        # 使用者 2026-12-11：「token用量歷史紀錄也要優化，他是跟隨本日紀錄欄位的」→ 用量保留天數跟工作紀錄保留天數分開
        day = 86400
        t0 = 1_800_000_000
        store.add_call({"run": "old", "type": "extract", "prov": "gemini", "model": "gemini-a", "total": 100}, 90, now=t0)
        st = service.usage_stats({"keep_days": 7}, now=t0 + 30 * day)  # 工作紀錄只留 7 天，不影響用量（預設 90 天）
        self.assertEqual((st["days"], st["calls"]), (90, 1))
        st = service.usage_stats({"usage_keep_days": 0}, now=t0 + 400 * day)  # 0＝永久保留、算全部
        self.assertEqual((st["days"], st["calls"]), (0, 1))
        store.add_call({"run": "new", "type": "extract", "prov": "gemini", "model": "gemini-a", "total": 100}, 0, now=t0 + 400 * day)
        self.assertEqual(len(store.load_usage()["calls"]), 2)  # 0 不刪
        for i in range(5):  # 每日用量依設定保留最近 N 個日期
            store.add_usage("gemini", "f", "gemini-a", {"total": 1}, None, f"2026-12-0{i + 1}", keep_days=3)
        self.assertEqual(sorted(store.load_usage()["days"]), ["2026-12-03", "2026-12-04", "2026-12-05"])
        store.add_usage("gemini", "f", "gemini-a", {"total": 1}, None, "2026-12-06", keep_days=0)
        self.assertEqual(len(store.load_usage()["days"]), 4)

    def test_estimate_runs(self):
        st = {"file_tokens": 3000, "file_calls": 2}
        # 每份檔案約 3000 tokens、2 次呼叫：剩 10000 tokens → 3 份；剩 9 次呼叫 → 4 份；取小的
        self.assertEqual(service.estimate_runs(st, 10000, 9), 3)
        self.assertEqual(service.estimate_runs(st, None, 9), 4)  # 只有次數上限
        self.assertEqual(service.estimate_runs(st, 4000), 1)
        self.assertIsNone(service.estimate_runs({"file_tokens": None, "file_calls": None}, 5000))

    def test_per_file_average_user_example(self):
        # 使用者 2026-12-11：「數據只有4天，分別讀取檔案數量2、3、1、5個檔案紀錄，他就會把總使用量除11」
        day, t0, n = 86400, 1_800_000_000, 0
        for d, files in enumerate((2, 3, 1, 5)):
            for f in range(files):
                n += 1
                job = f"2026120{d + 1}-1000{f:02d}-ab{n:02d}"
                store.add_call({"run": f"{job}-101010000000", "job": job, "type": "extract", "prov": "gemini", "model": "gemini-a",
                                "total": 1000}, 90, now=t0 + d * day)
                if n % 2:  # 一半的檔案多一次複檢呼叫
                    store.add_call({"run": f"{job}-101010000000", "job": job, "type": "extract", "prov": "gemini",
                                    "model": "gemini-a", "total": 1000}, 90, now=t0 + d * day + 1)
        store.add_call({"run": "20261201-100000-ab01-extract", "type": "comment", "prov": "gemini", "model": "gemini-a",
                        "total": 600}, 90, now=t0 + 5)  # 舊紀錄沒有 job：從 run 取，算同一份檔案
        st = service.usage_stats({}, now=t0 + 4 * day)
        self.assertEqual(st["files"], 11)
        self.assertEqual(st["file_tokens"], round((11 * 1000 + 6 * 1000 + 600) / 11))
        self.assertEqual(st["file_calls"], round(18 / 11, 2))

    def test_forecast_follows_chain_slots(self):
        # 使用順序：gemini-a（金鑰1→金鑰2）→ gemini-b 只用金鑰2；每份 2000 tokens；gemini-a 每日 10000、gemini-b 每日 5000
        store.save_settings({"api_keys": {"gemini": ["k1", "k2"]}, "ai_chain": ["gemini:gemini-a", f"gemini:gemini-b#{ai.key_fp('k2')}"],
                             "free_token_limits": {"gemini": {"gemini-a": 10000, "gemini-b": 5000}}})
        import time
        now = time.time()
        store.add_call({"run": "j1-1", "job": "j1", "prov": "gemini", "model": "gemini-a", "total": 2000}, 90, now=now - 10)
        store.add_usage("gemini", ai.key_fp("k1"), "gemini-a", {"total": 6000}, None, ai.quota_day("gemini", now))
        s = store.load_settings()
        f = service.usage_forecast(s, service.usage_summary(s, now))
        self.assertEqual([(x["model"], x["key"], x["est"]) for x in f["slots"]],
                         [("gemini-a", 1, 2), ("gemini-a", 2, 5), ("gemini-b", 2, 2)])
        self.assertEqual((f["current"], f["now_files"], f["total_files"], f["unknown"]), (0, 2, 9, 0))
        store.mark_quota("gemini", {ai.quota_key("gemini-a", "k1"): now + 3600})  # 金鑰1 今天用完 → 目前換到第 2 格
        f = service.usage_forecast(s, service.usage_summary(s, now))
        self.assertEqual((f["current"], f["now_files"], f["total_files"]), (1, 5, 7))
        # 不到 1 份（est 0）的格子還是「目前」：實際呼叫只跳過被回「額度用完」的格子
        store.add_usage("gemini", ai.key_fp("k2"), "gemini-a", {"total": 9000}, None, ai.quota_day("gemini", now))
        f = service.usage_forecast(s, service.usage_summary(s, now))
        self.assertEqual((f["current"], f["now_files"], f["slots"][1]["est"]), (1, 0, 0))

    def test_extract_with_verify_counts_as_one_run(self):
        store.save_settings({"verify_enabled": True, "free_limits": {"gemini": {"gemini-a": 10}},
                             "free_token_limits": {"gemini": {"gemini-a": 12000}}})
        self.fake([variant(), variant()])
        service.run_extract(self.job()["id"])
        st = service.usage_stats(store.load_settings())
        self.assertEqual((st["types"]["extract"]["runs"], st["types"]["extract"]["avg_calls"], st["types"]["extract"]["avg_tokens"]),
                         (1, 2, 2400))
        row = service.usage_summary(store.load_settings())["gemini"]["models"][0]["keys"][0]
        # 已用 2 次、2400 tokens：tokens 剩 9600 ÷ 每次 2400 → 4；次數剩 8 ÷ 每次 2 呼叫 → 4
        self.assertEqual((row["tokens_left"], row["remaining"], row["est_runs"]), (9600, 8, 4))


class TestLearnedLimits(TempStore):
    """撞到上限（429）時記下當時用了多少，沒填每日上限就用平均回填。"""
    DAILY = Exception("429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier")

    def test_daily_hit_records_and_backfills(self):
        # 成功 3 次（每次 1200 tokens）後第 4 次撞到今日上限 → 記 3 次／3600 tokens
        self.fake([variant(), variant(), variant(), self.DAILY])
        s = store.load_settings()
        for _ in range(3):
            service.call_ai(ai.comment, s, {}, "")
        with self.assertRaises(ai.AIError):
            service.call_ai(ai.comment, s, {}, "")
        hits = store.load_usage()["limit_hits"]
        self.assertEqual([(h["model"], h["kind"], h["requests"], h["tokens"]) for h in hits], [("gemini-a", "daily", 3, 3600)])
        # 另一天撞到時是 5 次／6000 → 取最大 5 次／6000（多台電腦共用金鑰時偏低的紀錄不拉低）
        store.add_limit_hit({"prov": "gemini", "model": "gemini-a", "fp": "x", "kind": "daily", "requests": 5, "tokens": 6000})
        self.assertEqual(service.learned_limits()["gemini"]["gemini-a"]["daily"], {"requests": 5, "tokens": 6000, "n": 2})
        m = service.usage_summary(store.load_settings())["gemini"]["models"][0]
        self.assertEqual((m["limit"], m["token_limit"], m["limit_src"], m["token_limit_src"]), (5, 6000, "learned", "learned"))
        # 使用者自己填的優先
        store.save_settings({"free_limits": {"gemini": {"gemini-a": 250}}})
        m = service.usage_summary(store.load_settings())["gemini"]["models"][0]
        self.assertEqual((m["limit"], m["limit_src"], m["token_limit_src"]), (250, "user", "learned"))

    def test_learned_not_below_day_used(self):
        # 別台電腦先用掉，本機撞到時只記 2 次；但另一支金鑰某天成功用了 5 次／45963 → 推算上限至少 5 次／45963
        store.add_limit_hit({"prov": "gemini", "model": "gemini-a", "fp": "k1", "kind": "daily", "requests": 2, "tokens": 14882})
        store.add_usage("gemini", "k2", "gemini-a", {"total": 45963}, None, "2026-12-17")
        for _ in range(4):
            store.add_usage("gemini", "k2", "gemini-a", {"total": 0}, None, "2026-12-17")
        store.add_usage("gemini", "k2", "gemini-b", {"total": 99999}, None, "2026-12-17")  # 別的模型不算
        self.assertEqual(service.learned_limits()["gemini"]["gemini-a"]["daily"], {"requests": 5, "tokens": 45963, "n": 1})

    def test_minute_hit_and_no_usage_not_recorded(self):
        import time
        now = time.time()
        for i in range(3):
            store.add_call({"run": f"r{i}", "prov": "gemini", "model": "gemini-a", "fp": "f", "total": 1000}, 7, now=now - 30 + i)
        e = service.record_limit_hit({"prov": "gemini", "model": "gemini-a", "fp": "f", "kind": "rate"}, now=now)
        self.assertEqual((e["requests"], e["tokens"]), (3, 3000))
        # 今天這支金鑰還沒用過就撞到（別處用掉的）：不記
        self.assertIsNone(service.record_limit_hit({"prov": "gemini", "model": "gemini-a", "fp": "zz", "kind": "daily"}, now=now))
        self.assertEqual(len(store.load_usage()["limit_hits"]), 1)


class TestReextract(TempStore):
    def test_only_section_replaced(self):
        job = self.job(dict(BASE, doubts=[{"field": "顏色數量", "reason": "看不清"}, {"field": "成衣交期", "reason": "x"}]))
        self.fake([{"sizes": BASE["sizes"], "colors": [{"code": "313", "name": "淺粉紅", "qty": "800", "ratio": "", "swatch": ""}],
                    "doubts": []}])
        job = service.reextract_section(job["id"], "qty")
        self.assertEqual(self.calls, ["extract_qty"])
        self.assertEqual(job["data"]["colors"][0]["qty"], "800")
        self.assertEqual(job["data"]["style_no"], "71-1")  # 其他分頁不動
        self.assertEqual([d["field"] for d in job["data"]["doubts"]], ["成衣交期"])  # 只換掉件數分頁的存疑
        self.assertIn("重新辨識「尺碼・顏色・件數」完成", job["log"][-2])


class TestVerifyFlow(TempStore):
    def setUp(self):
        super().setUp()
        store.save_settings({"verify_enabled": True})

    def test_same_result_done(self):
        self.fake([variant(), variant()])
        job = service.run_extract(self.job()["id"])
        self.assertEqual(job["verify"]["status"], "done")
        self.assertEqual(self.calls, ["extraction", "extraction"])

    def test_diff_reread_majority(self):
        # 第 1 次讀 300、複檢讀 800、第 3 次重讀件數也是 800 → 改成 800；尺寸三次 13/14/15 → 讀第 4 次 16 還是不同 → 紅色
        # （使用者 2026-12-07 定的規則：三次都不同再檢查一次，第四次依然錯誤就顯示紅色）
        # 第 3 次把不一致的兩個分頁合成一次讀（頁面圖片只送一次）；第 4 次只讀還是三次都不同的尺寸
        self.fake([variant(qty="300", chest="13"), variant(qty="800", chest="14"),
                   {"sizes": BASE["sizes"], "colors": variant(qty="800")["colors"],
                    "measurements": variant(chest="15")["measurements"], "doubts": []},
                   {"measurements": variant(chest="16")["measurements"], "doubts": []}])
        job = service.run_extract(self.job()["id"])
        self.assertEqual(self.calls, ["extraction", "extraction", "extract_qty_size", "extract_size"])
        self.assertEqual(job["data"]["colors"][0]["qty"], "800")
        self.assertEqual(job["data"]["measurements"][0]["original"], "13")
        self.assertEqual((job["verify"]["status"], job["verify"]["fixed"], job["verify"]["unresolved"], job["verify"]["red"]),
                         ("done", 1, 0, 1))
        red = [d for d in job["data"]["doubts"] if d.get("level") == "red"]
        self.assertEqual(len(red), 1)
        self.assertIn("讀了 4 次都不同", red[0]["reason"])
        states = {s["id"]: s["state"] for s in service.PROGRESS[job["id"]]["steps"]}
        self.assertEqual(states["check4"], "completed")

    def test_fourth_read_matches_second(self):
        """三次 13/14/15 都不同 → 第 4 次讀到 14（跟第 2 次相同）→ 採用 14，不標顏色。"""
        self.fake([variant(chest="13"), variant(chest="14"), {"measurements": variant(chest="15")["measurements"], "doubts": []},
                   {"measurements": variant(chest="14")["measurements"], "doubts": []}])
        job = service.run_extract(self.job()["id"])
        self.assertEqual(job["data"]["measurements"][0]["original"], "14")
        self.assertEqual((job["verify"]["fixed"], job["verify"]["unresolved"], job["verify"].get("red", 0)), (1, 0, 0))
        self.assertFalse([d for d in job["data"]["doubts"] if "讀到不同" in d["reason"]])

    def test_quota_used_up_shows_pending(self):
        daily = Exception("429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier")
        self.fake([variant(), daily])
        job = service.run_extract(self.job()["id"])
        self.assertEqual(job["data"]["style_no"], "71-1")  # 第一次的結果照樣保留
        self.assertEqual(job["verify"]["status"], "pending")
        self.assertIn("今日額度用完", job["verify"]["reason"])
        self.assertIn("尚未檢查完畢", " | ".join(job["log"][-4:]))  # 字元辨識可能多一行紀錄
        states = {s["id"]: s["state"] for s in service.PROGRESS[job["id"]]["steps"]}  # 讀取畫面的進度格
        self.assertEqual(states, {"read": "completed", "check2": "failed", "check3": "skipped", "check4": "skipped", "done": "completed"})
        self.assertGreater(service.PROGRESS[job["id"]]["started"], 0)

    def test_progress_shows_model_in_use(self):
        seen = []
        job = self.job()

        def f(key, model, system, text, imgs, schema, name):
            seen.append([(s["id"], s.get("model")) for s in service.PROGRESS[job["id"]]["steps"] if s["state"] == "running"])
            return json.dumps(variant()), {"usage": {}, "rate": {}}
        ai._gemini = f
        service.run_extract(job["id"])
        self.assertEqual(seen, [[("read", "gemini-a")], [("check2", "gemini-a")]])  # 招牌顯示「gemini-a 使用中」

    def test_log_key_and_total_seconds(self):
        """使用者 2026-12-07：「需要紀錄現在用哪個KEY、然後記錄流程共跑幾秒」：只有一支、沒取名字也寫金鑰1；最後一行寫整個流程共幾秒（含複檢）。"""
        store.save_settings({"verify_enabled": True})
        self.fake([variant(), variant()])
        job = service.run_extract(self.job()["id"])
        self.assertTrue(any("AI 辨識完成（gemini 第1個 gemini-a 金鑰1，" in x for x in job["log"]), job["log"])
        self.assertRegex(job["log"][-1], r"AI 辨識＋複檢：整個流程共 \d+ 秒$")

    def test_progress_steps_follow_settings(self):
        ids = lambda s, k="extract": [x["id"] for x in service.progress_steps(s, k)]
        self.assertEqual(ids({"verify_enabled": False}), ["read", "done"])
        self.assertEqual(ids({"verify_enabled": True}), ["read", "check2", "check3", "check4", "done"])
        self.assertEqual(ids({}, "qty"), ["read", "done"])
        self.assertEqual(service.progress_steps({}, "qty")[0]["label"], "重讀尺碼・顏色・件數")

    def test_custom_verify_blank_key_uses_main_keys(self):
        s = dict(store.load_settings(), verify_mode="custom", verify_ai={"provider": "gemini", "key": "", "model": "gemini-b"})
        v = service.verify_settings(s)
        self.assertEqual((v["api_keys"], v["models"]), ({"gemini": ["k1"]}, {"gemini": "gemini-b"}))
        s["verify_ai"] = {"provider": "openai", "key": "", "model": ""}  # 那家沒有金鑰 → 沿用主要 AI
        self.assertIsNone(service.verify_settings(s))

    def test_custom_verify_ai_falls_back_to_main(self):
        store.save_settings({"verify_mode": "custom", "verify_ai": {"provider": "openai", "key": "bad", "model": "gpt-x"}})
        orig = ai._openai
        ai._openai = lambda *a, **k: (_ for _ in ()).throw(Exception("401 AuthenticationError invalid key"))
        try:
            self.fake([variant(), variant()])
            job = service.run_extract(self.job()["id"])
        finally:
            ai._openai = orig
        self.assertEqual(job["verify"]["status"], "done")  # 另設的失效 → 改用主要 AI 複檢
        self.assertTrue(any("另設的複檢 AI無法使用" in x and "改用主要 AI" in x for x in job["log"]))

    def test_verify_off_by_default(self):
        from app import defaults
        d = defaults.default_settings()
        self.assertFalse(d["verify_enabled"])
        self.assertFalse(d["auto_extract"])


if __name__ == "__main__":
    unittest.main()


class TestSettingsTransfer(TempStore):
    """設定檔匯出／匯入（換電腦用）。"""

    def make_template(self, name="範本.xlsx", content=b"tpl-A"):
        p = self.tmp / "templates" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        return p

    def test_roundtrip_to_new_computer(self):
        tpl = self.make_template()
        st = store.load_settings()["size_types"]
        st["adult"]["grade_rules"]["胸圍"] = "1/2"
        store.save_settings({"template_path": str(tpl), "ai_chain": ["gemini:gemini-a"], "size_types": st,
                             "free_limits": {"gemini": {"gemini-a": 250}}, "verify_ai": {"provider": "gemini", "key": "vk", "model": ""}})
        store.add_limit_hit({"prov": "gemini", "model": "gemini-a", "fp": "f", "kind": "daily", "requests": 240, "tokens": 9})
        out = json.loads(json.dumps(store.export_settings(True, "1.1.0")))  # 真的變成檔案內容
        self.assertNotIn("template_path", out["settings"])
        # 換到新電腦：清空 data
        import shutil
        shutil.rmtree(self.tmp)
        self.tmp.mkdir()
        r = store.import_settings(out)
        s = store.load_settings()
        self.assertEqual(ai.keys_of(s, "gemini"), ["k1"])
        self.assertEqual(s["verify_ai"]["key"], "vk")
        self.assertEqual(s["ai_chain"], ["gemini:gemini-a"])
        self.assertEqual(s["free_limits"]["gemini"]["gemini-a"], 250)
        self.assertEqual(s["size_types"]["adult"]["grade_rules"]["胸圍"], "1/2")
        self.assertEqual(Path(s["template_path"]).read_bytes(), b"tpl-A")
        self.assertEqual(len(store.load_usage()["limit_hits"]), 1)
        self.assertEqual(r["keys"], 1)

    def test_without_keys_keeps_local_keys(self):
        out = store.export_settings(False)
        self.assertNotIn("api_keys", out["settings"])  # 沒勾金鑰：整個不放進檔案（以前是放空字串）
        store.save_settings({"api_keys": {"gemini": ["local1", "local2"]}})
        r = store.import_settings(out)
        self.assertEqual(ai.keys_of(store.load_settings(), "gemini"), ["local1", "local2"])
        self.assertTrue(any("保留這台" in n for n in r["notes"]))

    def test_template_name_clash_and_bad_file(self):
        out = store.export_settings(True)
        import base64
        out["template"] = {"name": r"..\..\evil.xlsx", "data": base64.b64encode(b"new").decode()}
        out["parts"].append("template")  # 這台沒範本時匯出不列範本區；手動放進去等於有範本的檔
        self.make_template("evil.xlsx", b"old")
        store.import_settings(out)
        s = store.load_settings()
        self.assertEqual(Path(s["template_path"]).parent, self.tmp / "templates")  # 不會寫到範本資料夾外
        self.assertEqual((self.tmp / "templates" / "evil.xlsx").read_bytes(), b"old")  # 同名不同內容：另存
        self.assertEqual(Path(s["template_path"]).read_bytes(), b"new")
        with self.assertRaises(ValueError):
            store.import_settings({"settings": {}})
