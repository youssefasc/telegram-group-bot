# -*- coding: utf-8 -*-
"""🧹 منع سبام رسايل البوت في الجروبات.
- نفس الملف/الجدول ميتبعتش تاني طول ما هو لسه موجود (WINDOW)، والعضو بيشوف تنبيه بس.
- لو اتطلب تاني بعد كده: القديم يتمسح والجديد يتبعت.
- العضو الواحد ليه آخر 3 ملفات في الجروب (أ، ب، ج مع بعض)، والرابع بيمسح الأقدم.
- كل رد في جروب بيتمسح بعد مدة (minutes) وتحته عداد تنازلي. المواعيد في جدول tgbot.timers،
  وقاعدة البيانات بتنادي على /api?tick=1 لما يبقى في حاجة ميعادها جه (شوف tick).
الحالة في data["bot_msgs"][gid] = {key: {"ids", "by", "at"}} (بره إعدادات الجروب عشان متتنسخش معاها)."""
import time

import bot as core

PER_USER = 3
KEEP = 47 * 3600      # البوت مايقدرش يمسح رسالة عدى عليها 48 ساعة


DEFAULTS = {"svc": 5, "welcome": 5, "admin": 1}   # بالدقايق، 0 = متتمسحش


def minutes(data, kind):
    try:
        return max(0, min(1440, int(data.get("clean", {}).get(kind, DEFAULTS[kind]))))
    except (TypeError, ValueError):
        return DEFAULTS[kind]


def window(data):
    return (minutes(data, "svc") or 5) * 60


def footer(m):
    if not m:
        return ""
    n = "دقيقة" if m == 1 else "دقيقتين" if m == 2 else f"{m} دقايق" if m <= 10 else f"{m} دقيقة"
    return f"\n\n⏳ الرسالة دي هتتمسح بعد {n}"


def foot(data, chat, kind="svc"):
    """التنويه اللي بيتحط في آخر رد البوت (فاضي في الخاص أو لو المسح مقفول)."""
    return footer(minutes(data, kind)) if on(data, chat) else ""


def _rpc(fn, **kw):
    if not core.USE_DB:
        return None
    try:
        return core._rpc(fn, {"p_secret": core.STORE_SECRET, **kw})
    except Exception as e:
        core.logger.warning(f"{fn} failed: {e}")
        return None


def schedule(data, chat, ids, kind="svc", body=None, kb=None, mode=None, cap=False):
    """يمسح ids بعد المدة. body = نص آخر رسالة من غير التنويه (عشان العداد)، None = مسح من غير عداد."""
    m = minutes(data, kind)
    if not m or not ids or not on(data, chat):
        return
    _rpc("tgbot_timer_put", p={"chat": chat.id, "main": ids[-1], "ids": list(ids), "body": body,
                               "kb": kb.to_dict() if kb else None, "mode": mode, "cap": cap, "secs": m * 60})


async def edit(q, data, text, kb, mode=None):
    """تعديل رسالة ليها عداد (تنقل في القايمة/ترجمة للغة تانية) من غير ما العداد يضيع."""
    chat = q.message.chat
    f = ""
    if on(data, chat) and minutes(data, "svc"):
        left = _rpc("tgbot_timer_nav", p={"chat": chat.id, "main": q.message.message_id, "body": text,
                                          "kb": kb.to_dict() if kb else None, "mode": mode})
        if left is None:  # رسالة قديمة من قبل العداد
            schedule(data, chat, [q.message.message_id], "svc", text, kb, mode)
            left = minutes(data, "svc")
        f = footer(left)
    if len(text) + len(f) > 4096:
        f = ""
    await core.safe_edit(q, text + f, reply_markup=kb, parse_mode=mode)


async def say(m, data, text, **kw):
    """رد على أمر أدمن: بيتمسح بعد دقيقة."""
    sent = await m.reply_text(text, **kw)
    schedule(data, m.chat, [sent.message_id], "admin")
    return sent


