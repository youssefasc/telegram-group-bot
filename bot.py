import asyncio
import logging
import json
import os
import re
from datetime import datetime, timedelta


# ===== ألوان الأزرار (Bot API 9.4 style) =====
from telegram import InlineKeyboardButton as _IKB
_orig_to_dict = _IKB.to_dict


def _styled_to_dict(self, recursive=True):
    d = _orig_to_dict(self, recursive=recursive)
    if "style" in d or self.callback_data == "noop":
        return d
    t = self.text or ""
    cb = self.callback_data if isinstance(self.callback_data, str) else ""
    if "كلية الحقوق جامعة القاهرة" in t or "قناة الكلية الرسمية" in t:  # القناة الرئيسية دايماً أزرق
        d["style"] = "primary"
        return d
    if any(x in t for x in ("❌", "🗑", "حذف", "إلغاء", "الغاء", "لا أريد")) or cb in ("ansdel",) or "del" in cb.split(":")[0][-6:]:
        d["style"] = "danger"
    elif any(x in t for x in ("🔙", "رجوع", "🏠", "القائمة الرئيسية")):
        d["style"] = "primary"
    elif self.url or any(x in t for x in ("✅", "أريد", "أيوه")):
        d["style"] = "success"
    else:
        d["style"] = "primary"
    return d


_IKB.to_dict = _styled_to_dict

# ===== الرد على الضغطة مرة واحدة بس (تليجرام بيرفض التانية وبيوقف الكود) =====
from telegram import CallbackQuery as _CQ
_orig_answer = _CQ.answer
_answered = {}


async def _answer_once(self, *a, **k):
    import time as _t
    now = _t.time()
    if self.id in _answered:
        return True
    if len(_answered) > 5000:
        _answered.clear()
    _answered[self.id] = now
    try:
        return await _orig_answer(self, *a, **k)
    except Exception:
        return False


_CQ.answer = _answer_once
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatPermissions
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes, CallbackQueryHandler, ChatMemberHandler, TypeHandler
)

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))
DATA_FILE = os.environ.get("DATA_FILE", "/app/data/data.json")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
STORE_SECRET = os.environ.get("STORE_SECRET", "")
WEBHOOK_URL = (os.environ.get("WEBHOOK_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")
PORT = int(os.environ.get("PORT", "10000"))
USE_DB = bool(SUPABASE_URL and SUPABASE_KEY and STORE_SECRET)
_CACHE = None

_CONN = None
DEFER_SAVE = False   # في وضع Vercel: الحفظ يتأجل لآخر الطلب
_DIRTY = False

def _rpc(fn, payload, _retry=True):
    """اتصال دائم (keep-alive) بقاعدة البيانات عشان السرعة"""
    import http.client
    from urllib.parse import urlparse
    global _CONN
    host = urlparse(SUPABASE_URL).netloc
    if _CONN is None:
        _CONN = http.client.HTTPSConnection(host, timeout=20)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    try:
        _CONN.request("POST", f"/rest/v1/rpc/{fn}", body=body, headers={
            "apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}",
            "Content-Type": "application/json", "Connection": "keep-alive"})
        r = _CONN.getresponse()
        text = r.read().decode("utf-8")
        if r.status >= 400:
            raise RuntimeError(f"DB {r.status}: {text[:200]}")
        return json.loads(text) if text else None
    except (http.client.HTTPException, OSError):
        _CONN = None
        if _retry:
            return _rpc(fn, payload, _retry=False)
        raise

# ==================== DATA ====================
def _load_file():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def load():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    data = None
    if USE_DB:
        last = None
        for i in range(3):
            try:
                data = _rpc("tgbot_get", {"p_secret": STORE_SECRET})
                last = None
                break
            except Exception as e:
                last = e
                logger.error(f"DB load failed ({i + 1}/3): {e}")
                import time as _t
                _t.sleep(0.7)
        if last is not None:
            # ممنوع نكمّل بداتا فاضية ونكتب فوق الداتا الحقيقية
            raise RuntimeError("DB unavailable — refusing to run with empty data")
        if not data:
            data = _load_file()   # نقل الداتا القديمة لأول مرة
            if data:
                _CACHE = data
                save(data)
                logger.info("Migrated local data.json to database")
    else:
        data = _load_file()
    _CACHE = data or default_data()
    return _CACHE

def default_data():
    return {
        "welcome": {
            "text": "أهلاً بك! 👋\nكيف أقدر أساعدك؟",
            "buttons": []
        },
        "auto_replies": {},
        "banned_users": [],
        "sub_admins": [],
        "users": {},
        "groups": {},
        "allow_groups": True,
        "stats": {"messages": 0, "broadcasts": 0},
        "channels": {}
    }

def default_channel_settings():
    return {
        "title": "",
        "username": "",
        "joined": datetime.now().isoformat(),
        "auto_button": True,          # زرار رابط القناة تلقائي
        "channel_link": "",           # رابط القناة
        "extra_buttons": [],          # أزرار إضافية [{text, url}]
        "repost_forwards": False,     # حذف الـ forwards وإعادة نشرها بأزرار القناة
    }

def default_group_settings():
    return {
        "title": "",
        "joined": datetime.now().isoformat(),
        # رسالة الترحيب
        "welcome_enabled": False,
        "welcome_text": "أهلاً بك {name} في {group}! 🎉",
        "welcome_once": True,  # True = أول مرة بس
        "welcome_buttons": [],
        # رسالة المغادرة
        "leave_enabled": False,
        "leave_text": "وداعاً {name}! 👋",
        "leave_once": True,
        # حماية
        "anti_links": False,
        "anti_links_action": "delete",  # delete / mute / ban
        "anti_links_threshold": 1,
        "anti_links_mute_duration": 60,  # دقايق
        "anti_username": False,
        "anti_username_action": "delete",
        "anti_username_threshold": 1,
        "anti_username_mute_duration": 60,
        "anti_forward": False,
        "anti_forward_action": "delete",
        "anti_forward_threshold": 1,
        "anti_forward_mute_duration": 60,
        # استثناءات
        "exceptions_users": [],  # IDs
        "exceptions_links": [],  # روابط مسموحة
        # تتبع المخالفات
        "violations": {},  # {user_id: {links: 0, username: 0, forward: 0}}
        # حظر الكلمات
        "anti_words": False,
        "anti_words_list": [],
        "anti_words_action": "delete",
        "anti_words_threshold": 1,
        "anti_words_mute_duration": 60,
        # تتبع الأعضاء (للترحيب مرة واحدة)
        "seen_members": [],
        "left_members": [],
    }

def flush():
    global _DIRTY
    if _DIRTY and _CACHE is not None:
        _DIRTY = False
        _rpc("tgbot_set", {"p_secret": STORE_SECRET, "p_data": _CACHE})

def save(data):
    global _CACHE, _DIRTY
    _CACHE = data
    if USE_DB and DEFER_SAVE:
        _DIRTY = True
        return
    if USE_DB:
        try:
            _rpc("tgbot_set", {"p_secret": STORE_SECRET, "p_data": data})
            return
        except Exception as e:
            logger.error(f"DB save failed: {e}")
    try:
        os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"File save failed: {e}")

def is_admin(user_id, data=None):
    if int(user_id) == int(ADMIN_ID):
        return True
    if data is None:
        data = load()
    return str(user_id) in data.get("sub_admins", [])

def is_owner(user_id):
    return int(user_id) == int(ADMIN_ID)

def is_banned(user_id, data):
    return str(user_id) in data.get("banned_users", [])

def get_channel(data, chat_id):
    cid = str(chat_id)
    if cid not in data.get("channels", {}):
        if "channels" not in data:
            data["channels"] = {}
        data["channels"][cid] = default_channel_settings()
    else:
        defaults = default_channel_settings()
        for key, val in defaults.items():
            if key not in data["channels"][cid]:
                data["channels"][cid][key] = val
    return data["channels"][cid]

def clean_groups(data):
    """يشيل من المجموعات أي قناة اتسجلت غلط."""
    chs = data.get("channels", {})
    gs = data.get("groups", {})
    bad = [k for k in gs if k in chs or not k.startswith("-100") and not k.startswith("-")]
    for k in bad:
        gs.pop(k, None)
    return len(bad)


def get_group(data, chat_id):
    gid = str(chat_id)
    if gid not in data.get("groups", {}):
        data["groups"][gid] = default_group_settings()
    else:
        # نضيف الإعدادات الجديدة للمجموعات القديمة اللي مالهاش
        defaults = default_group_settings()
        for key, val in defaults.items():
            if key not in data["groups"][gid]:
                data["groups"][gid][key] = val
    return data["groups"][gid]

def register_user(user, data):
    uid = str(user.id)
    if uid not in data["users"]:
        data["users"][uid] = {
            "name": user.full_name,
            "username": user.username or "",
            "joined": datetime.now().isoformat()
        }

def build_kb(buttons):
    keyboard = []
    for btn in buttons:
        if btn.get("url"):
            keyboard.append([InlineKeyboardButton(btn["text"], url=btn["url"])])
    return InlineKeyboardMarkup(keyboard) if keyboard else None

def our_usernames(data):
    """يوزرات قنواتنا (المسجلة في البوت + اللي في صفحات القنوات)."""
    out = {(c.get("username") or "").lstrip("@").lower() for c in data.get("channels", {}).values()}
    try:
        import forcesub
        out |= {u.lower() for u in forcesub.bot_channels(data)}
    except Exception:
        pass
    out.discard("")
    return out


def is_our_link(url, ours):
    m = re.search(r"(?:t\.me|telegram\.me)/([A-Za-z0-9_]{4,})", url, re.I)
    return bool(m and m.group(1).lower() in ours)


def is_our_forward(msg, data):
    o = getattr(msg, "forward_origin", None)
    ch = getattr(o, "chat", None) or getattr(o, "sender_chat", None)
    if not ch:
        return False
    return str(ch.id) in data.get("channels", {}) or (ch.username or "").lower() in our_usernames(data)


def _norm(t):
    return (t or "").replace("ة", "ه").replace("أ", "ا").replace("إ", "ا")


def year_buttons(data, title):
    """أزرار قنوات الفرقة اللي اسمها في عنوان الجروب (من صفحة «قنوات فرقتك»)."""
    try:
        import answers
        pages = answers.get(data)["pages"]
    except Exception:
        return []
    nt = _norm(title)
    for row in pages.get("p_ch", {}).get("buttons", []):
        for b in row:
            pid = b.get("page")
            label = _norm(b.get("text", "")).replace("الفرقه", "").strip()
            if pid and label and label in nt and pid in pages:
                rows = []
                for r in pages[pid].get("buttons", []):
                    line = [InlineKeyboardButton(x["text"], url=x["url"], api_kwargs={"style": "primary"}) for x in r if x.get("url")]
                    if line:
                        rows.append(line)
                return rows
    return []


def welcome_kb(data, g, chat):
    base = build_kb(g.get("welcome_buttons", []))
    rows = list(base.inline_keyboard) if base else []
    if g.get("welcome_year_buttons", True):
        rows += year_buttons(data, chat.title or g.get("title", ""))
    return InlineKeyboardMarkup(rows) if rows else None


async def safe_edit(query, text, reply_markup=None, parse_mode="Markdown"):
    """تعديل الرسالة مع fallback لرسالة جديدة"""
    # حاول تعدل الرسالة الأول
    try:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
        return
    except Exception as e:
        logger.warning(f"edit_message_text failed: {type(e).__name__}: {e}")
    
    # لو فشل، ابعت رسالة جديدة وامسح القديمة
    try:
        await query.message.reply_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
        try:
            await query.message.delete()
        except:
            pass
    except Exception as e2:
        logger.error(f"reply_text also failed: {type(e2).__name__}: {e2}")
        # آخر محاولة: show alert
        try:
            await query.answer("حدث خطأ، جرب مرة أخرى", show_alert=True)
        except:
            pass

def action_label(action):
    return {"delete": "🗑️ حذف", "mute": "🔇 كتم", "ban": "🚫 حظر"}.get(action, action)

