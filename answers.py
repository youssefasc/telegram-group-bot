# -*- coding: utf-8 -*-
"""💡 الردود الذكية: كلمات مفتاحية (في الجروبات أو الخاص) ← صفحة فيها نص وأزرار.
الأزرار ممكن تكون: رابط، صفحة تانية، ملف من قناة، أو حذف الرسالة. كله بيتعدل من لوحة الأدمن."""
import re

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB
from telegram.ext import ApplicationHandlerStop

import bot as core

LINK_RE = re.compile(r"(?:https?://)?t\.me/([A-Za-z0-9_]+)/(\d+)")
WHERE = {"all": "🌍 الكل", "groups": "👥 الجروبات بس", "private": "👤 الخاص بس"}
DEL = {"text": "حذف هذه الرسالة ❌", "delete": True}
MORE = {"text": "للمزيد من الأخبار أضغط هنا ⚠️ 💡", "url": "https://t.me/FOLawCU"}


def _seed():
    P = {}
    CH = "https://t.me/FOLawCU"
    def _c(t, h=False):
        return {"text": t, "url": CH, **({"style": "primary"} if h else {})}
    days = [("الأحد", "شباب"), ("الاثنين", "بنات"), ("الثلاثاء", "شباب"), ("الأربعاء", "بنات"), ("الخميس", "شباب")]
    P["p_sh2on"] = {"text": "🕑 مواعيد عمل الشئون",
                    "buttons": [[_c("⏳ إلى الساعة", 1), _c("⏰ من الساعة", 1), _c("📅 اليوم", 1)]] +
                               [[_c("2 ظهراً"), _c("9 صباحاً"), _c(f"{d} ({g})")] for d, g in days] +
                               [[{"text": "للمزيد أضغط هنا ⚠️ 💡", "url": CH}], [DEL]]}
    P["p_links_q"] = {"text": "هل حقاً تريد المواقع الخاصة بالجامعة والكلية ؟",
                      "buttons": [[{"text": "لا أريد ❌", "delete": True}, {"text": "أريد ✅", "page": "p_links"}]]}
    L = "https://law.cu.edu.eg/"
    IMG = "https://www.law.cu.edu.eg/storage/photos/Artical/2-2-2026/ar/CamScanner%2002-02-2026%2012.29_"
    P["p_links"] = {"text": "🔗 المواقع والخدمات الرسمية\nكل زرار بيفتح الخدمة على طول 👇", "buttons": [
        [{"text": "📊 النتيجة", "url": L + "v1/result"}, {"text": "🔢 رقم الجلوس", "url": L + "v1/seating"}],
        [{"text": "🎓 بوابة الطالب (ابن الهيثم)", "url": "http://myu.cu.edu.eg/"}],
        [{"text": "💳 دفع المصروفات (كود الطالب)", "url": "https://www.mycuid.cu.edu.eg/default.aspx"}],
        [{"text": "📖 دفع الكتاب الإلكتروني", "url": "https://eservices.cu.edu.eg/Services/Ebook/10"}, {"text": "📚 تصفح الكتب", "url": L + "ebooks"}],
        [{"text": "📞 التواصل مع الكلية", "page": "p_contact"}, {"text": "🏛️ موقع الكلية", "url": L}],
        [MORE], [DEL]]}
    yrs = [("الأولى", [1, 2, 3]), ("الثانية", [4, 5, 6]), ("الثالثة", [7, 8, 9]), ("الرابعة", [10, 11])]
    P["p_table"] = {"text": "🗓️ جدول المحاضرات\nاختار فرقتك 👇", "buttons":
        [[{"text": f"الفرقة {yrs[1][0]}", "page": "p_table2"}, {"text": f"الفرقة {yrs[0][0]}", "page": "p_table1"}],
         [{"text": f"الفرقة {yrs[3][0]}", "page": "p_table4"}, {"text": f"الفرقة {yrs[2][0]}", "page": "p_table3"}],
         [{"text": "🇬🇧 قسم اللغة الإنجليزية", "page": "p_table_en"}], [DEL]]}
    grp = ["أ", "ب", "ج"]
    for i, (y, ns) in enumerate(yrs, 1):
        if i == 4:
            btns = [[{"text": "مجموعة ب", "photo": [f"{IMG}{ns[1]}.jpg"]}, {"text": "مجموعة أ", "photo": [f"{IMG}{ns[0]}.jpg"]}]]
            txt = f"🗓️ جدول الفرقة {y}\nاختار مجموعتك 👇"
        elif len(ns) == 3:
            btns = [[{"text": f"مجموعة {grp[j]}", "photo": [f"{IMG}{ns[j]}.jpg"]} for j in (2, 1, 0)]]
            txt = f"🗓️ جدول الفرقة {y}\nاختار مجموعتك 👇"
        else:
            btns = [[{"text": "📥 ابعتلي الجدول", "photo": [f"{IMG}{n}.jpg" for n in ns]}]]
            txt = f"🗓️ جدول الفرقة {y}"
        P[f"p_table{i}"] = {"text": txt, "buttons": btns + [[DEL]]}
    EN = "https://www.law.cu.edu.eg/storage/photos/Artical/2-2-2026/En/CamScanner-00"
    P["p_table_en"] = {"text": "🇬🇧 جدول قسم اللغة الإنجليزية", "buttons": [
        [{"text": "📥 ابعتلي الجدول", "photo": [f"{EN}{n}.jpg" for n in (1, 2, 3, 4)]}], [DEL]]}
    P["p_appeal"] = {"text": "📝 طلبات التظلم من النتيجة\n\n1️⃣ ادفع رسوم التظلم الأول\n2️⃣ بعدين املا استمارة فرقتك 👇", "buttons": [
        [{"text": "📄 تفاصيل التظلم على موقع الكلية", "url": L + "Platform-النتائج"}],
        [{"text": "الفرقة الثانية", "url": "https://forms.gle/wjWfPZmvjrJZDX2E9"}, {"text": "الفرقة الأولى", "url": "https://forms.gle/6zfxh9eftDRWSMn67"}],
        [{"text": "الفرقة الرابعة", "url": "https://forms.gle/EYR6V4hNYEMmCQiY8"}, {"text": "الفرقة الثالثة", "url": "https://forms.gle/GaNWBkg76zzRZ58n7"}],
        [{"text": "قسم اللغة الإنجليزية", "url": "https://forms.gle/FvEvCyzwUFDfHb4N8"}],
        [{"text": "النتائج المحجوبة (إنجليزي)", "url": "https://forms.gle/gPi5CuQzSyahgu2N9"}, {"text": "النتائج المحجوبة (عربي)", "url": "https://forms.gle/U2nruoG3QbwKape26"}],
        [DEL]]}
    P["p_contact"] = {"text": "📞 التواصل مع كلية الحقوق\n\n☎️ 0235688638\n☎️ 0235674717\n☎️ 0235688749\n📠 فاكس: 0235727187\n📧 f.law@law.cu.edu.eg\n📍 كلية الحقوق - جامعة القاهرة - الأورمان - الجيزة", "buttons": [
        [DEL]]}
    P["p_mil"] = {"text": "اضغط على الازرار فى الاسفل بالترتيب لمعرفة جميع التفاصيل", "buttons": [
        [{"text": "قالب العسكرية", "file": {"chat": "@Youssefasc", "msg": 150}}, {"text": "روابط التسجيل والدخول", "page": "p_mil_links"}],
        [{"text": "دليل الطالب للتقدم للعسكرية", "file": {"chat": "@fer2aadd", "msg": 601}}],
        [{"text": "الطريقة التى يجب ان يكون عليها بحثك", "file": {"chat": "@fer2aadd", "msg": 602}}],
        [MORE], [DEL]]}
    P["p_mil_links"] = {"text": "🎖️ روابط الدورة العسكرية\nاختار من الأزرار تحت 👇", "buttons": [
        [{"text": "📝 تسجيل طالب جديد (لأول مرة)", "url": "https://miltraining.cu.edu.eg/Account/Register"}],
        [{"text": "🔑 تسجيل الدخول", "url": "https://miltraining.cu.edu.eg/Account/Login"}],
        [{"text": "🔙 رجوع", "page": "p_mil"}], [DEL]]}
    fees = {k: ("2240", "2530", "1700") for k in "1234"}
    names = {"1": "الاولي", "2": "الثانية", "3": "الثالثة", "4": "الرابعة"}
    P["p_fees_q"] = {"text": "هل حقاً تريد معرفة المصروفات وتفاصيلها الخاصة بك ؟",
                     "buttons": [[{"text": "لا أريد ❌", "delete": True}, {"text": "أريد ✅", "page": "p_fees"}]]}
    P["p_fees"] = {"text": "💰 المصروفات المقررة (بالجنيه)\n\n📌 ملحوظة: المبلغ بالظبط بيظهر لك عند الدفع",
                   "buttons": [[_c("الكتب", 1), _c("انتساب", 1), _c("انتظام", 1), _c("الفرقة", 1)]] +
                              [[_c(fees[k][2]), _c(fees[k][1]), _c(fees[k][0]), _c(names[k])] for k in "1234"] +
                              [[{"text": "💳 خطوات وتفاصيل الدفع", "url": "https://t.me/FOLawCU/37"}],
                               [{"text": "للمزيد أضغط هنا ⚠️ 💡", "url": CH}], [DEL]]}
    for k, (a, b, c) in fees.items():
        P[f"p_fees{k}"] = {"text": f"📌 الرسوم المقررة للفرقة {names[k]} :-\n\n• انتظام: {a} جنيه\n• انتساب: {b} جنيه\n• 💿 الكتب (CD): {c} جنيه",
                           "buttons": [[{"text": "خطوات وتفاصيل الدفع", "url": "https://t.me/FOLawCU/37"}, {"text": "القائمة الرئيسية 🏠", "page": "p_fees"}], [DEL]]}
    P["p_ch_q"] = {"text": "هل حقاً تريد رابط القناة الخاص بفرقتك ؟",
                   "buttons": [[{"text": "لا أريد ❌", "delete": True}, {"text": "أريد ✅", "page": "p_ch"}]]}
    P["p_ch"] = {"text": "اختر فرقتك من القائمة التالية", "buttons": [
        [{"text": "الفرقة الاولي", "page": "p_ch1"}], [{"text": "الفرقة الثانية", "page": "p_ch2"}], [{"text": "الفرقة الثالثة", "page": "p_ch3"}], [DEL]]}
    P["p_ch1"] = {"text": "اليك دليلك للقنوات والمجموعات الرسمية للفرقة الاولي\nاختر من القائمة التالية ⬇️", "buttons": [
        [{"text": "مجموعة ج", "url": "https://t.me/fer2aC1"}, {"text": "مجموعة ب", "url": "https://t.me/fer2aB1"}, {"text": "مجموعة أ", "url": "https://t.me/fer2aA1"}],
        [{"text": "كويز الفرقة الاولي", "url": "https://t.me/quizfer2aA1"}, {"text": "سكاشن الفرقة الاولي", "url": "https://t.me/FOLCU1A"}],
        [{"text": "جروب شات الفرقة الاولي", "url": "https://t.me/fer2a1GA"}], [{"text": "كلية الحقوق جامعة القاهرة", "url": "https://t.me/FOLawCU"}],
        [{"text": "🔙 رجوع", "page": "p_ch"}], [DEL]]}
    P["p_ch2"] = {"text": "اليك دليلك للقنوات والمجموعات الرسمية للفرقة الثانية\nاختر من القائمة التالية ⬇️", "buttons": [
        [{"text": "مجموعة ج", "url": "https://t.me/fer2a1g"}, {"text": "مجموعة ب", "url": "https://t.me/fer2a1b"}, {"text": "مجموعة أ", "url": "https://t.me/fer2a1a"}],
        [{"text": "كويز الفرقة الثانية", "url": "https://t.me/quizfer2aa"}, {"text": "سكاشن الفرقة الثانية", "url": "https://t.me/FOLCUA1"}],
        [{"text": "جروب شات الفرقة الثانية", "url": "https://t.me/F0LCU_1"}], [{"text": "كلية الحقوق جامعة القاهرة", "url": "https://t.me/FOLawCU"}],
        [{"text": "🔙 رجوع", "page": "p_ch"}], [DEL]]}
    P["p_ch3"] = {"text": "اليك دليلك للقنوات والمجموعات الرسمية للفرقة الثالثة\nاختر من القائمة التالية ⬇️", "buttons": [
        [{"text": "حقوق القاهرة الفرقة الثالثة (أ-ب-ج)", "url": "https://t.me/FOLCU1"}],
        [{"text": "كويز الفرقة الثالثة", "url": "https://t.me/quizfer2a1"}, {"text": "سكاشن الفرقة الثالثة", "url": "https://t.me/fer2a1s1"}],
        [{"text": "جروب شات الفرقة الثالثة", "url": "https://t.me/FOLCU2"}], [{"text": "كلية الحقوق جامعة القاهرة", "url": "https://t.me/FOLawCU"}],
        [{"text": "🔙 رجوع", "page": "p_ch"}], [DEL]]}
    P["p_books"] = {"text": "📚 هل حقاً تريد الحصول علي الكتب بصيغة PDF ؟\nافتح البوت في الخاص واضغط على 📚 مكتبة الكتب",
                    "buttons": [[{"text": "📚 مكتبة الكتب", "url": "{bot}?start=books"}], [DEL]]}
    P["p_words"] = {"text": "📝 اختار اللي محتاجه من الأزرار تحت 👇", "buttons": [
        [{"text": "🕑 مواعيد الشئون", "page": "p_sh2on"}, {"text": "🎖️ العسكرية", "page": "p_mil"}],
        [{"text": "🔗 المواقع والأكواد", "page": "p_links"}, {"text": "📢 قنوات فرقتك", "page": "p_ch"}],
        [{"text": "💰 المصروفات وطريقة الدفع", "page": "p_fees"}],
        [{"text": "🗓️ جدول المحاضرات", "page": "p_table"}],
        [{"text": "📚 الكتب PDF", "url": "{bot}?start=books"}], [DEL]]}
    T = [
        {"id": "t1", "keywords": ["شئون", "الشئون"], "page": "p_sh2on", "where": "all", "on": True},
        {"id": "t2", "keywords": ["لينك", "اكواد", "كود", "موقع"], "page": "p_links_q", "where": "all", "on": True},
        {"id": "t3", "keywords": ["عسكريه", "عسكرية"], "page": "p_mil", "where": "all", "on": True},
        {"id": "t4", "keywords": ["مصاريف", "مصروفات"], "page": "p_fees_q", "where": "all", "on": True},
        {"id": "t5", "keywords": ["محاضرات", "محاضره", "محاضرة", "ملازم", "ملزمه", "ملزمة", "قنوات", "قناة", "قناه", "سكشن", "سكاشن"], "page": "p_ch_q", "where": "all", "on": True},
        {"id": "t6", "keywords": ["كتب", "كتاب"], "page": "p_books", "where": "groups", "on": True},
        {"id": "t7", "keywords": ["الكلمات", "كلمات"], "page": "p_words", "where": "all", "on": True},
        {"id": "t8", "keywords": ["جدول", "جداول"], "page": "p_table", "where": "all", "on": True},
    ]
    return {"enabled": True, "pages": P, "triggers": T, "next": 100}


