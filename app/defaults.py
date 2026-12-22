"""預設設定。數值來源：使用者提供的 71-37-353_製單產樣尺寸表.xlsx（標「範例」），其餘為程式自訂（標「自訂」）。"""
import copy
from pathlib import Path

PROMPT_DIR = Path(__file__).parent / "prompts"

# 跳碼值（範例：尺寸表工作表 B/F/H 欄公式）
GRADE_RULES = {
    "胸圍": "1", "下擺": "1", "腰圍": "1", "臀圍": "1",
    "肩寬": "1/2", "袖攏": "1/2",
    "身長": "1", "衣長": "1",
    "領內寬": "1/4", "前領深": "1/4", "後領深": "",
    "袖長": "1/4", "袖口寬": "1/4",
    "帽長": "建議放縮", "帽寬": "建議放縮", "帽繩長": "",
}

# 尺碼代碼（範例：製單 D18:G18 = 03,04,05,06 對 S,M,L,XL）
SIZE_CODES = {"XS": "02", "S": "03", "M": "04", "L": "05", "XL": "06", "XXL": "07"}

# 童裝跳碼（範例：範例/樣板 童裝完成品.xlsx 尺寸表 B/F/H/J 欄公式；身長、前身長大碼另有加大，請依款調整）
KID_GRADE_RULES = {
    "胸圍": "1", "剪接處寬": "1", "下擺": "1", "下擺寬": "1", "前身長": "1", "身長": "1 1/4",
    "領寬": "1/4", "前領深": "1/4", "後領深": "", "肩寬": "1/2", "袖攏": "1/2",
    "袖口荷葉長": "1/4", "袖口荷葉寬": "1/4",
    "肩帶全長": "建議", "肩帶距": "建議", "前袖攏": "建議", "後袖攏": "建議",
}

# BABY 跳碼（範例：範例/樣板 BABY完成品.xlsx 尺寸表 D/F 欄公式）
BABY_GRADE_RULES = {
    "腰圍": "1/2", "腰圍拉量": "3/4", "臀圍": "3/4", "前檔": "1/2", "後檔": "1/2", "外長": "1 3/4",
    "腿圍": "1/2", "褲口寬": "1/4",
}

# 女裝褲類跳碼（使用者 2026-12-15 附圖「褲類尺寸跳馬標準 2012/12/12」長褲、短褲兩欄；裙那欄使用者沒要）
#   表上「36碼後跳」＝XL 起、「38碼後跳」＝XXL 起（使用者 2026-12-15：「長褲臀圍 如果尺寸有到XL 長褲的XL碼臀圍要改跳3/4"」
#   「短褲外長如果有到 XXL XXL要改跳1/4"」）；腿圍、膝圍、褲口同一張表「36碼後跳1/4」照同樣對應＝XL 起 1/4
#   「1（XL起3/4）」＝尺碼有到 XL 時 XL 那一跳起改跳 3/4（calc.step_grade）；「不跳」＝跟基準碼一樣；「工廠建議」照字寫入
#   長褲腰圍原寫「1"」後面的「36碼後跳3/4」被劃掉 → 只有 1；中腰「〃」同上 → 1；織帶/腰帶 2" 拆成兩個部位名稱
#   附圖底下手寫「褲以後最長用 39 1/2"…褲長不跳」沒做（使用者同意先不做）
PANTS_GRADE_RULES = {
    "腰圍": "1", "中腰": "1", "臀圍": "1（XL起3/4）", "前檔": "1/4", "後檔": "1/4", "外長": "1/4",
    "腿圍": "1/2（XL起1/4）", "膝圍": "1/2（XL起1/4）", "褲口": "1/2（XL起1/4）",
    "前立壓線長": "工廠建議", "前立壓線寬": "不跳", "腰頭寬": "不跳", "腰綁帶長": "不跳", "腰帶寬": "不跳", "織帶": "2", "腰帶": "2",
}
SHORTS_GRADE_RULES = {
    "腰圍": "1", "中腰": "1", "臀圍": "1", "前檔": "1/4", "後檔": "1/4", "外長": "1/2（XXL起1/4）",
    "腿圍": "1/2", "褲口": "1/2",
    "前立壓線長": "工廠建議", "前立壓線寬": "不跳", "腰頭寬": "不跳", "腰綁帶長": "不跳", "腰帶寬": "不跳", "織帶": "2", "腰帶": "2",
}

