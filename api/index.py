# Vercel serverless entry: Telegram webhook -> bot handlers
# كل تحديث من تيليجرام بيتعالج لوحده وبالتوازي مع الباقي
import os, sys, json, asyncio, hashlib, threading
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot  # noqa: E402
from telegram import Update  # noqa: E402

bot.DEFER_SAVE = True
HOOK_SECRET = hashlib.sha256((bot.STORE_SECRET or "x").encode()).hexdigest()[:48]

# event loop واحد شغال في الخلفية، وكل طلب بيدخل عليه كمهمة منفصلة
_LOOP = asyncio.new_event_loop()
threading.Thread(target=_LOOP.run_forever, daemon=True).start()
_APP = None
_APP_LOCK = None


async def _get_app():
    global _APP, _APP_LOCK
    if _APP_LOCK is None:
        _APP_LOCK = asyncio.Lock()
    async with _APP_LOCK:
        if _APP is None:
            app = bot.build_app()
            await app.initialize()
            _APP = app
    return _APP


def _uid_of(payload):
    for key in ("message", "edited_message", "callback_query", "my_chat_member",
                "chat_member", "channel_post", "inline_query"):
        obj = payload.get(key)
        if isinstance(obj, dict) and isinstance(obj.get("from"), dict):
            return str(obj["from"].get("id"))
    return None


async def _process(payload):
    bot.refresh_if_stale()
    data = bot.load()
    app = await _get_app()
    uid = _uid_of(payload)
    if uid:
        st = data.get("_user_state", {}).get(uid, {})
        ud = app._user_data[int(uid)]
        ud.clear()
        ud.update(st)
    await app.process_update(Update.de_json(payload, app.bot))
    if uid:
        data = bot.load()
        states = data.setdefault("_user_state", {})
        new = dict(app._user_data.get(int(uid), {}))
        if states.get(uid, {}) != new:
            if new:
                states[uid] = new
            else:
                states.pop(uid, None)
            bot.save(data)
        if bot.is_admin(int(uid), data):
            import appnote
            await appnote.ask_admins(app.bot, data)
    bot.flush()


async def _setup(base_url):
    app = await _get_app()
    ok = await app.bot.set_webhook(
        url=f"{base_url}/api", secret_token=HOOK_SECRET, max_connections=100,
        allowed_updates=Update.ALL_TYPES, drop_pending_updates=False)
    info = await app.bot.get_webhook_info()
    return ok, info.url


def _run(coro, timeout):
    return asyncio.run_coroutine_threadsafe(coro, _LOOP).result(timeout=timeout)