def get(data):
    if "answers" not in data:
        a = _seed()
        # نقل الردود القديمة البسيطة
        for k, v in (data.get("auto_replies") or {}).items():
            pid = f"p{a['next']}"
            tid = f"t{a['next']}"
            a["next"] += 1
            a["pages"][pid] = {"text": v, "buttons": []}
            a["triggers"].append({"id": tid, "keywords": [k], "page": pid, "where": "private", "on": True})
        data["answers"] = a
    if data["answers"].get("v", 1) < 9:
        seed = _seed()["pages"]
        for k in (("p_fees", "p_fees1", "p_fees2", "p_fees3", "p_fees4") if data["answers"].get("v", 1) == 8 else ("p_sh2on", "p_fees", "p_mil_links", "p_links", "p_table", "p_appeal", "p_contact", "p_words", "p_table1", "p_table2", "p_table3", "p_table4", "p_table_en")):
            data["answers"]["pages"][k] = seed[k]
        if not any(t["id"] == "t8" for t in data["answers"]["triggers"]):
            data["answers"]["triggers"].append({"id": "t8", "keywords": ["جدول", "جداول"], "page": "p_table", "where": "all", "on": True})
        data["answers"]["v"] = 9
    if not any(t["id"] == "t9" for t in data["answers"]["triggers"]):
        data["answers"]["triggers"].append({"id": "t9", "keywords": ["دليل الطالب", "الخدمات", "خدمات"], "page": "p_words", "where": "all", "on": True})
    for p in data["answers"]["pages"].values():
        for row in p.get("buttons", []):
            for b in row:
                if b.get("url", "").startswith("https://t.me/FOLCU_BOT"):
                    b["url"] = "{bot}?start=books"
    return data["answers"]