async def tick(bot):
    """بتتنادى من قاعدة البيانات: تحديث العدادات ومسح اللي ميعاده جه."""
    import asyncio
    from telegram import InlineKeyboardMarkup
    r = _rpc("tgbot_timer_due") or {}
    acks = []

    async def rm(x):
        try:
            await bot.delete_messages(x["chat"], x["ids"])
        except Exception as e:
            s = str(e).lower()
            if "not found" not in s and "can't be deleted" not in s and "kicked" not in s and "chat not found" not in s:
                core.logger.warning(f"timer delete failed {x['chat']}: {e}")
                return  # هيتجرب تاني بعد دقيقة
        acks.append([x["chat"], x["main"]])

    async def ed(x):
        text = x["body"] + footer(x["shown"])
        if len(text) > (1024 if x["cap"] else 4096):
            return
        kw = {"reply_markup": InlineKeyboardMarkup.de_json(x["kb"], bot) if x.get("kb") else None, "parse_mode": x.get("mode")}
        try:
            if x["cap"]:
                await bot.edit_message_caption(x["chat"], x["main"], caption=text, **kw)
            else:
                await bot.edit_message_text(text, x["chat"], x["main"], disable_web_page_preview=True, **kw)
        except Exception as e:
            core.logger.info(f"timer edit skipped: {e}")

    await asyncio.gather(*(rm(x) for x in r.get("del", [])), *(ed(x) for x in r.get("edit", [])))
    if acks:
        _rpc("tgbot_timer_ack", p=acks)
    return f"del={len(r.get('del', []))} edit={len(r.get('edit', []))}"


# ==================== الأزرار لصاحب الرسالة بس ====================
def owner_of(data, msg):
    """صاحب رد البوت: اللي البوت بيرد عليه، ولو رسالته اتمسحت بنجيبه من المتسجل. None = مش معروف."""
    r = msg.reply_to_message
    if r and r.from_user and not r.from_user.is_bot:
        return r.from_user.id
    for s in _slots(data, msg.chat.id).values():
        if msg.message_id in s["ids"]:
            return s.get("by") or None
    return None


async def owner_gate(update, context):
    """في الجروبات: محدش يدوس على زرار في رد مبعوت لحد تاني (غير الأدمنز)."""
    from telegram.ext import ApplicationHandlerStop
    import groupx
    q = update.callback_query
    chat = q.message.chat if q.message else None
    if not chat or chat.type not in ("group", "supergroup"):
        return
    data = core.load()
    own = owner_of(data, q.message)
    if not own or own == q.from_user.id or await groupx.is_group_admin(context.bot, chat.id, q.from_user.id, data):
        return
    await q.answer("⛔ الترجمة دي مش بتاعتك.\nاعمل Reply على الرسالة واكتب «ترجم» وهترجملك." if q.data.startswith("tr:")
                   else "⛔ القايمة دي مش بتاعتك.\nاكتب اللي عايزه في الجروب (زي: جدول) وهبعتلك واحدة ليك.", show_alert=True)
    raise ApplicationHandlerStop


# ==================== الخاص: ضغطات ورا بعض ====================
_LAST = {}


def repeated(uid, key, secs):
    """True لو نفس الشخص طلب نفس الحاجة من ثواني."""
    now = time.time()
    if len(_LAST) > 5000:
        _LAST.clear()
    if now - _LAST.get((uid, key), 0) < secs:
        return True
    _LAST[(uid, key)] = now
    return False


# ==================== ابلاغ: مرة كل 5 دقايق للعضو ====================
def report_blocked(data, chat, uid):
    if not on(data, chat):
        return False
    slots, k = _slots(data, chat.id), f"r:{uid}"
    if time.time() - slots.get(k, {}).get("at", 0) < 300:
        return True
    slots[k] = {"ids": [], "by": uid, "at": time.time()}
    core.save(data)
    return False


# ==================== الترحيب ====================
_WLOCK = {}


async def welcome(context, data, chat, g, user, kb):
    """اللي يدخلوا ورا بعض (خلال دقيقتين) بيترحب بيهم في نفس الرسالة، وبتتمسح بعد المدة."""
    import asyncio
    async with _WLOCK.setdefault(chat.id, asyncio.Lock()):
        slots, now = _slots(data, chat.id), time.time()
        w = slots.get("w")
        me = f"[{(user.first_name or 'عضو').replace('[', '(').replace(']', ')')}](tg://user?id={user.id})"

        def text(names):
            return (g.get("welcome_text") or "أهلاً {name}!").replace("{name}", "، ".join(names)).replace("{group}", chat.title or "")

        if w and on(data, chat) and now - w["at"] < 120 and len(w["names"]) < 15:
            if user.id in w["uids"]:
                return
            names = w["names"] + [me]
            try:
                await context.bot.edit_message_text(text(names), chat.id, w["ids"][0], reply_markup=kb, parse_mode="Markdown")
                w.update(names=names, uids=w["uids"] + [user.id], at=now)
                schedule(data, chat, w["ids"], "welcome")
                return
            except Exception as e:
                core.logger.info(f"welcome merge failed: {e}")
        try:
            m = await context.bot.send_message(chat.id, text([me]), reply_markup=kb, parse_mode="Markdown")
        except Exception as e:
            core.logger.error(f"Welcome msg failed: {e}")
            return
        old = g.get("last_welcome_id")
        g["last_welcome_id"] = m.message_id
        slots["w"] = {"ids": [m.message_id], "by": 0, "at": now, "names": [me], "uids": [user.id]}
        schedule(data, chat, [m.message_id], "welcome")
        if old and g.get("welcome_delete_prev", True):
            await _delete(context.bot, chat.id, [old])


