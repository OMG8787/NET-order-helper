"""NET副料資料單：價格卡、主標、特殊掛卡、洗標（2026-12-07 使用者要求）。
使用者原話：「有給就匯入，沒給就空白，我自己配」「匯入到 EXCEL 製單頁面的『其它各項細節規定』下面」。"""
import copy
import json
from collections import Counter
import tempfile
import unittest
from pathlib import Path

import openpyxl
from PIL import Image

from app import ai, excel_fill, service, store, verify

ROOT = Path(__file__).resolve().parent.parent
FIX = json.loads((ROOT / "tests/fixtures/71-37-353.json").read_text(encoding="utf-8"))
EXPECTED = next(ROOT.glob("71-37-353_製單產樣尺寸表.xlsx"), None) or next((ROOT / "data/templates").glob("71-37-353_製單產樣尺寸表.xlsx"), None)


class TestAccSchema(unittest.TestCase):
    def test_fields_read_by_ai(self):
        for k in ("price_card", "main_label", "special_tag", "wash_label"):
            self.assertIn(k, ai.EXTRACT_SCHEMA["properties"])
            self.assertIn(k, ai.section_schema("basic")["properties"])  # 「只重新辨識基本資料」也會讀
            self.assertIn(k, store.empty_data())

    def test_rule_sent_for_full_and_basic_only(self):
        sent = []
        real = ai._call
        ai._call = lambda s, system, text, *a, **k: sent.append(text) or {}
        try:
            for sec in (None, "basic", "size"):
                ai.extract({"extract_prompt": ""}, [], section=sec)
        finally:
            ai._call = real
        self.assertEqual(["NET副料資料單" in t for t in sent], [True, True, False])

    def test_verify_compares_acc(self):
        a = dict(store.empty_data(), price_card="K001")
        self.assertEqual(verify.diff(a, dict(a, price_card="K00I")), {"basic": ["price_card"]})


