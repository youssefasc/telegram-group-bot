# -*- coding: utf-8 -*-
"""📢 أداة البرودكاست: رسالة (أي نوع) ← أزرار ← معاينة ← اختيار الجمهور ← إرسال بعداد وتقرير.
الحالة محفوظة في ctx.user_data["bc"]. نفس محرك الإرسال بيستخدمه تطبيق الكلية."""
import asyncio, re

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB, WebAppInfo
from telegram.error import RetryAfter, Forbidden
from telegram.ext import ApplicationHandlerStop

import bot as core

URL_RE = re.compile(r"^(https?://\S+|tg://\S+|t\.me/\S+)$")


# ==================== الأزرار الجاهزة ====================
def ready(data):
    r = {
        "guide": ("🎓 دليل الطالب", {"callback_data": "ans:p_words:__home"}),
        "lib": ("📚 مكتبة الكتب", {"callback_data": "lib:root"}),
        "table": ("🗓️ جدول المحاضرات", {"callback_data": "ans:p_table:"}),
        "tr": ("🌐 المترجم", {"callback_data": "tr:menu"}),
        "ch": ("📢 قناة الكلية الرسمية", {"url": "https://t.me/FOLawCU"}),
    }
    if data.get("app_url"):
        r["app"] = ("📱 افتح تطبيق الكلية", {"web_app": data["app_url"]})
    return r


def build_kb(rows, data, for_group=False):
    """rows: [[{t, u} أو {k: مفتاح زرار جاهز}]]"""
    R = ready(data)
    out = []
    for row in rows or []:
        line = []
        for b in row:
            if b.get("k"):
                if b["k"] not in R:
                    continue
                t, kw = R[b["k"]]
                if "web_app" in kw:
                    if for_group:  # تيليجرام مش بيسمح بأزرار التطبيق في الجروبات
                        kw = {"url": f"https://t.me/{core.load().get('bot_username', 'FOLCUbot')}?start=go"}
                    else:
                        kw = {"web_app": WebAppInfo(kw["web_app"])}
                line.append(B(t, api_kwargs={"style": "primary"}, **kw))
            else:
                line.append(B(b["t"], url=b["u"], api_kwargs={"style": "primary"}))
        if line:
            out.append(line)
    return KB(out) if out else None


def parse_rows(text):
    """كل سطر = صف، والأزرار في نفس الصف بينهم |. الشكل: نص الزرار - لينك"""
    rows, bad = [], []
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        row, ok = [], True
        for part in line.split("|"):
            if " - " not in part and "-" not in part:
                ok = False
                break
            t, u = (part.rsplit(" - ", 1) if " - " in part else part.split("-", 1))
            t, u = t.strip(), u.strip()
            if u.startswith("t.me/"):
                u = "https://" + u
            if not t or not URL_RE.match(u):
                ok = False
                break
            row.append({"t": t, "u": u})
        if ok and row:
            rows.append(row)
        else:
            bad.append(line.strip())
    return rows, bad


# ==================== الجمهور ====================
def blocked(data):
    return set(data.get("blocked_users", []))


def audience(data, key):
    chs = data.get("channels", {})
    bl = blocked(data)
    users = [u for u in data.get("users", {}) if u not in bl and u not in data.get("banned_users", [])]
    groups = [g for g in data.get("groups", {}) if g not in chs and g.startswith("-")]
    return {"users": users, "groups": groups, "all": users + groups, "channels": list(chs)}.get(key, [])


AUD = [("users", "👤 المستخدمين"), ("groups", "👥 الجروبات"), ("all", "🌍 الكل (مستخدمين + جروبات)"), ("channels", "📢 القنوات")]


def mark_blocked(uid):
    d = core.load()
    lst = d.setdefault("blocked_users", [])
    if str(uid) not in lst:
        lst.append(str(uid))
        core.save(d)


