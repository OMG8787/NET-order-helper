"""本機網頁伺服器（只綁 127.0.0.1）：提供畫面與 /api。"""
import json
import mimetypes
import os
import socket
import traceback
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import acc, accimg, ai, defaults, glossary, learn, service, store, updater
from .version import VERSION

WEB = Path(__file__).parent / "web"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # 安靜
        pass

    # ---------- 工具 ----------
    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path):
        path = Path(path)
        if not path.is_file():
            return self._json({"error": "找不到檔案"}, 404)
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _index(self):
        """首頁；上鎖中（暫時關閉、有新版還沒更新）只送全黑遮罩（不送操作畫面，用開發工具拿掉遮罩也沒有東西可按）。"""
        html = (WEB / "index.html").read_text(encoding="utf-8")
        reason = self._lock_reason()
        if reason:
            mask = f'<div id="closedMask" role="alert"><p>{escape(reason)}</p></div>'
            js = "".join(f'<script src="/static/{f}"></script>' for f in ("core.js", "app.js"))  # 只為了檢查新版
            html = html.partition("<body>")[0] + f"<body>{mask}{js}</body></html>"
        data = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        return self._raw

    def _jbody(self):
        b = self._body()
        return json.loads(b.decode("utf-8")) if b else {}

    def _guard(self):
        # 只接受本機頁面送來的請求，避免其他網站跨站呼叫本機 API
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        return origin is None or origin == f"http://{host}"

    def _route(self, method):
        # 一進來就收完送來的內容：沒收完就回覆（拒絕、找不到工作）Windows 會直接斷線，畫面會誤以為程式關了
        n = int(self.headers.get("Content-Length") or 0)
        self._raw = self.rfile.read(n) if n else b""
        url = urlparse(self.path)
        parts = [unquote(p) for p in url.path.strip("/").split("/") if p]
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if method != "GET" and not self._guard():
            return self._json({"error": "拒絕跨站請求"}, 403)
        try:
            return self._dispatch(method, parts, q)
        except ai.Cancelled:  # 使用者按了停止：畫面早已關閉等待，這裡只回一句
            return self._json({"error": "已停止", "cancelled": True}, 409)
        except ai.AIError as e:
            return self._json({"error": str(e)}, 502)
        except (ValueError, KeyError, FileNotFoundError) as e:
            return self._json({"error": str(e)}, 400)
        except Exception as e:
            traceback.print_exc()
            return self._json({"error": f"{type(e).__name__}: {e}"}, 500)

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")

    def do_DELETE(self):
        self._route("DELETE")

    # ---------- 路由 ----------
    def _glossary(self, method, p):
        if method == "GET" and not p:
            return dict(glossary.load(), labels=defaults.GLOSS_FIELDS)
        if method == "POST" and p == ["export"]:  # 只有校正檔＋API 紀錄（不含設定與金鑰），給使用者回傳
            return glossary.export_pack(VERSION)
        b, g = self._jbody(), glossary.load()
        if method == "POST" and p == ["terms"]:
            glossary.set_terms(g, b.get("rows"))
        elif method == "POST" and p == ["pending"]:
            glossary.resolve_pending(g, b.get("value", ""), b.get("field", ""), b.get("action", ""), b.get("term", ""))
        elif method == "POST" and p == ["edit"]:
            glossary.classify(g, b.get("id", ""), b.get("status", ""), b.get("term", ""), b.get("alias", ""))
        else:
            raise ValueError("沒有這個動作")
        return dict(glossary.save(g), labels=defaults.GLOSS_FIELDS)

    def _lock_reason(self):
        """上鎖原因；空字串＝可以用。①暫時關閉（version.CLOSED）②查到新版還沒更新。"""
        a = updater.AVAILABLE
        return self.server.closed or (f"有新版 v{a['version']}，更新後才能繼續使用" if a else "")

    def _locked(self, method, p):
        """真正的鎖在這裡，不靠畫面（使用者：「不要那種開啟開發工具把遮這關掉就可以用」「之後的必須更新也要做相同的，沒更新就不能使用」）。
        只放行首頁、靜態檔與更新；查到新版那一刻已經開著的工作，另外放行自動存檔、看進度、停止，才不會掉資料。"""
        if not self._lock_reason() or p == ["api", "update"]:
            return False
        if method == "GET" and (not p or p[0] in ("index.html", "static")):
            return False
        job_end = len(p) == 4 and p[:2] == ["api", "jobs"] and (method, p[3]) in (("POST", "save"), ("GET", "progress"), ("POST", "cancel"))
        return bool(self.server.closed) or not job_end

    def _dispatch(self, method, p, q):
        if self._locked(method, p):
            return self._json({"error": self._lock_reason(), "locked": True}, 503)
        if method == "GET" and (not p or p[0] in ("index.html",)):
            return self._index()
        if method == "GET" and p[0] == "static":
            target = (WEB / "/".join(p[1:])).resolve()
            if WEB.resolve() not in target.parents:
                return self._json({"error": "不允許"}, 403)
            return self._file(target)
        if method == "GET" and p[0] == "jobfile":  # /jobfile/<id>/<相對路徑>
            base = store.job_dir(p[1]).resolve()
            target = (base / "/".join(p[2:])).resolve()
            if base not in target.parents:
                return self._json({"error": "不允許"}, 403)
            return self._file(target)
        if method == "GET" and p[0] == "acclib" and len(p) == 2:  # 副料範本的圖片（設定頁顯示）
            target = (acc.lib_dir() / p[1]).resolve()
            if acc.lib_dir().resolve() not in target.parents:
                return self._json({"error": "不允許"}, 403)
            return self._file(target)
        if p[0] != "api":
            return self._json({"error": "not found"}, 404)
        p = p[1:]

        if p == ["state"]:
            return self._json({"settings": _public(store.load_settings()), "jobs": store.list_jobs(), "version": VERSION})
        if p == ["acc-dir", "check"] and method == "POST":  # 設定頁副料資料夾：打不打得開、有幾張圖（用畫面上還沒存的副檔名）
            b = self._jbody()
            return self._json(accimg.check_dir(b.get("dir"), {"acc_img_exts": b.get("exts") or []}))
        if p == ["acc-dir", "pick"] and method == "POST":  # 設定頁「選擇資料夾…」「選一張圖片…」：開這台電腦的系統視窗
            b = self._jbody()
            from . import pickdlg
            try:
                if b.get("kind") == "image":
                    f = pickdlg.pick_image(b.get("dir"), accimg.exts({"acc_img_exts": b.get("exts") or []}))
                    return self._json({"dir": str(Path(f).parent) if f else "", "ext": Path(f).suffix.lstrip(".").lower() if f else "",
                                       "name": Path(f).stem if f else ""})
                return self._json({"dir": pickdlg.pick_folder(b.get("dir"))})
            except Exception as e:
                return self._json({"error": f"開不了選擇視窗：{e}。請直接貼上資料夾路徑（檔案總管上方網址列複製）。"}, 500)
        if p == ["seen-version"] and method == "POST":  # 更新後導覽全部確認完（或新安裝）：記下這版，下次開啟不再跳
            b = self._jbody()  # from＝更新前的版號（「本次更新導覽」重看時從這版之後的項目列出）
            store.save_settings({"seen_version": VERSION, **({"seen_from": str(b["from"])} if b.get("from") else {})})
            return self._json({"ok": True})
        if p == ["update"] and method == "GET":  # 畫面上方「有新版」提示：背景查到才有
            a = updater.AVAILABLE
            return self._json({"current": VERSION, "available": {"version": a["version"], "notes": a.get("notes", "")} if a else None})
        if p == ["update"] and method == "POST":  # 使用者按了「現在更新」：下載換檔，回應後結束程式（換檔批次檔會開新版）
            try:
                updater.apply_update()
            except Exception as e:
                return self._json({"error": str(e)}, 500)
            import threading
            threading.Timer(1.5, os._exit, args=(0,)).start()
            return self._json({"ok": True})
        if p and p[0] == "glossary":  # 設定頁「字元辨識」：名詞庫、待確認新名詞、手改紀錄（都立即生效）
            return self._json(self._glossary(method, p[1:]))
        if p == ["acc-templates", "delete"] and method == "POST":  # 設定頁「副料範本」刪除
            b = self._jbody()
            return self._json({"templates": acc.delete_template(b.get("category", ""), b.get("name", ""))})
        if p == ["settings"] and method == "POST":
            new = self._jbody()
            cur = store.load_settings()
            picked = {}  # 每家：畫面上第幾項＝哪一支金鑰（使用順序的「@第幾支」換成金鑰指紋用）
            if "api_keys" in new:  # 畫面只看得到遮罩：每家送回 [{keep: 原本第幾支, name} 或 {new: 新金鑰, name}…]，依順序重組
                keys, names = dict(cur["api_keys"]), dict(cur.get("key_names") or {})
                for k, v in new["api_keys"].items():
                    keys[k] = store.merge_keys(cur["api_keys"].get(k, ""), v)
                    if new.get("clear_keys", {}).get(k):  # 舊版畫面的「清除」
                        keys[k] = []
                    picked[k] = store.resolve_key_items(cur["api_keys"].get(k, ""), v) if isinstance(v, list) else []
                    for it, key in zip(v if isinstance(v, list) else [], picked[k]):
                        if key and isinstance(it, dict) and "name" in it:  # 金鑰名稱（例：VIVI的金鑰）
                            nm = str(it.get("name") or "").strip()[:40]
                            names[ai.key_fp(key)] = nm
                live = {ai.key_fp(x) for v in keys.values() for x in store.key_list(v)}
                new["key_names"] = {fp: nm for fp, nm in names.items() if nm and fp in live}
                new["api_keys"] = keys
            if "ai_chain" in new:  # 「服務商:模型@第幾支」→「服務商:模型#金鑰指紋」；金鑰已不在＝不指定（全部依序）
                keys = new.get("api_keys") or cur["api_keys"]
                new["ai_chain"] = [_chain_key(x, picked, keys) for x in new["ai_chain"] or []]
            for ck in [k for k in store.CUSTOM_AI if k in new]:  # 複檢／字元辨識另設的金鑰：空白或遮罩＝保留原值
                va, old = dict(new[ck] or {}), dict(cur.get(ck) or {})
                kv = str(va.get("key") or "").strip()
                va["key"] = "" if va.get("clear_key") else (old.get("key", "") if not kv or kv.startswith("已設定") else kv)
                va.pop("clear_key", None)
                new[ck] = va
            if "models" in new:  # 存檔時就把顯示名稱轉成 API 用的 ID，畫面上看得到修正後的值
                new["models"] = {k: ai.normalize_model(k, v) for k, v in new["models"].items()}
            if "backup_models" in new:
                new["backup_models"] = {k: ",".join(x for x in (ai.normalize_model(k, b) for b in str(v).split(",")) if x)
                                        for k, v in new["backup_models"].items()}
            new.pop("providers", None)
            new.pop("clear_keys", None)
            return self._json({"settings": _public(store.save_settings(new))})
        if p == ["settings", "export"] and method == "POST":  # 換電腦用：整份設定＋範本＋校正檔＋API 紀錄；含金鑰所以只用 POST
            b = self._jbody()
            parts = b.get("parts") if isinstance(b.get("parts"), list) else None  # 勾選的區塊；沒給＝全部
            return self._json(glossary.export_settings(bool(b.get("keys", True)), VERSION, parts))
        if p == ["settings", "import"] and method == "POST":
            b = self._jbody()  # {"file": 設定檔內容, "parts": [要匯入的區塊]}；舊畫面直接送設定檔＝全部匯入
            if b.get("peek"):  # 只看檔案裡有哪些區塊，不匯入
                f = b.get("file")
                if not isinstance(f, dict) or f.get("format") != store.EXPORT_FORMAT:
                    raise ValueError("這不是 NET 製單助手匯出的設定檔")
                return self._json({"parts": store.file_parts(f)})
            if isinstance(b.get("file"), dict):
                r = glossary.import_settings(b["file"], b.get("parts") if isinstance(b.get("parts"), list) else None)
            else:
                r = glossary.import_settings(b)
            r["settings"] = _public(r["settings"])
            return self._json(r)
        if p == ["settings", "reset"] and method == "POST":
            field = self._jbody().get("field")
            d = defaults.default_settings()
            if field not in d:
                raise ValueError("沒有這個設定")
            return self._json({"settings": _public(store.save_settings({field: d[field]}))})
        if p == ["test-key"] and method == "POST":  # 每家、每支金鑰各測一次（使用順序裡這家的第一個模型）
            s, results = store.load_settings(), []
            for prov in ai.keyed_providers(s):
                for ki, key in enumerate(ai.keys_of(s, prov)):
                    first = (ai.provider_models(s, prov) or [""])[0]
                    one = dict(s, api_keys={prov: [key]}, ai_chain=[f"{prov}:{first}"])
                    row = {"provider": defaults.PROVIDERS.get(prov, {}).get("label", prov), "key": ki + 1}
                    try:
                        _, info = service.call_ai(ai.test_key, one)
                        row.update(ok=True, note=service.ai_note(info))
                    except ai.AIError as e:
                        row.update(ok=False, note=service.err_line(e))
                    results.append(row)
            if not results:
                raise ValueError("還沒有填任何 API Key")
            return self._json({"results": results})
        if p == ["quota", "reset"] and method == "POST":
            store.clear_quota(self._jbody().get("provider"))
            return self._json({"settings": _public(store.load_settings())})
        if p == ["list-models"] and method == "POST":  # 每家有金鑰的都查（用第一支金鑰）
            s = store.load_settings()
            saved, got, errors = dict(s.get("online_models") or {}), {}, []
            for prov in ai.keyed_providers(s):
                if not ai.keys_of(s, prov):
                    continue
                try:
                    saved[prov] = got[prov] = ai.list_models(s, prov)
                except ai.AIError as e:
                    errors.append(service.err_line(e))
            if not got and errors:
                raise ai.AIError("；".join(errors))
            if not got:
                raise ValueError("還沒有填任何 API Key")
            store.save_settings({"online_models": saved})  # 記住抓到的清單，下次打開設定頁直接列出
            return self._json({"models": got, "errors": errors})
        if p == ["upload"] and method == "POST":
            return self._json(service.add_file(q.get("name", "file"), self._body(), q.get("type", "")))
        if p == ["open-output"] and method == "POST":
            out = Path(store.load_settings()["output_dir"])
            out.mkdir(parents=True, exist_ok=True)
            os.startfile(out)
            return self._json({"ok": True})
        if p == ["open-images"] and method == "POST":
            out = service.image_folder(str(self._jbody().get("job_id") or ""))
            os.startfile(out)
            return self._json({"ok": True})
        if p == ["feedback"] and method == "POST":
            b = self._jbody()
            return self._json(service.save_feedback(b.get("text"), b.get("kind"), b.get("job_id", ""), b.get("images")))
        if p == ["open-feedback"] and method == "POST":
            store.FEEDBACK.mkdir(parents=True, exist_ok=True)
            os.startfile(store.FEEDBACK)
            return self._json({"ok": True})
        if p == ["open-file"] and method == "POST":
            path = Path(self._jbody().get("path", "")).resolve()
            out = Path(store.load_settings()["output_dir"]).resolve()
            if out not in path.parents or not path.exists():
                raise ValueError("只能開啟輸出資料夾裡的檔案")
            os.startfile(path)
            return self._json({"ok": True})

        if p and p[0] == "jobs" and len(p) >= 2:
            jid = p[1]
            if store.load_job(jid) is None:
                return self._json({"error": "找不到這份工作"}, 404)
            action = p[2] if len(p) > 2 else ""
            if method == "GET" and not action:
                return self._json({"job": store.load_job(jid), "preview": service.preview(jid)})
            if method == "GET" and action == "progress":  # 讀取畫面每秒來問：目前跑到哪一格
                return self._json(service.PROGRESS.get(jid) or {"steps": [], "note": ""})
            if method == "DELETE" and not action:
                store.delete_job(jid)
                return self._json({"ok": True})
            if method == "POST":
                if action == "cancel":  # 等待畫面的「停止」
                    return self._json(service.cancel_run(jid))
                if action == "save":
                    job = service.update_job(jid, self._jbody())
                    return self._json({"job": job, "preview": service.preview(jid)})
                if action == "extract":
                    job = service.run_extract(jid)
                    return self._json({"job": job, "preview": service.preview(jid)})
                if action == "reextract":
                    job = service.reextract_section(jid, self._jbody().get("section", ""))
                    return self._json({"job": job, "preview": service.preview(jid)})
                if action == "verify":
                    job = service.verify_job(jid)
                    return self._json({"job": job, "preview": service.preview(jid)})
                if action == "comments":
                    return self._json({"job": service.run_comments(jid)})
                if action == "accread":  # 讀取副料單圖片（先經 blockimg 上傳）
                    job = acc.read_sheet(jid, self._jbody().get("path", ""))
                    return self._json({"job": job, "preview": service.preview(jid)})
                if action == "acclookup":  # 副料欄位改了、或按「依路徑找圖片」：到設定的資料夾找同名圖片
                    b = self._jbody()
                    job = store.load_job(jid)
                    if job is None:
                        raise ValueError("找不到這份工作")
                    keys = b.get("keys") if isinstance(b.get("keys"), list) else None
                    notes = accimg.attach(job, store.load_settings(), keys, force=bool(b.get("force")))
                    if notes:
                        service._log(job, "副料圖片：" + "；".join(notes))
                    store.save_job(job)
                    return self._json({"job": job, "notes": notes})
                if action == "accapply":
                    b = self._jbody()
                    return self._json({"job": acc.apply_template(jid, b.get("category", ""), b.get("name", ""))})
                if action == "accsave":
                    b = self._jbody()
                    return self._json({"templates": acc.save_template(jid, b.get("category", ""), b.get("name", ""))})
                if action == "blockimg":
                    return self._json(service.add_block_image(jid, q.get("name", "image.png"), self._body()))
                if action == "saveimg":
                    b = self._jbody()
                    return self._json(service.save_image(jid, b.get("name"), b.get("label", "")))
                if action == "saveimgs":
                    return self._json(service.save_images(jid, self._jbody().get("kinds", "")))
                if action == "photo":
                    return self._json({"job": service.add_photo(jid, q.get("name", "photo.jpg"), self._body())})
                if action == "export":
                    r = service.export(jid)
                    r["learning"] = learn.start(jid)  # 評語自主學習（有開才在背景整理新的評語範例）
                    return self._json(r)
        return self._json({"error": "not found"}, 404)


