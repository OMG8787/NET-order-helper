# NET 製單助手（專案規則）

## 技術棧與指令
- Python 3.14；pymupdf、Pillow、openpyxl；AI SDK：anthropic、openai、google-genai。前端純 HTML/JS（app/web），標準庫 http.server 只綁 127.0.0.1。
- 開發啟動：`py -3 -m app.main`（`NET_PORT` 可指定埠，預設 8731）；`--no-window` 不開 Edge。
- 測試：`py -3 -m unittest discover -s tests`（約 3 分鐘，不要和畫面走查同時跑）；畫面走查：`py -3 tests/ui/run_ui.py [名稱關鍵字]`（無頭 Edge，5 支同時跑約 1 分鐘，改了 app/web 要跑）；打包：`py -3 build.py` → `dist\NET製單助手\`（經 resgate.py 跑）。

## 分層（依賴方向只能往下）
- `server.py`（路由）→ `pickdlg.py`（Windows 選資料夾／檔案視窗）／`learn.py`（評語自主學習，背景）／`acc.py`（副料單、副料範本）→ `service.py`（流程）→ `accimg.py`（副料圖片路徑找圖）／ `ai.py`／`excel_fill.py`（→`excel_acc.py`→`xlhelp.py`）／`usage.py`／`imgsave.py`／`ingest.py`／`glossary.py`（→`store.py`）／`remark.py`（評語範例，不呼叫 AI）／`store.py` → `calc.py`／`fraction.py`／`defaults.py`。
- 業務規則唯一來源：件數拆分、比例、打樣值取捨在 `calc.py`；範本格位與預設值在 `defaults.py`；不可在別處重算。
- 新增 AI 服務：在 `defaults.PROVIDERS` 登記＋`ai.py` 加 `_<name>()` 並放進 `_call` 的對照表＋補測試。

## 保護規則
- 不得因為看起來多餘就刪（範本對照、相容舊範本的程式碼都有用途）。
- 改既有行為（Excel 輸出格位、件數計算）要在回報裡獨立列出，並跑與使用者成品逐格比對的測試。
- 不可逆操作先問；`data/settings.json` 含 API Key，不可打包、不可外傳。
- 改了畫面要重截手冊圖（`app/web/manual/`）。

## 前端檔案地圖（一般 <script>、共用全域範圍；只讀要改的那個檔）
- 載入順序（index.html，不可換）：penguin.js → tour.js → imgedit.js → core.js → job.js → comment.js → actions.js → settings.js → glossary.js → setmore.js → help.js → app.js。
- core.js：$／esc／api／toast／busy、loadState、上方 AI 標籤、右下角額度（renderQuota）。
- job.js：上傳與拖曳、工作畫面、存疑摘要、儲存、各分頁（基本資料／件數／尺寸／產樣與評語 tabComment）。
- comment.js：加強提醒區、評語圖文說明。imgedit.js：圖片標註編輯器。
- actions.js：反饋、AI 辨識／複檢／重新辨識／輸出。settings.js：設定頁全部（字元辨識區塊在 glossary.js）。glossary.js：設定頁「字元辨識」（最終檢查 AI、名詞庫、待確認新名詞、手改紀錄、匯出校正檔）。setmore.js：設定頁「副料資料圖片路徑」「評語自主學習」。help.js：小助手、FAQ、新手教學步驟。app.js：啟動綁定。
- 每個程式檔 ≤ 800 行（tests/test_filesize.py 會擋）；新檔要加進 index.html 與該測試的 MAIN_ORDER；頂層名稱不可跨檔重複。
