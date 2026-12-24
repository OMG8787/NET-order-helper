# PROGRESS

## 封存
- 2026-12-02～12-03 各段（初版、可攜版、模型順位、件數規則決策等）原文已搬到 docs/PROGRESS-ARCHIVE.md。
- 2026-12-04～12-07 各段（第三段～第三十六段：AI 用量、複檢、前端拆檔、副料單、一起辨識、改進事項…）原文已搬到 docs/PROGRESS-ARCHIVE.md（2026-12-15 搬）。
- 雷區索引（原文在封存檔，可 grep 標題）：
  - 設定頁開著時錯誤訊息看不到 → 設定頁是 <dialog> 在最上層，蓋住 body 裡的 toast／遮罩；要嘛移進 dialog、要嘛先關 dialog → 2026-12-05「第八段：「儲存沒反應」」
  - Gemini 辨識一直「使用中」不動 → google-genai 預設沒有逾時，要設 HttpOptions(timeout) → 2026-12-07「第十六段：Gemini 辨識卡住不動」
  - 打包版輸出帶出舊成品的圖 → template_path 失效＋build.py 把開發用範本（成品）複製進 dist → 2026-12-07「第十九段：打包版輸出帶出舊成品的圖」
  - 畫面一直跳 Failed to fetch → 背後的程式已關閉，api() 只顯示一則「程式已經關閉」 → 2026-12-07「第二十二段：畫面一直跳「程式錯誤：Failed to fetch」」

## 2026-12-08 第三十七段：盤點重掃、service.py 拆出 usage.py（使用者：「繼續完工」）
- project-scan 重掃（索引後新增 4、改過 26 檔）：問題 0、循環 0、原始碼 33 檔；ARCHITECTURE 補 excel_acc／xlhelp／usage、store 遷移；專案 CLAUDE.md 分層補新模組。
- service.py 799 → 655 行：用量統計 7 個名稱原樣搬到 app/usage.py（149 行），service 照舊名匯入。拆前後固定輸入逐值相同（scratchpad usage_snapshot.py）、全套 195 OK（skipped 6）。PROJECT-ISSUES 第 2 項已解決。行為不變，畫面無變化，所以沒重截手冊。
- dist 是第三十六段打包的（不含這次拆檔，功能相同）；發佈前會重新打包。發佈先問（建議 1.1.8）。副料 COLOR 真 AI 未實測（要花額度，先問）。

## 2026-12-08 第三十八段：已發佈 v1.1.8（使用者：「發布」）
- 內容：第三十～三十七段（一次多檔、紅色存疑、都不儲存、改進事項只留圖＋紅字、副料 COLOR 分組、紀錄金鑰與秒數、拆 usage.py）。全套 195 OK（skipped 6）→ 打包 → 8797 試跑（版號 1.1.8、各 js 200、用量表正常）→ release.py --no-build。
- https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.8；zip 不含 data／settings.json（已檢查）。
- 未做：副料 COLOR 真 AI 實測（要花額度，先問）。

## 2026-12-08 第三十九段：改進事項一項可放多張圖（未打包、未發佈）
- 使用者原話（附圖：改進圖 2 只有一張貓掌圖）：「改進事項我希望同一格中可以放不只一張照片」
- 資料：reminders 每項改成 {text, cell, ai, images:[{src, image, marks, width}]}；store.reminder_images 在 load_job 把舊的單張 src／image／marks／width 搬進 images（舊鍵移除）。
- Excel：xlhelp.item_images（新 images／舊單張都認得）＋item_layout（放置與預估列數共用）：同一項的圖由左往右並排，超過列印範圍換下一排；第一排右側留 3 欄給紅字，之後的排用整個寬度；多張圖時文字區不把列印範圍往右撐。只有一張圖（圖文說明、副料圖、舊資料）與以前完全相同（test_blocks／test_acc 原測試全過）。
- 範本 71-15-204（列印 A～K）實跑：300px 2 張＝A49、E49 並排，紅字 I49～I50；3 張＝第 3 張換到 A60；列印範圍維持 K；注意事項在下方。
- 存圖：一項多張＝提醒N-1、提醒N-2…；只有一張照舊提醒N（imgsave、畫面「存到圖片資料夾」同一規則）。
- 畫面（comment.js）：每張圖各有編輯／存圖／換圖（只換那一張）／移除／圖寬；「再加圖片」拖放區可一次多張。
- 驗證：新增 4 項（並排＋紅字在右、換排且在注意事項上方且列印範圍不變、舊資料搬移、多張存檔命名）；全套 199 OK（skipped 6，含逐格比對）；沙盒 CDP multiimg／multirep：一次拖 2 張→2、再加→3、編輯第 2 張存標註、改圖寬、移除、換圖只換第 1 張、伺服器存檔一致無舊鍵、輸出 A31／E31 並排紅字 I31，頁面無錯誤。手冊 21-remind.jpg 重截、manual／help FAQ／導覽／使用說明改用語。
- 下一步：使用者關程式後打包試用；發佈先問（建議 1.1.9）。

## 2026-12-08 第四十段：已發佈 v1.1.9（使用者：「發布」）
- 內容：第三十九段（改進事項一項多張圖）。全套 199 OK（skipped 6）→ 打包 → 8797 試跑（版號 1.1.9、各 js 200、用量表正常、comment.js 有多圖）→ release.py --no-build。
- https://github.com/OMG8787/NET-order-helper/releases/tag/v1.1.9；zip 不含 data／settings.json（已檢查）。
- 未做：副料 COLOR 真 AI 實測（要花額度，先問）。

## 2026-12-09 第四十一段：改進圖 → 改進區（每張圖可有說明、整區說明位置與顏色可選；未打包、未發佈）
- 使用者原話：「"改進圖1"可以改成"改進區1"然後可以放多圖，就會顯示圖一，可以針對圖一放文字在右方或是下方／也可以圖一+圖二，然後右方一起說明／也可以圖一+圖二／然後下方圖一(文)+圖二(文)／都是可選的，自由搭配，變成可以多區塊，每區塊可以多圖文，可以選文的位置跟顏色」
- 資料：reminders 每區加 text_pos（right／below，空白＝right）、color（red／black／blue，空白＝red）、images[k].text（圖說明）。舊資料不用轉換，行為與以前相同。
- Excel（xlhelp.item_layout 回傳多了圖說明清單 caps）：圖說明放在那張圖正下方，同排的列高含圖說明；整區說明在右側（第一排右邊）或所有圖與圖說明的下方；顏色 defaults.IMPROVE_COLORS（紅 FFFF0000／黑 FF000000／藍 FF0070C0），粗體 12 號。圖全部找不到時圖說明併進文字，不會不見。_place_item 的 red 參數改成 color。
- store.improve_texts（給 AI 參考、彙總 CSV）多收圖說明。輸出摘要改為「已放入 N 個改進區（改進事項的圖＋文字）」。
- 範本 71-15-204 實跑：2 張＋右側黑字＝A49、E49 圖，A60／E60 圖說明，I49～I50 整區說明；3 張＋下方藍字＝第 3 張換到 A61（圖說明列 60 之後），A72 圖 3 說明，A73～A74 整區說明；列印範圍維持 K、全在注意事項（78）上方。
- 畫面：「改進區 N」，標題列「整區說明放在（圖的右側／所有圖下方）」「文字顏色（紅／黑／藍）」，每張圖下方有圖說明框；文字框顏色跟著選的色（含夜間）。
- 驗證：新增 3 項測試（圖說明在各圖下＋整區在下＋藍色粗體、圖找不到時圖說明保留、improve_texts 含圖說明）；沙盒 CDP area 模式：2 張圖、圖說明、編輯第 2 張後說明仍在、切下方＋藍、重畫後選項保留、伺服器存檔一致、輸出 A31／E31 圖＋A41／E41 圖說明＋I31 整區，頁面無錯誤。手冊 07／21 重截，manual／help／使用說明改用語。
- 下一步：使用者看過後，關程式再打包試用；發佈先問（建議 1.2.0）。

## 2026-12-09 第四十二段：已發佈 v1.2.0（使用者：「發布」）
- 內容：第四十一段（改進區：圖說明、整區說明位置、文字顏色）。改版號 → 全套 202 OK（skipped 6）→ 打包 → 8797 試跑（版號 1.2.0、各 js 200、用量表正常、comment.js 有圖說明、style.css 新樣式）→ release.py --no-build。
- https://github.com/OMG8787/NET-order-helper/releases/tag/v1.2.0；zip 311 個檔，不含 data／settings.json（已檢查）。
- 未做：副料 COLOR 真 AI 實測（要花額度，先問）。→ 已由使用者實測通過，見第四十三段。

## 2026-12-09 第四十三段：副料 COLOR 欄真 AI 實測通過（使用者自測）
- 使用者原話：「副料 COLOR 欄用真的 AI 試讀過了，正常」→ 第三十三段「真 AI 未實測」與第三十八～四十二段的這項待辦結案。
- 目前交接紀錄裡沒有其他待做項目；最新發佈 v1.2.0。

## 2026-12-09 第四十四段（已收需求，未開工；5 小時用量 100% 先收尾）：設定頁「字元辨識」＋校正資料庫＋更新時自動搬設定
- 使用者原話（附圖一：Excel 格「打縫高」「前肩帶長」；圖二：「*主標：小女吊擺標」「CL-283 #314粉紅/#705藍」）：
  「多增加一個設定頁功能區塊，字元辨識，因為這個PDF中會時常有讀取錯誤、手寫字或是相同意思但不同字等
  我希望每次讀取時自動校正存檔
  例如"打覽高"、"打攬高"、"打纜高"都是同樣東西，有時候會讀錯變成圖一這樣。圖二是"吊折標" 讀取成 "調擺標"。我希望可以之後讀到的表格把欄位值都存下來，，然後也存修改的，之後如果有讀到相關的就來比對，新的的話就加入資料庫，基本上使用的專有名詞也不多幾十種而已，在那些位置會使用那些專有名詞都可以紀錄。可能一篇真正用到的也就幾種，比對應該很快速，看是要程式碼比對還是AI比對，最終比對可以另外拉一個APIKEY或是模型，可以用聰明一點的最最終檢查，避免手寫字或是一些奇怪的字，甚至是錯誤的。
  現在讀取四次感覺銷後很多token但是越是檢查發現不一致的越多，應該要有辦法可以最省又最精確。
  另外如果使用者AI辨識完畢後有修改資料、字元等也需要記錄下來，看是辨識錯誤還是因為字跡潦草，如果是字跡潦草可以當作例外狀況，如果非例外狀況就要校正，並寫入專有名詞list中，之後可以當作AI比對使用。
  然後校正檔案、API紀錄都要跟著設定檔匯出，另外校正檔案、API紀錄這兩個要回傳給我，我這邊才可以時刻知道如何改。
  最後如果更新的時候應該先自動匯出設定檔(含KEY)，然後存在固定位置，然後更新完畢後自動將剛剛儲存的設定檔匯入，並且刪除，這樣就可以直接轉移設定檔，並且沒有痕跡。」
