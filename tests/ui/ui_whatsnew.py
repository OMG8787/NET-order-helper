"""畫面走查（無頭 Edge＋暫存資料＋假 AI；從 tests/ui/run_ui.py 執行）。原始：scratchpad/sbx_news.py
沙盒走查：更新後導覽（從舊版更新上來 → 更新完畢 → 設定頁逐項確認、不能跳過 → 記下版號、重開不再跳）；
新安裝不跳；預估表「不到 1 份」。用法：py -3 sbx_news.py <截圖資料夾>"""
import asyncio, base64, json, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # 專案根目錄
from app import ai, server, store
from app.version import VERSION
import websockets

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp())
store.DATA, store.JOBS = tmp, tmp / "jobs"
store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE = tmp / "s.json", tmp / "q.json", tmp / "u.json"
store.save_settings({"api_keys": {"gemini": ["AIzaFAKEKEY000000000", "AIzaFAKEKEY111111111"]}, "provider": "gemini",
                     "models": {"gemini": "gemini-a"}, "backup_models": {"gemini": ""}, "ai_chain": ["gemini:gemini-a"],
                     "free_limits": {"gemini": {"gemini-a": 6}}, "notify_done": False})
# 每份 4 次呼叫；金鑰1 今天已用 4 次 → 剩 2 次，不到 1 份
now = time.time()
for i in range(4):
    store.add_call({"run": "j1-1", "job": "j1", "prov": "gemini", "model": "gemini-a", "total": 1000}, 90, now=now - 100 + i)
    store.add_usage("gemini", ai.key_fp("AIzaFAKEKEY000000000"), "gemini-a", {"total": 1000}, None, ai.quota_day("gemini", now))

srv = server.make_server(8799)
threading.Thread(target=srv.serve_forever, daemon=True).start()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
proc = subprocess.Popen([EDGE, "--headless=new", "--disable-extensions", "--remote-debugging-port=9337", f"--user-data-dir={tempfile.mkdtemp()}",
                         "--window-size=1400,1000", "http://127.0.0.1:8799/"])
results = []


def ok(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name, extra)


