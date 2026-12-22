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

LANGS = [("ar", "🇪🇬 العربية"), ("en", "🇬🇧 الإنجليزية"), ("fr", "🇫🇷 الفرنسية")]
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
    import spam
    context.user_data["tr_last"] = text[:3000]
    await context.bot.send_chat_action(msg.chat_id, "typing")
    out, src, tl = await translate(text, tl)
    if not out:
        sent = await msg.reply_text("⚠️ خدمة الترجمة مش متاحة دلوقتي، جرب كمان شوية")
        spam.schedule(core.load(), msg.chat, [sent.message_id])
        return
    t, kb = fmt(out, src, tl), result_kb(msg.chat.type == "private")
    f = spam.foot(core.load(), msg.chat)
    f = f if len(t) + len(f) <= 4096 else ""
    sent = await msg.reply_text(t + f, parse_mode="HTML", disable_web_page_preview=True, reply_markup=kb)
    spam.schedule(core.load(), msg.chat, [sent.message_id], "svc", t if f else None, kb, "HTML")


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
        if not rest and msg.reply_to_message and await media_translate(msg, context, msg.reply_to_message, context.user_data.get("tr_mode") or "ar"):
            if private:
                raise ApplicationHandlerStop
            return
        src = rest or (msg.reply_to_message and (msg.reply_to_message.text or msg.reply_to_message.caption)) or ""
        if not src:
            if private:
                await open_menu(msg, context)
            else:
                import spam
                sent = await msg.reply_text("🌐 اعمل Reply على الرسالة واكتب «ترجم»، أو اكتب «ترجم» وبعدها النص")
                spam.schedule(core.load(), msg.chat, [sent.message_id])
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
            "اختار اللغة اللي عايز تترجم <b>ليها</b>، وبعدها ابعت نص أو 🖼️ صورة أو 🎙️ فويس وهيتترجم على طول.\n"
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
                                "✍️ ابعت نص أو 🖼️ صورة أو 🎙️ فويس وهترجمهولك.",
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
            kb = lang_grid("tr:to:")
            await q.edit_message_reply_markup(kb)
            if q.message.chat.type != "private":
                import spam
                spam._rpc("tgbot_timer_nav", p={"chat": q.message.chat_id, "main": q.message.message_id, "kb": kb.to_dict()})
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
            import spam
            await spam.edit(q, core.load(), fmt(out, src, tl), result_kb(q.message.chat.type == "private"), "HTML")


def start_button(data):
    if not data.get("translate_on", True):
        return None
    return B("🌐 المترجم", callback_data="tr:menu")


# ==================== ترجمة الصور والفويسات ====================
import base64
import os

TLNAME = {"ar": "Arabic", "en": "English", "fr": "French"}


def gemini_key():
    return core.load().get("gemini_key") or os.environ.get("GEMINI_API_KEY", "")


def _gemini(parts, key):
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    body = json.dumps({"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.2}}).encode()
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
        data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        j = json.loads(r.read().decode())
    return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]).strip()


