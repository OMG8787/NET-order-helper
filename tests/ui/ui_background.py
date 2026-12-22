"""畫面走查（無頭 Edge＋暫存資料＋假 AI；從 tests/ui/run_ui.py 執行）。原始：scratchpad/sbx_two2.py
重現：兩份同時在背景跑，叫回 A 的等待畫面後再按 B 的「開啟」→ 不可兩份輪流寫進畫面（閃爍），A 要回到左下角清單。"""
import asyncio, json, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # 專案根目錄
from app import ai, server, store
import websockets
from PIL import Image

tmp = Path(tempfile.mkdtemp())
store.DATA, store.JOBS = tmp, tmp / "jobs"
store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE = tmp / "s.json", tmp / "q.json", tmp / "u.json"
store.save_settings({"seen_version": __import__("app.version").version.VERSION, "api_keys": {"gemini": ["AIzaFAKEKEY000000000"]}, "provider": "gemini", "models": {"gemini": "gemini-a"},
                     "backup_models": {"gemini": ""}, "ai_chain": [], "notify_done": False})


def fake(key, model, system, text, imgs, schema, name):
    time.sleep(25)
    return json.dumps({"issues": [], "improve": [], "notice": ["*ok"]}), {"usage": {}, "rate": {}}


ai._gemini = fake
ids = []
for no in ("71-A", "71-B"):
    job = store.new_job(no + ".pdf")
    p = store.job_dir(job["id"]) / "pages" / "p1.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (400, 500), "white").save(p)
    job["pages"] = [str(p)]
    job["data"]["style_no"] = no
    store.save_job(job)
    ids.append(job["id"])
    time.sleep(0.05)
A, B = ids
srv = server.make_server(8796)
threading.Thread(target=srv.serve_forever, daemon=True).start()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
proc = subprocess.Popen([EDGE, "--headless=new", "--disable-extensions", "--remote-debugging-port=9336", f"--user-data-dir={tempfile.mkdtemp()}",
                         "--window-size=1400,1000", f"http://127.0.0.1:8796/#job={A}&tab=comment"])
res = []


def ok(n, c, x=""):
    res.append(bool(c))
    print(("PASS " if c else "FAIL ") + n, x)


async def main():
    for _ in range(60):
        try:
            tab = [t for t in json.load(urllib.request.urlopen("http://127.0.0.1:9336/json", timeout=2)) if t["type"] == "page" and t.get("url", "").startswith("http://127.0.0.1")][0]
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
                    errors.append(str(r["params"]["exceptionDetails"])[:200])
                if r.get("id") == i:
                    return r.get("result", r)

        async def ev(js):
            r = await cmd("Runtime.evaluate", expression=js, returnByValue=True, awaitPromise=True)
            return r.get("result", {}).get("value")

        async def click(sel):
            xy = await ev(f"(()=>{{const e=document.querySelector({json.dumps(sel)});if(!e)return null;const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()")
            if not xy:
                return False
            for t in ("mousePressed", "mouseReleased"):
                await cmd("Input.dispatchMouseEvent", type=t, x=xy[0], y=xy[1], button="left", clickCount=1)
            return True

        await cmd("Runtime.enable")
        for _ in range(30):
            await asyncio.sleep(0.5)
            if await ev("!!document.querySelector('#btnComments')"):
                break
        await click("#btnComments")  # A 開始
        await asyncio.sleep(1.5)
        await click("#aiRun .prBg")
        await asyncio.sleep(3)
        await ev(f"openJob({json.dumps(B)}).then(()=>{{S.tab='comment';renderTab()}})")
        await asyncio.sleep(1)
        await click("#btnComments")  # B 開始（比 A 晚約 5 秒）
        await asyncio.sleep(1.5)
        await click("#aiRun .prBg")
        await asyncio.sleep(1)
        ok("兩份都在背景", await ev("BG.size") == 2)
        await click(f"#bgTasks [data-bgshow='{A}']")  # 叫回 A
        await asyncio.sleep(1.2)
        ok("叫回 A", await ev("S.job.id") == A and await ev("!document.querySelector('#aiRun').hidden"))
        # 等待畫面開著時，B 的「開啟」浮在上面可以按
        ok("B 的開啟還看得到", await ev(f"!!document.querySelector(\"#bgTasks [data-bgshow='{B}']\")"))
        await click(f"#bgTasks [data-bgshow='{B}']")
        await asyncio.sleep(1.2)
        ok("換成 B", await ev("S.job.id") == B and await ev("!document.querySelector('#aiRun').hidden"))
        ok("A 回到左下角清單", await ev(f"!!document.querySelector(\"#bgTasks [data-bgshow='{A}']\")"))
        ok("B 不在清單（正在顯示）", not await ev(f"!!document.querySelector(\"#bgTasks [data-bgshow='{B}']\")"))
        t0b = await ev(f"BG.get({json.dumps(B)}).t0")
        samples = []
        for _ in range(16):  # 4 秒內每 0.25 秒看一次「已等待 N 秒」：要跟 B 的時間一致、只會往上，不可跳來跳去
            txt = await ev("document.querySelector('#aiRun .prTime').textContent")
            now = await ev("Date.now()")
            samples.append((int("".join(c for c in txt if c.isdigit())), round((now - t0b) / 1000)))
            await asyncio.sleep(0.25)
        shown = [s for s, _ in samples]
        ok("秒數只往上、沒有跳回 A 的秒數", all(b >= a for a, b in zip(shown, shown[1:])), str(shown))
        ok("顯示的是 B 的秒數", all(abs(s - e) <= 1 for s, e in samples), str(samples[:4]))
        await asyncio.sleep(26)
        ok("兩份都完成、背景清空", await ev("BG.size") == 0, str(await ev("BG.size")))
        ok("沒有 JS 錯誤", not errors, "; ".join(errors))


try:
    asyncio.run(main())
finally:
    proc.kill()
    srv.shutdown()
print(f"{sum(res)}/{len(res)} 通過")