# 尺碼類型：PDF 拖進來時選一種，決定尺碼順序、製單代碼、基準碼、跳碼表
#   match＝品名／款型含這些字時，辨識後自動改用這個類型（calc.match_size_type；使用者 2026-12-15 選「辨識後自動切換並提示」）
#   尺碼與代碼來源：範例/樣板 大人／童裝／BABY完成品.xlsx 製單代碼列；BABY 產樣基準碼標「90CM」
SIZE_TYPES = {
    "adult": {"label": "大人", "sizes": ["S", "M", "L", "XL", "XXL"], "base": "M", "label_suffix": "",
              "size_codes": dict(SIZE_CODES), "grade_rules": dict(GRADE_RULES)},
    "kid": {"label": "童裝", "sizes": ["6", "8", "10", "12", "14"], "base": "8", "label_suffix": "",
            "size_codes": {"6": "52", "8": "53", "10": "54", "12": "55", "14": "56"},
            "grade_rules": dict(KID_GRADE_RULES)},
    "baby": {"label": "BABY", "sizes": ["80", "90", "100", "110"], "base": "90", "label_suffix": "CM",
             "size_codes": {"80": "47", "90": "48", "100": "49", "110": "50"},
             "grade_rules": dict(BABY_GRADE_RULES)},
    # 長褲／短褲：尺碼、代碼、基準碼先跟大人一樣（附圖只有跳碼），設定頁可改
    "pants": {"label": "長褲", "sizes": ["S", "M", "L", "XL", "XXL"], "base": "M", "label_suffix": "",
              "size_codes": dict(SIZE_CODES), "grade_rules": dict(PANTS_GRADE_RULES), "match": ["長褲"]},
    "shorts": {"label": "短褲", "sizes": ["S", "M", "L", "XL", "XXL"], "base": "M", "label_suffix": "",
               "size_codes": dict(SIZE_CODES), "grade_rules": dict(SHORTS_GRADE_RULES), "match": ["短褲"]},
}
for _t in SIZE_TYPES.values():
    _t.setdefault("match", [])

# Excel 範本位置（依範例檔；換範本時在設定頁的「進階：範本對照」改）
TEMPLATE_MAP = {
    "製單": {
        "sheet": "製單",
        "cells": {"factory_to": "B2", "fm": "E2", "date": "Q2", "style_no": "B4", "factory": "H4",
                  "product_name": "B5", "delivery_date": "C6", "order_qty": "C8", "sample_line": "K14"},
        "check_labels": {"A4": "貨號", "A5": "品名", "A8": "訂單量"},
        # 「其它各項細節規定」下方（使用者成品 71-37-353 與 2026-12-07 截圖）：文字＝前綴＋讀到的值；img＝使用者加的圖從哪一格開始放
        "accessories": {"price_card": {"cell": "A35", "prefix": "*價格卡：", "img": "A36"},
                        "main_label": {"cell": "H35", "prefix": "*主標：", "img": "H36"},
                        "special_tag": {"cell": "H47", "prefix": "*特殊掛卡:", "img": "H48"},
                        "wash_label": {"cell": "A48", "prefix": "洗標：", "img": "A49"}},  # 洗標圖（使用者 2026-12-15 選「加入洗標」）
        "ratio_row": 17, "code_row": 18, "size_row": 19,
        "size_cols": ["D", "E", "F", "G", "H"],
        "color_rows": [20, 21, 22],
        "color_code_col": "A", "color_name_col": "B", "color_ratio_col": "C", "total_col": "J",
    },
    "尺寸表": {
        "sheet": "尺寸表",
        "style_cell": "A4", "style_prefix": "STYLE NO：",
        "size_row": 5, "first_row": 7, "end_marker": "●請貴司版師",
        "size_cols": ["B", "D", "F", "H"], "name_col": "A", "method_col": "J",
        # 5 個尺碼時（童裝 6～14、大人到 XXL）：第 5 碼放 J，量法改放 L（範例 童裝完成品 尺碼 B～J、量法在後面；L 欄為自訂）
        "size_cols_wide": ["B", "D", "F", "H", "J"], "method_col_wide": "L",
    },
    "產樣": {
        "sheet": "產樣",
        "style_cell": "A4", "style_prefix": "STYLE  NO：",
        "blocks": [{"name_row": 5, "method_row": 6, "spec_row": 7, "dev_row": 8, "update_row": 9},
                   {"name_row": 11, "method_row": 12, "spec_row": 13, "dev_row": 14, "update_row": 15}],
        "cols": ["C", "D", "E", "F", "G", "H", "I", "J", "K"],
        "size_label_col": "A",
        "improve_marker": "改 進 事 項", "notice_marker": "注 意 事 項",
        "notice_end_marker": "*請提供大貨布", "notice_col": "E", "improve_col": "A",
        "improve_lines": 7, "keep_cols_in_improve": ["L"],
        "photo_slots": [[0, 19], [4, 19], [7, 19], [0, 33], [4, 33], [7, 33], [0, 53], [6, 53]],
        "photo_size": [300, 400],
    },
    # 從通知單截圖放進 Excel 的位置：[欄, 列]（0 起算）＋最大寬高（像素）
    "images": {
        "style": {"label": "款式圖", "sheet": "製單", "anchor": [11, 3], "max": [264, 359]},
        "fabric": {"label": "主副料", "sheet": "製單", "anchor": [0, 9], "max": [266, 145]},
        "colors": {"label": "配比顏色", "sheet": "製單", "anchor": [0, 22], "max": [372, 285]},
        "sizechart": {"label": "尺寸表", "sheet": "尺寸表", "anchor": [21, 8], "max": [251, 593]},
    },
}

