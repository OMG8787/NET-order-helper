"""一次多檔＋一起辨識（2026-12-07）。
使用者原話：「最後我希望可以做到一次多檔案，一天可能要讀3-5個PDF，我希望一次拉入，然後逐個框選後就可以一起跑辨識，
左方歷史紀錄中就會顯示這次拉入的，然後依照日期群組起來，其中還沒辨識的，用淺黃色顯示，然後就可以一起跑，跑完就顯示綠色這樣」
畫面（分組、顏色、依序辨識）在前端 core.js renderJobs／actions.js doBatchExtract；這裡驗後端排序要照拖入順序。"""
import shutil
import tempfile
import unittest
from pathlib import Path

from app import store


class TestJobOrder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        orig = (store.DATA, store.JOBS, store.SETTINGS_FILE)
        self.addCleanup(lambda: (setattr(store, "DATA", orig[0]), setattr(store, "JOBS", orig[1]),
                                 setattr(store, "SETTINGS_FILE", orig[2]), shutil.rmtree(self.tmp, ignore_errors=True)))
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.tmp, self.tmp / "jobs", self.tmp / "s.json"

    def test_same_second_keeps_drop_order(self):
        """同一秒內建好幾份（一次拖多個檔）：清單由新到舊，反過來＝拖入順序（一起辨識照這個順序跑）。"""
        names = [f"款式{i}.pdf" for i in range(8)]
        for n in names:
            store.save_job(store.new_job(n))
        self.assertEqual([j["source"] for j in reversed(store.list_jobs())], names)

    def test_new_status_is_todo(self):
        """新建＝「新檔」：前端 jobTodo 認得的狀態（淺黃色）。"""
        store.save_job(store.new_job("a.pdf"))
        self.assertEqual(store.list_jobs()[0]["status"], "新檔")


class TestImproveMerged(unittest.TestCase):
    """使用者 2026-12-07：「"改進事項（一行一條，放在產樣照片下方）"這區塊可以刪除，因為已經有下方"改進事項：圖＋紅字…"這樣就夠了」。"""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        orig = (store.DATA, store.JOBS, store.SETTINGS_FILE)
        self.addCleanup(lambda: (setattr(store, "DATA", orig[0]), setattr(store, "JOBS", orig[1]),
                                 setattr(store, "SETTINGS_FILE", orig[2]), shutil.rmtree(self.tmp, ignore_errors=True)))
        store.DATA, store.JOBS, store.SETTINGS_FILE = self.tmp, self.tmp / "jobs", self.tmp / "s.json"

    def test_old_improve_moves_into_reminders(self):
        job = store.new_job("a.pdf")
        job["review"].update(improve=["袖口要直", " ", "下擺改短"], reminders=[{"text": "圖說", "image": "x.png"}])
        store.save_job(job)
        r = store.load_job(job["id"])["review"]
        self.assertEqual(r["improve"], [])
        self.assertEqual([b["text"] for b in r["reminders"]], ["袖口要直\n下擺改短", "圖說"])
        self.assertEqual(store.improve_texts(r), ["袖口要直\n下擺改短", "圖說"])
        store.save_job(dict(store.load_job(job["id"])))
        self.assertEqual(len(store.load_job(job["id"])["review"]["reminders"]), 2)  # 再讀不會重複併

    def test_old_single_image_moves_into_images(self):
        """一項多張圖（使用者 2026-12-08：「改進事項我希望同一格中可以放不只一張照片」）：舊的單張 image 搬進 images。"""
        job = store.new_job("a.pdf")
        job["review"]["reminders"] = [{"text": "圖說", "src": "o.png", "image": "o_標註.jpg", "marks": [{"t": "rect"}], "width": 250, "cell": ""},
                                      {"text": "只有字"}]
        store.save_job(job)
        r = store.load_job(job["id"])["review"]["reminders"]
        self.assertEqual(r[0]["images"], [{"src": "o.png", "image": "o_標註.jpg", "marks": [{"t": "rect"}], "width": 250}])
        self.assertFalse({"src", "image", "marks", "width"} & set(r[0]))
        self.assertEqual(r[1]["images"], [])
        store.save_job(dict(store.load_job(job["id"])))
        self.assertEqual(store.load_job(job["id"])["review"]["reminders"][0]["images"][0]["image"], "o_標註.jpg")  # 再讀不變

    def test_ai_comment_replaces_previous_ai_item(self):
        r = {"improve": [], "reminders": [{"text": "舊的 AI", "ai": True}, {"text": "自己加的", "image": "x.png"}]}
        store.improve_into_reminders(r, ["新的一", "新的二"])
        self.assertEqual([b["text"] for b in r["reminders"]], ["新的一\n新的二", "自己加的"])
        store.improve_into_reminders(r, [])
        self.assertEqual([b["text"] for b in r["reminders"]], ["自己加的"])  # AI 沒產生改進事項＝拿掉舊的那項


if __name__ == "__main__":
    unittest.main()
