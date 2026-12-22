"""2026-12-15 使用者需求：
4.「副料資料圖片路徑」：副料值（例 F002）＝檔名，到設定的資料夾找同名圖片（副檔名可設、可多個資料夾）；沒設定＝留空。
6.「評語自主學習」：預設關閉；開啟後輸出 Excel 時從定稿的注意事項整理出新的評語範例加進設定（預設沿用原本的 AI 與金鑰）。
用假的 AI（不連網、不花費），資料寫到暫存資料夾。"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import accimg, defaults, learn, service, store  # noqa: E402
from test_verify import BASE, TempStore  # noqa: E402


class TestAccImg(TempStore):
    def setUp(self):
        super().setUp()
        self.lib = Path(tempfile.mkdtemp())
        (self.lib / "價格卡").mkdir()
        (self.lib / "主標").mkdir()
        (self.lib / "價格卡" / "F002.jpg").write_bytes(b"jpg-F002")
        (self.lib / "價格卡" / "F002.png").write_bytes(b"png-F002")
        (self.lib / "主標" / "CL-283.png").write_bytes(b"png-CL283")
        self.s = dict(store.load_settings(), acc_img_exts=["jpg", "png"],
                      acc_img_dirs=[{"key": "price_card", "dir": str(self.lib / "價格卡")},
                                    {"key": "main_label", "dir": str(self.lib / "主標")}])

    def make(self, **acc):
        job = self.job(BASE)
        job["data"].update(acc)
        store.save_job(job)
        return job

    def imgs(self, job, key):
        return job["review"]["acc_images"].get(key, [])

    def test_user_example_F002(self):
        job = self.make(price_card="F002", main_label="CL-283(白)", special_tag="防勾掛卡")
        notes = accimg.attach(job, self.s)
        pc = self.imgs(job, "price_card")
        self.assertEqual(len(pc), 1)
        self.assertEqual(Path(pc[0]["src"]).name, "F002.jpg")  # 副檔名照設定的順序找
        self.assertEqual(Path(pc[0]["image"]).read_bytes(), b"jpg-F002")  # 複製到工作資料夾
        self.assertTrue(Path(pc[0]["image"]).is_relative_to(store.job_dir(job["id"])))
        self.assertEqual(Path(self.imgs(job, "main_label")[0]["src"]).name, "CL-283.png")  # 括號說明拿掉再找
        self.assertEqual(self.imgs(job, "special_tag"), [])  # 特殊掛卡沒設定資料夾：不動
        self.assertEqual(len(notes), 2)

    def test_no_dirs_keeps_empty(self):
        job = self.make(price_card="F002")
        self.assertEqual(accimg.attach(job, dict(self.s, acc_img_dirs=[])), [])
        self.assertEqual(job["review"].get("acc_images"), {})

    def test_not_found_note_once(self):
        job = self.make(price_card="F999")
        self.assertIn("找不到", accimg.attach(job, self.s)[0])
        self.assertEqual(accimg.attach(job, self.s), [])  # 同一個值不重複說
        self.assertEqual(len(accimg.attach(job, self.s, force=True)), 1)  # 按「依路徑找圖片」會重找

    def test_value_change_replaces_auto_keeps_manual(self):
        job = self.make(price_card="F002")
        job["review"]["acc_images"] = {"price_card": [{"image": "manual.png", "width": 220, "cell": ""}]}
        accimg.attach(job, self.s)
        self.assertEqual([bool(x.get("auto")) for x in self.imgs(job, "price_card")], [True, False])
        (self.lib / "價格卡" / "F003.png").write_bytes(b"png-F003")
        job["data"]["price_card"] = "F003"
        accimg.attach(job, self.s)
        pc = self.imgs(job, "price_card")
        self.assertEqual([Path(x.get("src", x["image"])).name for x in pc], ["F003.png", "manual.png"])
        job["data"]["price_card"] = ""
        accimg.attach(job, self.s)
        self.assertEqual([x["image"] for x in self.imgs(job, "price_card")], ["manual.png"])  # 清空值＝拿掉自動找的

    def test_same_value_not_copied_again(self):
        job = self.make(price_card="F002")
        accimg.attach(job, self.s)
        first = self.imgs(job, "price_card")[0]["image"]
        self.assertEqual(accimg.attach(job, self.s), [])
        self.assertEqual(self.imgs(job, "price_card")[0]["image"], first)

    def test_removed_by_user_not_put_back(self):
        job = self.make(price_card="F002")
        accimg.attach(job, self.s)
        job["review"]["acc_images"]["price_card"] = []  # 畫面按「移除」：comment.js 記 acc_img_miss
        job["review"]["acc_img_miss"] = {"price_card": "F002"}
        self.assertEqual(accimg.attach(job, self.s), [])
        self.assertEqual(self.imgs(job, "price_card"), [])

    def test_names_cannot_leave_folder(self):
        self.assertEqual(accimg.names("..\\..\\secret"), [])
        self.assertEqual(accimg.names("a/b"), [])
        self.assertEqual(accimg.names("F002"), ["F002"])

    def test_exts_normalized_and_default(self):
        self.assertEqual(accimg.exts({"acc_img_exts": [".PNG", "jpg", "png", ""]}), ["png", "jpg"])
        self.assertEqual(accimg.exts({"acc_img_exts": []}), defaults.default_settings()["acc_img_exts"])

    def test_subfolder_search_top_first(self):
        # 使用者 2026-12-22：圖常放在子資料夾 → 第一層找不到再往下找兩層；第一層有的優先
        top = self.lib / "主標&價卡"
        (top / "2026" / "價卡").mkdir(parents=True)
        (top / "2026" / "價卡" / "F009.jpg").write_bytes(b"deep")
        (top / "a" / "b" / "c").mkdir(parents=True)
        (top / "a" / "b" / "c" / "F010.jpg").write_bytes(b"too-deep")
        (top / "F011.jpg").write_bytes(b"top")
        (top / "2026" / "F011.jpg").write_bytes(b"sub")
        s = dict(self.s, acc_img_dirs=[{"key": "price_card", "dir": str(top)}])
        self.assertEqual(accimg.find(s, "price_card", "F009").read_bytes(), b"deep")
        self.assertIsNone(accimg.find(s, "price_card", "F010"))  # 第 3 層不找
        self.assertEqual(accimg.find(s, "price_card", "F011").read_bytes(), b"top")

    def test_names_with_notes_and_multi_codes(self):
        # 使用者 2026-12-22 截圖：設定頁顯示資料夾「找得到 64 張（例 CL-01、N-701-A18(棉麻素材)）」，但價格卡 F002、
        # 主標「吊折標 CL-283/CL-293」都說找不到 → 檔名帶說明要對得到；值裡有幾個編號就各找一張
        lib = self.lib / "女裝"
        (lib / "2026").mkdir(parents=True)
        (lib / "F002(女裝價卡).PNG").write_bytes(b"f002")
        (lib / "CL－283吊摺標.jpg").write_bytes(b"cl283")       # 使用者實際檔名：說明直接接在編號後（全形破折號也要對）
        (lib / "CL-281平標.jpg").write_bytes(b"cl281")
        (lib / "2026" / "cl-293_1.png").write_bytes(b"cl293")   # 小寫、底線、在子資料夾
        (lib / "CL-2830.png").write_bytes(b"wrong")             # 只是開頭一樣，不能算
        s = dict(self.s, acc_img_dirs=[{"key": "price_card", "dir": str(lib)}, {"key": "main_label", "dir": str(lib)}])
        job = self.make(price_card="F002", main_label="吊折標 CL-283/CL-293")
        notes = accimg.attach(job, s)
        self.assertEqual([Path(x["src"]).read_bytes() for x in self.imgs(job, "price_card")], [b"f002"])
        self.assertEqual([Path(x["src"]).read_bytes() for x in self.imgs(job, "main_label")], [b"cl283", b"cl293"])
        self.assertTrue(all("找不到" not in n for n in notes), notes)
        self.assertEqual(accimg._code_part("N-701-A18(棉麻素材)"), "N-701-A18")
        self.assertEqual(accimg._code_part("CL-281平標"), "CL-281")
        self.assertEqual(accimg.codes("吊折標 CL-283/CL-293"), ["CL-283", "CL-293"])
        self.assertEqual(accimg.codes("CL-283(白) #201；CL-293"), ["CL-283", "CL-293"])  # 色號、括號說明不算
        self.assertEqual(accimg.codes("..\\x1"), [])  # 不能跑出資料夾
        # 只找到一部分：找到的照放，缺的那個要說（使用者 2026-12-22 問「CL-283、CL-293 如果只有一張呢」）
        job3 = self.make(main_label="吊折標 CL-281/CL-299")
        note = accimg.attach(job3, s)[0]
        self.assertEqual([Path(x["src"]).read_bytes() for x in self.imgs(job3, "main_label")], [b"cl281"])
        self.assertIn("CL-299 在設定的資料夾找不到圖片", note)
        self.assertNotIn("CL-281 在設定", note)
        # 整格都沒有：不放圖、不出錯，只提示一次
        job4 = self.make(main_label="CL-777")
        self.assertIn("找不到", accimg.attach(job4, s)[0])
        self.assertEqual(self.imgs(job4, "main_label"), [])
        self.assertEqual(accimg.attach(job4, s), [])
        # 找不到時列出相近的檔名
        job2 = self.make(price_card="F0002")
        self.assertIn("相近的：F002(女裝價卡)", accimg.attach(job2, s)[0])

    def test_user_cases_same_name_one_missing_all_missing(self):
        # 使用者 2026-12-22：「檢查相同名稱2張檢查少一張，檢查都缺」
        from unittest import mock
        lib = self.lib / "公檔"
        (lib / "2026").mkdir(parents=True)
        (lib / "2027").mkdir()
        (lib / "CL-283.png").write_bytes(b"exact")
        (lib / "CL-283吊摺標.jpg").write_bytes(b"noted")        # 同一個編號兩張：完全同名優先（不管副檔名順序）
        (lib / "CL-284吊摺標.jpg").write_bytes(b"top")
        (lib / "2026" / "CL-284.png").write_bytes(b"sub")       # 第一層有就用第一層
        (lib / "2026" / "CL-285.jpg").write_bytes(b"2026")
        (lib / "2027" / "CL-285.jpg").write_bytes(b"2027")      # 兩個子資料夾同檔名：用排前面的那個
        s = dict(self.s, acc_img_dirs=[{"key": "main_label", "dir": str(lib)}])
        got = lambda job: [Path(x["src"]).read_bytes() for x in self.imgs(job, "main_label")]
        # 相同名稱 2 張
        job = self.make(main_label="CL-283")
        self.assertEqual((accimg.attach(job, s), got(job))[1], [b"exact"])
        job = self.make(main_label="吊折標 CL-283/CL-283")      # 值裡同一個編號寫兩次：只放一張
        accimg.attach(job, s)
        self.assertEqual(got(job), [b"exact"])
        job = self.make(main_label="CL-284/CL-285")
        accimg.attach(job, s)
        self.assertEqual(got(job), [b"top", b"2026"])
        imgs = [x["image"] for x in self.imgs(job, "main_label")]
        self.assertEqual(len(set(imgs)), 2)                       # 複製到工作資料夾的檔名不會互蓋
        # 少一張：找到的照放，缺的要說
        job = self.make(main_label="吊折標 CL-283/CL-299")
        note = accimg.attach(job, s)[0]
        self.assertEqual(got(job), [b"exact"])
        self.assertIn("CL-299 在設定的資料夾找不到圖片", note)
        self.assertEqual(accimg.attach(job, s), [])               # 同一個值不重複說
        (lib / "CL-299.jpg").write_bytes(b"new")                  # 補進圖後按「依路徑找圖片」：兩張都有、不再說缺
        note = accimg.attach(job, s, force=True)[0]
        self.assertEqual(got(job), [b"exact", b"new"])
        self.assertNotIn("找不到", note)
        # 都缺：不放圖、不出錯、提示一次（含相近檔名）
        job = self.make(main_label="吊折標 CL-777/CL-888")
        note = accimg.attach(job, s)[0]
        self.assertEqual(got(job), [])
        self.assertIn("找不到", note)
        self.assertEqual(accimg.attach(job, s), [])
        # 資料夾連不到：說「連不到」，不是「沒有圖」；同一次找圖每個資料夾只問一次
        s2 = dict(self.s, acc_img_dirs=[{"key": k, "dir": str(self.lib / "沒有這個")} for k in ("price_card", "main_label", "special_tag")])
        job = self.make(price_card="F002", main_label="CL-283", special_tag="T01")
        real = Path.is_dir
        calls = []
        with mock.patch.object(Path, "is_dir", autospec=True, side_effect=lambda p: calls.append(p) or real(p)):
            notes = accimg.attach(job, s2)
        self.assertEqual(len(notes), 3)
        self.assertTrue(all("連不到" in n for n in notes), notes)
        self.assertEqual(len([c for c in calls if c.name == "沒有這個"]), 1)

    def test_check_dir_messages(self):
        r = accimg.check_dir(self.lib / "價格卡", self.s)
        self.assertTrue(r["ok"])
        self.assertEqual((r["count"], r["sub"]), (2, 0))
        self.assertIn("F002", r["msg"])
        r = accimg.check_dir(self.lib, self.s)  # 圖都在子資料夾
        self.assertEqual((r["ok"], r["count"], r["sub"]), (True, 0, 3))
        self.assertFalse(accimg.check_dir(self.lib / "沒有這個", self.s)["ok"])
        self.assertIn("打不開", accimg.check_dir(self.lib / "沒有這個", self.s)["msg"])
        self.assertIn("檢查副檔名", accimg.check_dir(self.lib / "價格卡", dict(self.s, acc_img_exts=["webp"]))["msg"])
        self.assertIn("不是資料夾", accimg.check_dir(self.lib / "價格卡" / "F002.jpg", self.s)["msg"])
        self.assertFalse(accimg.check_dir("", self.s)["ok"])

    def test_add_photo_never_overwrites(self):
        # 移除照片後張數變少，同名不能蓋掉現有照片（編輯後的照片也走 add_photo）
        job = self.job(BASE)
        job = service.add_photo(job["id"], "a.jpg", b"A")
        job = service.add_photo(job["id"], "b.jpg", b"B")
        first, second = job["photos"]
        job["photos"] = [second]  # 移除第 1 張
        store.save_job(job)
        job = service.add_photo(job["id"], "b.jpg", b"NEW")  # 會算出跟第 2 張一樣的「02_b.jpg」
        self.assertEqual(Path(second).read_bytes(), b"B")
        self.assertNotEqual(job["photos"][-1], second)
        self.assertEqual(Path(job["photos"][-1]).read_bytes(), b"NEW")

    def test_slow_network_folder_times_out(self):
        # 網路芳鄰沒回應：檢查最多等 DIR_TIMEOUT 秒、找圖跳過那個資料夾繼續找下一個
        import time
        from unittest import mock
        slow = self.lib / "慢"
        real = Path.is_dir

        def is_dir(p):
            if p == slow:
                time.sleep(3)
            return real(p)
        s = dict(self.s, acc_img_dirs=[{"key": "price_card", "dir": str(slow)}, {"key": "price_card", "dir": str(self.lib / "價格卡")}])
        with mock.patch.object(Path, "is_dir", is_dir), mock.patch.object(accimg, "DIR_TIMEOUT", 0.3):
            t0 = time.time()
            r = accimg.check_dir(slow, s)
            self.assertLess(time.time() - t0, 2)
            self.assertIn("沒有回應", r["msg"])
            self.assertEqual(accimg.find(s, "price_card", "F002").parent.name, "價格卡")

    def test_extract_attaches_and_logs(self):
        """AI 讀完（gloss_finish 是辨識、重讀、複檢、讀副料單共用的最後一步）就依路徑找圖。"""
        store.save_settings({"acc_img_exts": ["jpg"], "acc_img_dirs": self.s["acc_img_dirs"]})
        job = self.make(price_card="F002")
        service.gloss_finish(job, store.load_settings())
        self.assertEqual(len(self.imgs(job, "price_card")), 1)
        self.assertTrue(any("副料圖片：價格卡 F002" in x for x in job["log"]))


class TestLearn(TempStore):
    def setUp(self):
        super().setUp()
        store.save_settings({"comment_examples": [{"key": "袖口太緊", "text": "此款袖口太緊導致手不好穿過"}]})
        job = self.job(BASE)
        job["review"]["notice"] = ["您好，這款有以下問題：", "*此款袖口太緊導致手不好穿過", "*領口太鬆，大貨請收 1/4\""]
        store.save_job(job)
        self.jid = job["id"]

    def test_off_by_default(self):
        self.assertFalse(defaults.default_settings()["learn_enabled"])
        self.fake([])
        self.assertEqual(learn.learn_job(self.jid), [])
        self.assertEqual(self.calls, [])
        self.assertFalse(learn.start(self.jid))

    def test_adds_new_examples_once(self):
        store.save_settings({"learn_enabled": True})
        self.fake([{"examples": [{"key": "領口太鬆", "text": "此款領口太鬆，大貨請收 1/4\""},
                                 {"key": " 袖口太緊 ", "text": "重複的不加"}]}])
        added = learn.learn_job(self.jid)
        self.assertEqual([e["key"] for e in added], ["領口太鬆"])
        self.assertEqual([e["key"] for e in store.load_settings()["comment_examples"]], ["袖口太緊", "領口太鬆"])
        self.assertEqual(self.calls, ["learn"])
        job = store.load_job(self.jid)
        self.assertTrue(any("新增 1 組評語範例：領口太鬆" in x for x in job["log"]))
        self.assertEqual(job["ai_calls"][-1]["kind"], "評語自主學習")
        self.assertEqual(learn.learn_job(self.jid), [])  # 注意事項沒變：不再花額度
        self.assertEqual(self.calls, ["learn"])

    def test_leftover_run_on_thread_does_not_stop_learning(self):
        """全套測試時曾失敗：同一條執行緒留著上一輪的工作 ID，學習被當成「已停止」。學完要還原。"""
        store.save_settings({"learn_enabled": True})
        service._TL.run, service._TL.job = ("old-run", "extract"), "other-job"
        self.addCleanup(lambda: (setattr(service._TL, "run", None), setattr(service._TL, "job", None)))
        self.fake([{"examples": [{"key": "領口太鬆", "text": "此款領口太鬆"}]}])
        self.assertEqual(len(learn.learn_job(self.jid)), 1)
        self.assertEqual((service._TL.run, service._TL.job), (("old-run", "extract"), "other-job"))

    def test_custom_ai_uses_main_key_when_blank(self):
        """另外設定只選服務商／模型、金鑰空白＝用主要設定裡這家的金鑰（使用者：「預設就是先使用原本在用的APIKEY」）。"""
        s = dict(store.load_settings(), learn_enabled=True, learn_mode="custom",
                 learn_ai={"provider": "gemini", "model": "gemini-x", "key": ""})
        use = service.custom_settings(s, "learn_ai", "learn_mode")
        self.assertEqual(use["api_keys"], {"gemini": ["k1"]})
        self.assertEqual(use["ai_chain"], ["gemini:gemini-x"])

    def test_merge_limits(self):
        merged, added = learn.merge([], [{"key": f"k{i}", "text": "t"} for i in range(9)] + [{"key": "", "text": "x"}])
        self.assertEqual(len(added), learn.MAX_ADD)


if __name__ == "__main__":
    unittest.main()
