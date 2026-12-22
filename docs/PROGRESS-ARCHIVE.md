# PROGRESS 封存（2026-12-02～12-03，從 PROGRESS.md 原文搬來）

## 2026-12-02 初版完成
- 單機程式：`啟動.bat` → 本機網頁（Edge App 視窗）。程式碼在 `app/`，資料在 `data/`（設定含 API Key、工作紀錄），輸出在 `output/`（Excel＋`彙總.csv`）。
- 測試：`py -3 -m unittest discover -s tests`（16 項，含與使用者成品 `71-37-353_製單產樣尺寸表.xlsx` 逐格比對）。
- 決策：2026-12-02｜件數四捨五入到 5 的倍數，再補尾差讓每色合計等於數量｜使用者成品 205/295/295/205、165/235/235/165 只有這個規則對得上｜tests/test_core.py
- 決策：2026-12-02｜尺寸表的日期更新尺寸預設只放更新值（設定可改為並列兩列）｜使用者成品帽長只放 12 3/4，跟提示詞寫的並列不同｜待使用者確認
- 未驗證：真實 AI 辨識品質（沒有用真金鑰跑過，只確認三家的請求格式都有送到伺服器）。
- 待使用者確認：成衣交期（PDF 入倉 1/15、成品寫 1/5）的換算規則；`(原).xlsx` 與成品哪份是最終格式。

## 2026-12-02 可攜版
- 要給別台電腦用：`py -3 build.py` → `dist\NET製單助手\`（約 193 MB，免裝 Python，雙擊 exe）。只帶範本，不帶 API Key、工作紀錄。
- 設定檔的路徑改存相對路徑（store.to_rel/to_abs），資料夾搬到別處仍可用；已用複製到其他位置的 exe 跑完整流程驗證。
- 決策：2026-12-02｜伺服器改用 SO_EXCLUSIVEADDRUSE、預設埠 8731，被占用就自動換埠｜使用者電腦上的「任務看板」也用 8765，Windows 允許重複綁定，結果開錯程式｜使用者截圖

## 2026-12-02 操作小助手與手冊
- 程式右上「操作小助手」：依進度標出下一步（app.js helperSteps）＋常見問題；未設金鑰時自動打開。
- 操作手冊 `app/web/manual.html`（截圖在 `app/web/manual/`，用 headless Edge 截的），打包時另放一份 `操作手冊.html` 在 dist 最外層。改畫面後要重截圖。

## 2026-12-02 模型下拉選單
- 設定頁三家 AI 的模型改成下拉選單（defaults.PROVIDERS catalog＋「從 AI 公司取得最新模型清單」存進 online_models＋「其他（自行輸入）」）；每家可設備用模型（逗號分隔）。
- 503 忙碌：自動重試 3 次（3/8/15 秒）後改用備用模型（ai._call）。已用使用者 Gemini 金鑰實跑列模型，取回 13 個。
- 已補專案 CLAUDE.md、盤點 docs/PROJECT-INVENTORY.md、閘門 tests/test_gate.py（循環 0）。
- 下一步：用真金鑰跑一份 PDF 驗證辨識品質；仍待使用者確認交期換算、日期更新單列/雙列、童裝尺碼代碼。

## 2026-12-03 模型順位 1～4
- 設定頁每家 AI 改成「順位 1～4」四個下拉（順位 1 存 models、2～4 存 backup_models，舊設定相容）。
- ai._call：忙碌先重試；今日額度用完（Gemini 429 含 PerDay）、太頻繁、找不到模型 → 換下一順位；金鑰錯誤直接報錯。
- 今日用完的模型記在 data/model_quota.json，當天跳過、到恢復時間自動失效（Gemini＝美西午夜，ai.quota_reset 自算夏令時間，因 Windows 無 tzdata）。設定頁可「清除今日額度用完標記」。
- 所有 AI 呼叫統一走 service.call_ai。測試 29 項通過（1 項缺舊範本略過）。
- 注意：專案根目錄的成品 `71-37-353_製單產樣尺寸表.xlsx` 與 `(原).xlsx` 不見了（不是程式刪的）；Excel 比對測試改用 data/templates 的同一份。

## 2026-12-03 尺碼類型、自動清理、檔名
- 拖入 PDF 先問尺碼類型（大人 S～XXL／童裝 6～14／BABY 80～110）；設定 size_types 各自有尺碼、基準碼、製單代碼、跳碼（來源：範例/三份完成品）。calc.type_cfg 為唯一入口。
- 製單：劃掉的碼不列、比例「-」的碼列但無件數（BABY 80）、不在類型清單的碼不列（童裝 4）。尺寸表 5 碼時第 5 碼放 J、量法移到 L 並延伸列印範圍。帶分數跳碼轉小數（1 3/4→1.75）。
- 工作紀錄保留天數 keep_days 預設 7（開程式、拖新檔時刪 data/jobs 舊資料夾；output 不刪）。
- 輸出檔名＝貨號.xlsx（重複加時間）。範本改為 data/templates/空白資料.xlsx。
- 測試 37 項（tests/test_size_types.py 用 範例/ 完成品比對）。大人逐格相同；童裝 #705、#802、BABY 件數與完成品差 5（手動調整，無單一規則），待使用者決定。
- 未做：真金鑰跑三份範例 PDF 的 AI 辨識；童裝兩件式（背心＋針織TOP）同名部位在產樣誤差會互相覆蓋。
- 2026-12-03：BABY 上衣部位（胸圍、單肩寬…）不在 BABY 跳碼表 → 尺寸表只有基準碼；已加警告，跳碼值待使用者提供。範例/ 只剩空白資料.xlsx，三份完成品比對測試會略過。
- 2026-12-03：使用說明.txt、操作手冊（尺碼類型、保留天數、刪除、檔名、錯誤提醒）、小助手 FAQ 補齊；重截 04-basic.jpg；已重新打包。

## 下一步（2026-12-03 使用者要求，未開始）
- 〔已完成 2026-12-03〕NVIDIA：ai._nvidia（chat.completions＋nvext.guided_json，不支援時退回純提示詞；```json 會剝掉）、list_models、tests/test_nvidia.py（假用戶端）。預設不寫死模型，使用者要先取清單選能看圖的模型。**未用真金鑰實測**。
- BABY 上衣跳碼值、件數分配規則：待使用者提供。

## 2026-12-03 使用者回報「按下去閃一下 CMD 就關」
- 本機原始碼版與 dist exe 都能正常啟動（跑到逾時沒有閃退），原因還沒確定。
- 已加：app/main.py run() 包住啟動流程，出錯會寫 data\啟動錯誤.txt 並停在「按 Enter 關閉」；run_app.py 改呼叫 run()；啟動.bat 統一成 CRLF。
- 已重新打包 dist，42 個測試 OK（6 個 skip 是範例檔不在）。
- 下一步：等使用者回報是點哪個檔、從哪裡點（是否在 ZIP 裡直接點、_internal 是否在旁邊），或傳 啟動錯誤.txt。

## 2026-12-03 新功能：PDF 有尺寸跳法就照 PDF，沒有才用設定跳碼表
- 使用者原話：「增加一個功能，PDF中如果有特定尺寸跳法就依照PDF的，但是如果沒有就照原定的」；驗證：「使用 C:/Users/jason/Downloads/71-75104.pdf 為範例測試看看」
- 已做：
  - ai.py：measurements 加 `size_values`［{size, value}］與 `grade`。
  - prompts/extract.md：加尺寸跳法規則。
  - calc.py：`pdf_size_key`、`pdf_size_values`、`pdf_value_ok`、`pdf_suspects`、`size_grade`（PDF＞PDF 跳碼欄＞設定跳碼表；帶 ± 的是容許誤差，不採用）、`delta_expr`。
  - excel_fill.py：PDF 的值用「＝基準碼欄 ± 差」；讀錯可疑會提醒；照 PDF 推算的部位寫進 notes。
  - app.js：尺寸分頁新增「PDF 尺寸跳法」欄（格式 90=13、100=13 1/2）。
  - tests/test_pdf_grade.py；全部 49 個測試 OK（6 個 skip）。
- **實測 71-75104（Gemini 3.8 Flash）有問題**：第 2 頁跳法表是橫著掃描的。
  - 第 1 次把 100 碼讀成紅字 1/2。
  - 第 2 次整排往左錯一欄（80 是空欄卻被填值）。
  - 2 倍合理範圍檢查抓不到錯欄。
- 正確值（90/100/110）：胸圍 13/13½/14、下擺寬 15½/16¼/17、單肩寬 2⅛/2⅜/2⅝、下袖攏 4½/4¾/5、身長 11½/12½/13½、前領深 2½/2¾/2¾、後領深 3/3⅛/3⅛、領內寬 5/5¼/5½、肩帶全長 5½/建議/建議。
- 待做：
  1. 加「PDF 基準碼值必須等於原樣值」與「隨尺碼遞增」的檢查，不符就整列不用 PDF 並提醒。
  2. 視轉正頁面後的實測結果，決定要不要做「橫向頁自動轉正」（例如讓 AI 回報哪頁是橫的，轉正後再讀一次跳法）。
  3. 重新打包、重截手冊圖。

## 2026-12-03 使用者新需求（尚未開始，下次對話做）
1. 評語：「評語的部分可以增加圖文說明，加文加圖都可以自由搭配，這樣可以更加客製化，甚至選位置(功能從設定區塊作開關)」
2. 設定頁：「設定的部分幫我每個區塊都預設禁填，要各區塊單獨開啟編輯，避免不小心點到沒注意到導致跑版，即使點到編輯，編輯完畢後還需要確認編輯內容才能儲存，沒有儲存需要提醒，避免改了很多都沒存到」
3. AI 服務排序：「增加AI服務排序，當某服務商失敗後可以接續換下一個服務商的使用，這樣順序就可以變成原先1-4改成 服務商ABCD A1>A2>B1>C1>A3 可以自由搭配」
   - 現況：ai.model_order 只在同一服務商內排順位 1～4；要改成跨服務商的「服務商＋模型」清單，_call 依序換，額度紀錄改成以服務商＋模型為單位。
- 2026-12-03 轉正實測：把第 2 頁轉正（順時針 90°）後只送這一頁給 Gemini，90/100/110 的數值**全部讀對**。只有「身長」被讀成「身高」，「建議」沒有讀到。
  - 結論：要做「橫向頁自動轉正」。做法候選：讓 AI 在辨識結果回報橫著的頁碼與方向，程式把頁面圖轉正後，再讀一次跳法。下次對話做，接著做上面待做第 1 點的檢查。
- 使用者確認（2026-12-03）：「所以要判斷可能是正常方向、或是不同方向上下左右」→ 自動轉正要能判斷 0°／90°／180°／270° 四個方向。
  - 規劃：第一次辨識時讓 AI 回報每頁的文字方向（page_rotations：[{page, rotate: 0/90/180/270}]）。
  - 有非 0° 的頁，程式用 PIL 把頁面圖轉正，覆蓋 pages/ 底下的圖（截圖範圍也要跟著用轉正後的圖）。
  - 再只拿轉正後的頁重讀一次，把尺寸跳法合併回原結果。
  - 不用 Tesseract（打包要多裝、別台電腦也要有）。
- 2026-12-03 已實作頁面自動轉正：
  - ai.py schema 加 page_rotations；prompts 加第 8 條（順時針度數）。
  - service：rotate_pages、reread_hint、merge_size_values；run_extract 有轉正的頁就重讀一次並合併。
  - calc：pdf_row_problem（基準碼要等於原樣、尺碼越大不可變小），不通過就整列改用跳碼表並提醒。
  - 測試 54 個 OK。正在背景跑 71-75104 真實實測（scratchpad/try_pdf3.out）。
- 2026-12-03 真實實測 71-75104 通過：
  - 實際用的是順位 2 gemini-3.5-flash-lite，因為順位 1 的 3.8-flash 今日額度被測試用完，16:00 恢復。
  - 尺寸表 90/100/110 全部正確，肩帶全長寫「建議」；輸出 output\71-75104_1203-153303.xlsx，沒有警告。
  - 這次 AI 沒有回報第 2 頁是橫的，所以「轉正重讀」路徑還沒在真實檔案上觸發過，只有單元測試驗過。
- 已重新打包 dist。
- 待做：
  - 「尺寸」分頁多了「PDF 尺寸跳法」欄，手冊圖 03 要重截；manual.html 與使用說明.txt 要補說明。
  - 找一份橫向或倒置的 PDF，實測轉正路徑。

## 2026-12-03 反饋、AI 跨服務商排序、評語圖文說明（已完成）
- 反饋：上方「反饋」鈕 → 類型＋內容＋Ctrl+V 貼截圖＋可附目前工作資訊 → 存成 反饋\<時間>.md（截圖同名 _1.png）；不寫 API Key。
  - 程式：service.save_feedback、store.FEEDBACK、/api/feedback、/api/open-feedback；測試 tests/test_feedback.py。
- AI 跨服務商排序：設定 ai_chain＝["gemini:1","anthropic:1",…]（設定頁「AI 使用順序」8 格）；空＝舊行為（目前服務商順位 1～4）。
  - ai.chain 決定順序；_call 依序換。沒金鑰／金鑰錯誤會跳過整家，額度用完當天跳過。
  - _quota 與 info["exhausted"] 改成 {服務商: {模型: 時間}}。
  - 「測試目前選的 AI」只測勾選的服務商。上方 AI 標籤會顯示自訂順序。
  - 測試在 test_core（跨服務商、金鑰錯換家、空順序＝舊行為）。
