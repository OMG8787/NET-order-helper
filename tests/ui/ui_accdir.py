"""畫面走查（無頭 Edge＋暫存資料＋假 AI；從 tests/ui/run_ui.py 執行）。原始：scratchpad/sbx_aid.py
沙盒走查：設定頁副料資料夾「選擇資料夾／選一張圖片」按鈕、即時檢查（✔／✘）、選圖自動帶資料夾與副檔名、子資料夾找圖。
選擇視窗換成假的（不在桌面真的跳視窗）。用法：py -3 sbx_aid.py <截圖資料夾>"""
import asyncio, base64, json, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # 專案根目錄
from app import accimg, pickdlg, server, store
import websockets
from PIL import Image

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp())
store.DATA, store.JOBS = tmp, tmp / "jobs"
store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE = tmp / "s.json", tmp / "q.json", tmp / "u.json"
lib = tmp / "公檔" / "主標&價卡"
(lib / "2026價卡").mkdir(parents=True)
for n in ("F001", "F002", "F003"):
    Image.new("RGB", (60, 40), "orange").save(lib / "2026價卡" / f"{n}.jpg")
Image.new("RGB", (60, 40), "skyblue").save(lib / "CL-283.png")
webp = tmp / "掛卡" / "T01.webp"
webp.parent.mkdir()
Image.new("RGB", (60, 40), "pink").save(webp)
store.save_settings({"api_keys": {"gemini": ["AIzaFAKEKEY000000000"]}, "provider": "gemini", "models": {"gemini": "gemini-a"},
                     "ai_chain": ["gemini:gemini-a"], "notify_done": False, "seen_version": __import__("app.version").version.VERSION,
                     "acc_img_exts": ["png", "jpg", "jpeg"],
                     "acc_img_dirs": [{"key": "price_card", "dir": str(lib)}, {"key": "main_label", "dir": r"\\192.168.3.247\公檔\沒有這個"}]})
calls = []
pickdlg.pick_folder = lambda d="": calls.append(("folder", d)) or str(lib)
pickdlg.pick_image = lambda d="", exts=(): calls.append(("image", d, tuple(exts))) or str(webp)

srv = server.make_server(8800)
threading.Thread(target=srv.serve_forever, daemon=True).start()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
proc = subprocess.Popen([EDGE, "--headless=new", "--disable-extensions", "--remote-debugging-port=9338", f"--user-data-dir={tempfile.mkdtemp()}",
                         "--window-size=1400,1000", "http://127.0.0.1:8800/#nohelp"])
results = []


def ok(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name, extra)


