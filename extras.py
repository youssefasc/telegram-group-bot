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


# ==================== 4) المترجم ====================
AR = re.compile(r"[؀-ۿ]")
TRIG = re.compile(r"^\s*(ترجم|ترجمة|ترجمه|/tr|/translate)(@\w+)?(\s|$)", re.S)

LANGS = [("ar", "🇪🇬 العربية"), ("en", "🇬🇧 الإنجليزية"), ("fr", "🇫🇷 الفرنسية"), ("de", "🇩🇪 الألمانية"),
         ("es", "🇪🇸 الإسبانية"), ("it", "🇮🇹 الإيطالية"), ("tr", "🇹🇷 التركية"), ("ru", "🇷🇺 الروسية"),
         ("zh-CN", "🇨🇳 الصينية"), ("ja", "🇯🇵 اليابانية"), ("ko", "🇰🇷 الكورية"), ("fa", "🇮🇷 الفارسية")]
LN = dict(LANGS)


def lname(c):
    return LN.get(c) or LN.get((c or "").split("-")[0]) or (c or "؟")


def _gtx(text, tl):
    q = urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": tl, "dt": "t", "q": text})
    req = urllib.request.Request("https://translate.googleapis.com/translate_a/single?" + q,
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        j = json.loads(r.read().decode())
    return "".join(x[0] for x in j[0] if x and x[0]), j[2]


def _mymemory(text, tl):
    sl = "ar" if AR.search(text) else "en"
    q = urllib.parse.urlencode({"q": text[:500], "langpair": f"{sl}|{tl}"})
    with urllib.request.urlopen("https://api.mymemory.translated.net/get?" + q, timeout=12) as r:
        j = json.loads(r.read().decode())
    return j["responseData"]["translatedText"], sl


async def translate(text, tl=None):
    tl = tl or ("en" if AR.search(text) else "ar")
    for f in (_gtx, _mymemory):
        try:
            out, src = await asyncio.to_thread(f, text[:4500], tl)
            if out:
                if src == tl.split("-")[0] and f is _gtx:  # النص أصلاً بنفس اللغة → اعكس
                    alt = "en" if tl == "ar" else "ar"
                    out, src = await asyncio.to_thread(f, text[:4500], alt)
                    tl = alt
                return out, src, tl
        except Exception as e:
            core.logger.warning(f"translate {f.__name__} failed: {e}")
    return None, None, tl


def lang_grid(prefix, back=None):
    rows, line = [], []
    for c, n in LANGS:
        line.append(B(n, callback_data=f"{prefix}{c}"))
        if len(line) == 3:
            rows.append(line)
            line = []
    if line:
        rows.append(line)
    if back:
        rows.append([B("🔙 رجوع", callback_data=back)])
    return KB(rows)


def result_kb(private):
    rows = [[B("🔄 ترجم للغة تانية", callback_data="tr:pick")]]
    if private:
        rows.append([B("⛔ إنهاء الترجمة", callback_data="tr:off")])
    return KB(rows)


def fmt(out, src, tl):
    return (f"🌐 <b>{lname(src)}</b>  ←  <b>{lname(tl)}</b>\n"
            f"━━━━━━━━━━━━\n\n{html.escape(out)}")[:4096]


async def _do(msg, context, text, tl=None):
    context.user_data["tr_last"] = text[:3000]
    await context.bot.send_chat_action(msg.chat_id, "typing")
    out, src, tl = await translate(text, tl)
    if not out:
        await msg.reply_text("⚠️ خدمة الترجمة مش متاحة دلوقتي، جرب كمان شوية")
        return
    await msg.reply_text(fmt(out, src, tl), parse_mode="HTML", disable_web_page_preview=True,
                         reply_markup=result_kb(msg.chat.type == "private"))


def enabled():
    return core.load().get("translate_on", True)


async def on_text(update, context):
    """وضع المترجم في الخاص + أمر «ترجم» في أي مكان."""
    msg = update.message
    if not msg or not msg.text or not enabled():
        return
    m = TRIG.match(msg.text)
    private = msg.chat.type == "private"
    if m:
        rest = msg.text[m.end():].strip()
        src = rest or (msg.reply_to_message and (msg.reply_to_message.text or msg.reply_to_message.caption)) or ""
        if not src:
            if private:
                await open_menu(msg, context)
            else:
                await msg.reply_text("🌐 اعمل Reply على الرسالة واكتب «ترجم»، أو اكتب «ترجم» وبعدها النص")
            return
        await _do(msg, context, src)
        if private:
            raise ApplicationHandlerStop
        return
    if private and context.user_data.get("tr_mode") and not context.user_data.get("waiting") and not msg.text.startswith("/"):
        await _do(msg, context, msg.text, context.user_data["tr_mode"])
        raise ApplicationHandlerStop


async def open_menu(msg_or_q, context, edit=False):
    cur = context.user_data.get("tr_mode")
    text = ("🌐 <b>المترجم</b>\n\n"
            "اختار اللغة اللي عايز تترجم <b>ليها</b>، وبعدها ابعت أي نص وهيتترجم على طول.\n"
            "اللغة الأصلية بتتعرف لوحدها." + (f"\n\n✅ الوضع شغال حالياً ← {lname(cur)}" if cur else ""))
    kb = lang_grid("tr:set:", "home" if edit else None)
    if edit:
        await core.safe_edit(msg_or_q, text, reply_markup=kb, parse_mode="HTML")
    else:
        await msg_or_q.reply_text(text, reply_markup=kb, parse_mode="HTML")


async def callback(update, context):
    q = update.callback_query
    cb = q.data
    if not enabled():
        await q.answer("الترجمة متوقفة حالياً", show_alert=True)
        return
    if cb == "tr:menu":
        await q.answer()
        await open_menu(q, context, edit=True)
    elif cb.startswith("tr:set:"):
        lang = cb[7:]
        context.user_data["tr_mode"] = lang
        await q.answer(f"✅ {lname(lang)}")
        await core.safe_edit(q, f"✅ <b>وضع الترجمة شغال</b>\n\n🎯 الترجمة إلى: <b>{lname(lang)}</b>\n\n"
                                "✍️ ابعت أي نص دلوقتي وهترجمهولك.",
                             reply_markup=KB([[B("🔄 غيّر اللغة", callback_data="tr:menu")],
                                              [B("⛔ إنهاء الترجمة", callback_data="tr:off")]]), parse_mode="HTML")
    elif cb == "tr:off":
        context.user_data.pop("tr_mode", None)
        await q.answer("تم إنهاء وضع الترجمة")
        try:
            await q.edit_message_reply_markup(None)
        except Exception:
            pass
        await context.bot.send_message(q.message.chat_id, "⛔ وضع الترجمة اتقفل. ابعت /start للقائمة الرئيسية")
    elif cb == "tr:pick":
        await q.answer()
        try:
            await q.edit_message_reply_markup(lang_grid("tr:to:"))
        except Exception:
            pass
    elif cb.startswith("tr:to:"):
        text = context.user_data.get("tr_last")
        if not text:
            await q.answer("ابعت النص تاني", show_alert=True)
            return
        await q.answer("⏳")
        out, src, tl = await translate(text, cb[6:])
        if out:
            await core.safe_edit(q, fmt(out, src, tl), parse_mode="HTML",
                                 reply_markup=result_kb(q.message.chat.type == "private"))


def start_button(data):
    if not data.get("translate_on", True):
        return None
    return B("🌐 المترجم", callback_data="tr:menu")
