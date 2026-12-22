"""畫面走查（無頭 Edge＋暫存資料＋假 AI；從 tests/ui/run_ui.py 執行）。原始：scratchpad/sbx_ui2.py
沙盒走查（暫存資料、假 AI）：設定頁新區塊、副料依路徑找圖＋雙擊放大、背景工作秒數接續與「開啟」叫回等待畫面。"""
import asyncio, base64, json, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # 專案根目錄
from app import ai, server, store
import websockets
from PIL import Image

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp())
store.DATA, store.JOBS = tmp, tmp / "jobs"
store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE = tmp / "s.json", tmp / "q.json", tmp / "u.json"
lib = tmp / "lib" / "價格卡"
lib.mkdir(parents=True)
Image.new("RGB", (300, 160), "orange").save(lib / "F002.jpg")
Image.new("RGB", (300, 160), "skyblue").save(lib / "F003.png")
store.save_settings({"api_keys": {"gemini": ["AIzaFAKEKEY000000000"]}, "provider": "gemini", "models": {"gemini": "gemini-a"},
                     "backup_models": {"gemini": ""}, "ai_chain": [], "notify_done": False, "seen_version": __import__("app.version").version.VERSION})


def fake(key, model, system, text, imgs, schema, name):
    time.sleep(8)
    return json.dumps({"issues": ["袖口太緊"], "improve": [], "notice": ["*測試評語"]}), {"usage": {"input": 1, "output": 1, "total": 2}, "rate": {}}


ai._gemini = fake
job = store.new_job("71-12217.pdf")
p = store.job_dir(job["id"]) / "pages" / "p1.png"
p.parent.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (800, 1100), "white").save(p)
job["pages"] = [str(p)]
job["data"].update({"style_no": "71-12-217", "price_card": "F002", "main_label": "CL-283(白)"})
store.save_job(job)
JID = job["id"]

srv = server.make_server(8798)
threading.Thread(target=srv.serve_forever, daemon=True).start()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
prof = tempfile.mkdtemp()
proc = subprocess.Popen([EDGE, "--headless=new", "--disable-extensions", "--remote-debugging-port=9334", f"--user-data-dir={prof}",
                         "--window-size=1400,1000", f"http://127.0.0.1:8798/#job={JID}&tab=basic"])
results = []


def ok(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name, extra)