# 通知單上的截圖預設範圍（頁面比例 x0,y0,x1,y1；依「主富 女裝上身製作通知單」版面，可在檢查頁拖曳修改）
CROP_DEFAULTS = {
    "style": [0.09, 0.36, 0.43, 0.70],
    "fabric": [0.06, 0.18, 0.46, 0.35],
    "colors": [0.46, 0.06, 0.96, 0.35],
    "sizechart": [0.46, 0.35, 0.96, 0.72],
}

# 模型下拉選單：只列能讀 PDF／圖片並回傳 JSON 的文字模型（2026-12-02 依官方模型頁整理）
#   Gemini：https://aistudio.google.com/docs/models （完整清單見 docs/gemini-models.csv）
#   OpenAI：https://developers.openai.com/api/docs/models
#   Claude：claude-api 技能內的模型表（2026-11-03）
PROVIDERS = {
    "anthropic": {"label": "Claude (Anthropic)", "model": "claude-opus-5-5", "backup": "claude-sonnet-5-5,claude-haiku-5-5",
                  "catalog": [["claude-opus-5-5", "Opus 5.5（預設，準確）"], ["claude-sonnet-5-5", "Sonnet 5.5（較便宜）"],
                              ["claude-haiku-5-5", "Haiku 5.5（最便宜）"], ["claude-fable-5-2", "Fable 5.2（最強、最貴）"],
                              ["claude-opus-5", "Opus 5"]]},
    "openai": {"label": "OpenAI", "model": "gpt-6.2-sol", "backup": "gpt-6.1-terra,gpt-6-luna",
               "catalog": [["gpt-6.2-sol", "GPT-6.2 Sol（預設，平衡）"], ["gpt-6.2-astra", "GPT-6.2 Astra（最強）"],
                           ["gpt-6.1-terra", "GPT-6.1 Terra（快、擅長看圖）"], ["gpt-6-luna", "GPT-6 Luna（最便宜）"]]},
    # NVIDIA build.nvidia.com：OpenAI 相容端點（docs.nvidia.com/nim）。免費方案條款限個人測試評估；
    #   模型很多且常換，預設不寫死，請在設定頁按「從 AI 公司取得最新模型清單」後選能看圖的模型（Vision／VLM）
    "nvidia": {"label": "NVIDIA", "model": "", "backup": "", "catalog": []},
    "gemini": {"label": "Google Gemini", "model": "gemini-4-hydrogen", "backup": "gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite",
               "catalog": [["gemini-4-hydrogen", "Gemini 4 Hydrogen（預設，官方建議新專案用）"],
                           ["gemini-4-carbon", "Gemini 4 Carbon（最強推理）"], ["gemini-4-neon", "Gemini 4 Neon"],
                           ["gemini-4-argon", "Gemini 4 Argon（較省）"], ["gemini-3.8-flash", "Gemini 3.8 Flash（上一代）"],
                           ["gemini-3.6-flash", "Gemini 3.6 Flash（上一代）"], ["gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite（便宜）"],
                           ["gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite（便宜）"],
                           ["gemini-3.1-pro-preview", "Gemini 3.1 Pro（預覽）"], ["gemini-3-flash-preview", "Gemini 3 Flash（預覽）"]]},
}


# 分頁重新辨識與複檢：每個分頁對應的 AI 欄位（唯一來源；ai.section_schema 與 verify 都用這裡）
# 副料（NET副料資料單那一頁；沒有那一頁＝空白，使用者自己填）。順序＝畫面顯示順序
# <鍵>_colors＝依顏色分組（大人同款多色時 COLOR 欄各色不同，例「CL-283 #003/#701/#602；CL-293 #900」；只有一種＝空白），輸出在下一列（excel_acc）
ACC_KEYS = ["price_card", "main_label", "special_tag", "wash_label", "price_card_colors", "main_label_colors", "special_tag_colors"]
ACC_LABELS = {"price_card": "價格卡", "main_label": "主標", "special_tag": "特殊掛卡", "wash_label": "洗標",
              "price_card_colors": "價格卡依顏色", "main_label_colors": "主標依顏色", "special_tag_colors": "特殊掛卡依顏色"}