- 評語圖文說明：設定頁「評語圖文說明」開關（comment_blocks，預設關）。
  - 開啟後評語分頁多「圖文說明」，每項可只放文字、只放圖或圖＋文（文字放圖下方或右側），可選工作表＋儲存格；空白＝接在最後一列下方依序排。
  - 會延伸列印範圍；蓋到原有內容會提醒。
  - 程式：excel_fill.fill_blocks、_extend_print_area 加 last_row、service.add_block_image、/api/jobs/<id>/blockimg；測試 tests/test_blocks.py。
  - 實測 output\71-75104_1203-154548.xlsx：圖在產樣 A85（259×367px），文字在 D85～86（圖右），第 2 項在 A105，列印範圍延伸到第 105 列。
- 全部 64 測試 OK（6 skip）；已重新打包 dist。
- 驗證後已把使用者的 comment_blocks 改回關閉（原本就是關）。
- 測試留下的資料：反饋\20261203-154535.md（測試用，可刪）；data\jobs\20261203-153252-8528 加了 2 項示範圖文說明。
- 待做：
  - 手冊（manual.html、使用說明.txt）補反饋、AI 使用順序、圖文說明、PDF 尺寸跳法；重截手冊圖。
  - 設定頁「預設鎖住、各區塊開啟編輯、確認才存、未存提醒」（使用者原話見上一節）尚未做。

## 交接（2026-12-03 收尾，下一個對話從這裡開始）

### 目前狀態
- dist\NET製單助手 已是最新版（含以下全部功能），64 個測試 OK，6 個 skip（範例/ 的 PDF 與完成品不在）。
- 本日完成：
  - 啟動錯誤會寫 data\啟動錯誤.txt 並停住視窗；
  - PDF 尺寸跳法優先（附基準碼＝原樣、遞增兩道檢查，以及橫向頁自動轉正）；
  - 反饋存 .md；
  - AI 跨服務商使用順序（ai_chain）；
  - 評語圖文說明（comment_blocks 開關）。
- 使用者的設定維持原狀：Gemini、ai_chain 空、comment_blocks 關。

### 待做（依優先）
1. 〔已完成 2026-12-03，見下一節〕**設定頁鎖定編輯**。使用者原話：「設定的部分幫我每個區塊都預設禁填，要各區塊單獨開啟編輯，避免不小心點到沒注意到導致跑版，即使點到編輯，編輯完畢後還需要確認編輯內容才能儲存，沒有儲存需要提醒，避免改了很多都沒存到」
   - 範圍在 app/web/app.js 的 openSettings：每個 fieldset 預設 disabled，加「編輯」鈕；儲存前列出改了哪些欄位請使用者確認；有未存的變更時，關閉視窗、按取消或按 Esc（dialog cancel 事件）要提醒。
2. 〔已完成 2026-12-03，見下一節〕**手冊與使用說明**：manual.html、使用說明.txt、小助手 FAQ（app.js）補上反饋、AI 使用順序、評語圖文說明、PDF 尺寸跳法（尺寸分頁「PDF 尺寸跳法」欄），再重截手冊圖：
   - 02-settings 與 03 尺寸分頁要重截；
   - 截圖時不要露出 API Key 遮罩末 4 碼，用沒填金鑰的測試設定截。
3. **實測**：
   - 找一份橫向或倒置的 PDF，驗證轉正重讀路徑（目前只有單元測試驗過）；
   - NVIDIA 真金鑰；
   - 跨服務商順序用真的兩家金鑰實測。
4. 打包前跑 `py -3 -m unittest discover -s tests`，再用 resgate 跑 `py -3 build.py`。

### 等使用者回覆
- BABY 上衣跳碼值。PDF 有尺寸跳法時已可照 PDF，沒有跳法的款才需要。
- 件數尾差分配規則（童裝 #705、#802、BABY 和完成品差 5）。
- 是否補回 範例/ 的 PDF 與完成品（比對測試才會跑）。
- 閃退問題：使用者還沒回報是點哪個檔、在哪台電腦；新版會產生 data\啟動錯誤.txt。

### 已知限制
- 童裝兩件式同名部位，產樣誤差會互相覆蓋。
- PDF 尺寸跳法若 AI 錯欄，但基準碼剛好等於原樣，又仍然遞增，就擋不住。輸出時會在 notes 列出哪些部位照 PDF，使用者可在尺寸分頁核對。
- 程式碼可被拆出（PyInstaller），API Key 明文存 data\settings.json。已告知使用者，未加密。

### 注意事項（給接手的人）
- Bash heredoc 裡用 Python 寫入含 "\n" 的字串，會變成真的換行，造成語法錯誤。改含 \n 的程式一律用 Edit 工具，或把腳本用 Write 寫到 scratchpad 再執行。
- 含 JS 樣板字串（反引號、$）的 heredoc 會被安全檢查擋下；同樣改用 Write 寫腳本。
- Gemini 3.8 Flash 免費額度一天會被測試用完（台灣約下午 4 點恢復）。真實 AI 測試會花使用者額度，非必要不要跑。
- 測試殘留：
  - 反饋\20261203-154535.md（測試用，可刪）；
  - data\jobs\20261203-153252-8528 有 2 項示範圖文說明；
  - output\71-75104_1203-*.xlsx 是今天的測試輸出。刪除前先問使用者。
- 專案健康檢查 hook 提醒：盤點索引之後已改過 40 多個檔，下次開工先跑 `py -3 ~/.claude/claude-dev-system/tools/project-scan.py . --check`，並更新 docs/PROJECT-INVENTORY.md。

## 2026-12-03 設定頁鎖定編輯、手冊補齊（已完成）
- 設定頁（app.js openSettings、style.css）：
  - 6 個區塊（ai／out／extract_prompt／comment_prompt／size_types／template_map）預設 disabled，按「開啟編輯」才能改，可再按「鎖定」鎖回（改過的值保留）。
  - 有改的區塊標「已修改」，底部顯示「有 N 項變更還沒儲存」。
  - 儲存先列「區塊／項目／原本／改成」確認表（settingsFlat 攤平比對；製單代碼、跳碼逐行比對）。
  - 取消、Esc（dialog cancel）、關視窗（beforeunload）有未存變更都會提醒。
  - 會立即存檔的鈕：恢復預設、清除額度標記先提醒未存變更會不見；測試金鑰、取模型清單有變更先確認。
  - 注意：disabled 欄位不進 FormData，collect() 先暫時解鎖再讀值（否則鎖住的區塊會被存成空白）。
- 驗證：沙盒（scratchpad 複製 app/，空金鑰）＋ headless Edge CDP 腳本 19 項全過，含「存檔後鎖住區塊的設定逐鍵不變」。
- 修 service.py 兩處無效跳脫字元（\j、\<），字串輸出不變；全 app/ 掃描 0 處。
- 手冊：manual.html 補設定鎖定、AI 使用順序、評語圖文說明、PDF 尺寸跳法、新錯誤訊息、第 11 節反饋。使用說明.txt 與小助手 FAQ（5 題）同步。
- 重截 02-settings、06-size，新增 09-blocks、10-settings-confirm（沙盒、無金鑰、不露本機路徑）。
- 64 測試 OK（6 skip）；已重新打包 dist，試跑 exe 確認新 app.js 與手冊圖都在，dist 未留下 settings.json。
- 截圖注意：headless Edge 的 --user-data-dir 要給完整路徑，相對路徑會跳出「無法建立資料目錄」視窗；9333 埠被別的 headless Chrome 占用，改用 9471。

### 仍待做
- 實測（會花使用者 AI 額度，要先問）：橫向／倒置 PDF 轉正重讀、NVIDIA 真金鑰、跨服務商順序用兩家真金鑰。
- 「等使用者回覆」清單不變（BABY 上衣跳碼、件數尾差、範例/ 檔案、閃退回報）。

## 2026-12-03 件數全部 0（數量 800P）修正
- 使用者回報：數量 800P、下單比 1.1/1/0.6，各色各碼件數全 0；並要求「AI 讀錯可以修改」。
- 根因：calc._num 只認純數字，「800P」→ 0。同一根因三處：breakdown／color_ratios、excel_fill 訂單量（「600PCS」以文字寫入）、excel_fill 合計檢查；前端 parseInt 比對訂單量（「1,600」→1）。
- 修正：calc.qty_value（唯一來源，認 P／PCS／件／枚／片／SET／套、千分位、全形）＋ qty_unreadable（看不懂會在件數下方提醒）；preview 回傳 order_qty，前端改用它；extract.md 要求 qty／order_qty 只填數字（已存設定的提示詞要「恢復預設」才吃到）。
- **Excel 輸出行為改變**：訂單量格「600PCS」以前寫文字，現在寫數字 600；數量帶單位時件數不再是 0。測試 TestExcelQtyUnits：帶單位與純數字的製單工作表逐格相同。
- 畫面：表格輸入框加底線／hover 框線＋提示「每一格都可以直接點進去修改」；疑問欄黃底在表格內原本被蓋掉，一併修好。手冊 4-3、FAQ 補說明，重截 05-qty.jpg。
- 使用者規則（原話）：「計算要依照5的倍數，296、297都是295，298、299都是300 所以M等於295」→ 程式結果 S325／M295／L180，與規則一致，未改規則。
- 68 測試 OK（6 skip）。打包時 dist 的 exe 正在執行而失敗；使用者關閉後已重新打包，試跑 exe 確認新版 app.js 與手冊圖都在，dist\data 只有 templates。

# 以下：2026-12-04～12-07（第三段～第三十六段），2026-12-15 從 PROGRESS.md 原文搬來

## 2026-12-04 新需求（進行中）：AI 用量顯示、免選服務商、分頁重新辨識、複檢
- 使用者原話：
  1.「每次讀取完成都要記錄下來使用哪個模型、使用多少的token配額，然後在AI那邊免費版剩多少可以使用，然後多久以後重置」
  2.「AI服務的地方應該不用再選一次服務商，因為我填寫誰的APIKEY就是用誰的，不用再勾選」
  3.「每區塊如圖，都可以有獨自重新辨識的功能按鈕，只辨識該框選區塊(通常不會用，點到那分頁時再顯示即可)」（圖＝基本資料／尺碼・顏色・件數／尺寸／產樣與評語／紀錄 分頁列，字被擠成兩行）
  4.「設定區塊增加一個複檢的勾選框…有不一樣的數據就重新讀取該區塊。如果有勾選就詢問是否新增複檢的模型跟API，可以沿用原本的，也可以另外設置，如果另外設置的失效就自動延用，如果該文件辨識第一次就剛好用完配額那就要在頁面顯示尚未檢查完畢，需要手動檢查文件」
- 查證（官方文件）：Gemini 沒有查剩餘額度的 API 或標頭，只能在 AI Studio 看；RPD 在美西午夜重置（ai.google.dev/gemini-api/docs/rate-limits）。Claude 回應有 anthropic-ratelimit-*-remaining／-reset（RFC 3339）（platform.claude.com/docs/en/api/rate-limits）。OpenAI 有 x-ratelimit-remaining-*／x-ratelimit-reset-*（時長字串如 6m0s）（developers.openai.com/api/docs/guides/rate-limits）。SDK：with_raw_response 取標頭；Gemini usage_metadata。
- 決策：
  - 免費剩餘：Gemini＝程式自己記今日次數，減使用者填的「每日免費次數」（AI Studio 查得到），美西午夜重置；Claude／OpenAI／NVIDIA＝讀回應標頭的剩餘量與重置時間。
  - 不選服務商：有填 AI 使用順序就照順序；沒填＝所有有金鑰的服務商依序（原本選的那家排第一，其他照清單順序），各自順位 1～4。
  - 分頁重新辨識：基本資料／尺碼顏色件數／尺寸三頁各一顆，送全部頁面但只要該頁欄位（schema 子集），只覆蓋該頁資料。
  - 複檢：第 2 次全讀（複檢 AI，失效就改用主要 AI）→ 逐欄比對 → 不一致的分頁再讀第 3 次 → 逐欄多數決；仍不一致的列進黃色存疑。複檢沒跑完（額度用完等）→ 頁面顯示「尚未檢查完畢，需要手動檢查文件」＋「重新複檢」鈕。比對邏輯放新模組 app/verify.py（純函式）。
  - 順手修：分頁列字被擠成兩行（不換行）。
- 2026-12-04 追加（使用者原話）：「1.幫我將AI服務的"拖入 PDF 後自動辨識"、"複檢文件"預設取消勾選 2.APIKEY可以多支，如果我有兩支APIKEY就可以填寫並且排序 3.檢察功能是否完善，然後將功能寫到手冊跟使用說明中」
  - 決策：每家可填多支金鑰並排序；使用順序＝同一模型先輪過每支金鑰，再換下一個順位（每支金鑰的免費額度分開算）。額度用完標記與用量都以「服務商＋金鑰指紋＋模型」為單位。
  - auto_extract、verify_enabled 預設 False，並依使用者要求把現有設定的 auto_extract 改成 False。

### 2026-12-04 進度（用量 89% 收尾，下次從這裡接）
- 已完成（71 測試 OK，6 skip；程式目前可正常使用，dist 還是 12/3 版，尚未打包）：
  - ai.py：
    - 各家回傳 (文字, {usage, rate})；_call 把 token（input／output／total）與標頭剩餘額度放進 info["usage"]、info["rate"]。
    - rate_from_headers 解析 anthropic-ratelimit-*（RFC 3339）與 x-ratelimit-*（6m0s 時長），reset 轉 Unix 秒。
    - 多金鑰：keys_of（字串或清單皆可）、key_fp（sha1 前 8 碼）、quota_key＝"模型#指紋"。
    - chain 回傳 (服務商, 順位, 模型, 金鑰序號)，同模型先輪每支金鑰；ai_chain 空＝keyed_providers（有金鑰的服務商，舊 provider 排第一）。
    - 額度紀錄相容舊格式 q.get(m)。
    - SECTIONS／section_schema、extract(section=)、list_models(provider=)。
  - 測試：test_nvidia 假用戶端改成 with_raw_response，並加 usage／rate 測試；test_core 加多金鑰、免選服務商測試。
  - defaults：auto_extract=False、verify_enabled=False；使用者 data/settings.json 的 auto_extract 已改成 False（使用者要求）。