- 需求拆項（main 整理，開工前再核對）：
  1. 專有名詞庫（新檔，例如 data/glossary.json）：每個名詞＝標準寫法＋同義／常見誤讀（打覽高／打攬高／打纜高／打縫高 → 標準寫法待使用者定；調擺標／吊擺標 → 吊折標？待確認）＋出現在哪些欄位（位置）。
  2. 每次讀取後自動校正：先用程式比對（欄位限定的名詞清單＋誤讀對照、相似字比對，零額度），比對不上的才送「最終檢查」AI（設定頁可另選金鑰／模型）；校正結果寫紀錄並存檔。目標：取代現在「讀四次」越比越不一致的做法，省 token 又準。〔做法待上網查證：OCR 後處理／字典校正的現成做法〕
  3. 讀到的欄位值都存（收集新名詞，新的加入資料庫——自動加或待確認要問）。
  4. 使用者辨識後手改的值要記錄（改前／改後／欄位），並標「辨識錯誤」或「字跡潦草（例外，不入庫）」；非例外 → 寫入名詞庫，之後給 AI 比對參考。
  5. 設定頁新區塊「字元辨識」：名詞庫檢視／編輯、手改紀錄、最終檢查的金鑰與模型。
  6. 設定檔匯出要含校正檔與 API 紀錄。
  7. 「校正檔案、API紀錄回傳給我」→ 傳送方式未定（會把資料送到外部，開工前要問：例如手動匯出寄出、或上傳到哪裡）。
  8. 更新（app/updater.py）時：先自動匯出設定檔（含金鑰）到固定位置 → 更新完自動匯入 → 刪除暫存檔。
- 開工前要問使用者：①「打覽高」系列與「吊折標」系列的標準寫法各是哪個；②新名詞自動入庫還是先列出等確認；③第 7 項回傳方式；④「讀取四次」是指辨識＋複檢等目前哪幾步，要不要拿掉其中幾次。
- 使用者答覆（2026-12-09）原話：「標準寫法是打攬高和吊折標，新名詞先列出來給使用者確認」「「校正檔和 API 紀錄回傳給你」讓使用者回傳即可，這邊做可匯出即可」「辨識、複檢等步驟是否需要優化改良」→ ①打攬高、吊折標；②新名詞列出待確認；③只做匯出，不做上傳；④要評估辨識／複檢流程是否要改良（main 查完流程後回報建議）。
- 規模：大改（跨 ai／service／store／settings.js／updater／新模組）→ 先查現成做法、先規劃、全套測試＋獨立驗證；改了設定頁要重截手冊圖。
- 使用者：「可以直接開始執行剛剛的任務，全部完工」→ 完成紀錄（2026-12-09，未打包、未發佈）：
  - 新檔 app/glossary.py（data/glossary.json）：terms（標準寫法＋誤讀＋出現位置）、pending、edits、ignore、seen、log。預設名詞＝defaults.GLOSS_SEED（打攬高＝打覽高／打纜高／打縫高；吊折標＝調擺標／吊擺標）。欄位＝defaults.GLOSS_FIELDS（尺寸部位、量法、品名、主副料、備註、價格卡、主標、特殊掛卡、洗標）。
  - 流程（service.gloss_fix／gloss_finish）：每次讀取（辨識、轉正重讀後、複檢第 2／3／4 次、分頁重新辨識、讀取副料單）都先用名詞庫把誤讀換成標準寫法（零額度）→ 只差一個字又不是已知名詞的＝候選：有勾「最終檢查」就只送文字給 AI（ai.term_check，可另設金鑰／模型 gloss_ai）判斷，否則列黃色存疑 → 讀到的值記次數、尺寸部位新名詞進待確認 → 存 job["gloss_base"]；使用者存檔時（update_job）跟它比，改過的記一筆（同格只留一筆、改回原樣就刪、尺寸列數變了不比）。名詞庫標準寫法也加進給 AI 的提示（type_hint、read_acc hint）。
  - 根因一併修：ai.ACC_RULE 的範例原本寫「小女吊擺標」＝教 AI 寫錯字，改成「小女吊折標」。
  - 複檢省 token（使用者問「辨識、複檢等步驟是否需要優化改良」）：實際紀錄 data/ai_usage.json 8 次呼叫，每次輸入約 7,854～7,907 tokens（幾乎是頁面圖片），以前第 3 次「每個不一致分頁各讀一次」→ 改成不一致的分頁合成一次讀（ai.extract section 可給清單），第 4 次同理；多數決規則不變。加上名詞庫校正後寫法不同不再算不一致。
  - 設定頁：新檔 app/web/glossary.js（index.html 與 test_filesize MAIN_ORDER 已加）：「字元辨識」設定區（自動校正預設開、最終檢查預設關、沿用主要 AI／另外設定）＋「名詞庫與紀錄」（待確認新名詞：加入／是某詞的誤讀／不再問；手改紀錄：辨識錯誤寫進名詞庫／字跡潦草例外；名詞庫 textarea「標準=誤讀1、誤讀2」；匯出校正檔與 API 紀錄，不含設定與金鑰）。
  - 匯出入：glossary.export_settings／import_settings 包 store 版本，多帶 glossary 與 ai_usage（匯入合併去重：store.merge_usage）；store.CUSTOM_AI＝verify_ai、gloss_ai 金鑰共用遮罩／不含金鑰匯出／匯入保留。
  - 更新：updater.save_migration 在換檔前把設定（含金鑰、校正檔、API 紀錄）存到 %LOCALAPPDATA%\NET製單助手\update_settings.json；main 開啟時 restore_migration 匯入後一定刪檔（壞檔也刪）並刪空資料夾。原本換檔就保留 data\，這是使用者要的保險。
  - 行為變更（要回報）：①複檢第 3／4 次合成一次呼叫（test_verify.test_diff_reread_majority 呼叫順序改成 extract_qty_size）；②讀到的誤讀會被自動改寫（可在設定關閉）；③兩項 test_verify 原本看 log[-2]，因多了字元辨識紀錄行改看最後 4 行。Excel 格位與件數計算沒動（逐格比對測試有跑、通過）。
  - 驗證：tests/test_glossary.py 21 項；全套 221 OK（skipped 6）；循環 0；沙盒 CDP 16 項（設定區預設值、勾選顯示、確認清單、伺服器存檔、待確認加入／誤讀、手改分類、名詞庫儲存、兩種匯出、頁面無錯誤）；手冊 26-gloss.jpg 新增（裁掉本機路徑）、manual 設定表＋換電腦／更新兩段、help FAQ 一題。
  - 未做：真 AI 實測最終檢查（要花額度）。打包、發佈見第四十五段。可再改良（未做，待使用者決定）：第 3／4 次只送有那個分頁的頁面圖片（要先知道哪頁是尺寸表），可再省輸入 token（省多少未實測）。

## 2026-12-09 第四十五段：已發佈 v1.2.1（使用者：「發布」）
- 內容：第四十四段（字元辨識名詞庫、最終檢查 AI、手改紀錄、匯出校正檔與 API 紀錄、複檢第 3／4 次合併一次讀、更新時自動搬設定）。改版號 → 全套 223 OK（skipped 6）→ 打包 → 8797 試跑（版號 1.2.1、glossary.js／settings.js／core.js／help.js／26-gloss.jpg 200、/api/glossary 有預設兩個名詞、首頁載入 glossary.js）→ release.py --no-build。
- https://github.com/OMG8787/NET-order-helper/releases/tag/v1.2.1；zip 314 個檔，不含 data／settings.json／glossary.json／ai_usage.json（已檢查）。
- 注意：「更新前自動匯出設定」寫在新版 updater 裡，1.2.0 → 1.2.1 這次更新是舊版程式在換檔，不會先匯出（data\ 照樣保留，設定不會不見）；從 1.2.1 之後的更新才有這層保險。
- 未做：最終檢查真 AI 實測（要花額度）；重讀只送有那個分頁的頁面（待使用者決定）。

## 2026-12-09 第四十六段：交接（使用者：「寫交接」）
- 目前狀態：最新發佈 v1.2.1（第四十五段），dist 與發佈版一致；app/version.py＝1.2.1。全套 223 OK（skipped 6）；循環 0。
- 盤點重掃（索引後新增 3、改過 28）：問題 0 項、循環 0 組、原始碼 35 檔，docs/PROJECT-INVENTORY.md 與 .claude/project-scan.json 已更新；未達重整門檻，不問重整。docs/PROJECT-ISSUES.md 新增第 3 項：service.py 735 行再度接近 800，下次加 30 行以上先把 gloss_* 或複檢函式搬到新檔（低優先）。
- 這幾段的重點（細節看第四十四、四十五段）：
  - 字元辨識：app/glossary.py（data/glossary.json）、service.gloss_fix／gloss_finish、ai.term_check、設定頁 app/web/glossary.js、API /api/glossary（GET；POST terms／pending／edit／export）。標準寫法：打攬高、吊折標（使用者定）；新名詞先列出確認；手改分「辨識錯誤／字跡潦草」。
  - 複檢第 3／4 次不一致分頁合成一次讀（ai.extract 的 section 可給清單）。
  - 匯出：設定檔含 glossary＋ai_usage；另有「匯出校正檔與 API 紀錄」（不含設定與金鑰），由使用者自己回傳。
  - 更新：updater.save_migration／restore_migration（%LOCALAPPDATA%\NET製單助手\update_settings.json，匯入後刪檔）；1.2.1 之後的更新才生效。
