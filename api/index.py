# Vercel serverless entry: Telegram webhook -> bot handlers
import os, sys, json, asyncio, hashlib
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot  # noqa: E402
from telegram import Update  # noqa: E402

HOOK_SECRET = hashlib.sha256((bot.STORE_SECRET or "x").encode()).hexdigest()[:48]


async def _process(payload):
    bot.reset_cache()
    data = bot.load()
    app = bot.build_app()
    await app.initialize()
    # استرجاع حالة المحادثات (waiting) من قاعدة البيانات
    states = data.get("_user_state", {})
    for uid, st in states.items():
        app._user_data[int(uid)].update(st)
    await app.process_update(Update.de_json(payload, app.bot))
    data = bot.load()
    data["_user_state"] = {str(k): dict(v) for k, v in app._user_data.items() if v}
    bot.save(data)
    await app.shutdown()


async def _setup(base_url):
    app = bot.build_app()
    await app.initialize()
    ok = await app.bot.set_webhook(
        url=f"{base_url}/api", secret_token=HOOK_SECRET,
        allowed_updates=Update.ALL_TYPES, drop_pending_updates=False)
    info = await app.bot.get_webhook_info()
    await app.shutdown()
    return ok, info.url


class handler(BaseHTTPRequestHandler):
    def _reply(self, code, text):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(text.encode("utf-8"))

    def do_GET(self):
        if "setup=" + (bot.STORE_SECRET or "") in (self.path or "") and bot.STORE_SECRET:
            host = self.headers.get("x-forwarded-host") or self.headers.get("host")
            ok, url = asyncio.run(_setup(f"https://{host}"))
            return self._reply(200, f"webhook set: {ok} -> {url}")
        self._reply(200, "bot is running")

    def do_POST(self):
        if self.headers.get("X-Telegram-Bot-Api-Secret-Token") != HOOK_SECRET:
            return self._reply(403, "forbidden")
        length = int(self.headers.get("content-length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        try:
            asyncio.run(_process(payload))
        except Exception as e:
            bot.logger.exception(f"update failed: {e}")
        self._reply(200, "ok")
