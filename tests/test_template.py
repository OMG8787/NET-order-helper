"""範本路徑：失效的舊路徑改用資料夾裡唯一的範本（2026-12-07：打包版輸出帶出 71-15-204 洋裝的舊照片）。"""
import shutil
import tempfile
import unittest
from pathlib import Path

from app import store


class TestTemplateFallback(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.orig = (store.DATA, store.JOBS, store.SETTINGS_FILE)
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.tmp, self.tmp / "jobs", self.tmp / "s.json"
        (self.tmp / "templates").mkdir()
        self.blank = self.tmp / "templates" / "空白資料.xlsx"
        self.blank.write_bytes(b"blank")

    def tearDown(self):
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_stale_path_uses_only_template(self):
        store.save_settings({"template_path": str(self.tmp / "templates" / "71-15-204 舊成品.xlsx")})
        self.assertEqual(Path(store.load_settings()["template_path"]), self.blank)

    def test_excel_lock_file_ignored(self):
        (self.tmp / "templates" / "~$空白資料.xlsx").write_bytes(b"lock")  # 範本用 Excel 開著時的暫存檔
        store.save_settings({"template_path": ""})
        self.assertEqual(Path(store.load_settings()["template_path"]), self.blank)

    def test_existing_path_kept(self):
        other = self.tmp / "templates" / "另一份.xlsx"
        other.write_bytes(b"x")
        store.save_settings({"template_path": str(other)})
        self.assertEqual(Path(store.load_settings()["template_path"]), other)

    def test_two_templates_stale_means_unset(self):
        (self.tmp / "templates" / "另一份.xlsx").write_bytes(b"x")
        store.save_settings({"template_path": str(self.tmp / "templates" / "不見了.xlsx")})
        self.assertEqual(store.load_settings()["template_path"], "")  # 不確定用哪份就不猜，畫面顯示尚未設定


if __name__ == "__main__":
    unittest.main()
