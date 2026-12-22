# -*- coding: utf-8 -*-
"""📚 مكتبة الكتب: أقسام متداخلة (فرقة ← مجموعة ← مادة) وكل قسم ممكن يكون فيه ملفات.
كل حاجة بتتعدل من لوحة الأدمن."""
import json
import os
import re

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB

import bot as core

SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "library_seed.json")
LINK_RE = re.compile(r"(?:https?://)?t\.me/(?:c/)?([A-Za-z0-9_]+)/(\d+)")


# ==================== DATA ====================
def get_lib(data):
    if "library" not in data:
        try:
            with open(SEED, encoding="utf-8") as f:
                data["library"] = json.load(f)
        except Exception:
            data["library"] = {"enabled": True, "text": "📚 *مكتبة الكتب*", "caption": "",
                               "nodes": {"root": {"title": "📚 مكتبة الكتب", "children": [], "files": []}},
                               "next": 1}
    return data["library"]


def parent_of(lib, nid):
    for k, n in lib["nodes"].items():
        if nid in n["children"]:
            return k
    return None


def new_node(lib, parent, title):
    nid = f"n{lib['next']}"
    lib["next"] += 1
    lib["nodes"][nid] = {"title": title, "children": [], "files": []}
    lib["nodes"][parent]["children"].append(nid)
    return nid


def delete_node(lib, nid):
    node = lib["nodes"].pop(nid, None)
    if not node:
        return
    for c in node["children"]:
        delete_node(lib, c)
    for n in lib["nodes"].values():
        if nid in n["children"]:
            n["children"].remove(nid)


def count_files(lib, nid):
    n = lib["nodes"].get(nid)
    if not n:
        return 0
    return len(n["files"]) + sum(count_files(lib, c) for c in n["children"])


def user_button(data):
    lib = get_lib(data)
    if lib.get("enabled", True) and lib["nodes"]["root"]["children"]:
        return [B("📚 مكتبة الكتب", callback_data="lib:root")]
    return None


# ==================== SENDING ====================
async def send_file(bot, chat_id, f, caption):
    title = f.get("name") if f.get("type", "document") == "document" and "file_id" in f else None
    cap = "\n\n".join(x for x in (f"📘 {title}" if title else None, caption) if x)
    kw = {"caption": cap} if cap else {}
    if "file_id" in f:
        t = f.get("type", "document")
        fid = f["file_id"]
        if t == "photo":
            return await bot.send_photo(chat_id, fid, **kw)
        if t == "video":
            return await bot.send_video(chat_id, fid, **kw)
        if t == "audio":
            return await bot.send_audio(chat_id, fid, **kw)
        if t == "voice":
            return await bot.send_voice(chat_id, fid, **kw)
        return await bot.send_document(chat_id, fid, **kw)
    return await bot.copy_message(chat_id, f["chat"], f["msg"], **kw)


async def send_files(bot, chat_id, files, caption):
    """الملفات بتتنسخ من رسالة القناة وتتبعت للطالب جوه الشات (مش لينك).
    شرط: البوت يكون عضو/أدمن في القناة اللي فيها الملف."""
    ok = 0
    failed = []
    for f in files:
        try:
            await send_file(bot, chat_id, f, caption)
            ok += 1
        except Exception as e:
            core.logger.warning(f"library send failed {f}: {e}")
            failed.append((f, str(e)))
    if failed:
        try:
            await bot.send_message(chat_id, "⚠️ في ملف مش متاح دلوقتي، وجاري إصلاحه. جرب تاني بعد شوية 🙏")
        except Exception:
            pass
        # تنبيه للأدمن بالملف اللي فيه مشكلة
        lines = []
        for f, err in failed[:10]:
            where = f"https://t.me/{f['chat'].lstrip('@')}/{f['msg']}" if "chat" in f else f.get("name", "ملف مرفوع")
            hint = "البوت مش عضو في القناة دي — ضيفه أدمن فيها" if "not found" in err.lower() or "chat not found" in err.lower() else err[:80]
            lines.append(f"• {where}\n  ↳ {hint}")
        try:
            await bot.send_message(core.ADMIN_ID, "📚⚠️ ملف في المكتبة مبعتش لطالب:\n\n" + "\n".join(lines),
                                   disable_web_page_preview=True)
        except Exception:
            pass
    return ok


