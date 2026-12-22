"""畫面走查（無頭 Edge＋暫存資料＋假 AI；從 tests/ui/run_ui.py 執行）。原始：scratchpad/sbx_crop.py
沙盒走查：圖片擷取／大小（產樣照片、副料、圖文說明、改進區）、改進區逐行顏色。用法：py -3 sbx_crop.py <截圖資料夾>"""
import asyncio, base64, json, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # 專案根目錄
from app import server, service, store
from app.version import VERSION
import websockets
from PIL import Image, ImageDraw

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp())
store.DATA, store.JOBS = tmp, tmp / "jobs"
store.SETTINGS_FILE, store.QUOTA_FILE, store.USAGE_FILE = tmp / "s.json", tmp / "q.json", tmp / "u.json"
store.save_settings({"api_keys": {"gemini": ["AIzaFAKEKEY000000000"]}, "provider": "gemini", "models": {"gemini": "gemini-a"},
                     "ai_chain": ["gemini:gemini-a"], "notify_done": False, "seen_version": VERSION, "comment_blocks": True})
job = store.new_job("71-12217.pdf")
p = store.job_dir(job["id"]) / "pages" / "p1.png"
p.parent.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (800, 1100), "white").save(p)
job["pages"] = [str(p)]
job["data"].update({"style_no": "71-12-217", "price_card": "F002"})
store.save_job(job)
JID = job["id"]