def new_id(a, prefix):
    i = f"{prefix}{a['next']}"
    a["next"] += 1
    return i


# ==================== RENDER ====================
BOT_USER = ""


def _url(u):
    return u.replace("{bot}", f"https://t.me/{BOT_USER}") if "{bot}" in u else u


def page_kb(page, pid, chain=None):
    chain = [c for c in (chain or []) if c]
    rows = []
    has_back = False
    for r, row in enumerate(page.get("buttons", [])):
        line = []
        for c, b in enumerate(row):
            if b.get("url") == "{bot}?start=books" and not _lib_on():
                continue
            if b.get("url") == "{bot}?start=books" and chain and chain[0] == "__home":
                line.append(B(b["text"], callback_data="lib:root"))
            elif b.get("url"):
                line.append(B(b["text"], url=_url(b["url"]), api_kwargs={"style": b["style"]} if b.get("style") else None))
            elif b.get("page"):
                t = b["page"]
                if t in chain:  # زرار بيرجع لصفحة سابقة
                    i = chain.index(t)
                    line.append(B(b["text"], callback_data=_cb(t, chain[:i])))
                    if i == len(chain) - 1:
                        has_back = True
                else:
                    line.append(B(b["text"], callback_data=_cb(t, chain + [pid])))
            elif b.get("file") or b.get("photo"):
                line.append(B(b["text"], callback_data=f"ansf:{pid}:{r}:{c}"))
            elif b.get("delete"):
                line.append(B(b["text"], callback_data="ansdel"))
        if line:
            rows.append(line)
    if chain and not has_back and pid != "p_words":
        back = [B("🔙 رجوع", callback_data=_cb(chain[-1], chain[:-1]))]
        # الرجوع قبل زرار الحذف لو موجود في الآخر
        if rows and len(rows[-1]) == 1 and rows[-1][0].callback_data == "ansdel":
            rows.insert(len(rows) - 1, back)
        else:
            rows.append(back)
    return KB(rows) if rows else None


def _lib_on():
    try:
        import library
        lib = library.get_lib(core.load())
        return lib.get("enabled", True) and bool(lib["nodes"]["root"]["children"])
    except Exception:
        return True


def _cb(pid, chain):
    if pid == "__home":
        return "home"
    s = f"ans:{pid}:" + ",".join(chain)
    while len(s.encode()) > 64 and chain:
        chain = chain[1:]
        s = f"ans:{pid}:" + ",".join(chain)
    return s


def match(a, text, chat_type):
    t = text.lower()
    best, best_n = None, 0
    for tr in a["triggers"]:
        if not tr.get("on", True):
            continue
        w = tr.get("where", "all")
        if w == "groups" and chat_type == "private":
            continue
        if w == "private" and chat_type != "private":
            continue
        n = max((len(k) for k in tr["keywords"] if k and k.lower() in t), default=0)
        if n > best_n:  # لو أكتر من كلمة موجودة، الأدق (الأطول) تكسب: «جدول الامتحانات» → الامتحانات
            best, best_n = tr, n
    return best