def file_label(f, i):
    if "file_id" in f:
        return f"{i+1}. {f.get('name') or f.get('type', 'ملف')}"
    return f"{i+1}. {f['chat']}/{f['msg']}"


# ==================== USER VIEW ====================
def user_view(lib, nid):
    node = lib["nodes"][nid]
    rows = [[B(lib["nodes"][c]["title"], callback_data=f"lib:{c}")]
            for c in node["children"] if c in lib["nodes"] and count_files(lib, c) > 0]  # الأقسام الفاضية متظهرش للطالب
    par = parent_of(lib, nid)
    if par:
        rows.append([B("🔙 رجوع", callback_data=f"lib:{par}")])
    else:
        rows.append([B("🏠 الرئيسية", callback_data="home")])
    if nid == "root":
        text = lib.get("text") or "📚 مكتبة الكتب"
    else:
        text = f"📂 *{node['title']}*\n\nاختار من القائمة ⬇️"
    return text, KB(rows)


async def open_user(query, context, data, nid):
    lib = get_lib(data)
    if nid not in lib["nodes"]:
        nid = "root"
    node = lib["nodes"][nid]
    if not node["children"]:
        if not node["files"]:
            await query.answer("⏳ جاري الإضافة قريباً", show_alert=True)
            return
        import spam
        if spam.repeated(query.from_user.id, "lib:" + nid, 20):
            await query.answer("⬆️ لسه مبعوتلك فوق", show_alert=True)
            return
        await query.answer("📤 جاري الإرسال...")
        await send_files(context.bot, query.message.chat_id, node["files"], lib.get("caption"))
        return
    text, kb = user_view(lib, nid)
    await core.safe_edit(query, text, reply_markup=kb, parse_mode="Markdown")
    import spam
    if node["files"] and not spam.repeated(query.from_user.id, "lib:" + nid, 20):
        await send_files(context.bot, query.message.chat_id, node["files"], lib.get("caption"))


# ==================== ADMIN VIEW ====================
def admin_view(lib, nid):
    node = lib["nodes"][nid]
    rows = []
    for c in node["children"]:
        if c in lib["nodes"]:
            cn = lib["nodes"][c]
            rows.append([B(f"📁 {cn['title']} ({count_files(lib, c)})", callback_data=f"alib:{c}")])
    rows.append([B("➕ إضافة قسم", callback_data=f"alib_add:{nid}"),
                 B("📎 إضافة ملفات", callback_data=f"alib_addf:{nid}")])
    if node["files"]:
        rows.append([B(f"📄 ملفات القسم ده ({len(node['files'])})", callback_data=f"alib_files:{nid}")])
    if nid != "root":
        rows.append([B("✏️ تغيير الاسم", callback_data=f"alib_ren:{nid}"),
                     B("🔼 لفوق", callback_data=f"alib_up:{nid}"),
                     B("🗑️ حذف", callback_data=f"alib_del:{nid}")])
        rows.append([B("🔙 رجوع", callback_data=f"alib:{parent_of(lib, nid) or 'root'}")])
    else:
        st = "✅ ظاهرة" if lib.get("enabled", True) else "❌ مخفية"
        rows.append([B(f"المكتبة للمستخدمين: {st}", callback_data="alib_toggle")])
        rows.append([B("✏️ رسالة المكتبة", callback_data="alib_text"),
                     B("🏷️ تعليق الملفات", callback_data="alib_cap")])
        rows.append([B("🔙 لوحة التحكم", callback_data="admin_home")])
    path = []
    cur = nid
    while cur:
        path.append(lib["nodes"][cur]["title"])
        cur = parent_of(lib, cur)
    text = ("🛠️ *إدارة المكتبة*\n\n📍 " + " ← ".join(reversed(path)) +
            f"\n\n📁 أقسام: {len(node['children'])}   📄 ملفات هنا: {len(node['files'])}"
            f"\n📦 إجمالي الملفات تحت القسم ده: {count_files(lib, nid)}")
    if nid == "root":
        text += f"\n🏷️ تعليق الملفات: {lib.get('caption') or 'مفيش'}"
    return text, KB(rows)