# ==================== محرك الإرسال ====================
async def run(bot, ids, send_one, progress=None):
    """بيبعت واحد واحد (~0.04 ثانية بينهم)، يستنى لو RetryAfter، ويسجل الحاظرين."""
    ok = blk = fail = 0
    for i, cid in enumerate(ids, 1):
        for attempt in range(3):
            try:
                await send_one(int(cid))
                ok += 1
                break
            except RetryAfter as e:
                await asyncio.sleep(float(getattr(e, "retry_after", 3)) + 0.5)
                continue
            except Forbidden:
                blk += 1
                if not str(cid).startswith("-"):
                    mark_blocked(cid)
                break
            except Exception as e:
                core.logger.warning(f"bc fail {cid}: {e}")
                fail += 1
                break
        else:
            fail += 1
        if progress and i % 100 == 0:
            try:
                await progress(i, len(ids), ok)
            except Exception:
                pass
        await asyncio.sleep(0.04)
    d = core.load()
    d.setdefault("stats", {})["broadcasts"] = d["stats"].get("broadcasts", 0) + 1
    core.save(d)
    return ok, blk, fail


def report(name, total, ok, blk, fail):
    return (f"📢 *خلص البرودكاست*\n\n🎯 الجمهور: {name} ({total})\n✅ وصل: {ok}\n"
            f"🚫 حاظرين البوت: {blk}\n❌ فشل لأسباب تانية: {fail}")


# ==================== واجهة الأدمن في البوت ====================
def _st(ctx):
    return ctx.user_data.setdefault("bc", {})


async def start(q, ctx):
    ctx.user_data["bc"] = {"step": "msg", "rows": []}
    ctx.user_data.pop("waiting", None)
    await core.safe_edit(q, "📢 *برودكاست*\n\nابعتلي الرسالة اللي عايز تذيعها:\nنص، صورة بكابشن، فيديو، GIF، ملف، أو حوّل رسالة من قناة.",
                         KB([[B("❌ إلغاء", callback_data="bc:x")]]))


def _btn_menu(st, data):
    R = ready(data)
    have = {b.get("k") for r in st.get("rows", []) for b in r}
    rows, line = [], []
    for k, (t, _) in R.items():
        line.append(B(("✅ " if k in have else "➕ ") + t, callback_data=f"bc:r:{k}"))
        if len(line) == 2:
            rows.append(line)
            line = []
    if line:
        rows.append(line)
    rows.append([B("🔗 زرار بلينك", callback_data="bc:l"), B("🗑️ امسح الأزرار", callback_data="bc:c")])
    rows.append([B("👁️ معاينة", callback_data="bc:p", api_kwargs={"style": "success"})])
    rows.append([B("❌ إلغاء", callback_data="bc:x")])
    return KB(rows)


async def _show_btns(ctx, chat_id, data, edit_q=None):
    st = _st(ctx)
    n = sum(len(r) for r in st.get("rows", []))
    txt = f"🔘 *الأزرار* ({n})\n\nضيف أزرار جاهزة بضغطة، أو زرار بلينك، أو اضغط معاينة."
    if edit_q:
        await core.safe_edit(edit_q, txt, _btn_menu(st, data))
    else:
        await ctx.bot.send_message(chat_id, txt, reply_markup=_btn_menu(st, data), parse_mode="Markdown")


async def _preview(ctx, chat_id, data):
    st = _st(ctx)
    await ctx.bot.copy_message(chat_id, st["chat"], st["mid"], reply_markup=build_kb(st["rows"], data))
    rows = [[B(f"{name} ({len(audience(data, k))})", callback_data=f"bc:a:{k}")] for k, name in AUD]
    rows.append([B("✏️ عدّل الأزرار", callback_data="bc:b"), B("❌ إلغاء", callback_data="bc:x")])
    await ctx.bot.send_message(chat_id, "👆 دي المعاينة، كده هتوصل بالظبط.\n\n🎯 تبعتها لمين؟", reply_markup=KB(rows))


