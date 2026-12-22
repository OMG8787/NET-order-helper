# NET 製單助手 架構與資料流（2026-12-04 盤點，2026-12-08、2026-12-18 依 project-scan 重掃更新：循環 0、問題 0、原始碼 39 檔）

## 入口與執行流程
- `run_app.py`／`py -3 -m app.main` → `app/main.py`：（打包版）`updater.check_and_update()` 查 GitHub 最新 Release，較新就下載、交給換檔批次檔後結束 → 選埠（NET_PORT，預設 8731）、啟動 `server.py`（ThreadingHTTPServer，只綁 127.0.0.1）、開 Edge app 視窗（`--no-window` 不開）。
- 瀏覽器載入 `app/web/index.html` → `penguin.js`（AI 等待畫面）＋`tour.js`（新手教學）＋`imgedit.js`（圖片標註）＋主程式 9 檔 `core.js → job.js → comment.js → actions.js → settings.js → glossary.js → setmore.js → help.js → app.js`（一般 script 共用全域範圍，分工見專案 CLAUDE.md「前端檔案地圖」；夜間模式＝html.dark，存 localStorage），透過 `/api/*` JSON 呼叫後端。
- 開啟後（app.js）：loadState → `checkWhatsNew`（help.js）：設定 seen_version 比目前版號舊就跑必做導覽（tour.js `must`）：「更新完畢」→ 設定頁逐項確認 WHATS_NEW → POST `/api/seen-version` 記版號；新安裝（沒金鑰）直接記。之後背景 `checkUpdate`（core.js）查 GitHub，有新版就全畫面要求更新。

## 分層（依賴只往下，無循環）
| 層 | 模組 | 職責 |
|---|---|---|
| 路由 | server.py | `/api/*` 路由、設定存檔時合併金鑰（遮罩→原值）、靜態檔；輸出 Excel 後呼叫 learn.start |
| 背景 | learn.py | 評語自主學習（預設關）：輸出後在背景執行緒從定稿注意事項整理新評語範例（ai.learn_examples），去重合併進設定；進出時保存／還原 service._TL |
| 流程 | service.py | 上傳→轉圖、辨識（call_ai 唯一入口，記用量）、分頁重新辨識、複檢流程、進度 PROGRESS、輸出、評語 |
| 功能 | ai.py | 各家 AI 呼叫、使用順序 chain_entries（ai_chain＝服務商:模型）→ chain（×金鑰，每個模型從金鑰 1 重試）、額度判斷（只跳過被 429 標記的格子）、逾時不重試直接換下一格、整串上限 AI_TOTAL、撞到上限 limit_hits、回應標頭剩餘額度 |
| | updater.py／version.py | 版號、啟動時自動更新（GitHub Release zip，robocopy 排除 data） |
| | usage.py | AI 用量統計：撞到上限紀錄推算上限（取最大、不低於單日成功用量）、最近 N 天平均、估計還能讀幾份、照使用順序的預估（目前＝第一個未被 429 標記的格子）、設定頁用量表（service 照舊名匯入） |
| | verify.py | 複檢比對（diff）與多數決（vote：任兩次相同採用，三次都不同讀第 4 次，仍不同＝紅色）、尺寸跳法驗算存疑（grading_doubts），純函式 |
| | accimg.py | 副料資料圖片路徑：依設定的資料夾＋副檔名，用副料編號（如 F002）找同名圖片自動附上；使用者移除的不再放回（service.gloss_finish 呼叫，/acclookup） |
| | remark.py | 評語範例：產樣問題拆分（split_issues）、範例句組合（comment_examples）、通知單備註放進檢查筆記（remarks_into_note），純函式不呼叫 AI |
| | acc.py | 讀取副料單圖片（ai.read_acc）、副料範本存／套用／刪除（data/acc_lib） |
| | glossary.py | 字元辨識名詞庫（data/glossary.json）：誤讀自動校正、只差一字的候選、新名詞待確認、使用者手改紀錄與分類、設定檔匯出入帶校正檔與 API 紀錄（store 不能匯入它，避免循環） |
| | pages.py | 頁面轉向重讀（rotate_pages）、尺寸跳法合併（merge_size_values） |
| | excel_fill.py | 填範本；顏色多時插入列（合併格／圖片／公式／列印範圍一起移）；產樣改進事項（圖＋紅字）接在最後一張產樣照片下方、注意事項上方，放不下插入列 |
| | excel_acc.py | 副料（價格卡／主標／特殊掛卡／洗標）：照字樣找格（_find_label）、依顏色分組寫下一列藍字（fill_color_groups） |
| | xlhelp.py | Excel 底層工具（錨點位移、寫值、放圖、列印範圍、列高欄寬換算）；excel_fill 與 excel_acc 共用，拆出來避免互相匯入 |
| | imgsave.py | 儲存路徑：圖片資料夾（相同／自動單號資料夾／指定）、要存哪些圖、複製（同圖不重複） |
| | ingest.py | PDF／ZIP／圖片轉頁面圖 |
| | store.py | data/ 讀寫：settings.json、jobs、model_quota.json、ai_usage.json（days／calls／limit_hits）；金鑰遮罩；load_job 把舊的改進事項文字併進 reminders（improve_into_reminders） |
| 規則 | calc.py／fraction.py／defaults.py | 件數拆分與進位（唯一來源）、分數運算、預設值與範本格位、SECTIONS |

## 資料流
PDF → ingest（頁面圖）→ ai.extract（JSON）→ service.normalize → job.json → 畫面編輯（自動存）→ excel_fill → output\貨號.xlsx＋彙總.csv。
複檢：第 2 次全讀 → verify.diff → 不同的區塊第 3 次讀 → verify.vote → 三次都不同再讀第 4 次 → vote(…, d) 仍不同＝紅色存疑 → job["verify"]（red 計數）；尺寸跳法驗算不過＝黃色存疑（kind grading）；畫面每 0.7 秒讀 `/api/jobs/<id>/progress`。

## 外部服務
Anthropic、OpenAI、Google Gemini、NVIDIA（OpenAI 相容端點）。金鑰只存 data/settings.json，不打包。
GitHub Releases（api.github.com，只讀最新版資訊與下載 zip）；發佈用根目錄 `release.py`（gh release create，zip 排除整個 data，再檢查不含 settings.json／ai_usage.json／model_quota.json）。

## 設定與錯誤
- 設定：defaults.default_settings() 與 data/settings.json 合併（store.load_settings）。
- 錯誤：ai.AIError（含每個順位的原因）→ service.err_line 併一行 → server 回 `{error}`（502）→ 畫面 toast。

## 全域狀態
- service.PROGRESS（記憶體內，各工作的進度格；重開程式就清空，無害）。
- service._TL（執行緒區域：這個請求正在跑哪份工作的進度，call_ai 標「哪個模型使用中」與停止用；learn 背景執行緒進出時保存還原）。
- 前端 S（core.js：設定、工作、版號）、BG（actions.js：背景中的 AI 工作）。
