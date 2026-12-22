"""自動更新：版號比較、GitHub Release 解析、換檔批次檔；發佈 zip 不帶金鑰與紀錄。"""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import updater  # noqa: E402
import release  # noqa: E402


class TestVersion(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(updater.is_newer("v1.2.0", "1.1.9"))
        self.assertTrue(updater.is_newer("1.10.0", "1.9.3"))  # 不能用字串比
        self.assertFalse(updater.is_newer("v1.1.0", "1.1.0"))
        self.assertFalse(updater.is_newer("1.0.9", "1.1.0"))
        self.assertEqual(updater.parse_version("v2"), (2, 0, 0))


class TestLatest(unittest.TestCase):
    def fake(self, body):
        r = io.BytesIO(json.dumps(body).encode())
        r.__enter__ = lambda *a: r
        r.__exit__ = lambda *a: None
        return mock.patch("urllib.request.urlopen", return_value=r)

    def test_parse_release(self):
        body = {"tag_name": "v1.3.0", "body": "改了 X", "assets": [
            {"name": "notes.txt", "browser_download_url": "u1"}, {"name": "NET製單助手-1.3.0.zip", "browser_download_url": "u2"}]}
        with self.fake(body):
            self.assertEqual(updater.latest("a/b"), {"version": "1.3.0", "zip": "u2", "notes": "改了 X"})

    def test_no_repo_or_offline(self):
        self.assertIsNone(updater.latest(""))
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            self.assertIsNone(updater.latest("a/b"))

    def test_not_frozen_never_updates(self):
        with mock.patch.object(updater, "latest") as m:
            self.assertIsNone(updater.check_in_background())
            m.assert_not_called()
        with self.assertRaises(RuntimeError):
            updater.apply_update({"version": "9.9.9", "zip": "u"})

    def test_found_update_is_only_offered_not_applied(self):
        """使用者 2026-12-07：「不要自動更新使用者端的版本，要詢問是否更新」→ 查到新版只記下來，不下載、不換檔。"""
        updater.AVAILABLE.clear()
        rel = {"version": "9.9.9", "zip": "u", "notes": "說明"}
        with mock.patch.object(updater.sys, "frozen", True, create=True),                 mock.patch.object(updater, "latest", return_value=rel),                 mock.patch.object(updater, "_download") as dl, mock.patch.object(updater.subprocess, "Popen") as po:
            updater.check_in_background().join(5)
            dl.assert_not_called()
            po.assert_not_called()
        self.assertEqual(updater.AVAILABLE, rel)
        updater.AVAILABLE.clear()

    def test_same_version_not_offered(self):
        updater.AVAILABLE.clear()
        with mock.patch.object(updater.sys, "frozen", True, create=True),                 mock.patch.object(updater, "latest", return_value={"version": updater.VERSION, "zip": "u"}):
            updater.check_in_background().join(5)
        self.assertEqual(updater.AVAILABLE, {})


class TestScript(unittest.TestCase):
    def test_keeps_data(self):
        tmp = Path(tempfile.mkdtemp())
        updater.write_script(tmp / "new" / "NET製單助手", r"D:\app\NET製單助手", "NET製單助手.exe", 1234, tmp / "u.bat", tmp)
        s = (tmp / "u.bat").read_text(encoding="utf-8")
        self.assertIn("/XD data", s)  # data（金鑰、工作、範本）不覆蓋
        self.assertIn('PID eq 1234', s)
        self.assertIn(r'start "" "D:\app\NET製單助手\NET製單助手.exe"', s)


class TestReleaseZip(unittest.TestCase):
    def test_zip_excludes_keys(self):
        tmp = Path(tempfile.mkdtemp())
        dist = tmp / "NET製單助手"
        for rel in ("NET製單助手.exe", "_internal/x.dll", "data/templates/a.xlsx", "data/settings.json",
                    "data/ai_usage.json", "data/jobs/1/job.json", "manual/01.jpg"):
            (dist / rel).parent.mkdir(parents=True, exist_ok=True)
            (dist / rel).write_text("x")
        with mock.patch.object(release, "DIST", dist), mock.patch.object(release, "ROOT", tmp):
            (tmp / "dist").mkdir()
            z = release.make_zip("9.9.9")
        names = set(zipfile.ZipFile(z).namelist())
        # 公開 repo：data 整個不放（範本含人名廠商、settings.json 含金鑰）
        self.assertEqual(names, {"NET製單助手/NET製單助手.exe", "NET製單助手/_internal/x.dll", "NET製單助手/manual/01.jpg"})


if __name__ == "__main__":
    unittest.main()