- 待辦（都要先問使用者）：
  1. 最終檢查（gloss_check）用真 AI 實測——要花額度。
  2. 複檢重讀只送有那個分頁的頁面圖片（要先知道哪頁是尺寸表；省多少未實測）——使用者還沒決定要不要做。
  3. 使用者回傳「校正檔與 API 紀錄」後：看 edits（辨識錯誤／字跡潦草）與 log，把常見誤讀補進 defaults.GLOSS_SEED、檢查 calls 的 token 分布。
- 開工先讀：本段＋第四十四段；改 service.py 前看 PROJECT-ISSUES 第 3 項。

## 2026-12-09 第四十七段：圖片編輯器橡皮擦＋辨識「劃掉改寫」規則（未打包、未發佈）
- 使用者原話：「編輯圖片的功能新增橡皮擦工具，可以調整粗細」「另外辨識圖片時多新增一個條件說明，有些文字或是數字會寫完後劃掉，旁邊再寫一個新的，那可能是量測錯誤或寫錯字，然後邊補一個正確的，但是現在他會讀取到表格的，並沒有檢測到他被劃掉改新的」
- 橡皮擦（app/web/imgedit.js）：工具列多「⌫ 橡皮擦」，選了之後細／中／粗換成「橡皮擦粗細」滑桿（原圖長邊的 4～120‰，預設 30），虛線圓預覽範圍。標記畫在獨立圖層，橡皮擦用 destination-out 只擦標記、不擦照片；擦除筆跡 {t:"erase", w, pts} 跟其他標記一起存進 marks（可復原、下次打開接著改、輸出圖一致）。comment.js「已標註 N 處」不算擦除筆跡（markCount）。
- 劃掉改寫（app/ai.py STRIKE_RULE）：被劃掉後旁邊另寫新值＝只填新值、不填舊值也不新舊並列；每處更正記 doubts「原寫 X 劃掉，改為 Y」；只劃掉沒新值＝空字串＋doubts；尺碼整欄劃掉仍照 struck。規則放程式裡（使用者存過的提示詞不會自動更新），辨識、分頁重讀、複檢重讀、讀副料單都帶上。
- 驗證：tests/test_strike.py（三處都帶規則、舊提示詞也帶）；全套 224 OK（skipped 6）；沙盒 CDP 橡皮擦 13 項（擦掉標記、照片不被擦、最細／最粗範圍、復原、完成後 marks 與輸出圖、頁面無錯誤）。手冊 22-imgedit.jpg 重截、manual 編輯器與辨識說明、help FAQ、使用說明已改。
- 行為變更：AI 遇到劃掉改寫會多出黃色存疑（使用者要的提醒）。Excel 格位、件數計算沒動。
- 未做：劃掉規則用真 AI 實測（要花額度，請使用者用有劃改的通知單試讀）。打包、發佈見第四十八段。

## 2026-12-09 第四十八段：已發佈 v1.2.2（使用者：「發布」）
- 內容：第四十七段（圖片編輯器橡皮擦、辨識手寫更正規則 STRIKE_RULE）。程式碼與第四十七段全套 224 OK 的版本相同，只改版號 → 版號相關測試 33 OK（test_update／test_filesize／test_strike／test_glossary）→ 打包 → 8797 試跑（版號 1.2.2、imgedit.js／comment.js 含橡皮擦、22-imgedit.jpg 200）→ release.py --no-build。
- https://github.com/OMG8787/NET-order-helper/releases/tag/v1.2.2；zip 314 個檔，不含 data／settings.json／glossary.json／ai_usage.json（已檢查）。
- 這次從 1.2.1 更新到 1.2.2，會用 1.2.1 的「更新前自動匯出設定、開啟後匯入並刪除」。
- 未做：劃掉規則、字元辨識最終檢查的真 AI 實測（要花額度）；重讀只送相關頁面（待使用者決定）。

## 2026-12-11 第四十九段：匯出／匯入可勾選區塊＋API 用量保留天數獨立（未打包、未發佈）
- 使用者原話：「我希望可以勾選匯出區塊，然後匯入的時候，可以選擇要覆蓋的區塊，因為現在我是開發端，金鑰跟順序先填好，但是使用者才有真正的使用量數據以及真正的字串修改的值，如果我為了給新的KEY就會覆蓋她的資料，倒置使用者要重新填寫」「token用量歷史紀錄也要優化，他是跟隨本日紀錄欄位的」「系統關掉後使用記錄會消失嗎」（答：不會，存在 data\ai_usage.json）。
- 區塊（唯一來源 store.EXPORT_PARTS，9 區：keys／ai／prompts／sizes／general／template／acc／glossary／usage）；tests 擋「每個設定鍵恰好屬於一區」。CUSTOM_AI 的 key 屬 keys，其餘欄位屬 ai。
- 匯出：store／glossary.export_settings(include_keys, app_version, parts)；沒勾的不放進檔；檔案多 parts、format_version 2；沒範本檔時不列 template。沒勾金鑰時 api_keys 整個不放（以前放空字串）。
- 匯入：import_settings(obj, parts)；store.file_parts 判斷檔案有哪些區（新檔看 parts，舊檔依內容）；server /api/settings/import 收 {file, parts}，{file, peek:true} 只回 parts；舊格式（直接送檔案）＝全部匯入（updater 照舊）。設定區塊覆蓋，校正檔／用量合併，金鑰名稱合併。
- 畫面（settings.js）：barAsk 回傳 [按鈕值, 勾選清單]；partBoxes 勾選清單（名稱來自 _public 的 export_parts）；style.css .partList。手冊 20-transfer.jpg 重截、新增 20-transfer-import.jpg；manual／FAQ（新增「只給新 Key」一題）／教學第 30 步／使用說明已改。
- 用量保留：新設定 usage_keep_days（預設 90 天，自訂；0＝永久），管 calls、days（取代原本寫死的 USAGE_KEEP_DAYS＝14）與平均用量統計天數；usage.usage_keep_days 是唯一來源；跟 keep_days（工作紀錄）分開。設定頁「輸出」區多一欄；平均用量標題 0 時顯示「全部紀錄」。
- 行為變更：①平均用量統計天數從 7 天變 90 天（估計可再辨識次數會比較穩、比較慢反映近期變化）②每日用量保留從 14 天變 90 天 ③不含金鑰的匯出檔不再有空的 api_keys。Excel 格位、件數計算沒動。
- 驗證：全套 229 OK（skipped 6），新增 TestPartialTransfer 4 項、test_usage_retention_separate_from_job_retention；沙盒（scratchpad\sbx，假金鑰）API 實測部分匯出／peek／只匯入 ai／錯誤檔；CDP 走查匯出勾選、取消、選檔匯入、只匯入金鑰、改用量保留天數存檔，頁面無錯誤。
- 未做：打包、發佈。

## 2026-12-11 第五十段：用量預估改成「每份檔案」＋照使用順序逐格預估（未打包、未發佈）
- 使用者原話：「反正如果現在數據只有4天，分別讀取檔案數量2、3、1、5個檔案紀錄，他就會把總使用量除11，就是預計平均每次使用量，然後每次用量爆炸就是去記錄天數，看每天約可以使用幾個token而不是檔案，然後去看平均檔案用多少，計算今天還可以用幾次會進入下一個KEY順位，順便計算全部完大約可以讀取幾個檔案」
- 每份檔案平均（usage.usage_stats 新增 files／file_tokens／file_calls）：全部用量（各種 type 都算）÷ 有用過 AI 的檔案數。檔案＝工作 ID：新紀錄 add_call 多 job 欄；舊紀錄用 usage.call_job 從 run 取（run＝工作ID-時間）。
- estimate_runs(stats, tokens_left, requests_left)：改成剩餘 ÷ 每份平均（以前是「這個模型每次呼叫平均 × 每次辨識呼叫數」）。每日上限推算（撞上限記當天累計 tokens → 平均）本來就是使用者說的做法，沒改。
- usage.usage_forecast(settings, summary)：照 ai.chain_items 展開成格子（每項有指定金鑰＝那支，沒指定＝這家金鑰依序），每格 est、目前格（第一個沒用完且 est≠0）、total_files（已知格子加總）、unknown（不知道上限的格數）。server _public 多 usage_forecast；usage_summary 每列多 fp，拿掉服務商層級 est_runs（改由前端從 forecast 加總，只算使用順序裡的格子）。
- 畫面：右下角改「模型 金鑰N 約再 X 份換下一順位｜全部約 M 份｜重置時間」（core.js renderQuota、slotName）；上方 AI 標籤「約可再讀 N 份」；設定頁平均用量下方多「平均每份檔案」與預估表（目前格藍底）。用語「約可再辨識 N 次」全改「約可再讀 N 份」。手冊、FAQ、教學 3／23／24 步、使用說明已改。
- 行為變更：估計值的算法與單位改了（次→份；以前上方標籤加總整家所有模型與金鑰，現在只算使用順序裡的格子）。Excel、件數沒動。
- 驗證：全套 231 OK（skipped 6）；新增 test_per_file_average_user_example（2/3/1/5 份 ÷11、舊紀錄從 run 取工作）、test_forecast_follows_chain_slots（三格 2/5/2＝9；金鑰1 用完後目前格換第 2 格、合計 7）；沙盒 CDP：每份 42,000、格子 7／23／5、全部 35，上方標籤與右下角一致，頁面無錯誤。
- 手冊 12-usage.jpg 重截、新增 12-forecast.jpg（平均每份＋預估表）。
- 未做：打包、發佈。