async def show_admin(query, data, nid):
    lib = get_lib(data)
    if nid not in lib["nodes"]:
        nid = "root"
    text, kb = admin_view(lib, nid)
    await core.safe_edit(query, text, reply_markup=kb, parse_mode="Markdown")


def files_view(lib, nid):
    node = lib["nodes"][nid]
    rows = [[B(f"🗑️ {file_label(f, i)}", callback_data=f"alib_fdel:{nid}:{i}")]
            for i, f in enumerate(node["files"])]
    rows.append([B("👁️ معاينة الكل", callback_data=f"alib_prev:{nid}")])
    rows.append([B("🔙 رجوع", callback_data=f"alib:{nid}")])
    return f"📄 *ملفات: {node['title']}*\n\nاضغط على أي ملف لحذفه", KB(rows)


# ==================== CALLBACKS ====================
async def callback(update, context):
    q = update.callback_query
    cb = q.data
    data = core.load()
    lib = get_lib(data)

    if cb.startswith("lib:"):
        await open_user(q, context, data, cb[4:])
        return

    if not core.is_admin(q.from_user.id, data):
        await q.answer("❌ مش مسموح", show_alert=True)
        return

    def cancel_kb(nid):
        return KB([[B("❌ إلغاء", callback_data=f"alib:{nid}")]])

    if cb.startswith("alib:"):
        context.user_data.pop("waiting", None)
        await q.answer()
        await show_admin(q, data, cb[5:])

    elif cb.startswith("alib_add:"):
        nid = cb[9:]
        context.user_data["waiting"] = f"lib_add:{nid}"
        await q.answer()
        await core.safe_edit(q, "➕ *إضافة قسم*\n\nابعت اسم القسم.\nلو عايز تضيف كذا قسم مرة واحدة، اكتب كل اسم في سطر.",
                             reply_markup=cancel_kb(nid), parse_mode="Markdown")

    elif cb.startswith("alib_addf:"):
        nid = cb[10:]
        context.user_data["waiting"] = f"lib_addf:{nid}"
        await q.answer()
        await core.safe_edit(
            q, "📎 *إضافة ملفات*\n\nابعت الملفات هنا (PDF أو صور أو فيديو)، أو ابعت روابط رسائل من قناة عامة زي:\n"
               "`https://t.me/FOLawCU/123`\n(كل رابط في سطر)\n\nلما تخلص اضغط ✅ تم",
            reply_markup=KB([[B("✅ تم", callback_data=f"alib:{nid}")]]), parse_mode="Markdown")

    elif cb.startswith("alib_ren:"):
        nid = cb[9:]
        context.user_data["waiting"] = f"lib_ren:{nid}"
        await q.answer()
        await core.safe_edit(q, f"✏️ الاسم الحالي: *{lib['nodes'][nid]['title']}*\n\nابعت الاسم الجديد:",
                             reply_markup=cancel_kb(nid), parse_mode="Markdown")

    elif cb.startswith("alib_up:"):
        nid = cb[8:]
        par = parent_of(lib, nid)
        ch = lib["nodes"][par]["children"]
        i = ch.index(nid)
        if i > 0:
            ch[i - 1], ch[i] = ch[i], ch[i - 1]
            core.save(data)
            await q.answer("🔼 اتحرك لفوق")
        else:
            await q.answer("ده أول واحد أصلاً")
        await show_admin(q, data, par)

    elif cb.startswith("alib_del:"):
        nid = cb[9:]
        await q.answer()
        n = lib["nodes"][nid]
        await core.safe_edit(
            q, f"⚠️ متأكد إنك عايز تحذف *{n['title']}*؟\nهيتحذف معاه كل الأقسام والملفات اللي جواه ({count_files(lib, nid)} ملف).",
            reply_markup=KB([[B("🗑️ أيوه احذف", callback_data=f"alib_delok:{nid}")],
                             [B("❌ لأ", callback_data=f"alib:{nid}")]]), parse_mode="Markdown")

    elif cb.startswith("alib_delok:"):
        nid = cb[11:]
        par = parent_of(lib, nid) or "root"
        delete_node(lib, nid)
        core.save(data)
        await q.answer("✅ اتحذف")
        await show_admin(q, data, par)

    elif cb.startswith("alib_files:"):
        nid = cb[11:]
        await q.answer()
        text, kb = files_view(lib, nid)
        await core.safe_edit(q, text, reply_markup=kb, parse_mode="Markdown")

    elif cb.startswith("alib_fdel:"):
        _, nid, idx = cb.split(":")
        files = lib["nodes"][nid]["files"]
        if int(idx) < len(files):
            files.pop(int(idx))
            core.save(data)
        await q.answer("✅ اتحذف الملف")
        if files:
            text, kb = files_view(lib, nid)
            await core.safe_edit(q, text, reply_markup=kb, parse_mode="Markdown")
        else:
            await show_admin(q, data, nid)

    elif cb.startswith("alib_prev:"):
        nid = cb[10:]
        await q.answer("📤 جاري الإرسال...")
        await send_files(context.bot, q.message.chat_id, lib["nodes"][nid]["files"], lib.get("caption"))

    elif cb == "alib_toggle":
        lib["enabled"] = not lib.get("enabled", True)
        core.save(data)
        await q.answer("✅ اتغيرت")
        await show_admin(q, data, "root")

    elif cb == "alib_text":
        context.user_data["waiting"] = "lib_text"
        await q.answer()
        await core.safe_edit(q, f"✏️ الرسالة الحالية:\n\n{lib.get('text','')}\n\nابعت الرسالة الجديدة اللي هتظهر أول ما الطالب يفتح المكتبة:",
                             reply_markup=cancel_kb("root"), parse_mode=None)

    elif cb == "alib_cap":
        context.user_data["waiting"] = "lib_cap"
        await q.answer()
        await core.safe_edit(q, f"🏷️ التعليق الحالي: {lib.get('caption') or 'مفيش'}\n\nابعت التعليق اللي يتكتب تحت كل ملف (زي @FOLawCU)، أو ابعت - عشان تشيله:",
                             reply_markup=cancel_kb("root"), parse_mode=None)


