# الاشتراك الإجباري: المستخدم لازم يكون مشترك في كل القنوات عشان يستخدم البوت في الخاص
import asyncio
import re
import time

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB, Update
from telegram.ext import ApplicationHandlerStop

import bot as core

SEED = ["FOLawCU", "fer2aA1", "fer2aB1", "fer2aC1", "quizfer2aA1", "FOLCU1A", "fer2a1GA",
        "fer2a1a", "fer2a1b", "fer2a1g", "quizfer2aa", "FOLCUA1", "F0LCU_1",
        "FOLCU1", "quizfer2a1", "fer2a1s1", "FOLCU2"]
UNAME = re.compile(r"(?:@|t\.me/|telegram\.me/)?([A-Za-z][A-Za-z0-9_]{3,})/?$")
OK_STATUS = ("member", "administrator", "creator", "restricted")

_passed = {}      # user_id -> وقت انتهاء الكاش
PASS_TTL = 20 * 60
_bad = {}         # قنوات البوت مش قادر يتحقق منها: username -> سبب


def get(data):
    fs = data.get("force_sub")
    if not fs:
        fs = data["force_sub"] = {"enabled": False, "channels": [{"u": u} for u in SEED], "folder": "",
                                  "text": "🔒 عشان تستخدم البوت لازم تشترك في قنوات الكلية الأول.\n\n👇 اضغط على الزرار تحت واشترك فيهم كلهم بضغطة واحدة، وبعدين اضغط «✅ اشتركت»"}
    return fs


async def _status(bot, u, uid):
    try:
        m = await bot.get_chat_member("@" + u, uid)
        _bad.pop(u, None)
        return m.status in OK_STATUS
    except Exception as e:
        _bad[u] = str(e)[:80]
        return None  # مش قادر يتحقق → منمنعش المستخدم بسببها


async def missing(bot, data, uid):
    fs = get(data)
    chs = [c["u"] for c in fs["channels"]]
    res = await asyncio.gather(*[_status(bot, u, uid) for u in chs])
    return [u for u, ok in zip(chs, res) if ok is False]


def gate_kb(fs, miss):
    rows = []
    if fs.get("folder"):
        rows.append([B("📥 اشترك في كل القنوات بضغطة واحدة", url=fs["folder"])])
    else:
        line = []
        for u in miss:
            line.append(B(f"📢 @{u}", url=f"https://t.me/{u}"))
            if len(line) == 2:
                rows.append(line)
                line = []
        if line:
            rows.append(line)
    rows.append([B("✅ اشتركت", callback_data="fs_check")])
    return KB(rows)


async def gate(update: Update, context):
    """بيشتغل قبل أي handler في الخاص. لو المستخدم مش مشترك بيوقف الباقي."""
    chat = update.effective_chat
    user = update.effective_user
    if not chat or chat.type != "private" or not user:
        return
    data = core.load()
    fs = get(data)
    if not fs.get("enabled") or not fs["channels"]:
        return
    if core.is_admin(user.id, data):
        return
    q = update.callback_query
    now = time.time()
    if _passed.get(user.id, 0) > now and not (q and q.data == "fs_check"):
        return
    miss = await missing(context.bot, data, user.id)
    if not miss:
        _passed[user.id] = now + PASS_TTL
        if q and q.data == "fs_check":
            await q.answer("✅ تمام! تقدر تستخدم البوت دلوقتي")
            try:
                await q.message.delete()
            except Exception:
                pass
            await context.bot.send_message(chat.id, "✅ شكراً لاشتراكك! ابعت /start عشان تبدأ")
            raise ApplicationHandlerStop
        return
    text = fs["text"] + f"\n\n📌 فاضل {len(miss)} قناة"
    if q:
        if q.data == "fs_check":
            await q.answer(f"⚠️ لسه مش مشترك في {len(miss)} قناة", show_alert=True)
        else:
            await q.answer()
        try:
            await q.edit_message_text(text, reply_markup=gate_kb(fs, miss), disable_web_page_preview=True)
        except Exception:
            await context.bot.send_message(chat.id, text, reply_markup=gate_kb(fs, miss), disable_web_page_preview=True)
    else:
        await context.bot.send_message(chat.id, text, reply_markup=gate_kb(fs, miss), disable_web_page_preview=True)
    raise ApplicationHandlerStop