## 2026-12-15 第五十一段：辨識完成通知、評語範例、強制更新、長褲／短褲跳碼（未打包、未發佈）
- 使用者原話：「1.新增一個提醒工具，當完成辨識的時候桌面跳通知，"{單號}已經完成圖片辨識，請開始撰寫評語"」「2.我希望增加一個評語範例的設定，現在AI寫評語似乎沒有根據，我希望有一個範例區，此範例區可以新增多組設定，使用方式就是可以寫"第一格簡述情況，第二格寫範例內文"，例如"袖口太緊""此款袖口太緊導致......" 然後上面有一個總範例"您好我是XXX這款{單號}衣服領口皺褶以及袖口太緊......" 然後AI讀取問題後統診所有句子+總範例，生成評語，讀取問題就是可以再生成評語旁邊增加簡述說明，單詞說明，用"、"分隔，例如"袖口太緊、領口太鬆、縫線外露"，然後AI根據這些單詞去找對應句子最後統整。」「3.如有版號需要更新要改成更新後才能繼續使用」「4.如圖1，他"品名/類型"圖二如果是長褲或是短褲也有自己的跳號表圖三區希望可以新增位置長褲、短褲，跳號表圖四」
- 追問後的決定（AskUserQuestion）：評語＝「AI會先將問題整理成我的檢查筆記寫入(需要有清除此框的按鈕避免拿到勒不需要的資訊要一直刪除)，另外他底下需要增加LIST填問題，然後按下AI產生評語後，會將資訊出現在"注意事項（一行一條）"」；條件跳碼選「支援幾碼後改跳」；長短褲選「辨識後自動切換並提示」。追加：「圖一移動"注意事項（一行一條）"上方，他們算一組的」（檢查筆記＋產樣問題＋AI 產生評語）。
- 1 通知：actions.js askNotify（按 AI 辨識時要權限）／notifyDone（單一辨識與一起辨識每份）；點通知回到那份。設定 notify_done（預設開，輸出區＋「測試通知」）。127.0.0.1 是安全來源可用 Notification（MDN Secure contexts、Notification 頁已查）。
- 2 評語範例：設定 comment_example（總範例，{單號}{品名}{使用者}）、comment_examples [{key,text}]（設定頁「評語範例」區塊，可增刪）；review.issues（產樣問題，「、」分隔，點選簡述加入）；app/remark.py（split_issues、comment_examples）；ai.COMMENT_SCHEMA 多 issues，COMMENT_RULE／COMMENT_EXAMPLE_RULE 放程式裡（舊提示詞也帶）；run_comments：issues 寫回 review.note（AI 沒回 issues 就不動），notice＝評語；改進事項照舊。畫面：comment.js commentAskHtml／bindCommentAsk，放在改進區之後、注意事項正上方。
- 3 強制更新：core.js checkUpdate 改成全畫面（#updBar.updBlock），沒有「稍後」，先關掉開著的 dialog（dialog 在最上層，見雷區索引第八段）；失敗可「再試一次」；查不到新版照常用。以前使用者說「不要自動更新…要詢問」→ 仍不自動下載。
- 4 長褲／短褲：defaults PANTS_GRADE_RULES／SHORTS_GRADE_RULES（照附圖，腰圍劃掉的條件不算、織帶/腰帶拆兩個、短褲膝圍空白不列、手寫 39 1/2 沒做）、SIZE_TYPES 加 pants／shorts（尺碼與代碼同大人）與 match；calc.grade_parts／step_grade（「1（36碼後3/4）」數字尺碼 lo≥36 且 hi>36 改跳；「不跳」＝0；同日改：見下方 XL起）、match_size_type；service.auto_size_type（只從未選／大人換、每份一次 auto_type_done；run_extract 與重讀基本資料後）；設定頁尺碼類型多「品名含這些字時自動用」。
- 行為變更：①評語的注意事項改成照範例寫、AI 會覆寫「我的檢查筆記」②有新版一定要更新 ③大人款品名含長褲／短褲會自動換類型（跳碼表不同）④跳碼「不跳」以前會照字寫入，現在是 =前一碼+0。件數計算沒動；Excel 格位沒動。
- 驗證：tests/test_remark.py 11 項（評語送給 AI 的內容與結果寫回、沒範例照舊、條件跳碼、預設表照附圖、自動換類型只一次、舊設定補類型、空白範本輸出 短褲 =D-1/2／不跳 =D+0／工廠建議、長褲 36→38 =D+3/4）；沙盒 CDP：評語分頁順序（改進區→檢查筆記→產樣問題→注意事項）、點選簡述、清除存檔、通知內容「71-1已經完成圖片辨識，請開始撰寫評語」、評語範例增刪存檔、尺碼類型 5 種、強制更新蓋住畫面且無稍後，頁面無錯誤。手冊 07-comment.jpg 重拍、新增 26-examples.jpg、27-update.jpg；manual／FAQ（新增 3 題）／教學 14、29 步／使用說明已改。
- 其他：盤點重掃（問題 0、循環 0、原始碼 36）；PROGRESS 舊段（12-04～12-07）搬到 docs/PROGRESS-ARCHIVE.md，progress-diff 找不到 0；CLAUDE.md 分層加 remark.py。
- 未做：真 AI 實測評語範例（要花額度）；打包、發佈。
- 同日追加（XL起）：使用者原話「長褲臀圍 如果尺寸有到XL 長褲的XL碼臀圍要改跳3/4" 短褲外長如果有到 XXL XXL要改跳1/4"」（＝表上 36碼＝L、38碼＝XL 的字母對應）。calc 新增「1（XL起3/4）」寫法（grade_parts 回 ("from","XL",…)；step_grade 以尺碼順序判斷，hi 在 XL 或之後就改跳；舊「36碼後」寫法保留，回 ("after",36.0,…)）。預設：長褲 臀圍 1（XL起3/4）、腿圍／膝圍／褲口 1/2（XL起1/4）（同表「36碼後跳1/4」照同樣對應推的，使用者沒明講）；短褲 外長 1/2（XXL起1/4）。測試 test_remark 12 項（S～XXL：長褲臀圍 =D-1、=D+1、=F+3/4、=H+3/4；短褲外長 …=F+1/2、=H+1/4；只到 L 不改跳；數字「36碼後」仍可用）。settings.js 說明、FAQ、manual 已改。全套 243 OK（skipped 6）。先前以為全套卡住，其實只是慢（逐項跑 242 OK、428 秒）。
- 2026-12-15 決定：使用者問「既然他沒有綁本地的東西，代表可以做線上版?」，說明本機綁定處（127.0.0.1、data\ 存資料與金鑰、範本與輸出路徑、os.startfile、updater）與線上版要改的地方後，使用者決定「那本地即可」→ 維持桌面本機版，不做線上版。
- 2026-12-15 打包測試版：使用者「完成就打包我測試，測試完成再發布」→ 版號 1.2.2→1.3.0（app/version.py；test_update／test_filesize OK）→ build.py 完成（dist 原有 data 保留）→ 8797 試跑：版號 1.3.0、尺碼類型 5 種、長褲臀圍 1（XL起3/4）、短褲外長 1/2（XXL起1/4）、comment.js／actions.js 通知／core.js 強制更新／手冊 26、27 圖都在。等使用者測完才發佈（release.py --no-build）。

## 2026-12-15 第五十二段：AI 處理可移到背景、取消再確認、評語也走同一套（1.3.0 測試版重打包，未發佈）
- 使用者原話（附兩張撰寫評語等待畫面截圖，等 47 秒、161 秒）：「撰寫評語跟讀檔都要有一些按鈕 1.移動到背景運作，然後鎖住相關欄位禁填，完成後要提醒。這樣就可以繼續操作，其他位置 2.取消讀取(需要再次提醒，建議移動到背景) 另外為何修改後讀這麼久」
- 查到：撰寫評語原本直接呼叫 Penguin.run（沒有 poll、沒有 onStop）→ 沒有停止鈕、招牌不顯示模型；run_comments 也沒 set_progress。評語只送文字，讀範本既有評語約 3 秒（實測），其餘都是等 AI；使用者那台的紀錄看不到（這台 dist/data 沒有近期評語紀錄），所以慢的確切原因未查明 → 加「AI 回應 N 秒」到處理紀錄與紀錄分頁，下次可直接看。
- 前端：penguin.js 多 onBackground（「⇲ 移到背景」）、停止先問（移到背景／確定取消／繼續等；「停在這裡」不問）、每次 run 自己的計時器（移到背景後下一次可馬上用）。actions.js：aiTask(kind, path, body, {sub, done})、cancelAi、BG／bgStart／renderBg（左下角）／bgLock／bgCancel；撰寫評語改走 aiTask（commentDone 在 comment.js，只換 note／notice／reminders／improve）；辨識、重新辨識、複檢、讀副料單可背景，一起辨識不行。鎖：評語只鎖 .askBox、.reminders、注意事項；其他種類整份鎖＋ save() 不存（bgLockAll）；同一份背景中不能再開 AI、不能輸出。完成：右下角提示（別份時有「開啟」）＋桌面通知（notify_done 設定控制）。示範模式也有兩個鈕（只跳說明）。
- 後端：run_comments 等完 AI 後重讀最新工作再寫評語那幾格（背景期間存的其他欄位不被蓋）；ai._call 記 info["sec"]；ai_note 加「AI 回應 N 秒」；ai_calls 多 sec，紀錄分頁多「AI 回應」欄。
- 驗證：全套 244 OK（skipped 6；新增 test_background_edits_kept_when_comment_lands）；沙盒慢速假 AI（run_slow.py，每次 6 秒）CDP 走查：評語招牌顯示模型、停止→再確認→繼續等／移到背景、評語組鎖住而基本資料可改且背景期間改的工廠保留（畫面與伺服器）、完成通知「71-1 撰寫評語完成，請檢查注意事項」、辨識背景整份鎖且存檔被擋、切到別份不鎖、完成提示有「開啟」、角落取消後解鎖且結果不寫、等待畫面確定取消，頁面無錯誤。手冊 13-loading 重拍、新增 28-bg-ask、29-bg-locked；manual／FAQ（新增 2 題：先做別的事、為什麼跑這麼久）／教學第 7 步／使用說明已改。重打包 1.3.0 並 8797 試跑確認新檔都在。
- 行為變更：停止鈕要按兩下（再確認）；撰寫評語多了停止鈕；評語寫回改成合併式；背景中 dist 前端不存整份鎖住的工作。
- 未做：真 AI 實測；發佈（等使用者測完）。
- 2026-12-15 追加：使用者「我已經使用AI跑過，是可以的。」（真 AI 測過背景／評語）；更新畫面彩蛋，原話：「如有新版本會跳出"偵測到新版，是否更新" 1."否，將無法繼續適用"(灰)、2."是，付費解鎖"(綠色) 選否的話再跳一個"選否依然要付費"，選項是1."否，不可能付費"、2."是，付費解鎖"(綠色) 選否的話再跳一個"沒得選!!!"，然後只有一個選擇"是，付費解鎖"(綠色)"，按下後就直接更新 這只是開玩笑小彩蛋」。core.js checkUpdate 改三段（STAGES；「適用」照語意寫成「使用」），任何「是」都直接走原本 POST /api/update，不收費；下載中訊息加「放心，不用付錢」（同日使用者改成「記得付費，我會盯著你😉」）。CSS updNo 灰、updYes 綠、按否抖一下。手冊 27-update 重拍、manual／FAQ／使用說明改文字並註明是玩笑。沙盒 CDP：三段標題與按鈕、第 3 段無否、按是送出更新 1 次、無錯誤。test_update／test_filesize OK；重打包 1.3.0。等使用者測完發佈。
- 2026-12-15 發佈 v1.2.3（只有彩蛋）：使用者「然後先發布1.2.3版，只更新彩蛋，更新完畢之後關掉畫面，然後開啟後接著更新全版本1.3.0，這樣就會跳彩蛋了」「所以先發布1.2.3就好，中午我說發布全版本再發布最高版」。
  - 沒有 1.2.2 原始碼（非 git、無備份），程式在 exe 裡 → 做法：下載 v1.2.2 發佈 zip，只換 _internal/app/web/core.js、style.css（腳本 scratchpad/make123.py）：checkUpdate 換成彩蛋版＋ const PACK="1.2.3"，最新版是 1.2.3 時不跳（exe 內部版號仍是 1.2.2，否則會一直重複更新），頁首與「目前 v」顯示 1.2.3；CSS 換成全畫面＋彩蛋樣式。
  - 驗證：實跑 1.2.3 包（8796）：/api/state 內部 1.2.2；最新 1.2.3 時不跳、頁首 v1.2.3；最新 1.3.0 時三段彩蛋、按是送出更新、無錯誤。zip 314 檔與 1.2.2 相同，只有 core.js、style.css 不同，不含 data／settings.json 等。
  - 已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.2.3（附件 NET-order-helper-1.2.3.zip），GitHub latest＝1.2.3，updater.latest() 查得到。
  - 待辦：使用者中午說發佈全版本時 → `py -3 release.py 1.3.0 "說明" --no-build`（dist 已是 1.3.0 最新打包，version.py 已是 1.3.0）。1.2.3 的電腦會跳彩蛋；還在 1.2.2 沒開過程式的會直接從 1.2.2 舊畫面更新到 1.3.0（updater 只看 latest）。
