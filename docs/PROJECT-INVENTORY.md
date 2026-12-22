# 專案盤點（project-scan.py 產生，2026-12-22T12:11:50）

原始碼 40、測試 30、腳本 1、設定 4、文件 10、資源 39、其他 8；語言：.py 58, .js 12；依賴邊 165。

## 入口與啟動方式
- app/main.py（有 __main__ 守衛）
- build.py（有 __main__ 守衛）
- release.py（有 __main__ 守衛）
- run_app.py（有 __main__ 守衛）

## 最大的檔（行數）
- app/service.py：776 行
- app/ai.py：666 行
- app/excel_fill.py：650 行
- app/web/settings.js：606 行
- app/store.py：585 行
- app/web/comment.js：519 行
- app/calc.py：421 行
- app/server.py：388 行
- app/glossary.py：376 行
- app/web/job.js：357 行

## 循環依賴
- 無

## 被引用最多的模組（改到要走 cds-blast-radius）
- app/store.py：被 32 個檔引用
- app/service.py：被 21 個檔引用
- app/ai.py：被 18 個檔引用
- app/defaults.py：被 18 個檔引用
- app/calc.py：被 10 個檔引用
- app/excel_fill.py：被 9 個檔引用
- app/server.py：被 7 個檔引用
- app/verify.py：被 7 個檔引用
- app/updater.py：被 4 個檔引用
- app/version.py：被 4 個檔引用

## 問題清單（門檻：單檔 > 800 行、循環依賴、≥10 個原始碼檔卻沒有測試）
- 無

## 已知例外（.claude/dispatch-config.json projectAutomation.bigFileExceptions，不算問題）
- 無

## 無法讀取的檔
- 無

## 設定檔
- data/ai_usage.json
- data/model_quota.json
- data/settings.json
- tests/fixtures/71-37-353.json

每個檔的雜湊在 `.claude/project-scan.json`；`python project-scan.py <root> --check` 列出自上次盤點後改過的檔。
