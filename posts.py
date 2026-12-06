# صانع المنشورات بالأزرار: الأدمن يبعت المنشور + الأزرار، والبوت يجهزه ويبعته لأي جروب/قناة أو يشاركه إنلاين
import uuid
from telegram import (InlineKeyboardButton as B, InlineKeyboardMarkup as KB, InlineQueryResultArticle,
                      InlineQueryResultCachedPhoto, InlineQueryResultCachedVideo, InlineQueryResultCachedDocument,
                      InputTextMessageContent)
from telegram.ext import ApplicationHandlerStop
import bot as core

HELP_BTNS = ("🔘 ابعت الأزرار، كل سطر = صف:\n\n"
             "`اسم الزرار - https://t.me/...`\n"
             "ولو عايز زرارين جنب بعض في نفس الصف حط بينهم `&&`\n\n"
             "مثال:\n`قناة الكلية - https://t.me/FOLawCU && الجروب - https://t.me/xxx`\n`الموقع - https://law.cu.edu.eg`\n\n"
             "أو اضغط «من غير أزرار».")


def _posts(data):
    return data.setdefault("posts", {})


def _kb(post):
    rows = [[B(b["t"], url=b["u"], api_kwargs={"style": "primary"}) for b in r] for r in post.get("btns", [])]
    return KB(rows) if rows else None


def parse_btns(text):
    rows = []
    for line in text.strip().splitlines():
        row = []
        for part in line.split("&&"):
            for sep in (" - ", " | ", "|", "-"):
                if sep in part:
                    t, u = part.rsplit(sep, 1) if sep != "-" else part.split(sep, 1)
                    t, u = t.strip(), u.strip()
                    if t and (u.startswith("http") or u.startswith("tg://")):
                        row.append({"t": t, "u": u})
                    elif t and u.startswith("@"):
                        row.append({"t": t, "u": "https://t.me/" + u[1:]})
                    break
        if row:
            rows.append(row)
    return rows


async def send_post(bot, chat_id, p):
    kw = {"reply_markup": _kb(p), "parse_mode": "HTML"}
    t = p["type"]
    if t == "text":
        return await bot.send_message(chat_id, p["text"], disable_web_page_preview=p.get("nopv", False), **kw)
    cap = {"caption": p.get("text") or None}
    if t == "photo":
        return await bot.send_photo(chat_id, p["fid"], **cap, **kw)
    if t == "video":
        return await bot.send_video(chat_id, p["fid"], **cap, **kw)
    if t == "animation":
        return await bot.send_animation(chat_id, p["fid"], **cap, **kw)
    if t == "audio":
        return await bot.send_audio(chat_id, p["fid"], **cap, **kw)
    return await bot.send_document(chat_id, p["fid"], **cap, **kw)


def _targets(data, channels):
    chs = data.get("channels", {})
    out = []
    if channels:
        for cid, c in chs.items():
            t = (c.get("title") if isinstance(c, dict) else None) or (data.get("groups", {}).get(cid) or {}).get("title") or cid
            out.append((cid, t))
    else:
        for gid, g in data.get("groups", {}).items():
            if gid not in chs and gid.startswith("-"):
                out.append((gid, g.get("title") or gid))
    return out


def _menu_kb(pid):
    return KB([
        [B("📢 ابعته لقناة", callback_data=f"pm:toc:{pid}", api_kwargs={"style": "primary"}),
         B("👥 ابعته لجروب", callback_data=f"pm:tog:{pid}", api_kwargs={"style": "primary"})],
        [B("🔗 شارك المنشور (إنلاين)", switch_inline_query=f"post {pid}", api_kwargs={"style": "success"})],
        [B("✏️ غيّر الأزرار", callback_data=f"pm:eb:{pid}"), B("🗑️ احذف", callback_data=f"pm:del:{pid}")],
        [B("🔙 المنشورات", callback_data="pm:home")],
    ])