- 2026-12-15 追加（併入 1.3.0，未發佈）：使用者「PDF讀取的時候順便把製單的備註寫到"我的檢查筆記裡面，這樣AI生成評語的時候可以一起加入原本備註」。說明：評語原本就有送「通知單備註」給 AI（只是看不到），寫進筆記可先看、可改。remark.remarks_into_note：筆記最上面「【製單備註】＋每條一行」，空一行接使用者筆記；重讀只換這段（到第一個空行），沒備註就拿掉這段。呼叫：run_extract（auto_size_type 後）、reextract_section basic、verify_job。COMMENT_RULE 本來就把「通知單備註裡的做工要求」列為 issues 來源。測試 TestRemarksIntoNote 2 項；全套 246 OK（skipped 6）。筆記標題加「辨識時會放入【製單備註】」；手冊 07-comment 重拍、manual／教學 14／使用說明已改。重打包 1.3.0。
- 2026-12-15 使用者「發布最新版」→ `release.py 1.3.0 "…" --no-build`（dist 為最後一次打包：含背景工作、彩蛋、備註進筆記）。已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.3.0（附件 NET-order-helper-1.3.0.zip，326 檔，不含 data／settings.json／ai_usage.json／model_quota.json，已檢查）；GitHub latest＝1.3.0，updater.latest() 查得到。1.2.3 的電腦開啟會跳彩蛋；還在 1.2.2 的看到舊黃條直接更新到 1.3.0。
- 2026-12-15 使用者看更新畫面截圖回報：「1.無法點"否" 2.不要寫"小彩蛋"」。②已用 gh 把 v1.3.0 Release 說明最後一行「有新版一定要更新（小彩蛋）」改成「有新版一定要更新」（畫面即時讀 Release 內文，不用重打包）。①CDP 實點（真滑鼠事件）目前版與 v1.2.3 包的畫面檔：否→「選否依然要付費」→「沒得選!!!」都正常，重現不出來，程式未改，已問使用者是「點了沒反應」還是「希望否不能點」。FAQ（help.js:68）、manual.html:343、使用說明.txt:24 仍寫「彩蛋：付費解鎖是開玩笑的…」，已問要不要一併拿掉（拿掉要重打包發佈）。
- 2026-12-15 使用者「可以先打包，之後再一起做發布」：FAQ（help.js）、manual.html、使用說明.txt 拿掉「（彩蛋：「付費解鎖」是開玩笑的，更新免費；按「否」會再問兩次，最後只剩「是」）」；之後又找到 manual 27-update 圖說「灰色「否」只會換一句話再問…（不收費）」一併改掉。「無法點否」使用者還沒回答是哪個意思，程式未改。

## 2026-12-15 第五十二段：AI 逾時不重試、背景工作「開啟」、副料圖片路徑、評語自主學習（版號 1.3.1，待打包、待發佈）
- 使用者原話：「1.沒有寫設定的預設評語就會跑很久嗎，已經跑6分鐘了，我寫完只跑30秒，如果是跟設定有關的話當沒資料就預設空的。」「2.兩份一起讀取會更久嗎?應該是兩通道非同步吧?剛剛一份讀取PDF，另一個寫評語，跑了1200秒還沒完成」「3.圖一我剛剛已經讀2百秒才縮小，但是他重新計算，另外無法按下開啟，所以現在無法使用」「4.設定區新增功能區塊"副料資料圖片路徑"，設置路徑然後去讀取該路徑下方讀取到相同檔名圖片，如圖二"F002"就去找，然後副檔名可以設置，PNG/JPG等皆可{可以新增副檔名}，然後可以新增路徑區塊，例如可能價格卡是一個資料夾，主標又是另一個資料夾，這樣就設定新增一個路徑，然後選標題"價格卡"設定該路徑 D/ABC/價格卡"以此類推，這樣當他看到價格卡是讀取到F002就會直接去D/ABC/價格卡/F002.jpg拿出來，然後前端可以雙擊放大確認是否有錯，錯誤可以刪改。沒設定的話就預設留空。」「5.我的檢查筆記（給 AI 參考，辨識時會放入【製單備註】，也會存進彙總 CSV），這部分是有何功能，應該只有AI評語(注意事項)撰寫時讀取使用，還有PDF解析後看到的備註資料」「6.評語自主學習區應該把遇到的狀況可以自動新增到設定檔(此功能預設關閉，因為會使用流量)如果開啟的話可以填寫要使用哪個API或是模型，開啟後預設就是先使用原本在用的APIKEY」
- 1／2 根因（查打包版 data\jobs 兩份 71-12217）：AI 回應只有 159／292 秒，整個流程卻 13～15 分鐘；ai._call 把逾時（ReadTimeout 等）算「忙碌」→ 同一模型重試 3 次、每次最多 AI_TIMEOUT 600 秒。沒填評語範例只是少送一段，不會變慢；兩份是平行跑（伺服器沒有全域鎖）。google-genai 3.6.1 retry_options 沒給＝不重試（已讀原始碼）。
  - 改：ai.TIMEOUT_MARKERS／_is_timeout／_kind 新增 "timeout"（不重試、直接換下一個）；AI_TOTAL＝900 秒（自訂）整串超過就不再開始新的呼叫；跳過原因附「等了 N 秒」（≥5 秒才寫）。測試 test_timeout 4 項。
- 3：penguin.run 多 t0 參數、onBackground(p, t0)；bgStart 用按下 AI 的時間；左下角「開啟」＝ bgShow（打開那一份、叫回等待畫面、秒數接續；停止＝取消、移到背景＝縮回）；鎖住提示多「看進度」。以前「開啟」在已開著那一份時什麼都不做。
- 4：app/accimg.py（names 拿掉括號說明再找、擋路徑字元；exts；attach：auto 圖標 for／src，值改了換掉、空白拿掉、使用者移除記 acc_img_miss 不再放回、找不到同值不重複寫紀錄、force 重找）；service.gloss_finish 最後呼叫（辨識、重讀、複檢、讀副料單共用）；server /acclookup；設定 acc_img_exts（預設 png,jpg,jpeg）、acc_img_dirs（匯出區「副料」）；defaults.ACC_IMG_KEYS（洗標無圖）。畫面：comment.js「🔍 依路徑找圖片」（有設定才出現）、改值離開欄位就找、雙擊放大 zoomImg（Esc／點一下關）、「依路徑：F002」標籤。
- 5：標題改「我的檢查筆記（只在「AI 產生評語」時給 AI 參考；PDF 辨識讀到的通知單備註會自動放在最上面【製單備註】）」。查過：AI 辨識本來就不讀這一格；仍存進彙總 CSV「審核備註」（沒拿掉，回報時說明）。
- 6：app/learn.py：輸出 Excel 後（server export → learn.start 背景執行緒）從定稿的注意事項整理評語範例沒有的狀況（ai.learn_examples，只送文字），merge 去重（簡述去空白不分大小寫）、最多 5 組、同一份注意事項不重學（job["learned"]）；設定 learn_enabled（預設關）、learn_mode same／custom、learn_ai（CUSTOM_AI，金鑰空白＝主要設定的金鑰）；用量種類「評語自主學習」。選在輸出時學：剛產生時只會學到 AI 自己的句子（自己的判斷，回報時說明）。
  - 全套測試時抓到：learn 只設 _TL.run，同執行緒留著上一輪 _TL.job → 被當成「已停止」。改成進出設定並還原 run／job（try/finally），加回歸測試。
