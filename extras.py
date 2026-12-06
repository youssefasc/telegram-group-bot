# إشعار المستخدم الجديد + رد الأدمن على رسائل الأعضاء + الترجمة
import asyncio
import html
import json
import re
import urllib.parse
import urllib.request

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB
from telegram.ext import ApplicationHandlerStop

import bot as core

ID_RE = re.compile(r"🆔\s*(\d{5,})")


def admins(data):
    return [core.ADMIN_ID] + [int(x) for x in data.get("sub_admins", [])]


# ==================== 2) إشعار المستخدم الجديد ====================
async def notify_new_user(context, user, data):
    if not data.get("notify_new", True):
        return
    total = len(data.get("users", {}))
    un = f"@{user.username}" if user.username else "بدون يوزر"
    text = (f"🆕 <b>مستخدم جديد دخل البوت</b>\n\n"
            f"👤 <a href=\"tg://user?id={user.id}\">{html.escape(user.full_name or '')}</a>\n"
            f"📛 {html.escape(un)}\n🆔 <code>{user.id}</code>\n\n"
            f"👥 إجمالي المستخدمين: <b>{total}</b>\n\n"
            f"↩️ اعمل Reply على الرسالة دي عشان تبعتله رسالة")

    async def one(rid):
        try:
            await context.bot.send_message(rid, text, parse_mode="HTML")
        except Exception as e:
            core.logger.warning(f"notify new user failed {rid}: {e}")
    await asyncio.gather(*[one(r) for r in admins(data)])


def register(user, data):
    """يسجّل المستخدم ويرجع True لو جديد."""
    new = str(user.id) not in data.get("users", {})
    core.register_user(user, data)
    return new


# ==================== 3) رد الأدمن على رسائل الأعضاء ====================
async def admin_reply(update, context):
    """الأدمن يعمل Reply على رسالة فيها 🆔 → الرد يوصل للعضو."""
    msg = update.message
    if not msg or update.effective_chat.type != "private" or not msg.reply_to_message:
        return
    data = core.load()
    if not core.is_admin(update.effective_user.id, data):
        return
    if context.user_data.get("waiting"):
        return
    src = msg.reply_to_message
    m = ID_RE.search((src.text or src.caption or ""))
    if not m:
        return
    uid = int(m.group(1))
    try:
        await context.bot.send_message(uid, "📩 <b>رد من إدارة البوت:</b>", parse_mode="HTML")
        await msg.copy(uid, reply_markup=KB([[B("↩️ رد على الإدارة", callback_data="send_suggestion")]]))
        await msg.reply_text("✅ الرد وصل للعضو")
    except Exception as e:
        err = str(e)
        why = "العضو قافل البوت أو عامل بلوك" if ("blocked" in err or "deactivated" in err or "not found" in err) else err[:100]
        await msg.reply_text(f"⚠️ الرد موصلش: {why}")
    raise ApplicationHandlerStop


# ==================== 4) الترجمة ====================
AR = re.compile(r"[؀-ۿ]")
TRIG = re.compile(r"^\s*(ترجم|ترجمة|ترجمه|/tr|/translate)(@\w+)?\b\s*", re.S)


def _gtx(text, tl):
    q = urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": tl, "dt": "t", "q": text})
    req = urllib.request.Request("https://translate.googleapis.com/translate_a/single?" + q,
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        j = json.loads(r.read().decode())
    return "".join(x[0] for x in j[0] if x and x[0]), j[2]


def _mymemory(text, tl):
    sl = "ar" if tl == "en" else "en"
    q = urllib.parse.urlencode({"q": text[:500], "langpair": f"{sl}|{tl}"})
    with urllib.request.urlopen("https://api.mymemory.translated.net/get?" + q, timeout=12) as r:
        j = json.loads(r.read().decode())
    return j["responseData"]["translatedText"], sl


async def translate(text):
    tl = "en" if AR.search(text) else "ar"
    for f in (_gtx, _mymemory):
        try:
            out, src = await asyncio.to_thread(f, text[:4500], tl)
            if out:
                return out, src, tl
        except Exception as e:
            core.logger.warning(f"translate {f.__name__} failed: {e}")
    return None, None, tl


LANG = {"ar": "العربي", "en": "الإنجليزي", "fr": "الفرنساوي", "de": "الألماني", "it": "الإيطالي",
        "es": "الإسباني", "tr": "التركي", "ru": "الروسي", "zh-CN": "الصيني"}


async def on_translate(update, context):
    msg = update.message
    if not msg or not msg.text:
        return
    m = TRIG.match(msg.text)
    if not m:
        return
    data = core.load()
    if not data.get("translate_on", True):
        return
    rest = msg.text[m.end():].strip()
    src_text = rest or (msg.reply_to_message and (msg.reply_to_message.text or msg.reply_to_message.caption)) or ""
    if not src_text:
        await msg.reply_text("🌐 *الترجمة*\n\nاكتب: `ترجم` وبعدها النص\nأو اعمل Reply على أي رسالة واكتب `ترجم`\n\n"
                             "العربي بيترجم لإنجليزي، وأي لغة تانية بتترجم لعربي.", parse_mode="Markdown")
        if msg.chat.type == "private":
            raise ApplicationHandlerStop
        return
    await context.bot.send_chat_action(msg.chat_id, "typing")
    out, src, tl = await translate(src_text)
    if not out:
        await msg.reply_text("⚠️ الترجمة مش متاحة دلوقتي، جرب كمان شوية")
    else:
        head = f"🌐 من {LANG.get(src, src)} إلى {LANG.get(tl, tl)}:\n\n"
        await msg.reply_text((head + out)[:4096], disable_web_page_preview=True)
    if msg.chat.type == "private":
        raise ApplicationHandlerStop