@unittest.skipUnless(EXPECTED, "沒有使用者成品 71-37-353")
class TestAccExcel(unittest.TestCase):
    def run_fill(self, extra, review=None, colors=None, tmap=None):
        tmp = Path(tempfile.mkdtemp())
        s = dict(store.defaults.default_settings(), output_dir=str(tmp))
        if tmap:
            s["template_map"] = tmap
        d = service.normalize(copy.deepcopy(FIX), None, s)
        d.update(extra)
        if colors:
            d["colors"] = [{"code": str(900 + i), "name": f"色{i}", "qty": "100", "ratio": "", "swatch": ""} for i in range(colors)]
        out = tmp / "o.xlsx"
        excel_fill.fill(EXPECTED, out, {"data": d, "review": review or {}, "crop_files": {}, "photos": []}, s)
        return openpyxl.load_workbook(out)["製單"], tmp

    def test_filled(self):
        ws, _ = self.run_fill({"price_card": "K001", "main_label": "CL-861", "special_tag": "易破掛卡+移染掛卡"})
        self.assertEqual([ws[c].value for c in ("A35", "H35", "H47", "A48")],
                         ["*價格卡：K001", "*主標：CL-861", "*特殊掛卡:易破掛卡+移染掛卡", "洗標：白底印黑字"])

    def test_empty_means_blank(self):
        ws, _ = self.run_fill({})
        self.assertEqual([ws[c].value for c in ("A35", "H35", "H47", "A48")],
                         ["*價格卡：", "*主標：", None, "洗標：白底印黑字"])  # 上一款的 F002、CL-283 不可留著

    def test_rows_shift_with_many_colors(self):
        ws, _ = self.run_fill({"price_card": "K001"}, colors=5)  # 多 2 個顏色 → 插 2 列
        self.assertEqual(ws["A37"].value, "*價格卡：K001")

    # ---- 依顏色分組（使用者 2026-12-07）：「需要增加讀取color位置…對應上方顏色編號…需要輸出成圖二這樣」 ----
    def test_color_groups_adult(self):
        """大人同款多色：第一列＝規格＋所有款式；下一列依款式寫顏色編號（藍字），沿用範本舊分組的欄位（H36、N36）。"""
        ws, _ = self.run_fill({"main_label": "小女吊擺標 CL-283/CL-293", "main_label_colors": "CL-283 #003/#701/#602；CL-293 #900"})
        self.assertEqual(ws["H35"].value, "*主標：小女吊擺標 CL-283/CL-293")
        self.assertEqual((ws["H36"].value, ws["N36"].value), ("CL-283 #003/#701/#602", "CL-293 #900"))
        self.assertEqual(ws["H36"].font.color.rgb, "FF0000FF")

    def test_no_colors_clears_previous_groups(self):
        """童裝／BABY 只有一種（_colors 空白）：只寫第一列；範本上一款的 # 分組（H36 #507、N36 #900、Q47 #900 加掛…）清掉。"""
        ws, _ = self.run_fill({"main_label": "童裝平標-CL-861(白)", "special_tag": "易破掛卡"})
        self.assertEqual(ws["H35"].value, "*主標：童裝平標-CL-861(白)")
        self.assertEqual([ws[c].value for c in ("H36", "N36", "Q47")], [None, None, None])
        self.assertEqual(ws["V37"].value, "中間請放防潮紙，價格牌掛於肩帶上，條碼請朝上。")  # 沒有 # 的說明不動

    def test_many_groups_and_images_move_down(self):
        tmp = Path(tempfile.mkdtemp())
        img = tmp / "k.png"
        Image.new("RGB", (400, 200), "white").save(img)
        base, _ = self.run_fill({})
        before = Counter((i.anchor._from.col, i.anchor._from.row) for i in base._images)
        ws, _ = self.run_fill({"price_card": "K001/K002", "price_card_colors": "K001 #003/#701；K002 #900；K003 #100"},
                              {"acc_images": {"price_card": [{"image": str(img), "width": 200}]}})
        self.assertEqual([ws["A36"].value, ws["G36"].value, ws["A37"].value], ["K001 #003/#701", "K002 #900", "K003 #100"])  # 放不下換列，不跑進主標的範圍
        new = sorted((Counter((i.anchor._from.col, i.anchor._from.row) for i in ws._images) - before).elements())
        self.assertEqual(new, [(0, 37)])  # 分組用了 2 列：圖片從 A38 開始

    def test_images_under_text(self):
        tmp = Path(tempfile.mkdtemp())
        img = tmp / "k.png"
        Image.new("RGB", (400, 200), "white").save(img)
        base, _ = self.run_fill({})
        before = Counter((i.anchor._from.col, i.anchor._from.row) for i in base._images)  # 成品本來就有圖在 A36
        ws, _ = self.run_fill({}, {"acc_images": {"price_card": [{"image": str(img), "width": 200}, {"image": str(img), "width": 200}],
                                                  "special_tag": [{"image": str(img), "cell": "M48"}]}})
        new = sorted((Counter((i.anchor._from.col, i.anchor._from.row) for i in ws._images) - before).elements())
        self.assertEqual(new[0], (0, 35))  # 第一張從 A36 開始
        self.assertEqual(new[1][1], 35)  # 第二張同一列、往右排
        self.assertGreater(new[1][0], 0)
        self.assertIn((12, 47), new)  # 指定位置 M48


    def test_wash_label_image_under_text(self):
        """使用者 2026-12-15 選「加入洗標」：洗標也可以放圖，放在洗標文字（A48）的下一列 A49；
        舊設定的範本對照 wash_label img 是空白，也要放在下一列。"""
        tmp = Path(tempfile.mkdtemp())
        img = tmp / "w.png"
        Image.new("RGB", (300, 150), "white").save(img)
        base, _ = self.run_fill({})
        before = Counter((i.anchor._from.col, i.anchor._from.row) for i in base._images)
        ws, _ = self.run_fill({"wash_label": "白底印黑字"}, {"acc_images": {"wash_label": [{"image": str(img), "width": 200}]}})
        new = sorted((Counter((i.anchor._from.col, i.anchor._from.row) for i in ws._images) - before).elements())
        self.assertEqual(new, [(0, 48)])  # A49
        self.assertEqual(ws["A48"].value, "洗標：白底印黑字")

    def test_wash_label_image_old_settings_blank_img(self):
        tmp = Path(tempfile.mkdtemp())
        img = tmp / "w.png"
        Image.new("RGB", (300, 150), "white").save(img)
        old = copy.deepcopy(store.defaults.TEMPLATE_MAP)
        old["製單"]["accessories"]["wash_label"]["img"] = ""
        base, _ = self.run_fill({}, tmap=old)
        before = Counter((i.anchor._from.col, i.anchor._from.row) for i in base._images)
        ws, _ = self.run_fill({}, {"acc_images": {"wash_label": [{"image": str(img), "width": 200}]}}, tmap=old)
        new = sorted((Counter((i.anchor._from.col, i.anchor._from.row) for i in ws._images) - before).elements())
        self.assertEqual(new, [(0, 48)])