# ==================== لوحة الأدمن ====================
async def admin_cb(update, context):
    q = update.callback_query
    data = core.load()
    if not core.is_admin(q.from_user.id, data):
        await q.answer()
        return
    fs = get(data)
    cb = q.data
    await q.answer()
    if cb == "afs_toggle":
        fs["enabled"] = not fs.get("enabled")
        _passed.clear()
        core.save(data)
    elif cb == "afs_add":
        context.user_data["waiting"] = "fs_add"
        await core.safe_edit(q, "➕ ابعت يوزر القناة أو رابطها (ممكن كذا قناة، كل واحدة في سطر):\n\n@FOLawCU\nhttps://t.me/fer2aA1",
                             reply_markup=KB([[B("❌ إلغاء", callback_data="afs")]]), parse_mode=None)
        return
    elif cb == "afs_folder":
        context.user_data["waiting"] = "fs_folder"
        await core.safe_edit(q, f"📁 رابط الفولدر الحالي: {fs.get('folder') or 'مفيش'}\n\n"
                                "ابعت رابط فولدر تليجرام (t.me/addlist/...) اللي فيه كل القنوات، عشان الطالب يشترك فيهم كلهم بضغطة واحدة.\n"
                                "أو ابعت - عشان تشيله.",
                             reply_markup=KB([[B("❌ إلغاء", callback_data="afs")]]), parse_mode=None)
        return
    elif cb == "afs_text":
        context.user_data["waiting"] = "fs_text"
        await core.safe_edit(q, f"✏️ الرسالة الحالية:\n\n{fs['text']}\n\nابعت الرسالة الجديدة:",
                             reply_markup=KB([[B("❌ إلغاء", callback_data="afs")]]), parse_mode=None)
        return
    elif cb.startswith("afs_ch:"):
        u = cb[7:]
        st = "⚠️ البوت مش قادر يتحقق منها: " + _bad[u] if u in _bad else ""
        await core.safe_edit(q, f"📢 @{u}\n{st}", reply_markup=KB([
            [B("✏️ تعديل اليوزر", callback_data=f"afs_edit:{u}")],
            [B("🗑️ حذف من الاشتراك الإجباري", callback_data=f"afs_del:{u}")],
            [B("🔙 رجوع", callback_data="afs")]]), parse_mode=None)
        return
    elif cb.startswith("afs_edit:"):
        context.user_data["waiting"] = f"fs_edit:{cb[9:]}"
        await core.safe_edit(q, f"✏️ ابعت اليوزر الجديد بدل @{cb[9:]}:",
                             reply_markup=KB([[B("❌ إلغاء", callback_data="afs")]]), parse_mode=None)
        return
    elif cb.startswith("afs_del:"):
        u = cb[8:]
        fs["channels"] = [c for c in fs["channels"] if c["u"] != u]
        _bad.pop(u, None)
        core.save(data)
    elif cb == "afs_scan":
        await core.safe_edit(q, "🔍 جاري الفحص...", parse_mode=None)
        res = await asyncio.gather(*[_scan(context.bot, c["u"]) for c in fs["channels"]])
        lines = [f"{'✅' if ok else '❌'} @{u}" + ("" if ok else f" — {why}") for u, ok, why in res]
        bad = sum(1 for _, ok, _ in res if not ok)
        txt = ("🔍 نتيجة الفحص:\n\n" + "\n".join(lines) +
               (f"\n\n⚠️ {bad} قناة البوت مش أدمن فيها، فمش هيقدر يتأكد إن الطالب مشترك فيها (هيتم تجاهلها في التحقق). "
                "ضيف البوت أدمن فيها عشان تشتغل." if bad else "\n\n✅ كل القنوات تمام"))
        await core.safe_edit(q, txt[:4000], reply_markup=KB([[B("🔙 رجوع", callback_data="afs")]]), parse_mode=None)
        return
    await show(q, fs)