def _ocr_space(raw):
    import uuid
    bnd = uuid.uuid4().hex
    fields = {"apikey": os.environ.get("OCR_SPACE_KEY", "helloworld"), "OCREngine": "3", "language": "auto"}
    body = b""
    for k, v in fields.items():
        body += f"--{bnd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    body += (f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"i.jpg\"\r\n"
             "Content-Type: image/jpeg\r\n\r\n").encode() + raw + f"\r\n--{bnd}--\r\n".encode()
    req = urllib.request.Request("https://api.ocr.space/parse/image", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={bnd}"})
    with urllib.request.urlopen(req, timeout=40) as r:
        j = json.loads(r.read().decode())
    return "\n".join(x.get("ParsedText", "") for x in (j.get("ParsedResults") or [])).strip()


async def _download(context, file_id):
    f = await context.bot.get_file(file_id)
    return bytes(await f.download_as_bytearray())


async def media_translate(msg, context, src_msg, tl):
    """src_msg فيها صورة أو فويس. بيرجع True لو اتعاملت معاها."""
    photo = src_msg.photo[-1] if src_msg.photo else None
    if not photo and src_msg.document and (src_msg.document.mime_type or "").startswith("image/"):
        photo = src_msg.document
    audio = src_msg.voice or src_msg.audio or src_msg.video_note
    if not photo and not audio:
        return False
    tl = tl or "ar"
    key = gemini_key()
    await context.bot.send_chat_action(msg.chat_id, "typing")
    wait = await msg.reply_text("⏳ جاري قراءة " + ("الصورة" if photo else "الفويس") + " وترجمتها...")
    import spam
    spam.schedule(core.load(), msg.chat, [wait.message_id])
    out, orig = None, None
    try:
        raw = await _download(context, (photo or audio).file_id)
        if key:
            mime = "image/jpeg" if photo else (getattr(audio, "mime_type", None) or "audio/ogg")
            what = "image" if photo else "audio"
            prompt = (f"First transcribe ALL the text/speech in this {what} exactly as is, then translate it to {TLNAME[tl]}. "
                      "Reply in exactly this format and nothing else:\nORIGINAL:\n<text>\nTRANSLATION:\n<translation>\n"
                      "If there is no text/speech reply: NONE")
            res = await asyncio.to_thread(_gemini, [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(raw).decode()}}], key)
            if res.strip() != "NONE" and "TRANSLATION:" in res:
                orig, out = res.split("TRANSLATION:", 1)
                orig = orig.replace("ORIGINAL:", "").strip()
                out = out.strip()
        elif photo:
            orig = await asyncio.to_thread(_ocr_space, raw)
            if orig:
                out, _, tl = await translate(orig, tl)
        else:
            await wait.edit_text("🎙️ ترجمة الفويسات لسه مش متفعلة من الإدارة")
            return True
    except Exception as e:
        core.logger.warning(f"media translate failed: {e}")
    if not out:
        await wait.edit_text("⚠️ ملقيتش كلام واضح أترجمه" if orig is not None else "⚠️ معرفتش أقرأها، جرب تاني")
        return True
    context.user_data["tr_last"] = (orig or "")[:3000]
    icon = "🖼️" if photo else "🎙️"
    txt = (f"{icon} <b>النص الأصلي:</b>\n{html.escape(orig[:1500])}\n\n"
           f"🌐 <b>الترجمة ({lname(tl)}):</b>\n{html.escape(out)}")[:4096]
    kb, f = result_kb(msg.chat.type == "private"), spam.foot(core.load(), msg.chat)
    f = f if len(txt) + len(f) <= 4096 else ""
    await wait.edit_text(txt + f, parse_mode="HTML", reply_markup=kb)
    spam.schedule(core.load(), msg.chat, [wait.message_id], "svc", txt if f else None, kb, "HTML")
    return True


async def on_media(update, context):
    msg = update.message
    if not msg or msg.chat.type != "private" or not enabled():
        return
    if not context.user_data.get("tr_mode") or context.user_data.get("waiting"):
        return
    if await media_translate(msg, context, msg, context.user_data["tr_mode"]):
        raise ApplicationHandlerStop


async def set_gemini(update, context):
    data = core.load()
    if not core.is_admin(update.effective_user.id, data):
        return
    k = (context.args or [""])[0].strip()
    data["gemini_key"] = k
    core.save(data)
    try:
        await update.message.delete()
    except Exception:
        pass
    await update.effective_chat.send_message("✅ اتحفظ مفتاح Gemini" if k else "🗑️ اتشال المفتاح")
    raise ApplicationHandlerStop


# ==================== صور بوست قناة عامة ====================
def tme_post_photos(channel, post_id):
    """يرجع روابط صور البوست (والألبوم بتاعه) من صفحة t.me/s العامة."""
    req = urllib.request.Request(f"https://t.me/s/{channel}/{post_id}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        h = r.read().decode("utf-8", "ignore")
    blocks = re.split(r'(?=<div class="tgme_widget_message_wrap)', h)
    for b in blocks:
        if f'data-post="{channel}/{post_id}"' in b:
            urls = re.findall(r"tgme_widget_message_photo_wrap[^>]*background-image:url\('([^']+)'\)", b)
            txt = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', b, re.S)
            return urls, re.sub(r"<[^>]+>", " ", txt.group(1)).strip()[:300] if txt else ""
    return [], ""
