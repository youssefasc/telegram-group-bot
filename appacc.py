# -*- coding: utf-8 -*-
"""👥 حسابات تطبيق الأندرويد (رقم التليفون + PIN من 6 أرقام، والجلسة شهر) + ملفات الكتب بتاعته."""
import base64, hashlib, hmac, http.client, json, re, secrets, time
from urllib.parse import urlparse

import bot as core

REPO = "youssefasc/telegram-group-bot"
YEARS = {1: "الأولى", 2: "الثانية", 3: "الثالثة", 4: "الرابعة", 5: "قسم اللغة الإنجليزية"}
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def db(act, **p):
    """اتصال مستقل لكل طلب: مينفعش رد طالب يروح لطالب تاني."""
    c = http.client.HTTPSConnection(urlparse(core.SUPABASE_URL).netloc, timeout=15)
    try:
        c.request("POST", "/rest/v1/rpc/tgbot_app", headers={
            "apikey": core.SUPABASE_KEY, "Authorization": f"Bearer {core.SUPABASE_KEY}", "Content-Type": "application/json"},
            body=json.dumps({"p_secret": core.STORE_SECRET, "p_act": act, "p": p}, ensure_ascii=False).encode())
        r = c.getresponse()
        t = r.read().decode()
        if r.status >= 400:
            raise RuntimeError(f"DB {r.status}: {t[:150]}")
        return json.loads(t)
    finally:
        c.close()


def phone_of(s):
    s = re.sub(r"\D", "", str(s or "").translate(_DIGITS))
    s = re.sub(r"^(00)?20(?=1)", "0", s)
    return s if re.fullmatch(r"01[0125]\d{8}", s) else None


def pin_of(s):
    s = str(s or "").translate(_DIGITS)
    return s if re.fullmatch(r"[0-9]{6}", s) else None


def weak(pin):
    return len(set(pin)) == 1 or pin in "0123456789" or pin in "9876543210"


def name_of(s):
    s = re.sub(r"[^\w\s.'-]|[\d_]", "", str(s or ""))
    s = re.sub(r"\s+", " ", s).strip()[:40]
    return s if len(s) >= 2 else ""


def _mac(kind, s):
    return hmac.new(core.STORE_SECRET.encode(), f"{kind}:{s}".encode(), hashlib.sha256).hexdigest()


def account(body, ip):
    act = body.get("a")
    if act in ("notes", "msgs", "tr"):
        import appnote
        return appnote.student(body)
    if act in ("reg", "login", "reset"):
        ph, pin = phone_of(body.get("phone")), pin_of(body.get("pin"))
        if not ph:
            return {"e": "phone"}
        if not pin:
            return {"e": "badpin"}
        if act != "login" and weak(pin):
            return {"e": "weak"}
        tok = secrets.token_urlsafe(32)
        p = {"phone": ph, "pin": _mac("pin", ph + pin), "h": _mac("s", tok), "ip": _mac("ip", ip)[:20]}
        if act == "reg":
            y, g = _place(body)
            if not y:
                return {"e": "year"}
            p.update(year=y, grp=g, name=name_of(body.get("name")), v=secrets.token_urlsafe(16))
        if act == "reset":
            p["code"] = _mac("code", ph + str(body.get("code") or "").translate(_DIGITS).strip())
        r = db(act, **p)
        if "e" not in r:
            r["token"] = tok
        return r
    if act in ("me", "upd", "out", "del", "check"):
        p = {"h": _mac("s", str(body.get("token") or ""))}
        if act == "upd":
            y, g = _place(body)
            if not y:
                return {"e": "year"}
            p.update(year=y, grp=g, name=name_of(body.get("name")))
        return db(act, **p)
    return {"e": "act"}


def _place(b):
    try:
        y = int(b.get("year"))
    except (TypeError, ValueError):
        return 0, ""
    g = str(b.get("grp") or "")[:3]
    return (y, "" if y == 5 else g) if y in YEARS else (0, "")


