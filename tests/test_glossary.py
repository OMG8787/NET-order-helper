"""字元辨識（名詞庫）：自動校正、相近字最終檢查、新名詞待確認、使用者手改紀錄、匯出匯入、更新時搬設定。
用假的 AI（不連網、不花費），資料寫到暫存資料夾。"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import glossary, service, store, updater, verify  # noqa: E402
from test_verify import BASE, TempStore  # noqa: E402


def data_with(part="胸圍", main_label=""):
    d = copy.deepcopy(BASE)
    d["measurements"][0]["part"] = part
    d["main_label"] = main_label
    return d


class TestFix(TempStore):
    def test_seed_terms_fix_user_examples(self):
        # 使用者原話：「"打覽高"、"打攬高"、"打纜高"都是同樣東西」「"吊折標" 讀取成 "調擺標"」；附圖：打縫高、小女吊擺標
        for wrong in ("打覽高", "打纜高", "打縫高"):
            self.assertEqual(glossary.fix_text(wrong, glossary.load()["terms"])[0], "打攬高")
        d = data_with("打縫高", "小女吊擺標 CL-283/CL-293")
        changes = glossary.fix_data(d)
        self.assertEqual(d["measurements"][0]["part"], "打攬高")
        self.assertEqual(d["main_label"], "小女吊折標 CL-283/CL-293")
        self.assertEqual({c["field"] for c in changes}, {"part", "main_label"})

    def test_term_containing_alias_not_doubled(self):
        terms = [{"term": "打攬高", "aliases": ["攬高"]}]
        self.assertEqual(glossary.fix_text("打攬高與攬高", terms)[0], "打攬高與打攬高")

    def test_near_candidates(self):
        g = glossary.load()
        glossary.add_alias(g, "前肩帶長")
        glossary.add_alias(g, "後肩帶長")
        d = data_with("打欖高")
        d["measurements"].append(dict(d["measurements"][0], part="後肩帶長"))
        c = glossary.candidates(d, g)
        self.assertEqual([(x["read"], x["term"]) for x in c], [("打欖高", "打攬高")])  # 後肩帶長 本身是名詞，不列

    def test_verify_reads_agree_after_fix(self):
        # 複檢：兩次讀到不同寫法（吊擺標／調擺標）校正後就一樣，不會被判成不一致而多讀第 3 次
        a, b = service.normalize(data_with(main_label="小女吊擺標")), service.normalize(data_with(main_label="小女調擺標"))
        self.assertNotEqual(verify.diff(a, b), {})
        s = store.load_settings()
        service.gloss_fix(a, s)
        service.gloss_fix(b, s)
        self.assertEqual(verify.diff(a, b), {})

    def test_hint_lists_terms(self):
        h = service.type_hint(store.load_settings(), "")
        self.assertIn("打攬高", h)
        self.assertIn("吊折標", h)
        store.save_settings({"gloss_enabled": False})
        self.assertNotIn("打攬高", service.type_hint(store.load_settings(), ""))


class TestFinish(TempStore):
    def test_extract_fixes_and_logs(self):
        self.fake([data_with("打縫高", "小女吊擺標")])
        job = self.job()
        job = service.run_extract(job["id"])
        self.assertEqual(job["data"]["measurements"][0]["part"], "打攬高")
        self.assertEqual(job["data"]["main_label"], "小女吊折標")
        self.assertTrue(any("依名詞庫校正" in x for x in job["log"]))
        g = glossary.load()
        self.assertEqual([x["after"] for x in g["log"]], ["打攬高", "小女吊折標"])
        self.assertEqual(job["gloss_base"]["part#0"], "打攬高")
        self.assertEqual(g["pending"], [])  # 打攬高 是名詞，不用確認

    def test_near_word_without_check_is_doubt(self):
        self.fake([data_with("打欖高")])
        job = service.run_extract(self.job()["id"])
        self.assertEqual(job["data"]["measurements"][0]["part"], "打欖高")
        self.assertTrue(any("可能是名詞庫的「打攬高」" in d["reason"] for d in job["data"]["doubts"]))
        self.assertEqual([x["value"] for x in glossary.load()["pending"]], ["打欖高"])

    def test_near_word_final_check_ai(self):
        store.save_settings({"gloss_check": True})
        self.fake([data_with("打欖高"), {"fixes": ["1"]}])
        job = service.run_extract(self.job()["id"])
        self.assertEqual(self.calls, ["extraction", "terms"])
        self.assertEqual(job["data"]["measurements"][0]["part"], "打攬高")
        self.assertFalse(any("可能是名詞庫" in d["reason"] for d in job["data"]["doubts"]))
        self.assertEqual(glossary.load()["log"][-1]["how"], "AI 最終檢查")
        self.assertIn("字元最終檢查", [c["kind"] for c in job["ai_calls"]])

    def test_final_check_rejects(self):
        store.save_settings({"gloss_check": True})
        self.fake([data_with("打欖高"), {"fixes": []}])
        job = service.run_extract(self.job()["id"])
        self.assertEqual(job["data"]["measurements"][0]["part"], "打欖高")
        self.assertTrue(any("可能是名詞庫" in d["reason"] for d in job["data"]["doubts"]))

    def test_disabled_does_nothing(self):
        store.save_settings({"gloss_enabled": False})
        self.fake([data_with("打縫高")])
        job = service.run_extract(self.job()["id"])
        self.assertEqual(job["data"]["measurements"][0]["part"], "打縫高")
        self.assertFalse(glossary.path().exists())


class TestPendingAndEdits(TempStore):
    def test_pending_actions(self):
        g = glossary.load()
        for v in ("下襬寬", "打欖高", "胸圍"):
            g["pending"].append({"field": "part", "value": v})
        glossary.resolve_pending(g, "下襬寬", "part", "add")
        glossary.resolve_pending(g, "打欖高", "part", "alias", "打攬高")
        glossary.resolve_pending(g, "胸圍", "part", "ignore")
        self.assertEqual(g["pending"], [])
        self.assertIn("下襬寬", [t["term"] for t in g["terms"]])
        self.assertIn("打欖高", glossary._term_of(g, "打攬高")["aliases"])
        self.assertIn("胸圍", g["ignore"])
        self.assertEqual(glossary.fix_text("打欖高", g["terms"])[0], "打攬高")

    def test_user_edit_tracked_and_classified(self):
        self.fake([data_with("胸圍", "小女調折標 CL-283")])
        job = service.run_extract(self.job()["id"])
        d = copy.deepcopy(job["data"])
        d["main_label"] = "小女吊折標 CL-283"
        service.update_job(job["id"], {"data": d})
        d["main_label"] = "小女吊折標 CL-283"  # 再存一次（畫面 0.5 秒自動存）不重複
        service.update_job(job["id"], {"data": d})
        e = glossary.load()["edits"]
        self.assertEqual(len(e), 1)
        self.assertEqual((e[0]["before"], e[0]["after"]), ("小女調折標 CL-283", "小女吊折標 CL-283"))
        self.assertEqual((e[0]["seg_before"], e[0]["seg_after"]), ("調折標", "吊折標"))
        g = glossary.classify(glossary.load(), e[0]["id"], "misread")
        glossary.save(g)
        self.assertIn("調折標", glossary._term_of(g, "吊折標")["aliases"])
        self.assertEqual(glossary.load()["edits"][0]["status"], "misread")

    def test_revert_removes_and_messy_not_added(self):
        self.fake([data_with("胸圍")])
        job = service.run_extract(self.job()["id"])
        d = copy.deepcopy(job["data"])
        d["measurements"][0]["part"] = "胸寬"
        service.update_job(job["id"], {"data": d})
        self.assertEqual(len(glossary.load()["edits"]), 1)
        d["measurements"][0]["part"] = "胸圍"
        service.update_job(job["id"], {"data": d})
        self.assertEqual(glossary.load()["edits"], [])
        d["measurements"][0]["part"] = "胸寬"
        service.update_job(job["id"], {"data": d})
        g = glossary.classify(glossary.load(), glossary.load()["edits"][0]["id"], "messy")
        self.assertNotIn("胸寬", [t["term"] for t in g["terms"]])

    def test_row_count_change_not_tracked(self):
        self.fake([data_with("胸圍")])
        job = service.run_extract(self.job()["id"])
        d = copy.deepcopy(job["data"])
        d["measurements"].insert(0, dict(d["measurements"][0], part="肩寬"))
        service.update_job(job["id"], {"data": d})
        self.assertEqual(glossary.load()["edits"], [])


class TestExport(TempStore):
    def test_settings_export_has_glossary_and_usage(self):
        self.fake([data_with("打縫高")])
        service.run_extract(self.job()["id"])
        out = glossary.export_settings(True, "1.2.1")
        self.assertIn("打攬高", [t["term"] for t in out["glossary"]["terms"]])
        self.assertTrue(out["ai_usage"]["calls"])
        pack = glossary.export_pack("1.2.1")
        self.assertEqual(pack["format"], glossary.PACK_FORMAT)
        self.assertNotIn("settings", pack)
        self.assertNotIn("api_keys", json.dumps(pack))

    def test_no_keys_export_blanks_gloss_key(self):
        store.save_settings({"gloss_ai": {"provider": "anthropic", "key": "sk-secret", "model": ""}})
        self.assertEqual(glossary.export_settings(False)["settings"]["gloss_ai"]["key"], "")
        self.assertTrue(store.public_settings(store.load_settings())["gloss_ai"]["key"].startswith("已設定"))

    def test_import_merges(self):
        other = glossary.load()
        glossary.add_alias(other, "下襬寬", "下擺寬", "part")
        obj = glossary.export_settings(True)
        obj["glossary"] = other
        obj["ai_usage"] = {"calls": [{"t": 1, "run": "r", "kind": "extract"}]}
        r = glossary.import_settings(obj)
        self.assertIn("下擺寬", glossary._term_of(glossary.load(), "下襬寬")["aliases"])
        self.assertTrue(any("API 紀錄 1 筆" in n for n in r["notes"]))
        glossary.import_settings(obj)  # 再匯入一次不重複
        self.assertEqual(len(store.load_usage()["calls"]), 1)


class TestPartialTransfer(TempStore):
    """勾選區塊匯出／匯入。使用者 2026-12-11：開發端先填好金鑰跟順序，給新 KEY 時不可覆蓋使用者的用量與字串修改。"""

    def test_every_setting_belongs_to_one_part(self):
        from app import defaults
        owners = {}
        for p, (_, ks) in store.EXPORT_PARTS.items():
            for k in ks:
                self.assertNotIn(k, owners, f"{k} 同時在 {owners.get(k)} 與 {p}")
                owners[k] = p
        missing = set(defaults.default_settings()) - set(owners) - set(store.NOT_EXPORTED)
        self.assertEqual(missing, set(), "新設定鍵要放進 store.EXPORT_PARTS 其中一區")

    def test_dev_gives_new_keys_without_touching_user_data(self):
        # 開發端：只勾金鑰＋AI 順序匯出
        store.save_settings({"api_keys": {"gemini": ["dev-key"]}, "ai_chain": ["gemini:1"],
                             "gloss_ai": {"provider": "gemini", "key": "dev-gk", "model": "m"}, "sender": "開發端"})
        dev = json.loads(json.dumps(glossary.export_settings(True, "1.3.0", ["keys", "ai"])))
        self.assertEqual(dev["parts"], ["keys", "ai"])
        self.assertNotIn("glossary", dev)
        self.assertNotIn("ai_usage", dev)
        self.assertNotIn("sender", dev["settings"])
        self.assertNotIn("extract_prompt", dev["settings"])
        # 換到使用者電腦：她有自己的名詞庫、用量、使用者名稱、提示詞
        import shutil
        shutil.rmtree(self.tmp)
        self.tmp.mkdir()
        store.save_settings({"api_keys": {"gemini": ["old-key"]}, "sender": "使用者", "extract_prompt": "她改過的提示詞",
                             "key_names": {"fp-old": "舊金鑰"}})
        g = glossary.load()
        glossary.add_alias(g, "下襬寬", "下擺寬", "part")
        glossary.save(g)
        store.add_call({"run": "r", "kind": "extract", "total": 100}, 7)
        r = glossary.import_settings(dev)
        s = store.load_settings()
        self.assertEqual(r["parts"], ["keys", "ai"])
        self.assertEqual(store.key_list(s["api_keys"]["gemini"]), ["dev-key"])
        self.assertEqual(s["ai_chain"], ["gemini:1"])
        self.assertEqual(s["gloss_ai"]["key"], "dev-gk")
        self.assertEqual(s["sender"], "使用者")
        self.assertEqual(s["extract_prompt"], "她改過的提示詞")
        self.assertEqual(s["key_names"]["fp-old"], "舊金鑰")  # 金鑰名稱合併
        self.assertIsNotNone(glossary._term_of(glossary.load(), "下襬寬"))
        self.assertEqual(len(store.load_usage()["calls"]), 1)

    def test_import_only_chosen_parts_from_full_file(self):
        store.save_settings({"api_keys": {"gemini": ["file-key"]}, "sender": "檔案",
                             "verify_ai": {"provider": "openai", "key": "file-vk", "model": "x"}})
        full = json.loads(json.dumps(glossary.export_settings(True)))
        self.assertEqual(store.file_parts(full), list(store.EXPORT_PARTS)[:5] + ["acc", "glossary", "usage"])  # 沒範本檔
        store.save_settings({"api_keys": {"gemini": ["mine"]}, "sender": "這台",
                             "verify_ai": {"provider": "gemini", "key": "my-vk", "model": "y"}})
        r = glossary.import_settings(full, ["keys"])
        s = store.load_settings()
        self.assertEqual(r["parts"], ["keys"])
        self.assertEqual(store.key_list(s["api_keys"]["gemini"]), ["file-key"])
        self.assertEqual(s["verify_ai"], {"provider": "gemini", "key": "file-vk", "model": "y"})  # 只換金鑰，AI 選擇留這台的
        self.assertEqual(s["sender"], "這台")

    def test_old_file_without_parts(self):
        old = glossary.export_settings(False)
        old.pop("parts")
        old["format_version"] = 1
        old["settings"]["api_keys"] = {"gemini": ""}  # 舊版不含金鑰時是空字串
        self.assertNotIn("keys", store.file_parts(old))
        self.assertIn("glossary", store.file_parts(old))
        store.save_settings({"api_keys": {"gemini": ["local"]}})
        glossary.import_settings(old)
        self.assertEqual(store.key_list(store.load_settings()["api_keys"]["gemini"]), ["local"])


class TestUpdateMigration(TempStore):
    def test_save_restore_delete(self):
        store.save_settings({"sender": "蔡佳雯", "api_keys": {"gemini": ["k-orig"]}})
        f = self.tmp / "mig" / "update_settings.json"
        updater.save_migration(f)
        self.assertTrue(f.exists())
        self.assertIn("k-orig", f.read_text(encoding="utf-8"))  # 含金鑰
        store.save_settings({"sender": "", "api_keys": {"gemini": []}})  # 模擬新版沒有設定
        r = updater.restore_migration(f)
        self.assertNotIn("error", r)
        s = store.load_settings()
        self.assertEqual(s["sender"], "蔡佳雯")
        self.assertEqual(s["api_keys"]["gemini"], ["k-orig"])
        self.assertFalse(f.exists())  # 匯入後刪掉，不留痕跡
        self.assertFalse(f.parent.exists())
        self.assertIsNone(updater.restore_migration(f))

    def test_apply_update_saves_before_swap(self):
        from unittest import mock
        order = []
        with mock.patch.object(updater.sys, "frozen", True, create=True), \
                mock.patch.object(updater, "_download"), mock.patch.object(updater.zipfile, "ZipFile"), \
                mock.patch.object(updater, "_new_root", return_value=self.tmp), \
                mock.patch.object(updater, "write_script"), \
                mock.patch.object(updater, "save_migration", side_effect=lambda *a: order.append("save")), \
                mock.patch.object(updater.subprocess, "Popen", side_effect=lambda *a, **k: order.append("swap")):
            updater.apply_update({"version": "9.9.9", "zip": "u"})
        self.assertEqual(order, ["save", "swap"])  # 先存設定，才啟動換檔

    def test_save_migration_default_path_used(self):
        from unittest import mock
        f = self.tmp / "mig2" / "update_settings.json"
        with mock.patch.object(updater, "MIGRATE_FILE", f):
            updater.save_migration()
            self.assertTrue(f.exists())
            updater.restore_migration()
            self.assertFalse(f.exists())

    def test_bad_file_still_deleted(self):
        f = self.tmp / "mig" / "update_settings.json"
        f.parent.mkdir(parents=True)
        f.write_text("壞掉", encoding="utf-8")
        self.assertIn("error", updater.restore_migration(f))
        self.assertFalse(f.exists())


if __name__ == "__main__":
    unittest.main()
