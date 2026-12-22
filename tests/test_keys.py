"""金鑰命名＋AI 使用順序每一項可指定金鑰（2026-12-07）。
使用者原話：「AI使用我希望調整成可以設定APIKEY順序，現在是只能選模型，使用相同KEY然後排序順序，我希望改成可以設置，
然後金鑰本身存入的時候要可以命名，這樣才知道此金鑰使用哪裡的，可以自由打"VIVI的金鑰"、"ABC專用"」
1.服務商、模型A、金鑰A(VIVI的金鑰) 2.服務商、模型B、金鑰A(VIVI的金鑰) 3.服務商、模型A、金鑰B(ABC專用)
4.服務商、模型C、金鑰A(VIVI的金鑰) 5.服務商、模型D、金鑰C(...)"""
import json
import shutil
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from app import ai, server, service, store

FP = ai.key_fp


class TestChainWithKeys(unittest.TestCase):
    def setUp(self):
        self.s = {"api_keys": {"gemini": ["kA", "kB", "kC"]}, "key_names": {FP("kA"): "VIVI的金鑰", FP("kB"): "ABC專用"},
                  "ai_chain": [f"gemini:gemini-a#{FP('kA')}", f"gemini:gemini-b#{FP('kA')}", f"gemini:gemini-a#{FP('kB')}",
                               f"gemini:gemini-c#{FP('kA')}", f"gemini:gemini-d#{FP('kC')}"]}

    def test_user_example_order(self):
        self.assertEqual([(o[2], o[3]) for o in ai.chain(self.s)],
                         [("gemini-a", 0), ("gemini-b", 0), ("gemini-a", 1), ("gemini-c", 0), ("gemini-d", 2)])
        self.assertEqual(ai.chain_entries(self.s), [("gemini", "gemini-a"), ("gemini", "gemini-b"), ("gemini", "gemini-c"),
                                                    ("gemini", "gemini-d")])  # 用量表：模型不重複

    def test_without_key_is_old_behaviour_and_deleted_key_falls_back(self):
        s = dict(self.s, ai_chain=["gemini:gemini-a", "gemini:gemini-b#deadbeef"])
        self.assertEqual([(o[2], o[3]) for o in ai.chain(s)],
                         [("gemini-a", 0), ("gemini-a", 1), ("gemini-a", 2), ("gemini-b", 0), ("gemini-b", 1), ("gemini-b", 2)])

    def test_call_uses_picked_key_and_reports_name(self):
        used = []
        real = ai._gemini

        def f(key, model, *a, **k):
            used.append((key, model))
            if key == "kA":
                raise Exception("429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel")
            return '{"improve": [], "notice": []}'
        ai._gemini = f
        self.addCleanup(setattr, ai, "_gemini", real)
        info, tried = {}, []
        ai._call(dict(self.s, ai_chain=self.s["ai_chain"][:3]), "", "", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
        self.assertEqual(used, [("kA", "gemini-a"), ("kA", "gemini-b"), ("kB", "gemini-a")])
        self.assertEqual((info["model"], info["key_name"], info["rank"]), ("gemini-a", "ABC專用", 3))
        self.assertIn("金鑰1（VIVI的金鑰）", " ".join(info["skipped"]))
        self.assertIn("金鑰2（ABC專用）", service.ai_note(info))


class TestSaveFromSettingsPage(unittest.TestCase):
    """設定頁送出：金鑰帶名稱、使用順序用「@第幾支」指定 → 存成「#指紋」；刪掉的金鑰名稱與指定一起清掉。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        orig = (store.DATA, store.JOBS, store.SETTINGS_FILE)
        self.addCleanup(lambda: setattr(store, "DATA", orig[0]) or setattr(store, "JOBS", orig[1])
                        or setattr(store, "SETTINGS_FILE", orig[2]))
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.tmp, self.tmp / "jobs", self.tmp / "s.json"
        store.save_settings({"api_keys": {"gemini": ["kA", "kB"]}, "ai_chain": ["gemini:gemini-2.5-flash"]})
        self.srv = server.make_server(0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def post(self, path, body):
        req = urllib.request.Request(self.url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req).read())

    def test_names_and_picked_keys(self):
        # 畫面：金鑰順序改成 B、A，再加一支新的 C；B 叫 ABC專用、A 叫 VIVI的金鑰；第 1 個用 A（畫面第 2 支）、第 2 個用新的 C
        r = self.post("/api/settings", {
            "api_keys": {"gemini": [{"keep": 1, "name": "ABC專用"}, {"keep": 0, "name": " VIVI的金鑰 "}, {"new": "kC", "name": ""}]},
            "ai_chain": ["gemini:gemini-2.5-flash@1", "gemini:gemini-2.5-pro@2", "gemini:gemini-2.5-flash-lite"]})
        s = store.load_settings()
        self.assertEqual(s["api_keys"]["gemini"], ["kB", "kA", "kC"])
        self.assertEqual(s["key_names"], {FP("kB"): "ABC專用", FP("kA"): "VIVI的金鑰"})
        self.assertEqual(s["ai_chain"], [f"gemini:gemini-2.5-flash#{FP('kA')}", f"gemini:gemini-2.5-pro#{FP('kC')}",
                                         "gemini:gemini-2.5-flash-lite"])
        pub = r["settings"]
        self.assertEqual(pub["key_fps"]["gemini"], [FP("kB"), FP("kA"), FP("kC")])
        self.assertEqual(pub["chain_resolved"][0], f"gemini:gemini-2.5-flash#{FP('kA')}")
        self.assertNotIn("kA", json.dumps(pub["key_names"]))  # 畫面只拿到指紋與名稱，不含金鑰
        # 再存一次：刪掉 A（畫面只剩 B、C），指定 A 的那一項變成「全部依序」，A 的名稱清掉
        self.post("/api/settings", {"api_keys": {"gemini": [{"keep": 0, "name": "ABC專用"}, {"keep": 2, "name": "公司"}]},
                                    "ai_chain": [f"gemini:gemini-2.5-flash#{FP('kA')}", "gemini:gemini-2.5-pro@1"]})
        s = store.load_settings()
        self.assertEqual(s["key_names"], {FP("kB"): "ABC專用", FP("kC"): "公司"})
        self.assertEqual(s["ai_chain"], ["gemini:gemini-2.5-flash", f"gemini:gemini-2.5-pro#{FP('kC')}"])


if __name__ == "__main__":
    unittest.main()
