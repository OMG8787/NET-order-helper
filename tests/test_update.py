"""自動更新：版號比較、GitHub Release 解析、換檔批次檔；發佈 zip 不帶金鑰與紀錄。"""
import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import server, updater  # noqa: E402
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
        rel = {"version": "9.9.9", "zip": "u", "notes": "說明"}
        with mock.patch.dict(updater.AVAILABLE, clear=True), mock.patch.object(updater, "latest_tag", return_value="9.9.9"), \
                mock.patch.object(updater, "latest", return_value=rel) as api, \
                mock.patch.object(updater, "_download") as dl, mock.patch.object(updater.subprocess, "Popen") as po:
            updater.check_once()
            updater.check_once()
            dl.assert_not_called()
            po.assert_not_called()
            api.assert_called_once()  # 同一版只用一次 API（每小時 60 次）
            self.assertEqual(updater.AVAILABLE, rel)

    def test_same_version_or_offline_not_offered(self):
        for tag in (updater.VERSION, "1.0.0", ""):
            with mock.patch.dict(updater.AVAILABLE, clear=True), mock.patch.object(updater, "latest_tag", return_value=tag), \
                    mock.patch.object(updater, "latest") as api:
                updater.check_once()
                api.assert_not_called()
                self.assertEqual(updater.AVAILABLE, {})

    def test_api_limit_builds_zip_url(self):
        """API 次數用完：用固定檔名組下載網址，照樣能更新；檔名要和 release.make_zip 一致。"""
        with mock.patch.dict(updater.AVAILABLE, clear=True), mock.patch.object(updater, "latest_tag", return_value="9.9.9"), \
                mock.patch.object(updater, "latest", return_value=None):
            updater.check_once()
            self.assertTrue(updater.AVAILABLE["zip"].endswith("/releases/download/v9.9.9/NET-order-helper-9.9.9.zip"))
        self.assertIn('f"NET-order-helper-{ver}.zip"', Path(release.__file__).read_text(encoding="utf-8"))

    def test_keeps_checking_within_five_minutes(self):
        """使用者 2026-12-24：「5分鐘掃一次…最多延遲五分鐘」；中間一次失敗也要繼續查。"""
        self.assertLessEqual(updater.CHECK_SECONDS + 15, 300)
        waits, done = [], threading.Event()

        def sleep(sec):
            waits.append(sec)
            if len(waits) == 3:
                done.set()
                raise SystemExit
        with mock.patch.object(updater.sys, "frozen", True, create=True), mock.patch.object(updater.time, "sleep", side_effect=sleep), \
                mock.patch.object(updater, "check_once", side_effect=[OSError("斷線"), None, None]) as once:
            updater.check_in_background().join(5)
        self.assertTrue(done.is_set())
        self.assertEqual((once.call_count, waits), (3, [updater.CHECK_SECONDS] * 3))

    def test_latest_tag_from_redirect(self):
        r = mock.MagicMock()
        r.__enter__.return_value.geturl.return_value = "https://github.com/a/b/releases/tag/v1.4.0"
        with mock.patch("urllib.request.urlopen", return_value=r):
            self.assertEqual(updater.latest_tag("a/b"), "1.4.0")
        with mock.patch("urllib.request.urlopen", side_effect=OSError):
            self.assertEqual(updater.latest_tag("a/b"), "")


class TestClosedMask(unittest.TestCase):
    """使用者 2026-12-24：畫面全黑＋通知；「請確實上鎖，不要那種開啟開發工具把遮這關掉就可以用」→ 後端拒絕所有功能。"""
    def test_backend_locked_except_update(self):
        srv = server.make_server(0, "關閉中")
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def call(method, path):
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{path}", method=method,
                                         data=b"{}" if method == "POST" else None)
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, e.read()
        for method, path in (("GET", "/api/state"), ("POST", "/api/settings"), ("POST", "/api/settings/export"),
                             ("POST", "/api/upload?name=a.pdf"), ("POST", "/api/jobs/x/extract"), ("POST", "/api/jobs/x/export"),
                             ("DELETE", "/api/jobs/x"), ("GET", "/jobfile/x/job.json"), ("GET", "/acclib/a.png"),
                             ("GET", "//api//state"), ("GET", "/api/update/x"), ("POST", "/static/app.js")):
            code, body = call(method, path)
            self.assertEqual((code, json.loads(body)), (503, {"error": "關閉中", "locked": True}), f"{method} {path}")
        self.assertEqual(call("GET", "/api/update")[0], 200)
        with mock.patch.object(updater, "apply_update", side_effect=RuntimeError("測試")) as m:
            self.assertEqual(call("POST", "/api/update")[0], 500)
            m.assert_called_once()

    def test_locked_until_updated(self):
        """「之後的必須更新也要做相同的，沒更新就不能使用」"""
        srv = server.make_server(0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def code(method, path):
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{path}", method=method, data=b"{}" if method == "POST" else None)
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                with e:
                    return e.code
        block = [("GET", "/api/state"), ("GET", "/api/jobs/none"), ("POST", "/api/jobs/none/extract"), ("POST", "/api/jobs/none/export"),
                 ("POST", "/api/upload?name=a.pdf"), ("POST", "/api/settings/export"), ("GET", "/jobfile/none/job.json")]
        with mock.patch.dict(updater.AVAILABLE, {"version": "9.9.9", "zip": "u"}, clear=True):
            for m, path in block:
                self.assertEqual(code(m, path), 503, path)
            self.assertIn("有新版 v9.9.9", self.page(""))
            for m, path in (("POST", "/api/jobs/none/save"), ("GET", "/api/jobs/none/progress")):
                self.assertEqual(code(m, path), 404, path)  # 沒被鎖（只是沒有這份工作）
            self.assertEqual(code("GET", "/api/update"), 200)
        self.assertEqual(code("GET", "/api/jobs/none"), 404)  # 沒有新版：照常

    def page(self, closed):
        srv = server.make_server(0, closed)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/", timeout=10) as r:
                return r.read().decode("utf-8")
        finally:
            srv.shutdown()
            srv.server_close()

    def test_mask_only_when_closed(self):
        html = self.page("暫停<b>")
        self.assertIn('<body><div id="closedMask" role="alert"><p>暫停&lt;b&gt;</p></div>', html)
        self.assertNotIn('id="btnExtract"', html)  # 操作畫面不送出去
        opened = self.page("")
        self.assertNotIn("closedMask", opened)
        self.assertIn('id="btnExtract"', opened)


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