- 還沒做（依序）：
  1. store：
     - public_settings 的 api_keys 改回傳遮罩清單；
     - 用量檔 data/ai_usage.json：add_usage(info)、usage_summary（每服務商／金鑰指紋／模型：今日次數、tokens、免費上限 free_limits、剩餘、重置時間 ai.quota_reset、最近 rate）。
     - load_quota 結構不變（值的鍵改成 模型#指紋）。
  2. server：
     - settings POST 收金鑰清單（每項 {keep: i} 或新字串，可排序／刪除）＋ verify_ai.key 遮罩保留；
     - /api/jobs/<id>/reextract {section}、/api/jobs/<id>/verify；
     - test-key 逐家逐支金鑰測；list-models 每家有金鑰的都抓。
  3. service：
     - call_ai 成功後 store.add_usage、job["ai_calls"] 追加；ai_note 加 tokens 與金鑰序號；
     - reextract_section；
     - 複檢 run_verify（verify_ai 另設失效→改用主設定；第 2 次全讀→verify.diff→不一致分頁第 3 次 section 讀→verify.vote 多數決→仍不一致進 doubts；跑不完→job["verify"]={status:"pending", reason}）。
     - save_feedback 改用 chain。
  4. 新 app/verify.py（純函式，比對 basic／qty／size，清單用尺碼名／色號／部位對齊）＋測試。
  5. 前端：
     - 設定頁拿掉服務商單選；每家金鑰清單（新增、上移、下移、刪除）；
     - 每家模型用量表（今日次數、tokens、每日免費次數輸入、剩餘、幾小時後重置）；
     - 複檢區塊（勾選時詢問沿用或另設服務商＋金鑰＋模型）；settingsFlat／collect 同步；
     - 上方 AI 標籤顯示剩餘；helperSteps／uploadFiles 改「任一家有金鑰」；
     - 分頁上方「只重新辨識這一頁」（basic／qty／size）；複檢未完成橫幅＋「重新複檢」鈕；
     - 紀錄分頁「AI 使用紀錄」表；#tabs button 不換行（使用者截圖字被擠成兩行）。
  6. 手冊、使用說明.txt、FAQ 補齊；重截 02-settings 等圖；全套測試、CDP 畫面測試（scratchpad 的 cdp_test.py 要改成新設定頁）、獨立驗證、打包。

### 2026-12-04 第二段進度（用量 96% 停下，下次從這裡接）
- 後端全部完成，全套測試 OK（新增 tests/test_verify.py 14 項：比對、多數決、增減項目、存疑分頁歸屬、金鑰合併與遮罩、用量與剩餘、分頁重新辨識、複檢相同、複檢多數決、額度用完顯示未完成、另設複檢 AI 失效改用主要 AI、預設不勾）。
  - defaults：BASIC_KEYS／SECTIONS／SECTION_NAMES（唯一來源）、verify_mode、verify_ai、free_limits。
  - ai：quota_day（Gemini 美西日期）。
  - verify.py：items／diff／vote／unresolved_doubts／doubt_section。
  - store：key_list、mask、merge_keys（[{keep:i}|{new:"…"}]，依順序，沒列到＝刪）、add_usage／load_usage（data/ai_usage.json，保留 14 天）、public_settings 的 api_keys 改成「遮罩清單」、verify_ai.key 遮罩。
  - service：
    - call_ai(**kw) 成功即記用量；record_ai→job["ai_calls"]；ai_note 含 token 與金鑰序號；err_line（多行錯誤併一行）；usage_summary；
    - reextract_section／_apply_section；verify_settings／run_verify（job["verify"]={status: done|pending, reason, diffs, fixed, unresolved, sections, model2}）／verify_job；
    - run_extract 結束後 verify_enabled 才複檢；save_feedback 改列 chain。
  - server：
    - state／settings 回傳 _public（含 usage）；settings POST 用 merge_keys、verify_ai 金鑰保留；
    - test-key 回 {results:[{provider,key,ok,note}]}；list-models 回 {models:{服務商:[…]}, errors}；
    - POST /api/jobs/<id>/reextract {section}、/api/jobs/<id>/verify。
- **前端尚未改（原始碼版畫面目前與後端不一致，dist 仍是 12/3 舊版可正常用，不要在前端改完前打包）**：
  - 前端還把 api_keys[k] 當字串（現在是遮罩清單）：renderHeader、uploadFiles、helperSteps、openSettings 金鑰欄、quotaNote（quota 鍵改成 模型#指紋，要改用 s.usage）。
  - 測試金鑰／取清單的回應格式已變（results、models 物件）。
  - 其餘照上一節第 5 項做：金鑰清單 UI、用量表＋每日免費次數、複檢區塊（勾選時 confirm 詢問沿用或另設）、AI 標籤剩餘、分頁「只重新辨識這一頁」、複檢未完成橫幅＋重新複檢、紀錄分頁 AI 使用紀錄表、#tabs 不換行、settingsFlat／collect 改金鑰清單與新欄位。
- 之後：手冊／使用說明／FAQ、重截圖、CDP 畫面測試、獨立驗證、打包；docs/PROJECT-INVENTORY.md 盤點更新（hook 要求）。

## 2026-12-04 第三段：製單顏色超過 3 列被切掉（已修）
- 使用者原話：「實際應用會發現有些情況會高達10-15種甚至更多色，AI有讀取到，也有檢查到，但是回填的時候只有填最多3個其他被切掉了，這樣會造成計算上的誤判。所以我希望表格可以根據抓到的數據做增減，增減欄位後要考慮到下面是否會被覆蓋或是跑版」
- excel_fill.insert_rows_keep：在最後一色列前插入整列，一併處理合併儲存格（下方位移、跨越的拉長）、列高、圖片錨點、同工作表公式參照（_shift_formula，引號與其他工作表不動）、列印範圍、分頁線；新列左側（到合計欄 J）照色列格式，右側照被推下的列（含 ASSORTED 表橫向合併）。Report.shifts＋shifted_anchor 讓下方截圖（配比顏色）跟著移。
- **Excel 輸出行為改變**：顏色 > 3 時不再丟掉，改插入列（3 色以內完全不變，TestExcel 逐格比對仍過）。測試 TestManyColors（12 色：全部寫入、總計=SUM(J20:J31)、範本 23～61 列文字全部在 +9 列、合併／列高／列印範圍／圖片位移）。已用 Excel 轉 PDF 目視確認版面。
- 其他使用者新要求（未做）：AI 讀取時的可愛進度畫面（小企鵝，可互動餵食；進度格依設定：辨識讀取 > 2 次檢查 > 有落差才 3 次檢查）；「分頁名稱被擠成兩行」使用者說不用修（是畫面縮小）。

## 2026-12-04 第四段：前端完成、小企鵝等待畫面、手冊、打包（全部完成）
- 使用者原話（等待畫面）：「AI讀取時幫我新增簡單畫面，現在是"AI辨識中(約30-90秒)"，我希望做可愛畫面…目前進度是3格(辨識讀取>2次檢查>如果有落差就三次檢查)進度條要可以根據設定檔變化。畫面中的小玩偶先用圖二小企鵝，希望可以有動作，等待時間比較久，希望是可以互動，餵食之類的。」＋提示詞（標題「正在處理您的請求」、副標「請稍候」、發光軌道與節點、各步驟招牌三種狀態、玩偶站在目前步驟下並有動作、steps[{id,name,state}]／currentStepId／onComplete、平滑過渡與流動光、手機改直式時間軸）。
- 使用者原話：「修正分頁名稱被擠成兩行。(這不用修，是我縮小畫面)」→ 沒改分頁列。
- 前端（app/web）：
  - app.js：
    - 設定頁拿掉服務商單選；每家金鑰清單（＋新增、↑↓排序、刪除，送 [{keep}|{new}]）；
    - 「今日用量與剩餘額度」表（每日免費次數輸入→free_limits、剩餘、重置倒數、Claude／OpenAI 標頭短期剩餘）；
    - 「複檢」區塊（勾選時 confirm 問另設或沿用；另設：服務商／模型／金鑰，空白＝用主設定）；
    - settingsFlat／collect 同步；測試所有金鑰（逐支結果）；取模型清單（每家數量＋錯誤）。
    - 上方 AI 標籤列出有金鑰的服務商＋金鑰數＋今日剩 N 次；helper／upload 改「任一家有金鑰」。
    - basic／qty／size 分頁右上「只重新辨識這一頁」（確認後才跑）；
    - 複檢橫幅（綠＝已複檢摘要；橘＝「尚未檢查完畢，需要手動檢查文件」＋原因＋重新複檢）；
    - 紀錄分頁「AI 使用紀錄」表；FAQ 加 7 題。
  - 新 penguin.js（Penguin.run({steps, poll, task, onError, onComplete})）：
    - 原創 SVG 淺藍企鵝（白臉、眨眼、薄荷冰淇淋甜筒帽）：上下晃、拍翅、眨眼；換步驟時搖擺走過去；點牠揮手說話；
    - 「🐟 餵小魚」：魚飛進嘴、咀嚼、愛心，8 條後肚子變圓，累計數存 localStorage；
    - 每 0.7 秒問 /api/jobs/<id>/progress，結束時再問一次（才看得到最後失敗的格）；寬度 ≤640px 改直式。
  - 辨識、重新辨識、複檢、AI 評語都用它；上傳、輸出仍用原本的 busy。
- 後端小改：
  - set_progress 記 started（畫面分辨上一輪殘留）；
  - 複檢沒做完時 check3 標 skipped（原本最後會顯示成完成）；
  - verify_settings：另設金鑰空白＝用主設定該家金鑰、模型空白＝該家順位 1；
  - err_line 不在「：」後面再加「；」。
- 驗證：
  - 全套 90 測試 OK（6 skip）；test_verify 加進度格、依設定變化、另設空白欄位。
  - 沙盒（scratchpad/run_sb.py：假 AI、假金鑰、NET_PORT=8799）：
    - e2e_api.py 全過：金鑰排序／新增／刪除、額度用完→pending、進度格、清除額度標記後重新複檢、只重讀尺寸、AI 使用紀錄。
    - cdp_ui.py 畫面走查（含窄畫面、pending、從設定頁實際儲存）無 JS 錯誤。
- 手冊：
  - manual.html 加 3-2 今日用量、3-3 複檢；更新 3-1（多支金鑰、測試所有金鑰）、4-1（預設不自動辨識、等待畫面）、4-2（重新辨識這一頁、複檢橫幅）、4-3（顏色多自動插列）、7、8、FAQ。
  - 重截 01～06、08，新增 11-verify、12-usage、13-loading、14-pending、15-loading-narrow（沙盒假金鑰，不含路徑）。
  - 使用說明.txt 同步。
- 已重新打包 dist（exe 試跑：penguin.js 有載入、預設不自動辨識／不複檢、dist\data 只有 templates）。
- 注意：
  - 「重新複檢」在額度標記沒過期前會照樣跳過（訊息會寫恢復時間）；已加值可先按設定頁「清除今日額度用完標記」。
  - scratchpad 的舊 cdp_test.py 已不適用新設定頁，改用 cdp_ui.py。
- 盤點更新（2026-12-04）：project-scan 重跑；問題 1 項（app.js 1054 行，低）、0 高、循環 0；未達重整門檻不問；新增 docs/ARCHITECTURE.md、docs/PROJECT-ISSUES.md；循環閘門 tests/test_gate.py 已在。
- 2026-12-04 追加：讀取畫面招牌顯示「哪個模型使用中」（使用者原話：「希望這邊可以寫甚麼模型使用中」）。ai._call 每次嘗試前呼叫 info['on_try']，service 用執行緒區域變數 _TL.job 找到進行中那一格寫 model（換順位／換金鑰會跟著變）；完成的格保留用過的模型。示範模式：操作小助手「看 AI 等待畫面示範」或網址 #penguin（=same／fail／quick），不連 AI。尚未重新打包（使用者中斷打包，等指示）。

## 2026-12-04 第五段：尺寸表／產樣表部位多被切掉（已修）＋平均用量（進行中）＋教學畫面（進行中）
- 使用者原話：「1.然後根據紀錄檔計算每次token使用量，每次讀取都會記錄，然後因為第8天就會開始刪除第一天資料，所以平均值是會變動的 2.要根據平均值去計算免費API的token剩多少次(大約) 3.完成後將全部的功能、畫面做教學畫面跟寫入手冊，然後檢察功能，都可以後就打包成成品」
- 使用者原話（中途）：「圖一是AI讀到的 圖二是實際寫入的，不只顏色，還有這邊」（圖一 16 個尺寸部位；圖二 尺寸表只到肩帶寬 13 列，且 S/L 幾格紅字顯示 1.5、9.5、11.5）
- **Excel 輸出行為改變**：
  - 尺寸表：部位 > 範本 13 列（第 7～19 列）時在最後一列前插入列（insert_rows_keep），下方條文、尺寸表截圖、列印範圍一起移；每一碼數值格統一成範本第一列的格式（# ?/?、一般字色）——範本 B14、B17～19、F/H17～18 是「@ 文字」格式＋紅字，公式結果才會顯示成 1.5。
  - 產樣表：每組可寫欄數改看範本框線（第 1 組 C～K 9 欄、第 2 組 C～I 7 欄＝16 個；原本當 18 個，第 17、18 個會寫到框外）；超過就照第 2 組格式往下複製一組（_clone_rows，含列高、A:B 合併、標題），照片位置 shifted_anchor 跟著移。
  - 測試 TestManySizeParts、TestManySampleParts；Excel 轉 PDF 目視確認（16 部位、25 部位）。
