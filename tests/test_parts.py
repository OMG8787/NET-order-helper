"""尺寸部位名寫法不同時的複檢對齊（2026-12-07 71-85639：PDF 第 3 頁有下袖攏、上身長，複檢後卻沒讀到）。"""
import unittest

from app import service, verify


def m(part, orig="", sv=None):
    return {"part": part, "method": "", "original": orig, "sample": "", "updated": "", "update_date": "", "note": "",
            "grade": "", "size_values": sv or []}


A = {"measurements": [m("胸圍平量", "13 5/8"), m("下袖攏", "4 3/4"), m("上身長", "10 1/2"),
                      m("肩帶長(近前中)", "11 3/4"), m("肩帶長(近外脇)", "11 1/2")]}
B = {"measurements": [m("胸圍平量", "13 5/8"), m("下袖襱", "4 3/4"), m("上身長(前中→腰圍上剪接)", "10 1/2"),
                      m("肩帶長(近前中)", "11 3/4"), m("肩帶長(近外脇)", "11 1/2")]}


def parts(d):
    return [x["part"] for x in d["measurements"]]


class TestPartNames(unittest.TestCase):
    def test_vote_keeps_variant_named_parts(self):
        merged, un = verify.vote(A, B, B, "size")
        self.assertEqual(parts(merged), parts(A))  # 以前：下袖攏、上身長兩列都被刪掉
        self.assertEqual(un, [])

    def test_variant_names_not_a_diff(self):
        self.assertEqual(verify.diff(A, B), {})  # 名稱寫法不同不算不一致，不用多讀第 3 次

    def test_missing_in_both_kept_as_doubt(self):
        short = {"measurements": [x for x in B["measurements"] if x["part"] != "下袖襱"]}
        merged, un = verify.vote(A, short, short, "size")
        self.assertIn("下袖攏", parts(merged))
        self.assertEqual([k for k, *_ in un], ["部位 下袖攏"])

    def test_ambiguous_not_guessed(self):
        ref = [m("胸圍平量"), m("胸圍拉量")]
        self.assertEqual(parts({"measurements": verify.align_parts(ref, [m("胸圍")])}), ["胸圍"])
        ref = [m("肩帶長(近前中)"), m("肩帶長(近外脇)")]  # 括號不同＝不同部位，不可合併
        got = verify.align_parts(ref, [m("肩帶長(近前中)"), m("肩帶長(近外脇)")])
        self.assertEqual(parts({"measurements": got}), ["肩帶長(近前中)", "肩帶長(近外脇)"])

    def test_align_does_not_mutate(self):
        b = {"measurements": [m("下袖襱")]}
        verify.align_parts(A["measurements"], b["measurements"])
        self.assertEqual(b["measurements"][0]["part"], "下袖襱")

    def test_rotated_reread_merges_into_same_row(self):
        data = {"measurements": [m("下袖攏", "4 3/4")]}
        service.merge_size_values(data, {"measurements": [m("下袖襱", sv=[{"size": "8", "value": "4 3/4"}])]})
        self.assertEqual(parts(data), ["下袖攏"])  # 以前會多出一列「下袖襱」
        self.assertEqual(data["measurements"][0]["size_values"], [{"size": "8", "value": "4 3/4"}])


if __name__ == "__main__":
    unittest.main()
