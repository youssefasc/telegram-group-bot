# أوامر جروبات إضافية: الرابط، ابلاغ/الادمن، فحص البوت، الوقت، منشن الكل
import asyncio
import html
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram.ext import ApplicationHandlerStop

import bot as core

LINK = {"الرابط", "رابط", "لينك", "اللينك", "link"}
REPORT = {"ابلاغ", "إبلاغ", "الادمن", "الأدمن", "الادمنز", "الأدمنز", "admin", "@admin", "@admins"}
CHECK = {"فحص البوت", "فحص", "كشف البوت"}
TIME = {"الوقت", "الساعة", "الساعه", "الزمن", "التاريخ", "الوقت كام", "الساعة كام", "الساعه كام"}
MENTION = {"منشن الكل", "منشن للكل", "@all", "منشن"}
ALL = LINK | REPORT | CHECK | TIME | MENTION
CMD_RE = re.compile(r"^\s*(" + "|".join(sorted((re.escape(x) for x in ALL), key=len, reverse=True)) + r")\s*[؟?!.]*\s*$", re.I)

DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
SEEN_CAP = 5000


def track(data, chat_id, user):
    """يسجل الأعضاء اللي بيتكلموا عشان منشن الكل (تليجرام مش بيدي البوت قايمة الأعضاء)."""
    if not user or user.is_bot:
        return False
    g = core.get_group(data, str(chat_id))
    seen = g.setdefault("seen", {})
    k = str(user.id)
    name = (user.first_name or "")[:30]
    if seen.get(k) == name:
        return False
    seen[k] = name
    if len(seen) > SEEN_CAP:
        for x in list(seen)[: len(seen) - SEEN_CAP]:
            seen.pop(x)
    return True


async def on_group_text(update, context):
    m = update.message
    if not m or not m.text:
        return
    mt = CMD_RE.match(m.text)
    if not mt:
        return
    cmd = mt.group(1).lower()
    chat = update.effective_chat
    user = update.effective_user
    data = core.load()

    if cmd in LINK:
        await _link(m, context, chat, data)
    elif cmd in REPORT:
        import spam
        if spam.report_blocked(data, chat, user.id):
            raise ApplicationHandlerStop
        await _report(m, context, chat, user)
    elif cmd in TIME:
        n = datetime.now(ZoneInfo("Africa/Cairo"))
        h = n.hour % 12 or 12
        import spam
        t = (f"🕰️ الساعة: {h}:{n.minute:02d} {'ص' if n.hour < 12 else 'م'}\n"
             f"📅 {DAYS[n.weekday()]} {n.day} {MONTHS[n.month - 1]} {n.year}\n"
             f"🇪🇬 بتوقيت القاهرة")
        sent = await m.reply_text(t + spam.foot(data, chat))
        spam.schedule(data, chat, [sent.message_id], "svc", t)
        await spam.replace(context.bot, data, chat, "m:time", sent)
    elif cmd in CHECK:
        if not core.is_admin(user.id, data):
            return
        await _check(m, context, chat, data)
    elif cmd in MENTION:
        if not core.is_admin(user.id, data):
            return
        await _mention_all(m, context, chat, data)
    raise ApplicationHandlerStop


async def _link(m, context, chat, data):
    if chat.username:
        url = f"https://t.me/{chat.username}"
    else:
        g = core.get_group(data, str(chat.id))
        url = g.get("invite_link")
        if not url:
            try:
                url = (await context.bot.get_chat(chat.id)).invite_link or await context.bot.export_chat_invite_link(chat.id)
                g["invite_link"] = url
                core.save(data)
            except Exception:
                await m.reply_text("⚠️ مقدرش أجيب الرابط، لازم أكون أدمن ومعايا صلاحية «دعوة المستخدمين»")
                return
    import spam
    t = f"🔗 رابط الجروب:\n{url}"
    sent = await m.reply_text(t + spam.foot(data, chat), disable_web_page_preview=True)
    spam.schedule(data, chat, [sent.message_id], "svc", t)
    await spam.replace(context.bot, data, chat, "m:link", sent)


