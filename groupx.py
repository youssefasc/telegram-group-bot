# -*- coding: utf-8 -*-
"""👥 أدوات الجروبات الإضافية:
- أقفال الوسائط (صور، فيديو، ملفات، ملصقات، ...، قفل الدردشة كلها، قفل التعديل، منع إضافة بوتات)
- أوامر عربي للأدمنز بالرد (كتم، حظر، طرد، تثبيت، ايدي، قفل/فتح ...)
- كاش لأدمنز كل جروب (عشان السرعة: بدل ما نسأل تيليجرام مع كل رسالة)
- حذف أزرار الترحيب"""
import re
import time
from datetime import datetime, timedelta

from telegram import ChatPermissions, InlineKeyboardButton as B, InlineKeyboardMarkup as KB

import bot as core

LOCKS = [
    ("photo", "🖼️ الصور", ["الصور", "صور"]),
    ("video", "🎬 الفيديو", ["الفيديو", "فيديو"]),
    ("document", "📁 الملفات", ["الملفات", "ملفات"]),
    ("sticker", "🧩 الملصقات", ["الملصقات", "ملصقات"]),
    ("animation", "🎞️ المتحركة", ["المتحركة", "المتحركه", "متحركة"]),
    ("voice", "🎤 الفويس", ["الفويس", "فويس", "البصمات"]),
    ("audio", "🎵 الصوت", ["الصوت", "الموسيقى", "صوت"]),
    ("video_note", "⭕ بصمة الفيديو", ["بصمة الفيديو", "بصمه الفيديو"]),
    ("poll", "📊 الاستفتاءات", ["الاستفتاء", "الاستفتاءات"]),
    ("contact", "📞 جهات الاتصال", ["جهات الاتصال", "الجهات"]),
    ("location", "📍 المواقع", ["المواقع", "الموقع"]),
    ("edit", "✏️ تعديل الرسائل", ["التعديل", "تعديل"]),
    ("bots", "🤖 إضافة بوتات", ["البوتات", "بوتات"]),
    ("chat", "💬 الدردشة كلها", ["الدردشة", "الدردشه", "الشات"]),
]
LOCK_NAMES = {k: n for k, n, _ in LOCKS}

# ==================== ADMIN CACHE ====================
_ADMINS = {}
TTL = 600


async def group_admins(bot, chat_id):
    now = time.time()
    c = _ADMINS.get(chat_id)
    if c and now - c[0] < TTL:
        return c[1]
    try:
        admins = await bot.get_chat_administrators(chat_id)
        ids = {a.user.id for a in admins}
    except Exception as e:
        core.logger.warning(f"get admins failed {chat_id}: {e}")
        ids = c[1] if c else set()
    ids.add(1087968824)  # GroupAnonymousBot
    ids.add(777000)      # Telegram (رسائل القناة المربوطة)
    _ADMINS[chat_id] = (now, ids)
    return ids


async def is_group_admin(bot, chat_id, user_id, data=None):
    if core.is_admin(user_id, data):
        return True
    return user_id in await group_admins(bot, chat_id)


def locks_of(data, gid):
    g = core.get_group(data, gid)
    return g.setdefault("locks", {})


def msg_kind(m):
    for k in ("photo", "video", "document", "sticker", "animation", "voice", "audio", "video_note",
              "poll", "contact", "location"):
        if getattr(m, k, None):
            return "animation" if k == "document" and m.animation else k
    return None


# ==================== ENFORCEMENT ====================
async def enforce(update, context):
    """بيشتغل على كل رسالة في الجروب (بعد الحماية العادية)"""
    m = update.message
    chat = update.effective_chat
    user = update.effective_user
    if not m or not user:
        return
    data = core.load()
    locks = locks_of(data, str(chat.id))
    if not any(locks.values()):
        return
    # منع إضافة بوتات
    if m.new_chat_members and locks.get("bots"):
        if not await is_group_admin(context.bot, chat.id, user.id, data):
            for nm in m.new_chat_members:
                if nm.is_bot and nm.id != context.bot.id:
                    try:
                        await context.bot.ban_chat_member(chat.id, nm.id)
                    except Exception:
                        pass
        return
    if m.new_chat_members or m.left_chat_member:
        return
    kind = msg_kind(m)
    if not (locks.get("chat") or (kind and locks.get(kind))):
        return
    if await is_group_admin(context.bot, chat.id, user.id, data):
        return
    if str(user.id) in core.get_group(data, str(chat.id)).get("exceptions_users", []):
        return
    try:
        await m.delete()
    except Exception as e:
        core.logger.warning(f"lock delete failed: {e}")


async def on_edit(update, context):
    m = update.edited_message
    if not m or not m.from_user:
        return
    data = core.load()
    if not locks_of(data, str(m.chat.id)).get("edit"):
        return
    if await is_group_admin(context.bot, m.chat.id, m.from_user.id, data):
        return
    try:
        await m.delete()
    except Exception:
        pass