class handler(BaseHTTPRequestHandler):
    def _reply(self, code, text):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(text.encode("utf-8"))

    def _send(self, code, body, ctype, cache=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        if cache:
            self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path or ""
        if "app=1" in path:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            with open(os.path.join(root, "app.html"), "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8", "no-cache")
        if "pub=1" in path:
            import webapp
            bot.refresh_if_stale()
            import appacc
            if appacc.unresolved(bot.load()):
                try:
                    async def _r():
                        await appacc.resolve((await _get_app()).bot, bot.load())
                    _run(_r(), 60)
                except Exception as e:
                    bot.logger.warning(f"resolve files: {e}")
            return self._send(200, json.dumps(webapp.public(bot.load()), ensure_ascii=False).encode(),
                              "application/json; charset=utf-8", "public, max-age=60, s-maxage=60")
        if "fcmcfg=1" in path:  # القيم العامة اللي بتتحط جوه التطبيق وقت البناء (مش سرية)
            import appnote
            try:
                return self._send(200, json.dumps(appnote.firebase("fcm_app") or {}).encode(), "application/json", "no-store")
            except Exception:
                return self._reply(500, "err")
        if "ni=" in path:  # صورة إشعار
            import appnote, base64, urllib.parse as up
            try:
                r = appnote.db("img", id=int(up.parse_qs(up.urlparse(path).query)["ni"][0]))
                return self._send(200, base64.b64decode(r["b"]), "image/jpeg", "public, max-age=604800, s-maxage=604800")
            except Exception:
                return self._reply(404, "no")
        if "gf=" in path:  # ملف من صفحات الدليل
            import appacc, mimetypes, urllib.parse as up
            q = {k: v[0] for k, v in up.parse_qs(up.urlparse(path).query).items()}
            try:
                async def _f():
                    return await appacc.file_bytes((await _get_app()).bot, bot.load(), q["gf"])
                raw, ext = _run(_f(), 60)
            except Exception as e:
                bot.logger.warning(f"guide file: {type(e).__name__}")
                return self._reply(404, "no")
            name = "".join(c for c in q.get("n", "") if c.isalnum() or c in " -_").strip()[:80] or "file"
            self.send_response(200)
            self.send_header("Content-Type", {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                             "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}.get(ext)
                             or mimetypes.guess_type("x." + ext)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Content-Disposition", f"attachment; filename=\"file.{ext}\"; filename*=UTF-8''" + up.quote(f"{name}.{ext}"))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "public, max-age=3600, s-maxage=86400")
            self.end_headers()
            return self.wfile.write(raw)
        if "tick=1" in path:
            if not bot._rpc("tgbot_tick_ok", {"p_secret": bot.STORE_SECRET, "p_key": self.headers.get("x-tick") or ""}):
                return self._reply(403, "no")

            async def _t():
                import spam
                return await spam.tick((await _get_app()).bot)
            return self._reply(200, _run(_t(), 60))
        if "img=" in path:
            import webapp, urllib.parse as up
            fid = up.parse_qs(up.urlparse(path).query).get("img", [""])[0]
            try:
                async def _i():
                    return await webapp.image(await _get_app(), fid)
                raw = _run(_i(), 30)
                if "b64=1" in path:
                    import base64
                    return self._reply(200, base64.b64encode(raw).decode())
                return self._send(200, raw, "image/jpeg", "public, max-age=86400")
            except Exception:
                return self._reply(404, "no")
        if "menu=" in path and (bot.load().get("ren_key") or "~") in path:
            import webapp
            host = self.headers.get("x-forwarded-host") or self.headers.get("host")
            async def _m():
                await webapp.setup_menu(await _get_app(), f"https://{host}")
            _run(_m(), 30)
            return self._reply(200, "menu set")
        if bot.STORE_SECRET and "setup=" + bot.STORE_SECRET in (self.path or ""):
            host = self.headers.get("x-forwarded-host") or self.headers.get("host")
            ok, url = _run(_setup(f"https://{host}"), 60)
            return self._reply(200, f"webhook set: {ok} -> {url}")
        if "ren=" in (self.path or "") and (bot.load().get("ren_key") or "~") in self.path:
            import renamer
            try:
                return self._reply(200, _run(renamer.run(), 280))
            except Exception as e:
                return self._reply(200, f"err {e}")
        if "diag=1" in (self.path or ""):
            async def _d():
                app = await _get_app()
                me = await app.bot.get_me()
                wh = await app.bot.get_webhook_info()
                return (f"privacy_off={me.can_read_all_group_messages} inline={me.supports_inline_queries} "
                        f"pending={wh.pending_update_count} last_error={wh.last_error_message}")
            return self._reply(200, _run(_d(), 30))
        self._reply(200, "bot is running")

    def do_POST(self):
        if "acc=1" in (self.path or ""):
            import appacc
            try:
                raw = self.rfile.read(min(int(self.headers.get("content-length") or 0), 4_400_000))
                ip = self.headers.get("x-real-ip") or self.headers.get("x-forwarded-for") or ""
                body = json.loads(raw)
                if body.get("a") in ("sug", "tr"):
                    bot.refresh_if_stale()
                if body.get("a") == "sug":
                    import appnote

                    async def _s():
                        return await appnote.suggest((await _get_app()).bot, body)
                    res = _run(_s(), 60)
                else:
                    res = appacc.account(body, ip)
            except Exception as e:
                bot.logger.error(f"account failed: {type(e).__name__} {e}")
                res = {"e": "server"}
            return self._send(200, json.dumps(res, ensure_ascii=False).encode(), "application/json; charset=utf-8", "no-store")
        if "bk=" in (self.path or ""):
            import appacc, urllib.parse as up
            q = {k: v[0] for k, v in up.parse_qs(up.urlparse(self.path).query).items()}
            body = self.rfile.read(int(self.headers.get("content-length") or 0))
            if not appacc.oidc_ok((self.headers.get("authorization") or "")[7:]):
                return self._reply(403, "forbidden")
            bot.refresh_if_stale()
            if q["bk"] == "todo":
                return self._reply(200, "\n".join(appacc.todo(bot.load())))
            if q["bk"] == "end":  # خلص نقل الكتب: لو فيه جديد اسأل الأدمن على إشعار
                import appnote

                async def _e():
                    appacc.books(True)
                    await appnote.ask_admins((await _get_app()).bot, bot.load(), books=True)
                    bot.flush()
                _run(_e(), 100)
                return self._reply(200, "ok")
            if q["bk"] == "done":
                appacc.db("books", add=json.loads(body))
                return self._reply(200, "ok")
            try:
                return self._send(200, _run(appacc.part(bot.load(), q["bk"], int(q["i"])), 120), "application/octet-stream")
            except Exception as e:
                bot.logger.exception("book part failed")
                return self._reply(500, type(e).__name__)
        if "wa=1" in (self.path or ""):
            import webapp
            length = int(self.headers.get("content-length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            try:
                async def _w():
                    res = await webapp.handle(await _get_app(), body)
                    if body.get("a") in ("page", "set", "page_new"):
                        import appnote
                        await appnote.ask_admins((await _get_app()).bot, bot.load())
                    bot.flush()
                    return res
                res = _run(_w(), 280)
            except Exception as e:
                bot.logger.exception(f"webapp failed: {e}")
                res = {"error": "server"}
            return self._send(200, json.dumps(res, ensure_ascii=False).encode(), "application/json; charset=utf-8")
        if self.headers.get("X-Telegram-Bot-Api-Secret-Token") != HOOK_SECRET:
            return self._reply(403, "forbidden")
        length = int(self.headers.get("content-length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        try:
            _run(_process(payload), 290)
        except Exception as e:
            bot.logger.exception(f"update failed: {e}")
        self._reply(200, "ok")