- 設定頁新檔 app/web/setmore.js（副料資料圖片路徑、評語自主學習），index.html 與 test_filesize MAIN_ORDER 已加；CLAUDE.md 檔案地圖與分層已改。
- 手冊：07-comment、24-acc、29-bg-locked 重拍，新增 30-accimg、31-learn；manual／FAQ（新增 2 題）／教學 14／使用說明已改。
- 行為變更：①逾時不再同一模型重試、整串 15 分鐘上限 ②「開啟」叫回等待畫面 ③AI 讀完會依路徑帶副料圖（沒設定＝不變）。Excel 格位、件數計算沒動。
- 驗證：全套 263 OK（skipped 6）；新 tests/test_accimg_learn.py 14 項；沙盒 CDP（scratchpad/sbx_ui.py，假 AI）24/24：設定新區塊存檔、F002 找圖、雙擊放大、改值換圖、找不到提示、移除不放回、筆記標題、背景秒數接續、開啟叫回、完成寫入、無 JS 錯誤。
- 版號 app/version.py 改 1.3.1（1.3.0 已發佈，release.py --no-build 用現成 dist）。
- 已打包 1.3.1（使用者「已關閉，先打包不發布」）：dist 保留原本 data；打包版 8795 實跑：版號 1.3.1、learn_enabled 預設 False、副檔名預設 png,jpg,jpeg、setmore.js 200；help.js／manual.html／使用說明.txt 無「彩蛋：」「不收費」。
- 「無法點否」使用者答：「按了「否」沒反應，但這點沒關係，先不動」→ 不改（沙盒兩版都重現不出來）。
- ⚠ 誤發佈事故（2026-12-15 16:35）：更新 PROGRESS 時把含反引號的發佈指令放在 bash 雙引號裡，bash 執行了 release.py 1.3.1 "說明" --no-build → GitHub v1.3.1 變 Latest（說明只有「說明」兩字，附件 NET-order-helper-1.3.1.zip＝剛打包的 dist）。約 1 分鐘內發現，已 gh release edit --draft=true：updater.latest() 回到 1.3.0（已驗證）。那一分鐘內開程式並按「是」的電腦會更新到 1.3.1（這版已測過）。教訓：含反引號／指令的文字不可放進 bash 雙引號，改用檔案腳本。
- 正式發佈時：把草稿改回發佈並換說明（gh release edit v1.3.1 --draft=false --notes-file …），或刪掉草稿與 tag 後重跑 release.py。
- 未做：發佈（使用者說之後一起）；真 AI 實測學習與逾時（要花額度）。
- 2026-12-15 使用者「把他的區塊移動到這下面」（附圖：副料資料圖片路徑）→ 設定頁「副料範本」移到「副料資料圖片路徑」正下方；評語自主學習移到評語範例正下方（setmore.js 拆成 learnSettingsHtml／accImgSettingsHtml）。沙盒：順序正確、範本清單載入、走查 24/24、test_filesize OK。dist 尚未重打包（使用者程式開著），打包時要再跑 build.py。
- 2026-12-15 使用者看副料欄位下拉（價格卡／主標／特殊掛卡）：「應該要增加可以新增自填」→ 問了三種讀法，使用者選「加入洗標」。defaults.ACC_IMG_KEYS 加 wash_label；TEMPLATE_MAP 洗標 img＝A49（範本 A48 洗標文字、下面空白）；excel_acc：img 空白＝文字下一列（舊設定存的範本對照洗標 img 是空白，也放得下）；comment.js 洗標有圖片框；setmore.js 下拉加洗標；manual／FAQ／使用說明「價格卡、主標、特殊掛卡、洗標」。行為變更：洗標可放圖並輸出到 Excel（A49 起）；其他三項位置不變。test_acc 新增 2 項（A49、舊設定 img 空白）；全套 265 OK（skipped 6）；沙盒 26/26。dist 仍待重打包（使用者程式開著）。
- 2026-12-15 使用者「我一次開兩個檔案，開啟畫面時然後點擊另一個正在跑得開啟，會變成這樣一直閃爍」：等待畫面只有一個，叫回 A 時左下角 B 的「開啟」浮在上面（z-index 58＞55），按下去兩次 run 的輪詢輪流寫同一畫面，A 也卡在 fg 從清單消失。修：penguin.js mine() 守住舊一次的輪詢與秒數、release()（可移到背景就先移）；actions.js bgShow 先 Penguin.release()，一起辨識不能移就提示。沙盒 sbx_two.py 10/10（切到 B 秒數只往上、A 回清單、兩份都完成）；sbx_ui 26/26；test_filesize OK。
- 2026-12-15 使用者「修改完成後就打包，我已經關閉了」→ 重打包 1.3.1（含區塊移動、洗標圖片、背景切換修正），打包版 8795 實跑版號 1.3.1。GitHub v1.3.1 仍是草稿、Latest＝1.3.0（未發佈）。

## 2026-12-17 第五十三段：全功能測試＋發佈 v1.3.1
- 使用者原話：「全功能測試，測試完畢後發布最新版」
- 測試：全套 265 OK（skipped 6，251 秒）；沙盒 CDP 走查 sbx_ui 26/26、sbx_two 10/10、sbx_move 截圖正常（只寫暫存區，手冊未動）；打包版 1.3.1 實跑 8795：版號 1.3.1、learn_enabled 預設 False、副檔名 png,jpg,jpeg、index 引用的 13 個前端檔 200、手冊 35 張圖全可載入；dist 內 51 個網頁／手冊檔與原始碼逐位元相同，打包（12-15 17:06）後原始碼沒改過。
- 發佈：原 v1.3.1 草稿的附件是 16:35 誤發時的舊打包 → 用 release.make_zip 重壓目前 dist（331 檔、無 data/），gh release upload --clobber、換正式說明、--draft=false --latest。GitHub Latest＝1.3.1，updater.latest() 回 1.3.1，下載附件與本機 zip 位元相同。https://github.com/OMG8787/NET-order-helper/releases/tag/v1.3.1
- 未做：真 AI 實測評語自主學習與逾時換模型（要花額度）。

## 2026-12-18 第五十四段：預估表「目前」跳到順位 4、每格都 0 份（已診斷，未改）
- 使用者原話（附設定頁用量截圖）：「今天第一次使用，為何直接換到順位四?應該每日更新吧，為何預估都只能做0份，是有那裡沒處理到嗎」
- 截圖數據（使用者那台，不是這台 dist/data）：3.8-flash 推算上限 2 次／14,882 tokens（1 筆）、金鑰1 今天已用 5 次；3.5-flash-lite 不知道；4-hydrogen 推算 4 次／64,503（5 筆）；每份平均 61,727 tokens、4.62 次。
- 診斷：①實際呼叫只跳過被 429 標記的金鑰（ai.py _call 的 until>now），不會照預估跳；「4（目前）」只是 usage_forecast 取第一格 est≠0（usage.py:135），1～3 格都估 0 所以標到 4。②est＝min(tokens 剩÷每份 tokens, 次數剩÷每份次數)：2÷4.62、4÷4.62 都 <1 → 0。③learned_limits 取平均，一筆被別台電腦／別的程式先用掉而偏低的紀錄（2 次）就拉低；金鑰1 今天成功用 5 次＞推算 2，證明推算錯。④Gemini 每日重置＝美西午夜＝台灣 16:00，昨天 16:00 後的用量算「今天」。
- 待改（下一輪）：a. learned_limits 改取紀錄最大值，且不低於任一金鑰單日成功用量（days 紀錄的 max requests／tokens）；b. usage_forecast 的 current 改成第一個未被 429 標記的格子（與 _call 一致）；c. 不到 1 份時顯示「不到 1 份（還可呼叫 N 次）」（前端在 settings.js／core.js renderQuota）。改完補 tests、重打包；版號 1.3.2。
- 另：hook 要求的盤點重掃（project-scan --check、索引後改過 41 檔）尚未做（5 小時用量 80% 收尾）。
- 2026-12-18 補充：使用者「這是其他電腦用戶的回應，不是我電腦」→ 截圖是另一台電腦。多台電腦共用同組金鑰時，每台 ai_usage.json 只記本機用量、Google 額度合併算 → 撞上限時記到的次數偏低（推算 2 次的來源），剩餘也必然高估。待改 a 照舊（取最大值＋不低於單日成功用量），另加 d. 畫面註明「多台電腦共用金鑰時，剩餘只算本機用量」。已回答使用者：讀檔功能正常，只有預估顯示錯。
- 2026-12-18 使用者「好，照這三點修改修完打包後發布」＋中途追加：「我希望增加一個功能，更新完畢後需要跳通知說更新完畢，接著將畫面移動到設定區，讓使用者一一確認，不然常常有使用者都不看新設定或是功能是否正確就開始使用，需要先導覽讓使用者知道如何設定跟使用，完成後一起發布」
  - 預估修正：usage.learned_limits 改取最大值＋daily 不低於 days 紀錄中同模型任一金鑰單日最多 requests／total；usage_forecast current＝第一個未被 429 標記的格子、slots 多 left（剩餘次數）；core.js runsText（不到 1 份（還可呼叫 N 次））用於設定頁用量表、預估表、右下角提示；設定頁說明加「多台電腦共用金鑰只算本機用量」。測試：test_verify 改平均→最大（5／6000）、新增 test_learned_not_below_day_used、forecast 加 est 0 仍是目前。
  - 更新後導覽：settings.seen_version；server POST /api/seen-version；help.js WHATS_NEW（ver,sel,sec,title,text；每版新增項目加這裡）＋whatsNewSteps＋checkWhatsNew（沒 seen_version：有金鑰＝從 1.3.0 後算，沒金鑰＝新安裝直接記）；tour.js start 多 must（隱藏結束教學、Esc 不關）／next（按鈕字）；app.js loadState 後呼叫、有跳就不開小助手；core.js S.version。手冊新增 32-whatsnew.jpg 與一節、FAQ「新版怎麼更新」、使用說明已改。
  - 行為變更：開程式版號變新會先跳必做導覽（不能跳過）；推算上限由平均改最大值。Excel 格位、件數計算沒動。
  - 驗證：全套 266 OK（skipped 6）；沙盒 scratchpad/sbx_news.py 23/23（更新完畢標題、無結束鈕、Esc 關不掉、6 項逐一在設定頁框到、確認完才記版號、設定頁關閉、重開不跳、新安裝不跳且記版號、不到 1 份顯示、無 JS 錯誤）；打包 1.3.2 實跑 8795：版號 1.3.2、新檔都在、手冊 36 圖可載、web 檔與原始碼相同。
  - 已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.3.2（333 檔、無 data/），Latest＝1.3.2，updater.latest() 回 1.3.2（剛發佈時 API 延遲約 20 秒回舊版）。
  - 未做：盤點重掃（hook 要求，用量收尾）；真 AI 實測。