# ==================== تأكيد الرقم ونسيت الـ PIN: البوت بياخد الرقم من تيليجرام نفسه ====================
async def on_start(update, context):
    arg = (context.args or [""])[0]
    if arg != "pin" and not arg.startswith("v_"):
        return
    import asyncio
    import extras
    from telegram import KeyboardButton, ReplyKeyboardMarkup
    from telegram.ext import ApplicationHandlerStop
    user, data = update.effective_user, core.load()
    if extras.register(user, data):
        core.save(data)
        await extras.notify_new_user(context, user, data)
    # لينك فاضي في حالة الـ PIN: بيفك أي تسجيل قديم مربوط بالشخص ده
    r = await asyncio.to_thread(db, "vstart", tg=user.id, v=arg[2:] if arg != "pin" else "")
    if arg == "pin":
        t = "🔑 نسيت الـ PIN بتاع تطبيق الكلية؟\n\nاضغط الزرار اللي تحت عشان أتأكد إن الرقم بتاعك، وهبعتلك كود تكتبه في التطبيق."
    elif "e" in r:
        await update.message.reply_text("⏳ اللينك ده انتهى. ارجع للتطبيق وسجل من جديد.")
        raise ApplicationHandlerStop
    else:
        t = f"📱 تأكيد رقمك في تطبيق الكلية\n\nالرقم اللي سجلت بيه: {r['phone']}\n\nلو إنت اللي بتسجل، اضغط «📱 شارك رقمي» تحت. لو مش إنت، متضغطش."
    await update.message.reply_text(t, reply_markup=ReplyKeyboardMarkup(
        [[KeyboardButton("📱 شارك رقمي", request_contact=True)]], resize_keyboard=True, one_time_keyboard=True))
    raise ApplicationHandlerStop


async def on_contact(update, context):
    c = update.message.contact
    if c.user_id != update.effective_user.id:
        return
    import asyncio
    from telegram import ReplyKeyboardRemove
    from telegram.ext import ApplicationHandlerStop
    ph = phone_of(c.phone_number)
    v = await asyncio.to_thread(db, "vdone", tg=c.user_id, phone=ph)
    if v.get("ok"):
        t = "✅ رقمك اتأكد وحسابك اتفعل.\n\nارجع للتطبيق وهتلاقيه فتح لوحده."
    elif v.get("e") == "mismatch":
        t = f"❌ الرقم اللي كتبته في التطبيق ({v['phone']}) مش هو رقمك على تيليجرام.\n\nارجع للتطبيق وسجل بنفس رقم تيليجرام بتاعك."
    elif v.get("e") == "exists":
        t = "الرقم ده ليه حساب بالفعل. ارجع للتطبيق وادخل من «تسجيل الدخول»."
    else:
        code = f"{secrets.randbelow(10 ** 6):06d}"
        r = await asyncio.to_thread(db, "code", phone=ph, code=_mac("code", ph + code)) if ph else {"e": "nouser"}
        if "e" in r:
            t = "مفيش حساب في التطبيق بالرقم اللي على تيليجرام بتاعك. افتح التطبيق واعمل حساب جديد."
        else:
            t = f"✅ الكود بتاعك: <code>{code}</code>\n\nاكتبه في التطبيق واعمل PIN جديد. الكود شغال 10 دقايق، ومتديهوش لحد."
    await update.message.reply_text(t, parse_mode="HTML", reply_markup=ReplyKeyboardRemove())
    raise ApplicationHandlerStop


# ==================== لوحة الأدمن ====================
async def admin_cb(update, context):
    import asyncio
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB
    q = update.callback_query
    if not core.is_admin(q.from_user.id, core.load()):
        return await q.answer("❌ مش مسموح", show_alert=True)
    await q.answer()
    s = await asyncio.to_thread(db, "stats")
    w = len(await asyncio.to_thread(db, "vlist"))
    t = (f"📱 *حسابات التطبيق*\n\nالمسجلين: {s['n']}\nجداد آخر 24 ساعة: {s['today']}\nفتحوا التطبيق آخر أسبوع: {s['week']}\nمستنيين تأكيد الرقم: {w}\n\n"
         + "\n".join(f"{n}: {s['years'].get(str(y), 0)}" for y, n in YEARS.items())
         + "\n\nللبحث عن طالب، أو حذف حسابه، أو تفعيله بنفسك: تطبيق البوت ← الإدارة ← حسابات التطبيق.")
    await core.safe_edit(q, t, KB([[B("🔄 تحديث", callback_data="aac")], [B("🔙 لوحة التحكم", callback_data="admin_home")]]))