# ==================== ADMIN PANEL HOME ====================
def admin_home_kb(data):
    def M(t, cb):  # زرار قسم (أزرق)
        return InlineKeyboardButton(t, callback_data=cb, api_kwargs={"style": "primary"})

    def T(t, on, cb):  # زرار تشغيل/إيقاف: أخضر شغال، أحمر واقف
        return InlineKeyboardButton(f"{t}: {'شغال' if on else 'واقف'}", callback_data=cb,
                                    api_kwargs={"style": "success" if on else "danger"})
    return InlineKeyboardMarkup([
        [M("📢 برودكاست", "admin_broadcast_menu"), M("📊 الإحصائيات", "admin_stats")],
        [M("💬 رسالة الترحيب", "admin_welcome"), M("🎓 دليل الطالب والردود", "aans")],
        [M("🔒 الاشتراك الإجباري", "afs"), M("📚 مكتبة الكتب", "alib:root")],
        [M("📢 القنوات", "admin_channels"), M("👥 المجموعات", "admin_groups")],
        [M("📝 صانع المنشورات", "pm:home"), M("🧹 مسح رسايل الجروبات", "acl")],
        [M("📱 حسابات التطبيق", "aac"), M("🔔 إشعارات التطبيق", "anp:home")],
        [M("🚫 المحظورون", "admin_banned"), M("👮 الأدمنز", "admin_admins")],
        [T("🌐 الترجمة", data.get("translate_on", True), "admin_tg_tr"),
         T("🔔 إشعار عضو جديد", data.get("notify_new", True), "admin_tg_nn")],
        [T("🔓 دخول جروبات جديدة", data.get("allow_groups", True), "admin_toggle_groups")],
    ])


async def show_admin_home(update, context, data=None):
    if data is None:
        data = load()
    users = len(data.get("users", {}))
    chs = data.get("channels", {})
    groups = len([g for g in data.get("groups", {}) if g not in chs])
    text = (f"🎛️ *لوحة التحكم*\n\n"
            f"👤 المستخدمين: *{users}*\n👥 المجموعات: *{groups}*\n📢 القنوات: *{len(chs)}*\n\n"
            f"📚 المكتبة: {'✅ شغالة' if (data.get('library') or {}).get('enabled', True) else '⛔ مقفولة'}\n"
            f"🔒 الاشتراك الإجباري: {'✅ شغال' if (data.get('force_sub') or {}).get('enabled') else '⛔ واقف'}\n\n"
            f"اختار القسم 👇")
    kb = admin_home_kb(data)
    if update.callback_query:
        await safe_edit(update.callback_query, text, reply_markup=kb, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=kb, parse_mode="Markdown")

# ==================== ADMIN COMMAND ====================
async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """لوحة التحكم بتفتح بـ /admin بس، ولحساب الأدمن بس"""
    data = load()
    if not is_admin(update.effective_user.id, data):
        return await start(update, context)
    context.user_data.pop("waiting", None)
    await show_admin_home(update, context, data)

def fmt_url(u, context=None):
    """{bot} = رابط البوت نفسه (مثلاً {bot}?startgroup=start لزرار إضافة البوت لمجموعة)"""
    if "{bot}" in u:
        try:
            u = u.replace("{bot}", f"https://t.me/{context.bot.username}")
        except Exception:
            pass
    return u

def fmt_text(t, user=None):
    """{name} = اسم الشخص"""
    if user and "{name}" in t:
        name = (user.first_name or "").replace("*", "").replace("_", "").replace("`", "").replace("[", "")
        t = t.replace("{name}", name)
    return t

def extra_user_buttons(data):
    rows = []
    try:
        import library
        b = library.user_button(data) or []
        import answers
        g = answers.guide_button(data)
        row = list(b) + ([g] if g else [])
        if row:
            rows.append(row)
        import extras
        t = extras.start_button(data)
        if t:
            rows.append([t])
    except Exception as e:
        logger.error(f"extra buttons: {e}")
    return rows

# ==================== START ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    data = load()
    if is_banned(user.id, data):
        await update.message.reply_text("⛔ أنت محظور من استخدام هذا البوت.")
        return
    import spam
    if spam.repeated(user.id, "start:" + "".join(context.args or []), 6):
        return
    import extras
    is_new = extras.register(user, data)
    if is_new:
        save(data)
        await extras.notify_new_user(context, user, data)
    if context.args and context.args[0] == "books":
        save(data)
        return await library_cmd(update, context)
    data["stats"]["messages"] = data["stats"].get("messages", 0) + 1
    save(data)
    welcome = data["welcome"]
    keyboard = []
    if data.get("app_url"):
        from telegram import WebAppInfo
        keyboard.append([InlineKeyboardButton("📱 افتح تطبيق الكلية", web_app=WebAppInfo(data["app_url"]), api_kwargs={"style": "success"})])
    for btn in welcome["buttons"]:
        if btn.get("url"):
            keyboard.append([InlineKeyboardButton(btn["text"], url=fmt_url(btn["url"], context))])
    keyboard.extend(extra_user_buttons(data))
    keyboard.append([InlineKeyboardButton("📝 إرسال اقتراح أو شكوى", callback_data="send_suggestion")])
    kb = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(fmt_text(welcome["text"], update.effective_user), reply_markup=kb, parse_mode="Markdown", disable_web_page_preview=True)

# ==================== GROUPS MANAGEMENT ====================
async def show_channels_list(update, context, data):
    channels = data.get("channels", {})
    if not channels:
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")]])
        await safe_edit(update.callback_query, "📢 *إدارة القنوات*\n\nمفيش قنوات حالياً.\n\nأضف البوت كـ Admin في قناة وهتظهر هنا.", reply_markup=kb, parse_mode="Markdown")
        return
    rows = []
    for cid, c in channels.items():
        title = c.get("title", cid)
        rows.append([InlineKeyboardButton(f"📢 {title}", callback_data=f"channel_{cid}")])
    rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")])
    await safe_edit(update.callback_query,
        f"📢 *إدارة القنوات* ({len(channels)})",
        reply_markup=InlineKeyboardMarkup(rows),
        parse_mode="Markdown"
    )

async def show_channel_settings(update, context, cid, data):
    c = get_channel(data, cid)
    title = c.get("title", cid)
    auto = "✅ مفعّل" if c["auto_button"] else "❌ معطّل"
    link = c.get("channel_link", "") or "غير محدد"
    btns_text = "\n".join([f"• {b['text']} → {b.get('url','')}" for b in c.get("extra_buttons", [])]) or "لا يوجد"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🔗 زرار القناة التلقائي: {auto}", callback_data=f"ctoggle_auto_{cid}")],
        [InlineKeyboardButton(f"♻️ إعادة نشر الـ Forwards: {'✅' if c.get('repost_forwards') else '❌'}", callback_data=f"ctoggle_repost_{cid}")],
        [InlineKeyboardButton("✏️ تعديل رابط القناة", callback_data=f"cedit_link_{cid}")],
        [InlineKeyboardButton("➕ إضافة زر إضافي", callback_data=f"cedit_add_btn_{cid}")],
        [InlineKeyboardButton("🗑️ حذف زر إضافي", callback_data=f"cedit_del_btn_{cid}")],
        [InlineKeyboardButton("👁️ معاينة الأزرار", callback_data=f"cpreview_{cid}")],
        [InlineKeyboardButton("📋 نسخ الإعدادات من قناة", callback_data=f"ccopy_settings_{cid}")],
        [InlineKeyboardButton("🚪 إخراج البوت من القناة", callback_data=f"cleave_{cid}")],
        [InlineKeyboardButton("🔙 رجوع للقنوات", callback_data="admin_channels")],
    ])
    await safe_edit(update.callback_query,
        f"📢 *إعدادات قناة: {title}*\n\n"
        f"🔗 زرار تلقائي: {auto}\n"
        f"📎 رابط القناة: `{link}`\n"
        f"🔘 أزرار إضافية:\n{btns_text}",
        reply_markup=kb, parse_mode="Markdown"
    )

async def verify_groups(bot_, data):
    """يتأكد من كل المجموعات: يحدث الاسم، يدمج الجروب اللي اتحول لسوبرجروب، ويشيل اللي مش موجود."""
    from telegram.error import ChatMigrated, BadRequest, Forbidden
    groups = data.setdefault("groups", {})
    chs = data.get("channels", {})
    changed = False

    async def one(gid):
        try:
            c = await bot_.get_chat(int(gid))
            return gid, ("ok", c)
        except ChatMigrated as e:
            return gid, ("mig", e.new_chat_id)
        except (BadRequest, Forbidden) as e:
            return gid, ("gone", str(e))
        except Exception as e:
            return gid, ("err", str(e))
    res = await asyncio.gather(*[one(g) for g in list(groups)])
    for gid, (st, v) in res:
        if gid in chs or not gid.startswith("-"):
            groups.pop(gid, None); changed = True
        elif st == "ok":
            if v.type in ("private", "channel"):
                groups.pop(gid, None); changed = True
            elif v.title and groups[gid].get("title") != v.title:
                groups[gid]["title"] = v.title; changed = True
        elif st == "mig":
            new = str(v)
            old = groups.pop(gid)
            if new in groups:
                for k, val in old.items():
                    groups[new].setdefault(k, val)
            else:
                groups[new] = old
            changed = True
        elif st == "gone" and ("not found" in v.lower() or "kicked" in v.lower() or "not a member" in v.lower()):
            groups.pop(gid, None); changed = True
    if changed:
        save(data)


async def show_groups_list(update, context, data):
    try:
        await verify_groups(context.bot, data)
    except Exception as e:
        logger.warning(f"verify groups failed: {e}")
    groups = data.get("groups", {})
    if not groups:
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")]])
        await safe_edit(update.callback_query, "👥 *إدارة المجموعات*\n\nمفيش مجموعات حالياً.", reply_markup=kb, parse_mode="Markdown")
        return
    rows = []
    seen_titles = {}  # لمنع التكرار
    for gid, g in groups.items():
        title = g.get("title", gid)
        # لو في مجموعتين بنفس العنوان، اجمعهم في واحدة (الأحدث)
        if title in seen_titles:
            old_gid = seen_titles[title]
            # احذف المجموعة القديمة من الـ rows
            rows = [r for r in rows if r[0].callback_data != f"group_{old_gid}"]
        seen_titles[title] = gid
        rows.append([InlineKeyboardButton(f"👥 {title}", callback_data=f"group_{gid}")])
    rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")])
    count = len(rows) - 1  # مش حاسب زرار الرجوع
    await safe_edit(update.callback_query, 
        f"👥 *إدارة المجموعات* ({count})",
        reply_markup=InlineKeyboardMarkup(rows),
        parse_mode="Markdown"
    )

async def show_group_settings(update, context, gid, data):
    g = get_group(data, gid)
    title = g.get("title", gid)

    def s(val): return "✅" if val else "❌"
    def once(val): return "أول مرة" if val else "كل مرة"

    text = (
        f"⚙️ *إعدادات: {title}*\n\n"
        f"👋 ترحيب: {s(g['welcome_enabled'])} ({once(g['welcome_once'])})\n"
        f"👋 مغادرة: {s(g['leave_enabled'])} ({once(g['leave_once'])})\n\n"
        f"🔗 حظر روابط: {s(g['anti_links'])} | عقوبة: {action_label(g['anti_links_action'])} | حد: {g['anti_links_threshold']}\n"
        f"👤 حظر يوزر: {s(g['anti_username'])} | عقوبة: {action_label(g['anti_username_action'])} | حد: {g['anti_username_threshold']}\n"
        f"↩️ حظر فورورد: {s(g['anti_forward'])} | عقوبة: {action_label(g['anti_forward_action'])} | حد: {g['anti_forward_threshold']}\n"
        f"🤬 حظر كلمات: {s(g['anti_words'])} | عقوبة: {action_label(g['anti_words_action'])} | حد: {g['anti_words_threshold']} | {len(g['anti_words_list'])} كلمة\n\n"
        f"👥 استثناءات: {len(g['exceptions_users'])} مستخدم | {len(g['exceptions_links'])} رابط"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("👋 إعدادات الترحيب", callback_data=f"gs_welcome_{gid}"),
         InlineKeyboardButton("🚪 إعدادات المغادرة", callback_data=f"gs_leave_{gid}")],
        [InlineKeyboardButton("🔗 حظر الروابط", callback_data=f"gs_links_{gid}"),
         InlineKeyboardButton("👤 حظر اليوزر", callback_data=f"gs_username_{gid}")],
        [InlineKeyboardButton("↩️ حظر الفورورد", callback_data=f"gs_forward_{gid}")],
        [InlineKeyboardButton("🤬 حظر الكلمات", callback_data=f"gs_words_{gid}")],
        [InlineKeyboardButton("👥 الاستثناءات", callback_data=f"gs_exceptions_{gid}")],
        [InlineKeyboardButton("🔐 أقفال الوسائط (صور، فيديو، ملصقات...)", callback_data=f"gx_locks:{gid}")],
        [InlineKeyboardButton("📤 انسخ إعدادات الجروب ده لجروب تاني", callback_data=f"gcpsel_{gid}")],
        [InlineKeyboardButton("🚪 إخراج البوت من المجموعة", callback_data=f"gleave_group_{gid}")],
        [InlineKeyboardButton("🔙 رجوع للمجموعات", callback_data="admin_groups")],
    ])
    try:
        await safe_edit(update.callback_query, text, reply_markup=kb, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"edit_message_text failed: {e}")
        try:
            await update.callback_query.message.reply_text(text, reply_markup=kb, parse_mode="Markdown")
        except Exception as e2:
            logger.error(f"reply_text also failed: {e2}")