- 平均用量（後端完成）：store.add_call 逐次紀錄（只留 keep_days 天，0＝30 天）；service.begin_run（一次按鈕＝一次讀取，含複檢）、usage_stats（各動作平均 tokens／呼叫數、各模型平均）、estimate_runs（tokens 剩 ÷ 每次辨識平均、次數剩 ÷ 每次平均呼叫數，取小）；defaults.free_token_limits；usage_summary 每列 tokens_left／est_runs／est_short，服務商 est_runs 合計；_public 加 usage_stats。前端用量表加「每日免費 tokens」「約可再辨識」欄、平均用量表、AI 標籤「約可再辨識 N 次」。
- 教學畫面：app/web/tour.js（Tour.start，聚光框＋小企鵝說明，可進入設定 dialog）寫好，還沒接到畫面。
- 第五段完成：
  - 前端平均用量表、約可再辨識欄。
  - 新手教學：33 步，tour.js＋app.js tourSteps；入口在操作小助手「開始新手教學」、主畫面「新手教學」、網址 #tour=N。設定頁 dialog 內也能框選。
  - 讀取畫面招牌顯示模型；示範模式。
  - 手冊：3-2 平均用量、6 新手教學、4-4／5 部位多自動加列、錯誤表。
  - 截圖：重截 01～06、08、11～15，新增 16-tour、17-stats。使用說明.txt 與 FAQ 加 3 題。
  - 測試：全套 97 OK（6 skip）。沙盒 CDP 走完教學 33 步無 JS 錯誤。
  - 已重新打包；exe 試跑確認 tour.js、usage_stats、手冊圖都在，dist\data 只有 templates。

## 2026-12-04 第六段：使用順序統整、推算上限、夜間模式、自動更新、產樣 23 部位
- 使用者原話：「那幫我新增推算功能，當該模型使用到多少token或是多少次會遇到請求過多，就記錄下來然後回填，久了以後就可以大概抓平均」
- 使用者原話：「1.然後畫面要增加夜間版本可切換，不然有時太亮了 2.我希望發佈到github，然後當我有新版發布時，另一台裝置開啟後發現版號不對就自動更新成新版，不然每次都要重新包很麻煩 3.如圖跟剛剛相同問題，格數不足 圖二是實際上讀到的文件 4.另外圖三其實已經有"AI 使用順序（可跨服務商自由搭配）"，好像不需要每個服務商底下又有一次順位，沒意義了，可以直接統整進去AI 使用順序，各服務商只需要有APIKEY排序。所以順序是先看模型順序，如果KEY失效就換下一支，如果下一支KEY失效就換下一個順位模型，如果是相同服務商就使用一號順位的KEY，有時KEY只是針對某模型失效，所以可以用最初那支KEY再試一次，以此類推。」
- 3. 產樣格數不足（71-12-223 褲子 23 部位）：本機沒有這份工作；兩份範本第 2 組都是 7 欄框線，使用者圖一第 2 組寫了 9 個、共 18 個＝修正前的舊邏輯（9＋9），判斷是另一台電腦跑舊版 exe。新程式測試 TestManySampleParts.test_user_pants_23_parts（含「取消」、範本第 2 組 7 欄或 9 欄）全部寫入。另一台更新到新版即可（自動更新做好後就不用手動）。
- 4. 使用順序統整：ai_chain 改存「服務商:模型 ID」（舊「服務商:順位」自動換成模型）；設定頁拿掉各家順位 1～4，只排金鑰；使用順序改成可新增／排序／刪除的清單；儲存時由使用順序反推 models／backup_models（複檢模型空白、測試金鑰用）；_call 拿掉「金鑰錯就跨模型跳過」（dead），每個模型都從金鑰 1 重試；新增某家第一支金鑰時自動把建議模型加進使用順序；_public 加 chain_resolved。新手教學 33 → 32 步。
- 推算上限：ai._call 遇 daily／rate 記 info["limit_hits"]；service.record_limit_hit 記當時用量（每日＝今天累計、每分鐘＝最近 60 秒；用量 0 不記）→ store.add_limit_hit（ai_usage.json 的 limit_hits，每組最多 50 筆）；learned_limits 平均；usage_summary 沒填上限時用推算值（limit_src="learned"），畫面顯示「推算上限」與欄位「推算 N」。
- 夜間模式：頁首「🌙 夜間／☀ 白天」，html.dark＋localStorage("theme")，head 先套用避免閃白；PDF 原稿與照片不變色。頁首按鈕改不換行、標籤太長用…截斷（滑鼠停看全文）。
- 自動更新：app/version.py（VERSION="1.1.0"、UPDATE_REPO 尚未填）、app/updater.py（只在打包版；查 releases/latest，較新就下載 zip → 換檔批次檔等舊程式結束 → robocopy /XD data → 重開 → 刪暫存）；release.py（改版號→build→zip 排除 data 除 templates 並再檢查不含 settings.json→gh release create）。頁首顯示版號。實測換檔批次檔：新檔覆蓋、data\settings.json 保留、重新開啟、暫存刪除。
- 測試：全套 107 OK（6 skip）；新增 test_update.py（6）、TestLearnedLimits（2）、test_user_pants_23_parts、test_model_chain_restarts_from_key1、test_bad_key_tries_same_key_on_next_model；沙盒 CDP 走查（cdp_ui.py chain 模式）無 JS 錯誤。
- 手冊：3-1 加「AI 使用順序（服務商＋模型）」與換金鑰／換模型規則、3-2 加「推算上限」、6 加夜間模式與自動更新；使用說明.txt、FAQ 3 題；截圖重截 01～09、11～17，新增 18-chain、19-dark。
- GitHub（使用者 2026-12-04 選：公開 repo、只放 exe、名稱 NET-order-helper）：已建 https://github.com/OMG8787/NET-order-helper（只有 README，無原始碼），發佈 v1.1.0（zip 288 檔，不含 data\；範本含人名廠商所以不放）。UPDATE_REPO 已填。
  - 手冊截圖（含程式內建手冊）使用者選「原稿區模糊後發佈」：cdp_manual.py 注入 CSS blur（原稿、表單圖片、工作清單、標題、工廠／業務／製表者／品牌／樣品編號／主副料／備註／貨號／品名欄）；程式本身畫面不受影響（使用者問「模糊後發布會引響成品嗎」→ 不會）。
  - GitHub 會把中文附件檔名改掉（v1.1.0 附件叫 NET.-1.1.0.zip，updater 找任何 .zip 所以可用）；release.py 之後改英文檔名 NET-order-helper-版號.zip。
  - **另一台電腦目前是舊版（沒有更新功能），要手動複製這次的 dist\NET製單助手 一次（保留它自己的 data 資料夾）；之後發新版就自動更新。**
  - 以後發新版：改程式 → `py -3 release.py 1.1.1 "說明"`（會打包；重型工作用 resgate）。
- 待辦（hook）：app/web/app.js 1217 行 > 800，建議照 cds-modularize 拆成 settings.js／job.js／tour-steps.js 等，使用者同意後再拆。

## 2026-12-05 第七段：設定檔匯出／匯入
- 使用者原話：「我要做一個設定檔匯出跟匯入功能，不然每次設定好，跟新或是換電腦要要重新填寫APIKEY跟個人化設定很麻煩」
- 說明：自動更新本來就不動 data\（設定、金鑰、範本保留），匯出匯入主要給換電腦用。
- store.export_settings(include_keys)：整份設定（不含 template_path；預設輸出資料夾存相對路徑）＋範本檔 base64＋limit_hits；不含金鑰時清空 api_keys 與 verify_ai.key。
- store.import_settings(obj)：驗證 format；只收已知鍵；檔案無金鑰→保留本機金鑰；輸出資料夾在本機不存在→保留；範本只取檔名存 data\templates（同名不同內容另存「（匯入）」）；limit_hits 去重合併。
- server：POST /api/settings/export（含明文金鑰，只開 POST 走 Origin 檢查）、POST /api/settings/import。
- 前端：設定頁下方「匯出設定…」（選含／不含 API Key，Blob 下載到「下載」資料夾，有未存變更先擋）、「匯入設定…」（摘要確認後覆蓋，重畫設定頁）。新手教學 33 步（第 30 步匯出／匯入）、FAQ 一題、手冊 6「換電腦：匯出／匯入設定」＋20-transfer.jpg、02-settings 重拍、使用說明.txt。
- 測試：TestSettingsTransfer 3 項（換新電腦往返、不含金鑰保留本機、範本路徑跳脫與同名、非設定檔拒絕）；全套 OK（6 skip）；沙盒 CDP transfer 模式走查無錯。
- 版號 1.1.1：使用者 2026-12-05 說「請發布最新版」→ 已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.1（附件 NET-order-helper-1.1.1.zip，290 檔，不含 data）；updater 查得到 1.1.1。使用者已手動刪除 distsmoke.log 與 1.1.0 zip。

## 2026-12-05 第八段：「儲存沒反應」
- 使用者回報（截圖：設定頁確認儲存 AI 使用順序 Claude×3＋gemini-4-hydrogen → Gemini 3.8 Flash／3.5／3.1 Flash-Lite）：「儲存沒反應」。
- 查證：這台打包版 dist\NET製單助手\data\settings.json 在 00:15 已存進去（3 個 Gemini、複檢開、1 支金鑰）→ 存檔有成功。沙盒用使用者原本的使用順序、全新安裝、開著工作、模擬失敗都無法重現「沒反應」。
- 確定的根因：設定頁是 <dialog>（最上層），toast 與「處理中」遮罩在 body 裡被蓋住 → 設定頁開著時任何錯誤或進度都看不到；按確認儲存後也沒有「儲存中」狀態。
- 修正：topHost() 把 #toast／#busy 移進開著的 dialog；儲存按鈕顯示「儲存中…」並停用；失敗時原因同時寫在按鈕旁紅字與提示；全域 error／unhandledrejection 也跳提示。沙盒模擬寫入失敗可看到兩處訊息。
- build.py：打包前把 dist\NET製單助手\data 搬到 build\_dist_data_keep，打包完放回（以前 PyInstaller 會整個刪掉，使用打包版的設定與金鑰會不見）。這次 1.1.2 打包已手動備份還原，settings.json 逐位元組相同。
- 版號 1.1.2 已打包、試跑正常；**尚未發佈**。

## 2026-12-06 第九段：存疑收合、拖曳範圍、產樣部位、加強提醒區＋圖片編輯、右下角額度
- 使用者 5 項需求（原話摘要）：1. 存疑清單「除非使用者點選看質疑點，不然不用主動顯示」；2. 「PDF辨識只要拖進圖二區塊才算…應該要辨識結果區塊都算」（照片）；3. 尺寸表有讀到、Excel 有輸出，但「產樣與評語」沒顯示（前中-剪接1＝4、剪接1-剪接2＝2，11/23 更新值）；4. 「加強提醒區，一圖+一文…拉圖進入後可以選擇編輯，然後打字、框選(圓、方)、畫箭頭等選顏色」；5. 「AI刷新是根據太平洋時間，所以應該是1500-1600刷新，可以右下角做小顯示提醒多久後刷新，現在還剩幾次」。
- 1：renderDoubts 改一行摘要「✔ 已複檢…／⚠ AI 存疑 N 項（欄位標黃色）［查看存疑點］」，S.doubtsOpen 記住展開；橘色 pending 框照舊顯示。
- 2：拿掉 body 的上傳；PDF／ZIP／範本只認 #drop；#form 整塊拖圖片＝addPhotos（產樣照片），非圖片與拖到其他地方跳 DROP_HINT。setupDrop 的 dragleave 改成離開整塊才取消外框。
- 3：根因＝畫面用 spec（規定尺寸）過濾，只有更新值的部位被濾掉；Excel 用 calc.has_value。改由 service.preview 回傳 sample_parts（calc.has_value），畫面照它列，規則單一來源。
- 4：新檔 app/web/imgedit.js（箭頭／方框／圓框／文字、6 色、3 粗細、復原、全部清除；標記存原圖座標，再編輯從原圖重畫）。review.reminders=[{src,image,marks,text,cell,width}]，一律開啟；excel_fill.fill_blocks 先放提醒（產樣工作表、文字紅色粗體 FFFF0000、預設在圖右側），再放圖文說明（_place_item 共用）。
- 5：#quotaChip（使用順序第一家有金鑰者：約可再辨識 N 次｜16:00 重置（還有…）），每分鐘更新、每 5 分鐘重抓 /api/state，點它開設定；toast 上移到 52px。實測 ai.quota_reset：12/6 → 16:00、7/1 → 15:00。
- Excel 行為變更：產樣工作表多「加強提醒」（有填才放）；畫面產樣量測表多列出只有更新值的部位（Excel 本來就有寫）。
- 測試：test_blocks 加 3 項（提醒紅字右側、提醒在圖文說明之前、sample_parts 含只有更新值的部位）；全套 113 項 OK（skipped=6）。沙盒 CDP（cdp_ui.py remind／doubts）走過拖曳、編輯器、再編輯、夜間模式，無頁面錯誤。
- 手冊：4-1、4-2、3-2、4-6（新增第 7 步加強提醒＋21-remind、22-imgedit 圖）、Excel 表、FAQ；01／04／07／09 重截（模糊版）。tour 1、3、4、8、14 文字更新；FAQ 加 3 條；使用說明.txt 更新。
- 版號 1.1.3。**打包失敗**：使用者正開著 dist 版 exe（PID 5876），PyInstaller 刪檔被拒，dist\NET製單助手\_internal\app\web 已被刪掉（data 有保留）。待使用者關掉程式後重跑 `resgate.py run -- py -3 build.py`、試跑。v1.1.2、v1.1.3 都**尚未發佈**，發佈前要問使用者。
- 盤點：已重跑 project-scan（問題 1 項、循環 0）。app/web/app.js 1401 行 > 800 → 待辦：照 cds-modularize 拆檔，建議拆成 settings.js（設定頁、使用順序、匯出入）、comment.js（產樣與評語、提醒、圖文說明）、help.js（小助手、FAQ、導覽）、app.js 留載入／工作畫面／上傳；每拆一塊跑 CDP 走查比對。**使用者同意後才開拆。**