# ==================== ARABIC COMMANDS ====================
def _find_lock(word):
    w = word.strip()
    for k, _, names in LOCKS:
        if w in names:
            return k
    return None


DUR_RE = re.compile(r"(\d+)\s*(د|دقيقة|دقيقه|دقايق|س|ساعة|ساعه|ساعات|ي|يوم|ايام)?")


def _duration(text):
    m = DUR_RE.search(text)
    if not m:
        return None
    n = int(m.group(1))
    u = m.group(2) or "د"
    if u.startswith("س"):
        return timedelta(hours=n)
    if u.startswith("ي") or u == "ايام":
        return timedelta(days=n)
    return timedelta(minutes=n)


async def commands(update, context):
    m = update.message
    if not m or not m.text:
        return
    t = m.text.strip()
    chat = update.effective_chat
    user = update.effective_user
    first = t.split()[0] if t.split() else ""
    known = {"كتم", "الغاء", "إلغاء", "حظر", "طرد", "تثبيت", "الغاء_التثبيت", "ايدي", "أيدي", "id",
             "قفل", "فتح", "الاقفال", "الأقفال", "الاوامر", "الأوامر", "تقييد"}
    if first not in known:
        return
    import spam
    data = core.load()
    if first in ("ايدي", "أيدي", "id"):
        target = m.reply_to_message.from_user if m.reply_to_message else user
        await spam.say(m, data, f"👤 {target.full_name}\n🆔 `{target.id}`\n💬 الجروب: `{chat.id}`", parse_mode="Markdown")
        return
    if not await is_group_admin(context.bot, chat.id, user.id, data):
        return
    gid = str(chat.id)
    locks = locks_of(data, gid)

    if first in ("الاوامر", "الأوامر"):
        await spam.say(m, data, 
            "📋 *أوامر الأدمن (بالرد على رسالة العضو):*\n"
            "• كتم — كتم 30 د — كتم 2 ساعة\n• الغاء كتم\n• تقييد (يبعت نص بس)\n• حظر — الغاء حظر\n• طرد\n• تثبيت — الغاء تثبيت\n• ايدي\n\n"
            "🔒 *الأقفال:*\n• قفل الصور / فتح الصور\n• الأنواع: " + "، ".join(n[0] for _, _, n in LOCKS) +
            "\n• الأقفال (يعرض حالة كل الأقفال)", parse_mode="Markdown")
        return
    if first in ("الاقفال", "الأقفال"):
        lines = [f"{'🔒' if locks.get(k) else '🔓'} {name}" for k, name, _ in LOCKS]
        await spam.say(m, data, "🔐 *حالة الأقفال:*\n\n" + "\n".join(lines), parse_mode="Markdown")
        return
    if first in ("قفل", "فتح"):
        k = _find_lock(t[len(first):])
        if not k:
            await spam.say(m, data, "⚠️ مش عارف القفل ده. اكتب: الأوامر")
            return
        locks[k] = first == "قفل"
        core.save(data)
        if k == "chat":
            try:
                await context.bot.set_chat_permissions(chat.id, ChatPermissions(can_send_messages=first != "قفل",
                    can_send_other_messages=first != "قفل", can_add_web_page_previews=first != "قفل",
                    can_send_polls=first != "قفل", can_invite_users=True))
            except Exception:
                pass
        await spam.say(m, data, f"{'🔒 اتقفل' if first == 'قفل' else '🔓 اتفتح'}: {LOCK_NAMES[k]}")
        return

    rest = t[len(first):].strip()
    if first in ("الغاء", "إلغاء"):
        sub = rest.split()[0] if rest else ""
        first, rest = "الغاء_" + sub, ""
    if first in ("تثبيت",):
        if m.reply_to_message:
            try:
                await context.bot.pin_chat_message(chat.id, m.reply_to_message.message_id)
                await spam.say(m, data, "📌 اتثبتت")
            except Exception as e:
                await spam.say(m, data, f"⚠️ مقدرتش أثبت: {e}")
        return
    if first in ("الغاء_تثبيت", "الغاء_التثبيت"):
        try:
            if m.reply_to_message:
                await context.bot.unpin_chat_message(chat.id, m.reply_to_message.message_id)
            else:
                await context.bot.unpin_chat_message(chat.id)
            await spam.say(m, data, "📌 اتشال التثبيت")
        except Exception:
            pass
        return

    target = m.reply_to_message.from_user if m.reply_to_message else None
    if not target and rest.split() and rest.split()[0].lstrip("-").isdigit():
        tid = int(rest.split()[0])
        target_id, target_name = tid, str(tid)
    elif target:
        target_id, target_name = target.id, target.full_name
    else:
        await spam.say(m, data, "↩️ اعمل رد على رسالة العضو")
        return
    if target_id in await group_admins(context.bot, chat.id):
        await spam.say(m, data, "⚠️ ده أدمن")
        return
    mention = f"[{target_name}](tg://user?id={target_id})"
    try:
        if first == "كتم":
            d = _duration(rest)
            until = datetime.now() + d if d else None
            await context.bot.restrict_chat_member(chat.id, target_id, ChatPermissions(can_send_messages=False), until_date=until)
            await spam.say(m, data, f"🔇 اتكتم {mention}" + (f" لمدة {rest}" if d else ""), parse_mode="Markdown")
        elif first == "تقييد":
            await context.bot.restrict_chat_member(chat.id, target_id, ChatPermissions(
                can_send_messages=True, can_send_other_messages=False, can_add_web_page_previews=False))
            await spam.say(m, data, f"🔒 اتقيد {mention} (نص بس)", parse_mode="Markdown")
        elif first in ("الغاء_كتم", "الغاء_الكتم", "الغاء_تقييد", "الغاء_التقييد"):
            await context.bot.restrict_chat_member(chat.id, target_id, ChatPermissions(
                can_send_messages=True, can_send_other_messages=True, can_add_web_page_previews=True,
                can_send_polls=True, can_invite_users=True))
            await spam.say(m, data, f"🔊 اتفك عن {mention}", parse_mode="Markdown")
        elif first == "حظر":
            await context.bot.ban_chat_member(chat.id, target_id)
            await spam.say(m, data, f"🚫 اتحظر {mention}", parse_mode="Markdown")
        elif first in ("الغاء_حظر", "الغاء_الحظر"):
            await context.bot.unban_chat_member(chat.id, target_id, only_if_banned=True)
            await spam.say(m, data, f"✅ اتفك الحظر عن {mention}", parse_mode="Markdown")
        elif first == "طرد":
            await context.bot.ban_chat_member(chat.id, target_id)
            await context.bot.unban_chat_member(chat.id, target_id)
            await spam.say(m, data, f"👢 اتطرد {mention}", parse_mode="Markdown")
    except Exception as e:
        await spam.say(m, data, f"⚠️ مقدرتش: {e}\n(اتأكد إن البوت أدمن بصلاحية حظر الأعضاء)")


