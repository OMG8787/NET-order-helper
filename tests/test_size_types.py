"""三種尺碼類型（大人／童裝／BABY）：用使用者的範例完成品當答案，檢查空白範本填出來的尺碼、代碼、件數、跳碼。

範例檔在 範例/（使用者提供）：空白資料.xlsx＋三份完成品。完成品是舊版範本做的，列號和空白範本不同，
所以依「標題文字」找列，比對值而不是比對座標。
"""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import calc, defaults, excel_fill, service  # noqa: E402

EX = ROOT / "範例"
BLANK = EX / "空白資料.xlsx"


def done(kind):
    return EX / f"樣板 {kind}完成品.xlsx"


def sheet(wb, name):
    return wb[[n for n in wb.sheetnames if n.strip() == name][0]]


def order_block(ws):
    """製單：依 C 欄標題找下單比、代碼、尺寸列，回傳 {sizes, codes, ratios, colors{code: [件數]}}。"""
    rows = {}
    for r in range(1, 40):
        v = str(ws[f"C{r}"].value or "").strip()
        for key, label in (("ratio", "(各尺寸下單比)"), ("code", "代碼"), ("size", "尺寸")):
            if v == label and key not in rows:
                rows[key] = r
    cols = "DEFGH"
    sizes = [str(ws[f"{c}{rows['size']}"].value or "").strip() for c in cols]
    n = len([s for s in sizes if s])
    out = {"sizes": sizes[:n], "codes": [str(ws[f"{c}{rows['code']}"].value or "") for c in cols[:n]],
           "ratios": [ws[f"{c}{rows['ratio']}"].value for c in cols[:n]], "colors": {}}
    r = rows["size"] + 1
    while ws[f"A{r}"].value:
        out["colors"][str(ws[f"A{r}"].value).strip()] = [ws[f"{c}{r}"].value for c in cols[:n]]
        r += 1
    return out


def sizechart_parts(ws):
    """完成品尺寸表：部位名稱、量法、基準值，給測試當 AI 辨識結果用。"""
    hdr = {str(ws.cell(5, c).value).strip(): c for c in range(2, 14) if ws.cell(5, c).value is not None}
    method_c = next(c for k, c in hdr.items() if "量法" in k)
    return hdr, method_c


SAMPLES = {
    # 依 PDF 頁 1 輸入（模擬 AI 辨識結果）：尺碼列、顏色數量、訂單量
    "adult": {"kind": "大人", "style": "71-30-056", "qty": "800", "base": "M",
              "sizes": [("S", "0.7"), ("M", "1"), ("L", "0.8"), ("XL", "", True)],
              "colors": [("215", "咖啡", "300"), ("507", "杏色", "500")]},
    "kid": {"kind": "童裝", "style": "71-85107", "qty": "3200", "base": "8",
            "sizes": [("4", "X"), ("6", "1"), ("8", "1"), ("10", "1"), ("12", "0.8"), ("14", "0.8")],
            "colors": [("003", "米白", "800"), ("705", "藍色", "1000"), ("802", "粉紫", "1400")]},
    "baby": {"kind": "BABY", "style": "71-71504", "qty": "800", "base": "90",
             "sizes": [("80cm", "-"), ("90cm", "1"), ("100cm", "1"), ("110cm", "0.9")],
             "colors": [("102", "卡其", "400"), ("719", "深藍", "400")]},
}