# ==================== كتب المكتبة ====================
_BOOKS = [0, {}]


def key_of(fid):
    return hashlib.sha1(fid.encode()).hexdigest()[:14]


def books(fresh=False):
    if fresh or time.time() - _BOOKS[0] > 120:
        try:
            _BOOKS[:] = [time.time(), db("books")]
        except Exception as e:
            core.logger.warning(f"books: {e}")
            _BOOKS[0] = time.time() - 100
    return _BOOKS[1]


def public_lib(data):
    import library
    lib = library.get_lib(data)
    if not lib.get("enabled", True):
        return {}
    have, out = books(), {}
    for nid, n in lib["nodes"].items():
        names, fs = [f.get("name") or "ملف" for f in n.get("files", [])], []
        for i, f in enumerate(n.get("files", [])):
            nm = names[i]
            if names.count(nm) > 1:
                nm = f"{nm} ({names[:i + 1].count(nm)})"
            k = key_of(f["file_id"]) if f.get("file_id") else ""
            fs.append({"n": nm, "k": k if k in have else "", "s": have.get(k, 0)})
        out[nid] = {"t": n["title"], "ch": n.get("children", []), "f": fs}
    return out


# ---------- ملفات صفحات الدليل (قالب العسكرية وغيره): بتنزل جوه التطبيق ----------
SMALL = 4 * 1024 * 1024   # أقل من كده بيتبعت من السيرفر على طول، والأكبر من GitHub


def file_key(f):
    return key_of(f["file_id"] if f.get("file_id") else f"{f.get('chat')}/{f.get('msg')}")


def _page_files(data):
    import answers
    for p in answers.get(data)["pages"].values():
        for row in p.get("buttons", []):
            for b in row:
                if isinstance(b.get("file"), dict) and (b["file"].get("file_id") or b["file"].get("chat")):
                    yield b["file"]


def unresolved(data):
    have, out = data.get("app_files", {}), {}
    for f in _page_files(data):
        r = have.get(file_key(f))
        if not r or time.time() - r.get("err", time.time()) > 3600:
            out[file_key(f)] = f
    return out


async def _fetch_post(tg, f):
    """منشور قناة: تحويل عادي، ولو البوت مش عضو فيها بنجرب نقراه كمنشور عام."""
    try:
        return await tg.forward_message(core.ADMIN_ID, f["chat"], f["msg"], disable_notification=True)
    except Exception as e:
        errs = [f"fwd {e}"]
    try:
        import renamer
        pm = await (await renamer._client()).get_messages(str(f["chat"]).lstrip("@"), int(f["msg"]))
        d = pm.document or pm.photo or pm.video
        if d:
            return await tg.send_document(core.ADMIN_ID, d.file_id, disable_notification=True)
        errs.append(f"mt empty={pm.empty}")
    except Exception as e:
        errs.append(f"mt {type(e).__name__} {e}")
    try:
        return await tg.send_document(core.ADMIN_ID, f"https://t.me/{str(f['chat']).lstrip('@')}/{f['msg']}", disable_notification=True)
    except Exception as e:
        errs.append(f"url {e}")
    raise RuntimeError(" | ".join(errs))