async def main():
    for _ in range(100):
        try:
            tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9337/json", timeout=2))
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

        async def wait_tour():
            for _ in range(40):
                await asyncio.sleep(0.25)
                if await ev("!!document.querySelector('#tour h3')?.textContent"):
                    return True
            return False

        await cmd("Runtime.enable")
        await cmd("Page.enable")
        await cmd("Page.bringToFront")
        ok("從舊版更新上來：跳出導覽", await wait_tour())
        title = await ev("document.querySelector('#tour h3').textContent")
        ok("第一步是更新完畢", title == f"✔ 已更新到 v{VERSION}，更新完畢", title)
        ok("沒有「結束教學」", await ev("document.querySelector('#tour .tourSkip').hidden"))
        ok("按鈕寫「確認，下一項」", await ev("document.querySelector('#tour .tourNext').textContent") == "確認，下一項")
        ok("小助手沒有同時打開", await ev("!document.querySelector('#helper') || document.querySelector('#helper').hidden || !document.querySelector('#helper').classList.contains('open')"))
        await shot("01-updated")
        await cmd("Input.dispatchKeyEvent", type="keyDown", key="Escape", code="Escape", windowsVirtualKeyCode=27)
        await cmd("Input.dispatchKeyEvent", type="keyUp", key="Escape", code="Escape", windowsVirtualKeyCode=27)
        await asyncio.sleep(0.3)
        ok("Esc 關不掉", await ev("!!document.querySelector('#tour')?.isConnected"))
        total = int((await ev("document.querySelector('#tour .tourStep').textContent")).split("/")[1])
        seen = []
        for k in range(1, total):
            await click("#tour .tourNext")
            await asyncio.sleep(1.2)
            t = await ev("document.querySelector('#tour h3').textContent")
            vis = await ev("getComputedStyle(document.querySelector('#tour .tourHole')).display !== 'none'")
            seen.append((t, vis, await ev("$('#settingsDlg').open")))
            await shot(f"{k + 1:02d}-step")
        print(seen)
        names = [t for t, _, _ in seen]
        for want in ("副料資料圖片路徑", "評語自主學習", "逾時", "工作畫面", "不到 1 份", "推算上限"):
            ok(f"有「{want}」這一項", any(want in t for t in names))
        ok("有框選的項目都在設定頁、框得到", all(v and o for t, v, o in seen if any(w in t for w in ("副料資料", "評語自主", "逾時", "不到", "推算"))), str(seen))
        ok("未確認完前沒記版號", store.load_settings().get("seen_version") != VERSION)
        ok("預估表顯示「不到 1 份（還可呼叫 2 次）」", await ev("document.querySelector('.statsBox').textContent.includes('不到 1 份（還可呼叫 2 次）')"))
        ok("右下角提示", await ev("document.querySelector('#quotaChip').textContent"), await ev("document.querySelector('#quotaChip').textContent"))
        await click("#tour .tourNext")  # 完成
        await asyncio.sleep(1)
        ok("完成後導覽關閉", not await ev("!!document.querySelector('#tour')?.isConnected"))
        ok("完成後設定頁關閉", not await ev("$('#settingsDlg').open"))
        ok("記下版號", store.load_settings().get("seen_version") == VERSION, store.load_settings().get("seen_version"))
        await ev("location.reload()")
        await asyncio.sleep(3)
        ok("重開不再跳", not await ev("!!document.querySelector('#tour h3')?.textContent"))
        # ---- 本次更新導覽（重看） ----
        ok("記下更新前的版號 seen_from", store.load_settings().get("seen_from") == "1.3.0", store.load_settings().get("seen_from"))
        ok("首頁有「本次更新導覽」", await ev("!!document.querySelector('#btnWhatsNew2')"))
        await click("#btnWhatsNew2")
        ok("按下去跳出重看導覽", await wait_tour())
        t = await ev("document.querySelector('#tour h3').textContent")
        ok("標題是本次更新導覽", t == f"本次更新導覽（v{VERSION}）", t)
        ok("重看可以結束（有結束教學）", not await ev("document.querySelector('#tour .tourSkip').hidden"))
        ok("按鈕寫「下一項」", await ev("document.querySelector('#tour .tourNext').textContent") == "下一項")
        n2 = int((await ev("document.querySelector('#tour .tourStep').textContent")).split("/")[1])
        ok("項目數跟第一次一樣（從 1.3.0 之後）", n2 == total, f"{n2} vs {total}")
        await click("#tour .tourNext")
        await asyncio.sleep(1.2)
        good = False
        for _ in range(16):
            good = await ev("$('#settingsDlg').open && !document.querySelector('#tour').classList.contains('moving') && getComputedStyle(document.querySelector('#tour .tourHole')).display !== 'none'")
            if good:
                break
            await asyncio.sleep(0.25)
        ok("重看也會帶到設定頁框出項目", good, await ev("document.querySelector('#tour h3').textContent"))
        await shot("20-replay")
        await click("#tour .tourSkip")
        await asyncio.sleep(0.5)
        ok("按結束教學就關掉", not await ev("!!document.querySelector('#tour')?.isConnected"))
        ok("重看不改已確認的版號", store.load_settings().get("seen_version") == VERSION)
        await ev("$('#settingsDlg').open && $('#settingsDlg').close()")
        await ev("toggleHelper(true)")
        await asyncio.sleep(0.5)
        ok("操作小助手也有「本次更新導覽」", await ev("!!document.querySelector('#btnWhatsNew')"))
        await ev("document.querySelector('#btnWhatsNew').scrollIntoView({block:'center'})")
        await asyncio.sleep(0.3)
        print("小助手按鈕位置", await ev("JSON.stringify(document.querySelector('#btnWhatsNew').getBoundingClientRect())"))
        await click("#btnWhatsNew")
        ok("從小助手也能開", await wait_tour() and (await ev("document.querySelector('#tour h3').textContent")).startswith("本次更新導覽"))
        await ev("Tour.end()")
        # 沒有 seen_from（例：新安裝）：只列這一版的項目
        s = store.load_settings(); s.pop("seen_from", None)
        store.SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        await ev("loadState()")
        await asyncio.sleep(0.5)
        await ev("replayWhatsNew()")
        if await ev("WHATS_NEW.some(x=>x.ver===S.version)"):
            await wait_tour()
            n3 = int((await ev("document.querySelector('#tour .tourStep').textContent")).split("/")[1])
            ok("沒有紀錄時只列這一版的項目", n3 < total and (await ev("WHATS_NEW.map(x=>x.ver).filter(v=>verNum(v)<verNum(S.version)).sort((a,b)=>verNum(b)-verNum(a))[0]")) + " 之後" in await ev("document.querySelector('#tour .tourText').textContent"), f"{n3} 步")
        else:  # 這一版沒有新功能項目（例 1.3.7 暫時關閉）：只提示，不跳空的導覽
            await asyncio.sleep(0.5)
            ok("這版沒有新功能：只提示、不跳導覽", await ev("!document.querySelector('#tour h3')?.textContent && document.querySelector('#toast').textContent.includes('沒有需要說明的新功能')"))
        await ev("Tour.end()")
        # 新安裝（沒有金鑰、沒有 seen_version）：不跳、直接記下版號
        s = store.load_settings(); s.pop("seen_version", None); s["api_keys"] = {}
        store.SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        await ev("location.reload()")
        await asyncio.sleep(3)
        ok("新安裝不跳更新導覽", not await ev("(document.querySelector('#tour h3')?.textContent||'').includes('已更新')"))
        ok("新安裝記下版號", store.load_settings().get("seen_version") == VERSION)
        ok("頁面沒有 JS 錯誤", not errors, "; ".join(errors))


try:
    asyncio.run(main())
finally:
    proc.kill()
    srv.shutdown()
fails = [r for r in results if not r[1]]
print(f"\n{len(results) - len(fails)}/{len(results)} 通過")