async def main():
    for _ in range(100):
        try:
            tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9338/json", timeout=2))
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

        async def shot(name, sel=None, pad=6):
            kw = {}
            if sel:
                r = await ev(f"(()=>{{const e=document.querySelector({json.dumps(sel)});const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]}})()")
                kw["clip"] = {"x": max(0, r[0] - pad), "y": max(0, r[1] - pad), "width": r[2] + 2 * pad, "height": r[3] + 2 * pad, "scale": 1}
            r = await cmd("Page.captureScreenshot", format="jpeg", quality=85, **kw)
            (OUT / f"{name}.jpg").write_bytes(base64.b64decode(r["data"]))

        stat = lambda i: ev(f"document.querySelectorAll('.aidTable .aidStat')[{i}].textContent")
        await cmd("Runtime.enable")
        await asyncio.sleep(3)
        await ev("openSettings()")
        await asyncio.sleep(1.5)
        ok("每列有「選擇資料夾」「選一張圖片」", await ev("document.querySelectorAll('.aidTable [data-aidpick]').length") == 4)
        ok("說明寫本機或網路芳鄰、不是雲端", await ev("document.querySelector('fieldset[data-sec=acc_img]').textContent.includes('網路芳鄰')"))
        for _ in range(30):
            if not (await stat(1)).startswith("檢查中"):
                break
            await asyncio.sleep(0.5)
        s0, s1 = await stat(0), await stat(1)
        ok("打得開的資料夾顯示 ✔ 與張數（含子資料夾）", s0.startswith("✔") and "1 張" in s0 and "子資料夾另有 3 張" in s0, s0)
        ok("打不開的顯示 ✘ 與原因", s1.startswith("✘") and ("打不開" in s1 or "沒有回應" in s1), s1)
        ok("鎖住時按鈕不能按", await ev("document.querySelector('.aidTable [data-aidpick]').closest('fieldset').disabled"))
        await ev("document.querySelector('fieldset[data-sec=acc_img] .editBtn').click()")
        await asyncio.sleep(0.3)
        # 第 2 列按「選一張圖片」→ 帶入圖片所在資料夾、副檔名加 webp
        await ev("document.querySelectorAll('.aidTable [data-aidpick=image]')[1].click()")
        await asyncio.sleep(1.5)
        ok("選圖片後帶入它的資料夾", await ev("document.querySelectorAll('.aidTable [name=aid_dir]')[1].value") == str(webp.parent))
        ok("副檔名自動加上 webp", await ev("document.querySelector('[name=acc_img_exts]').value") == "png,jpg,jpeg,webp")
        s1 = await stat(1)
        ok("選完馬上重新檢查", s1.startswith("✔") and "T01" in s1, s1)
        ok("送給視窗的是目前路徑與副檔名", calls and calls[-1][0] == "image" and "jpg" in calls[-1][2], str(calls[-1:]))
        # 新增一列 → 選擇資料夾
        await ev("document.querySelector('#btnAddAid').click()")
        await ev("document.querySelectorAll('.aidTable [data-aidpick=folder]')[2].click()")
        await asyncio.sleep(1.5)
        ok("選擇資料夾帶入路徑", await ev("document.querySelectorAll('.aidTable [name=aid_dir]')[2].value") == str(lib))
        ok("顯示「已修改」", await ev("!document.querySelector('fieldset[data-sec=acc_img] .secMark').hidden"))
        await ev("document.querySelector('fieldset[data-sec=acc_img]').scrollIntoView({block:'center'})")
        await ev("document.querySelector('#toast')&&(document.querySelector('#toast').style.display='none')")
        await asyncio.sleep(0.4)
        # 手冊會公開：截圖用範例路徑（不露出這台電腦的使用者資料夾）；✔ 提示是上面實際檢查的結果
        await ev(r"""(()=>{const t=document.querySelectorAll('.aidTable tr');t[3]&&t[3].remove();
          const v=['D:\\ABC\\主標&價卡','D:\\ABC\\掛卡'];document.querySelectorAll('.aidTable [name=aid_dir]').forEach((i,k)=>i.value=v[k]||i.value);})()""")
        await asyncio.sleep(0.2)
        await shot("30-accimg", "fieldset[data-sec=acc_img]")
        await ev("document.querySelector('#btnAddAid').click()")
        await ev(f"document.querySelectorAll('.aidTable [name=aid_dir]')[2].value={json.dumps(str(lib))}")
        # 貼上打錯的路徑 → ✘
        await ev("(()=>{const i=document.querySelectorAll('.aidTable [name=aid_dir]')[2];i.value='D:\\\\打錯的\\\\資料夾';i.dispatchEvent(new Event('change',{bubbles:true}))})()")
        await asyncio.sleep(1)
        s2 = await stat(2)
        ok("手打錯的路徑馬上顯示 ✘", s2.startswith("✘"), s2)
        ok("頁面沒有 JS 錯誤", not errors, "; ".join(errors))
    s = dict(store.load_settings(), acc_img_dirs=[{"key": "price_card", "dir": str(lib)}])
    ok("子資料夾裡的 F002 找得到", accimg.find(s, "price_card", "F002") == lib / "2026價卡" / "F002.jpg")


try:
    asyncio.run(main())
finally:
    proc.kill()
    srv.shutdown()
fails = [r for r in results if not r[1]]
print(f"\n{len(results) - len(fails)}/{len(results)} 通過")
