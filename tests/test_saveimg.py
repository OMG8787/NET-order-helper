"""儲存路徑：圖片資料夾三種模式、預設儲存圖片三種、同一張不重複存、內容改過另存、只讀工作資料夾內的圖。"""
import shutil
import tempfile
import unittest
from pathlib import Path

from app import imgsave, service, store


class TestSaveImage(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.orig = (store.DATA, store.JOBS, store.SETTINGS_FILE)
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.tmp, self.tmp / "jobs", self.tmp / "s.json"
        self.out = self.tmp / "out"
        store.save_settings({"output_dir": str(self.out)})
        self.jid = "j1"
        jd = store.job_dir(self.jid)
        (jd / "photos").mkdir(parents=True)
        (jd / "photos" / "01_p.jpg").write_bytes(b"PHOTO")
        store.save_job({"id": self.jid, "data": {"style_no": "71-75104"}, "log": [], "outputs": [],
                        "photos": [str(jd / "photos" / "01_p.jpg")], "review": {}})
        rem = service.add_block_image(self.jid, "r_標註.jpg", b"REMIND")["path"]
        blk = service.add_block_image(self.jid, "b.png", b"BLOCK")["path"]
        job = store.load_job(self.jid)
        job["review"] = {"reminders": [{"image": ""}, {"image": rem}], "blocks": [{"image": blk}, {"text": "只有字"}]}
        store.save_job(job)
        self.rem = Path(rem).name

    def tearDown(self):
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def names(self, r):
        return sorted(Path(p).name for p in r["paths"])

    def test_modes(self):
        s = store.load_settings()
        self.assertEqual(s["image_mode"], "same")
        self.assertEqual(imgsave.image_dir(s, "71-75104"), self.out)
        self.assertEqual(imgsave.image_dir(dict(s, image_mode="auto"), "71-75104"), self.out / "71-75104")  # 只有圖片分單號
        self.assertEqual(imgsave.file_dir(dict(s, image_mode="auto"), "71-75104"), self.out)  # Excel 不受圖片設定影響
        sub = dict(s, file_subfolder=True)
        self.assertEqual(imgsave.file_dir(sub, "71-75104"), self.out / "71-75104")
        self.assertEqual(imgsave.image_dir(sub, "71-75104"), self.out / "71-75104")  # 圖片跟著這一單的 Excel
        self.assertEqual(imgsave.image_dir(dict(sub, image_mode="custom"), "71-75104"), self.out / "圖片")
        self.assertEqual(imgsave.image_dir(dict(s, image_mode="custom"), "x"), self.out / "圖片")
        self.assertEqual(imgsave.image_dir(dict(s, image_mode="custom", image_dir=str(self.tmp / "我的圖")), "x"), self.tmp / "我的圖")

    def test_kinds(self):
        self.assertEqual(self.names(service.save_images(self.jid, "remind")), ["71-75104_提醒2.jpg"])  # 編號＝畫面上的「提醒 2」
        self.assertEqual(self.names(service.save_images(self.jid, "general")), ["71-75104_圖文1.png", "71-75104_照片1.jpg"])
        self.assertEqual(len(service.save_images(self.jid, "all")["paths"]), 3)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["71-75104_圖文1.png", "71-75104_提醒2.jpg", "71-75104_照片1.jpg"])

    def test_multi_images_in_one_item(self):
        """改進事項一項多張圖（使用者 2026-12-08）：存成 提醒N-1、提醒N-2；只有一張照舊 提醒N。"""
        a = service.add_block_image(self.jid, "a.jpg", b"A")["path"]
        b = service.add_block_image(self.jid, "b.jpg", b"B")["path"]
        job = store.load_job(self.jid)
        job["review"]["reminders"].append({"text": "兩張", "images": [{"image": a, "src": a, "marks": [], "width": 300},
                                                                     {"image": b, "src": b, "marks": [], "width": 300}]})
        store.save_job(job)
        self.assertEqual(self.names(service.save_images(self.jid, "remind")),
                         ["71-75104_提醒2.jpg", "71-75104_提醒3-1.jpg", "71-75104_提醒3-2.jpg"])

    def test_subfolder_excel_and_images_together(self):
        from types import SimpleNamespace
        from unittest import mock
        from app import excel_fill
        tpl = self.tmp / "t.xlsx"
        tpl.write_bytes(b"x")
        store.save_settings({"template_path": str(tpl), "file_subfolder": True, "image_kinds": "remind"})
        fill = mock.Mock(side_effect=lambda *a: SimpleNamespace(notes=[], warnings=[]))
        with mock.patch.object(excel_fill, "fill", fill), mock.patch.object(store, "append_csv") as csv, mock.patch.object(store, "csv_row"):
            r = service.export(self.jid)
        folder = self.out / "71-75104"
        self.assertEqual(Path(r["path"]), folder / "71-75104.xlsx")
        self.assertEqual(Path(csv.call_args[0][0]), self.out / "彙總.csv")  # 彙總一律在最外層
        self.assertTrue((folder / "71-75104_提醒2.jpg").exists())
        self.assertEqual(Path(service.save_images(self.jid, "remind")["dir"]), folder)

    def test_none_saves_nothing(self):
        """使用者 2026-12-07「儲存路徑增加一個選項"都不儲存"」：輸出 Excel 照樣存，圖片一張都不存、不建空資料夾。"""
        from types import SimpleNamespace
        from unittest import mock
        from app import excel_fill
        tpl = self.tmp / "t.xlsx"
        tpl.write_bytes(b"x")
        store.save_settings({"template_path": str(tpl), "image_mode": "custom", "image_dir": str(self.tmp / "圖"),
                             "image_kinds": "none", "image_on_export": True})
        fill = mock.Mock(side_effect=lambda *a: SimpleNamespace(notes=[], warnings=[]))
        with mock.patch.object(excel_fill, "fill", fill), mock.patch.object(store, "append_csv"), mock.patch.object(store, "csv_row"):
            r = service.export(self.jid)
        self.assertTrue(r["path"].endswith("71-75104.xlsx"))
        self.assertFalse((self.tmp / "圖").exists())
        self.assertEqual(service.save_images(self.jid)["paths"], [])  # 「存全部圖片」照設定也不存
        self.assertFalse((self.tmp / "圖").exists())

    def test_same_image_not_duplicated_changed_kept(self):
        r1 = service.save_image(self.jid, self.rem, "提醒2")
        r2 = service.save_image(self.jid, self.rem, "提醒2")
        self.assertEqual(r1["path"], r2["path"])  # 同一張再存不重複
        (store.job_dir(self.jid) / "blocks" / self.rem).write_bytes(b"CHANGED")
        r3 = service.save_image(self.jid, self.rem, "提醒2")
        self.assertNotEqual(r1["path"], r3["path"])  # 內容改過另存，舊的不覆蓋
        self.assertEqual(Path(r1["path"]).read_bytes(), b"REMIND")

    def test_export_auto_save(self):
        from types import SimpleNamespace
        from unittest import mock
        from app import excel_fill
        tpl = self.tmp / "t.xlsx"
        tpl.write_bytes(b"x")
        store.save_settings({"template_path": str(tpl), "image_kinds": "all"})
        fake = lambda *a: SimpleNamespace(notes=[], warnings=[])
        with mock.patch.object(excel_fill, "fill", side_effect=fake), mock.patch.object(store, "append_csv"), mock.patch.object(store, "csv_row"):
            r = service.export(self.jid)
            self.assertTrue(any("圖片 3 張已存到" in n for n in r["notes"]), r["notes"])
            for p in self.out.iterdir():
                p.unlink()
            store.save_settings({"image_on_export": False})
            r = service.export(self.jid)
        self.assertFalse(any("圖片" in n for n in r["notes"]))
        self.assertEqual(list(self.out.iterdir()), [])

    def test_only_job_images(self):
        (self.tmp / "secret.txt").write_text("x")
        with self.assertRaises(ValueError):
            service.save_image(self.jid, "../../secret.txt", "x")


if __name__ == "__main__":
    unittest.main()