## 2026-12-06 第十段：前端拆檔（使用者同意）
- 使用者原話：「專案檔案都可以拆成最穩定、最省token、最不會有問題的方法」。
- 做法：app/web/app.js（1401 行）照原本的分區原樣切成 7 個一般 <script>：core 119／job 330／comment 158／actions 123／settings 477／help 155／app 52 行；每檔只加開頭兩行（use strict＋說明）。各檔去掉開頭兩行接回去＝原檔逐位元組相同（scratchpad split_app.py；原檔備份 app.js.before-split）。
- 為什麼不改 ES module：module 要改每個函式的匯出／匯入，HTML 裡 onclick 與 tour／penguin 互相呼叫都要改，風險高；一般 script 共用全域範圍，行為零改變。
- Python 檔沒拆：全部 < 800 行（最大 service.py 699），測試用 mock.patch.object(service, …) 綁模組，搬函式會讓測試失效而不自知；改由閘門把關，超過 800 再照功能拆。
- 新增 tests/test_filesize.py：app\ 底下 .py／.js > 800 行即失敗；index.html 載入順序；頂層名稱不可跨檔重複。專案 CLAUDE.md 加「前端檔案地圖」。
- 驗證：全套 116 項 OK（skipped=6）；沙盒 CDP remind／doubts／chain／transfer／tour（33 步）／demo／預設（AI 辨識、重新辨識）全部無頁面錯誤。project-scan：問題 0 項、循環 0。
- 待辦不變：使用者關掉 dist 版 exe（PID 5876）後重新打包 1.1.3、試跑；發佈前先問。

## 2026-12-06 第十一段：v1.1.3 打包並發佈
- 使用者：「已關閉程式，請打包並發佈最新版」。
- 打包成功（dist data 保留）；打包版試跑 NET_PORT=8797：版號 1.1.3、8 個前端 js 都 200、示範畫面無頁面錯誤。
- 發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.3（NET-order-helper-1.1.3.zip，301 檔，不含 data／settings.json）；releases/latest＝v1.1.3。v1.1.2 沒有單獨發佈，內容已含在 1.1.3。

## 2026-12-06 第十二段：做好的提醒圖「存到圖片資料夾」
- 使用者原話：「儲存圖片，可以再設定區塊增加路徑資料夾位置，然後每次做好的圖片可以點選存入位置，這樣做好的圖片就可以直接儲存了」。
- 設定 image_dir（defaults；store.PATH_KEYS 加入，程式資料夾內存相對路徑；匯入時資料夾不存在就保留原設定）；store.image_dir(s)：空白＝輸出資料夾\圖片。
- service.save_image(job_id, name, label)：只取檔名、只讀工作資料夾 blocks\ 的圖，複製成「貨號_提醒N.副檔名」，同名不覆蓋加時間，寫進工作紀錄。路由 POST /api/jobs/<id>/saveimg、POST /api/open-images。
- 畫面：加強提醒每張圖下方「💾 存到圖片資料夾」（存的是 image＝標註後的圖），提示裡可按「開啟資料夾」；設定頁「輸出」加「圖片存檔資料夾」欄＋開啟按鈕，儲存確認表會列出。
- Excel 輸出、件數計算沒變。
- 測試：新增 tests/test_saveimg.py 3 項；全套 119 項 OK（skipped=6）。沙盒 CDP（cdp_ui.py saveimg／saveimg2）：預設資料夾存兩次（第二次加時間不覆蓋）、設定頁改資料夾→確認表→儲存→再存到新資料夾，無頁面錯誤。
- 手冊 4-6 第 7 步、設定表、FAQ 新增說明；07-comment、21-remind 重截；使用說明.txt 補兩行。
- 版號仍 1.1.3，**尚未打包發佈**；要發佈先問使用者（建議 1.1.4）。

## 2026-12-06 第十三段：設定頁「儲存路徑」區塊（取代第十二段的單一圖片資料夾欄）
- 使用者原話：「從設定檔中需要增加儲存路徑設定區塊，1.檔案資料夾路徑[]、檔案路徑(名稱是單號檔名) 2.圖片資料夾路徑(可勾選與檔案路徑相同，這樣就是相同檔案、圖片會在相同資料夾中)，也可勾選自動路徑+檔案名 3.勾選預設儲存圖片[加強說明區塊、一般圖片(不含加強說明)、全部儲存]」。
- 我的解讀：「自動路徑+檔案名」＝檔案資料夾\單號\；「預設儲存圖片」＝「💾 儲存本單圖片」與輸出 Excel 時自動存的種類；「一般圖片」＝產樣照片＋圖文說明的圖。
- 新設定：image_mode（same 預設／auto／custom＋image_dir，空白＝檔案資料夾\圖片）、image_kinds（remind 預設／general／all）、image_on_export（預設 True）。output_dir 從「輸出」區塊移到新的「儲存路徑」區塊（鍵名不變）。
- 新模組 app/imgsave.py（image_dir／job_images／copy_images）；store.image_dir 移除（第十二段加的，沒發佈過）。service.save_image（單張）、save_images（整單）、image_folder；export 在 image_on_export 時存圖，失敗只加 ⚠ 不影響 Excel。路由 saveimgs、open-images 帶 job_id。
- 存檔規則改：同名且內容相同＝不重複存；內容不同＝加時間另存（第十二段是一律加時間）。
- 畫面：設定「儲存路徑」區塊（指定資料夾欄只在選「指定資料夾」時顯示；標題旁「開啟檔案資料夾」）；產樣與評語加「💾 儲存本單圖片」；導覽第 28 步改「儲存路徑與輸出」。
- 行為變更（要列給使用者）：輸出 Excel 預設會順便把加強提醒圖存到 Excel 同資料夾；Excel 內容與件數計算沒變。
- 換行：前幾輪修改腳本讓 settings.js／comment.js／manual.html／使用說明.txt 混了 LF、service.py 被 sed 轉成全 LF，已統一回 CRLF（只改換行）。
- 測試：test_saveimg.py 6 項（模式、種類、自動資料夾、同圖不重複、輸出自動存／關閉不存、只讀工作內圖）；全套 122 項 OK（skipped=6）。沙盒 CDP savepath（設定→確認表→存本單 4 張→輸出再存不重複）、tour 33 步，皆無頁面錯誤。
- 手冊：新增 23-savepath 圖（路徑換示範值）、4-6、4-7、7.設定表、FAQ；使用說明.txt；ARCHITECTURE、CLAUDE.md 分層加 imgsave。
- 版號仍 1.1.3，尚未打包發佈；發佈前先問（建議 1.1.4）。

## 2026-12-06 第十四段：每個單號一個資料夾＋發佈 v1.1.4
- 使用者問「與檔案資料夾相同」是不是每單一個資料夾 → 不是（原本全部同一層）。使用者：「按照建議增加功能」→ 中途改成「保留功能並且增加"每個單號一個資料夾、Excel 和圖片都放在裡面"」。所以「自動」（只有圖片分單號）保留，另加 file_subfolder。
- 設定 file_subfolder（預設 False）：Excel 存 output\單號\單號.xlsx；彙總.csv 一律在 output 最外層；圖片「與檔案資料夾相同」＝跟著這一單的 Excel。規則在 imgsave.file_dir／image_dir；service.export 用 file_dir。open-file 的安全檢查（必須在 output 底下）照樣成立。
- 測試：test_saveimg 6 項（含 export 到單號資料夾、彙總在外層、auto 只影響圖片）；全套 122 項 OK（skipped=6）。沙盒 CDP savepath：勾選→確認表→存本單 4 張＋輸出 Excel 都在 output\71-75104\，無頁面錯誤。
- 手冊 4-7、7.設定表（新增「每個單號一個資料夾」「常用組合」列）、FAQ、23-savepath 重截；使用說明.txt 第 4 步補儲存路徑說明；導覽 28 步。
- 使用者：「功能驗證檢查完畢以後把新功能寫進使用操作說明，都完成後發布新版本」→ 版號 1.1.4，打包（dist data 保留）、打包版試跑 8797（版號 1.1.4、新設定預設值、8 個 js 200、demo 無頁面錯誤），release.py --no-build 發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.4（303 檔，不含 data／settings.json）；latest＝v1.1.4。

## 2026-12-06 第十五段：本場收尾
- 使用者決定：遠端刪除相關功能都不做，之後不要再提起或提醒。
- 目前狀態：最新發佈 v1.1.4（https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.4），程式碼＝已發佈內容，沒有未完成的改動。
- 下一步（使用者提出才做）：付費版／授權碼要開新對話先規劃（授權驗證方式、存放、離線使用、更新來源改私人 repo 時 updater 要帶認證）。
- 給下一場的提醒：
  - 修改腳本一律用 Write 寫 .py 再執行（Bash heredoc 含 JS 會被安全檢查擋）；patch 時要偵測 CRLF（專案檔案都是 CRLF；不要用 sed -i 改檔，會把 CRLF 轉成 LF）。
  - 沙盒 run_sb.py 啟動時才複製 app\，改程式後要重開沙盒；沙盒 data 會保留上次設定，走查腳本用「設成勾選」不要用「點一下」。
  - 截手冊圖用 cdp_manual.py（scratchpad），路徑類欄位要換示範值，不可露出使用者名稱。
  - 發佈流程：改 app/version.py → 全套測試 → resgate 跑 build.py → 打包版 NET_PORT=8797 --no-window 試跑 → release.py X.Y.Z "說明" --no-build；發佈前要使用者同意。

## 2026-12-07 第十六段：Gemini 辨識卡住不動
- 使用者截圖：「辨識讀取 gemini-3.8-flash 金鑰1 使用中」已等 562 秒，「已經等十幾分鐘了」。
- 根因：ai._gemini 建 genai.Client 沒設逾時；google-genai 3.6.1 預設 timeout=None＝無限等，連線卡住就永遠停在使用中、不會換金鑰／模型。Claude／OpenAI／NVIDIA 本來就是 600 秒。
- 修正：ai.AI_TIMEOUT=600（四家共用同一常數）；Gemini 用 HttpOptions(timeout=毫秒)。逾時丟 ReadTimeout，_is_busy 判為忙碌 → 重試後換下一支金鑰／模型。list_models 沒動。
- 測試：新增 tests/test_timeout.py（不回應的本機伺服器，1 秒逾時並判為忙碌）；全套 122 項 OK（skipped=6，加新測試前跑）。
- Excel 輸出、件數計算沒變。版號仍 1.1.4，尚未打包發佈；要發佈先問使用者（建議 1.1.5）。

## 2026-12-07 第十七段：等待畫面「停止」按鈕（含階段性）＋今天變慢的原因
- 使用者原話：「還是一樣，我需要有停止按鈕，不然一直跑不會停」「我希望可以有階段性取消紐，例如第一次辨識完畢我就不要繼續了」。
- 後端：service.ACTIVE＝{工作 ID: (編號, 種類)}，begin_run 登記；cancel_run 作廢；call_ai 帶 stopped 給 ai._call（每次嘗試前檢查，不再重試／換金鑰／換模型），呼叫回來後若已停止丟 ai.Cancelled（用量照記、結果丟掉、不存檔，免得蓋掉使用者之後改的）。ai.Cancelled 不是 AIError（複檢的 except 不會吞）。路由 POST /api/jobs/<id>/cancel；Cancelled 回 409。
- 階段性：辨識那一輪「辨識讀取」已完成（第 1 次已存檔）才停＝保留第 1 次結果，cancel_run 寫 verify pending（reason「使用者在複檢途中按了停止」），畫面沿用「尚未檢查完畢」提醒＋重新複檢。之前停＝整次作廢。
- 前端：Penguin.run 加 onStop／stopLabel；按鈕「■ 停止」→ 第 1 次讀完後「⏭ 停在這裡（用第 1 次結果）」；夜間樣式。
- 限制：正在等的那一個 HTTP 呼叫無法中途切斷，背景會等到回應或逾時（600 秒），但畫面立刻可用。
- 測試：tests/test_stop.py 8 項（含真的跑 run_extract 中途停：第 2 次停保留第 1 次、第 1 次停作廢、停止後使用者改的不被蓋）；全套 131 項 OK（skipped=6）。沙盒 CDP（scratchpad cdp_ui.py stop，FAKE_DELAY=8）：讀取中停、複檢中停、夜間，無頁面錯誤，舊一輪 25 秒後也沒回頭存檔。
- 手冊 4-1 第 4 步、13-loading 重截、FAQ 第一題；help.js FAQ＋導覽第 7 步；使用說明.txt。
- 變慢原因（使用者問「怎麼今天跑這麼久…跟模型有關係嗎」）：同模型 gemini-3.8-flash、輸出量相近，第 1 次辨識 12/5 65 秒、12/6 45 秒、12/7 204 秒，第 2 次檢查 10:59 起超過 10 分鐘沒回。論壇自 11 月下旬有人回報 gemini-3.8-flash 帶 responseSchema 時首位元組 2 秒→13～59 秒（https://discuss.ai.google.dev/t/gemini-3-8-flash-time-to-first-byte-jumped-from-2-s-to-13-59-s-when-responseschema-is-set-since-nov-23-24/207535）。使用者當時開的是 10:54 啟動的開發版（早於逾時與停止的修改），要重開才生效。
- Excel 輸出、件數計算沒變。版號仍 1.1.4，尚未打包發佈；要發佈先問使用者（建議 1.1.5）。

