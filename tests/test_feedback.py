"""反饋：存成 .md（含截圖、環境、目前工作），不可寫入 API Key。"""
import base64
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import service, store  # noqa: E402

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode()


class TestFeedback(unittest.TestCase):
    def test_save(self):
        s = store.load_settings()
        s["api_keys"] = {"gemini": "SECRET-KEY-123"}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(store, "FEEDBACK", Path(d)), \
                mock.patch.object(store, "load_settings", return_value=s):
            r = service.save_feedback("尺寸表 100 碼錯了", "問題", "", [PNG])
            md = Path(r["path"]).read_text(encoding="utf-8")
            self.assertIn("# 反饋：問題", md)
            self.assertIn("尺寸表 100 碼錯了", md)
            self.assertEqual(len(r["images"]), 1)
            self.assertTrue((Path(d) / r["images"][0]).exists())
            self.assertIn(f"]({r['images'][0]})", md)
            self.assertNotIn("SECRET-KEY-123", md)

    def test_empty_rejected(self):
        with self.assertRaises(ValueError):
            service.save_feedback("  ", "問題")


if __name__ == "__main__":
    unittest.main()