async def show_home(q, data):
    posts = _posts(data)
    rows = [[B("➕ منشور جديد", callback_data="pm:new", api_kwargs={"style": "success"})]]
    for pid, p in list(posts.items())[-15:][::-1]:
        title = (p.get("text") or p["type"]).replace("\n", " ")
        title = __import__("re").sub(r"<[^>]+>", "", title)[:30] or p["type"]
        rows.append([B(f"📝 {title}", callback_data=f"pm:open:{pid}")])
    rows.append([B("🔙 لوحة التحكم", callback_data="admin_home")])
    await core.safe_edit(q, "📝 *صانع المنشورات*\n\nاعمل منشور بأزرار وابعته لأي جروب أو قناة، أو شاركه من أي شات بالإنلاين.",
                         KB(rows))


async def callback(update, context):
    q = update.callback_query
    if not core.is_admin(q.from_user.id):
        return await q.answer("للأدمن بس", show_alert=True)
    data = core.load()
    posts = _posts(data)
    parts = q.data.split(":")
    act = parts[1]
    pid = parts[2] if len(parts) > 2 else None
    if act == "home":
        context.user_data.pop("pm", None)
        return await show_home(q, data)
    if act == "new":
        context.user_data["pm"] = "content"
        return await core.safe_edit(q, "✍️ ابعت المنشور دلوقتي (نص، صورة، فيديو، ملف...) بالتنسيق اللي تحبه.",
                                    KB([[B("❌ إلغاء", callback_data="pm:home")]]))
    p = posts.get(pid)
    if not p:
        await q.answer("المنشور ده اتحذف")
        return await show_home(q, data)
    if act == "open":
        await q.answer()
        await send_post(context.bot, q.message.chat_id, p)
        return await q.message.reply_text("👆 ده المنشور. تعمل فيه إيه؟", reply_markup=_menu_kb(pid))
    if act == "eb":
        context.user_data["pm"] = f"btns:{pid}"
        return await core.safe_edit(q, HELP_BTNS, KB([[B("🚫 من غير أزرار", callback_data=f"pm:nob:{pid}")],
                                                       [B("❌ إلغاء", callback_data="pm:home")]]))
    if act == "nob":
        context.user_data.pop("pm", None)
        p["btns"] = []
        core.save(data)
        await q.answer()
        await send_post(context.bot, q.message.chat_id, p)
        return await q.message.reply_text("✅ المنشور جاهز 👆", reply_markup=_menu_kb(pid))
    if act == "del":
        posts.pop(pid, None)
        core.save(data)
        await q.answer("اتحذف")
        return await show_home(q, data)
    if act in ("toc", "tog"):
        chans = act == "toc"
        targets = _targets(data, chans)
        rows = [[B(("📢 كل القنوات" if chans else "👥 كل الجروبات") + f" ({len(targets)})",
                   callback_data=f"pm:all{'c' if chans else 'g'}:{pid}", api_kwargs={"style": "success"})]]
        for tid, title in targets:
            rows.append([B(("📢 " if chans else "👥 ") + title[:35], callback_data=f"pm:go:{pid}:{tid}")])
        if chans:
            rows.append([B("✍️ قناة تانية (اكتب يوزرها)", callback_data=f"pm:at:{pid}")])
        rows.append([B("🔙 رجوع", callback_data=f"pm:back:{pid}")])
        return await core.safe_edit(q, ("📢 تبعته لأنهي قناة؟" if chans else "👥 تبعته لأنهي جروب؟") +
                                    "\n(لازم البوت يكون أدمن هناك)", KB(rows))
    if act in ("allc", "allg"):
        targets = _targets(data, act == "allc")
        await q.answer("⏳ جاري الإرسال...")
        ok, bad = 0, []
        for tid, title in targets:
            try:
                await send_post(context.bot, int(tid), p)
                ok += 1
            except Exception:
                bad.append(title)
        txt = f"✅ اتبعت لـ {ok} من {len(targets)}"
        if bad:
            txt += "\n\n❌ مبعتش لـ:\n" + "\n".join("• " + t for t in bad[:20]) + "\n(غالباً البوت مش أدمن هناك)"
        return await q.message.reply_text(txt, reply_markup=_menu_kb(pid))
    if act == "back":
        return await core.safe_edit(q, "👆 تعمل في المنشور إيه؟", _menu_kb(pid))
    if act == "at":
        context.user_data["pm"] = f"to:{pid}"
        return await core.safe_edit(q, "ابعت يوزر القناة أو الجروب، مثال: `@FOLawCU`",
                                    KB([[B("❌ إلغاء", callback_data=f"pm:back:{pid}")]]))
    if act == "go":
        target = parts[3]
        try:
            await send_post(context.bot, int(target) if target.lstrip("-").isdigit() else target, p)
            await q.answer("✅ اتبعت", show_alert=True)
        except Exception as e:
            await q.answer(f"❌ مبعتش: {str(e)[:150]}", show_alert=True)