## 2026-12-07 第十八段：發佈 v1.1.5
- 使用者：「發布新版」。版號 1.1.5 → 全套 131 項 OK（skipped=6）→ 打包（dist data 保留）→ 打包版試跑 8797（版號 1.1.5、10 個 js 200、prStop 與手冊新內容在、cancel 路由正常、等待畫面示範無頁面錯誤）→ release.py --no-build。
- 發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.5（內容：停止按鈕含階段性、Gemini 10 分鐘逾時；手冊、FAQ、使用說明同步）。
- 給使用者的建議（未改設定）：3.8-flash 變慢期間，AI 使用順序把 gemini-3.5-flash-lite 移第一、保持複檢開啟。

## 2026-12-07 第十九段：打包版輸出帶出舊成品的圖（範本被悄悄換掉）
- 使用者原話：「空白樣板好像有誤，這是舊的資料沒有被覆蓋，應該要使用空白檔案」；清空後畫面顯示「範本：尚未設定」。
- 查證：D:\NET\dist\NET製單助手\output\71-18-250\71-18-250.xlsx（11:56:32 輸出）製單頁多出的 7 張圖 (11,4)(1,9)(0,24)(0,35)(9,36)(9,45)(14,36) 與 data\templates\71-15-204 製單 產樣 尺寸表.xlsx（71-15-204 洋裝成品）完全相同；空白資料.xlsx 製單頁只有 4 張（AC 欄以右、39 列以下）。
- 根因：dist 設定的 template_path 一直是失效的 data/templates/71-15-204…；build.py 每次打包把開發用範本（成品）複製進 dist\data\templates，舊路徑因此生效，悄悄換掉範本。發佈 zip 不含 data，客戶不受影響。
- 修正：build.py 在 dist 已有 data 時不附範本；store.load_settings 先判斷路徑失效再套「資料夾只有一份範本就用它」（並排除 Excel 的 ~$ 暫存檔）。兩份以上仍顯示尚未設定（不猜）。
- 測試：tests/test_template.py 4 項；全套 135 項 OK（skipped=6）。模擬打包版（換 store.ROOT／DATA）讀現有設定 → 選到 空白資料.xlsx，設定檔不變。
- 行為變更：範本路徑失效時會自動改用資料夾裡唯一的範本（原本是尚未設定）。Excel 格位、件數計算沒變。
- 使用者要做：71-18-250 要重新輸出（舊檔帶洋裝圖）。未打包發佈；要發佈先問（建議 1.1.6）。

## 2026-12-07 第二十段：發佈 1.1.6 進行中（打包被 Excel 鎖定檔擋住）
- 使用者：「幫我發布上去」「另一台訂需要更新」。已代設打包版範本＝data\templates\空白資料.xlsx（使用者問「可以自己匯入空白嗎」；原設定備份在 scratchpad dist_settings_backup.json）。
- 版號已改 1.1.6、全套測試 OK。第一次 build 失敗：空白資料.xlsx 開在 Excel，shutil.move 刪 dist\data 到一半撞到 ~$ 鎖定檔 → dist\data\jobs 被刪；已從 build\_dist_data_keep 補回，17 檔逐檔 md5 相同。
- build.py 補防護：dist\data 有 ~$ 鎖定檔就先停並說明；move 失敗自動從備份補回。實測會擋下且資料不動。
- 下一步：使用者關閉 Excel 裡的 空白資料.xlsx → resgate 跑 build.py → 試跑 8797 → release.py 1.1.6 --no-build。

## 2026-12-07 第二十一段：發佈 v1.1.6
- 使用者關閉 Excel 後打包成功（dist 已有 data → 未附開發用範本；data 16 檔＝原 17 檔少 ~$ 鎖定檔）。試跑 8797：版號 1.1.6、範本＝空白資料.xlsx、10 個 js 200。暫存區複製 data 實際輸出 71-18-250：製單頁 7 張圖＝3 張截圖＋空白範本原有 4 張，無 71-15-204 舊圖。
- 發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.6（303 檔，不含 data／settings.json）。另一台下次開啟自動更新。
- 使用者要做：自己的 71-18-250 重新輸出（D:\NET\dist\NET製單助手\output\71-18-250 那份帶舊圖）。

## 2026-12-07 第二十二段：畫面一直跳「程式錯誤：Failed to fetch」
- 使用者截圖（v1.1.6，10 則 Failed to fetch）：「無法點之前那版，無法刪除」。
- 查證：Edge app 視窗 12:14:12 開在 8731，但 8731 沒有程式在跑；無 啟動錯誤.txt、無更新暫存、系統事件無當機紀錄 → 背後程式已結束（原因查不到，最常見是黑色視窗被關；我只結束了自己開在 8797 的試跑）。
- 改：core.js api() 連不到時丟 gone 錯誤＋serverGone() 只顯示一則「程式已經關閉…請重新開啟」；toast 擋重複；app.js unhandledrejection 略過 gone。FAQ（help.js、manual.html）加一題。
- 驗證：沙盒 cdp_ui.py gone（fetch 全部失敗、連按 6 個動作）→ 畫面只 1 則；node --check、test_filesize OK。
- 未打包發佈（使用者重開程式即可恢復使用；要發佈先問，建議 1.1.7）。

## 2026-12-07 第二十三段：常用工廠／業務清單、FM、部位名對齊、更新改為詢問（未發佈）
- 使用者原話：「工廠/廠商這邊都是相同的，幫我設置list，依照使用者的常用工廠讀取[杰鑫、...]因為是手寫，有些字很醜會讀錯，所以用獨到的值跟這邊list比對，圖二"TO"=工廠/廠商，"廠商"=工廠/廠商，"FM"也可以在設定頁面設定，是使用讀取到的名稱+/+該使用者名稱」。
  - 設定 factory_list、sales_list（新）、sender（原本就有但沒用，當使用者名稱）。calc.match_name／apply_name_lists／names_hint／fm_text；service.normalize 套用（手動改的不經過 normalize，不會被改）、type_hint 帶清單給 AI。範本對照 製單 cells 加 fm=E2；sender 空白＝不填 FM（保留範本字）。比對：包含（取最後出現）→ 相似度≥0.5 且唯一最高 → 否則保留原字；改過或對不上列存疑（不重複）。
  - 設定頁新區塊「工廠與業務」（settings.js SEC_NAMES names）。
  - 測試 tests/test_names.py 7 項（含與使用者成品 71-37-353 逐格比對 B2/E2/H4：AI 讀「鈺宣」→ 清單「劉鈺宣」→ FM「劉鈺宣/蔡佳雯」與成品相同）。沙盒 CDP names：設定確認表 3 項、存檔、辨識「杰岳」→「杰鑫」＋存疑。
- 使用者原話：「PDF第三頁尺寸表明明就有下袖攏跟上身長，但是他卻沒讀到」（C:\Users\jason\Downloads\71-85-639 更新.pdf，6 頁，第 3 頁橫向）。工作紀錄已不在（兩邊 data\jobs 都空，非測試造成），無法看當次結果。
  - 根因（程式推演＋單元重現）：verify.vote 用部位名當鍵；第 1 頁「下袖攏」、第 3 頁「下袖襱」、「上身長」／「上身長(前中→腰圍上剪接)」，各次名稱不同 → 每個名字都只有一次讀到 → 兩個都被當成多數沒讀到而刪掉，且不列存疑。
  - 修正：verify.align_parts（異體字 襱→攏 等、全半形空白、開頭相同且唯一、相似度≥0.6 互為最佳且不同分）用在 diff、vote、service.merge_size_values；vote 尺寸部位第一次有、後兩次都沒有 → 保留並列存疑（qty 顏色維持原本「兩次都沒有就拿掉」）。
  - 測試 tests/test_parts.py 6 項。未用真 AI 重跑這份 PDF（會花額度，待使用者同意）。
- 使用者原話：「不要自動更新使用者端的版本，要詢問是否更新，現在是我發布他就自動讓使用者那邊更新，這樣會造成困擾」。
  - updater.check_in_background（背景查，存 AVAILABLE）＋apply_update（按了才下載換檔）；main 不再自動更新；路由 GET/POST /api/update（POST 成功後 1.5 秒結束程式，換檔批次檔開新版）；core.js checkUpdate 提示條（現在更新／稍後，稍後＝這次開程式不再問），app.js 啟動後 3／10／30 秒查。
  - 測試 test_update 改寫＋2 項（查到只記不下載、同版不提示）。沙盒 CDP upd（FAKE_UPDATE）：提示條、稍後、現在更新→完成字樣、伺服器結束、夜間樣式，無頁面錯誤。
  - 注意：另一台目前 1.1.6 仍是舊的自動更新，發佈 1.1.7 時它會最後一次自動更新，之後才會詢問。
- 另一台範本是 71-15-204（C:\Users\user\Desktop\NET-order-helper-1.1.1\...\data\templates）：不是更新造成（更新不動 data）；最可能是匯入了本機匯出的設定（匯出會帶當時的範本）。建議本機打包版匯出設定（範本現為空白資料）到那台匯入，或拖入空白資料.xlsx。
- 手冊 6 更新段、5 Excel 表、7 設定表；help.js FAQ 2 題；使用說明.txt。全套 OK。版號仍 1.1.6，要發佈先問（建議 1.1.7）。

## 2026-12-07 第二十四段：NET副料資料單（規劃中，等使用者補傳「圖三輸出區」）
- 使用者原話：「圖一童裝的 PDF 也會配好標也要幫我一起讀取，然後設定頁多新增一些預設格式的照片讀取的話，就是可以匯入文字或是照片」「因為標的圖片檔會在公司的公用檔案裏面，所以首頁操作時可以多檔案匯入PDF+多圖片，然後都完成後啟用AI辨識」「可以一樣設定 如果PDF有資料她就讀取匯入 如果沒有就空白這樣嗎」「PDF裡面會有一頁叫 NET副料資料單，如果有那張就自動讀取，如果沒有我就會自己配，很多款是有配好的」「圖三是輸出區，就是打出配甚麼標跟價格卡」（圖三沒傳到）。
- 範例：童裝 71-85639 副料單（主標/尺寸標：童裝平標-CL-861(白)(尺寸:8/10/12/14) 位置:同原樣位置；價格卡 K001(尺寸:8/10/12/14)(掛於穿左肩帶上)）；大人 71-16-631（主標 CL-291(黑)、洗標 白底黑字、價格卡 F002、特殊掛卡 No.2防縮率／No.5移染掛卡）。
- 範本現況：空白資料.xlsx 製單 A35「*價格卡：F002」、H35「*主標：CL-283/CL-293(白)」、A48「洗標：白底印黑字」、X1「主標、價卡位置圖」（旁邊 AC6／AF6 兩張其實是量尺寸照片，上一款殘留）；程式目前都沒填。
- 使用者選擇（AskUserQuestion）：輸出位置＝「不是，我補傳圖三」；一起匯入的標籤圖片＝給 AI 一起辨識；預設格式＝標籤庫（代碼對圖片＋文字，讀到代碼自動帶出；沒有副料單時可從清單選）；讀取欄位＝主標尺寸標、價格卡、洗標特殊掛卡、整張全部欄位。
- 目前首頁一次拖多個檔＝每個檔各開一份工作（job.js uploadFiles 逐檔），要改成 PDF＋多張圖片同一份工作、全部收完再按 AI 辨識。
- 下一步：等圖三 → 規劃（大改：先查做法、規劃、全套測試＋獨立驗證）。

## 2026-12-07 第二十五段：NET副料資料單完成（未發佈）
- 使用者最後的定案原話：「文字就是依照PDF裡面有一頁 "NET副料資料單" 給的匯入 有給就匯入 沒給就空白 我自己配 匯入到EXCEL "製單" 頁面的"其它各項細節規定" 下面」「只會給文字 例如: 價格卡:K001 主標 CL-861 幫我把這個文字匯入即可 圖片可以新增，就會像是圖文說明這樣 若 PDF"NET副料資料單" 有 特殊掛卡 也一並匯入文字 如果沒有一樣空白即可」，附成品截圖（*價格卡：K001、*主標：CL-861、洗標：白底印黑字、*特殊掛卡:易破掛卡+移染掛卡，圖在文字下方）。
- 做法：
  - 資料鍵 price_card／main_label／special_tag／wash_label（defaults.ACC_KEYS，加進 BASIC_KEYS → 只重新辨識基本資料、複檢也比對）；ai.EXTRACT_SCHEMA 加欄位；ai.ACC_RULE 放程式裡（舊設定的提示詞也讀得到），只在整份辨識與 basic 附加。
  - 範本對照 製單 accessories：價格卡 A35（圖 A36）、主標 H35（圖 H36）、特殊掛卡 H47（圖 H48）、洗標 A48（不放圖）。excel_fill.fill_accessories：有值＝前綴＋值；價格卡／主標空白＝只寫前綴；特殊掛卡空白＝清空；洗標空白＝保留範本原字；插列時跟著下移（_shift_cell）。圖片 review.acc_images.<鍵>＝[{image, cell, width}]，cell 空白＝從 img 那格往右排（_col_offset）。
  - 畫面：基本資料最下方「副料（NET副料資料單）」（comment.js accHtml／bindAcc，上傳用既有 /blockimg）；圖片在文字下方橫排，窄畫面自動換行。