async def callback(update, ctx):
    q = update.callback_query
    data = core.load()
    if not core.is_admin(q.from_user.id, data):
        return await q.answer("للأدمن بس", show_alert=True)
    st = _st(ctx)
    p = q.data.split(":")
    act = p[1]
    if act == "x":
        ctx.user_data.pop("bc", None)
        await q.answer("اتلغى")
        return await core.safe_edit(q, "❌ اتلغى البرودكاست.", KB([[B("🔙 لوحة التحكم", callback_data="admin_home")]]))
    if "mid" not in st:
        return await start(q, ctx)
    if act == "r":
        k = p[2]
        rows = st.setdefault("rows", [])
        if any(b.get("k") == k for r in rows for b in r):
            st["rows"] = [[b for b in r if b.get("k") != k] for r in rows]
            st["rows"] = [r for r in st["rows"] if r]
        else:
            rows.append([{"k": k}])
        await q.answer()
        return await _show_btns(ctx, q.message.chat_id, data, q)
    if act == "c":
        st["rows"] = []
        await q.answer("اتمسحت الأزرار")
        return await _show_btns(ctx, q.message.chat_id, data, q)
    if act == "l":
        st["step"] = "links"
        return await core.safe_edit(q, "🔗 ابعت الأزرار، كل سطر = صف:\n\n`نص الزرار - https://link`\n\nولو عايز أكتر من زرار في نفس الصف حط بينهم `|`\nمثال:\n`القناة - https://t.me/FOLawCU | الموقع - https://law.cu.edu.eg`",
                                    KB([[B("🔙 رجوع", callback_data="bc:b")]]))
    if act == "b":
        st["step"] = "btns"
        await q.answer()
        return await _show_btns(ctx, q.message.chat_id, data, q)
    if act == "p":
        await q.answer()
        return await _preview(ctx, q.message.chat_id, data)
    if act == "a":
        key = p[2]
        name = dict(AUD)[key]
        ids = audience(data, key)
        if not ids:
            return await q.answer("مفيش حد في الجمهور ده", show_alert=True)
        await q.answer()
        msg = await q.edit_message_text(f"⏳ بدأ الإرسال لـ {name} (0/{len(ids)})")
        src_chat, src_mid, rows = st["chat"], st["mid"], st["rows"]
        ctx.user_data.pop("bc", None)

        async def one(cid):
            await ctx.bot.copy_message(cid, src_chat, src_mid, reply_markup=build_kb(rows, data, for_group=cid < 0))

        async def prog(i, total, ok):
            await msg.edit_text(f"⏳ جاري الإرسال لـ {name}… {i}/{total} (وصل {ok})")
        ok, blk, fail = await run(ctx.bot, ids, one, prog)
        return await ctx.bot.send_message(q.message.chat_id, report(name, len(ids), ok, blk, fail), parse_mode="Markdown",
                                          reply_markup=KB([[B("🔙 لوحة التحكم", callback_data="admin_home")]]))


async def on_message(update, ctx):
    msg = update.message
    if ctx.user_data.get("app_media") and msg and not msg.text and core.is_admin(msg.from_user.id):
        ctx.user_data.pop("app_media", None)
        d = core.load()
        typ = "photo" if msg.photo else "video" if msg.video else "animation" if msg.animation else "document" if msg.document else "media"
        d.setdefault("_app_media", {})[str(msg.from_user.id)] = {"chat": msg.chat_id, "mid": msg.message_id, "type": typ}
        core.save(d)
        await msg.reply_text("✅ اتسجلت. ارجع للتطبيق وكمّل البرودكاست.")
        raise ApplicationHandlerStop
    st = ctx.user_data.get("bc")
    if not st or not msg or update.effective_chat.type != "private" or not core.is_admin(msg.from_user.id):
        return
    data = core.load()
    if st.get("step") == "msg":
        st.update(chat=msg.chat_id, mid=msg.message_id, step="btns", rows=[])
        await _show_btns(ctx, msg.chat_id, data)
        raise ApplicationHandlerStop
    if st.get("step") == "links":
        rows, bad = parse_rows(msg.text or "")
        st.setdefault("rows", []).extend(rows)
        st["step"] = "btns"
        if bad:
            await msg.reply_text("⚠️ السطور دي مش مظبوطة ومتضافتش:\n" + "\n".join("• " + b for b in bad[:10]) +
                                 "\n\nالشكل الصح: `نص الزرار - https://link`", parse_mode="Markdown")
        await _show_btns(ctx, msg.chat_id, data)
        raise ApplicationHandlerStop