def _chain_key(item, picked, keys):
    """使用順序一項：「@i」＝畫面上這家第 i 項金鑰 →「#指紋」；「#指紋」要還在這家的金鑰裡，否則拿掉（＝全部依序）。"""
    head, sep, ref = str(item).partition("@")
    if not sep:
        head, sep, ref = str(item).partition("#")
    prov = head.partition(":")[0].strip()
    fps = [ai.key_fp(k) for k in store.key_list(keys.get(prov, ""))]
    if not sep:
        return head
    if str(item).find("@") >= 0:
        lst = picked.get(prov) or []
        try:
            fp = ai.key_fp(lst[int(ref)]) if lst[int(ref)] else ""
        except (ValueError, IndexError):
            fp = ""
    else:
        fp = ref.strip()
    return f"{head}#{fp}" if fp and fp in fps else head


def _public(s):
    """給畫面的設定：遮罩金鑰＋今日用量表。"""
    out = store.public_settings(s)
    out["usage"] = service.usage_summary(s)
    out["usage_stats"] = service.usage_stats(s)
    out["usage_forecast"] = service.usage_forecast(s, out["usage"])  # 照使用順序：目前這格還可讀幾份、全部約可讀幾份
    out["acc_categories"] = defaults.ACC_CATEGORIES
    out["export_parts"] = [[k, v[0]] for k, v in store.EXPORT_PARTS.items()]  # 匯出／匯入設定的勾選清單
    out["chain_resolved"] = [f"{p}:{m}" + (f"#{fp}" if fp else "") for p, m, fp in ai.chain_items(s)]  # 設定頁「AI 使用順序」（舊設定已換成模型 ID）
    out["key_fps"] = {p: [ai.key_fp(k) for k in ai.keys_of(s, p)] for p in (s.get("api_keys") or {})}  # 畫面用指紋對名稱、對使用順序指定的金鑰
    return out


class ExclusiveServer(ThreadingHTTPServer):
    # Windows 預設的 SO_REUSEADDR 會讓兩個程式同時佔同一個埠，瀏覽器可能連到別的程式
    allow_reuse_address = False
    daemon_threads = True
    closed = ""  # 有字＝暫時關閉中（main.py 帶入 version.CLOSED）

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def make_server(port=0, closed=""):
    srv = ExclusiveServer(("127.0.0.1", port), Handler)
    srv.closed = closed
    return srv