class TestAccSheetAndTemplates(unittest.TestCase):
    """副料單圖片辨識＋副料範本（使用者原話：「可以選擇放上如圖一這樣的副料圖，然後辨識文字，如果是常用的副料範本，
    也可以將範本存入設定檔，匯出的時候一起會出這樣，然後可以副料品項，"成人童裝女童等"」）。"""

    def setUp(self):
        import shutil
        from app import acc
        self.acc, self.tmp = acc, Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        orig = (store.DATA, store.JOBS, store.SETTINGS_FILE)
        self.addCleanup(lambda: setattr(store, "DATA", orig[0]) or setattr(store, "JOBS", orig[1])
                        or setattr(store, "SETTINGS_FILE", orig[2]))
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.tmp, self.tmp / "jobs", self.tmp / "s.json"
        store.save_settings({})
        for jid in ("J", "K"):
            store.job_dir(jid).mkdir(parents=True, exist_ok=True)
            store.save_job({"id": jid, "data": dict(store.empty_data(), wash_label="白底印黑字"), "log": [], "outputs": [],
                            "photos": [], "review": {}, "pages": []})
        real = service.record_ai
        service.record_ai = lambda *a, **k: None
        self.addCleanup(setattr, service, "record_ai", real)

    def img(self, name="k.png", color="red"):
        p = store.job_dir("J") / "blocks" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (120, 60), color).save(p)
        return p

    def fake_ai(self, out):
        sent = {}

        def fake(settings, system, text, images, schema, name, info=None, **k):
            sent.update(text=text, images=images, schema=schema)
            return out
        real = ai._call
        ai._call = fake
        self.addCleanup(setattr, ai, "_call", real)
        return sent

    def test_read_sheet_fills_only_read_fields(self):
        sent = self.fake_ai({"price_card": "K001", "main_label": "CL-861", "special_tag": "易破掛卡", "wash_label": "",
                             "doubts": [{"field": "主標", "reason": "手寫不清"}]})
        job = self.acc.read_sheet("J", str(self.img()))
        d = job["data"]
        self.assertEqual([d["price_card"], d["main_label"], d["special_tag"], d["wash_label"]],
                         ["K001", "CL-861", "易破掛卡", "白底印黑字"])  # 洗標沒讀到＝保留原本的
        self.assertEqual(d["doubts"], [{"field": "主標", "reason": "手寫不清"}])
        self.assertIn("NET副料資料單", sent["text"])
        self.assertEqual(set(sent["schema"]["properties"]), {"price_card", "main_label", "special_tag", "wash_label", "doubts",
                                                             "price_card_colors", "main_label_colors", "special_tag_colors"})
        self.assertIn("讀取副料單圖片：價格卡 K001", job["log"][-2])

    def test_read_sheet_rejects_outside_path(self):
        outside = self.tmp / "x.png"
        Image.new("RGB", (10, 10)).save(outside)
        with self.assertRaises(ValueError):
            self.acc.read_sheet("J", str(outside))

    def test_template_save_apply_delete(self):
        j = store.load_job("J")
        j["data"].update(price_card="K001", main_label="CL-861", special_tag="")
        j["review"]["acc_images"] = {"price_card": [{"image": str(self.img()), "width": 180, "cell": ""}]}
        store.save_job(j)
        tpls = self.acc.save_template("J", "童裝", "童裝平標")
        self.assertEqual(len(tpls), 1)
        self.assertEqual(store.load_settings()["acc_templates"][0]["category"], "童裝")
        lib = list(self.acc.lib_dir().iterdir())
        self.assertEqual(len(lib), 1)
        self.acc.save_template("J", "童裝", "童裝平標")  # 同品項同名稱＝覆蓋，不會多一個，舊圖清掉
        self.assertEqual(len(store.load_settings()["acc_templates"]), 1)
        self.assertEqual(len(list(self.acc.lib_dir().iterdir())), 1)

        job = self.acc.apply_template("K", "童裝", "童裝平標")
        self.assertEqual([job["data"][k] for k in ("price_card", "main_label", "special_tag", "wash_label")],
                         ["K001", "CL-861", "", "白底印黑字"])
        it = job["review"]["acc_images"]["price_card"][0]
        self.assertTrue(Path(it["image"]).is_file())
        self.assertIn(store.job_dir("K").resolve(), Path(it["image"]).resolve().parents)  # 複製到工作資料夾，刪範本也不影響
        self.assertEqual(it["width"], 180)

        self.acc.delete_template("童裝", "童裝平標")
        self.assertEqual(store.load_settings()["acc_templates"], [])
        self.assertEqual(list(self.acc.lib_dir().iterdir()), [])
        self.assertTrue(Path(it["image"]).is_file())

    def test_export_import_carries_template_images(self):
        j = store.load_job("J")
        j["data"]["price_card"] = "F002"
        j["review"]["acc_images"] = {"main_label": [{"image": str(self.img()), "width": 220}]}
        store.save_job(j)
        self.acc.save_template("J", "成人", "大人標")
        exp = store.export_settings(include_keys=False)
        self.assertEqual(len(exp["acc_lib"]), 1)
        import shutil
        shutil.rmtree(self.acc.lib_dir())
        store.save_settings({"acc_templates": []})
        r = store.import_settings(json.loads(json.dumps(exp)))
        self.assertIn("副料範本 1 個", r["notes"])
        t = store.load_settings()["acc_templates"][0]
        self.assertTrue((self.acc.lib_dir() / t["images"]["main_label"][0]["image"]).is_file())