async def main():
    for _ in range(100):
        try:
            tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9334/json", timeout=2))
            tab = [t for t in tabs if t["type"] == "page" and t.get("url", "").startswith("http://127.0.0.1")][0]
            break
        except Exception:
            time.sleep(0.3)
    async with websockets.connect(tab["webSocketDebuggerUrl"], max_size=None, open_timeout=10) as ws:
        n = 0
        errors = []

        async def cmd(m, **pa):
            nonlocal n
            n += 1
            i = n
            await ws.send(json.dumps({"id": i, "method": m, "params": pa}))
            while True:
                r = json.loads(await asyncio.wait_for(ws.recv(), 30))
                if r.get("method") == "Runtime.exceptionThrown":
                    errors.append(r["params"]["exceptionDetails"].get("exception", {}).get("description", "")[:200])
                if r.get("id") == i:
                    return r.get("result", r)

        async def ev(js):
            r = await cmd("Runtime.evaluate", expression=js, returnByValue=True, awaitPromise=True)
            return r.get("result", {}).get("value")

        async def shot(name):
            r = await cmd("Page.captureScreenshot", format="jpeg", quality=80)
            (OUT / f"{name}.jpg").write_bytes(base64.b64decode(r["data"]))

        async def click(sel):
            xy = await ev(f"(()=>{{const e=document.querySelector({json.dumps(sel)});if(!e)return null;e.scrollIntoView({{block:'center'}});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()")
            if not xy:
                return False
            for t in ("mousePressed", "mouseReleased"):
                await cmd("Input.dispatchMouseEvent", type=t, x=xy[0], y=xy[1], button="left", clickCount=1)
            return True

        await cmd("Runtime.enable")
        await cmd("Page.enable")
        await cmd("Page.bringToFront")
        for _ in range(30):
            await asyncio.sleep(0.5)
            if await ev("!!document.querySelector('.accRow')"):
                break
        await ev("window.confirm=()=>true")

        # ---- 設定頁：新增副料路徑與學習 ----
        await ev("openSettings()")
        await asyncio.sleep(1)
        ok("設定頁有副料資料圖片路徑區塊", await ev("!!document.querySelector('fieldset[data-sec=acc_img]')"))
        ok("設定頁有評語自主學習區塊", await ev("!!document.querySelector('fieldset[data-sec=learn]')"))
        ok("學習預設關閉", await ev("!document.querySelector('[name=learn_enabled]').checked && document.querySelector('#learnOpts').hidden"))
        await ev("document.querySelectorAll('fieldset[data-sec=acc_img] .editBtn, fieldset[data-sec=learn] .editBtn').forEach(b=>b.click())")
        await asyncio.sleep(0.3)
        await click("#btnAddAid")
        await ev(f"(()=>{{const i=[...document.querySelectorAll('[name=aid_dir]')].pop();i.value={json.dumps(str(lib))};i.dispatchEvent(new Event('input',{{bubbles:true}}))}})()")
        await ev("(()=>{const c=document.querySelector('[name=learn_enabled]');c.checked=true;c.dispatchEvent(new Event('change',{bubbles:true}))})()")
        ok("勾學習後顯示選項", await ev("!document.querySelector('#learnOpts').hidden"))
        await ev("document.querySelector('fieldset[data-sec=acc_img]').scrollIntoView()")
        await shot("01-settings-accimg")
        await ev("document.querySelector('fieldset[data-sec=learn]').scrollIntoView()")
        await shot("02-settings-learn")
        await click("#btnSaveSettings")
        await asyncio.sleep(0.8)
        await shot("03-settings-confirm")
        await ev("(()=>{const b=[...document.querySelectorAll('.confirmBox button')].find(x=>/確定|儲存/.test(x.textContent));b&&b.click()})()")
        await asyncio.sleep(1.5)
        s = store.load_settings()
        ok("設定已存：路徑", s.get("acc_img_dirs") == [{"key": "price_card", "dir": str(lib)}], str(s.get("acc_img_dirs")))
        ok("設定已存：學習開啟、沿用主要 AI", s.get("learn_enabled") is True and s.get("learn_mode") == "same")
        ok("學習 AI 金鑰沒有被存成遮罩", (s.get("learn_ai") or {}).get("key", "") == "")
        await ev("document.querySelector('#settingsDlg').open && document.querySelector('#settingsDlg').close()")
        await ev(f"loadState().then(()=>openJob({json.dumps(JID)})).then(()=>{{S.tab='basic';renderTab()}})")
        await asyncio.sleep(1.5)

        # ---- 副料依路徑找圖 ----
        ok("洗標有圖片框", await ev("!!document.querySelector('[data-acc=wash_label] .accImgs [data-adrop]')"))
        ok("設定下拉有洗標", await ev("(async()=>{openSettings();await new Promise(r=>setTimeout(r,800));const o=[...document.querySelectorAll('[name=aid_key] option')].map(x=>x.textContent);document.querySelector('#settingsDlg').close();return o.includes('洗標')})()"))
        ok("副料列有「依路徑找圖片」", await ev("!!document.querySelector('[data-alookup]')"))
        await click("[data-alookup]")
        await asyncio.sleep(1.5)
        auto = await ev("document.querySelector('[data-acc=price_card] .accAuto')?.textContent")
        ok("價格卡依路徑找到 F002", auto == "依路徑：F002.jpg", str(auto))
        await ev("document.querySelector('[data-acc=price_card]').scrollIntoView({block:'center'})")
        await shot("04-acc-found")
        xy = await ev("(()=>{const r=document.querySelector('[data-acc=price_card] img[data-zoom]').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()")
        await cmd("Input.dispatchMouseEvent", type="mousePressed", x=xy[0], y=xy[1], button="left", clickCount=1)
        await cmd("Input.dispatchMouseEvent", type="mouseReleased", x=xy[0], y=xy[1], button="left", clickCount=1)
        await cmd("Input.dispatchMouseEvent", type="mousePressed", x=xy[0], y=xy[1], button="left", clickCount=2)
        await cmd("Input.dispatchMouseEvent", type="mouseReleased", x=xy[0], y=xy[1], button="left", clickCount=2)
        await asyncio.sleep(0.5)
        ok("雙擊放大", await ev("!!document.querySelector('.zoomBox')"))
        await shot("05-acc-zoom")
        await ev("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}))")
        await asyncio.sleep(0.3)
        ok("Esc 關閉放大", await ev("!document.querySelector('.zoomBox')"))
        # 改值 → 換圖
        await ev("(()=>{const i=document.querySelector('input[data-path=\"data.price_card\"]');i.value='F003';i.dispatchEvent(new Event('input',{bubbles:true}));i.dispatchEvent(new Event('change',{bubbles:true}))})()")
        await asyncio.sleep(2)
        auto = await ev("document.querySelector('[data-acc=price_card] .accAuto')?.textContent")
        ok("改成 F003 自動換圖", auto == "依路徑：F003.png", str(auto))
        ok("只有一張自動圖", await ev("document.querySelectorAll('[data-acc=price_card] .accImg').length") == 1)
        # 找不到
        await ev("(()=>{const i=document.querySelector('input[data-path=\"data.price_card\"]');i.value='F999';i.dispatchEvent(new Event('input',{bubbles:true}));i.dispatchEvent(new Event('change',{bubbles:true}))})()")
        await asyncio.sleep(2)
        ok("找不到時拿掉舊圖並提示", await ev("document.querySelectorAll('[data-acc=price_card] .accImg').length") == 0
           and "找不到" in (await ev("document.querySelector('#toast')?.textContent") or ""))
        await ev("(()=>{const i=document.querySelector('input[data-path=\"data.price_card\"]');i.value='F002';i.dispatchEvent(new Event('input',{bubbles:true}));i.dispatchEvent(new Event('change',{bubbles:true}))})()")
        await asyncio.sleep(2)
        await click("[data-acc=price_card] [data-adel]")
        await asyncio.sleep(1.5)
        j = store.load_job(JID)
        ok("移除自動圖後記住不再放回", j["review"].get("acc_img_miss", {}).get("price_card") == "F002" and not j["review"]["acc_images"].get("price_card"))

        # ---- 檢查筆記標題 ----
        await ev("S.tab='comment';renderTab()")
        await asyncio.sleep(0.8)
        h = await ev("document.querySelector('.askBox h3')?.textContent")
        ok("檢查筆記標題改了", h and "只在「AI 產生評語」時給 AI 參考" in h, h)

        # ---- 背景工作：秒數接續、開啟叫回 ----
        await click("#btnComments")
        await asyncio.sleep(3.5)
        ok("等待畫面出現", await ev("!document.querySelector('#aiRun').hidden"))
        await click("#aiRun .prBg")
        await asyncio.sleep(1.2)
        sec = await ev("document.querySelector('#bgTasks .bgSec')?.textContent")
        ok("移到背景後秒數接著算（不是從 0）", sec and int(sec.split()[0]) >= 3, str(sec))
        await shot("06-bg-item")
        await click("#bgTasks [data-bgshow]")
        await asyncio.sleep(1)
        shown = await ev("!document.querySelector('#aiRun').hidden")
        t = await ev("document.querySelector('#aiRun .prTime').textContent")
        ok("按「開啟」叫回等待畫面", shown, t)
        ok("叫回後秒數接續", t and int("".join(c for c in t if c.isdigit())) >= 4, t)
        ok("叫回時左下角不重複列", await ev("document.querySelector('#bgTasks').hidden"))
        await shot("07-bg-reopen")
        await asyncio.sleep(8)
        ok("完成後評語寫入", await ev("JSON.stringify(S.job.review.notice)") == '["*測試評語"]')
        ok("完成後背景清單清空", await ev("BG.size") == 0)
        await shot("08-bg-done")
        ok("頁面沒有 JS 錯誤", not errors, "; ".join(errors))


try:
    asyncio.run(main())
finally:
    proc.kill()
    srv.shutdown()
fails = [r for r in results if not r[1]]
print(f"\n{len(results) - len(fails)}/{len(results)} 通過")
