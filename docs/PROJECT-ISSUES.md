# 問題清單（2026-12-04 盤點，2026-12-18 重掃）

共 2 項，沒有高嚴重度；循環依賴 0 組。未達重整門檻，不另問重整。

## 1. app/web/app.js 單檔 1054 行（> 800）——2026-12-06 已解決
- 結果：長到 1401 行後，照分區原樣切成 core／job／comment／actions／settings／help／app 7 檔（最大 settings.js 477 行），接回去與原檔逐位元組相同；沙盒 CDP 7 種走查無頁面錯誤；tests/test_filesize.py 擋 > 800 行、載入順序與頂層重名。
- 位置：app/web/app.js
- 證據：project-scan 行數 1054；含載入、上傳、分頁、設定頁、小助手、FAQ、反饋、動作。
- 原因：純 HTML/JS 不打包，功能逐步加在同一檔。
- 影響功能：維護成本（找程式碼、改設定頁時容易誤動其他段）；不影響正確性。
- 嚴重度／優先級：低／低。
- 修法：需要時把設定頁（openSettings 與其輔助函式，約 300 行）拆成 settings.js，FAQ 與小助手拆成 helper.js，比照 penguin.js 用 script 標籤依序載入。
- 預期改善：app.js 降到約 650 行，設定頁修改範圍集中。
- 驗證方式：拆檔前後跑 scratchpad cdp_ui.py 畫面走查與全套測試，畫面無 JS 錯誤、截圖一致。
- 回復方式：還原 index.html 的 script 標籤與 app.js。

## 2. app/service.py 798 行，已貼近 800 上限（2026-12-07；第三十五段加流程秒數後 798，下次改 service.py 前先拆檔）——2026-12-08 已解決
- 解決：用量統計（RUN_TYPES、stats_days、record_limit_hit、learned_limits、usage_stats、estimate_runs、usage_summary）用 AST 原樣搬到 app/usage.py，service 照舊名匯入（server／測試的 service.usage_summary 等不變）；service.py 799 → 655 行。驗證：固定輸入的用量輸出拆前後逐值相同（兩次基準先確認可重現）、全套 195 OK（skipped 6）、project-scan 循環 0。以下為原紀錄。
- 證據：project-scan 行數 787（12-06 為 699）；本週加了停止（ACTIVE／cancel_run）、名稱清單套用、部位對齊。
- 影響：下一個流程功能加進來就會被 tests/test_filesize.py 擋（800 行），屬維護成本，不影響正確性。
- 嚴重度／優先級：低／中（下一次改 service.py 前處理）。
- 修法：把「執行中工作與停止」（ACTIVE、begin_run、_stopped、cancel_run）移到新檔 app/runctl.py，或把複檢流程（verify 相關呼叫）移到 verify.py 旁的 service_verify.py；照 cds-safe-refactor 原樣搬移。
- 驗證方式：搬移前後全套測試＋沙盒 cdp_ui.py stop 走查一致。

## 3. app/service.py 735 行，再度接近 800 上限（2026-12-09 盤點）——未解決，低優先
- 2026-12-18 重掃：service.py 772 行（離 800 只剩 28 行，下次在 service.py 加功能前必須先拆）；最大前端檔 settings.js 606 行、ai.py 666 行。問題 0 項、循環 0 組、原始碼 39 檔（新增 accimg.py、learn.py、setmore.js）。
- 2026-12-15 進度：這次加長褲／短褲自動換類型（auto_size_type）與評語範例；評語範例的兩個純函式（split_issues、comment_examples）放新檔 app/remark.py，service.py 759 行（仍未拆 gloss_*／複檢）。重跑盤點：問題 0 項、循環 0 組、原始碼 36 檔。
- 位置：app/service.py
- 證據：2026-12-08 拆出 usage.py 後 655 行；第四十四段加字元辨識流程（gloss_hint／gloss_fix／gloss_finish／_reread）後 735 行（`wc -l`）。
- 原因：辨識、複檢、字元辨識、評語、存檔流程都在同一檔。
- 影響功能：無（目前功能正常）；超過 800 行 tests/test_filesize.py 會擋。
- 嚴重度與優先級：低（維護成本）。
- 修法：下次要在 service.py 加 30 行以上時，先把字元辨識流程（gloss_* 四個函式）或複檢（run_verify、_reread、verify_settings、custom_settings）原樣搬到新檔，service 照舊名匯入（同 usage.py 做法）。
- 預期改善：service.py 回到 650 行以下。
- 驗證方式：搬移前後固定輸入逐值相同（cds-safe-refactor）、全套測試、循環閘門 0。
- 回復方式：把搬出的函式貼回 service.py、刪新檔與匯入行。