# ==================== MESSAGE HOOK ====================
async def on_message(update, context):
    global BOT_USER
    BOT_USER = context.bot.username or BOT_USER
    msg = update.effective_message
    if not msg or not msg.text or msg.text.startswith("/"):
        return
    chat = update.effective_chat
    private = chat.type == "private"
    if private and context.user_data.get("waiting"):
        return
    data = core.load()
    a = get(data)
    if not a.get("enabled", True):
        return
    if private and core.is_banned(update.effective_user.id, data):
        return
    tr = match(a, msg.text, chat.type)
    if not tr:
        return
    page = a["pages"].get(tr["page"])
    if tr["page"] == "p_books" and not _lib_on():  # المكتبة مقفولة → متردش بيها
        return
    if not page:
        return
    try:
        import spam
        kb = page_kb(page, tr["page"])
        sent = await msg.reply_text(page["text"] + spam.foot(data, chat), reply_markup=kb, disable_web_page_preview=True)
        spam.schedule(data, chat, [sent.message_id], "svc", page["text"], kb)
        await spam.replace(context.bot, data, chat, f"m:menu:{update.effective_user.id}", sent, update.effective_user.id)
    except Exception as e:
        core.logger.warning(f"answer reply failed: {e}")
    if private:
        raise ApplicationHandlerStop


# ==================== صور (جداول) ====================
PHOTO_CACHE_KEY = "photo_cache"


async def _send_photos(context, chat_id, b, caption, retry_cb=None, foot=""):
    """كل صورة بتتبعت لوحدها. لو اتبعتت قبل كده بتطلع فورًا من الكاش (file_id).
    لو لأ: تليجرام بيسحبها من موقع الكلية (بنعيد المحاولة لأن الموقع بيقع ويقوم)."""
    import asyncio
    data = core.load()
    cache = data.setdefault(PHOTO_CACHE_KEY, {})
    urls = [x for x in b["photo"] if x]
    changed = False
    ids, good = [], True
    for i, u in enumerate(urls):
        cap = caption if len(urls) == 1 else f"{caption} ({i + 1}/{len(urls)})"
        if i == len(urls) - 1:
            cap += foot
        if not u.startswith("http"):
            ids.append((await context.bot.send_photo(chat_id, u, caption=cap)).message_id)
            continue
        if u in cache:
            try:
                ids.append((await context.bot.send_photo(chat_id, cache[u], caption=cap)).message_id)
                continue
            except Exception:
                cache.pop(u, None)
        sent = None
        alt = u.replace("://www.", "://")
        for attempt, src in enumerate([alt, u, alt]):
            try:
                sent = await context.bot.send_photo(chat_id, src, caption=cap)
                break
            except Exception as e:
                core.logger.warning(f"photo try {attempt + 1} failed: {e}")
                await asyncio.sleep(0.7)
        if sent:
            ids.append(sent.message_id)
            cache[u] = sent.photo[-1].file_id
            changed = True
        else:
            good = False
            m = await context.bot.send_message(chat_id, f"⏳ موقع الكلية مهنّج دلوقتي، جرب تاني بعد شوية 🙏",
                                               reply_markup=KB([[B("🔄 جرب تاني", callback_data=retry_cb)]]) if retry_cb else None)
            ids.append(m.message_id)
    if changed:
        fresh = core.load()
        fresh.setdefault(PHOTO_CACHE_KEY, {}).update(cache)
        core.save(fresh)
    return ids, good


# ==================== زرار دليل الطالب في /start ====================
def guide_button(data):
    a = get(data)
    if not a.get("guide_on", True) or "p_words" not in a["pages"]:
        return None
    return B(a.get("guide_text", "🎓 دليل الطالب"), callback_data="ans:p_words:__home")