async def _scan(bot, u):
    try:
        me = await bot.get_chat_member("@" + u, bot.id)
        if me.status in ("administrator", "creator"):
            _bad.pop(u, None)
            return u, True, ""
        _bad[u] = "البوت مش أدمن"
        return u, False, "البوت مش أدمن"
    except Exception as e:
        _bad[u] = "البوت مش موجود في القناة"
        return u, False, "البوت مش موجود فيها"


async def show(q, fs):
    rows = [[B(f"الاشتراك الإجباري: {'✅ شغال' if fs.get('enabled') else '❌ متوقف'}", callback_data="afs_toggle")]]
    line = []
    for c in fs["channels"]:
        line.append(B(("⚠️ " if c["u"] in _bad else "") + "@" + c["u"], callback_data=f"afs_ch:{c['u']}"))
        if len(line) == 2:
            rows.append(line)
            line = []
    if line:
        rows.append(line)
    rows += [[B("➕ إضافة قناة", callback_data="afs_add"), B("🔍 فحص القنوات", callback_data="afs_scan")],
             [B("📁 رابط الاشتراك بضغطة واحدة", callback_data="afs_folder")],
             [B("✏️ رسالة الاشتراك", callback_data="afs_text")],
             [B("🔙 لوحة التحكم", callback_data="admin_home")]]
    await core.safe_edit(q, f"🔒 *الاشتراك الإجباري*\n\nعدد القنوات: {len(fs['channels'])}\n"
                            f"📁 رابط الضغطة الواحدة: {'✅ موجود' if fs.get('folder') else '❌ مش موجود'}\n\n"
                            "اضغط على أي قناة لتعديلها أو حذفها.",
                         reply_markup=KB(rows), parse_mode="Markdown")


async def handle_input(update, context, data, waiting):
    msg = update.message
    fs = get(data)
    text = (msg.text or "").strip()
    back = KB([[B("🔙 رجوع", callback_data="afs")]])
    context.user_data.pop("waiting", None)
    if waiting == "fs_add":
        added = []
        have = {c["u"].lower() for c in fs["channels"]}
        for line in re.split(r"[\s,،]+", text):
            m = UNAME.search(line.strip())
            if m and m.group(1).lower() not in have and m.group(1).lower() not in ("joinchat", "addlist"):
                fs["channels"].append({"u": m.group(1)})
                have.add(m.group(1).lower())
                added.append("@" + m.group(1))
        core.save(data)
        _passed.clear()
        await msg.reply_text(("✅ اتضاف: " + " ".join(added)) if added else "⚠️ مفيش قنوات جديدة اتضافت", reply_markup=back)
    elif waiting == "fs_folder":
        if text == "-":
            fs["folder"] = ""
        elif "t.me/addlist/" in text or "t.me/" in text:
            fs["folder"] = text if text.startswith("http") else "https://" + text
        else:
            await msg.reply_text("⚠️ الرابط لازم يكون زي https://t.me/addlist/xxxx", reply_markup=back)
            return
        core.save(data)
        await msg.reply_text("✅ اتحفظ", reply_markup=back)
    elif waiting == "fs_text":
        fs["text"] = msg.text
        core.save(data)
        await msg.reply_text("✅ اتحفظت الرسالة", reply_markup=back)
    elif waiting.startswith("fs_edit:"):
        old = waiting[8:]
        m = UNAME.search(text)
        if not m:
            await msg.reply_text("⚠️ يوزر غلط", reply_markup=back)
            return
        for c in fs["channels"]:
            if c["u"] == old:
                c["u"] = m.group(1)
        _bad.pop(old, None)
        core.save(data)
        _passed.clear()
        await msg.reply_text("✅ اتعدلت", reply_markup=back)