- 行為變更（要回報）：以前程式不動 A35／H35／H47；現在沒資料的舊工作重新輸出時，A35→「*價格卡：」、H35→「*主標：」、H47 清空（不會留上一款的 F002、CL-283）。
- 測試：tests/test_acc.py 7 項（schema、規則只在整份／basic、複檢比對、三種輸出、5 色下移、圖片位置）；test_core 逐格比對排除副料 4 格（由 test_acc 驗）。全套 157 OK（skipped 6）。
- 沙盒 CDP acc：填 3 項文字＋上傳圖 → 輸出 Excel：A35 *價格卡：K001、H35 *主標：CL-861、H47 *特殊掛卡:易破掛卡+移染掛卡、A48 洗標：白底印黑字，圖在 A36 約 220×110；輸出報告列「副料：…」；夜間、600 寬無頁面錯誤。
- 說明：manual.html 4-2 加副料說明與 24-acc.jpg、5 Excel 表加一列；help.js FAQ 一題＋導覽第 10 步；使用說明.txt。
- 先不做（使用者定案後只要文字＋自己加圖）：標籤庫（代碼對圖片自動帶出）、首頁 PDF＋多張圖片同一份工作給 AI 讀 → 回報時讓使用者決定。
- 版號仍 1.1.6，累積改動待發佈（建議 1.1.7，發佈前先問）。

## 2026-12-07 第二十六段：讀取副料單圖片、副料範本、金鑰命名＋使用順序指定金鑰（未發佈，dist 已重新打包供試用）
- 使用者原話：「我現在使用PDF辨識完畢後，應該在圖二多一個按鈕，可以選擇放上如圖一這樣的副料圖，然後辨識文字，如果是常用的副料範本，也可以將範本存入設定檔，匯出的時候一起會出這樣，然後可以副料品項，"成人童裝女童等"」（圖一＝71-85639 NET副料資料單掃描）。
  - 新檔 app/acc.py（service.py 已 787 行，不再往裡加）：read_sheet（圖片先經 /blockimg 上傳，路徑限工作資料夾內；AI 只讀 4 項，讀到才覆蓋、讀不到保留；舊副料存疑換新）、save_template／apply_template／delete_template（settings.acc_templates，(品項,名稱) 相同覆蓋；圖片存 data/acc_lib，套用時複製到工作 blocks，刪範本不影響已套用的工作；_clean_lib 刪沒人用的圖）。
  - ai.read_acc（短 schema＋ACC_RULE）；路由 jobs/<id>/accread、accapply、accsave、/api/acc-templates/delete、GET /acclib/<檔名>；defaults.ACC_CATEGORIES＝成人／童裝／女童（建議，可自打）；store 匯出設定帶 acc_lib 圖片（base64），匯入寫回並在摘要列「副料範本 N 個」。
  - 畫面：副料區上方「📄 讀取副料單圖片…」（可拖圖到按鈕）、範本下拉（依品項 optgroup）＋套用範本、存成範本…（品項＋名稱）；設定頁「副料範本」表（不鎖、刪除立即生效）。等待畫面步驟「讀取副料單」。
  - 測試 test_acc 加 4 項（讀取只填讀到的、拒絕工作外路徑、範本存／覆蓋／套用／刪除、匯出匯入帶圖片）。沙盒 CDP acc2：讀取 → 存範本 → 清空 → 套用 → 設定頁列表 → 刪除，無頁面錯誤。
- 使用者原話：「AI使用我希望調整成可以設定APIKEY順序，現在是只能選模型，使用相同KEY然後排序順序，我希望改成可以設置，然後金鑰本身存入的時候要可以命名，這樣才知道此金鑰使用哪裡的，可以自由打"VIVI的金鑰"、"ABC專用"、"..." 1.服務商、模型A、金鑰A(VIVI的金鑰) 2.服務商、模型B、金鑰A(VIVI的金鑰) 3.服務商、模型A、金鑰B(ABC專用) 4.服務商、模型C、金鑰A(VIVI的金鑰) 5.服務商、模型D、金鑰C(...)」
  - 金鑰名稱 settings.key_names＝{金鑰指紋: 名稱}（指紋不可逆、排序不影響）；ai_chain 項目可帶「#指紋」＝只用那支，沒帶＝全部金鑰依序（舊行為，舊設定不受影響）；指定的金鑰已刪＝退回全部依序。
  - ai.chain_items（含金鑰）／chain_entries（模型不重複，用量表等用）；key_name／key_label；_call 的 tag、info.key_name、on_try 帶名稱；service ai_note、進度格、用量表 rows.name。
  - 設定頁：金鑰列加名稱欄；使用順序每列加金鑰選單（全部金鑰（依序）／金鑰 N：名稱（…末四碼））；送出 api_keys 帶 name、ai_chain 用「@第幾支」，server._chain_key 換成「#指紋」並驗證；刪金鑰時指定它的列改回全部依序；變更確認表顯示名稱與指定金鑰；_public 加 key_fps。
  - 中途錯誤：_call 新變數 name 蓋掉參數 name（呼叫用途）→ test_verify 3 項失敗抓到，改名 kname。
  - 測試 tests/test_keys.py 4 項（使用者 5 項例子的順序、未指定／已刪金鑰、實際呼叫用指定金鑰與名稱、經真 HTTP 存設定：命名、@→#、刪金鑰清名稱與指定）。沙盒 CDP keys：命名、同模型不同金鑰排第 1／第 3、確認表、重開保留、用量表顯示名稱。
- 說明：manual 4-2 副料（讀取副料單、範本）、7 設定表「副料範本」＋25-acctpl.jpg、24-acc.jpg 重截；AI 使用順序段（金鑰名稱、指定金鑰、範例）、02-settings.jpg、18-chain.jpg 重截；help FAQ 2 題＋導覽 22、25 步；使用說明.txt。
- 全套 165 OK（skipped 6）。dist 重新打包（保留 data），8797 試跑 /api/state 有 key_fps、acc_categories。版號仍 1.1.6，發佈前先問（建議 1.1.7）。

## 2026-12-07 第二十七段：複檢改成 4 次規則（紅色）＋尺寸跳法驗算（未發佈）
- 起因：使用者截圖「第 3 次檢查 有落差：基本資料 1 項、尺寸 19 項」問「為何總是會有讀取錯誤 我要如何確認他第二次跟第三次一定正確」。工作 71-85639（dist data/jobs/20261207-163118-b092，gemini-3.5-flash-lite）：第 3 頁跳碼表轉 90 度、尺碼欄中間夾紅藍跳差欄、4／6 碼劃掉 → AI 錯欄錯列、空格亂補，且沒回報 page_rotations。
- 使用者定的規則原話：「我希望檢查手段是 1.全部讀取 2.二次讀取 3.檢查二次讀取中錯誤的地方就好(顯示黃色，跟現在一樣) 4.看第三步驟是否讀取跟1或是2其中相同，如果讀取3次都不相同就再檢查一次，第四次依然錯誤就(顯示紅色)」
- 做法：
  - verify.vote(a, b, c, section, d=None)：任兩次相同就採用（票多優先、同票取通過驗算的、再取較早）；都不同保留第 1 次列不一致。尺寸主欄位與 size_values 分開投票；劃掉的碼不比對（_sv_active）。
  - service.run_verify：第 3 次後仍有不一致 → 進度格 check4 讀第 4 次（只讀那一塊，用量紀錄 verify4）→ 再投票；還是都不同＝unresolved_doubts(level="red")，v["red"] 計數；第 4 次失敗維持黃色。check4 讀過＝completed、沒用到＝skipped。
  - 尺寸跳法驗算 calc.pdf_row_problem：基準碼＝原始／樣衣／更新、由小到大、新增兩碼差值（size_values[].step，AI schema 加 step）。verify.grading_doubts → 黃色存疑（kind grading），輸出該列改用跳碼表；service.refresh_grading_doubts 每次辨識／複檢後重算。
  - 轉向補救：AI 沒回報頁面方向但尺寸表驗算整體可疑（verify.grading_suspect）→ _ask_rotations 再問一次方向後重讀。
  - rotate_pages／merge_size_values 搬到新檔 app/pages.py（原樣搬，service.py 控制行數，現 788）。
  - 畫面：job.js doubtCls（紅／黃）、上方「⛔ N 項讀 4 次都不同」、存疑清單紅色排最前；完成提示寫紅色數量並用錯誤樣式；進度招牌多「第 4 次檢查」；style.css .doubt.red（含夜間）。
- 測試：test_grading_vote（投票規則、劃掉碼、四次、跳差驗算、轉向補救）；test_verify 改 3 項＋新增「第 4 次跟第 2 次相同 → 採用」。全套 183 OK（skipped 6）。
- 沙盒：run_sb.py FAKE_RED=1（尺寸每次讀不同）＋cdp_ui.py red：4 格進度完成、紅色欄位 7 格、紅色提示行、清單 ⛔、頁面無錯誤。手冊加 26-red.jpg，manual／help FAQ＋導覽／settings 說明／使用說明.txt 已改。
- 誠實限制：AI 可能連兩次錯得一樣（會被採用），所以另加跳差驗算標黃；紅、黃都必須人工對照原稿。建議複檢另設較強模型。
- 真 AI 未實測（會花額度）；版號仍 1.1.6，發佈前先問（建議 1.1.7）。
- 打包事故：使用者 16:24 開的試用版（8731）還在跑時打包 → PyInstaller 刪到一半失敗，dist\_internal\app 不見（data 有放回）。build.py 加 _running()：打包版開著就先停並提示關閉。dist 目前是半壞狀態，要等使用者關掉程式後重跑 build.py 才能試用新版。

## 2026-12-07 第二十八段：一次多檔＋依日期分組＋一起辨識（未發佈）
- 使用者原話：「最後我希望可以做到一次多檔案，一天可能要讀3-5個PDF，我希望一次拉入，然後逐個框選後就可以一起跑辨識，左方歷史紀錄中就會顯示這次拉入的，然後依照日期群組起來，其中還沒辨識的，用淺黃色顯示，然後就可以一起跑，跑完就顯示綠色這樣」
- 做法（後端流程不變，一份一份照原本辨識＋複檢）：
  - job.js：uploadOne（上傳單檔，共用）；uploadFiles 一次 >1 個 PDF／圖片＝全部加入、不自動辨識、打開第一份並提示；單檔照舊（含自動辨識設定）。
  - core.js renderJobs：依 created 日期分組（.jobDay 黏在上方，「未辨識 N／共 M 份」＋「▶ 一起辨識 N 份」）；jobTodo＝狀態 新檔／待辨識 → .job.todo 淺黃；其他（沒有頁面除外）→ .job.done 綠色。
  - actions.js doBatchExtract：confirm 列出清單（會用額度）→ 先存目前工作 → 由舊到新 openJob＋aiTask("extract")；停止或失敗就停，剩下維持淺黃；最後 toast 完成數、存疑數、紅色數。aiTask 第 4 參數 sub → Penguin.run sub＝等待畫面副標「一起辨識：第 i／N 份」。
  - store.new_job：ID 帶到毫秒（20261207-170535123-ab12），同一秒建的多份才會照拖入順序（沙盒第一次跑就抓到順序亂掉）；沒有程式依賴 ID 長度（已 grep）。
- 測試：tests/test_batch.py（同一秒 8 份照順序、新建狀態＝新檔）。全套 185 OK（skipped 6）。
- 沙盒 CDP batch：一次 3 檔 → 3 份淺黃＋今天分組 → 一起辨識（確認清單順序 1/2/3、副標第 1／3 份）→ 全綠；頁面無錯誤。手冊 4-1b＋27-batch.jpg、01-home.jpg 重截、FAQ（手冊＋小助手）、導覽第 2 步、使用說明.txt。
- 沒做：多檔一次選一種尺碼類型（目前每檔各問一次，檔名有寫類型會預選）。

## 2026-12-07 第二十九段：發佈 v1.1.7
- 使用者：「發布」。版號 1.1.7 → 全套 185 OK（skipped 6，範例檔使用者放回後含逐格比對）→ 打包（dist data 保留）→ 8797 試跑（1.1.7、10 個 js 200）→ release.py --no-build。
- 發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.7（內容：第二十三～二十八段）。另一台 1.1.6 下次開啟會最後一次自動更新，之後改為先詢問。
- 中途：data/templates 的 71-37-353 成品在 17:13 被從檔案總管刪到回收筒（非程式），test_core 4 個類別缺檔報錯 → 改成缺範例檔就略過（skipUnless EXPECTED，和既有類別一致）；使用者已放回。

## 2026-12-07 第三十段：預設儲存圖片加「都不儲存」（未發佈、dist 未重新打包）
- 使用者原話：「儲存路徑增加一個選項"都不儲存"」→ 放在「儲存路徑 → 預設儲存圖片」第 4 個選項 none（imgsave.KINDS）。
- 行為：輸出 Excel 照樣存；圖片一張都不存、不建空的圖片資料夾（copy_images 沒有要存的就不 mkdir）；「💾 儲存本單圖片」提示目前設定是都不儲存。單張「💾 存到圖片資料夾」是使用者明確按的，照樣存。
- 測試 test_saveimg.test_none_saves_nothing；全套 186 OK（skipped 6）。沙盒 CDP savenone：設定變更表、存全部圖片提示、輸出 Excel 有檔沒新圖。手冊 23-savepath.jpg 重截（路徑改示範 D:\NET製單\output，避免帳號名）、手冊 7 設定表、4-6、使用說明.txt。
- 狀態：版號 1.1.7（已發佈的版本不含這項）。試用版開著，dist 未重新打包；使用者關掉後 resgate 跑 build.py，要發佈先問（建議 1.1.8）。
- 待使用者決定：清單加第三種顏色（橘＝已辨識但複檢沒做完）；多檔一次「剩下的檔都用這個尺碼類型」；真 AI 實測一起辨識與 4 次檢查。