# ==================== CALLBACKS ====================
async def callback(update, context):
    global BOT_USER
    BOT_USER = context.bot.username or BOT_USER
    q = update.callback_query
    cb = q.data
    data = core.load()
    a = get(data)

    if cb == "ansdel":
        await q.answer()
        try:
            await q.message.delete()
        except Exception:
            pass
        return
    if cb.startswith("ansnew:"):
        pid = cb[7:]
        page = a["pages"].get(pid)
        await q.answer()
        if page:
            import spam
            kb = page_kb(page, pid)
            sent = await context.bot.send_message(q.message.chat_id, page["text"] + spam.foot(data, q.message.chat), reply_markup=kb, disable_web_page_preview=True)
            spam.schedule(data, q.message.chat, [sent.message_id], "svc", page["text"], kb)
            await spam.replace(context.bot, data, q.message.chat, f"m:menu:{q.from_user.id}", sent, q.from_user.id)
        return
    if cb.startswith("ans:"):
        parts = cb[4:].split(":", 1)
        pid = parts[0]
        chain = parts[1].split(",") if len(parts) > 1 and parts[1] else []
        page = a["pages"].get(pid)
        await q.answer()
        if page:
            import spam
            await spam.edit(q, data, page["text"], page_kb(page, pid, chain))
        return
    if cb.startswith("ansf:"):
        import spam
        _, pid, r, c = cb.split(":")
        cid, key = q.message.chat_id, "f:" + cb[5:]
        clean = spam.on(data, q.message.chat)
        if clean:
            if spam.recent(data, cid, key):
                await q.answer("⬆️ لسه مبعوت في الجروب من شوية، اطلع فوق هتلاقيه.", show_alert=True)
                return
            await q.answer("📤 جاري الإرسال...")
            await spam.claim(context.bot, data, cid, key, q.from_user.id)
        elif spam.repeated(q.from_user.id, key, 20):
            await q.answer("⬆️ لسه مبعوتلك فوق", show_alert=True)
            return
        ids, ok, body, foot = [], True, None, spam.foot(data, q.message.chat)
        try:
            b = a["pages"][pid]["buttons"][int(r)][int(c)]
            await q.answer("📤 جاري الإرسال...")
            if b.get("photo"):
                ids, ok = await _send_photos(context, cid, b, b["text"], cb, foot)
                n = len([x for x in b["photo"] if x])
                body = b["text"] if n == 1 else f"{b['text']} ({n}/{n})"
            else:
                f = b["file"]
                import appacc
                got = data.get("app_files", {}).get(appacc.file_key(f)) or {}
                if "file_id" not in f and got.get("fid"):  # نسخة محفوظة، حتى لو البوت مش عضو في القناة
                    f = {"file_id": got["fid"], "type": "document", "name": b["text"]}
                if "file_id" in f:
                    import library
                    m = await library.send_file(context.bot, cid, f, foot.strip() or None)
                    body = (m.caption or "").removesuffix(foot.strip()).strip()
                elif foot:
                    m = await context.bot.copy_message(cid, f["chat"], f["msg"], caption=b["text"] + foot)
                    body = b["text"]
                else:
                    m = await context.bot.copy_message(cid, f["chat"], f["msg"])
                ids = [m.message_id]
        except Exception as e:
            core.logger.warning(f"answer file failed: {e}")
            ok = False
            try:
                m = await context.bot.send_message(cid, "⚠️ الملف ده مش متاح دلوقتي، وجاري إصلاحه 🙏")
                ids.append(m.message_id)
            except Exception:
                pass
        if clean:
            spam.schedule(data, q.message.chat, ids, "svc", body if ok else None, cap=True)
            await spam.done(context.bot, cid, key, ids, ok)
        return

    # ===== الأدمن =====
    if not core.is_admin(q.from_user.id, data):
        await q.answer("❌ مش مسموح", show_alert=True)
        return
    await q.answer()
    context.user_data.pop("waiting", None)

    if cb == "aans":
        await show_list(q, a)
    elif cb == "aans_toggle":
        a["enabled"] = not a.get("enabled", True)
        core.save(data)
        await show_list(q, a)
    elif cb == "aans_gon":
        a["guide_on"] = not a.get("guide_on", True)
        core.save(data)
        await show_list(q, a)
    elif cb == "aans_gname":
        context.user_data["waiting"] = "ans_gname"
        await core.safe_edit(q, f"✏️ اسم الزرار الحالي: {a.get('guide_text', '🎓 دليل الطالب')}\n\nابعت الاسم الجديد:",
                             reply_markup=KB([[B("❌ إلغاء", callback_data="aans")]]), parse_mode=None)
    elif cb == "aans_new":
        context.user_data["waiting"] = "ans_new"
        await core.safe_edit(q, "➕ *رد جديد*\n\nابعت الكلمات اللي البوت يرد عليها، مفصولة بفاصلة.\nمثال: `نتيجة, النتيجه, نتايج`",
                             reply_markup=KB([[B("❌ إلغاء", callback_data="aans")]]), parse_mode="Markdown")
    elif cb.startswith("aanst:"):
        await show_trigger(q, a, cb[6:])
    elif cb.startswith("aans_kw:"):
        tid = cb[8:]
        context.user_data["waiting"] = f"ans_kw:{tid}"
        tr = _tr(a, tid)
        await core.safe_edit(q, f"🔑 الكلمات الحالية:\n{', '.join(tr['keywords'])}\n\nابعت الكلمات الجديدة مفصولة بفاصلة:",
                             reply_markup=KB([[B("❌ إلغاء", callback_data=f"aanst:{tid}")]]), parse_mode=None)
    elif cb.startswith("aans_where:"):
        tid = cb[11:]
        tr = _tr(a, tid)
        order = ["all", "groups", "private"]
        tr["where"] = order[(order.index(tr.get("where", "all")) + 1) % 3]
        core.save(data)
        await show_trigger(q, a, tid)
    elif cb.startswith("aans_on:"):
        tid = cb[8:]
        tr = _tr(a, tid)
        tr["on"] = not tr.get("on", True)
        core.save(data)
        await show_trigger(q, a, tid)
    elif cb.startswith("aans_del:"):
        tid = cb[9:]
        await core.safe_edit(q, "⚠️ متأكد إنك عايز تحذف الرد ده؟",
                             reply_markup=KB([[B("🗑️ أيوه", callback_data=f"aans_delok:{tid}"), B("❌ لأ", callback_data=f"aanst:{tid}")]]))
    elif cb.startswith("aans_delok:"):
        tid = cb[11:]
        a["triggers"] = [t for t in a["triggers"] if t["id"] != tid]
        core.save(data)
        await show_list(q, a)
    elif cb.startswith("aansp:"):
        await show_page(q, a, cb[6:])
    elif cb.startswith("aansp_text:"):
        pid = cb[11:]
        context.user_data["waiting"] = f"ans_text:{pid}"
        await core.safe_edit(q, f"✏️ النص الحالي:\n\n{a['pages'][pid]['text']}\n\nابعت النص الجديد:",
                             reply_markup=KB([[B("❌ إلغاء", callback_data=f"aansp:{pid}")]]), parse_mode=None)
    elif cb.startswith("aansp_addurl:"):
        pid = cb[13:]
        context.user_data["waiting"] = f"ans_addurl:{pid}"
        await core.safe_edit(q, "🔗 ابعت الأزرار بالشكل ده (كل سطر = صف أزرار):\n\nالنص = الرابط\nالنص = الرابط , النص = الرابط",
                             reply_markup=KB([[B("❌ إلغاء", callback_data=f"aansp:{pid}")]]), parse_mode=None)
    elif cb.startswith("aansp_addpage:"):
        pid = cb[14:]
        context.user_data["waiting"] = f"ans_addpage:{pid}"
        await core.safe_edit(q, "📄 ابعت اسم الزر اللي هيفتح صفحة جديدة جوه الرد ده:",
                             reply_markup=KB([[B("❌ إلغاء", callback_data=f"aansp:{pid}")]]), parse_mode=None)
    elif cb.startswith("aansp_addfile:"):
        pid = cb[14:]
        context.user_data["waiting"] = f"ans_addfile:{pid}"
        await core.safe_edit(q, "📎 ابعت اسم الزر ورابط الملف من قناة عامة بالشكل ده:\n\nقالب البحث = https://t.me/Youssefasc/150",
                             reply_markup=KB([[B("❌ إلغاء", callback_data=f"aansp:{pid}")]]), parse_mode=None)
    elif cb.startswith("aansp_adddel:"):
        pid = cb[13:]
        a["pages"][pid].setdefault("buttons", []).append([dict(DEL)])
        core.save(data)
        await show_page(q, a, pid)
    elif cb.startswith("aansp_btns:"):
        await show_buttons(q, a, cb[11:])
    elif cb.startswith("aansp_bdel:"):
        _, pid, r, c = cb.split(":")
        rows = a["pages"][pid]["buttons"]
        rows[int(r)].pop(int(c))
        a["pages"][pid]["buttons"] = [row for row in rows if row]
        core.save(data)
        await show_buttons(q, a, pid)
    elif cb.startswith("aansb:"):
        _, pid, r, c = cb.split(":")
        await show_btn(q, a, pid, int(r), int(c))
    elif cb.startswith("aansb_") or cb.startswith("aansp_addup:"):
        parts = cb.split(":")
        act = parts[0][6:]
        if cb.startswith("aansp_addup:"):
            pid = parts[1]
            context.user_data["waiting"] = f"ans_addup:{pid}"
            await core.safe_edit(q, "📎 ابعت الصورة أو الملف، واكتب في الكابشن اسم الزرار:",
                                 reply_markup=KB([[B("❌ إلغاء", callback_data=f"aansp:{pid}")]]), parse_mode=None)
            return
        pid, r, c = parts[1], int(parts[2]), int(parts[3])
        btns = a["pages"][pid]["buttons"]
        b = btns[r][c]
        k = f"{pid}:{r}:{c}"
        back = KB([[B("❌ إلغاء", callback_data=f"aansb:{k}")]])
        if act == "name":
            context.user_data["waiting"] = f"ans_bname:{k}"
            await core.safe_edit(q, f"✏️ الاسم الحالي: {b['text']}\n\nابعت الاسم الجديد:", reply_markup=back, parse_mode=None)
        elif act == "url":
            context.user_data["waiting"] = f"ans_burl:{k}"
            await core.safe_edit(q, f"🔗 الرابط الحالي: {b.get('url', 'مفيش')}\n\nابعت الرابط الجديد:", reply_markup=back, parse_mode=None)
        elif act in ("up", "upadd"):
            context.user_data["waiting"] = f"ans_b{act}:{k}"
            await core.safe_edit(q, "🖼️ ابعت الصورة أو الملف دلوقتي:", reply_markup=back, parse_mode=None)
        elif act == "style":
            b["style"] = STYLES[(STYLES.index(b.get("style")) + 1) % len(STYLES)]
            if not b["style"]:
                b.pop("style")
            core.save(data)
            await show_btn(q, a, pid, r, c)
        elif act == "mv":
            nr, nc = _move(btns, r, c, parts[4])
            a["pages"][pid]["buttons"] = [x for x in btns if x]
            core.save(data)
            await show_btn(q, a, pid, nr, nc)
        elif act == "del":
            btns[r].pop(c)
            a["pages"][pid]["buttons"] = [x for x in btns if x]
            core.save(data)
            await show_page(q, a, pid)
    elif cb.startswith("aansp_prev:"):
        pid = cb[11:]
        p = a["pages"][pid]
        await context.bot.send_message(q.message.chat_id, p["text"], reply_markup=page_kb(p, pid), disable_web_page_preview=True)