# ==================== ADMIN INPUT ====================
async def handle_input(update, context, data, waiting):
    msg = update.message
    lib = get_lib(data)
    text = (msg.text or "").strip()

    def back(nid, label="🔙 رجوع للقسم"):
        return KB([[B(label, callback_data=f"alib:{nid}")]])

    if waiting.startswith("lib_add:"):
        nid = waiting[8:]
        names = [t.strip() for t in text.split("\n") if t.strip()]
        if not names:
            await msg.reply_text("⚠️ ابعت اسم القسم نص")
            return
        for t in names:
            new_node(lib, nid, t)
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text(f"✅ اتضاف {len(names)} قسم", reply_markup=back(nid))

    elif waiting.startswith("lib_addf:"):
        nid = waiting[9:]
        node = lib["nodes"][nid]
        added = 0
        if msg.document:
            node["files"].append({"type": "document", "file_id": msg.document.file_id,
                                  "name": msg.document.file_name or "ملف"})
            added = 1
        elif msg.photo:
            node["files"].append({"type": "photo", "file_id": msg.photo[-1].file_id, "name": "صورة"})
            added = 1
        elif msg.video:
            node["files"].append({"type": "video", "file_id": msg.video.file_id, "name": "فيديو"})
            added = 1
        elif msg.audio:
            node["files"].append({"type": "audio", "file_id": msg.audio.file_id,
                                  "name": msg.audio.file_name or "صوت"})
            added = 1
        elif msg.voice:
            node["files"].append({"type": "voice", "file_id": msg.voice.file_id, "name": "فويس"})
            added = 1
        else:
            for m in LINK_RE.finditer(text):
                node["files"].append({"chat": "@" + m.group(1), "msg": int(m.group(2))})
                added += 1
        if not added:
            await msg.reply_text("⚠️ ابعت ملف أو رابط رسالة من قناة عامة")
            return
        core.save(data)
        await msg.reply_text(f"✅ اتضاف {added} — الإجمالي في القسم: {len(node['files'])}\nابعت كمان أو اضغط ✅ تم",
                             reply_markup=back(nid, "✅ تم"))

    elif waiting.startswith("lib_ren:"):
        nid = waiting[8:]
        if not text:
            await msg.reply_text("⚠️ ابعت الاسم نص")
            return
        lib["nodes"][nid]["title"] = text
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتغير الاسم", reply_markup=back(nid))

    elif waiting == "lib_text":
        if not text:
            return
        lib["text"] = text
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتحفظت رسالة المكتبة", reply_markup=back("root"))

    elif waiting == "lib_cap":
        lib["caption"] = "" if text == "-" else text
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتحفظ التعليق", reply_markup=back("root"))