if __name__ == "__main__":
    unittest.main()


TPL_204 = ROOT / "data/templates/71-15-204 製單 產樣 尺寸表.xlsx"


@unittest.skipUnless(TPL_204.exists(), "沒有使用者範本 71-15-204")
class TestAccLabelElsewhere(unittest.TestCase):
    """使用者範本 71-15-204 的主標在 J35、特殊掛卡在 J45（不是預設的 H35／H47）：照字找到那格寫，不寫到預設格。"""
    def test_found_by_label(self):
        tmp = Path(tempfile.mkdtemp())
        s = dict(store.defaults.default_settings(), output_dir=str(tmp))
        d = dict(store.empty_data(), main_label="小女吊擺標 CL-283/CL-293", main_label_colors="CL-283 #003/#701/#602；CL-293 #900",
                 special_tag="移染掛卡")
        out = tmp / "o.xlsx"
        excel_fill.fill(TPL_204, out, {"data": d, "review": {}, "crop_files": {}, "photos": []}, s)
        ws = openpyxl.load_workbook(out)["製單"]
        self.assertEqual(ws["J35"].value, "*主標：小女吊擺標 CL-283/CL-293")
        self.assertEqual((ws["J36"].value, ws["O36"].value), ("CL-283 #003/#701/#602", "CL-293 #900"))  # 沿用範本 J36、O36
        self.assertIsNone(ws["H35"].value)
        self.assertEqual(ws["J45"].value, "*特殊掛卡:移染掛卡")
        self.assertIsNone(ws["H47"].value)
