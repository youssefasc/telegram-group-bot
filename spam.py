# -*- coding: utf-8 -*-
"""🧹 منع سبام رسايل البوت في الجروبات.
- نفس الملف/الجدول ميتبعتش تاني طول ما هو لسه موجود (WINDOW)، والعضو بيشوف تنبيه بس.
- لو اتطلب تاني بعد كده: القديم يتمسح والجديد يتبعت.
- العضو الواحد ليه ملف واحد في الجروب: اللي يطلبه بعده بيمسح اللي قبله.
الحالة في data["bot_msgs"][gid] = {key: {"ids", "by", "at"}} (بره إعدادات الجروب عشان متتنسخش معاها)."""
import time

import bot as core

WINDOW = 300          # 5 دقايق
KEEP = 47 * 3600      # البوت مايقدرش يمسح رسالة عدى عليها 48 ساعة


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
    return bool(s) and time.time() - s["at"] < WINDOW


async def claim(bot, data, chat_id, key, user_id):
    """يحجز المكان قبل الإرسال، ويمسح النسخة القديمة + آخر ملف طلبه نفس العضو."""
    slots = _slots(data, chat_id)
    old = []
    for k in list(slots):
        if k == key or (k.startswith("f:") and slots[k].get("by") == user_id):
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
        s["at"] = time.time() - WINDOW
    _write(data)


async def replace(bot, data, chat, key, msg):
    """رد نصي (قايمة/لينك/وقت): الجديد يفضل، واللي قبله من نفس النوع يتمسح."""
    if not msg or not on(data, chat):
        return
    slots = _slots(data, chat.id)
    old = slots.get(key, {}).get("ids", [])
    slots[key] = {"ids": [msg.message_id], "by": 0, "at": time.time()}
    core.save(data)
    await _delete(bot, chat.id, old)
