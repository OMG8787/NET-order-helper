"""等待畫面的「停止」（2026-12-07 使用者：「我需要有停止按鈕，不然一直跑不會停」）。"""
import threading
import unittest

from app import ai, service


def _settings():
    return {"ai_chain": ["gemini:m1", "gemini:m2"], "api_keys": {"gemini": ["k1", "k2"]}, "providers": {"gemini": {}}}


class TestStop(unittest.TestCase):
    def tearDown(self):
        service._TL.__dict__.clear()
        service.ACTIVE.clear()

    def test_result_discarded_when_stopped_while_waiting(self):
        """等 AI 回應時按停止：回應回來後丟掉，不交給後面的流程寫回工作。"""
        service.begin_run("J1", "extract")

        def fake(settings, *a, info=None, **kw):
            service.cancel_run("J1")  # 模擬：AI 還沒回來，使用者就按了停止
            return {"style_no": "X"}

        with self.assertRaises(ai.Cancelled):
            service.call_ai(fake, {})

    def test_not_stopped_returns_normally(self):
        service.begin_run("J1", "extract")
        out, _ = service.call_ai(lambda s, *a, info=None, **k: {"ok": 1}, {})
        self.assertEqual(out, {"ok": 1})

    def test_new_run_supersedes_old_thread(self):
        """舊一輪還卡在等 AI 時，同一份工作又開新的一輪：舊的那輪算已停止，新的不受影響。"""
        old = {}
        ready, go = threading.Event(), threading.Event()

        def old_run():
            service.begin_run("J1", "extract")
            ready.set(); go.wait(5)
            old["stopped"] = service._stopped()

        t = threading.Thread(target=old_run); t.start()
        ready.wait(5)
        service.begin_run("J1", "extract")  # 這個執行緒＝新的一輪
        go.set(); t.join(5)
        self.assertTrue(old["stopped"])
        self.assertFalse(service._stopped())

    def test_call_stops_retrying_and_switching(self):
        """按停止後，ai._call 不再重試、不再換金鑰／模型。"""
        calls, flag = [], {"stop": False}

        def busy(key, model, *a):
            calls.append((key, model))
            flag["stop"] = True  # 第一次呼叫期間按了停止
            raise RuntimeError("503 UNAVAILABLE")

        real = ai._fn
        ai._fn = lambda p: busy
        self.addCleanup(setattr, ai, "_fn", real)
        with self.assertRaises(ai.Cancelled):
            ai._call(_settings(), "sys", "hi", [], {}, "x", info={"stopped": lambda: flag["stop"]}, retry_delays=(0, 0))
        self.assertEqual(calls, [("k1", "m1")])

    def test_cancelled_is_not_aierror(self):
        """複檢流程用 except AIError 吞錯誤；停止不可被吞掉，否則會繼續跑第 3 次。"""
        self.assertFalse(issubclass(ai.Cancelled, ai.AIError))

    def test_cancel_without_run(self):
        self.assertEqual(service.cancel_run("nope"), {"ok": True, "stopped": False, "kept": False})


class TestStageStop(unittest.TestCase):
    """辨識＋複檢跑到一半按停止：第 1 次讀完後＝保留第 1 次結果；被停掉的那輪之後不可再存檔（會蓋掉使用者改的）。"""

    def setUp(self):
        import shutil, tempfile
        from pathlib import Path
        from app import store
        self.store, self.tmp = store, Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        orig = (store.DATA, store.JOBS, store.SETTINGS_FILE)
        self.addCleanup(lambda: setattr(store, "DATA", orig[0]) or setattr(store, "JOBS", orig[1])
                        or setattr(store, "SETTINGS_FILE", orig[2]))
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.tmp, self.tmp / "jobs", self.tmp / "s.json"
        store.save_settings({"verify_enabled": True})
        store.job_dir("J").mkdir(parents=True, exist_ok=True)
        store.save_job({"id": "J", "data": {}, "log": [], "outputs": [], "photos": [], "review": {},
                        "pages": [str(self.tmp / "p1.jpg")]})
        for name, fake in (("record_ai", lambda *a, **k: None), ("make_crops", lambda *a, **k: None)):
            real = getattr(service, name)
            setattr(service, name, fake)
            self.addCleanup(setattr, service, name, real)
        self.addCleanup(service.ACTIVE.clear)

    def run_with(self, stop_on_call):
        """第 stop_on_call 次 AI 呼叫時卡住，主執行緒按停止後才放行。回傳 (背景執行緒的例外, cancel 結果)。"""
        n, waiting, release, res = [0], threading.Event(), threading.Event(), {}

        def fake_extract(settings, *a, info=None, **kw):
            n[0] += 1
            if n[0] == stop_on_call:
                waiting.set(); release.wait(5)
            return {"style_no": f"第{n[0]}次", "doubts": []}

        real = ai.extract
        ai.extract = fake_extract
        self.addCleanup(setattr, ai, "extract", real)

        def bg():
            try:
                service.run_extract("J")
            except Exception as e:
                res["err"] = e
        t = threading.Thread(target=bg); t.start()
        self.assertTrue(waiting.wait(5))
        r = service.cancel_run("J")
        job = self.store.load_job("J")
        job["review"]["note"] = "使用者手動改的"  # 停止後、舊一輪還沒回來前，使用者改了資料
        self.store.save_job(job)
        release.set(); t.join(5)
        return res.get("err"), r

    def test_stop_during_verify_keeps_first_read(self):
        err, r = self.run_with(stop_on_call=2)  # 第 2 次＝複檢
        self.assertIsInstance(err, ai.Cancelled)
        self.assertTrue(r["kept"])
        job = self.store.load_job("J")
        self.assertEqual(job["data"]["style_no"], "第1次")
        self.assertEqual(job["verify"]["status"], "pending")
        self.assertEqual(job["review"]["note"], "使用者手動改的")  # 舊一輪沒有回頭存檔
        self.assertTrue(all(s["state"] != "running" for s in service.PROGRESS["J"]["steps"]))

    def test_stop_during_first_read_discards(self):
        err, r = self.run_with(stop_on_call=1)
        self.assertIsInstance(err, ai.Cancelled)
        self.assertFalse(r["kept"])
        job = self.store.load_job("J")
        self.assertNotIn("style_no", job["data"])
        self.assertNotIn("verify", job)
        self.assertEqual(job["review"]["note"], "使用者手動改的")


if __name__ == "__main__":
    unittest.main()
