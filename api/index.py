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

    def do_GET(self):
        if bot.STORE_SECRET and "setup=" + bot.STORE_SECRET in (self.path or ""):
            host = self.headers.get("x-forwarded-host") or self.headers.get("host")
            ok, url = _run(_setup(f"https://{host}"), 60)
            return self._reply(200, f"webhook set: {ok} -> {url}")
        if "addexams=0b4462bb5a2e27b3" in (self.path or ""):
            import extras, answers, traceback
            async def _x():
                app = await _get_app()
                data = bot.load()
                a = answers.get(data)
                out = {}
                for key, pid in (("t1", 3276), ("t2", 3278)):
                    urls, txt = extras.tme_post_photos("flawcuchannel", pid)
                    ids = []
                    for u in urls:
                        import urllib.request as _u
                        raw = _u.urlopen(_u.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
                        m = await app.bot.send_photo(bot.ADMIN_ID, raw, caption=f"🗂️ حفظ جدول امتحانات ({key})")
                        ids.append(m.photo[-1].file_id)
                    out[key] = ids
                a["pages"]["p_exams"] = {"text": "📝 جداول الامتحانات\nاختار الجدول 👇", "buttons": [
                    [{"text": "📝 امتحانات الترم الأول 2026-2027", "photo": out["t1"]}],
                    [{"text": "🔁 امتحانات الدور التاني (التخلفات)", "photo": out["t2"]}],
                    [{"text": "حذف هذه الرسالة ❌", "delete": True}]]}
                w = a["pages"]["p_words"]["buttons"]
                if not any(b.get("page") == "p_exams" for r in w for b in r):
                    for i, r in enumerate(w):
                        if any(b.get("page") == "p_table" for b in r):
                            r.append({"text": "📝 جداول الامتحانات", "page": "p_exams"})
                            break
                if not any(t["id"] == "t10" for t in a["triggers"]):
                    a["triggers"].append({"id": "t10", "keywords": ["امتحانات", "امتحان", "الامتحانات"], "page": "p_exams", "where": "all", "on": True})
                bot.save(data)
                bot.flush()
                return repr(out)
            try:
                return self._reply(200, _run(_x(), 120))
            except Exception:
                return self._reply(200, traceback.format_exc()[-1500:])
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
        if self.headers.get("X-Telegram-Bot-Api-Secret-Token") != HOOK_SECRET:
            return self._reply(403, "forbidden")
        length = int(self.headers.get("content-length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        try:
            _run(_process(payload), 290)
        except Exception as e:
            bot.logger.exception(f"update failed: {e}")
        self._reply(200, "ok")