def _tr(a, tid):
    return next(t for t in a["triggers"] if t["id"] == tid)


async def show_list(q, a):
    rows = [[B(("✅ " if t.get("on", True) else "⏸️ ") + "، ".join(t["keywords"][:3])[:40], callback_data=f"aanst:{t['id']}")]
            for t in a["triggers"]]
    rows.insert(0, [B("📝 تعديل قايمة الكلمات (كل الصفحات)", callback_data="aansp:p_words")])
    rows.insert(1, [B(f"🎓 زرار /start: {a.get('guide_text', '🎓 دليل الطالب')}"[:40], callback_data="aans_gname"),
                    B("✅ ظاهر" if a.get("guide_on", True) else "❌ مخفي", callback_data="aans_gon")])
    for pid in dict.fromkeys(core.load().get("app_urls", {}).values()):
        if pid in a["pages"]:
            rows.append([B(f"📱 صفحة في التطبيق: {a['pages'][pid]['text'].splitlines()[0]}"[:60], callback_data=f"aansp:{pid}")])
    rows.append([B("➕ رد جديد", callback_data="aans_new")])
    rows.append([B(f"الردود الذكية: {'✅ شغالة' if a.get('enabled', True) else '❌ متوقفة'}", callback_data="aans_toggle")])
    rows.append([B("🔙 لوحة التحكم", callback_data="admin_home")])
    await core.safe_edit(q, "💡 *الردود الذكية*\n\nلما حد يكتب كلمة من الكلمات دي في الجروب أو الخاص، البوت يرد بالصفحة بتاعتها.\nاضغط على أي رد عشان تعدله:",
                         reply_markup=KB(rows), parse_mode="Markdown")


async def show_trigger(q, a, tid):
    t = _tr(a, tid)
    rows = [
        [B("🔑 تعديل الكلمات", callback_data=f"aans_kw:{tid}")],
        [B(f"📍 يشتغل في: {WHERE[t.get('where', 'all')]}", callback_data=f"aans_where:{tid}")],
        [B("📝 تعديل الرد (النص والأزرار)", callback_data=f"aansp:{t['page']}")],
        [B("⏸️ إيقاف" if t.get("on", True) else "▶️ تشغيل", callback_data=f"aans_on:{tid}"),
         B("🗑️ حذف", callback_data=f"aans_del:{tid}")],
        [B("🔙 رجوع", callback_data="aans")],
    ]
    await core.safe_edit(q, f"🔑 الكلمات: {', '.join(t['keywords'])}\n📍 {WHERE[t.get('where', 'all')]}\n{'✅ شغال' if t.get('on', True) else '⏸️ متوقف'}",
                         reply_markup=KB(rows), parse_mode=None)


def _page_parents(a, pid):
    for k, p in a["pages"].items():
        for row in p.get("buttons", []):
            for b in row:
                if b.get("page") == pid and k != pid:
                    return k
    return None


def _kind(b):
    return ("🔗" if b.get("url") else "📄" if b.get("page") else "🖼️" if b.get("photo") else
            "📎" if b.get("file") else "❌" if b.get("delete") else "•")


async def show_page(q, a, pid):
    p = a["pages"][pid]
    rows = [[B("✏️ تعديل نص الرسالة", callback_data=f"aansp_text:{pid}"), B("👁️ معاينة", callback_data=f"aansp_prev:{pid}")]]
    for r, row in enumerate(p.get("buttons", [])):
        rows.append([B(f"{_kind(b)} {b['text']}"[:30], callback_data=f"aansb:{pid}:{r}:{c}") for c, b in enumerate(row)])
    rows += [
        [B("➕ أزرار روابط", callback_data=f"aansp_addurl:{pid}"), B("➕ زر لصفحة جديدة", callback_data=f"aansp_addpage:{pid}")],
        [B("➕ زر ملف/صورة", callback_data=f"aansp_addup:{pid}"), B("➕ زر حذف الرسالة", callback_data=f"aansp_adddel:{pid}")],
    ]
    par = _page_parents(a, pid)
    owner = next((t["id"] for t in a["triggers"] if t["page"] == pid), None)
    if par:
        rows.append([B("🔙 الصفحة اللي قبلها", callback_data=f"aansp:{par}")])
    elif owner:
        rows.append([B("🔙 رجوع", callback_data=f"aanst:{owner}")])
    rows.append([B("🏠 كل الردود", callback_data="aans")])
    await core.safe_edit(q, f"📝 الرسالة:\n\n{p['text'][:700]}\n\n👇 اضغط على أي زرار عشان تعدّله (الاسم، الرابط، الملف، اللون، المكان):",
                         reply_markup=KB(rows), parse_mode=None)


STYLES = [None, "primary", "success", "danger"]
STYLE_NAME = {None: "تلقائي", "primary": "🔵 أزرق", "success": "🟢 أخضر", "danger": "🔴 أحمر"}


