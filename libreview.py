# مراجعة الكتب: كل كتاب بيوصل للأدمن في البوت كـ "كارت"، يختار له المجموعات والمادة ويعتمده
import html
import re

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB

import bot as core
import library

SRC_YEAR = {"folawcu_12026": "الفرقة الأولي", "cairo_facult_of_law_2027": "الفرقة الثانية",
            "flcu2_3": "الفرقة الثالثة", "lawcairoaa3_4": "الفرقة الرابعة"}
SRC_RE = re.compile(r"#src\s+(https?://t\.me/([A-Za-z0-9_]+)/(\d+))(?:\s+#y\s*(\d))?")
YEARS = ["الفرقة الأولي", "الفرقة الثانية", "الفرقة الثالثة", "الفرقة الرابعة"]
GROUPS = ["أ", "ب", "ج"]


def q(data):
    return data.setdefault("lib_review", {"items": {}, "next": 1, "last_src": None})


def year_node(lib, year):
    root = lib["nodes"]["root"]
    for c in root["children"]:
        if lib["nodes"][c]["title"].replace("ى", "ي") == year.replace("ى", "ي"):
            return c
    return library.new_node(lib, "root", year)


def group_node(lib, ynid, g):
    for c in lib["nodes"][ynid]["children"]:
        if lib["nodes"][c]["title"].strip().endswith(g) and "مجموعة" in lib["nodes"][c]["title"]:
            return c
    return library.new_node(lib, ynid, f"مجموعة {g}")


def subjects(lib, year):
    """أسماء المواد الموجودة في الفرقة (من كل المجموعات)."""
    ynid = year_node(lib, year)
    seen = []
    for g in lib["nodes"][ynid]["children"]:
        for s in lib["nodes"][g]["children"]:
            t = lib["nodes"][s]["title"]
            if t not in seen:
                seen.append(t)
    return seen


def _n(t):
    t = re.sub(r"[أإآ]", "ا", t).replace("ة", "ه").replace("ى", "ي")
    return " ".join(w[2:] if w.startswith("ال") and len(w) > 3 else w for w in t.split())


def same(a, b):
    a, b = _n(a), _n(b)
    return a == b or a in b or b in a


def gl(year):
    return GROUPS[:2] if year == YEARS[3] else GROUPS


# ---------- استقبال ----------
def on_src_text(data, text):
    m = SRC_RE.search(text or "")
    if not m:
        return False
    year = SRC_YEAR.get(m.group(2).lower())
    if m.group(4):
        year = YEARS[int(m.group(4)) - 1]
    q(data)["last_src"] = {"url": m.group(1), "year": year}
    return True


def on_file(data, msg):
    """ملف وصل للأدمن بعد #src → يتحول لكارت مراجعة. يرجّع id الكارت أو None."""
    R = q(data)
    src = R.get("last_src")
    if not src or not msg.document:
        return None
    R["last_src"] = None
    rid = str(R["next"])
    R["next"] += 1
    R["items"][rid] = {"file_id": msg.document.file_id, "name": msg.document.file_name or "كتاب.pdf",
                       "size": msg.document.file_size or 0, "src": src["url"], "year": src["year"] or YEARS[0],
                       "groups": [], "subject": None, "state": "new", "shown": False}
    return rid


def open_card(data):
    return any(i.get("state") == "new" and i.get("shown", True) for i in q(data)["items"].values())


def next_waiting(data):
    for k, i in sorted(q(data)["items"].items(), key=lambda x: int(x[0])):
        if i.get("state") == "new" and not i.get("shown", True):
            return k
    return None


async def show_next(context, chat_id, data):
    rid = next_waiting(data)
    if not rid:
        left = sum(1 for i in q(data)["items"].values() if i.get("state") == "new")
        if not left:
            await context.bot.send_message(chat_id, "🎉 خلصت كل الكتب اللي في المراجعة")
        return
    it = q(data)["items"][rid]
    it["shown"] = True
    core.save(data)
    t, kb = card(data, rid)
    await context.bot.send_document(chat_id, it["file_id"], caption=t[:1024], parse_mode="HTML", reply_markup=kb)


# ---------- الكارت ----------
def card(data, rid):
    it = q(data)["items"][rid]
    lib = library.get_lib(data)
    st = {"new": "", "done": "\n\n✅ <b>اتعتمد واتضاف للمكتبة</b>", "skip": "\n\n⏭️ <b>اتخطى</b>"}[it["state"]]
    txt = (f"📚 <b>كتاب للمراجعة #{rid}</b>\n\n📄 {html.escape(it['name'])}\n"
           f"📦 {it['size'] / 1048576:.1f} MB\n🎓 {it['year']}\n🔗 <a href=\"{it['src']}\">الرسالة الأصلية</a>\n\n"
           f"👥 المجموعات: <b>{'، '.join(it['groups']) or '—'}</b>\n📖 المادة: <b>{html.escape(it['subject'] or '—')}</b>" + st)
    if it["state"] != "new":
        return txt, KB([[B("↩️ تعديل", callback_data=f"lrv:re:{rid}")]])
    rows = [[B(("✅ " if g in it["groups"] else "") + f"مجموعة {g}", callback_data=f"lrv:g:{rid}:{g}") for g in reversed(gl(it["year"]))],
            [B("👥 كل المجموعات", callback_data=f"lrv:ga:{rid}")],
            [B("📖 اختار المادة", callback_data=f"lrv:sl:{rid}"), B("🎓 غيّر الفرقة", callback_data=f"lrv:yl:{rid}")]]
    if it["groups"] and it["subject"]:
        rows.append([B("✅ اعتماد وإضافة للمكتبة", callback_data=f"lrv:ok:{rid}")])
    rows.append([B("⏭️ تخطي", callback_data=f"lrv:sk:{rid}"), B("🗑️ حذف الكتاب", callback_data=f"lrv:del:{rid}")])
    return txt, KB(rows)


