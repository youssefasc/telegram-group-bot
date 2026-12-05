# Vercel serverless entry: Telegram webhook -> bot handlers
import os, sys, json, asyncio, hashlib
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot  # noqa: E402
from telegram import Update  # noqa: E402

bot.DEFER_SAVE = True
HOOK_SECRET = hashlib.sha256((bot.STORE_SECRET or "x").encode()).hexdigest()[:48]

# نفس الـ event loop والبوت بيفضلوا شغالين بين الطلبات (أسرع بكتير)
_LOOP = asyncio.new_event_loop()
_APP = None


async def _get_app():
    global _APP
    if _APP is None:
        app = bot.build_app()
        await app.initialize()
        _APP = app
    return _APP


async def _process(payload):
    bot.reset_cache()
    data = bot.load()
    app = await _get_app()
    app._user_data.clear()
    for uid, st in data.get("_user_state", {}).items():
        app._user_data[int(uid)].update(st)
    await app.process_update(Update.de_json(payload, app.bot))
    data = bot.load()
    new_state = {str(k): dict(v) for k, v in app._user_data.items() if v}
    if new_state != data.get("_user_state", {}):
        data["_user_state"] = new_state
        bot.save(data)
    bot.flush()


async def _setup(base_url):
    app = await _get_app()
    ok = await app.bot.set_webhook(
        url=f"{base_url}/api", secret_token=HOOK_SECRET,
        allowed_updates=Update.ALL_TYPES, drop_pending_updates=False)
    info = await app.bot.get_webhook_info()
    return ok, info.url


class handler(BaseHTTPRequestHandler):
    def _reply(self, code, text):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(text.encode("utf-8"))

    def do_GET(self):
        if bot.STORE_SECRET and "setup=" + bot.STORE_SECRET in (self.path or ""):
            host = self.headers.get("x-forwarded-host") or self.headers.get("host")
            ok, url = _LOOP.run_until_complete(_setup(f"https://{host}"))
            return self._reply(200, f"webhook set: {ok} -> {url}")
        self._reply(200, "bot is running")

    def do_POST(self):
        if self.headers.get("X-Telegram-Bot-Api-Secret-Token") != HOOK_SECRET:
            return self._reply(403, "forbidden")
        length = int(self.headers.get("content-length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        try:
            _LOOP.run_until_complete(_process(payload))
        except Exception as e:
            bot.logger.exception(f"update failed: {e}")
            global _APP
            _APP = None
        self._reply(200, "ok")