async def show_btn(q, a, pid, r, c):
    p = a["pages"][pid]
    b = p["buttons"][r][c]
    k = f"{pid}:{r}:{c}"
    desc = {"🔗": f"رابط: {b.get('url')}", "📄": "بيفتح صفحة", "🖼️": f"صور: {len(b.get('photo', []))}",
            "📎": "ملف", "❌": "بيحذف الرسالة"}.get(_kind(b), "")
    rows = [[B("✏️ تغيير الاسم", callback_data=f"aansb_name:{k}")]]
    if b.get("page"):
        rows.append([B("📄 تعديل الصفحة اللي بيفتحها", callback_data=f"aansp:{b['page']}")])
    if not b.get("delete") and not b.get("page"):
        rows.append([B("🔗 خليه رابط / غيّر الرابط", callback_data=f"aansb_url:{k}")])
        rows.append([B("🖼️ ارفع صورة/ملف بداله", callback_data=f"aansb_up:{k}")])
        if b.get("photo"):
            rows.append([B("➕ إضافة صورة كمان", callback_data=f"aansb_upadd:{k}")])
    rows.append([B(f"🎨 اللون: {STYLE_NAME.get(b.get('style'))}", callback_data=f"aansb_style:{k}")])
    rows.append([B("⬆️ لفوق", callback_data=f"aansb_mv:{k}:u"), B("⬇️ لتحت", callback_data=f"aansb_mv:{k}:d")])
    rows.append([B("➡️ يمين", callback_data=f"aansb_mv:{k}:l"), B("⬅️ شمال", callback_data=f"aansb_mv:{k}:r")])
    rows.append([B("↩️ في صف لوحده", callback_data=f"aansb_mv:{k}:s"), B("↪️ ضمه للصف اللي فوق", callback_data=f"aansb_mv:{k}:j")])
    rows.append([B("🗑️ حذف الزرار", callback_data=f"aansb_del:{k}")])
    rows.append([B("🔙 رجوع للرسالة", callback_data=f"aansp:{pid}")])
    await core.safe_edit(q, f"🔘 الزرار: {b['text']}\n{desc}", reply_markup=KB(rows), parse_mode=None)


def _move(btns, r, c, d):
    """يرجع (r, c) الجديد. تليجرام بيعرض الصف من الشمال لليمين."""
    row = btns[r]
    b = row[c]
    if d == "l" and c < len(row) - 1:  # يمين = آخر الصف
        row[c], row[c + 1] = row[c + 1], row[c]
        return r, c + 1
    if d == "r" and c > 0:
        row[c], row[c - 1] = row[c - 1], row[c]
        return r, c - 1
    if d in ("u", "d"):
        if len(row) == 1:
            t = r - 1 if d == "u" else r + 1
            if 0 <= t < len(btns):
                btns[r], btns[t] = btns[t], btns[r]
                return t, 0
            return r, c
        row.pop(c)  # بيطلع في صف لوحده فوق/تحت صفه
        if d == "u":
            btns.insert(r, [b])
            return r, 0
        btns.insert(r + 1, [b])
        return r + 1, 0
    if d == "s" and len(row) > 1:
        row.pop(c)
        btns.insert(r + 1, [b])
        return r + 1, 0
    if d == "j" and r > 0:
        row.pop(c)
        btns[r - 1].append(b)
        nr = r - 1
        if not row:
            btns.pop(r)
        return nr, len(btns[nr]) - 1
    return r, c


async def show_buttons(q, a, pid):
    p = a["pages"][pid]
    rows = []
    for r, row in enumerate(p.get("buttons", [])):
        for c, b in enumerate(row):
            kind = "🔗" if b.get("url") else "📄" if b.get("page") else "📎" if b.get("file") else "❌"
            rows.append([B(f"🗑️ {kind} {b['text']}"[:60], callback_data=f"aansp_bdel:{pid}:{r}:{c}")])
    rows.append([B("🔙 رجوع", callback_data=f"aansp:{pid}")])
    await core.safe_edit(q, "🗑️ اضغط على الزر اللي عايز تحذفه:", reply_markup=KB(rows), parse_mode=None)


# ==================== ADMIN INPUT ====================
def parse_url_rows(text):
    rows = []
    for line in text.split("\n"):
        row = []
        for part in line.split(","):
            if "=" in part:
                t, u = part.split("=", 1)
            elif "|" in part:
                t, u = part.split("|", 1)
            else:
                continue
            t, u = t.strip(), u.strip()
            if t and u:
                if not u.startswith("http") and not u.startswith("tg://"):
                    u = "https://" + u
                row.append({"text": t, "url": u})
        if row:
            rows.append(row)
    return rows


async def handle_input(update, context, data, waiting):
    msg = update.message
    a = get(data)
    text = (msg.text or "").strip()

    def to(cbd, label="🔙 رجوع"):
        return KB([[B(label, callback_data=cbd)]])

    media = None
    if msg.photo:
        media = {"file_id": msg.photo[-1].file_id, "type": "photo"}
    elif msg.document:
        media = {"file_id": msg.document.file_id, "type": "document"}
    elif msg.video:
        media = {"file_id": msg.video.file_id, "type": "video"}
    elif msg.audio:
        media = {"file_id": msg.audio.file_id, "type": "audio"}
    elif msg.voice:
        media = {"file_id": msg.voice.file_id, "type": "voice"}

    if waiting.startswith(("ans_bup:", "ans_bupadd:", "ans_addup:")):
        if not media:
            await msg.reply_text("⚠️ ابعت صورة أو ملف")
            return
        if waiting.startswith("ans_addup:"):
            pid = waiting[10:]
            name = (msg.caption or "📎 الملف").strip()
            nb = {"text": name, "photo": [media["file_id"]]} if media["type"] == "photo" else {"text": name, "file": media}
            btns = a["pages"][pid].setdefault("buttons", [])
            pos = len(btns) - (1 if btns and any(x.get("delete") for x in btns[-1]) else 0)
            btns.insert(pos, [nb])
            back = f"aansp:{pid}"
        else:
            kind, k = waiting.split(":", 1)
            pid, r, c = k.split(":")
            b = a["pages"][pid]["buttons"][int(r)][int(c)]
            for x in ("url", "file", "page"):
                b.pop(x, None)
            if media["type"] == "photo":
                old = [x for x in b.get("photo", []) if x and not x.startswith("http")] if kind == "ans_bupadd" else []
                b["photo"] = old + [media["file_id"]]
            else:
                b.pop("photo", None)
                b["file"] = media
            back = f"aansb:{k}"
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتحفظ", reply_markup=to(back))
        return

    if not text:
        await msg.reply_text("⚠️ ابعت نص")
        return

    if waiting.startswith("ans_bname:") or waiting.startswith("ans_burl:"):
        kind, k = waiting.split(":", 1)
        pid, r, c = k.split(":")
        b = a["pages"][pid]["buttons"][int(r)][int(c)]
        if kind == "ans_bname":
            b["text"] = text
        else:
            u = text if text.startswith(("http", "tg://")) else "https://" + text
            for x in ("file", "photo", "page", "photo_ids"):
                b.pop(x, None)
            b["url"] = u
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتحفظ", reply_markup=to(f"aansb:{k}"))
        return

    if waiting == "ans_gname":
        a["guide_text"] = text
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتغير اسم الزرار", reply_markup=to("aans"))
        return

    if waiting == "ans_new":
        kws = [k.strip() for k in re.split(r"[,،\n]", text) if k.strip()]
        pid = new_id(a, "p")
        tid = new_id(a, "t")
        a["pages"][pid] = {"text": "✏️ اكتب الرد هنا", "buttons": [[dict(DEL)]]}
        a["triggers"].append({"id": tid, "keywords": kws, "page": pid, "where": "all", "on": True})
        context.user_data["waiting"] = f"ans_text:{pid}"
        core.save(data)
        await msg.reply_text("✅ اتحفظت الكلمات.\n\nدلوقتي ابعت نص الرد:")
    elif waiting.startswith("ans_kw:"):
        tid = waiting[7:]
        _tr(a, tid)["keywords"] = [k.strip() for k in re.split(r"[,،\n]", text) if k.strip()]
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتحفظت الكلمات", reply_markup=to(f"aanst:{tid}"))
    elif waiting.startswith("ans_text:"):
        pid = waiting[9:]
        a["pages"][pid]["text"] = msg.text
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتحفظ النص", reply_markup=to(f"aansp:{pid}", "📝 كمل تعديل الرد"))
    elif waiting.startswith("ans_addurl:"):
        pid = waiting[11:]
        rows = parse_url_rows(text)
        if not rows:
            await msg.reply_text("⚠️ الشكل غلط. مثال:\nموقع الكلية = law.cu.edu.eg")
            return
        btns = a["pages"][pid].setdefault("buttons", [])
        # الأزرار الجديدة تتحط قبل زر الحذف لو موجود
        pos = len(btns)
        if btns and any(b.get("delete") for b in btns[-1]):
            pos -= 1
        btns[pos:pos] = rows
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text(f"✅ اتضاف {sum(len(r) for r in rows)} زر", reply_markup=to(f"aansp:{pid}"))
    elif waiting.startswith("ans_addpage:"):
        pid = waiting[12:]
        npid = new_id(a, "p")
        a["pages"][npid] = {"text": "✏️ اكتب محتوى الصفحة", "buttons": [[{"text": "🔙 رجوع", "page": pid}], [dict(DEL)]]}
        btns = a["pages"][pid].setdefault("buttons", [])
        pos = len(btns) - (1 if btns and any(b.get("delete") for b in btns[-1]) else 0)
        btns.insert(pos, [{"text": text, "page": npid}])
        context.user_data["waiting"] = f"ans_text:{npid}"
        core.save(data)
        await msg.reply_text("✅ اتعمل الزر.\n\nدلوقتي ابعت محتوى الصفحة الجديدة:")
    elif waiting.startswith("ans_addfile:"):
        pid = waiting[12:]
        m = LINK_RE.search(text)
        name = text.split("=")[0].strip() if "=" in text else "📎 الملف"
        if not m:
            await msg.reply_text("⚠️ ابعت رابط رسالة من قناة عامة زي https://t.me/FOLawCU/123")
            return
        btns = a["pages"][pid].setdefault("buttons", [])
        pos = len(btns) - (1 if btns and any(b.get("delete") for b in btns[-1]) else 0)
        btns.insert(pos, [{"text": name, "file": {"chat": "@" + m.group(1), "msg": int(m.group(2))}}])
        context.user_data.pop("waiting", None)
        core.save(data)
        await msg.reply_text("✅ اتضاف زر الملف", reply_markup=to(f"aansp:{pid}"))