async def on_message(update, context):
    st = context.user_data.get("pm")
    msg = update.message
    if not st or not msg or update.effective_chat.type != "private" or not core.is_admin(msg.from_user.id):
        return
    data = core.load()
    posts = _posts(data)
    if st == "content":
        p = {"text": msg.text_html if msg.text else (msg.caption_html or ""), "btns": []}
        if msg.text:
            p["type"] = "text"
        elif msg.photo:
            p.update(type="photo", fid=msg.photo[-1].file_id)
        elif msg.video:
            p.update(type="video", fid=msg.video.file_id)
        elif msg.animation:
            p.update(type="animation", fid=msg.animation.file_id)
        elif msg.audio:
            p.update(type="audio", fid=msg.audio.file_id)
        elif msg.document:
            p.update(type="document", fid=msg.document.file_id)
        else:
            await msg.reply_text("النوع ده مش مدعوم، ابعت نص أو صورة أو فيديو أو ملف.")
            raise ApplicationHandlerStop
        pid = uuid.uuid4().hex[:8]
        posts[pid] = p
        core.save(data)
        context.user_data["pm"] = f"btns:{pid}"
        await msg.reply_text(HELP_BTNS, parse_mode="Markdown",
                             reply_markup=KB([[B("🚫 من غير أزرار", callback_data=f"pm:nob:{pid}")]]))
        raise ApplicationHandlerStop
    if st.startswith("btns:"):
        pid = st[5:]
        p = posts.get(pid)
        rows = parse_btns(msg.text or "")
        if not p or not rows:
            await msg.reply_text("⚠️ مفهمتش الأزرار. اكتبها كده:\n`اسم الزرار - https://...`", parse_mode="Markdown")
            raise ApplicationHandlerStop
        p["btns"] = rows
        core.save(data)
        context.user_data.pop("pm", None)
        await send_post(context.bot, msg.chat_id, p)
        await msg.reply_text("✅ المنشور جاهز 👆 تعمل فيه إيه؟", reply_markup=_menu_kb(pid))
        raise ApplicationHandlerStop
    if st.startswith("to:"):
        pid = st[3:]
        context.user_data.pop("pm", None)
        target = (msg.text or "").strip()
        target = target.replace("https://t.me/", "@") if target.startswith("https://t.me/") else target
        try:
            await send_post(context.bot, target, posts[pid])
            await msg.reply_text("✅ اتبعت", reply_markup=_menu_kb(pid))
        except Exception as e:
            await msg.reply_text(f"❌ مبعتش: {str(e)[:150]}\nاتأكد إن البوت أدمن هناك.", reply_markup=_menu_kb(pid))
        raise ApplicationHandlerStop


async def inline_query(update, context):
    iq = update.inline_query
    data = core.load()
    posts = _posts(data)
    query = (iq.query or "").strip()
    pid = query.split()[-1] if query.startswith("post") and query.split()[1:] else None
    items = [(pid, posts[pid])] if pid in posts else ([] if not core.is_admin(iq.from_user.id) else list(posts.items())[-10:][::-1])
    res = []
    for k, p in items:
        kb = _kb(p)
        title = __import__("re").sub(r"<[^>]+>", "", p.get("text") or "")[:50] or "منشور"
        cap = {"caption": p.get("text") or None, "parse_mode": "HTML", "reply_markup": kb}
        if p["type"] == "text":
            res.append(InlineQueryResultArticle(k, title, InputTextMessageContent(p["text"], parse_mode="HTML"),
                                                reply_markup=kb, description="📝 منشور"))
        elif p["type"] == "photo":
            res.append(InlineQueryResultCachedPhoto(k, p["fid"], title=title, **cap))
        elif p["type"] == "video":
            res.append(InlineQueryResultCachedVideo(k, p["fid"], title, **cap))
        elif p["type"] == "document":
            res.append(InlineQueryResultCachedDocument(k, title, p["fid"], **cap))
    await iq.answer(res, cache_time=5, is_personal=True)
