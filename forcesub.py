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


def bot_channels(data):
    """كل القنوات اللي ظاهرة فعلاً للطالب في البوت (من صفحات القنوات وكل الصفحات اللي توصلها)."""
    import answers
    pages = answers.get(data)["pages"]
    seen, out, stack = set(), [], ["p_words"]
    while stack:
        pid = stack.pop(0)
        if pid in seen or pid not in pages:
            continue
        seen.add(pid)
        for row in pages[pid].get("buttons", []):
            for b in row:
                if b.get("page"):
                    stack.append(b["page"])
                u = b.get("url") or ""
                m = re.match(r"https?://t\.me/([A-Za-z][A-Za-z0-9_]{3,})/?$", u)
                if m and m.group(1).lower() not in [x.lower() for x in out] and m.group(1).lower() not in ("addlist", "joinchat"):
                    out.append(m.group(1))
    return out


def channels(data):
    fs = get(data)
    excl = {x.lower() for x in fs.get("excluded", [])}
    lst = [u for u in bot_channels(data) if u.lower() not in excl]
    for c in fs.get("extra", []):
        if c.lower() not in [x.lower() for x in lst] and c.lower() not in excl:
            lst.append(c)
    return lst


def get(data):
    fs = data.get("force_sub")
    if fs and "channels" in fs:  # نسخة قديمة: القايمة بقت تتسحب من البوت تلقائي
        fs.pop("channels")
        fs.setdefault("extra", [])
        fs.setdefault("excluded", [])
    if not fs:
        fs = data["force_sub"] = {"enabled": False, "extra": [], "excluded": [], "folder": "",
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
    chs = channels(data)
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
    if not fs.get("enabled") or not channels(data):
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
            [B("🗑️ حذف من الاشتراك الإجباري", callback_data=f"afs_del:{u}")],
            [B("🔙 رجوع", callback_data="afs")]]), parse_mode=None)
        return
    elif cb.startswith("afs_del:"):
        u = cb[8:]
        fs["extra"] = [c for c in fs["extra"] if c.lower() != u.lower()]
        if u.lower() in [x.lower() for x in bot_channels(data)]:
            fs["excluded"].append(u)
        _bad.pop(u, None)
        _passed.clear()
        core.save(data)
    elif cb.startswith("afs_back:"):
        u = cb[9:]
        fs["excluded"] = [c for c in fs["excluded"] if c.lower() != u.lower()]
        _passed.clear()
        core.save(data)
    elif cb == "afs_scan":
        await core.safe_edit(q, "🔍 جاري الفحص...", parse_mode=None)
        res = await asyncio.gather(*[_scan(context.bot, u) for u in channels(data)])
        lines = [f"{'✅' if ok else '❌'} @{u}" + ("" if ok else f" — {why}") for u, ok, why in res]
        bad = sum(1 for _, ok, _ in res if not ok)
        txt = ("🔍 نتيجة الفحص:\n\n" + "\n".join(lines) +
               (f"\n\n⚠️ {bad} قناة البوت مش أدمن فيها، فمش هيقدر يتأكد إن الطالب مشترك فيها (هيتم تجاهلها في التحقق). "
                "ضيف البوت أدمن فيها عشان تشتغل." if bad else "\n\n✅ كل القنوات تمام"))
        await core.safe_edit(q, txt[:4000], reply_markup=KB([[B("🔙 رجوع", callback_data="afs")]]), parse_mode=None)
        return
    await show(q, fs, data)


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


async def show(q, fs, data):
    rows = [[B(f"الاشتراك الإجباري: {'✅ شغال' if fs.get('enabled') else '❌ متوقف'}", callback_data="afs_toggle")]]
    line = []
    chs = channels(data)
    for u in chs:
        line.append(B(("⚠️ " if u in _bad else "") + "@" + u, callback_data=f"afs_ch:{u}"))
        if len(line) == 2:
            rows.append(line)
            line = []
    if line:
        rows.append(line)
    for u in fs.get("excluded", []):
        rows.append([B(f"↩️ رجّع @{u} (مستبعدة)", callback_data=f"afs_back:{u}")])
    rows += [[B("➕ إضافة قناة", callback_data="afs_add"), B("🔍 فحص القنوات", callback_data="afs_scan")],
             [B("📁 رابط الاشتراك بضغطة واحدة", callback_data="afs_folder")],
             [B("✏️ رسالة الاشتراك", callback_data="afs_text")],
             [B("🔙 لوحة التحكم", callback_data="admin_home")]]
    await core.safe_edit(q, f"🔒 *الاشتراك الإجباري*\n\nعدد القنوات: {len(chs)}\n"
                            "📌 القايمة بتتسحب تلقائي من القنوات اللي في البوت (أي تعديل في صفحات القنوات بيتطبق هنا)\n"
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
        have = {c.lower() for c in channels(data)}
        for line in re.split(r"[\s,،]+", text):
            m = UNAME.search(line.strip())
            if m and m.group(1).lower() not in have and m.group(1).lower() not in ("joinchat", "addlist"):
                fs["extra"].append(m.group(1))
                fs["excluded"] = [x for x in fs["excluded"] if x.lower() != m.group(1).lower()]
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