# ==================== ADMIN PANEL (من الخاص) ====================
async def show_locks(q, data, gid):
    locks = locks_of(data, gid)
    rows = []
    row = []
    for k, name, _ in LOCKS:
        row.append(B(f"{'🔒' if locks.get(k) else '🔓'} {name}", callback_data=f"gx_lock:{k}:{gid}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([B("🔙 رجوع", callback_data=f"group_{gid}")])
    await core.safe_edit(q, "🔐 *أقفال الوسائط*\n\nاضغط على أي نوع عشان تقفله أو تفتحه.\n🔒 = مقفول (يتمسح من غير الأدمنز)\n\n"
                            "💡 تقدر كمان تكتب في الجروب: قفل الصور / فتح الصور، والأدمنز يكتبوا: الأوامر",
                         reply_markup=KB(rows), parse_mode="Markdown")


async def show_wbtns(q, data, gid):
    g = core.get_group(data, gid)
    rows = [[B(f"🗑️ {b['text']}", callback_data=f"gx_wbdel:{i}:{gid}")] for i, b in enumerate(g.get("welcome_buttons", []))]
    rows.append([B("🔙 رجوع", callback_data=f"gs_welcome_{gid}")])
    await core.safe_edit(q, "🗑️ اضغط على الزر اللي عايز تحذفه من رسالة الترحيب:" if len(rows) > 1 else "مفيش أزرار",
                         reply_markup=KB(rows), parse_mode=None)


async def callback(update, context):
    q = update.callback_query
    data = core.load()
    if not core.is_admin(q.from_user.id, data):
        await q.answer("❌ مش مسموح", show_alert=True)
        return
    parts = q.data.split(":")
    if parts[0] == "gx_locks":
        await q.answer()
        await show_locks(q, data, parts[1])
    elif parts[0] == "gx_lock":
        k, gid = parts[1], parts[2]
        locks = locks_of(data, gid)
        locks[k] = not locks.get(k)
        core.save(data)
        await q.answer(f"{'🔒 اتقفل' if locks[k] else '🔓 اتفتح'}: {LOCK_NAMES[k]}")
        if k == "chat":
            try:
                await context.bot.set_chat_permissions(int(gid), ChatPermissions(
                    can_send_messages=not locks[k], can_send_other_messages=not locks[k],
                    can_add_web_page_previews=not locks[k], can_send_polls=not locks[k], can_invite_users=True))
            except Exception:
                pass
        await show_locks(q, data, gid)
    elif parts[0] == "gx_wbtns":
        await q.answer()
        await show_wbtns(q, data, parts[1])
    elif parts[0] == "gx_wbdel":
        i, gid = int(parts[1]), parts[2]
        btns = core.get_group(data, gid).get("welcome_buttons", [])
        if i < len(btns):
            btns.pop(i)
            core.save(data)
        await q.answer("✅ اتحذف")
        await show_wbtns(q, data, gid)