async def _report(m, context, chat, user):
    try:
        admins = await context.bot.get_chat_administrators(chat.id)
    except Exception:
        admins = []
    tags = [f'<a href="tg://user?id={a.user.id}">{html.escape(a.user.first_name or "أدمن")}</a>'
            for a in admins if not a.user.is_bot and not a.is_anonymous]
    if m.reply_to_message:
        r = m.reply_to_message
        who = r.from_user
        link = (f"https://t.me/{chat.username}/{r.message_id}" if chat.username
                else f"https://t.me/c/{str(chat.id)[4:]}/{r.message_id}")
        head = (f"🚨 <b>بلاغ للإدارة</b>\n\n👤 المبلِّغ: {html.escape(user.full_name)}\n"
                f"⚠️ على: {html.escape(who.full_name if who else '؟')}\n🔗 <a href=\"{link}\">الرسالة</a>\n\n")
    else:
        head = f"📣 <b>{html.escape(user.full_name)} بينادي الإدارة</b>\n\n"
    await m.reply_text(head + (" ".join(tags) if tags else "👮 الأدمنز"), parse_mode="HTML", disable_web_page_preview=True)


PERMS = [("can_delete_messages", "حذف الرسائل"), ("can_restrict_members", "حظر وكتم الأعضاء"),
         ("can_invite_users", "دعوة المستخدمين (الرابط)"), ("can_pin_messages", "تثبيت الرسائل"),
         ("can_promote_members", "إضافة أدمنز"), ("can_change_info", "تعديل معلومات الجروب"),
         ("can_manage_chat", "إدارة الجروب")]


async def _check(m, context, chat, data):
    import spam
    try:
        me = await context.bot.get_chat_member(chat.id, context.bot.id)
    except Exception as e:
        await spam.say(m, data, f"⚠️ مقدرتش أفحص: {e}")
        return
    if me.status not in ("administrator", "creator"):
        await spam.say(m, data, "🔍 <b>فحص البوت</b>\n\n❌ البوت مش أدمن في الجروب.\nارفعه أدمن عشان الحماية والأقفال تشتغل.", parse_mode="HTML")
        return
    lines, miss = [], 0
    for k, name in PERMS:
        ok = bool(getattr(me, k, False))
        miss += not ok
        lines.append(f"{'✅' if ok else '❌'} {name}")
    try:
        n = await context.bot.get_chat_member_count(chat.id)
    except Exception:
        n = "؟"
    tail = "\n\n✅ البوت شغال بكل صلاحياته" if not miss else f"\n\n⚠️ ناقص {miss} صلاحية — فعّلها عشان كل المميزات تشتغل"
    await spam.say(m, data, f"🔍 <b>فحص البوت</b>\n\n👑 البوت أدمن\n👥 الأعضاء: {n}\n\n" + "\n".join(lines) + tail, parse_mode="HTML")


async def _mention_all(m, context, chat, data):
    seen = core.get_group(data, str(chat.id)).get("seen", {})
    if not seen:
        await m.reply_text("⚠️ لسه مفيش أعضاء متسجلين. البوت بيسجل كل عضو بيبعت رسالة في الجروب.")
        return
    tags = [f'<a href="tg://user?id={k}">{html.escape(v or "عضو")}</a>' for k, v in seen.items()]
    note = m.text.split(None, 2)[2] if len(m.text.split(None, 2)) > 2 else ""
    for i in range(0, len(tags), 30):
        chunk = " • ".join(tags[i:i + 30])
        head = f"📢 <b>منشن للكل</b>{(' — ' + html.escape(note)) if note else ''}\n\n" if i == 0 else ""
        try:
            await context.bot.send_message(chat.id, head + chunk, parse_mode="HTML")
        except Exception as e:
            core.logger.warning(f"mention chunk failed: {e}")
        await asyncio.sleep(1.2)


async def tracker(update, context):
    m = update.message
    if not m:
        return
    data = core.load()
    if m.migrate_to_chat_id:  # الجروب اتحول لسوبرجروب: انقل إعداداته للـ ID الجديد
        gs = data.setdefault("groups", {})
        old = gs.pop(str(m.chat.id), None)
        if old is not None:
            gs.setdefault(str(m.migrate_to_chat_id), {}).update({k: v for k, v in old.items()
                                                                if k not in gs.get(str(m.migrate_to_chat_id), {})})
        core.save(data)
        return
    if m.migrate_from_chat_id or not update.effective_user or str(m.chat.id) not in data.get("groups", {}):
        return
    if track(data, update.effective_chat.id, update.effective_user):
        core.save(data)