async def show_welcome_settings(update, context, gid, data):
    g = get_group(data, gid)
    s = lambda v: "✅ مفعّل" if v else "❌ معطّل"
    once = lambda v: "أول مرة فقط" if v else "كل مرة"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"الترحيب: {s(g['welcome_enabled'])}", callback_data=f"gtoggle_welcome_{gid}")],
        [InlineKeyboardButton(f"الإرسال: {once(g['welcome_once'])}", callback_data=f"gtoggle_welcome_once_{gid}")],
        [InlineKeyboardButton("✏️ تعديل النص", callback_data=f"gedit_welcome_text_{gid}")],
        [InlineKeyboardButton("➕ إضافة زر", callback_data=f"gedit_welcome_btn_{gid}"),
         InlineKeyboardButton("🗑️ حذف زر", callback_data=f"gx_wbtns:{gid}")],
        [InlineKeyboardButton("👁️ معاينة", callback_data=f"gpreview_welcome_{gid}")],
        [InlineKeyboardButton("🔙 رجوع", callback_data=f"group_{gid}")],
    ])
    await safe_edit(update.callback_query, 
        f"👋 *إعدادات الترحيب*\n\nالنص الحالي:\n`{g['welcome_text']}`\n\n"
        f"المتغيرات: {{name}} = اسم العضو، {{group}} = اسم المجموعة",
        reply_markup=kb, parse_mode="Markdown"
    )

async def show_leave_settings(update, context, gid, data):
    g = get_group(data, gid)
    s = lambda v: "✅ مفعّل" if v else "❌ معطّل"
    once = lambda v: "أول مرة فقط" if v else "كل مرة"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"المغادرة: {s(g['leave_enabled'])}", callback_data=f"gtoggle_leave_{gid}")],
        [InlineKeyboardButton(f"الإرسال: {once(g['leave_once'])}", callback_data=f"gtoggle_leave_once_{gid}")],
        [InlineKeyboardButton("✏️ تعديل النص", callback_data=f"gedit_leave_text_{gid}")],
        [InlineKeyboardButton("🔙 رجوع", callback_data=f"group_{gid}")],
    ])
    await safe_edit(update.callback_query, 
        f"🚪 *إعدادات المغادرة*\n\nالنص الحالي:\n`{g['leave_text']}`",
        reply_markup=kb, parse_mode="Markdown"
    )

async def show_protection_settings(update, context, gid, data, ptype):
    g = get_group(data, gid)
    labels = {"links": ("🔗", "الروابط", "anti_links"), "username": ("👤", "اليوزر نيم", "anti_username"), "forward": ("↩️", "الفورورد", "anti_forward")}
    emoji, name, key = labels[ptype]
    enabled = g[key]
    action = g[f"{key}_action"]
    threshold = g[f"{key}_threshold"]
    mute_dur = g.get(f"{key}_mute_duration", 60)
    s = lambda v: "✅ مفعّل" if v else "❌ معطّل"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"{emoji} {name}: {s(enabled)}", callback_data=f"gtoggle_{ptype}_{gid}")],
        [InlineKeyboardButton(f"⚖️ العقوبة: {action_label(action)}", callback_data=f"gaction_{ptype}_{gid}")],
        [InlineKeyboardButton(f"🔢 عدد المخالفات: {threshold}", callback_data=f"gthreshold_{ptype}_{gid}")],
        [InlineKeyboardButton(f"⏱️ مدة الكتم: {mute_dur} دقيقة", callback_data=f"gmute_dur_{ptype}_{gid}")],
        [InlineKeyboardButton("🔙 رجوع", callback_data=f"group_{gid}")],
    ])
    await safe_edit(update.callback_query, 
        f"{emoji} *إعدادات حظر {name}*",
        reply_markup=kb, parse_mode="Markdown"
    )

async def show_words_settings(update, context, gid, data):
    g = get_group(data, gid)
    s = lambda v: "✅ مفعّل" if v else "❌ معطّل"
    words = g.get("anti_words_list", [])
    words_text = "، ".join(words) if words else "لا يوجد كلمات محظورة"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🤬 حظر الكلمات: {s(g['anti_words'])}", callback_data=f"gtoggle_words_{gid}")],
        [InlineKeyboardButton(f"⚖️ العقوبة: {action_label(g['anti_words_action'])}", callback_data=f"gaction_words_{gid}")],
        [InlineKeyboardButton(f"🔢 عدد المخالفات: {g['anti_words_threshold']}", callback_data=f"gthreshold_words_{gid}")],
        [InlineKeyboardButton(f"⏱️ مدة الكتم: {g.get('anti_words_mute_duration', 60)} دقيقة", callback_data=f"gmute_dur_words_{gid}")],
        [InlineKeyboardButton("➕ إضافة كلمة", callback_data=f"gwords_add_{gid}"),
         InlineKeyboardButton("🗑️ حذف كلمة", callback_data=f"gwords_del_{gid}")],
        [InlineKeyboardButton("🔙 رجوع", callback_data=f"group_{gid}")],
    ])
    await safe_edit(update.callback_query, 
        f"🤬 *حظر الكلمات*\n\nالكلمات المحظورة:\n`{words_text}`",
        reply_markup=kb, parse_mode="Markdown"
    )

async def show_exceptions(update, context, gid, data):
    g = get_group(data, gid)
    users_text = "\n".join([f"• `{u}`" for u in g["exceptions_users"]]) or "لا يوجد"
    links_text = "\n".join([f"• `{l}`" for l in g["exceptions_links"]]) or "لا يوجد"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ إضافة مستخدم", callback_data=f"gexc_add_user_{gid}"),
         InlineKeyboardButton("🗑️ حذف مستخدم", callback_data=f"gexc_del_user_{gid}")],
        [InlineKeyboardButton("➕ إضافة رابط مسموح", callback_data=f"gexc_add_link_{gid}"),
         InlineKeyboardButton("🗑️ حذف رابط", callback_data=f"gexc_del_link_{gid}")],
        [InlineKeyboardButton("🔙 رجوع", callback_data=f"group_{gid}")],
    ])
    await safe_edit(update.callback_query, 
        f"👥 *الاستثناءات*\n\n👤 المستخدمون المستثنون:\n{users_text}\n\n🔗 الروابط المسموحة:\n{links_text}",
        reply_markup=kb, parse_mode="Markdown"
    )

# ==================== CALLBACKS ====================
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await _handle_callback(update, context)
    finally:
        await update.callback_query.answer()  # لو محدش رد، رد فاضي (ولو اترد قبل كده مش هيعمل حاجة)