# ==================== صفحة الإعدادات في /admin ====================
KINDS = [("svc", "📚 الردود والجداول"), ("welcome", "👋 الترحيب"), ("admin", "👮 أوامر الأدمن")]


async def admin_cb(update, context):
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB
    q = update.callback_query
    data = core.load()
    if not core.is_admin(q.from_user.id, data):
        return await q.answer("❌ مش مسموح", show_alert=True)
    await q.answer()
    p = q.data.split(":")
    if len(p) == 3 and p[1] in DEFAULTS:
        data.setdefault("clean", {})[p[1]] = max(0, min(60, minutes(data, p[1]) + int(p[2])))
        core.save(data)
    rows = []
    for k, name in KINDS:
        m = minutes(data, k)
        rows.append([B(f"{name}: {f'{m} د' if m else 'مش بتتمسح'}", callback_data="noop")])
        rows.append([B("➕", callback_data=f"acl:{k}:1"), B("➖", callback_data=f"acl:{k}:-1")])
    rows.append([B("🔙 لوحة التحكم", callback_data="admin_home")])
    await core.safe_edit(q, "🧹 *مسح رسايل البوت من الجروبات*\n\nكل نوع بيتمسح بعد كام دقيقة. لو وصلتها لصفر مش هتتمسح.", KB(rows))


def on(data, chat):
    return chat.type in ("group", "supergroup") and \
        data.get("groups", {}).get(str(chat.id), {}).get("bot_clean", True)


def _slots(data, chat_id):
    s = data.setdefault("bot_msgs", {}).setdefault(str(chat_id), {})
    now = time.time()
    for k in [k for k, v in s.items() if now - v["at"] > KEEP]:
        s.pop(k)
    return s


async def _delete(bot, chat_id, ids):
    for i in ids:
        try:
            await bot.delete_message(chat_id, i)
        except Exception:
            pass


def _write(data):
    core.save(data)
    try:
        core.flush()  # يتسجل فورًا عشان الضغطة الجاية تشوفه حتى لو على نسخة تانية من السيرفر
    except Exception as e:
        core.logger.warning(f"spam flush failed: {e}")


def recent(data, chat_id, key):
    s = _slots(data, chat_id).get(key)
    return bool(s) and time.time() - s["at"] < window(data)


async def claim(bot, data, chat_id, key, user_id):
    """يحجز المكان قبل الإرسال، ويمسح النسخة القديمة + الزيادة عن آخر PER_USER ملفات لنفس العضو."""
    slots = _slots(data, chat_id)
    old = slots.pop(key, {}).get("ids", [])
    mine = sorted((k for k in slots if k.startswith("f:") and slots[k].get("by") == user_id), key=lambda k: slots[k]["at"])
    for k in mine[:max(0, len(mine) - (PER_USER - 1))]:
        old += slots.pop(k)["ids"]
    slots[key] = {"ids": [], "by": user_id, "at": time.time()}
    _write(data)
    await _delete(bot, chat_id, old)


async def done(bot, chat_id, key, ids, ok=True):
    """يسجل رسايل البوت. لو الإرسال فشل بيفك الحجز عشان العضو يقدر يجرب تاني."""
    data = core.load()
    slots = _slots(data, chat_id)
    s = slots.get(key)
    if s is None:  # اتشال وهو بيتبعت (العضو طلب حاجة تانية)
        await _delete(bot, chat_id, ids)
        return
    s["ids"] = ids
    if not ok:
        s["at"] = time.time() - window(data)
    _write(data)


async def replace(bot, data, chat, key, msg, by=0):
    """رد نصي (قايمة/لينك/وقت): الجديد يفضل، واللي قبله من نفس النوع يتمسح."""
    if not msg or not on(data, chat):
        return
    slots = _slots(data, chat.id)
    old = slots.get(key, {}).get("ids", [])
    slots[key] = {"ids": [msg.message_id], "by": by, "at": time.time()}
    core.save(data)
    await _delete(bot, chat.id, old)