# 有圖片的副料欄位（副料資料圖片路徑可選的欄位）。洗標以前只有文字，使用者 2026-12-15 要求「副料欄位…應該要增加可以新增自填」，
# 問了之後選「加入洗標」→ 洗標也可以放圖、依路徑找圖、輸出到 Excel（範本對照 img 空白＝文字的下一列）
ACC_IMG_KEYS = ["price_card", "main_label", "special_tag", "wash_label"]
# 改進區文字顏色（Excel 粗體 12 號；空白＝紅，與以前相同）。使用者 2026-12-09：「可以選文的位置跟顏色」；畫面選項在 comment.js REMIND_COLORS
IMPROVE_COLORS = {"red": "FFFF0000", "black": "FF000000", "blue": "FF0070C0"}
ACC_CATEGORIES = ["成人", "童裝", "女童"]  # 副料範本品項的建議（使用者原話「成人童裝女童等」；可自己打別的）
BASIC_KEYS = ["style_no", "product_name", "factory", "sales", "maker", "doc_date", "delivery_date", "confirm_date",
              "order_qty", "market", "category", "brand", "sample_no", "base_size", "fabric", "remarks"] + ACC_KEYS
SECTIONS = {"basic": ("基本資料（貨號、品名、工廠、交期、訂單量、樣衣、主副料、備註、NET副料資料單的價格卡／主標／特殊掛卡／洗標）", BASIC_KEYS),
            "qty": ("尺碼與下單比、顏色與數量", ["sizes", "colors"]),
            "size": ("尺寸表（含尺寸跳法）", ["measurements"])}
SECTION_NAMES = {"basic": "基本資料", "qty": "尺碼・顏色・件數", "size": "尺寸"}

# 字元辨識（專有名詞庫 glossary.py）：會被校正、收集、追蹤手改的欄位。part／method 在 measurements 每列；remarks 是清單
GLOSS_FIELDS = {"part": "尺寸部位", "method": "量法", "product_name": "品名", "fabric": "主副料", "remarks": "備註",
                "price_card": "價格卡", "main_label": "主標", "special_tag": "特殊掛卡", "wash_label": "洗標"}
GLOSS_WHOLE = ("part",)  # 整格就是一個名詞：新的值列進「待確認的新名詞」
# 使用者 2026-12-09：「標準寫法是打攬高和吊折標」；誤讀例子取自使用者原話與附圖（打縫高、吊擺標）
GLOSS_SEED = [{"term": "打攬高", "aliases": ["打覽高", "打纜高", "打縫高"]},
              {"term": "吊折標", "aliases": ["調擺標", "吊擺標"]}]


def read_prompt(name):
    return (PROMPT_DIR / name).read_text(encoding="utf-8")