async def _handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    cb = query.data
    user_id = query.from_user.id
    data = load()

    logger.info(f"=== CALLBACK: '{cb}' from user {user_id} ===")

    # ===== callbacks عامة للمستخدمين =====
    if cb == "noop":
        return
    if cb in ("admin_tg_tr", "admin_tg_nn") and is_admin(user_id, data):
        k = "translate_on" if cb == "admin_tg_tr" else "notify_new"
        data[k] = not data.get(k, True)
        save(data)
        await show_admin_home(update, context, data)
        return
    if cb == "send_suggestion":
        context.user_data["waiting"] = "user_suggestion"
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="cancel_suggestion")]])
        await query.edit_message_text("📝 *إرسال اقتراح أو شكوى*\n\nاكتب رسالتك:", reply_markup=kb, parse_mode="Markdown")
        return

    elif cb in ("cancel_suggestion", "home"):
        context.user_data.pop("waiting", None)
        welcome = data["welcome"]
        keyboard = []
        for btn in welcome["buttons"]:
            if btn.get("url"):
                keyboard.append([InlineKeyboardButton(btn["text"], url=fmt_url(btn["url"], context))])
        keyboard.extend(extra_user_buttons(data))
        keyboard.append([InlineKeyboardButton("📝 إرسال اقتراح أو شكوى", callback_data="send_suggestion")])
        await query.edit_message_text(fmt_text(welcome["text"], query.from_user), reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown", disable_web_page_preview=True)
        return

    # ===== تحقق من الأدمن =====
    if not is_admin(user_id, data):
        await query.answer("❌ مش مسموح!", show_alert=True)
        return

    # ===== الرئيسية =====
    if cb == "admin_home":
        await show_admin_home(update, context, data)

    # ===== الإحصائيات =====
    elif cb == "admin_stats":
        users = len(data.get("users", {}))
        groups = len(data.get("groups", {}))
        channels = len(data.get("channels", {}))
        banned = len(data.get("banned_users", []))
        sub_admins = len(data.get("sub_admins", []))
        msgs = data["stats"].get("messages", 0)
        bcast = data["stats"].get("broadcasts", 0)
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")]])
        await safe_edit(update.callback_query,
            f"📊 *الإحصائيات*\n\n👤 المستخدمون: `{users}`\n👥 المجموعات: `{groups}`\n📢 القنوات: `{channels}`\n🚫 المحظورون: `{banned}`\n👮 الأدمنز: `{sub_admins}`\n💬 الرسائل: `{msgs}`\n📣 البرودكاستات: `{bcast}`",
            reply_markup=kb, parse_mode="Markdown"
        )

    # ===== رسالة الترحيب في الخاص =====
    elif cb == "admin_welcome":
        welcome = data["welcome"]
        btns_text = "\n".join([f"• {b['text']} → {b.get('url','')}" for b in welcome["buttons"]]) or "لا يوجد"
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("✏️ تعديل النص", callback_data="welcome_edit_text")],
            [InlineKeyboardButton("➕ إضافة زر", callback_data="welcome_add_btn")],
            [InlineKeyboardButton("🗑️ حذف زر", callback_data="welcome_del_btn")],
            [InlineKeyboardButton("👁️ معاينة", callback_data="welcome_preview")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")],
        ])
        await query.edit_message_text(
            f"💬 *رسالة الترحيب في الخاص*\n\n📝 النص:\n`{welcome['text']}`\n\n🔘 الأزرار:\n{btns_text}",
            reply_markup=kb, parse_mode="Markdown"
        )

    elif cb == "welcome_preview":
        welcome = data["welcome"]
        kb_prev = build_kb(welcome["buttons"])
        await query.message.reply_text(welcome["text"], reply_markup=kb_prev, parse_mode="Markdown")
        await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_welcome")]]))

    elif cb == "welcome_edit_text":
        context.user_data["waiting"] = "welcome_text"
        await query.edit_message_text("✏️ ابعت النص الجديد:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="admin_welcome")]]))

    elif cb == "welcome_add_btn":
        context.user_data["waiting"] = "add_btn"
        await query.edit_message_text("➕ ابعت:\n`اسم الزر | الرابط`", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="admin_welcome")]]), parse_mode="Markdown")

    elif cb == "welcome_del_btn":
        buttons = data["welcome"]["buttons"]
        if not buttons:
            await query.answer("مفيش أزرار!", show_alert=True)
            return
        rows = [[InlineKeyboardButton(f"🗑️ {b['text']}", callback_data=f"delbtn_{i}")] for i, b in enumerate(buttons)]
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_welcome")])
        await query.edit_message_text("🗑️ اختار الزر:", reply_markup=InlineKeyboardMarkup(rows))

    elif cb.startswith("delbtn_"):
        idx = int(cb.split("_")[1])
        data["welcome"]["buttons"].pop(idx)
        save(data)
        await query.answer("✅ تم الحذف", show_alert=True)
        await show_admin_home(update, context, data)

    # ===== الردود التلقائية =====
    elif cb == "admin_replies":
        replies = data.get("auto_replies", {})
        text = "🤖 *الردود التلقائية*\n\n"
        text += "\n".join([f"• `{k}` ← {v}" for k, v in replies.items()]) if replies else "لا يوجد ردود"
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ إضافة رد", callback_data="reply_add")],
            [InlineKeyboardButton("🗑️ حذف رد", callback_data="reply_del")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")],
        ])
        await query.edit_message_text(text, reply_markup=kb, parse_mode="Markdown")

    elif cb == "reply_add":
        context.user_data["waiting"] = "add_reply"
        await query.edit_message_text("➕ ابعت:\n`الكلمة | الرد`", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="admin_replies")]]), parse_mode="Markdown")

    elif cb == "reply_del":
        replies = data.get("auto_replies", {})
        if not replies:
            await query.answer("مفيش ردود!", show_alert=True)
            return
        rows = [[InlineKeyboardButton(f"🗑️ {k}", callback_data=f"delreply_{k}")] for k in replies]
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_replies")])
        await query.edit_message_text("🗑️ اختار الرد:", reply_markup=InlineKeyboardMarkup(rows))

    elif cb.startswith("delreply_"):
        key = cb[9:]
        data["auto_replies"].pop(key, None)
        save(data)
        await query.answer(f"✅ تم الحذف", show_alert=True)
        await show_admin_home(update, context, data)

    # ===== إدارة القنوات =====
    elif cb == "admin_channels":
        await show_channels_list(update, context, data)

    elif cb.startswith("channel_") and not any(cb.startswith(x) for x in ["ctoggle_", "cedit_", "cpreview_", "cleave_", "cconfirm_"]):
        cid = cb[8:]
        await show_channel_settings(update, context, cid, data)

    elif cb.startswith("ctoggle_auto_"):
        cid = cb[13:]
        c = get_channel(data, cid)
        c["auto_button"] = not c["auto_button"]
        save(data)
        await query.answer(f"✅ الزرار التلقائي: {'مفعّل' if c['auto_button'] else 'معطّل'}", show_alert=True)
        await show_channel_settings(update, context, cid, data)

    elif cb.startswith("ctoggle_repost_"):
        cid = cb[15:]
        c = get_channel(data, cid)
        c["repost_forwards"] = not c.get("repost_forwards", False)
        save(data)
        status = "مفعّل ✅" if c["repost_forwards"] else "معطّل ❌"
        await query.answer(f"♻️ إعادة نشر الـ Forwards: {status}", show_alert=True)
        await show_channel_settings(update, context, cid, data)

    elif cb.startswith("cedit_link_"):
        cid = cb[11:]
        context.user_data["waiting"] = f"channel_link_{cid}"
        await safe_edit(update.callback_query,
            "✏️ ابعت رابط القناة:\nمثال: `https://t.me/yourchannel`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data=f"channel_{cid}")]]),
            parse_mode="Markdown"
        )

    elif cb.startswith("cedit_add_btn_"):
        cid = cb[14:]
        context.user_data["waiting"] = f"channel_add_btn_{cid}"
        await safe_edit(update.callback_query,
            "➕ ابعت الزر بالشكل ده:\n`اسم الزر | الرابط`\nمثال: `🌐 موقعنا | https://example.com`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data=f"channel_{cid}")]]),
            parse_mode="Markdown"
        )

    elif cb.startswith("cedit_del_btn_"):
        cid = cb[14:]
        c = get_channel(data, cid)
        btns = c.get("extra_buttons", [])
        if not btns:
            await query.answer("مفيش أزرار!", show_alert=True)
            return
        rows = [[InlineKeyboardButton(f"🗑️ {b['text']}", callback_data=f"cdelbtn_{i}_{cid}")] for i, b in enumerate(btns)]
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"channel_{cid}")])
        await safe_edit(update.callback_query, "🗑️ اختار الزر:", reply_markup=InlineKeyboardMarkup(rows))

    elif cb.startswith("cdelbtn_"):
        rest = cb[8:]
        idx_str, cid = rest.rsplit("_", 1)
        idx = int(idx_str)
        c = get_channel(data, cid)
        if idx < len(c.get("extra_buttons", [])):
            c["extra_buttons"].pop(idx)
            save(data)
        await query.answer("✅ تم الحذف", show_alert=True)
        await show_channel_settings(update, context, cid, data)

    elif cb.startswith("cpreview_"):
        cid = cb[9:]
        c = get_channel(data, cid)
        kb_btns = []
        if c.get("auto_button") and c.get("channel_link"):
            kb_btns.append([InlineKeyboardButton(f"📢 {c.get('title', 'القناة')}", url=c["channel_link"], api_kwargs={"style": "primary"})])
        for btn in c.get("extra_buttons", []):
            kb_btns.append([InlineKeyboardButton(btn["text"], url=btn["url"])])
        if kb_btns:
            await query.message.reply_text("👁️ معاينة الأزرار:", reply_markup=InlineKeyboardMarkup(kb_btns))
        else:
            await query.answer("مفيش أزرار للمعاينة!", show_alert=True)
        await safe_edit(update.callback_query, f"📢 *إعدادات قناة: {c.get('title', cid)}*",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"channel_{cid}")]]),
            parse_mode="Markdown")

    elif cb.startswith("ccopy_settings_"):
        # نسخ الإعدادات لقناة من قناة أخرى
        target_cid = cb[15:]
        channels = data.get("channels", {})
        other_channels = {cid: c for cid, c in channels.items() if cid != target_cid}
        if not other_channels:
            await query.answer("مفيش قنوات تانية عشان تنسخ منها!", show_alert=True)
            return
        rows = []
        for cid, c in other_channels.items():
            title = c.get("title", cid)
            rows.append([InlineKeyboardButton(
                f"📋 {title}",
                callback_data=f"ccopy_from_{cid}_to_{target_cid}"
            )])
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"channel_{target_cid}")])
        await safe_edit(update.callback_query,
            "📋 *نسخ الإعدادات*\n\nاختار القناة اللي عايز تنسخ منها:",
            reply_markup=InlineKeyboardMarkup(rows), parse_mode="Markdown")

    elif cb.startswith("ccopy_from_"):
        # تنفيذ النسخ للقنوات
        rest = cb[11:]
        parts = rest.split("_to_")
        if len(parts) != 2:
            await query.answer("خطأ!", show_alert=True)
            return
        from_cid, to_cid = parts[0], parts[1]
        src = data.get("channels", {}).get(from_cid)
        dst = data.get("channels", {}).get(to_cid)
        if not src or not dst:
            await query.answer("قناة مش موجودة!", show_alert=True)
            return
        keys_to_copy = [
            "auto_button", "extra_buttons", "repost_forwards"
        ]
        # channel_link مش بنسخها عشان كل قناة ليها رابطها الخاص
        for key in keys_to_copy:
            if key in src:
                dst[key] = src[key]
        save(data)
        src_title = src.get("title", from_cid)
        await query.answer(f"✅ تم نسخ الإعدادات من {src_title}", show_alert=True)
        await show_channel_settings(update, context, to_cid, data)

    elif cb.startswith("cleave_"):
        cid = cb[7:]
        c = get_channel(data, cid)
        title = c.get("title", cid)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ نعم، أخرج", callback_data=f"cconfirm_leave_{cid}")],
            [InlineKeyboardButton("❌ لا", callback_data=f"channel_{cid}")],
        ])
        await safe_edit(update.callback_query,
            f"⚠️ هل تريد إخراج البوت من قناة *{title}*؟",
            reply_markup=kb, parse_mode="Markdown")

    elif cb.startswith("cconfirm_leave_"):
        cid = cb[15:]
        c = get_channel(data, cid)
        title = c.get("title", cid)
        try:
            await context.bot.leave_chat(int(cid))
            if cid in data.get("channels", {}):
                del data["channels"][cid]
                save(data)
            await safe_edit(update.callback_query, f"✅ تم الخروج من قناة *{title}*",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_channels")]]),
                parse_mode="Markdown")
        except Exception as e:
            await safe_edit(update.callback_query, f"❌ فشل: {e}",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"channel_{cid}")]]),
                parse_mode="Markdown")

    # ===== إدارة المجموعات =====
    elif cb == "admin_groups":
        await show_groups_list(update, context, data)

    elif cb.startswith("group_") and not any(cb.startswith(x) for x in ["gs_", "gtoggle_", "gaction_", "gthreshold_", "gmute_dur_", "gedit_", "gpreview_", "gexc_", "gwords_"]):
        gid = cb[6:]
        await show_group_settings(update, context, gid, data)

    elif cb.startswith("gs_welcome_"):
        gid = cb[11:]
        await show_welcome_settings(update, context, gid, data)

    elif cb.startswith("gs_leave_"):
        gid = cb[9:]
        await show_leave_settings(update, context, gid, data)

    elif cb.startswith("gs_links_"):
        gid = cb[9:]
        await show_protection_settings(update, context, gid, data, "links")

    elif cb.startswith("gs_username_"):
        gid = cb[12:]
        await show_protection_settings(update, context, gid, data, "username")

    elif cb.startswith("gs_forward_"):
        gid = cb[11:]
        await show_protection_settings(update, context, gid, data, "forward")

    elif cb.startswith("gs_words_"):
        gid = cb[9:]
        await show_words_settings(update, context, gid, data)

    elif cb.startswith("gcpsel_"):
        src = cb[7:]
        groups = data.get("groups", {})
        st = groups.get(src, {}).get("title", src)
        rows = [[InlineKeyboardButton(f"➡️ {g.get('title', k)}", callback_data=f"gcpok_{src}_to_{k}")]
                for k, g in groups.items() if k != src]
        if len(rows) > 1:
            rows.append([InlineKeyboardButton("➡️ كل المجموعات التانية", callback_data=f"gcpok_{src}_to_all")])
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"group_{src}")])
        await safe_edit(update.callback_query,
            f"📤 *نسخ الإعدادات*\n\nهتنسخ إعدادات: *{st}*\nاختار الجروب اللي هياخد الإعدادات دي 👇\n\n"
            "⚠️ إعدادات الجروب اللي هتختاره هتتغير، والجروب ده مش هيتغير.",
            reply_markup=InlineKeyboardMarkup(rows), parse_mode="Markdown")

    elif cb.startswith("gcpok_"):
        src, dst = cb[6:].split("_to_")
        groups = data.get("groups", {})
        st = groups.get(src, {}).get("title", src)
        dt = "كل المجموعات التانية" if dst == "all" else groups.get(dst, {}).get("title", dst)
        await safe_edit(update.callback_query,
            f"⚠️ *تأكيد النسخ*\n\nمن: *{st}*\nإلى: *{dt}*\n\nإعدادات «{dt}» الحالية هتتشال وتتبدل بإعدادات «{st}». متأكد؟",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ أيوه انسخ", callback_data=f"gcopy_from_{src}_to_{dst}")],
                [InlineKeyboardButton("❌ لا", callback_data=f"group_{src}")]]), parse_mode="Markdown")

    elif cb.startswith("gcopy_settings_"):
        # نسخ الإعدادات لمجموعة من مجموعة أخرى
        target_gid = cb[15:]
        groups = data.get("groups", {})
        other_groups = {gid: g for gid, g in groups.items() if gid != target_gid}
        if not other_groups:
            await query.answer("مفيش مجموعات تانية عشان تنسخ منها!", show_alert=True)
            return
        rows = []
        for gid, g in other_groups.items():
            title = g.get("title", gid)
            rows.append([InlineKeyboardButton(
                f"📋 {title}",
                callback_data=f"gcopy_from_{gid}_to_{target_gid}"
            )])
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"group_{target_gid}")])
        await safe_edit(update.callback_query,
            "📋 *نسخ الإعدادات*\n\nاختار المجموعة اللي عايز تنسخ منها:",
            reply_markup=InlineKeyboardMarkup(rows), parse_mode="Markdown")

    elif cb.startswith("gcopy_from_"):
        # تنفيذ النسخ للمجموعات
        rest = cb[11:]  # gid_to_target_gid
        parts = rest.split("_to_")
        if len(parts) != 2:
            await query.answer("خطأ!", show_alert=True)
            return
        from_gid, to_gid = parts[0], parts[1]
        src = data.get("groups", {}).get(from_gid)
        targets = [k for k in data.get("groups", {}) if k != from_gid] if to_gid == "all" else [to_gid]
        dst = data.get("groups", {}).get(targets[0]) if targets else None
        if not src or not dst:
            await query.answer("مجموعة مش موجودة!", show_alert=True)
            return
        # الإعدادات اللي هتتنسخ (بدون violations وseen_members وleft_members)
        keys_to_copy = [
            "welcome_enabled", "welcome_text", "welcome_once", "welcome_buttons",
            "leave_enabled", "leave_text", "leave_once",
            "anti_links", "anti_links_action", "anti_links_threshold", "anti_links_mute_duration",
            "anti_username", "anti_username_action", "anti_username_threshold", "anti_username_mute_duration",
            "anti_forward", "anti_forward_action", "anti_forward_threshold", "anti_forward_mute_duration",
            "anti_words", "anti_words_list", "anti_words_action", "anti_words_threshold", "anti_words_mute_duration",
            "exceptions_users", "exceptions_links", "locks",
        ]
        import copy as _copy
        for t in targets:
            d_ = data["groups"].get(t)
            if d_ is None:
                continue
            for key in keys_to_copy + ["welcome_year_buttons"]:
                if key in src:
                    d_[key] = _copy.deepcopy(src[key])
        save(data)
        src_title = src.get("title", from_gid)
        dst_title = "كل المجموعات التانية" if to_gid == "all" else dst.get("title", to_gid)
        await safe_edit(update.callback_query,
            f"✅ *تم نسخ الإعدادات*\n\nمن: {src_title}\nإلى: {dst_title}\n\n"
            "اتنسخ: الترحيب، المغادرة، حظر الروابط واليوزر والفورورد والكلمات، الاستثناءات، والأقفال.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⚙️ إعدادات المجموعة", callback_data=f"group_{from_gid}")],
                                               [InlineKeyboardButton("🔙 المجموعات", callback_data="admin_groups")]]),
            parse_mode="Markdown")

    elif cb.startswith("gleave_group_"):
        gid = cb[13:]
        g = get_group(data, gid)
        title = g.get("title", gid)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ نعم، أخرج البوت", callback_data=f"gconfirm_leave_{gid}")],
            [InlineKeyboardButton("❌ لا، ارجع", callback_data=f"group_{gid}")],
        ])
        await safe_edit(update.callback_query,
            f"⚠️ *تأكيد الخروج*\n\nهل تريد إخراج البوت من مجموعة *{title}*؟",
            reply_markup=kb, parse_mode="Markdown")

    elif cb.startswith("gconfirm_leave_"):
        gid = cb[15:]
        g = get_group(data, gid)
        title = g.get("title", gid)
        try:
            await context.bot.leave_chat(int(gid))
            # حذف المجموعة من الداتا
            if gid in data.get("groups", {}):
                del data["groups"][gid]
                save(data)
            await safe_edit(update.callback_query,
                f"✅ تم إخراج البوت من مجموعة *{title}*",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_groups")]]),
                parse_mode="Markdown")
        except Exception as e:
            await safe_edit(update.callback_query,
                f"❌ فشل الخروج: {str(e)}",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"group_{gid}")]]),
                parse_mode="Markdown")

    elif cb.startswith("gs_exceptions_"):
        gid = cb[14:]
        await show_exceptions(update, context, gid, data)

    # ===== تبديل إعدادات المجموعة =====
    elif cb.startswith("gtoggle_"):
        parts = cb[8:].rsplit("_", 1)
        setting, gid = parts[0], parts[1]
        g = get_group(data, gid)
        key_map = {"welcome": "welcome_enabled", "leave": "leave_enabled", "links": "anti_links", "username": "anti_username", "forward": "anti_forward"}
        if setting in key_map:
            g[key_map[setting]] = not g[key_map[setting]]
            save(data)
            await query.answer("✅ تم التعديل", show_alert=True)
            # رجوع للإعداد الصح
            if setting in ["welcome"]:
                await show_welcome_settings(update, context, gid, data)
            elif setting in ["leave"]:
                await show_leave_settings(update, context, gid, data)
            else:
                ptype = {"links": "links", "username": "username", "forward": "forward"}[setting]
                await show_protection_settings(update, context, gid, data, ptype)

        elif setting == "welcome_once":
            g["welcome_once"] = not g["welcome_once"]
            save(data)
            await query.answer("✅ تم التعديل", show_alert=True)
            await show_welcome_settings(update, context, gid, data)

        elif setting == "leave_once":
            g["leave_once"] = not g["leave_once"]
            save(data)
            await query.answer("✅ تم التعديل", show_alert=True)
            await show_leave_settings(update, context, gid, data)

        elif setting == "words":
            g["anti_words"] = not g["anti_words"]
            save(data)
            await query.answer("✅ تم التعديل", show_alert=True)
            await show_words_settings(update, context, gid, data)

    # ===== تعديل العقوبة =====
    elif cb.startswith("gaction_"):
        rest = cb[8:]
        ptype, gid = rest.rsplit("_", 1)
        g = get_group(data, gid)
        key = {"links": "anti_links", "username": "anti_username", "forward": "anti_forward", "words": "anti_words"}[ptype]
        actions = ["delete", "mute", "ban"]
        current = g[f"{key}_action"]
        next_action = actions[(actions.index(current) + 1) % len(actions)]
        g[f"{key}_action"] = next_action
        save(data)
        await query.answer(f"✅ العقوبة: {action_label(next_action)}", show_alert=True)
        if ptype == "words":
            await show_words_settings(update, context, gid, data)
        else:
            await show_protection_settings(update, context, gid, data, ptype)

    # ===== تعديل عدد المخالفات =====
    elif cb.startswith("gthreshold_"):
        rest = cb[11:]
        ptype, gid = rest.rsplit("_", 1)
        g = get_group(data, gid)
        key = {"links": "anti_links", "username": "anti_username", "forward": "anti_forward", "words": "anti_words"}[ptype]
        current = g[f"{key}_threshold"]
        next_val = (current % 5) + 1
        g[f"{key}_threshold"] = next_val
        save(data)
        await query.answer(f"✅ الحد: {next_val} مخالفة", show_alert=True)
        if ptype == "words":
            await show_words_settings(update, context, gid, data)
        else:
            await show_protection_settings(update, context, gid, data, ptype)

    # ===== تعديل مدة الكتم =====
    elif cb.startswith("gmute_dur_"):
        rest = cb[10:]
        ptype, gid = rest.rsplit("_", 1)
        g = get_group(data, gid)
        key = f"{'anti_links' if ptype=='links' else 'anti_username' if ptype=='username' else 'anti_forward'}_mute_duration"
        options = [5, 10, 30, 60, 120, 1440]
        current = g.get(key, 60)
        next_val = options[(options.index(current) + 1) % len(options)] if current in options else 60
        g[key] = next_val
        save(data)
        await query.answer(f"✅ مدة الكتم: {next_val} دقيقة", show_alert=True)
        if ptype == "words":
            await show_words_settings(update, context, gid, data)
        else:
            await show_protection_settings(update, context, gid, data, ptype)

    # ===== تعديل نص الترحيب/المغادرة =====
    elif cb.startswith("gedit_welcome_text_"):
        gid = cb[19:]
        context.user_data["waiting"] = f"group_welcome_text_{gid}"
        await query.edit_message_text("✏️ ابعت نص الترحيب الجديد:\n\n`{name}` = اسم العضو\n`{group}` = اسم المجموعة",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data=f"gs_welcome_{gid}")]]), parse_mode="Markdown")

    elif cb.startswith("gedit_leave_text_"):
        gid = cb[17:]
        context.user_data["waiting"] = f"group_leave_text_{gid}"
        await query.edit_message_text("✏️ ابعت نص المغادرة الجديد:",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data=f"gs_leave_{gid}")]]))

    elif cb.startswith("gedit_welcome_btn_"):
        gid = cb[18:]
        context.user_data["waiting"] = f"group_welcome_btn_{gid}"
        await query.edit_message_text("➕ ابعت:\n`اسم الزر | الرابط`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data=f"gs_welcome_{gid}")]]), parse_mode="Markdown")

    elif cb.startswith("gwords_add_"):
        gid = cb[11:]
        context.user_data["waiting"] = f"words_add_{gid}"
        await query.edit_message_text(
            "➕ *إضافة كلمة محظورة*\n\nابعت الكلمة أو الكلمات (كل كلمة في سطر):",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data=f"gs_words_{gid}")]]),
            parse_mode="Markdown"
        )

    elif cb.startswith("gwords_del_"):
        gid = cb[11:]
        g = get_group(data, gid)
        words = g.get("anti_words_list", [])
        if not words:
            await query.answer("مفيش كلمات محظورة!", show_alert=True)
            return
        rows = [[InlineKeyboardButton(f"🗑️ {w}", callback_data=f"gwords_delw_{i}_{gid}")] for i, w in enumerate(words)]
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_words_{gid}")])
        await query.edit_message_text("🗑️ اختار الكلمة اللي عايز تحذفها:", reply_markup=InlineKeyboardMarkup(rows))

    elif cb.startswith("gwords_delw_"):
        rest = cb[12:]
        idx_str, gid = rest.rsplit("_", 1)
        idx = int(idx_str)
        g = get_group(data, gid)
        if idx < len(g["anti_words_list"]):
            removed = g["anti_words_list"].pop(idx)
            save(data)
            await query.answer(f"✅ تم حذف: {removed}", show_alert=True)
        await show_words_settings(update, context, gid, data)

    elif cb.startswith("gpreview_welcome_"):
        gid = cb[17:]
        g = get_group(data, gid)
        kb_prev = build_kb(g.get("welcome_buttons", []))
        await query.message.reply_text(g["welcome_text"], reply_markup=kb_prev)
        await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_welcome_{gid}")]]))

    # ===== الاستثناءات =====
    elif cb.startswith("gexc_add_user_"):
        gid = cb[14:]
        context.user_data["waiting"] = f"exc_add_user_{gid}"
        await query.edit_message_text("➕ ابعت الـ ID بتاع المستخدم المستثنى:",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data=f"gs_exceptions_{gid}")]]))

    elif cb.startswith("gexc_del_user_"):
        gid = cb[14:]
        g = get_group(data, gid)
        users = g["exceptions_users"]
        if not users:
            await query.answer("مفيش مستخدمين!", show_alert=True)
            return
        rows = [[InlineKeyboardButton(f"🗑️ {u}", callback_data=f"gexc_deluid_{u}_{gid}")] for u in users]
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_exceptions_{gid}")])
        await query.edit_message_text("🗑️ اختار المستخدم:", reply_markup=InlineKeyboardMarkup(rows))

    elif cb.startswith("gexc_deluid_"):
        rest = cb[12:]
        uid, gid = rest.rsplit("_", 1)
        g = get_group(data, gid)
        if uid in g["exceptions_users"]:
            g["exceptions_users"].remove(uid)
            save(data)
        await query.answer("✅ تم الحذف", show_alert=True)
        await show_exceptions(update, context, gid, data)

    elif cb.startswith("gexc_add_link_"):
        gid = cb[14:]
        context.user_data["waiting"] = f"exc_add_link_{gid}"
        await query.edit_message_text("➕ ابعت الرابط المسموح (مثال: t.me/channel):",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data=f"gs_exceptions_{gid}")]]))

    elif cb.startswith("gexc_del_link_"):
        gid = cb[14:]
        g = get_group(data, gid)
        links = g["exceptions_links"]
        if not links:
            await query.answer("مفيش روابط!", show_alert=True)
            return
        rows = [[InlineKeyboardButton(f"🗑️ {l}", callback_data=f"gexc_dellink_{i}_{gid}")] for i, l in enumerate(links)]
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_exceptions_{gid}")])
        await query.edit_message_text("🗑️ اختار الرابط:", reply_markup=InlineKeyboardMarkup(rows))

    elif cb.startswith("gexc_dellink_"):
        rest = cb[13:]
        idx_str, gid = rest.rsplit("_", 1)
        idx = int(idx_str)
        g = get_group(data, gid)
        if idx < len(g["exceptions_links"]):
            g["exceptions_links"].pop(idx)
            save(data)
        await query.answer("✅ تم الحذف", show_alert=True)
        await show_exceptions(update, context, gid, data)

    # ===== برودكاست =====
    elif cb == "admin_broadcast_menu":
        import broadcast
        return await broadcast.start(query, context)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("👤 للأشخاص بس", callback_data="bcast_users")],
            [InlineKeyboardButton("👥 للمجموعات بس", callback_data="bcast_groups")],
            [InlineKeyboardButton("📢 للكل (أشخاص + مجموعات)", callback_data="bcast_all")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")],
        ])
        await query.edit_message_text("📢 *برودكاست*\n\nاختار:", reply_markup=kb, parse_mode="Markdown")

    elif cb in ["bcast_users", "bcast_groups", "bcast_all"]:
        context.user_data["waiting"] = f"broadcast_{cb.split('_')[1]}"
        target = {"bcast_users": "الأشخاص", "bcast_groups": "المجموعات", "bcast_all": "الكل"}[cb]
        await query.edit_message_text(f"📢 ابعت الرسالة لـ {target}:",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="admin_broadcast_menu")]]))

    # ===== المحظورون =====
    elif cb == "admin_banned":
        banned = data.get("banned_users", [])
        text = "🚫 *المحظورون*\n\n" + ("\n".join([f"• `{u}`" for u in banned]) if banned else "لا يوجد")
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🚫 حظر مستخدم", callback_data="ban_user")],
            [InlineKeyboardButton("✅ رفع حظر", callback_data="unban_user")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")],
        ])
        await query.edit_message_text(text, reply_markup=kb, parse_mode="Markdown")

    elif cb == "ban_user":
        context.user_data["waiting"] = "ban_user"
        await query.edit_message_text("🚫 ابعت الـ ID:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="admin_banned")]]))

    elif cb == "unban_user":
        context.user_data["waiting"] = "unban_user"
        await query.edit_message_text("✅ ابعت الـ ID:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="admin_banned")]]))

    # ===== الأدمنز =====
    elif cb == "admin_admins":
        if not is_owner(user_id):
            await query.answer("❌ للأدمن الرئيسي فقط!", show_alert=True)
            return
        sub_admins = data.get("sub_admins", [])
        text = "👮 *الأدمنز*\n\n" + ("\n".join([f"• `{u}`" for u in sub_admins]) if sub_admins else "لا يوجد")
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ إضافة أدمن", callback_data="add_admin")],
            [InlineKeyboardButton("🗑️ حذف أدمن", callback_data="del_admin")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")],
        ])
        await query.edit_message_text(text, reply_markup=kb, parse_mode="Markdown")

    elif cb == "add_admin":
        if not is_owner(user_id):
            await query.answer("❌ للأدمن الرئيسي فقط!", show_alert=True)
            return
        context.user_data["waiting"] = "add_admin"
        await query.edit_message_text("➕ ابعت الـ ID:", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("❌ إلغاء", callback_data="admin_admins")]]))

    elif cb == "del_admin":
        if not is_owner(user_id):
            await query.answer("❌ للأدمن الرئيسي فقط!", show_alert=True)
            return
        sub_admins = data.get("sub_admins", [])
        if not sub_admins:
            await query.answer("مفيش أدمنز!", show_alert=True)
            return
        rows = [[InlineKeyboardButton(f"🗑️ {u}", callback_data=f"deladmin_{u}")] for u in sub_admins]
        rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_admins")])
        await query.edit_message_text("🗑️ اختار:", reply_markup=InlineKeyboardMarkup(rows))

    elif cb.startswith("deladmin_"):
        if not is_owner(user_id):
            await query.answer("❌ للأدمن الرئيسي فقط!", show_alert=True)
            return
        uid = cb[9:]
        if uid in data.get("sub_admins", []):
            data["sub_admins"].remove(uid)
            save(data)
        await query.answer("✅ تم الحذف", show_alert=True)
        await show_admin_home(update, context, data)

    # ===== تبديل انضمام المجموعات =====
    elif cb == "admin_toggle_groups":
        data["allow_groups"] = not data.get("allow_groups", True)
        save(data)
        status = "مفعّل ✅" if data["allow_groups"] else "معطّل ❌"
        await query.answer(f"الانضمام: {status}", show_alert=True)
        await show_admin_home(update, context, data)