async def callback(update, context):
    qq = update.callback_query
    data = core.load()
    if not core.is_admin(qq.from_user.id, data):
        await qq.answer()
        return
    parts = qq.data.split(":")
    act, rid = parts[1], parts[2]
    R = q(data)
    it = R["items"].get(rid)
    if not it:
        await qq.answer("الكارت ده مش موجود", show_alert=True)
        return
    lib = library.get_lib(data)
    if act == "g":
        g = parts[3]
        it["groups"].remove(g) if g in it["groups"] else it["groups"].append(g)
    elif act == "ga":
        it["groups"] = gl(it["year"])[:]
    elif act == "sl":
        subs = subjects(lib, it["year"])
        rows, line = [], []
        for i, s in enumerate(subs):
            line.append(B(s[:28], callback_data=f"lrv:s:{rid}:{i}"))
            if len(line) == 2:
                rows.append(line)
                line = []
        if line:
            rows.append(line)
        rows.append([B("➕ مادة جديدة", callback_data=f"lrv:sn:{rid}")])
        rows.append([B("🔙 رجوع", callback_data=f"lrv:v:{rid}")])
        await qq.answer()
        await qq.edit_message_reply_markup(KB(rows))
        return
    elif act == "s":
        it["subject"] = subjects(lib, it["year"])[int(parts[3])]
    elif act == "sn":
        context.user_data["waiting"] = f"lrv_subj:{rid}"
        await qq.answer()
        await qq.edit_message_reply_markup(KB([[B("❌ إلغاء", callback_data=f"lrv:v:{rid}")]]))
        await qq.message.reply_text("✍️ اكتب اسم المادة الجديدة:")
        return
    elif act == "yl":
        await qq.answer()
        await qq.edit_message_reply_markup(KB(
            [[B(y, callback_data=f"lrv:y:{rid}:{i}")] for i, y in enumerate(YEARS)] + [[B("🔙 رجوع", callback_data=f"lrv:v:{rid}")]]))
        return
    elif act == "y":
        it["year"] = YEARS[int(parts[3])]
        it["subject"] = None
    elif act == "ok":
        ynid = year_node(lib, it["year"])
        for g in it["groups"]:
            gn = group_node(lib, ynid, g)
            sn = next((c for c in lib["nodes"][gn]["children"] if same(lib["nodes"][c]["title"], it["subject"])), None)
            if not sn:
                sn = library.new_node(lib, gn, it["subject"])
            files = lib["nodes"][sn].setdefault("files", [])
            if not any(f.get("file_id") == it["file_id"] for f in files):
                files.append({"type": "document", "file_id": it["file_id"], "name": lib["nodes"][sn]["title"], "orig": it["name"]})
        it["state"] = "done"
        core.save(data)
        await qq.answer("✅ اتضاف")
        try:
            import renamer  # يغيّر اسم ملف الـPDF لاسم المادة
            await renamer.run(60)
        except Exception as e:
            core.logger.warning(f"rename failed: {e}")
    elif act == "del":
        R["items"].pop(rid, None)
        core.save(data)
        await qq.answer("🗑️ اتحذف")
        try:
            await qq.message.delete()
        except Exception:
            pass
        await show_next(context, qq.message.chat_id, data)
        return
    elif act == "sk":
        it["state"] = "skip"
    elif act == "re":
        if it["state"] == "done":  # شيله من المكتبة عشان يتعدل
            for n in lib["nodes"].values():
                n["files"] = [f for f in n.get("files", []) if f.get("file_id") != it["file_id"]]
        it["state"] = "new"
    core.save(data)
    await _render(qq, data, rid)
    if act in ("ok", "sk"):
        await show_next(context, qq.message.chat_id, data)


async def _render(qq, data, rid):
    t, kb = card(data, rid)
    await qq.answer()
    try:
        if qq.message.document:
            await qq.edit_message_caption(t[:1024], reply_markup=kb, parse_mode="HTML")
        else:
            await qq.edit_message_text(t, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)
    except Exception:
        pass


async def handle_input(update, context, data, waiting):
    rid = waiting.split(":", 1)[1]
    it = q(data)["items"].get(rid)
    context.user_data.pop("waiting", None)
    if it and update.message.text:
        it["subject"] = update.message.text.strip()[:60]
        core.save(data)
        t, kb = card(data, rid)
        await update.message.reply_text(t, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)


import re as _re
def clean_name(n, fallback):
    """اسم المادة بس: يشيل الدكاترة والكلام الدعائي والسنين والمجموعات."""
    t = _re.sub(r"\.(pdf|docx?|pptx?)$", "", n or "", flags=_re.I).replace("_", " ")
    t = _re.sub(r"\(\d+\)", " ", t)
    t = _re.split(r"\s(?:أ\.?\s?د|د\.?|دكتور|دكتوره|للدكتور|الدكتور|ا\.د)\s|\sد\.", " " + t + " ")[0]
    t = _re.sub(r"حامي\s*الديار|كتاب|مقرر|كامل|مجموع[هة]\s*[أابجـ،,\s]*|الفرق[هة]\s*\S+|\b(19|20)\d\d\b|[٠-٩]+|\d+", " ", t)
    t = _re.sub(r"\s[أابج](\s|$)", " ", " " + t + " ")
    t = _re.sub(r"[ـ،,\-]+", " ", t)
    t = _re.sub(r"\s+", " ", t).strip()
    return t if len(t) >= 4 else fallback