## 2026-12-07 第三十一段：加強提醒改名「改進事項」並搬到產樣改進事項區（已定案，未開工）
- 使用者原話（附產樣截圖：藍框＝現在加強提醒在最下方、綠框＝照片下方「注意事項」上方）：「圖中藍色部分是現在加強提醒存放的位置，要將文字改成"改進事項"並存放位置改為綠色改進事項的位置中」
- 問了「原本產樣與評語頁的改進事項文字（同區第 70～76 列）怎麼處理」→ 使用者選「合併成同一個」：文字照舊一行一條，有圖的接在文字下方，都在綠框（改進事項區、注意事項上方）內，空間不夠就插入列往下推。
- 現況（查過）：excel_fill.fill_blocks 的 reminders 用 _place_item(cell 空白→ max_row+2＝最下方)、紅色粗體、text_pos right；fill_sample 改進事項文字寫在 start = r_notice - improve_lines(7) - 1 起、improve_col；範本 71-15-204：改進事項 A19、注意事項 A78、文字 C70～C76、照片錨點第 20／35／52 列。
- 做法（下次）：①fill_blocks 的 reminders 起點改成「改進事項文字最後一行 +1、注意事項上方」；先算需要幾列（_rows_for_height），不夠就用 insert_rows_keep 在注意事項列前插入（注意事項區、列印範圍、後面圖片錨點跟著移，參考顏色插入列的做法）；②畫面 comment.js「加強提醒區」改名「改進事項（圖＋紅字）」，按鈕、提示、imgsave 檔名「提醒N」是否改「改進N」要一起看（檔名改了會影響已存的圖，先維持或回報）；③help／manual／使用說明／tour 用語；④測試：新位置在注意事項上方、插入列後注意事項與結尾「*請提供大貨布」完整、和使用者成品逐格比對（排除新區）；⑤行為變更要在回報獨立列出；⑥重截手冊圖。
- 規則提醒：改 Excel 輸出＝要跑逐格比對；試用版開著不要打包；發佈先問（建議 1.1.8，含第三十段「都不儲存」）。

## 2026-12-07 第三十二段：改進事項（圖＋紅字）完成（第三十一段的定案；未發佈、dist 未重新打包）
- 做法：excel_fill._place_improve_items：reminders 沒填儲存格＝從「改進事項文字最後一行下一列」(r_notice - improve_lines - 1 + 文字條數) 開始，improve_col 欄；_item_rows 預估列數，放不下就 insert_rows_keep 在注意事項前插入（注意事項上方留一列空白）；自己的排列紀錄，圖文說明照舊接在最下方；有填儲存格照那格。_img_px 共用圖尺寸算法（_place_item 也改用）。rep.notes「已放入 N 項改進事項（圖＋紅字）」。
- 畫面：comment.js 標題「改進事項：圖＋紅字（接在上面的改進事項文字下方、注意事項上方）」、「改進圖 N」、「＋ 加一項改進事項（圖＋紅字）」；job.js 改成 改進事項文字 → 圖＋紅字 → 注意事項；設定「預設儲存圖片」remind＝「改進事項的圖」。存檔名仍是「單號_提醒N」（沒改，避免和已存的圖不一致；要改再問使用者）。
- 行為變更（要回報）：以前加強提醒放產樣最下方；現在放改進事項區，必要時插入列，注意事項以下整段往下移。
- 驗證：test_blocks 改 2 項＋新增 2 項（接在文字後、插入列後注意事項完整且圖在其上方）；全套 187 OK（skipped 6，含逐格比對）；使用者範本 71-15-204 實跑：文字 A70～A76、圖 77／86、注意事項 78→95、結尾 104、列印範圍延伸到 107。手冊 21-remind.jpg 重截，manual／help／tour／使用說明 用語改完。

## 第三十三段（原待做）：副料讀取「主標／價格卡／特殊掛卡」要讀 COLOR 欄 → 已完成，見本段最後「完成紀錄」
- 使用者原話：「另外讀取標籤的部分 要讀的橫列區塊 1.主標 2.價格卡 3.特殊掛卡 其中分為 1.成人(大人)圖一 他現在只會讀規格，需要增加讀取color位置，如圖現在有兩個type"CL-283(白)"、"CL-293(黑)"，對應上方顏色編號#003、#701、#602 2.童裝、BABY」（訊息在「2.童裝、BABY」後中斷，童裝／BABY 的說明還沒給）
- 圖一（貨號 71-15-624 NET副料資料單，大人）：COLOR 欄 #003米白、#701淺藍、#602淺綠、#900黑色；主標列 規格「小女吊掛標」，COLOR 各欄 CL-283(白)、CL-283(白)、CL-283(白)、CL-293(黑) → 同款不同色的主標不同，要對應顏色編號（例：#003/#701/#602＝CL-283(白)、#900＝CL-293(黑)）。
- 使用者補完整規格（2026-12-07，附 3 張圖）原話：「另外讀取標籤的部分 要讀的橫列區塊 1.主標 2.價格卡 3.特殊掛卡 其中分為 1.成人(大人)圖一 他現在只會讀規格，需要增加讀取color位置，如圖現在有兩個type"CL-283(白)"、"CL-293(黑)"，對應上方顏色編號#003、#701、#602、"#900"，需要輸出成圖二這樣 2.童裝、BABY(圖三) 童裝跟BABY就比較簡單，直接讀規格就好通常都是只有一個顏色，但是還是需要讀取，以防例外狀態」
- 圖二（要的 Excel 輸出，製單「其它各項細節規定」區）：第一列「*主標：小女吊擺標 CL-283/CL-293」（規格＋所有款式以 / 連接）；下一列分組列出款式對應顏色編號：「CL-283 #003/#701/#602」（左，藍字）、「CL-293 #900」（右，藍字）。款式寫法去掉括號顏色（CL-283(白)→CL-283）。〔待查：下一列兩格的確切儲存格、藍字是範本原有格式還是要程式設，下次開工先讀使用者成品／範本 H35 附近（H36 是主標圖片格位）確認，不確定就問〕
- 圖三（童裝 71-85639）：主標列規格「童裝平標-CL-861(白)(尺寸:8/10/12/14) 位置:同原樣位置」、COLOR 欄「白色」；價格卡規格「K001(尺寸:8/10/12/14)(掛於穿左肩帶上)」、COLOR「米白底黑字」。童裝／BABY 直接讀規格，但 COLOR 欄也要讀，有多種時照大人的方式分組（例外狀態）。
- 套用範圍：主標、價格卡、特殊掛卡三列都要讀 COLOR 欄並依顏色編號分組（大人圖一只示範主標）。洗標不在這次範圍。
- 做法（下次）：ai.ACC_RULE／EXTRACT_SCHEMA 與 read_acc 短 schema：主標／價格卡／特殊掛卡各加 by_color=[{type, colors:[顏色編號]}]（type 去括號顏色）；excel_fill.fill_accessories 第一列「前綴＋規格＋ type1/type2」，下一列依 type 分組寫「type #a/#b」；只有一種 type 時是否還要第二列要問使用者或看成品；畫面副料區每項加「依顏色」欄可編輯；複檢 BASIC_KEYS 比對要含新欄位；test_acc 加大人多色、童裝單色、例外多色；行為變更獨立回報＋逐格比對。
- 其他未發佈：第三十段「都不儲存」、第三十二段；試用版開著時不要打包；發佈先問（建議 1.1.8）。
- 完成紀錄（2026-12-07，使用者說「開始」「做完之後驗證」）：
  - 資料：defaults.ACC_KEYS 加 price_card_colors／main_label_colors／special_tag_colors（字串「CL-283 #003/#701/#602；CL-293 #900」，只有一種＝空白）；ai EXTRACT_SCHEMA、ACC_RULE（看 COLOR 欄、多款式時第一列＝規格＋款式/款式）、read_acc 自動含；store.empty_data；複檢 BASIC_KEYS 自動比對。
  - Excel：新檔 app/excel_acc.py（fill_accessories 從 excel_fill 搬出）：照「*主標」「*價格卡」「特殊掛卡」字樣找格（_find_label；使用者範本 71-15-204 在 J35／J45，空白範本 H35／H47 —— 舊程式寫死 H35 會寫錯格，一併修）；fill_color_groups 清掉同列與下一列的舊「#…」分組，下一列寫分組（藍字 FF0000FF；沿用範本舊分組欄，否則每組往右 6 欄；超出這一項範圍換到再下一列）；有分組時圖片往下移。
  - 循環匯入：excel_fill ↔ excel_acc 被 test_gate 擋 → 底層工具（shifted_anchor、_top_left、setv、add_image、_extend_print_area、_rows_for_height、_cols_for_width、_img_px、_place_item）用 AST 原樣搬到新檔 app/xlhelp.py，excel_fill 照舊名匯入（tests 用 excel_fill._rows_for_height 等不變）。excel_fill 596 行。
  - 畫面：副料區價格卡／主標／特殊掛卡下方各多一格「依顏色」（藍字）。
  - 行為變更（要回報）：①範本上一款的「#…」顏色分組（如 H36 #507、N36 #900、Q47 #900 加掛移染掛卡）沒有新分組時會清掉；②主標／特殊掛卡改照字樣找格，71-15-204 這類範本會寫到 J35／J45（以前寫到 H35，舊值留著）。test_core 逐格比對排除含 # 的副料分組格。
  - 驗證：test_acc 新增 4 項（大人多色 H36/N36 藍字、童裝清舊分組、超出範圍換列＋圖片下移、71-15-204 照字樣找 J35/J36/O36/J45）；全套 191 OK（skipped 6，含逐格比對、循環閘門）；兩份範本實跑大人多色／童裝單色；沙盒 FAKE_ACCCOLOR＋CDP acccolor：讀副料單 → 依顏色欄顯示 → 輸出 H35/H36/N36 藍字，頁面無錯誤。手冊 4-2＋24-acc.jpg 重截、FAQ、使用說明。
  - 真 AI 未實測（要用實際 71-15-624 副料單試讀）。未打包、未發佈（含第三十、三十二段；建議 1.1.8，發佈先問；試用版開著不要打包）。


## 2026-12-07 第三十四段：試用版已打包（含第三十～三十三段）
- 使用者關程式後重新打包，8797 試跑 OK（版號仍 1.1.7、comment.js 有 ACC_COLORS）。dist 工作紀錄 0 筆＝使用者自己在 17:27 刪的（使用者原話：「是我刪的，沒關係」），不是程式問題。
- 下一步：使用者試用；試用 OK 後發佈要先問（建議 1.1.8）。

## 2026-12-07 第三十五段：紀錄寫金鑰與流程秒數；改進事項沒有文字時接在照片下方（未打包、未發佈）
- 使用者原話：「需要紀錄現在用哪個KEY、然後記錄流程共跑幾秒」→ service.ai_note 每次都寫「金鑰N（名稱）」（以前只有多支或有名稱才寫）；begin_run 記開始時間，run_took 在 辨識(＋複檢)／重新辨識／重新複檢／AI 評語／讀取副料單 結束各寫一行「…：整個流程共 N 秒」（是最後一行，測試改看倒數第二行）。test_verify.test_log_key_and_total_seconds。
- 使用者原話（附圖：照片 5 張、下面空著到第 77 列才放圖）：「剛剛嘗試放了幾張圖，位置對了，但是改進事項好像離得太遠了，圖二框選出來的地方都浪費了」→ 沒有改進事項文字時，圖＋紅字從「最後一張產樣照片下緣＋2 列」開始（excel_fill._photos_bottom；_anchor_of 支援剛加入的字串錨點）；有文字照舊接在文字（範本預留列）下方。範本 71-15-204 實跑：5 張照片→第 47 列起（原 77）、注意事項只下移 1 列；有 2 條文字→72 起。test_blocks.test_no_text_follows_last_photo。
- 全套 193 OK（skipped 6）。service.py 798 行（PROJECT-ISSUES 第 2 項已更新：下次改前先拆檔）。
- 可再問使用者：有改進事項文字時，文字要不要也往上接在照片下方（目前照範本固定在注意事項上方那幾列，與成品一致）。

## 2026-12-07 第三十六段：拿掉「改進事項（一行一條）」文字框，只留「改進事項：圖＋紅字」（未打包、未發佈）
- 使用者原話（附圖）：「1.還是離很遠 2."改進事項（一行一條，放在產樣照片下方）"這區塊可以刪除，因為已經有下方"改進事項：圖＋紅字（接在上面的改進事項文字下方、注意事項上方；文字紅色粗體）"這樣就夠了」
- 做法：store.improve_into_reminders（舊資料 review.improve 文字併成 reminders 第一項純文字、ai＝True；load_job 讀檔時自動遷移）、store.improve_texts（給 AI 參考與彙總 CSV）；service.run_comments 的 AI 改進事項放進第一項，再按一次只換掉上次 AI 那一項、自己加的不動；job.js 拿掉文字框；help.js 完成判斷改看 reminders。
- 「還是離很遠」：沒有 improve 文字後，圖＋紅字一律走第三十五段的「最後一張產樣照片下緣＋2 列」。實跑 71-15-204、空白資料（舊工作 2 條文字＋1 張圖＋5 張照片）：照片 20～45 列 → 文字 A47、A48 紅粗、圖在 50 列（以前文字在 70 列起）。
- 行為變更（要回報）：改進事項文字從範本預留列（注意事項上方幾列，黑字）改成接在照片下方、紅色粗體；舊工作打開就自動轉。
- 驗證：test_batch.TestImproveMerged 2 項；全套 195 OK（skipped 6；test_core 逐格比對有跑）；沙盒 CDP improve 模式：文字框已不存在、AI 評語 → 第 1 項（純文字）＋第 2 項自己的圖保留、伺服器存檔一致、頁面無錯誤。手冊 07-comment.jpg、21-remind.jpg 重截，manual 步驟 4／5／7、help.js FAQ／導覽、comment.js、使用說明、excel_fill docstring 用語改完。
- 下一步：使用者關程式後重新打包試用；發佈先問（建議 1.1.8）；service.py 799 行，下次改前先拆檔。
