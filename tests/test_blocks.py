"""評語圖文說明：設定開啟才放；可只有文字、只有圖、圖＋文；指定儲存格或自動接在最下方；列印範圍跟著延伸。"""
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import defaults, excel_fill, service  # noqa: E402

BLANK = ROOT / "data" / "templates" / "空白資料.xlsx"


@unittest.skipUnless(BLANK.exists(), "data/templates/空白資料.xlsx 不在")
class TestBlocks(unittest.TestCase):
    def run_fill(self, blocks, on=True, reminders=None, improve=None, photos=0, rich=False):
        s = defaults.default_settings()
        s["comment_blocks"] = on
        with tempfile.TemporaryDirectory() as d:
            img = Path(d) / "a.png"
            Image.new("RGB", (400, 200), "red").save(img)
            for b in blocks + (reminders or []):
                for m in [b] + (b.get("images") or []):
                    if m.get("image") == "IMG":
                        m["image"] = str(img)
            job = {"data": service.normalize({"style_no": "T1"}, "adult", s), "review": {"blocks": blocks, "reminders": reminders or [], "improve": improve or []},
                   "crop_files": {}, "photos": [str(img)] * photos}
            dst = Path(d) / "o.xlsx"
            rep = excel_fill.fill(BLANK, dst, job, s)
            wb = openpyxl.load_workbook(dst, rich_text=rich)
            ws = wb[[n for n in wb.sheetnames if n.strip() == "產樣"][0]]
            src = openpyxl.load_workbook(BLANK)
            base_rows = src[[n for n in src.sheetnames if n.strip() == "產樣"][0]].max_row
            return ws, rep, base_rows

    def test_off_does_nothing(self):
        ws, rep, base = self.run_fill([{"text": "不該出現", "cell": "M5"}], on=False)
        self.assertIsNone(ws["M5"].value)

    def test_text_at_cell(self):
        ws, rep, _ = self.run_fill([{"text": "第一行\n第二行", "sheet": "產樣", "cell": "M5"}])
        self.assertEqual((ws["M5"].value, ws["M6"].value), ("第一行", "第二行"))
        self.assertTrue(ws.print_area.endswith("$P$83") or "$P$" in ws.print_area)  # 範本列印範圍已含 M 欄，不會縮小

    def test_image_and_text_below_auto_stack(self):
        ws, rep, base = self.run_fill([{"text": "圖說", "image": "IMG", "width": 300},
                                       {"text": "第二項", "cell": ""}])
        self.assertEqual(len(ws._images), 1)
        anchor = ws._images[0].anchor._from
        self.assertEqual((anchor.col, anchor.row + 1), (0, base + 2))  # 接在範本最後一列下方
        texts = {ws.cell(r, 1).value: r for r in range(base + 2, base + 40) if ws.cell(r, 1).value}
        self.assertIn("圖說", texts)
        self.assertGreater(texts["圖說"], base + 2)  # 文字在圖下方
        self.assertGreater(texts["第二項"], texts["圖說"])  # 第二項接著往下排
        last = int("".join(ch for ch in ws.print_area.split(":")[-1] if ch.isdigit()))
        self.assertGreaterEqual(last, texts["第二項"])

    def test_text_right_of_image(self):
        ws, rep, _ = self.run_fill([{"text": "右邊說明", "image": "IMG", "width": 300, "cell": "A70", "text_pos": "right"}])
        row = [ws.cell(70, c).value for c in range(1, 15)]
        self.assertIn("右邊說明", row)
        self.assertGreater(row.index("右邊說明"), 0)

    def test_bad_cell_warns(self):
        ws, rep, _ = self.run_fill([{"text": "x", "cell": "zz"}])
        self.assertTrue(any("看不懂" in w for w in rep.warnings))


    # ---- 改進事項（圖＋紅字，資料鍵 reminders，舊名加強提醒）：一律開啟、放產樣改進事項區、文字紅色粗體在圖右側 ----
    # 使用者原話（2026-12-07）：「要將文字改成"改進事項"並存放位置改為綠色改進事項的位置中」；與改進事項文字「合併成同一個」
    def test_reminder_always_on_red_right(self):
        ws, rep, base = self.run_fill([], on=False, reminders=[{"text": "車縫線要直", "image": "IMG", "width": 300, "cell": "A70"}])
        self.assertEqual(len(ws._images), 1)
        row = [ws.cell(70, c) for c in range(1, 15)]
        hit = [c for c in row if c.value == "車縫線要直"]
        self.assertTrue(hit, "文字應在圖的右側同一列（自己填了儲存格就照那格）")
        self.assertGreater(hit[0].column, 1)
        self.assertEqual(hit[0].font.color.rgb, "FFFF0000")
        self.assertTrue(hit[0].font.bold)
        self.assertTrue(any("改進事項" in n for n in rep.notes))

    def rows_of(self, ws):
        m = defaults.default_settings()["template_map"]["產樣"]
        return excel_fill._find_row(ws, m["improve_marker"]), excel_fill._find_row(ws, m["notice_marker"]), m

    def test_in_improve_area_after_text(self):
        """改進事項文字 2 條 → 圖＋紅字接在第 3 行的位置，注意事項上方；圖文說明照舊在最下方。"""
        ws, rep, base = self.run_fill([{"text": "圖文說明"}], on=True, reminders=[{"text": "提醒A"}], improve=["第一條", "第二條"])
        r_imp, r_not, m = self.rows_of(ws)
        start = r_not - m["improve_lines"] - 1
        col = openpyxl.utils.column_index_from_string(m["improve_col"])
        self.assertEqual([ws.cell(start + k, col).value for k in range(3)], ["第一條", "第二條", "提醒A"])
        self.assertEqual(ws.cell(start + 2, col).font.color.rgb, "FFFF0000")
        texts = {ws.cell(r, 1).value: r for r in range(r_not, ws.max_row + 1) if ws.cell(r, 1).value}
        self.assertGreater(texts["圖文說明"], r_not)

    def test_no_text_follows_last_photo(self):
        """沒有改進事項文字：圖＋紅字接在最後一張產樣照片下方（空一列），不留空著的照片格與文字預留列（使用者 2026-12-07「都浪費了」）。"""
        ws, rep, base = self.run_fill([], on=False, reminders=[{"text": "紅字", "image": "IMG", "width": 300}], photos=2)
        r_imp, r_not, m = self.rows_of(ws)
        imgs = sorted(ws._images, key=lambda i: i.anchor._from.row)
        photo_bottom = max(i.anchor._from.row + 1 + excel_fill._rows_for_height(ws, i.anchor._from.row + 1, i.anchor.ext.height / 9525) - 1
                           for i in imgs[:-1])  # 照片實際顯示高度（anchor 的 EMU；讀回來的 img.height 是原圖像素）
        rows = [i.anchor._from.row + 1 for i in imgs]
        self.assertEqual(rows[-1], photo_bottom + 2)
        self.assertLess(rows[-1], r_not - m["improve_lines"] - 1)  # 比文字預留列更上面
        ws2, _, _ = self.run_fill([], on=False, reminders=[{"text": "紅字"}])
        r_imp2, _, m2 = self.rows_of(ws2)
        self.assertEqual(ws2.cell(r_imp2 + 2, openpyxl.utils.column_index_from_string(m2["improve_col"])).value, "紅字")  # 沒照片＝標題下空一列

    def test_multi_images_side_by_side_text_right(self):
        """一項多張圖（使用者 2026-12-08「同一格中可以放不只一張照片」）：圖由左往右並排在同一列，紅字在最後一張圖右側。"""
        ws, rep, base = self.run_fill([], on=False, reminders=[{"text": "兩張都要改", "images": [{"image": "IMG", "width": 200}, {"image": "IMG", "width": 200}]}])
        imgs = sorted(ws._images, key=lambda i: i.anchor._from.col)
        self.assertEqual(len(imgs), 2)
        (c1, r1), (c2, r2) = [(i.anchor._from.col, i.anchor._from.row) for i in imgs]
        self.assertEqual(r1, r2)
        self.assertEqual(c2, c1 + excel_fill._cols_for_width(ws, c1 + 1, 200))  # 第二張緊接第一張右側
        hit = [c for row in ws.iter_rows(min_row=r1 + 1, max_row=r1 + 1) for c in row if c.value == "兩張都要改"]
        self.assertTrue(hit)
        self.assertEqual(hit[0].column, c2 + 1 + excel_fill._cols_for_width(ws, c2 + 1, 200))
        self.assertEqual(hit[0].font.color.rgb, "FFFF0000")

    def test_multi_images_wrap_and_stay_above_notice(self):
        """放不下一排就換下一排；全部在注意事項上方（不夠就插入列）。"""
        ws, rep, base = self.run_fill([], on=False, reminders=[{"text": "三張", "images": [{"image": "IMG", "width": 450}] * 3}])
        r_imp, r_not, m = self.rows_of(ws)
        pos = sorted((i.anchor._from.row, i.anchor._from.col) for i in ws._images)
        self.assertEqual(len(pos), 3)
        self.assertGreater(len({r for r, _ in pos}), 1)  # 有換排
        last_col = openpyxl.utils.range_boundaries(ws.print_area.split("!")[-1].replace("$", ""))[2]
        src = openpyxl.load_workbook(BLANK)
        sws = src[[n for n in src.sheetnames if n.strip() == "產樣"][0]]
        self.assertEqual(last_col, openpyxl.utils.range_boundaries(sws.print_area.split("!")[-1].replace("$", ""))[2])  # 多張圖不把列印範圍往右撐
        for img in ws._images:
            top = img.anchor._from.row + 1
            self.assertGreater(top, r_imp)
            self.assertLess(top + excel_fill._rows_for_height(ws, top, img.anchor.ext.height / 9525) - 1, r_not)
            self.assertLessEqual(img.anchor._from.col + excel_fill._cols_for_width(ws, img.anchor._from.col + 1, 450), last_col)
        self.assertFalse(rep.warnings and any("改進事項" in w for w in rep.warnings))

    def test_area_captions_below_each_image_text_below_all_blue(self):
        """改進區（使用者 2026-12-09）：每張圖的說明在該圖正下方、整區說明在所有圖下方、文字顏色可選（藍）。"""
        rem = [{"text": "整區", "text_pos": "below", "color": "blue",
                "images": [{"image": "IMG", "width": 200, "text": "圖一說明"}, {"image": "IMG", "width": 200, "text": "圖二說明\n第二行"}]}]
        ws, rep, _ = self.run_fill([], on=False, reminders=rem)
        r_imp, r_not, _ = self.rows_of(ws)
        (r1, c1), (r2, c2) = sorted((i.anchor._from.row + 1, i.anchor._from.col + 1) for i in ws._images)
        self.assertEqual(r1, r2)
        nr = excel_fill._rows_for_height(ws, r1, 100)
        self.assertEqual(ws.cell(r1 + nr, c1).value, "圖一說明")
        self.assertEqual((ws.cell(r1 + nr, c2).value, ws.cell(r1 + nr + 1, c2).value), ("圖二說明", "第二行"))
        self.assertEqual(ws.cell(r1 + nr + 2, c1).value, "整區")  # 圖說明最多 2 行，整區說明接在下面
        for r, c in [(r1 + nr, c1), (r1 + nr + 2, c1)]:
            self.assertEqual(ws.cell(r, c).font.color.rgb, "FF0070C0")
            self.assertTrue(ws.cell(r, c).font.bold)
        self.assertLess(r1 + nr + 2, r_not)

    def test_line_colors_per_line(self):
        """逐行顏色（使用者 2026-12-22：「可能我這一行要紅色 這一行黑色」）：line_colors 指定的行照指定色、沒指定的用整區顏色；圖說明也適用。"""
        rem = [{"text": "第一行紅\n第二行黑\n第三行藍", "text_pos": "below", "color": "red",
                "line_colors": {"第二行黑": "black", " 第三行藍 ": "blue", "圖說黑": "black", "沒有這行": "blue"},
                "images": [{"image": "IMG", "width": 200, "text": "圖說黑"}]}]
        ws, rep, _ = self.run_fill([], on=False, reminders=rem)
        got = {c.value: c.font.color.rgb for row in ws.iter_rows() for c in row
               if c.value in ("第一行紅", "第二行黑", "第三行藍", "圖說黑")}
        self.assertEqual(got, {"第一行紅": "FFFF0000", "第二行黑": "FF000000", "第三行藍": "FF0070C0", "圖說黑": "FF000000"})

    def test_line_segments_rich_text(self):
        """同一行部分文字不同色（使用者 2026-12-22：「某段文字可修改顏色」）：line_segs 位置以去掉頭尾空白的行算，寫成儲存格多色文字。"""
        from openpyxl.cell.rich_text import CellRichText
        rem = [{"text": "袖口太緊請修改\n  前後片OK  \n全段藍", "text_pos": "below", "color": "red",
                "line_colors": {"全段藍": "black"},
                "line_segs": {"袖口太緊請修改": [[0, 4, "black"]], "前後片OK": [[3, 5, "blue"]], "全段藍": [[0, 3, "blue"]],
                              "沒有這行": [[0, 1, "blue"]]},
                "images": [{"image": "IMG", "width": 200}]}]
        ws, rep, _ = self.run_fill([], on=False, reminders=rem, rich=True)
        got = {}
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None and str(c.value).strip() in ("袖口太緊請修改", "前後片OK", "全段藍"):
                    v = c.value
                    got[str(v).strip()] = ([(b.text, b.font.color.rgb) for b in v] if isinstance(v, CellRichText) else [(v, c.font.color.rgb)])
        self.assertEqual(got["袖口太緊請修改"], [("袖口太緊", "FF000000"), ("請修改", "FFFF0000")])
        self.assertEqual(got["前後片OK"], [("  前後片", "FFFF0000"), ("OK", "FF0070C0"), ("  ", "FFFF0000")])
        self.assertEqual(got["全段藍"], [("全段藍", "FF0070C0")])  # 整行都被改成同一色：一般儲存格、字色＝藍

    def test_line_runs_function(self):
        self.assertIsNone(excel_fill.line_runs("abc", "R", None))
        self.assertEqual(excel_fill.line_runs("abcd", "FFFF0000", [[1, 3, "blue"], ["x", 1, "red"], [0, 1, "紫"]]),
                         [("a", "FFFF0000"), ("bc", "FF0070C0"), ("d", "FFFF0000")])

    def test_area_caption_kept_when_images_missing(self):
        rem = [{"text": "", "images": [{"image": str(ROOT / "沒有這張.png"), "text": "圖說還在"}]}]
        ws, rep, _ = self.run_fill([], on=False, reminders=rem)
        self.assertTrue(any(c.value == "圖說還在" for row in ws.iter_rows() for c in row))
        self.assertTrue(any("找不到" in w for w in rep.warnings))

    def test_improve_texts_include_captions(self):
        from app import store
        r = {"reminders": [{"text": "整區", "images": [{"text": "圖一"}, {"text": " "}]}, {"text": "", "images": []}]}
        self.assertEqual(store.improve_texts(r), ["整區", "圖一"])

    def test_big_images_insert_rows_before_notice(self):
        """圖放不下：在注意事項前插入列，注意事項與結尾「*請提供大貨布」整段往下、內容不被蓋到。"""
        src = openpyxl.load_workbook(BLANK)
        sws = src[[n for n in src.sheetnames if n.strip() == "產樣"][0]]
        _, n0, m = self.rows_of(sws)
        after0 = [sws.cell(n0 + k, c).value for k in range(10) for c in range(1, 12)]
        rem = [{"text": f"提醒{k}", "image": "IMG", "width": 600} for k in range(3)]
        ws, rep, base = self.run_fill([], on=False, reminders=rem, improve=["第一條"])
        r_imp, r_not, _ = self.rows_of(ws)
        self.assertGreater(r_not, n0)  # 有插入列
        self.assertEqual(len(ws._images), 3)
        bottoms = []
        for img in ws._images:
            self.assertGreater(img.anchor._from.row + 1, r_imp)
            bottoms.append(img.anchor._from.row + 1 + excel_fill._rows_for_height(ws, img.anchor._from.row + 1, 600 * 200 / 400) - 1)
        self.assertLess(max(bottoms), r_not)  # 圖的下緣在注意事項上方
        after = [ws.cell(r_not + k, c).value for k in range(10) for c in range(1, 12)]
        self.assertEqual(after[:11], after0[:11])  # 注意事項標題列原樣下移
        self.assertTrue(excel_fill._find_row(ws, m["notice_end_marker"]))


class TestSampleParts(unittest.TestCase):
    """產樣頁的部位清單＝會寫進 Excel 的部位（只有日期更新值、沒有規定尺寸的也要列出；使用者回報前中-剪接1 沒顯示）。"""
    def test_updated_only_part_listed(self):
        from unittest import mock
        from app import store
        s = defaults.default_settings()
        d = service.normalize({"measurements": [
            {"part": "衣長", "original": "27"},
            {"part": "前中-剪接1", "original": "", "sample": "", "updated": "4"},
            {"part": "空的", "original": ""}]}, "adult", s)
        with mock.patch.object(store, "load_job", return_value={"data": d}), mock.patch.object(store, "load_settings", return_value=s):
            pv = service.preview("x")
        self.assertEqual(pv["sample_parts"], ["衣長", "前中-剪接1"])
        self.assertEqual(pv["spec"]["前中-剪接1"], "")


if __name__ == "__main__":
    unittest.main()
