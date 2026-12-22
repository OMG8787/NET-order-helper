"""AI 呼叫一定要有逾時：google-genai 不設 timeout 會無限等（2026-12-07 使用者等了十幾分鐘卡在「辨識讀取」）。"""
import socket
import threading
import time
import unittest

from app import ai


class TestGeminiTimeout(unittest.TestCase):
    def test_hanging_server_times_out_and_counts_as_busy(self):
        from google import genai
        from google.genai import types
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(5)
        self.addCleanup(srv.close)
        held = []
        threading.Thread(target=lambda: held.append(srv.accept()), daemon=True).start()
        port = srv.getsockname()[1]

        real = genai.Client

        def client(**kw):  # 換成連到不回應的本機伺服器，逾時縮成 1 秒，其餘照 ai._gemini 傳的參數
            opts = kw["http_options"]
            self.assertEqual(opts.timeout, ai.AI_TIMEOUT * 1000)
            kw["http_options"] = types.HttpOptions(timeout=1000, base_url=f"http://127.0.0.1:{port}",
                                                   retry_options=types.HttpRetryOptions(attempts=1))
            return real(**kw)

        genai.Client = client
        self.addCleanup(setattr, genai, "Client", real)
        t = time.time()
        with self.assertRaises(Exception) as cm:
            ai._gemini("k", "m", "sys", "hi", [], {"type": "object"})
        self.assertLess(time.time() - t, 30)
        self.assertEqual(ai._kind(f"{type(cm.exception).__name__}: {cm.exception}"), "timeout")


class TestTimeoutNoRetry(unittest.TestCase):
    """使用者 2026-12-15：背景辨識跑了 1600 秒還沒完。逾時不在同一個模型重試，直接換下一個；整串有總時間上限。"""
    def setUp(self):
        self.s = {"provider": "gemini", "api_keys": {"gemini": "k"}, "models": {"gemini": "m1"},
                  "backup_models": {"gemini": "m2"}}
        self.calls = []
        real = ai._gemini
        self.addCleanup(setattr, ai, "_gemini", real)

    def fake(self, plan):
        def f(key, model, *a, **k):
            self.calls.append(model)
            r = plan.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        ai._gemini = f

    def test_timeout_goes_to_next_model(self):
        self.fake([Exception("ReadTimeout: The read operation timed out"), '{"improve":[],"notice":[]}'])
        info = {}
        ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0, 0, 0))
        self.assertEqual(self.calls, ["m1", "m2"])
        self.assertIn("等太久沒有回應", info["skipped"][0])

    def test_busy_still_retries(self):
        self.fake([Exception("503 UNAVAILABLE"), '{"improve":[],"notice":[]}'])
        ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", {}, retry_delays=(0, 0, 0))
        self.assertEqual(self.calls, ["m1", "m1"])

    def test_total_limit_stops_new_calls(self):
        old = ai.AI_TOTAL
        ai.AI_TOTAL = -1  # 一開始就超過：第 1 個照試（還沒試過別的），失敗後不再開始新的
        self.addCleanup(setattr, ai, "AI_TOTAL", old)
        self.fake([Exception("503 UNAVAILABLE")] * 8)
        with self.assertRaises(ai.AIError) as cm:
            ai._call(self.s, "", "", [], ai.COMMENT_SCHEMA, "x", retry_delays=(0, 0, 0))
        self.assertEqual(self.calls, ["m1"])
        self.assertIn("整個流程已超過", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