# ==================== MESSAGES (PRIVATE) ====================

async def _parallel_send(ids, send_one, per_second=25):
    """إرسال بالتوازي (حوالي 25 رسالة في الثانية = حد تيليجرام) من غير ما يعطل البوت"""
    import asyncio
    ok = bad = 0
    ids = list(ids)
    for i in range(0, len(ids), per_second):
        chunk = ids[i:i + per_second]
        res = await asyncio.gather(*(send_one(int(c)) for c in chunk), return_exceptions=True)
        for c, r in zip(chunk, res):
            if isinstance(r, Exception):
                logger.warning(f"Broadcast failed to {c}: {r}")
                bad += 1
            else:
                ok += 1
        if i + per_second < len(ids):
            await asyncio.sleep(1)
    return ok, bad

async def handle_private_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    msg = update.message
    if not msg or not user:
        return
    text = msg.text or ""
    data = load()
    waiting = context.user_data.get("waiting", "")

    # ===== مراجعة الكتب: #src لينك ← بعده ملف ← كارت مراجعة =====
    if is_admin(user.id, data) and not waiting:
        import libreview
        if text.startswith("#src") and libreview.on_src_text(data, text):
            save(data)
            return
        if msg.document and (data.get("lib_review") or {}).get("last_src"):
            busy = libreview.open_card(data)
            rid = libreview.on_file(data, msg)
            if rid:
                save(data)
                try:
                    await msg.delete()
                except Exception:
                    pass
                if not busy:
                    await libreview.show_next(context, msg.chat_id, data)
                return
    if is_admin(user.id, data) and waiting.startswith("lrv_subj:"):
        import libreview
        await libreview.handle_input(update, context, data, waiting)
        return

    # ===== استيراد ملفات المكتبة بالتحويل (الأدمن يحوّل رسالة الكتاب من القناة للبوت) =====
    if is_admin(user.id, data) and not waiting and getattr(msg, "forward_origin", None):
        import library
        hits, where = library.import_forward(data, msg)
        if hits:
            save(data)
            left = len(library.pending_links(data))
            await msg.reply_text(f"✅ اتحفظ الملف ({hits} مكان): " + "، ".join(where[:5]) +
                                 f"\n📌 فاضل {left} ملف لسه بروابط")
            return

    # ===== جداول محوّلة من قناة flawcuchannel =====
    if is_admin(user.id, data) and not waiting and msg.photo and getattr(msg, "forward_origin", None):
        import answers
        r = answers.import_channel_table(data, msg)
        if r:
            save(data)
            await msg.reply_text(r)
            return

    # ===== رفع صور الجداول (كابشن: جدول 2 ب) =====
    if is_admin(user.id, data) and not waiting and msg.photo and (msg.caption or "").startswith("جدول"):
        import answers
        r = answers.import_table_photo(data, msg)
        if r:
            save(data)
            await msg.reply_text(r)
            return

    # ===== مدخلات الردود الذكية =====
    if is_admin(user.id, data) and waiting.startswith("ans_"):
        import answers
        await answers.handle_input(update, context, data, waiting)
        return

    # ===== مدخلات الاشتراك الإجباري =====
    if is_admin(user.id, data) and waiting.startswith("fs_"):
        import forcesub
        await forcesub.handle_input(update, context, data, waiting)
        return

    # ===== مدخلات المكتبة =====
    if is_admin(user.id, data) and waiting.startswith("lib_"):
        import library
        await library.handle_input(update, context, data, waiting)
        return

    # ===== برودكاست موجّه (forward) =====
    if is_admin(user.id, data) and waiting.startswith("broadcast_fwd_"):
        context.user_data.pop("waiting")
        target = waiting[len("broadcast_fwd_"):]
        targets_list = []
        if target in ["users", "all"]:
            targets_list += list(data.get("users", {}).keys())
        if target in ["groups", "all"]:
            _chs = data.get("channels", {})
            targets_list += [g for g in data.get("groups", {}).keys() if g not in _chs]
        if target == "channels":
            targets_list += list(data.get("channels", {}).keys())
        targets_list = list(dict.fromkeys(targets_list))
        if not targets_list:
            await msg.reply_text("⚠️ مفيش جهات للإرسال!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")]]))
            return
        await msg.reply_text(f"⏳ جاري الإرسال لـ {len(targets_list)} جهة...")
        sent = failed = 0

        # بناء header للمصدر الأصلي
        origin = getattr(msg, "forward_origin", None)
        fwd_header = ""
        if origin:
            orig_channel = getattr(origin, "chat", None)
            orig_user = getattr(origin, "sender_user", None)
            orig_name = getattr(origin, "sender_user_name", None)
            if orig_channel:
                ch_title = getattr(orig_channel, "title", "")
                ch_username = getattr(orig_channel, "username", "")
                if ch_username:
                    fwd_header = "📢 Forwarded from [" + ch_title + "](https://t.me/" + ch_username + ")\n\n"
                else:
                    fwd_header = "📢 Forwarded from " + ch_title + "\n\n"
            elif orig_user:
                name = orig_user.full_name
                uid = orig_user.id
                fwd_header = "👤 Forwarded from [" + name + "](tg://user?id=" + str(uid) + ")\n\n"
            elif orig_name:
                fwd_header = "👤 Forwarded from " + orig_name + "\n\n"

        async def _send_one(chat_id):
            if fwd_header and msg.text:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=fwd_header + msg.text,
                    parse_mode="Markdown"
                )
            elif fwd_header and (msg.photo or msg.video or msg.document):
                await context.bot.copy_message(
                    chat_id=chat_id,
                    from_chat_id=msg.chat_id,
                    message_id=msg.message_id,
                    caption=fwd_header + (msg.caption or ""),
                    parse_mode="Markdown"
                )
            else:
                await context.bot.forward_message(
                    chat_id=chat_id,
                    from_chat_id=msg.chat_id,
                    message_id=msg.message_id
                )
        sent, failed = await _parallel_send(targets_list, _send_one)

        data["stats"]["broadcasts"] = data["stats"].get("broadcasts", 0) + 1
        save(data)
        await msg.reply_text(
            f"↩️ *تم البرودكاست الموجّه!*\n\n✅ أُرسل: `{sent}`\n❌ فشل: `{failed}`",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")]]),
            parse_mode="Markdown"
        )
        return

    # اقتراح/شكوى
    if waiting == "user_suggestion":
        context.user_data.pop("waiting", None)
        name = user.full_name
        username = f"@{user.username}" if user.username else "بدون يوزر"
        import html as _h
        admin_msg = (f"📩 <b>اقتراح/شكوى جديدة</b>\n\n👤 <a href=\"tg://user?id={user.id}\">{_h.escape(name)}</a>\n"
                     f"🆔 <code>{user.id}</code>\n📛 {_h.escape(username)}\n\n💬 <b>الرسالة:</b>\n{_h.escape(text or '(وسائط)')}")
        for rid in [ADMIN_ID] + [int(x) for x in data.get("sub_admins", [])]:
            try:
                await context.bot.send_message(rid, admin_msg, parse_mode="HTML")
                if not text:
                    await msg.copy(rid)
            except Exception as e:
                logger.warning(f"suggestion send failed to {rid}: {e}")
        await update.message.reply_text("✅ تم إرسال رسالتك للإدارة، شكراً!")
        return

    if is_admin(user.id, data) and waiting:
        context.user_data.pop("waiting")

        if waiting == "welcome_text":
            data["welcome"]["text"] = text
            save(data)
            await update.message.reply_text("✅ تم!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_welcome")]]))

        elif waiting == "add_btn":
            if "|" in text:
                parts = text.split("|", 1)
                data["welcome"]["buttons"].append({"text": parts[0].strip(), "url": parts[1].strip()})
                save(data)
                await update.message.reply_text("✅ تم إضافة الزر!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_welcome")]]))
            else:
                context.user_data["waiting"] = waiting
                await update.message.reply_text("⚠️ الشكل غلط! `اسم الزر | الرابط`", parse_mode="Markdown")

        elif waiting == "add_reply":
            if "|" in text:
                parts = text.split("|", 1)
                data["auto_replies"][parts[0].strip()] = parts[1].strip()
                save(data)
                await update.message.reply_text("✅ تم إضافة الرد!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_replies")]]))
            else:
                context.user_data["waiting"] = waiting
                await update.message.reply_text("⚠️ الشكل غلط! `الكلمة | الرد`", parse_mode="Markdown")

        elif waiting.startswith("broadcast_"):
            target = waiting[len("broadcast_"):]  # users/groups/channels/all
            msg = update.message
            sent = failed = 0
            targets_list = []
            if target in ["users", "all"]:
                targets_list += list(data.get("users", {}).keys())
            if target in ["groups", "all"]:
                _chs = data.get("channels", {})
                targets_list += [g for g in data.get("groups", {}).keys() if g not in _chs]
            if target == "channels":
                targets_list += list(data.get("channels", {}).keys())
            targets_list = list(dict.fromkeys(targets_list))

            if not targets_list:
                await update.message.reply_text("⚠️ مفيش جهات للإرسال!",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")]]))
                return

            await update.message.reply_text(f"⏳ جاري الإرسال لـ {len(targets_list)} جهة...")

            async def _send_one(chat_id):
                # copy_message بيبعت الرسالة كما هي (نص/صورة/فيديو/إلخ) بدون "Forwarded from"
                await context.bot.copy_message(
                    chat_id=chat_id,
                    from_chat_id=msg.chat_id,
                    message_id=msg.message_id
                )
            sent, failed = await _parallel_send(targets_list, _send_one)

            data["stats"]["broadcasts"] = data["stats"].get("broadcasts", 0) + 1
            save(data)
            await update.message.reply_text(f"📢 تم!\n✅ أُرسل: `{sent}`\n❌ فشل: `{failed}`",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_home")]]), parse_mode="Markdown")

        elif waiting == "ban_user":
            uid = text.strip()
            if uid not in data["banned_users"]:
                data["banned_users"].append(uid)
                save(data)
            await update.message.reply_text(f"✅ تم حظر: `{uid}`", parse_mode="Markdown")

        elif waiting == "unban_user":
            uid = text.strip()
            if uid in data["banned_users"]:
                data["banned_users"].remove(uid)
                save(data)
            await update.message.reply_text(f"✅ تم رفع الحظر: `{uid}`", parse_mode="Markdown")

        elif waiting == "add_admin":
            if not is_owner(user.id):
                return
            uid = text.strip()
            if "sub_admins" not in data:
                data["sub_admins"] = []
            if uid not in data["sub_admins"]:
                data["sub_admins"].append(uid)
                save(data)
                try:
                    await context.bot.send_message(int(uid), "🎉 تم تعيينك أدمن! اضغط /start")
                except:
                    pass
            await update.message.reply_text(f"✅ تم إضافة أدمن: `{uid}`",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_admins")]]), parse_mode="Markdown")

        # إعدادات المجموعات
        elif waiting.startswith("group_welcome_text_"):
            gid = waiting[19:]
            g = get_group(data, gid)
            g["welcome_text"] = text
            save(data)
            await update.message.reply_text("✅ تم تعديل نص الترحيب!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_welcome_{gid}")]]))

        elif waiting.startswith("group_leave_text_"):
            gid = waiting[17:]
            g = get_group(data, gid)
            g["leave_text"] = text
            save(data)
            await update.message.reply_text("✅ تم تعديل نص المغادرة!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_leave_{gid}")]]))

        elif waiting.startswith("group_welcome_btn_"):
            gid = waiting[18:]
            if "|" in text:
                parts = text.split("|", 1)
                g = get_group(data, gid)
                g["welcome_buttons"].append({"text": parts[0].strip(), "url": parts[1].strip()})
                save(data)
                await update.message.reply_text("✅ تم إضافة الزر!",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_welcome_{gid}")]]))
            else:
                context.user_data["waiting"] = waiting
                await update.message.reply_text("⚠️ الشكل غلط! `اسم الزر | الرابط`", parse_mode="Markdown")

        elif waiting.startswith("exc_add_user_"):
            gid = waiting[13:]
            uid = text.strip()
            g = get_group(data, gid)
            if uid not in g["exceptions_users"]:
                g["exceptions_users"].append(uid)
                save(data)
            await update.message.reply_text(f"✅ تم إضافة الاستثناء: `{uid}`",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_exceptions_{gid}")]]), parse_mode="Markdown")

        elif waiting.startswith("exc_add_link_"):
            gid = waiting[13:]
            g = get_group(data, gid)
            if text not in g["exceptions_links"]:
                g["exceptions_links"].append(text.strip())
                save(data)
            await update.message.reply_text(f"✅ تم إضافة الرابط المسموح!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_exceptions_{gid}")]]))

        elif waiting.startswith("words_add_"):
            gid = waiting[10:]
            g = get_group(data, gid)
            new_words = [w.strip().lower() for w in text.split("\n") if w.strip()]
            added = []
            for w in new_words:
                if w not in g["anti_words_list"]:
                    g["anti_words_list"].append(w)
                    added.append(w)
            save(data)
            await update.message.reply_text(
                f"✅ تم إضافة {len(added)} كلمة محظورة:\n" + "، ".join(added),
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"gs_words_{gid}")]]),
                parse_mode="Markdown"
            )

        # ===== القنوات =====
        elif waiting.startswith("channel_link_"):
            cid = waiting[13:]
            c = get_channel(data, cid)
            c["channel_link"] = text.strip()
            save(data)
            await update.message.reply_text("✅ تم تحديث رابط القناة!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"channel_{cid}")]]))

        elif waiting.startswith("channel_add_btn_"):
            cid = waiting[16:]
            if "|" in text:
                parts = text.split("|", 1)
                c = get_channel(data, cid)
                c.setdefault("extra_buttons", []).append({"text": parts[0].strip(), "url": parts[1].strip()})
                save(data)
                await update.message.reply_text(f"✅ تم إضافة الزر: *{parts[0].strip()}*",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"channel_{cid}")]]),
                    parse_mode="Markdown")
            else:
                context.user_data["waiting"] = waiting
                await update.message.reply_text("⚠️ الشكل غلط! استخدم:\n`اسم الزر | الرابط`", parse_mode="Markdown")
        return


    if is_banned(user.id, data):
        return

    import extras
    if extras.register(user, data):
        save(data)
        await extras.notify_new_user(context, user, data)
    data["stats"]["messages"] = data["stats"].get("messages", 0) + 1

    save(data)
    welcome = data["welcome"]
    keyboard = []
    if data.get("app_url"):
        from telegram import WebAppInfo
        keyboard.append([InlineKeyboardButton("📱 افتح تطبيق الكلية", web_app=WebAppInfo(data["app_url"]), api_kwargs={"style": "success"})])
    for btn in welcome["buttons"]:
        if btn.get("url"):
            keyboard.append([InlineKeyboardButton(btn["text"], url=fmt_url(btn["url"], context))])
    keyboard.extend(extra_user_buttons(data))
    keyboard.append([InlineKeyboardButton("📝 إرسال اقتراح أو شكوى", callback_data="send_suggestion")])
    await update.message.reply_text(fmt_text(welcome["text"], update.effective_user), reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown", disable_web_page_preview=True)

# ==================== GROUP PROTECTION ====================
async def handle_group_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg:
        return
    chat = update.effective_chat
    user = update.effective_user
    if not user:
        return

    logger.info(f"Group msg from {user.id} in {chat.id}: {msg.text[:30] if msg.text else 'no text'}")

    data = load()
    gid = str(chat.id)
    g = get_group(data, gid)
    # تسجيل عنوان المجموعة دايماً
    if g.get("title") != chat.title:
        g["title"] = chat.title or gid
        save(data)

    # الأدمنز مستثنون (من كاش سريع بدل سؤال تيليجرام مع كل رسالة)
    import groupx
    if await groupx.is_group_admin(context.bot, chat.id, user.id, data):
        return

    # المستخدمون المستثنون
    if str(user.id) in g.get("exceptions_users", []):
        return

    uid = str(user.id)
    if uid not in g.get("violations", {}):
        g["violations"][uid] = {"links": 0, "username": 0, "forward": 0}

    deleted = False

    # فحص الروابط
    logger.info(f"anti_links={g['anti_links']}, text={bool(msg.text)}")
    if g["anti_links"] and msg.text:
        exc_links = g.get("exceptions_links", [])
        _ours = our_usernames(data)
        link_pattern = r'(https?://|t\.me/|www\.)[^\s]+'
        links_found = re.findall(link_pattern, msg.text, re.IGNORECASE)
        logger.info(f"Links found: {links_found}")
        has_forbidden_link = False
        for lf in re.finditer(link_pattern, msg.text, re.IGNORECASE):
            url = lf.group()
            if not any(exc in url for exc in exc_links) and not is_our_link(url, _ours):
                has_forbidden_link = True
                break
        logger.info(f"has_forbidden_link={has_forbidden_link}")
        if has_forbidden_link:
            g["violations"][uid]["links"] += 1
            if g["violations"][uid]["links"] >= g["anti_links_threshold"]:
                g["violations"][uid]["links"] = 0
                await apply_action(context, chat, user, msg, g["anti_links_action"], g.get("anti_links_mute_duration", 60))
            else:
                try:
                    await msg.delete()
                except:
                    pass
            deleted = True

    # فحص اليوزر نيم
    if not deleted and g["anti_username"] and msg.text:
        _ours = our_usernames(data)
        if any(u.lower() not in _ours for u in re.findall(r'@(\w+)', msg.text)):
            g["violations"][uid]["username"] += 1
            if g["violations"][uid]["username"] >= g["anti_username_threshold"]:
                g["violations"][uid]["username"] = 0
                await apply_action(context, chat, user, msg, g["anti_username_action"], g.get("anti_username_mute_duration", 60))
            else:
                try:
                    await msg.delete()
                except:
                    pass
            deleted = True

    # فحص الكلمات المحظورة
    if not deleted and g.get("anti_words") and msg.text:
        words_list = g.get("anti_words_list", [])
        msg_lower = msg.text.lower()
        found_word = any(word in msg_lower for word in words_list)
        if found_word:
            g["violations"][uid]["words"] = g["violations"][uid].get("words", 0) + 1
            if g["violations"][uid]["words"] >= g.get("anti_words_threshold", 1):
                g["violations"][uid]["words"] = 0
                await apply_action(context, chat, user, msg, g.get("anti_words_action", "delete"), g.get("anti_words_mute_duration", 60))
            else:
                try:
                    await msg.delete()
                except:
                    pass
            deleted = True

    # فحص الفورورد
    if not deleted and g["anti_forward"] and msg.forward_origin and not is_our_forward(msg, data):
        g["violations"][uid]["forward"] += 1
        if g["violations"][uid]["forward"] >= g["anti_forward_threshold"]:
            g["violations"][uid]["forward"] = 0
            await apply_action(context, chat, user, msg, g["anti_forward_action"], g.get("anti_forward_mute_duration", 60))
        else:
            try:
                await msg.delete()
            except:
                pass

    save(data)

async def apply_action(context, chat, user, msg, action, mute_duration=60):
    try:
        await msg.delete()
    except:
        pass
    if action == "delete":
        pass
    elif action == "mute":
        until = datetime.now() + timedelta(minutes=mute_duration)
        try:
            await context.bot.restrict_chat_member(
                chat.id, user.id,
                ChatPermissions(can_send_messages=False),
                until_date=until
            )
            await context.bot.send_message(chat.id, f"🔇 [{user.first_name}](tg://user?id={user.id}) تم كتمه لمدة {mute_duration} دقيقة.", parse_mode="Markdown")
        except:
            pass
    elif action == "ban":
        try:
            await context.bot.ban_chat_member(chat.id, user.id)
            await context.bot.send_message(chat.id, f"🚫 [{user.first_name}](tg://user?id={user.id}) تم حظره.", parse_mode="Markdown")
        except:
            pass

# ==================== WELCOME / LEAVE ====================
async def handle_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = update.chat_member
    if not result:
        return
    chat = result.chat
    if chat.type in ("channel", "private"):  # القنوات والخاص مش مجموعات
        return
    data = load()
    gid = str(chat.id)
    g = get_group(data, gid)
    g["title"] = chat.title or gid

    old_status = result.old_chat_member.status
    new_status = result.new_chat_member.status
    user = result.new_chat_member.user

    # عضو جديد انضم
    if old_status in ["left", "kicked"] and new_status == "member":
        if not data.get("allow_groups", True):
            return
        if g["welcome_enabled"]:
            uid = str(user.id)
            seen = g.get("seen_members", [])
            if g["welcome_once"] and uid in seen:
                save(data)
                return
            if uid not in seen:
                g.setdefault("seen_members", []).append(uid)
            import spam
            await spam.welcome(context, data, chat, g, user, welcome_kb(data, g, chat))

    # عضو غادر
    elif old_status == "member" and new_status in ["left", "kicked"]:
        if g["leave_enabled"]:
            uid = str(user.id)
            left = g.get("left_members", [])
            if g["leave_once"] and uid in left:
                save(data)
                return
            if uid not in left:
                g.setdefault("left_members", []).append(uid)
            leave_text = g["leave_text"].replace("{name}", f"[{user.first_name}](tg://user?id={user.id})").replace("{group}", chat.title or "")
            try:
                await context.bot.send_message(chat.id, leave_text, parse_mode="Markdown")
            except:
                pass

    save(data)

# ==================== BOT ADDED TO GROUP ====================
async def handle_channel_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يضيف أزرار تلقائياً على كل رسالة في القناة"""
    msg = update.channel_post or update.message
    if not msg:
        return
    chat = update.effective_chat
    if not chat:
        return

    data = load()
    cid = str(chat.id)
    c = get_channel(data, cid)

    logger.info(f"CHANNEL POST: chat_id={chat.id}, title={chat.title}, username={chat.username}, msg_id={msg.message_id}")
    logger.info(f"CHANNEL SETTINGS: auto_button={c.get('auto_button')}, channel_link={c.get('channel_link')}, extra_buttons={len(c.get('extra_buttons', []))}")

    # تسجيل القناة
    changed = False
    if c.get("title") != chat.title:
        c["title"] = chat.title or cid
        changed = True
    if not c.get("channel_link"):
        if chat.username:
            c["channel_link"] = f"https://t.me/{chat.username}"
            changed = True
        else:
            # قناة خاصة - نجيب invite link
            try:
                invite = await context.bot.export_chat_invite_link(chat.id)
                c["channel_link"] = invite
                changed = True
            except Exception as e:
                logger.warning(f"Could not get invite link for {cid}: {e}")
    if changed:
        c["username"] = f"@{chat.username}" if chat.username else ""
        save(data)

    # بناء الأزرار
    kb_btns = []
    if c.get("auto_button") and c.get("channel_link"):
        kb_btns.append([InlineKeyboardButton(f"📢 {c.get('title', 'القناة')}", url=c["channel_link"], api_kwargs={"style": "primary"})])
    for btn in c.get("extra_buttons", []):
        if btn.get("url"):
            kb_btns.append([InlineKeyboardButton(btn["text"], url=btn["url"])])

    # هل الرسالة محولة (forward)؟
    is_forward = getattr(msg, "forward_origin", None) or getattr(msg, "forward_from", None) or getattr(msg, "forward_from_chat", None)

    # لو إعداد إعادة نشر الـ Forwards مفعّل والرسالة محولة
    if c.get("repost_forwards") and is_forward:
        try:
            # احذف الرسالة الـ forwarded
            await msg.delete()
        except Exception as e:
            logger.warning(f"Could not delete forward: {e}")
            return

        # أعد نشرها كـ copy نظيفة مع الأزرار
        try:
            kb = InlineKeyboardMarkup(kb_btns) if kb_btns else None
            if msg.text:
                await context.bot.send_message(
                    chat_id=chat.id,
                    text=msg.text,
                    reply_markup=kb,
                    entities=msg.entities
                )
            elif msg.photo:
                await context.bot.send_photo(
                    chat_id=chat.id,
                    photo=msg.photo[-1].file_id,
                    caption=msg.caption,
                    caption_entities=msg.caption_entities,
                    reply_markup=kb
                )
            elif msg.video:
                await context.bot.send_video(
                    chat_id=chat.id,
                    video=msg.video.file_id,
                    caption=msg.caption,
                    caption_entities=msg.caption_entities,
                    reply_markup=kb
                )
            elif msg.document:
                await context.bot.send_document(
                    chat_id=chat.id,
                    document=msg.document.file_id,
                    caption=msg.caption,
                    caption_entities=msg.caption_entities,
                    reply_markup=kb
                )
            elif msg.audio:
                await context.bot.send_audio(
                    chat_id=chat.id,
                    audio=msg.audio.file_id,
                    caption=msg.caption,
                    caption_entities=msg.caption_entities,
                    reply_markup=kb
                )
            elif msg.voice:
                await context.bot.send_voice(
                    chat_id=chat.id,
                    voice=msg.voice.file_id,
                    caption=msg.caption,
                    reply_markup=kb
                )
            elif msg.sticker:
                await context.bot.send_sticker(
                    chat_id=chat.id,
                    sticker=msg.sticker.file_id,
                    reply_markup=kb
                )
            elif msg.animation:
                await context.bot.send_animation(
                    chat_id=chat.id,
                    animation=msg.animation.file_id,
                    caption=msg.caption,
                    caption_entities=msg.caption_entities,
                    reply_markup=kb
                )
            elif msg.video_note:
                await context.bot.send_video_note(
                    chat_id=chat.id,
                    video_note=msg.video_note.file_id,
                    reply_markup=kb
                )
            elif msg.poll:
                # البولز مش ممكن نعمل copy ليها بس نقدر نبعت رسالة نص
                pass
            else:
                # أي نوع تاني - copy_message
                await context.bot.copy_message(
                    chat_id=chat.id,
                    from_chat_id=msg.chat_id,
                    message_id=msg.message_id,
                    reply_markup=kb
                )
        except Exception as e:
            logger.error(f"Could not repost channel forward: {e}")
        return

    # ===== رسالة عادية =====

    # رسالة عادية - أضف الأزرار عن طريق edit
    if not kb_btns:
        return

    kb = InlineKeyboardMarkup(kb_btns)
    # محاولة إضافة الأزرار مع retry
    for attempt in range(3):
        try:
            await context.bot.edit_message_reply_markup(
                chat_id=chat.id,
                message_id=msg.message_id,
                reply_markup=kb,
                read_timeout=30,
                write_timeout=30,
                connect_timeout=30
            )
            logger.info(f"✅ Added buttons to channel post {msg.message_id} in {chat.id}")
            break
        except Exception as e:
            if "Timed out" in str(e) and attempt < 2:
                logger.warning(f"Timeout attempt {attempt+1}, retrying...")
                import asyncio
                await asyncio.sleep(2)
            else:
                logger.error(f"❌ edit_message_reply_markup failed in {chat.id}: {e}")
                break

async def my_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = update.my_chat_member
    if not result:
        return
    chat = result.chat
    if chat.type == "private":  # المستخدم قفل/فتح البوت — مش مجموعة
        return
    new_status = result.new_chat_member.status
    data = load()

    if new_status in ["member", "administrator"]:
        if not data.get("allow_groups", True):
            try:
                await context.bot.leave_chat(chat.id)
            except:
                pass
            return
        gid = str(chat.id)
        # تنظيف أي مجموعات تانية بنفس العنوان (duplicates)
        title = chat.title or gid
        for existing_gid in list(data.get("groups", {}).keys()):
            if existing_gid != gid and data["groups"][existing_gid].get("title") == title:
                logger.info(f"Removing duplicate group: {existing_gid} (same title as {gid})")
                del data["groups"][existing_gid]
        # قناة أو مجموعة؟
        if chat.type == "channel":
            c = get_channel(data, gid)
            c["title"] = title
            c["username"] = f"@{chat.username}" if chat.username else ""
            if chat.username:
                c["channel_link"] = f"https://t.me/{chat.username}"
            elif not c.get("channel_link"):
                try:
                    invite = await context.bot.export_chat_invite_link(chat.id)
                    c["channel_link"] = invite
                except:
                    pass
        else:
            g = get_group(data, gid)
            g["title"] = title
        save(data)
    elif new_status in ["left", "kicked"]:
        gid = str(chat.id)
        if gid in data.get("groups", {}):
            del data["groups"][gid]
            save(data)
        if gid in data.get("channels", {}):
            del data["channels"][gid]
            save(data)

# ==================== WELCOME/LEAVE via Message ====================
async def handle_new_member_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يشتغل على NEW_CHAT_MEMBERS - أكثر موثوقية من ChatMemberHandler"""
    msg = update.message
    if not msg or not msg.new_chat_members:
        return
    chat = update.effective_chat
    data = load()
    gid = str(chat.id)
    g = get_group(data, gid)
    g["title"] = chat.title or gid

    for user in msg.new_chat_members:
        if user.is_bot:
            continue
        if not g.get("welcome_enabled"):
            continue
        uid = str(user.id)
        seen = g.setdefault("seen_members", [])
        if g.get("welcome_once") and uid in seen:
            continue
        if uid not in seen:
            seen.append(uid)
        import spam
        await spam.welcome(context, data, chat, g, user, welcome_kb(data, g, chat))

    save(data)

async def handle_left_member_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يشتغل على LEFT_CHAT_MEMBER - أكثر موثوقية من ChatMemberHandler"""
    msg = update.message
    if not msg or not msg.left_chat_member:
        return
    chat = update.effective_chat
    user = msg.left_chat_member
    if user.is_bot:
        return
    data = load()
    gid = str(chat.id)
    g = get_group(data, gid)

    if not g.get("leave_enabled"):
        return

    uid = str(user.id)
    left = g.setdefault("left_members", [])
    if g.get("leave_once") and uid in left:
        save(data)
        return
    if uid not in left:
        left.append(uid)

    leave_text = g.get("leave_text", "وداعاً {name}!").replace(
        "{name}", f"[{user.first_name}](tg://user?id={user.id})"
    ).replace("{group}", chat.title or "")
    try:
        await context.bot.send_message(chat.id, leave_text, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Leave msg failed: {e}")
    save(data)

# ==================== MAIN ====================
async def library_cmd(update, context):
    import library
    data = load()
    lib = library.get_lib(data)
    text, kb = library.user_view(lib, "root")
    await update.message.reply_text(text, reply_markup=kb, parse_mode="Markdown")

def build_app():
    app = Application.builder().token(BOT_TOKEN).build()
    import library
    import forcesub
    import extras
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.REPLY, extras.admin_reply), group=-11)
    import appacc
    app.add_handler(CommandHandler("start", appacc.on_start, filters=filters.ChatType.PRIVATE), group=-12)
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.CONTACT, appacc.on_contact), group=-12)
    app.add_handler(CallbackQueryHandler(appacc.admin_cb, pattern=r"^aac"))
    import appnote
    app.add_handler(CallbackQueryHandler(appnote.admin_cb, pattern=r"^(anp|anr):"))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, appnote.on_message), group=-13)
    app.add_handler(TypeHandler(Update, forcesub.gate), group=-10)
    app.add_handler(MessageHandler(filters.TEXT, extras.on_text), group=-5)
    app.add_handler(MessageHandler(filters.PHOTO | filters.VOICE | filters.AUDIO | filters.VIDEO_NOTE | filters.Document.IMAGE, extras.on_media), group=-6)
    app.add_handler(CommandHandler(["setgemini", "setgemeni", "setgimini"], extras.set_gemini), group=-7)
    app.add_handler(CallbackQueryHandler(extras.callback, pattern=r"^tr:"))
    app.add_handler(CallbackQueryHandler(forcesub.admin_cb, pattern=r"^afs"))
    import posts, broadcast, spam
    app.add_handler(CallbackQueryHandler(spam.admin_cb, pattern=r"^acl"))
    app.add_handler(CallbackQueryHandler(spam.owner_gate, pattern=r"^(ans|tr:)"), group=-3)
    from telegram.ext import InlineQueryHandler
    app.add_handler(CallbackQueryHandler(broadcast.callback, pattern=r"^bc:"))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, broadcast.on_message), group=-8)
    app.add_handler(CallbackQueryHandler(posts.callback, pattern=r"^pm:"))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, posts.on_message), group=-9)
    app.add_handler(InlineQueryHandler(posts.inline_query))
    app.add_handler(CommandHandler("start", start, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("admin", admin_command, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("books", lambda u, c: library_cmd(u, c), filters=filters.ChatType.PRIVATE))
    app.add_handler(CallbackQueryHandler(library.callback, pattern=r"^(lib:|alib)"))
    import libreview
    app.add_handler(CallbackQueryHandler(libreview.callback, pattern=r"^lrv:"))
    import answers, groupx
    app.add_handler(CallbackQueryHandler(answers.callback, pattern=r"^(ans|aans)"))
    app.add_handler(CallbackQueryHandler(groupx.callback, pattern=r"^gx_"))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.TEXT & ~filters.COMMAND, groupx.commands), group=2)
    app.add_handler(MessageHandler(filters.ChatType.GROUPS, groupx.enforce), group=3)
    import gcmds
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.TEXT & filters.Regex(gcmds.CMD_RE), gcmds.on_group_text), group=-4)
    app.add_handler(MessageHandler(filters.ChatType.GROUPS, gcmds.tracker), group=6)
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.UpdateType.EDITED_MESSAGE, groupx.on_edit), group=4)
    # الردود الذكية: في الخاص قبل أي حاجة، وفي الجروبات بعد الحماية
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, answers.on_message), group=-1)
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.TEXT & ~filters.COMMAND, answers.on_message), group=1)
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, handle_private_message))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & ~filters.StatusUpdate.ALL, handle_group_message))
    app.add_handler(MessageHandler(filters.UpdateType.CHANNEL_POSTS, handle_channel_post))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, handle_new_member_message))
    app.add_handler(MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, handle_left_member_message))
    app.add_handler(ChatMemberHandler(handle_member_update, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(ChatMemberHandler(my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
    return app

def reset_cache():
    global _CACHE
    _CACHE = None

_LOADED_AT = 0.0

def refresh_if_stale(max_age=5.0):
    """يحدّث الداتا من قاعدة البيانات لو عدى عليها أكتر من max_age ثانية
    (والطلبات اللي شغالة مع بعض بتشارك نفس النسخة)"""
    import time
    global _CACHE, _LOADED_AT
    if _DIRTY:
        return
    if _CACHE is None or time.time() - _LOADED_AT > max_age:
        old = _CACHE
        _CACHE = None
        try:
            load()
        except Exception:
            if old is None:
                raise
            _CACHE = old  # الداتا القديمة أحسن من ولا حاجة
        _LOADED_AT = time.time()

def main():
    app = build_app()
    print("🤖 البوت شغال...")
    load()
    if WEBHOOK_URL:
        secret_path = BOT_TOKEN.split(":")[-1]
        app.run_webhook(
            listen="0.0.0.0", port=PORT, url_path=secret_path,
            webhook_url=f"{WEBHOOK_URL}/{secret_path}",
            allowed_updates=Update.ALL_TYPES, drop_pending_updates=False)
    else:
        app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