- 2026-12-18 使用者「把盤點重掃做完」：project-scan 重掃（索引後改過 41 檔）→ 問題 0 項、循環 0 組、原始碼 39 檔，未達重整門檻、不問重整（refactorDecision 維持未設）。docs/ARCHITECTURE.md 補 accimg.py、learn.py（背景）、remark.py、前端 9 檔順序、更新後導覽流程、ai 逾時／只跳 429、usage 推算取最大、release zip 排除整個 data、全域狀態 service._TL／前端 S、BG。docs/PROJECT-ISSUES.md 第 3 項加 12-18：service.py 772 行（離 800 剩 28 行，下次在 service.py 加功能前先拆 gloss_* 或複檢到新檔）。test_gate（循環閘門）OK。

## 2026-12-22 第五十五段：副料圖片資料夾改成用選的＋即時檢查＋子資料夾（1.3.3 已打包，未發佈）
- 使用者原話（附設定頁「副料資料圖片路徑」截圖，兩列都是 \\192.168.3.247\公檔\主標&價卡）：「這位置是要雲上嗎，還是本機也可以，還是我可以點擊修改後，可以手動選擇資料夾、檔案，這樣電腦直接幫我判定路徑，因為現在是有大問題，使用者不會使用導致無法卻調整路徑，一直抓不到，他不會打」
- 回答：是檔案路徑，本機或網路芳鄰（UNC）都可，只要那台電腦檔案總管打得開；不是雲端網址。
- 改：新檔 app/pickdlg.py（tkinter askdirectory／askopenfilename，隱藏 Tk＋topmost、一次一個鎖）；server POST /api/acc-dir/pick（kind folder／image；image 回 dir＋ext）、/api/acc-dir/check；accimg.check_dir（✔ 張數含子資料夾、✘ 打不開／是檔案／沒有該副檔名／等 8 秒沒回應）、find 第一層找不到再找子資料夾（SUB_DEPTH 2、最多 300 個）、_is_dir 逾時 DIR_TIMEOUT 8 秒（連不到的網路主機 Windows 會卡；找圖跳過該資料夾）；setmore.js 每列「📁 選擇資料夾…」「🖼 選一張圖片…」（選圖自動補副檔名）、.aidStat 即時結果（開設定頁、改路徑、改副檔名時檢查）；說明文字。WHATS_NEW 加 1.3.3 項；手冊 30-accimg.jpg 重拍（範例路徑 D:\ABC，避免露出使用者資料夾）＋兩處說明、FAQ、使用說明；CLAUDE.md 分層加 pickdlg.py；版號 1.3.3。
- 行為變更：找圖多找兩層子資料夾（第一層優先）；沒回應的網路資料夾最多等 8 秒就跳過。Excel 格位、件數計算沒動。
- 驗證：全套 269 OK（skipped 6；新增子資料夾、check_dir 訊息、慢網路逾時 3 項）；沙盒 scratchpad/sbx_aid.py 14/14（假選擇視窗：按鈕、✔／✘、選圖帶資料夾＋webp、選資料夾、已修改、手打錯路徑 ✘、無 JS 錯誤）；舊 sbx_ui 要加 seen_version（不然更新導覽蓋住畫面）→ sbx_ui2 26/26；實測非主執行緒開視窗、WM_CLOSE 取消回空字串；打包 1.3.3 實跑：版號、check 回 37 張、打包版能叫出選資料夾視窗（tkinter 有打包）、web 檔與原始碼相同。
- 未做：發佈（等使用者說）；在使用者公司網路實測 \\192.168.3.247。

## 2026-12-22 第五十六段：圖片擷取／大小（所有圖片）、改進區逐行顏色（併入 1.3.3，已打包，未發佈）
- 使用者原話（附裁切畫面截圖，白框把手＋「771 x 1300」）：「產樣照片那邊可以新增一個擷取照片的功能嗎 有時候 照片拍得太遠 我想要擷取小一點 把旁邊的擷掉一點 就是只要使用圖片都要可以修改或是後製，擷取功能如圖，希望還有調整大小等 改進事項的文字可以有不同顏色嗎哈哈哈 就是可能我這一行要紅色 這一行 黑色 以上需要修正，使用者反映」
- 編輯器 imgedit.js：工具「✂ 擷取／大小」（白框＋8 把手、移動／調整、比例 自由／原比例／1:1／3:4／4:3、「整張」、三等分線、下方尺寸「W x H → 輸出」）、「大小」滑桿 10～100%；open(src, marks, {crop, scale, tool}) → {marks, crop, scale, blob}；paint 多 ox／oy；永遠從原圖重做。
- 共用 comment.js editJobImage(cur, "photo"|"block", tool)：review.img_edits[編輯後檔名]＝{src 原圖, marks, crop, scale}；全部拿掉＝用回原圖；照片走 /photo（伺服器加在最後，畫面換回原位置）。按鈕：產樣照片「✂ 擷取／編輯」（預設擷取工具）、副料圖片「✎ 編輯」、圖文說明「✎ 編輯圖片」；改進區沿用 src／marks 再加 crop／scale，按鈕「✎ 編輯圖片（擷取、標註）」。
- 逐行顏色：改進區 line_colors＝{行文字: red／black／blue}（圖說明＋整區說明的每一行），文字框下列出每行＋紅黑藍鈕（只重畫該區、不搶游標）；xlhelp._place_item 多 line_color、excel_fill 依 line_colors 寫每格字色，沒選＝整區 color。
- 同根因修正：service.add_photo 檔名「張數+1_檔名」在移除照片後可能與現有照片同名而覆蓋 → 存在就加 _2、_3。
- 文件：手冊 33-crop.jpg（示意裙子照片）、34-linecolors.jpg 與說明、FAQ 新增 2 題、教學 14、使用說明；WHATS_NEW 加 1.3.3 一項並依版號排序。
- 行為變更：照片／副料／圖文說明編輯後 Excel 用編輯後的圖；改進區文字可逐行不同色。Excel 格位、件數計算沒動。
- 驗證：全套 271 OK（skipped 6；新增 test_line_colors_per_line、test_add_photo_never_overwrites）；沙盒 sbx_crop 29/29（真滑鼠拖曳擷取、輸出尺寸＝範圍×50%、只剩擷取那半的顏色、重開保留、整張還原、1:1 正方形、擷取＋標記、伺服器存檔、圖文說明／改進區／副料擷取、取消不改、逐行顏色記錄＋預覽色＋不搶游標＋伺服器存檔、無 JS 錯誤）；回歸 sbx_news 23、sbx_aid 14、sbx_ui2 26、sbx_two2 10 全過；打包 1.3.3 實跑：版號、新功能、手冊 38 圖、web 與原始碼相同。
- 未做：發佈（等使用者說）。

## 2026-12-22 第五十七段：「本次更新導覽」按鈕＋發佈 v1.3.3
- 使用者原話：「發布前，我希望增加一個，常常誘人直接把導覽快速點完，現在我希望可以增加一個按紐"本次更新導覽"，重新看一次」；問「然後文字現在可以依照某段顏色作改色了嗎 原本只能整區都同一樣顏色」（附 1.3.2 畫面）→ 答：1.3.3 可逐行選色，同一行內部分文字變色還不行（要再加）；「都改好測試完畢後就發布新版」。
- 改：server /api/seen-version 收 {from} 存 seen_from；checkWhatsNew 確認完記 seen_from；help.js replayWhatsNew（從 seen_from 之後列出，沒有＝只列這一版；不是必做、可結束、不改 seen_version）、whatsNewSteps 多 replay 參數；按鈕：操作小助手 #btnWhatsNew、首頁 #btnWhatsNew2（app.js 綁定）。手冊、FAQ、使用說明已改。
- 驗證：sbx_news 36/36 連跑兩次（seen_from＝1.3.0、重看 10 步同第一次、可結束、帶到設定頁框出、不改版號、小助手也能開、沒紀錄只列這版）；回歸 sbx_aid 14、sbx_ui2 26、sbx_two2 10、sbx_crop 29；全套 271 OK（skipped 6）；打包 1.3.3 實跑：版號、首頁鈕、新功能、手冊 38 圖、web 與原始碼相同。
- 已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.3.3（含第五十五～五十七段：副料資料夾選擇與檢查、圖片擷取／大小、逐行顏色、照片同名修正、本次更新導覽）；Latest＝1.3.3，updater.latest() 回 1.3.3（約 45 秒延遲）。zip 1287 檔（比 1.3.2 多 955：tkinter 的 _tcl_data／_tk_data／dll，另有 lxml、click 少量），無 data／設定檔。
- 未做：同一行內部分文字變色（使用者若要再做，Excel 可用 openpyxl CellRichText）；在使用者公司網路實測 \\192.168.3.247 選資料夾。

## 2026-12-22 第五十八段：同一行部分文字變色＋完整驗證與改進（1.3.4）
- 使用者原話：「直接發布1.3.4最新版」（我指出內容會和 1.3.3 相同）→「請幫我完成某段文字可修改顏色的功能完成後再發布1.3.4」→「完成了嗎?」→「為何這次這麼久，請完整驗證功能並且改進優化」
- 部分變色：改進區 line_segs＝{行文字: [[起, 迄, 顏色]]}（位置以去頭尾空白後的行計）；在逐行列表反白一段字再按紅黑藍＝只改那段，沒反白＝整行（並清掉該行分段），↺ 清掉該行分段；Excel 用 openpyxl CellRichText／TextBlock／InlineFont 寫（excel_fill.line_runs 合併同色段，xlhelp._place_item 多 line_runs）；WHATS_NEW 1.3.4 項、手冊 34-linecolors.jpg 重拍、FAQ、使用說明。
- 改進（完整驗證時找到）：①編輯透明 PNG 輸出 jpg 時透明處變黑 → 輸出先鋪白底（imgedit.js paint bg）；②產樣照片編輯完原本走延遲存檔，關掉太快會沒存到 → 改立即 save；③改了某行文字後舊的 line_segs 留著變垃圾 → relc 時刪掉已不存在的行。
- 為何慢：全套單元測試和走查同時跑（534 秒，單獨 170 秒）；走查一支一支跑；sbx_crop 連 Edge /json 沒設逾時又輸出被緩衝，看起來卡死。處理：走查搬到 tests/ui/（ui_whatsnew、ui_accdir、ui_acc、ui_background、ui_imgedit）＋ run_ui.py 同時跑、每支 300 秒上限、重試一次、加逾時；另發現兩個走查本身的坑並修好：無頭 Edge 會多開擴充功能（Mailsuite）歡迎頁 → 加 --disable-extensions、只抓 127.0.0.1 分頁、Page.bringToFront（背景分頁截圖會卡住）；逾時中斷留下的無頭 Edge 佔住除錯埠 → run_ui 開跑前後清掉 --headless=new＋93xx 埠的 Edge。CLAUDE.md 測試指令補走查。
- 行為變更：Excel 改進區同一格可多色（rich text）；編輯過的透明圖片透明處輸出白色。Excel 格位、件數計算沒動。
- 驗證：tests/ui/run_ui.py 5 支全過 126/126（52 秒；含透明變白、照片立即存好只有 1 張、改字自動清分段、真滑鼠反白「袖口」變黑、↺、第二段、整行清除）；全套 273 OK（skipped 6，170 秒；新增 test_line_segments_rich_text、test_line_runs_function）。
- 盤點重掃（索引後改過 33 檔）：問題 0 項、循環 0 組、原始碼 40 檔（多 pickdlg.py），未達重整門檻；service.py 776 行仍是最接近 800 的檔（PROJECT-ISSUES 第 3 項）。
- 已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.3.4（zip 1287 檔、無 data／設定檔）；Latest＝1.3.4，updater.latest() 回 1.3.4。打包版實跑 8795：版號 1.3.4、54 個網頁檔（含 34 張手冊圖）與原始碼逐位元組相同。發佈說明要用「・」純文字（程式內更新提示直接顯示原文，markdown 符號會露出來）。
- 未做：真 AI 實測；在使用者公司網路實測 \\192.168.3.247 選資料夾。