# ==================== رفع الجداول من الأدمن ====================
_YR = {"1": "1", "2": "2", "3": "3", "4": "4", "اولي": "1", "اولى": "1", "الاولي": "1", "الأولى": "1", "الاولى": "1",
       "ثانيه": "2", "ثانية": "2", "الثانية": "2", "الثانيه": "2", "ثالثه": "3", "ثالثة": "3", "الثالثة": "3", "الثالثه": "3",
       "رابعه": "4", "رابعة": "4", "الرابعة": "4", "الرابعه": "4"}
_GR = {"أ": 2, "ا": 2, "ب": 1, "ج": 0}


def import_table_photo(data, msg):
    """الأدمن يبعت صورة جدول بكابشن: جدول 2 ب  /  جدول 4  /  جدول انجليزي
    (للرابعة والإنجليزي: كل صورة بتتضاف، واكتب 'جديد' في أول صورة عشان يمسح القديم)"""
    cap = (msg.caption or "").replace("الفرقة", "").replace("مجموعة", "").split()
    if not msg.photo or not cap or cap[0] != "جدول" or len(cap) < 2:
        return None
    fid = msg.photo[-1].file_id
    pages = get(data)["pages"]
    if cap[1] in ("انجليزي", "إنجليزي", "انجلش", "en"):
        b = pages["p_table_en"]["buttons"][0][0]
        label = "قسم الإنجليزي"
    else:
        y = _YR.get(cap[1])
        if not y:
            return None
        row = pages[f"p_table{y}"]["buttons"][0]
        if len(row) == 3:
            g = cap[2] if len(cap) > 2 else ""
            if g not in _GR:
                return "⚠️ اكتب المجموعة: مثال «جدول 2 ب»"
            row[_GR[g]]["photo"] = [fid]
            return f"✅ اتحفظ جدول الفرقة {y} مجموعة {g}"
        b = row[0]
        label = f"الفرقة {y}"
    old = [x for x in b.get("photo", []) if not x.startswith("http")]
    b["photo"] = ([] if "جديد" in cap else old) + [fid]
    return f"✅ اتحفظت صورة {len(b['photo'])} لجدول {label}"


# مصدر الجداول المحدثة: قناة flawcuchannel (الأدمن يحوّل الصور للبوت)
CHANNEL_TABLES = {
    3232: ("p_table1", "أ"), 3233: ("p_table1", "ب"), 3234: ("p_table1", "ج"),
    3235: ("p_table2", "ج"), 3236: ("p_table2", "ب"), 3237: ("p_table2", "أ"),
    3238: ("p_table3", "ج"), 3239: ("p_table3", "ب"), 3240: ("p_table3", "أ"),
    3241: ("p_table4", "ب"), 3242: ("p_table4", "أ"),
    3228: ("p_table_en", 0), 3229: ("p_table_en", 1), 3230: ("p_table_en", 2), 3231: ("p_table_en", 3),
}


def import_channel_table(data, msg):
    o = getattr(msg, "forward_origin", None)
    if not msg.photo or not o or getattr(o, "type", "") != "channel":
        return None
    if (getattr(o.chat, "username", "") or "").lower() != "flawcuchannel":
        return None
    t = CHANNEL_TABLES.get(o.message_id)
    if not t:
        return None
    fid = msg.photo[-1].file_id
    pid, g = t
    row = get(data)["pages"][pid]["buttons"][0]
    if pid == "p_table_en":
        b = row[0]
        ph = [x if (x and not x.startswith("http")) else None for x in b.get("photo", [])]
        ph = (ph + [None] * 4)[:4]
        ph[g] = fid
        b["photo"] = [x for x in ph if x] if all(ph) else ph
        return f"✅ قسم الإنجليزي صورة {g + 1}"
    for b in row:
        if b["text"].endswith(g):
            b["photo"] = [fid]
            return f"✅ {pid[-1]} مجموعة {g}"
    return None
