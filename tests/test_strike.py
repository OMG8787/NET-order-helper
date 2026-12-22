"""手寫更正（劃掉改寫）規則：辨識、分頁重讀、讀副料單都要帶給 AI（使用者存過的提示詞不會自動更新，所以規則在程式裡）。"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import ai, service, store  # noqa: E402
from test_verify import TempStore, variant  # noqa: E402


class TestStrikeRule(TempStore):
    def capture(self, reply):
        self.texts = []

        def f(key, model, system, text, imgs, schema, name):
            self.texts.append(text)
            return json.dumps(reply), {"usage": {}, "rate": {}}
        ai._gemini = f

    def test_extract_and_section_and_acc(self):
        self.capture(variant())
        job = self.job()
        service.run_extract(job["id"])
        service.reextract_section(job["id"], "size")
        s = store.load_settings()
        ai.read_acc(dict(s, _quota={}), job["pages"])
        self.assertEqual(len(self.texts), 3)
        for t in self.texts:
            self.assertIn("被劃掉", t)
            self.assertIn("原寫 X 劃掉，改為 Y", t)
        # 使用者存過的舊提示詞（不含這條規則）照樣會帶上
        store.save_settings({"extract_prompt": "舊的提示詞"})
        service.reextract_section(job["id"], "basic")
        self.assertIn(ai.STRIKE_RULE, self.texts[-1])


if __name__ == "__main__":
    unittest.main()
