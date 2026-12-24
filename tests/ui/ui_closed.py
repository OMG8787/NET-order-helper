"""畫面走查（無頭 Edge＋暫存資料；從 tests/ui/run_ui.py 執行）：暫時關閉的全黑遮罩，全部不能操作、但仍可更新。"""
import asyncio, base64, json, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # 專案根目錄
from app import server, store, updater
import websockets

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp())
store.DATA, store.JOBS = tmp, tmp / "jobs"
store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE = tmp / "s.json", tmp / "q.json", tmp / "u.json"
store.save_settings({"api_keys": {"gemini": ["AIzaFAKEKEY000000000"]}, "seen_version": "1.3.6"})
MSG = "功能暫時關閉，待更新後再次開啟"

srv = server.make_server(8802, MSG)
threading.Thread(target=srv.serve_forever, daemon=True).start()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
proc = subprocess.Popen([EDGE, "--headless=new", "--disable-extensions", "--remote-debugging-port=9340", f"--user-data-dir={tempfile.mkdtemp()}",
                         "--window-size=1400,1000", "http://127.0.0.1:8802/"])
results = []


def ok(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name, extra)


async def main():
    for _ in range(100):
        try:
            tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9340/json", timeout=2))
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
            xy = await ev(f"(()=>{{const e=document.querySelector({json.dumps(sel)});if(!e)return null;const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()")
            if not xy:
                return False
            for t in ("mousePressed", "mouseReleased"):
                await cmd("Input.dispatchMouseEvent", type=t, x=xy[0], y=xy[1], button="left", clickCount=1)
            return True

        await cmd("Runtime.enable")
        await cmd("Page.enable")
        for _ in range(60):  # 電腦忙時 Edge 載入較慢，等到真的載入完
            if await ev("document.readyState==='complete' && !!document.querySelector('#closedMask')"):
                break
            await asyncio.sleep(0.25)
        ok("遮罩顯示通知", await ev("document.querySelector('#closedMask').textContent") == MSG)
        ok("遮罩全黑、不透明、蓋滿", await ev("(()=>{const e=document.querySelector('#closedMask'),r=e.getBoundingClientRect();return getComputedStyle(e).backgroundColor==='rgb(0, 0, 0)'&&r.width>=innerWidth&&r.height>=innerHeight})()"))
        ok("每個位置點到的都是遮罩", await ev("(()=>{for(let x=5;x<innerWidth;x+=40)for(let y=5;y<innerHeight;y+=40)if(!document.elementFromPoint(x,y)?.closest('#closedMask'))return false;return true})()"))
        await ev("document.querySelector('#closedMask').remove()")
        ok("用開發工具拿掉遮罩：沒有任何操作畫面", await ev("!document.querySelector('button,input,select,dialog') && document.body.innerText.trim()===''"))
        ok("用開發工具直接呼叫功能：後端拒絕", await ev("Promise.all([fetch('/api/state'),fetch('/api/settings',{method:'POST',body:'{}'}),fetch('/api/upload?name=a.pdf',{method:'POST',body:'x'})]).then(r=>r.every(x=>x.status===503))"))
        await ev("location.reload()")
        await asyncio.sleep(2)
        for _ in range(6):
            await cmd("Input.dispatchKeyEvent", type="keyDown", key="Tab", code="Tab", windowsVirtualKeyCode=9)
            await cmd("Input.dispatchKeyEvent", type="keyUp", key="Tab", code="Tab", windowsVirtualKeyCode=9)
        ok("鍵盤 Tab 也選不到按鈕", await ev("document.activeElement===document.body||document.activeElement===null"), await ev("document.activeElement?.id"))
        ok("沒有跳更新導覽", not await ev("!!document.querySelector('#tour h3')?.textContent"))
        await shot("01-closed")
        updater.AVAILABLE.update({"version": "9.9.9", "zip": "u", "notes": "重新開放"})
        await ev("location.reload()")
        await asyncio.sleep(5)
        ok("有新版時更新畫面在遮罩上面、按得到", await ev("(()=>{const r=document.querySelector('#updNow').getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.id==='updNow'})()"))
        calls = []
        updater.apply_update = lambda: calls.append(1) or (_ for _ in ()).throw(RuntimeError("測試"))
        await click("#updNow")
        await asyncio.sleep(1)
        ok("按更新會執行更新", calls == [1])
        await shot("02-update")
        # ---- 沒有暫時關閉、使用中查到新版：同樣上鎖 ----
        updater.AVAILABLE.clear()
        srv.closed = ""
        await ev("location.reload()")
        await asyncio.sleep(1.5)
        ok("重新開放後照常可用", await ev("!document.querySelector('#closedMask') && document.querySelector('#appVer').textContent.startsWith('v')"))
        updater.AVAILABLE.update({"version": "9.9.9", "zip": "u", "notes": "新版"})
        await ev("loadState().catch(()=>{})")
        await asyncio.sleep(0.7)
        ok("一用功能就跳更新畫面", await ev("document.querySelectorAll('#updBar').length") == 1)
        await ev("document.querySelector('#updBar').remove()")
        ok("拿掉更新畫面：功能仍被拒絕", await ev("fetch('/api/state').then(r=>r.status)") == 503)
        await ev("loadState().catch(()=>{})")
        await asyncio.sleep(0.7)
        ok("再用功能又跳出來", await ev("document.querySelectorAll('#updBar').length") == 1)
        await ev("location.reload()")
        await asyncio.sleep(2)
        ok("重新整理：不送操作畫面，只剩更新", await ev("!document.querySelector('#btnExtract') && document.querySelectorAll('#updBar').length===1"))
        await shot("03-must-update")
        updater.AVAILABLE.clear()
        await ev("location.reload()")
        await asyncio.sleep(12)  # 過了剛開啟的 0／3／10 秒檢查
        ok("沒有新版：不跳", not await ev("!!document.querySelector('#updBar')"))
        updater.AVAILABLE.update({"version": "9.9.9", "zip": "u", "notes": "臨時更新"})
        for _ in range(17):
            await asyncio.sleep(1)
            if await ev("!!document.querySelector('#updBar')"):
                break
        ok("使用中有新版：不用操作，15 秒內自己跳", await ev("!!document.querySelector('#updBar')"))
        ok("頁面沒有 JS 錯誤", not errors, "; ".join(errors))


try:
    asyncio.run(main())
finally:
    proc.kill()
    srv.shutdown()
fails = [r for r in results if not r[1]]
print(f"\n{len(results) - len(fails)}/{len(results)} 通過")