# ==================== استيراد بالتحويل ====================
def import_forward(data, msg):
    """لو الأدمن حوّل للبوت رسالة ملف من قناة، والرسالة دي موجودة في المكتبة كرابط،
    البوت يحفظ الملف نفسه (file_id) بدل الرابط، فيتبعت للطلاب من غير ما البوت يبقى في القناة.
    بيرجع عدد الأماكن اللي اتحدثت."""
    o = getattr(msg, "forward_origin", None)
    chat = getattr(o, "chat", None)
    mid = getattr(o, "message_id", None)
    if not chat or not mid:
        return 0, []
    uname = (chat.username or "").lower()
    if msg.document:
        newf = {"type": "document", "file_id": msg.document.file_id, "name": msg.document.file_name or "ملف"}
    elif msg.video:
        newf = {"type": "video", "file_id": msg.video.file_id, "name": "فيديو"}
    elif msg.audio:
        newf = {"type": "audio", "file_id": msg.audio.file_id, "name": msg.audio.file_name or "صوت"}
    elif msg.photo:
        newf = {"type": "photo", "file_id": msg.photo[-1].file_id, "name": "صورة"}
    else:
        return 0, []
    lib = get_lib(data)
    hits, where = 0, []
    for nid, n in lib["nodes"].items():
        for i, f in enumerate(n["files"]):
            if "chat" in f and f["chat"].lstrip("@").lower() == uname and int(f["msg"]) == int(mid):
                n["files"][i] = dict(newf, src=f"{f['chat']}/{f['msg']}")
                hits += 1
                where.append(n["title"])
    # نفس الملف ممكن يكون مستخدم في الردود الذكية
    import answers as _ans
    a = _ans.get(data)
    if a:
        for p in a.get("pages", {}).values():
            for row in p.get("buttons", []):
                for b in row:
                    fl = b.get("file")
                    if fl and "chat" in fl and fl["chat"].lstrip("@").lower() == uname and int(fl["msg"]) == int(mid):
                        b["file"] = dict(newf)
                        hits += 1
                        where.append("رد: " + b["text"])
    return hits, where


def pending_links(data):
    lib = get_lib(data)
    return sorted({f"https://t.me/{f['chat'].lstrip('@')}/{f['msg']}"
                   for n in lib["nodes"].values() for f in n["files"] if "chat" in f})