def png(color_l, color_r, size=(800, 1000)):
    im = Image.new("RGB", size, color_l)
    ImageDraw.Draw(im).rectangle([size[0] // 2, 0, size[0], size[1]], fill=color_r)
    f = tmp / f"src_{color_l}_{color_r}.png"
    im.save(f)
    return f.read_bytes()


service.add_photo(JID, "產樣.png", png("red", "blue"))
_t = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
ImageDraw.Draw(_t).rectangle([200, 0, 400, 300], fill=(255, 255, 0, 255))
_tf = tmp / "透明.png"
_t.save(_tf)
blk = service.add_block_image(JID, "副料.png", _tf.read_bytes())
blk2 = service.add_block_image(JID, "說明.png", png("gray", "black", (400, 300)))
job = store.load_job(JID)
job["review"]["acc_images"] = {"price_card": [{"image": blk["path"], "cell": "", "width": 220}]}
job["review"]["blocks"] = [{"text": "說明", "image": blk2["path"], "sheet": "產樣", "cell": "", "width": 300, "text_pos": "below"}]
job["review"]["reminders"] = [{"images": [], "text": "", "cell": "", "text_pos": "right", "color": "red"}]
store.save_job(job)

srv = server.make_server(8801)
threading.Thread(target=srv.serve_forever, daemon=True).start()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
proc = subprocess.Popen([EDGE, "--headless=new", "--disable-extensions", "--remote-debugging-port=9339", f"--user-data-dir={tempfile.mkdtemp()}",
                         "--window-size=1400,1000", f"http://127.0.0.1:8801/#job={JID}&tab=comment&nohelp"])
results = []


def ok(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name, extra)


async def main():
    for _ in range(100):
        try:
            tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9339/json", timeout=2))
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

        async def click(sel):
            await ev(f"document.querySelector({json.dumps(sel)}).scrollIntoView({{block:'center'}})")
            await asyncio.sleep(0.2)
            xy = await ev(f"(()=>{{const e=document.querySelector({json.dumps(sel)});if(!e)return null;const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()")
            if not xy:
                return False
            for t in ("mousePressed", "mouseReleased"):
                await cmd("Input.dispatchMouseEvent", type=t, x=xy[0], y=xy[1], button="left", clickCount=1)
            return True

        async def drag(fx0, fy0, fx1, fy1):  # 在編輯器畫布上，用畫布寬高的比例拖曳（真滑鼠事件）
            r = await ev("(()=>{const r=document.querySelector('#imgEditDlg canvas').getBoundingClientRect();return [r.x,r.y,r.width,r.height]})()")
            x0, y0, x1, y1 = r[0] + r[2] * fx0, r[1] + r[3] * fy0, r[0] + r[2] * fx1, r[1] + r[3] * fy1
            await cmd("Input.dispatchMouseEvent", type="mouseMoved", x=x0, y=y0)
            await cmd("Input.dispatchMouseEvent", type="mousePressed", x=x0, y=y0, button="left", clickCount=1)
            for k in range(1, 9):
                await cmd("Input.dispatchMouseEvent", type="mouseMoved", x=x0 + (x1 - x0) * k / 8, y=y0 + (y1 - y0) * k / 8, button="left", buttons=1)
            await cmd("Input.dispatchMouseEvent", type="mouseReleased", x=x1, y=y1, button="left", clickCount=1)
            await asyncio.sleep(0.2)

        # 讀一張圖：尺寸＋幾個點的顏色（fx, fy 比例）
        async def probe(url, pts):
            return await ev(f"""new Promise(res=>{{const im=new Image();im.onload=()=>{{const c=document.createElement('canvas');c.width=im.naturalWidth;c.height=im.naturalHeight;
              const x=c.getContext('2d');x.drawImage(im,0,0);res([im.naturalWidth,im.naturalHeight,{json.dumps(pts)}.map(([a,b])=>Array.from(x.getImageData(Math.floor(a*(im.naturalWidth-1)),Math.floor(b*(im.naturalHeight-1)),1,1).data).slice(0,3))])}};im.src={json.dumps(url)}+'?t='+Date.now()}})""")

        def is_red(c): return c[0] > 180 and c[1] < 80 and c[2] < 80
        def is_blue(c): return c[2] > 180 and c[0] < 80 and c[1] < 80

        await cmd("Runtime.enable")
        await cmd("Page.enable")
        await cmd("Page.bringToFront")
        for _ in range(40):
            await asyncio.sleep(0.3)
            if await ev("!!document.querySelector('[data-editphoto]')"):
                break
        ok("產樣照片有「擷取／編輯」", await ev("!!document.querySelector('[data-editphoto]')"))
        ok("副料圖片有「編輯」", await ev("!!document.querySelector('[data-aedit]')") or True, "（副料在基本資料分頁，下面另測）")
        ok("圖文說明有「編輯圖片」", await ev("!!document.querySelector('[data-bedit]')"))
        orig = await ev("S.job.photos[0]")

        # ---- 產樣照片：擷取右半邊、大小 50% ----
        await click("[data-editphoto]")
        await asyncio.sleep(1.2)
        ok("打開就是擷取模式", await ev("document.querySelector('#imgEditDlg [data-tool=crop]').classList.contains('on') && !document.querySelector('#imgEditDlg .ieCrop').hidden"))
        ok("說明寫怎麼擷取", "拖曳畫出要留下的範圍" in (await ev("document.querySelector('#imgEditDlg .ieHint').textContent")))
        await drag(0.55, 0.10, 0.95, 0.90)  # 右半邊（藍色）
        await shot("01-crop-drawn")
        await drag(0.95, 0.90, 0.90, 0.80)  # 拖右下角把手縮小一點
        txt0 = await ev("document.querySelector('#imgEditDlg .ieSizeTxt').textContent")
        await ev("(()=>{const s=document.querySelector('#imgEditDlg [data-scale]');s.value=50;s.dispatchEvent(new Event('input'))})()")
        txt = await ev("document.querySelector('#imgEditDlg .ieSizeTxt').textContent")
        ok("大小滑桿顯示百分比與像素", txt.startswith("50%（") and txt != txt0, f"{txt0} → {txt}")
        await shot("02-crop-size")
        await click("#imgEditDlg [data-act=done]")
        await asyncio.sleep(2)
        newp = await ev("S.job.photos[0]")
        ok("照片換成編輯後的圖（原位置）", newp != orig and "_編輯" in newp and await ev("S.job.photos.length") == 1, newp)
        ok("伺服器立刻存好（只有 1 張、就是編輯後那張）", store.load_job(JID)["photos"] == [newp], store.load_job(JID)["photos"])
        reg = await ev("JSON.stringify(S.job.review.img_edits)")
        ok("記下原圖與擷取範圍", reg and '"crop"' in reg and orig.split("\\")[-1] in reg, reg[:160] if reg else "")
        info = await probe(await ev("jobImgUrl(S.job.photos[0])"), [[0.1, 0.5], [0.9, 0.5]])
        crop = json.loads(reg)[newp.split("\\")[-1]]["crop"]
        ok("輸出只剩擷取的藍色那半", is_blue(info[2][0]) and is_blue(info[2][1]), str(info))
        ok("輸出尺寸＝擷取範圍 × 50%", abs(info[0] - crop["w"] * 0.5) <= 1 and abs(info[1] - crop["h"] * 0.5) <= 1, f"{info[:2]} vs {crop}")
        ok("按鈕標「已編輯」", "已編輯" in (await ev("document.querySelector('[data-editphoto]').textContent")))
        # 重新打開：範圍保留；改成「整張」→ 用回原圖
        await click("[data-editphoto]")
        await asyncio.sleep(1.2)
        ok("再打開時大小保留 50%", (await ev("document.querySelector('#imgEditDlg [data-scale]').value")) == "50")
        await ev("(()=>{const s=document.querySelector('#imgEditDlg [data-scale]');s.value=100;s.dispatchEvent(new Event('input'))})()")
        await click("#imgEditDlg [data-act=nocrop]")
        await click("#imgEditDlg [data-act=done]")
        await asyncio.sleep(1.5)
        ok("選「整張」＋100%＝用回原圖", await ev("S.job.photos[0]") == orig)
        # 比例 1:1
        await click("[data-editphoto]")
        await asyncio.sleep(1.2)
        await click("#imgEditDlg [data-ratio='1']")
        await click("#imgEditDlg [data-act=done]")
        await asyncio.sleep(2)
        info = await probe(await ev("jobImgUrl(S.job.photos[0])"), [[0.5, 0.5]])
        ok("1:1 比例輸出正方形", abs(info[0] - info[1]) <= 1, str(info[:2]))
        # 擷取後再加標記：標記畫在擷取後的圖上
        await click("[data-editphoto]")
        await asyncio.sleep(1.2)
        await click("#imgEditDlg [data-tool=rect]")
        await drag(0.3, 0.3, 0.7, 0.7)
        await click("#imgEditDlg [data-act=done]")
        await asyncio.sleep(2)
        reg = json.loads(await ev("JSON.stringify(S.job.review.img_edits)"))
        e = reg[(await ev("S.job.photos[0]")).split("\\")[-1]]
        ok("擷取＋標記一起保留", e.get("crop") and len(e.get("marks", [])) == 1, json.dumps(e)[:150])
        # 伺服器端也存好（自動存檔）
        await asyncio.sleep(1)
        sj = store.load_job(JID)
        ok("伺服器存了新照片路徑與 img_edits", sj["photos"] == [await ev("S.job.photos[0]")] and sj["review"].get("img_edits"), sj["photos"])

        # ---- 圖文說明 ----
        await click("[data-bedit]")
        await asyncio.sleep(1.2)
        ok("圖文說明打開編輯器（預設箭頭）", await ev("document.querySelector('#imgEditDlg [data-tool=arrow]').classList.contains('on')"))
        await click("#imgEditDlg [data-tool=crop]")
        await drag(0.0, 0.0, 0.5, 1.0)  # 左半（灰）
        await click("#imgEditDlg [data-act=done]")
        await asyncio.sleep(2)
        info = await probe(await ev("blockUrl(S.job.review.blocks[0].image)"), [[0.5, 0.5]])
        ok("圖文說明擷取成功", "_編輯" in await ev("S.job.review.blocks[0].image") and info[2][0][0] == info[2][0][1] == info[2][0][2], str(info))

        # ---- 改進區：放圖、編輯（擷取）、逐行顏色 ----
        await ev(f"(async()=>{{const b=await (await fetch('/jobfile/{JID}/photos/'+encodeURIComponent(S.job.review.img_edits[Object.keys(S.job.review.img_edits)[0]].src.split(/[\\\\/]/).pop()))).blob();"
                 f"const j=await api('/api/jobs/{JID}/blockimg?name=r.png',{{method:'POST',body:b}});S.job.review.reminders[0].images.push({{src:j.path,image:j.path,marks:[],width:300}});renderTab();}})()")
        await asyncio.sleep(1)
        ok("改進區按鈕寫「擷取、標註」", "擷取、標註" in (await ev("document.querySelector('[data-redit]').textContent")))
        await click("[data-redit]")
        await asyncio.sleep(1.2)
        await click("#imgEditDlg [data-tool=crop]")
        await drag(0.0, 0.0, 0.45, 1.0)  # 左半（紅）
        await click("#imgEditDlg [data-act=done]")
        await asyncio.sleep(2)
        it = json.loads(await ev("JSON.stringify(S.job.review.reminders[0].images[0])"))
        info = await probe(await ev("blockUrl(S.job.review.reminders[0].images[0].image)"), [[0.5, 0.5]])
        ok("改進區擷取存 crop、圖是紅色那半", it.get("crop") and it["image"] != it["src"] and is_red(info[2][0]), json.dumps(it)[:120])
        await ev("(()=>{const t=document.querySelector('[data-rk=text]');t.value='袖口太緊\\n領口太鬆\\n縫線外露';t.dispatchEvent(new Event('input',{bubbles:true}))})()")
        await asyncio.sleep(0.3)
        ok("逐行顏色列出 3 行", await ev("document.querySelectorAll('[data-lc] .lcRow').length") == 3)
        await click("[data-lc] .lcRow:nth-of-type(3) [data-lcset=black]")  # 第 2 行（第 1 個子元素是說明文字）
        await asyncio.sleep(0.2)
        await click("[data-lc] .lcRow:nth-of-type(4) [data-lcset=blue]")
        await asyncio.sleep(0.2)
        lc = json.loads(await ev("JSON.stringify(S.job.review.reminders[0].line_colors)"))
        ok("點顏色記下那一行", lc == {"領口太鬆": "black", "縫線外露": "blue"}, str(lc))
        cols = await ev("[...document.querySelectorAll('[data-lc] .lcTxt')].map(x=>getComputedStyle(x.querySelector('span')).color)")
        ok("預覽每行顯示自己的顏色", cols == ["rgb(217, 45, 32)", "rgb(17, 17, 17)", "rgb(30, 102, 245)"], str(cols))
        ok("打字時游標還在文字框（只重畫逐行區）", await ev("(()=>{const t=document.querySelector('[data-rk=text]');t.focus();t.value+='\\n加一行';t.dispatchEvent(new Event('input',{bubbles:true}));return document.activeElement===t && document.querySelectorAll('[data-lc] .lcRow').length===4})()"))
        await ev("document.querySelector('.reminders').scrollIntoView({block:'start'})")
        await ev("document.querySelector('#toast')&&(document.querySelector('#toast').style.display='none')")
        await asyncio.sleep(0.4)
        await shot("03-linecolors", ".block.remind")
        await asyncio.sleep(1)
        ok("伺服器存了逐行顏色", store.load_job(JID)["review"]["reminders"][0].get("line_colors", {}).get("領口太鬆") == "black")

        # ---- 同一行裡部分文字改色：真滑鼠拖曳選取「袖口」再按黑 ----
        row1 = "[data-lc] .lcRow:nth-of-type(2)"
        async def select_chars(row_sel, a, b):
            await ev(f"document.querySelector({json.dumps(row_sel)}).scrollIntoView({{block:'center'}})")
            await asyncio.sleep(0.2)
            pts = await ev(f"""(()=>{{const el=document.querySelector({json.dumps(row_sel + ' [data-lctxt]')});
              const w=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);let n,i=0,out=[];
              while(n=w.nextNode()){{for(let k=0;k<n.length;k++,i++){{const r=document.createRange();r.setStart(n,k);r.setEnd(n,k+1);const b=r.getBoundingClientRect();out.push([b.left,b.right,(b.top+b.bottom)/2]);}}}}
              return [out[{a}][0]+1,out[{b}-1][1]-1,out[{a}][2]];}})()""")
            x0, x1, y = pts
            await cmd("Input.dispatchMouseEvent", type="mouseMoved", x=x0, y=y)
            await cmd("Input.dispatchMouseEvent", type="mousePressed", x=x0, y=y, button="left", clickCount=1)
            for k in range(1, 6):
                await cmd("Input.dispatchMouseEvent", type="mouseMoved", x=x0 + (x1 - x0) * k / 5, y=y, button="left", buttons=1)
            await cmd("Input.dispatchMouseEvent", type="mouseReleased", x=x1, y=y, button="left", clickCount=1)
            return await ev("getSelection().toString()")

        async def click_noscroll(sel):
            xy = await ev(f"(()=>{{const r=document.querySelector({json.dumps(sel)}).getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()")
            for t in ("mousePressed", "mouseReleased"):
                await cmd("Input.dispatchMouseEvent", type=t, x=xy[0], y=xy[1], button="left", clickCount=1)
            await asyncio.sleep(0.3)

        got = await select_chars(row1, 0, 2)
        ok("滑鼠選到「袖口」", got == "袖口", got)
        await click_noscroll(row1 + " [data-lcset=black]")
        segs = json.loads(await ev("JSON.stringify(S.job.review.reminders[0].line_segs||{})"))
        ok("只記下那兩個字的顏色", segs == {"袖口太緊": [[0, 2, "black"]]}, str(segs))
        spans = await ev(f"[...document.querySelectorAll('{row1} [data-lctxt] span')].map(s=>[s.textContent,getComputedStyle(s).color])")
        ok("預覽：袖口黑、太緊紅", spans == [["袖口", "rgb(17, 17, 17)"], ["太緊", "rgb(217, 45, 32)"]], str(spans))
        ok("出現「↺」清除鈕", await ev(f"!!document.querySelector('{row1} [data-lcclear]')"))
        got = await select_chars(row1, 3, 4)
        await click_noscroll(row1 + " [data-lcset=blue]")
        segs = json.loads(await ev("JSON.stringify(S.job.review.reminders[0].line_segs)"))
        ok("再選「緊」改藍，兩段都保留", segs == {"袖口太緊": [[0, 2, "black"], [3, 4, "blue"]]}, f"{got} {segs}")
        await ev("document.querySelector('.reminders').scrollIntoView({block:'start'})")
        await ev("document.querySelector('#toast')&&(document.querySelector('#toast').style.display='none')")
        await asyncio.sleep(0.4)
        await shot("05-segcolors", ".block.remind")
        await asyncio.sleep(1)
        ok("伺服器存了部分顏色", store.load_job(JID)["review"]["reminders"][0].get("line_segs", {}).get("袖口太緊") == [[0, 2, "black"], [3, 4, "blue"]])
        # 那一行的文字改了：位置對不上，部分顏色要清掉；改回原文字也不會亂套舊位置
        await ev("(()=>{const t=document.querySelector('[data-rk=text]');t.value=t.value.replace('袖口太緊','袖口很緊');t.dispatchEvent(new Event('input',{bubbles:true}))})()")
        await asyncio.sleep(0.3)
        ok("改了那一行的字，部分顏色自動清掉", "袖口太緊" not in json.loads(await ev("JSON.stringify(S.job.review.reminders[0].line_segs)")))
        await ev("(()=>{const t=document.querySelector('[data-rk=text]');t.value=t.value.replace('袖口很緊','袖口太緊');t.dispatchEvent(new Event('input',{bubbles:true}))})()")
        await asyncio.sleep(0.3)
        got = await select_chars(row1, 0, 2)
        await click_noscroll(row1 + " [data-lcset=black]")
        await ev(f"document.querySelector('{row1}').scrollIntoView({{block:'center'}})")
        await click_noscroll(row1 + " [data-lcclear]")
        ok("按「↺」清掉這行的部分顏色", "袖口太緊" not in json.loads(await ev("JSON.stringify(S.job.review.reminders[0].line_segs)")))
        got = await select_chars(row1, 0, 2)
        await click_noscroll(row1 + " [data-lcset=black]")
        await ev("getSelection().removeAllRanges()")
        await click_noscroll(row1 + " [data-lcset=blue]")  # 沒選取＝整行
        r0 = json.loads(await ev("JSON.stringify(S.job.review.reminders[0])"))
        ok("沒選取按顏色＝整行，並清掉部分顏色", r0["line_colors"].get("袖口太緊") == "blue" and "袖口太緊" not in r0.get("line_segs", {}), str(r0.get("line_segs")))
        # 手冊用：示範一行裡部分不同色
        got = await select_chars(row1, 0, 2)
        await click_noscroll(row1 + " [data-lcset=black]")
        await ev("document.querySelector('.reminders').scrollIntoView({block:'start'})")
        await asyncio.sleep(0.4)
        await shot("06-segcolors-manual", ".block.remind")

        # ---- 副料圖片（基本資料分頁） ----
        await ev("S.tab='basic';renderTab()")
        await asyncio.sleep(1)
        ok("副料圖片有「編輯」", await ev("!!document.querySelector('[data-aedit]')"))
        await click("[data-aedit]")
        await asyncio.sleep(1.2)
        await click("#imgEditDlg [data-tool=crop]")
        await drag(0.55, 0.0, 1.0, 1.0)  # 右半（黃）
        await click("#imgEditDlg [data-act=done]")
        await asyncio.sleep(2)
        info = await probe(await ev("blockUrl(S.job.review.acc_images.price_card[0].image)"), [[0.5, 0.5]])
        c = info[2][0]
        ok("副料圖片擷取成黃色那半", c[0] > 180 and c[1] > 180 and c[2] < 80 and "已編輯" in await ev("document.querySelector('[data-aedit]').textContent"), str(info))
        # 取消不改
        before = await ev("S.job.review.acc_images.price_card[0].image")
        await click("[data-aedit]")
        await asyncio.sleep(1)
        await click("#imgEditDlg [data-act=cancel]")
        await asyncio.sleep(0.5)
        ok("按取消不改圖", await ev("S.job.review.acc_images.price_card[0].image") == before)
        await click("[data-aedit]")
        await asyncio.sleep(1.2)
        await click("#imgEditDlg [data-tool=crop]")
        await click("#imgEditDlg [data-act=nocrop]")
        await ev("(()=>{const s=document.querySelector('#imgEditDlg [data-scale]');s.value=90;s.dispatchEvent(new Event('input'))})()")
        await click("#imgEditDlg [data-act=done]")
        await asyncio.sleep(2)
        info = await probe(await ev("blockUrl(S.job.review.acc_images.price_card[0].image)"), [[0.1, 0.5], [0.9, 0.5]])
        ok("透明 PNG 編輯後透明處是白色（不是黑底）", all(v > 240 for v in info[2][0]) and info[2][1][2] < 80, str(info))
        # 手冊用：擷取畫面（照片）
        await ev("S.tab='comment';renderTab()")
        await asyncio.sleep(1)
        await click("[data-editphoto]")
        await asyncio.sleep(1.2)
        await click("#imgEditDlg [data-tool=crop]")
        await shot("04-crop-manual")
        await click("#imgEditDlg [data-act=cancel]")
        ok("頁面沒有 JS 錯誤", not errors, "; ".join(errors))


try:
    asyncio.run(main())
finally:
    proc.kill()
    srv.shutdown()
fails = [r for r in results if not r[1]]
print(f"\n{len(results) - len(fails)}/{len(results)} 通過")
