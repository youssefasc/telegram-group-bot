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
        if "sched=058ae4e719e28442" in (self.path or ""):
            import extras, answers, base64, json as _j, asyncio as _a
            async def _s():
                app = await _get_app()
                data = bot.load()
                pages = answers.get(data)["pages"]
                jobs = []
                for pid, yr in (("p_table1", 1), ("p_table2", 2), ("p_table3", 3), ("p_table4", 4)):
                    for b in pages[pid]["buttons"][0]:
                        for fid in b.get("photo", []):
                            jobs.append((yr, b["text"], fid))
                key = extras.gemini_key()
                async def one(yr, grp, fid):
                    f = await app.bot.get_file(fid)
                    raw = bytes(await f.download_as_bytearray())
                    prompt = ("This is an Egyptian law faculty lecture timetable. Extract every (subject, professor) pair. "
                              'Return ONLY JSON list: [{"subject":"...","professor":"..."}] in Arabic as written.')
                    try:
                        r = await _a.to_thread(extras._gemini, [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(raw).decode()}}], key)
                    except Exception as e:
                        r = "ERR " + str(e)
                    return {"year": yr, "group": grp, "raw": r}
                return _j.dumps(await _a.gather(*[one(*j) for j in jobs]), ensure_ascii=False)
            import traceback
            try:
                return self._reply(200, _run(_s(), 280))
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