def default_settings():
    return {
        "provider": "anthropic",
        "models": {k: v["model"] for k, v in PROVIDERS.items()},
        "backup_models": {k: v["backup"] for k, v in PROVIDERS.items()},  # 模型順位 2～4（逗號分隔）；順位 1 在 models
        "online_models": {},  # 「取得最新清單」抓回來的模型 ID

        "api_keys": {k: "" for k in PROVIDERS},
        "auto_extract": False,  # 使用者要求 2026-12-04：預設不勾
        "verify_enabled": False,  # 複檢：辨識完再讀一次比對（使用者要求預設不勾）
        "verify_mode": "same",  # same＝沿用上面的 AI；custom＝另外設定 verify_ai（失效時自動改用上面的 AI）
        "verify_ai": {"provider": "gemini", "key": "", "model": ""},
        # 字元辨識：讀完自動用名詞庫校正（不花額度）；gloss_check＝相近但不確定的字另外交給 AI 做最終檢查（只送文字，很省）
        "gloss_enabled": True,
        "gloss_check": False,
        "gloss_mode": "same",  # same＝沿用主要 AI；custom＝另外設定 gloss_ai（可用較聰明的模型）
        "gloss_ai": {"provider": "anthropic", "key": "", "model": ""},
        "free_limits": {},  # 每日免費次數（使用者自填，AI Studio 查得到）：{服務商: {模型: 次數}}
        "free_token_limits": {},  # 每日免費 tokens（使用者照 AI 公司網站填）：{服務商: {模型: 數量}}
        "render_dpi": 200,
        "round_unit": 5,
        "update_mode": "replace",  # replace：只放更新值（範例做法）；both：原/打M 與 更新後 並列兩列
        "extract_prompt": read_prompt("extract.md"),
        "comment_prompt": read_prompt("comment.md"),
        "size_types": copy.deepcopy(SIZE_TYPES),  # 各尺碼類型的尺碼、代碼、基準碼、跳碼表（設定頁可改）
        "comment_blocks": False,  # 評語分頁的「圖文說明」（自由加文字／圖片並選位置）；設定頁開關
        "ai_chain": [],  # 跨服務商使用順序：["gemini:1", "anthropic:1", ...]（服務商:順位）；空＝目前選的服務商順位 1～4
        "keep_days": 7,  # 工作紀錄保留天數：超過就自動刪除（0＝不自動刪）；輸出的 Excel 不會刪
        # API 用量紀錄保留天數（逐次紀錄 calls、每日用量 days、平均用量的統計天數）；0＝永久保留。
        # 以前跟著工作紀錄保留天數（7 天）走，使用者 2026-12-11：「token用量歷史紀錄也要優化，他是跟隨本日紀錄欄位的」→ 拆開，預設 90 天（自訂）
        "usage_keep_days": 90,
        "template_map": TEMPLATE_MAP,
        "crop_defaults": dict(CROP_DEFAULTS),
        "template_path": "",
        "output_dir": "",
        # 儲存路徑（規則在 imgsave.py）：file_subfolder＝Excel 存進 output_dir\單號\；
        # 圖片資料夾 same＝與這一單的檔案資料夾相同、auto＝output_dir\單號\（只有圖片）、custom＝指定 image_dir（空白＝檔案資料夾\圖片）
        "file_subfolder": False,
        "image_mode": "same",
        "image_dir": "",
        "image_kinds": "remind",  # 預設儲存的圖片：remind＝加強提醒、general＝一般圖片（產樣照片＋圖文說明）、all＝全部、none＝都不儲存
        "image_on_export": True,  # 輸出 Excel 時自動存上面那幾種圖片
        "sender": "",  # 使用者名稱：製單 FM＝業務/使用者名稱（calc.fm_text）；空白＝FM 保留範本原本的字
        "factory_list": [],  # 常用工廠：AI 讀到的手寫工廠名對照這個清單（calc.match_name）；TO 與廠商都填它
        "sales_list": [],  # 常用業務：同上，對照後用在 FM
        "key_names": {},  # 金鑰名稱：{金鑰指紋: "VIVI的金鑰"}（ai.key_name；指紋不可逆，金鑰本身不當鍵）
        # 辨識完成桌面通知（使用者 2026-12-15：「當完成辨識的時候桌面跳通知，"{單號}已經完成圖片辨識，請開始撰寫評語"」）
        "notify_done": True,
        # 評語範例（使用者 2026-12-15）：總範例＋多組「簡述→範例內文」；AI 依產樣評語分頁填的問題找對應句子統整成注意事項
        #   總範例可寫 {單號}（貨號）、{品名}、{使用者}（上面的使用者名稱），送 AI 前換成這一款的值（service.comment_examples）
        "comment_example": "",
        "comment_examples": [],  # [{"key": "袖口太緊", "text": "此款袖口太緊導致……"}]
        "acc_templates": [],  # 副料範本（app/acc.py）：[{category, name, price_card, main_label, special_tag, wash_label, images}]
        # 副料資料圖片路徑（使用者 2026-12-15，app/accimg.py）：「設置路徑然後去讀取該路徑下方讀取到相同檔名圖片，如"F002"就去找…
        #   副檔名可以設置…可以新增路徑區塊，例如價格卡是一個資料夾，主標又是另一個資料夾…沒設定的話就預設留空」
        "acc_img_exts": ["png", "jpg", "jpeg"],
        "acc_img_dirs": [],  # [{"key": "price_card", "dir": "D:\\ABC\\價格卡"}]；同一個欄位可設多個資料夾，依序找
        # 評語自主學習（使用者 2026-12-15，app/learn.py）：「把遇到的狀況可以自動新增到設定檔(此功能預設關閉，因為會使用流量)
        #   如果開啟的話可以填寫要使用哪個API或是模型，開啟後預設就是先使用原本在用的APIKEY」
        "learn_enabled": False,
        "learn_mode": "same",  # same＝沿用主要 AI；custom＝另外設定 learn_ai
        "learn_ai": {"provider": "gemini", "key": "", "model": ""},
    }