## 2026-12-22 第五十九段：副料依路徑找圖對不到檔名（設定頁說找得到、找圖卻說找不到）（未發佈）
- 使用者原話（附副料畫面：價格卡 F002、主標「吊折標 CL-283/CL-293」都跳「在設定的資料夾找不到圖片」；設定頁三列都 ✔ 找得到 64 張／21 張，例 CL-01、N-701-A18(棉麻素材)）：「明明這邊設定說找的到」；再附 \\192.168.3.247\公檔\主標&價卡\女裝 檔案總管截圖（檔名 CL-281平標、CL-282、CL-283吊摺標、CL-284吊摺標、CL-285…CL-292）。
- 根因：設定頁只檢查資料夾打得開、有幾張圖；找圖只認「整格值＝檔名」：①值含「/」被當路徑字元整個不找，也不會拆出 CL-283、CL-293；②檔名說明直接接在編號後（CL-283吊摺標），而且值寫「吊折標」、檔名寫「吊摺標」，完全同名永遠對不到。
- 改 accimg.py：codes() 拆出有數字的編號（/ ， ; 、 空白 ＋ & 分開，括號說明、#色號不算）；norm() 全形轉半形、各種破折號當 -、去空白、不分大小寫；_code_part() 檔名開頭連續英數字與 - 當編號（CL-2830 不會當 CL-283）；每個資料夾列一次做索引（_INDEX，只在同一次 attach／find 內共用，剛放進的圖馬上找得到）；find_all()：整格找得到＝1 張，否則每個編號各 1 張；找不到時 similar() 列出最多 3 個相近檔名寫進提示。comment.js「依路徑：」改顯示找到的檔名（兩張時才分得出）。說明文字改：setmore.js、manual.html 2 處、help.js FAQ、使用說明.txt；手冊 30-accimg.jpg 重拍（D:\ABC 範例路徑）。
- 行為變更：主標這類一格多個編號會自動放多張圖；檔名有說明也會被找到。Excel 格位、件數計算沒動。
- 驗證：新增 test_names_with_notes_and_multi_codes（照使用者截圖檔名：F002(女裝價卡).PNG、CL－283吊摺標.jpg、子資料夾 cl-293_1.png、干擾檔 CL-2830.png）；全套 274 OK（skipped 6）；tests/ui/run_ui.py 全過（ui_acc 26 預期改成檔名、ui_accdir 14、ui_background 10、ui_imgedit 40、ui_whatsnew 36）。這台連不到 \\192.168.3.247，沒在真實公檔實測。
- 待確認：截圖裡價格卡的資料夾設成「主標&價卡\女裝」（例 CL-01，是主標的圖），F002 可能根本不在那裡；新版找不到時會列相近檔名，可看出是否設錯資料夾。
- 使用者「打包」：版號改 1.3.5、WHATS_NEW 加 1.3.5 項（副料依路徑找圖，框設定頁 acc_img）；ui_whatsnew 36/36；打包完成，打包版實跑 8795：版號 1.3.5、54 個網頁檔與原始碼相同。使用者「發布」→ 已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.3.5（zip 1287 檔、無 data／設定檔）；Latest＝1.3.5，updater.latest() 回 1.3.5、說明為「・」純文字。待使用者在公司電腦按「依路徑找圖片」實測 F002、CL-283/CL-293。
- 使用者問「如果該路徑就是沒有那張圖會報錯嗎 CL-283、CL-293 如果只有一張呢」：整格都沒有＝不放圖、不出錯，紅色提示一次（含相近檔名），同值不重複提示；只找到一部分原本只放找到的、不提缺的 → 修：find_all 回 (找到的, 沒找到的編號)，attach 提示「CL-293 在設定的資料夾找不到圖片（檔名相近的：…）」（含「找不到」→ 畫面紅色 toast 10 秒）。測試 test_names_with_notes_and_multi_codes 補兩段；test_accimg_learn 19 OK、ui_acc 26、ui_accdir 14。未打包、未發佈（1.3.5 已發佈的版本沒有這個提示）。

## 2026-12-22 第六十段：副料找圖完整檢查＋發佈 v1.3.6
- 使用者原話：「請完整檢查BUG」「這段功能太多bug，ru04t86」（注音鍵盤＝檢查）「檢查相同名稱2張檢查少一張，檢查都缺」「鍵測完成後發布」「完成後commit後push最新版」「詳細檢查全功能」
- 找到並修（accimg.py）：①連不到的網路資料夾 find_all 與 similar 各等一次、每欄各等 → _is_dir 結果在同一次找圖內快取（_INDEX，attach／find／check_dir 開頭清掉）；②連不到時說成「找不到圖片」→ 所有設定資料夾都連不到時提示「設定的資料夾連不到（…）」；③網路芳鄰每個檔另外 stat、子資料夾每次重列 → os.scandir＋_subdirs 快取；④複製到工作資料夾檔名加序號避免同名互蓋。
- 新測試 test_user_cases_same_name_one_missing_all_missing：同編號兩張（完全同名優先、第一層優先、兩子資料夾同名用排前面）、值重複同編號只放一張、少一張提示缺的、補圖後 force 兩張都有、都缺不放圖只提示一次、連不到 3 欄每資料夾只問一次。
- run_ui.py：第一次有 FAIL 也重試，並印出第一次失敗的項目（之前只有沒結果才重試、看不到第一次為什麼）。
- 驗證：全套 275 OK（skipped 6）；走查 5 支 126/126 連三輪（ui_imgedit 一次重試後過：第一次沒結果，單跑連 3 次、同時跑連 2 輪都第一次就過，判斷為忙碌時 Edge 起太慢）；打包 1.3.6 實跑 8795：版號、54 網頁檔相同、/api/acc-dir/check 正常。
- 已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.3.6（zip 1287 檔、無 data）；updater.latest() 回 1.3.6（約 85 秒延遲）。
- 使用者選「公開全推」：git init 接 origin/main（README）後 commit e00976d（127 檔；.gitignore 排除 data/ dist/ build/ output/ *.zip 反饋/ __pycache__/ .claude/ ~$*；掃過無真金鑰）正常 push（非強制）。之後改完照一般 git 流程 commit＋push。

## 2026-12-24 第六十一段：v1.3.7 暫時關閉程式＋沒更新就上鎖＋每 5 分鐘查新版
- 使用者原話：「我打算先關閉程式，發布1.3.7版，畫面全黑，顯示通知"功能暫時關閉，待更新後再次開啟"」「請確實上鎖，不要那種開啟開發工具把遮這關掉就可以用」「那之後的必須更新也要做相同的，沒更新就不能使用」「"必須更新"此功能我希望5分鐘掃一次…最多延遲五分鐘」「完成後commit後push最新版」。
- **解鎖方式**：app/version.py 的 CLOSED 改成空字串 ""，再發佈新版（只改版號不清 CLOSED，新版還是鎖著）。
- 鎖在 server.py `_locked`（exe 內的 Python，不靠畫面）：關閉中只放行首頁、靜態檔、/api/update，其他回 503；首頁只送全黑遮罩、不送操作畫面。查到新版還沒更新＝同樣上鎖，只另外放行已開啟工作的自動存檔、看進度、停止。
- 關閉中開程式不刪過期工作紀錄（main.py）；解鎖後第一次開啟會照保留天數（預設 7 天）刪，關很久的話解鎖前要先跟使用者確認。
- updater.py：每 270 秒看 releases/latest 網址轉到哪個 tag（不走 API；API 沒登入每個 IP 每小時 60 次，多台共用會超過），畫面每 15 秒問本機一次；有新版才用 API 拿說明，API 不能用就用固定檔名組 zip 網址（檔名改了 release.py 要一起改）。
- 順手修（原本就有）：要求還沒收完內容就回覆，Windows 會斷線（WinError 10053）→ `_route` 一進來先收完。
- 行為變更：使用中會突然跳更新畫面；設定頁沒按儲存的修改會不見、沒輸出的要更新後才能輸出。AI 辨識、件數計算、Excel 輸出沒動。
- 擋不住的：1.3.6 以前的更新畫面只是網頁遮罩、只在開啟時查一次；離線查不到新版照常可用（1.3.7 本身的關閉離線也有效）；GitHub 公開，舊版 zip 與原始碼仍可下載。
- 驗證：單元測試 281 OK（skipped 6）；走查 6 支全過（新增 ui_closed 17 項）；打包版實跑 8795：首頁只有遮罩、/api/state、設定匯出、上傳都回 503，網頁檔與原始碼相同。沒實測：真的從 1.3.6 按更新到 1.3.7、使用中 5 分鐘內跳出（只用模擬新版測）。
- 已發佈 https://github.com/OMG8787/NET-order-helper/releases/tag/v1.3.7（commit ee8ff35，zip 無 data／設定檔）；updater.latest_tag() 發佈後約 25 秒回 1.3.7。