@unittest.skipUnless(BLANK.exists() and all(done(v["kind"]).exists() for v in SAMPLES.values()), "缺少範例資料夾")
class TestSizeTypes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = defaults.default_settings()
        cls.out = {}
        cls.expect = {}
        tmp = Path(tempfile.mkdtemp())
        for t, smp in SAMPLES.items():
            exp = openpyxl.load_workbook(done(smp["kind"]))
            cls.expect[t] = exp
            ws = sheet(exp, "尺寸表")
            hdr, method_c = sizechart_parts(ws)
            base_c = hdr[smp["base"]] if smp["base"] in hdr else hdr[int(smp["base"])] if False else None
            base_c = next(c for k, c in hdr.items() if k == smp["base"])
            meas = []
            for r in range(7, 40):
                name = ws.cell(r, 1).value
                if not name or str(name).startswith("●"):
                    if name:
                        break
                    continue
                val = ws.cell(r, base_c).value
                if val is None:
                    continue  # 童裝分段標題（外層背心／針織Top）
                meas.append({"part": str(name).strip(), "method": str(ws.cell(r, method_c).value or ""),
                             "original": str(val), "sample": "", "updated": "", "update_date": "", "note": ""})
            raw = {"style_no": smp["style"], "order_qty": smp["qty"], "base_size": "",
                   "sizes": [{"name": x[0], "ratio": x[1], "struck": len(x) > 2 and x[2]} for x in smp["sizes"]],
                   "colors": [{"code": c, "name": n, "qty": q, "ratio": "", "swatch": ""} for c, n, q in smp["colors"]],
                   "measurements": meas}
            job = {"data": service.normalize(copy.deepcopy(raw), t, cls.s), "review": {}, "crop_files": {}, "photos": []}
            dst = tmp / f"{t}.xlsx"
            excel_fill.fill(BLANK, dst, job, cls.s)
            cls.out[t] = openpyxl.load_workbook(dst)

    def test_order_sizes_and_codes(self):
        """製單尺碼列與代碼列要和完成品一樣（XL 劃掉不列、童裝 4 碼標 X 不列、BABY 80 比例「-」仍列）。"""
        for t in SAMPLES:
            with self.subTest(t):
                got, exp = order_block(sheet(self.out[t], "製單")), order_block(sheet(self.expect[t], "製單"))
                self.assertEqual(got["sizes"], exp["sizes"])
                self.assertEqual(got["codes"], exp["codes"])

    def test_breakdown_matches_samples(self):
        """各色各碼件數：大人與完成品逐格相同（完成品是公式的格子跳過）；童裝 #003 也逐格相同。"""
        exact = {"adult": None, "kid": {"003"}}
        for t, codes in exact.items():
            with self.subTest(t):
                got, exp = order_block(sheet(self.out[t], "製單")), order_block(sheet(self.expect[t], "製單"))
                for code, vals in exp["colors"].items():
                    if codes and code not in codes:
                        continue
                    for g, e in zip(got["colors"][code], vals):
                        if not (isinstance(e, str) and e.startswith("=")):
                            self.assertEqual(g, e, f"{t} #{code}")

    def test_breakdown_close_to_samples(self):
        """完成品有手動調整（童裝 #705 220/170、#802 末兩碼對調、BABY 140/140/120），沒有單一規則能全部吻合：
        檢查每色合計等於數量、每格與完成品差 ≤ 5（一個進位單位）、比例「-」的碼沒有件數。"""
        for t in ("kid", "baby"):
            got, exp = order_block(sheet(self.out[t], "製單")), order_block(sheet(self.expect[t], "製單"))
            for code, vals in exp["colors"].items():
                with self.subTest(f"{t} #{code}"):
                    g = got["colors"][code]
                    self.assertEqual(sum(v for v in g if v), sum(v for v in vals if isinstance(v, int)))
                    for a, b in zip(g, vals):
                        if b is None:
                            self.assertIsNone(a)
                        else:
                            self.assertLessEqual(abs(a - b), 5)

    def test_sizechart_headers_and_grades(self):
        ws = sheet(self.out["adult"], "尺寸表")
        self.assertEqual([ws[f"{c}5"].value for c in "BDFHJ"], ["S", "M", "L", None, "量法"])
        self.assertEqual((ws["B7"].value, ws["D7"].value, ws["F7"].value), ("=D7-1", "16", "=D7+1"))  # 同完成品
        ws = sheet(self.out["kid"], "尺寸表")
        self.assertEqual([ws[f"{c}5"].value for c in "BDFHJL"], ["6", "8", "10", "12", "14", "量法"])
        self.assertEqual([ws[f"{c}7"].value for c in "BFHJ"], ["=D7-1", "=D7+1", "=F7+1", "=H7+1"])  # 同完成品胸圍
        self.assertIn("L", ws.print_area)
        ws = sheet(self.out["baby"], "尺寸表")
        self.assertEqual([ws[f"{c}5"].value for c in "BDFJ"], ["90", "100", "110", "量法"])
        self.assertEqual((ws["D7"].value, ws["F7"].value), ("=B7+1/2", "=D7+1/2"))  # 同完成品腰圍
        row = next(r for r in range(7, 20) if ws[f"A{r}"].value == "外長")
        self.assertEqual(ws[f"D{row}"].value, f"=B{row}+1.75")  # 帶分數轉小數，同完成品

    def test_sample_sheet_size_label(self):
        labels = {t: sheet(self.out[t], "產樣")["A8"].value for t in SAMPLES}
        self.assertEqual(labels, {"adult": "M", "kid": "8", "baby": "90CM"})


class TestSizeHelpers(unittest.TestCase):
    def test_size_name(self):
        self.assertEqual([calc.size_name(x) for x in ["90cm", " 8號", "xl", "100 CM", "M"]], ["90", "8", "XL", "100", "M"])

    def test_settings_migration_moves_old_tables(self):
        from app import store
        s = defaults.default_settings()
        saved = {"grade_rules": {"胸圍": "2"}, "size_codes": {"S": "99"}}
        store._migrate(s, saved)
        self.assertEqual(s["size_types"]["adult"]["grade_rules"], {"胸圍": "2"})
        self.assertNotIn("grade_rules", s)

    def test_cleanup_jobs(self):
        import os
        import time
        from app import store
        orig = store.JOBS
        with tempfile.TemporaryDirectory() as d:
            store.JOBS = Path(d)
            try:
                for name, age in (("old", 8), ("new", 1)):
                    (Path(d) / name).mkdir()
                    f = Path(d) / name / "job.json"
                    f.write_text("{}")
                    t = time.time() - age * 86400
                    os.utime(f, (t, t))
                self.assertEqual(store.cleanup_jobs(7), ["old"])
                self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["new"])
                self.assertEqual(store.cleanup_jobs(0), [])
            finally:
                store.JOBS = orig


if __name__ == "__main__":
    unittest.main()