async def resolve(tg, data):
    """بيعرف اسم الملف وحجمه: يبعته للأدمن من غير صوت ويمسحه في ساعتها."""
    import library
    got = {}
    for k, f in unresolved(data).items():
        try:
            if f.get("file_id"):
                m = await library.send_file(tg, core.ADMIN_ID, f, None)
            else:
                m = await _fetch_post(tg, f)
            try:
                await tg.delete_message(core.ADMIN_ID, m.message_id)
            except Exception:
                pass
            a = m.effective_attachment
            a = a[-1] if isinstance(a, (list, tuple)) else a
            name = getattr(a, "file_name", None) or ""
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else \
                {"photo": "jpg", "video": "mp4", "audio": "mp3", "voice": "ogg"}.get(f.get("type") or ("photo" if m.photo else ""), "")
            if not ext:
                ext = ((await tg.get_file(a.file_id)).file_path or "").rsplit(".", 1)[-1].lower()
            got[k] = {"fid": a.file_id, "size": a.file_size, "ext": re.sub(r"[^a-z0-9]", "", ext)[:5] or "bin"}
        except Exception as e:
            core.logger.warning(f"app file {f.get('chat')}/{f.get('msg')}: {type(e).__name__} {e}")
            got[k] = {"err": time.time()}
    data = core.load()
    data.setdefault("app_files", {}).update(got)
    core.save(data)
    core.flush()


def public_file(data, f):
    k = file_key(f)
    r = data.get("app_files", {}).get(k) or {}
    if not r.get("fid") or (r["size"] > SMALL and k not in books()):
        return None
    return {"k": k, "s": r["size"], "e": r["ext"], "api": r["size"] <= SMALL}


async def file_bytes(tg, data, k):
    r = data["app_files"][k]
    if r["size"] > SMALL:
        raise ValueError("big")
    return bytes(await (await tg.get_file(r["fid"])).download_as_bytearray()), r["ext"]


def oidc_ok(jwt):
    """توقيع GitHub Actions: بنقبل بس شغل الريبو ده على main، من غير أي مفاتيح سرية."""
    try:
        h, p, s = jwt.split(".")
        d = lambda x: base64.urlsafe_b64decode(x + "=" * (-len(x) % 4))
        head, claims = json.loads(d(h)), json.loads(d(p))
        if head.get("alg") != "RS256":
            return False
        c = http.client.HTTPSConnection("token.actions.githubusercontent.com", timeout=10)
        c.request("GET", "/.well-known/jwks")
        jwk = next(k for k in json.loads(c.getresponse().read())["keys"] if k["kid"] == head["kid"])
        c.close()
        n, e = (int.from_bytes(d(jwk[x]), "big") for x in "ne")
        size = (n.bit_length() + 7) // 8
        if len(d(s)) != size:
            return False
        got = pow(int.from_bytes(d(s), "big"), e, n).to_bytes(size, "big")
        dig = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(f"{h}.{p}".encode()).digest()
        want = b"\x00\x01" + b"\xff" * (size - len(dig) - 3) + b"\x00" + dig
        return (hmac.compare_digest(got, want) and claims["iss"] == "https://token.actions.githubusercontent.com"
                and claims["aud"] == "folcu-books" and claims["repository"] == REPO
                and claims["ref"] == "refs/heads/main" and claims["exp"] > time.time() and claims["nbf"] < time.time() + 60)
    except Exception as e:
        core.logger.warning(f"oidc: {e}")
        return False


def todo(data):
    import library
    have, out = books(True), {}
    for n in library.get_lib(data)["nodes"].values():
        for f in n.get("files", []):
            if f.get("file_id") and f.get("type", "document") == "document" and key_of(f["file_id"]) not in have:
                out[key_of(f["file_id"])] = "pdf"
    for k, r in data.get("app_files", {}).items():
        if r.get("fid") and r["size"] > SMALL and k not in have:
            out[k] = r["ext"]
    return [f"{k}.{e}" for k, e in out.items()]


async def part(data, k, i, n=4):
    """حتة من الكتاب (كل حتة 1 ميجا) عشان رد Vercel أقصاه 4.5 ميجا."""
    import library, renamer
    fid = data.get("app_files", {}).get(k, {}).get("fid") or next(f["file_id"] for x in library.get_lib(data)["nodes"].values() for f in x.get("files", [])
               if f.get("file_id") and key_of(f["file_id"]) == k)
    cli, out = await renamer._client(), b""
    async for ch in cli.stream_media(fid, limit=n, offset=i):
        out += ch
    return out
