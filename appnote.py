# -*- coding: utf-8 -*-
"""🔔 إشعارات تطبيق الأندرويد، ورسايل الطلاب للإدارة، والمترجم جوه التطبيق."""
import asyncio, base64, html, json, re, time, urllib.error, urllib.request

import appacc
import bot as core
from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as KB
from telegram.ext import ApplicationHandlerStop

API = "https://telegram-group-bot-omega.vercel.app/api"
PACKAGE = "eg.folcu.folcu"
GRPS = {"أ": "a", "ب": "b", "ج": "c"}
GO = {"": "الرئيسية بس", "tables": "📅 الجداول", "exams": "📝 الامتحانات", "library": "📚 المكتبة", "page:p_sh2on": "🕘 مواعيد الشئون",
      "page:p_fees": "💰 المصروفات", "page:p_mil": "🎖️ العسكرية", "page:p_links": "🔗 المواقع"}
MARK = re.compile(r"📱 #(01\d{9})")


def db(act, **p):
    return core_rpc("tgbot_note", act, p)


def core_rpc(fn, act, p):
    import http.client
    from urllib.parse import urlparse
    c = http.client.HTTPSConnection(urlparse(core.SUPABASE_URL).netloc, timeout=15)
    try:
        c.request("POST", f"/rest/v1/rpc/{fn}", headers={
            "apikey": core.SUPABASE_KEY, "Authorization": f"Bearer {core.SUPABASE_KEY}", "Content-Type": "application/json"},
            body=json.dumps({"p_secret": core.STORE_SECRET, "p_act": act, "p": p}, ensure_ascii=False).encode())
        r = c.getresponse()
        t = r.read().decode()
        if r.status >= 400:
            raise RuntimeError(f"DB {r.status}: {t[:150]}")
        return json.loads(t)
    finally:
        c.close()


async def adb(act, **p):
    return await asyncio.to_thread(db, act, **p)


# ==================== Firebase ====================
_TOK = [0, "", ""]


def firebase(kind):
    r = db("conf", k=kind)
    return json.loads(r["v"]) if r else None


def _access():
    """بيرجع (توكن جوجل، اسم المشروع) أو None لو Firebase لسه مش مربوط."""
    if time.time() < _TOK[0]:
        return _TOK[1], _TOK[2]
    sa = firebase("fcm_sa")
    if not sa:
        return None
    _TOK[:] = [time.time() + 3000, _google_token(sa), sa["project_id"]]
    return _TOK[1], _TOK[2]


def _google_token(sa):
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    b = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=")
    now = int(time.time())
    head = b(b'{"alg":"RS256","typ":"JWT"}') + b"." + b(json.dumps({
        "iss": sa["client_email"], "scope": "https://www.googleapis.com/auth/firebase.messaging",
        "aud": "https://oauth2.googleapis.com/token", "iat": now, "exp": now + 3600}).encode())
    key = serialization.load_pem_private_key(sa["private_key"].encode(), None)
    jwt = head + b"." + b(key.sign(head, padding.PKCS1v15(), hashes.SHA256()))
    req = urllib.request.Request("https://oauth2.googleapis.com/token",
                                 data=b"grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion=" + jwt)
    return json.load(urllib.request.urlopen(req, timeout=20))["access_token"]


def setup_firebase(client_text, sa_text):
    """بيتأكد من الملفين ويحفظهم. بيرجع رسالة غلط أو None."""
    try:
        gs, sa = json.loads(client_text), json.loads(sa_text)
    except ValueError:
        return "الملفات مش مظبوطة. لازم ملفين نوعهم JSON زي ما نزلوا من Firebase."
    if "project_info" not in gs and "project_info" in sa:
        gs, sa = sa, gs
    if "project_info" not in gs:
        return "ملف google-services.json ناقص أو مش هو."
    if sa.get("type") != "service_account" or not sa.get("private_key"):
        return "ملف المفتاح (Service account) ناقص أو مش هو."
    if sa.get("project_id") != gs["project_info"].get("project_id"):
        return "الملفين من مشروعين مختلفين."
    cl = next((c for c in gs.get("client", []) if c["client_info"].get("android_client_info", {}).get("package_name") == PACKAGE), None)
    if not cl:
        return f"اسم التطبيق في Firebase لازم يكون {PACKAGE} بالظبط."
    try:
        _google_token(sa)
    except Exception as e:
        core.logger.warning(f"firebase token: {type(e).__name__}")
        return "جوجل رفضت المفتاح. نزّل مفتاح جديد وجرب تاني."
    app = {"project_id": sa["project_id"], "app_id": cl["client_info"]["mobilesdk_app_id"],
           "api_key": cl["api_key"][0]["current_key"], "sender_id": gs["project_info"]["project_number"]}
    db("conf", k="fcm_app", v=json.dumps(app))
    db("conf", k="fcm_sa", v=json.dumps(sa))
    _TOK[0] = 0
    return None


def person_topic(phone):
    return "u_" + appacc._mac("topic", phone)[:32]


def topics(year, grp, phone):
    t = ["all", f"y{year}"]
    if grp in GRPS:
        t.append(f"y{year}{GRPS[grp]}")
    return t + [person_topic(phone)]


def push(n):
    """بيبعت الإشعار للموبايلات. بيرجع '' لو تمام، 'off' لو Firebase مش مربوط، أو الغلط."""
    try:
        acc = _access()
    except Exception as e:
        core.logger.warning(f"fcm token: {type(e).__name__}")
        return "token"
    if not acc:
        return "off"
    topic = person_topic(n["phone"]) if n.get("phone") else "all" if not n["year"] else \
        f"y{n['year']}{GRPS.get(n['grp'], '')}"
    note = {"title": n["title"], "body": n["body"]}
    if n.get("img"):
        note["image"] = f"{API}?ni={n['id']}"
    msg = {"message": {"topic": topic, "notification": note, "data": {"id": str(n["id"]), "go": n["go"]},
                       "android": {"priority": "HIGH", "ttl": "172800s", "notification": {"channel_id": "news", "sound": "default"}}}}
    req = urllib.request.Request(f"https://fcm.googleapis.com/v1/projects/{acc[1]}/messages:send", data=json.dumps(msg).encode(),
                                 headers={"Authorization": f"Bearer {acc[0]}", "Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=20).read()
        return ""
    except urllib.error.HTTPError as e:
        core.logger.warning(f"fcm send {e.code}: {e.read()[:300]}")
        return f"HTTP {e.code}"
    except Exception as e:
        core.logger.warning(f"fcm send: {type(e).__name__}")
        return type(e).__name__


def send(nid):
    n = db("send", id=nid)
    if "e" in n:
        return n
    n["push"] = push(n)
    db("pushed", id=nid, push=n["push"] or "ok")
    return n


def sent_text(n):
    p = n.get("push")
    if not p:
        return "✅ الإشعار اتبعت."
    if p == "off":
        return "✅ الإشعار ظهر في جرس التطبيق.\n⚠️ مش هيوصل على شاشة الموبايل لحد ما نربط Firebase."
    return f"✅ الإشعار ظهر في جرس التطبيق.\n⚠️ بس جوجل رفضت توصله للموبايلات ({p})."


def who(n):
    if not n["year"]:
        return "كل الطلاب"
    y = appacc.YEARS[n["year"]]
    y = y if n["year"] == 5 else f"الفرقة {y}"
    return f"{y} · مجموعة {n['grp']}" if n["grp"] else y


def go_name(g):
    return GO.get(g) or ("🔗 " + g if g.startswith("http") else g)


# ==================== التطبيق ====================
TR_MAX, MEDIA_MAX = 80, 20


def student(body):
    act, h = body.get("a"), appacc._mac("s", str(body.get("token") or ""))
    if act == "notes":
        r = db("notes", h=h)
        if "e" not in r:
            r["topics"] = topics(r.pop("year"), r.pop("grp"), r.pop("phone"))
        return r
    if act == "msgs":
        r = db("msgs", h=h)
        return r if isinstance(r, dict) else {"l": r}
    if act == "tr":
        return _translate(body, h)
    return {"e": "act"}


def _translate(body, h):
    import extras
    if not core.load().get("translate_on", True):
        return {"e": "off"}
    tl = body.get("tl") if body.get("tl") in ("ar", "en", "fr") else None
    media = body.get("b64")
    r = db("use", h=h, kind="media" if media else "tr", max=MEDIA_MAX if media else TR_MAX)
    if "e" in r:
        return r
    if not media:
        text = str(body.get("text") or "").strip()[:4000]
        if not text:
            return {"e": "empty"}
        out, src, tl = asyncio.run(extras.translate(text, tl))
        return {"out": out, "tl": tl} if out else {"e": "server"}
    key = extras.gemini_key()
    mime = body.get("mime") if body.get("mime") in ("image/jpeg", "image/png", "audio/wav") else None
    if not mime:
        return {"e": "act"}
    if not key:
        return {"e": "nokey"}
    what = "audio" if mime.startswith("audio") else "image"
    to = f"translate it to {extras.TLNAME[tl]}" if tl else "translate it (to Arabic, or to English if the original is Arabic)"
    res = extras._gemini([{"text": f"First transcribe ALL the text/speech in this {what} exactly as is, then {to}. "
                                   "Reply in exactly this format and nothing else:\nORIGINAL:\n<text>\nTRANSLATION:\n<translation>\n"
                                   "If there is no text/speech reply: NONE"},
                          {"inline_data": {"mime_type": mime, "data": media}}], key)
    if "TRANSLATION:" not in res:
        return {"e": "nothing"}
    orig, out = res.split("TRANSLATION:", 1)
    return {"orig": orig.replace("ORIGINAL:", "").strip(), "out": out.strip(), "tl": tl or ""}


async def suggest(tg, body):
    txt = str(body.get("text") or "").strip()[:2000]
    if len(txt) < 2:
        return {"e": "empty"}
    r = await adb("sug", h=appacc._mac("s", str(body.get("token") or "")), txt=txt)
    if "e" in r:
        return r
    t = (f"📩 <b>رسالة من تطبيق الأندرويد</b>\n\n👤 {html.escape(r['name'] or 'طالب')} · {who(r)}\n📱 #{r['phone']}\n\n"
         f"💬 {html.escape(txt)}\n\n↩️ اعمل Reply على الرسالة دي والرد هيوصله في التطبيق")
    import extras
    kb = KB([[B("↩️ رد", callback_data=f"anr:{r['phone']}")]])

    async def one(rid):
        try:
            await tg.send_message(rid, t, parse_mode="HTML", reply_markup=kb)
        except Exception as e:
            core.logger.warning(f"app suggestion to {rid}: {e}")
    await asyncio.gather(*[one(x) for x in extras.admins(core.load())])
    return {"ok": 1}


def reply(phone, txt):
    r = db("reply", phone=phone, txt=txt)
    if "e" in r:
        return "⚠️ الطالب ده حذف حسابه من التطبيق."
    n = db("draft", title="رد من إدارة التطبيق", body=txt[:200], go="chat", phone=phone)
    push_ = send(n["id"]).get("push")
    return "✅ الرد وصل للطالب في التطبيق" + (" (من غير إشعار، Firebase لسه مش مربوط)" if push_ == "off" else "")


# ==================== الإشعارات التلقائية: بتسأل الأدمن الأول ====================
def _places(lib):
    """{(قسم، كتاب): (فرقة، مجموعة)} للكتب الجاهزة للتحميل."""
    names = {"اولي": 1, "ثانيه": 2, "ثالثه": 3, "رابعه": 4, "انجليزيه": 5}
    fix = lambda s: s.translate(str.maketrans("أإآىة", "ااايه"))
    out, groups = {}, {}

    def walk(nid, y, g):
        n = lib.get(nid)
        if not n:
            return
        for f in n["f"]:
            if f["k"]:
                out[f"{nid}|{f['n']}"] = (y, g)
        for c in n["ch"]:
            t = fix(lib.get(c, {}).get("t", ""))
            y2 = y or next((v for k, v in names.items() if k in t), 0)
            m = re.search(r"مجموعه ([ابج])\b", t)
            g2 = g or ({"ا": "أ"}.get(m[1], m[1]) if m else "")
            if m and not g:
                groups.setdefault(y2, set()).add(g2)
            walk(c, y2, g2)
    walk("root", 0, "")
    return out, groups


def _tables(data):
    import answers
    out = {}
    for pid, p in answers.get(data)["pages"].items():
        if pid.startswith("p_table") or pid == "p_exams":
            for row in p.get("buttons", []):
                for b in row:
                    if b.get("photo"):
                        out[f"{pid}|{b['text']}"] = appacc.key_of("|".join(x for x in b["photo"] if x))
    return out


def find_news(data, books=False):
    """بيقارن بآخر مرة، ويرجع مسودات للحاجات الجديدة. أول مرة بيسجل بس."""
    seen, news, dirty = data.setdefault("app_seen", {}), [], False
    now = _tables(data)
    if "tables" in seen:
        for k, v in now.items():
            if seen["tables"].get(k) == v:
                continue
            pid, t = k.split("|", 1)
            if pid == "p_exams":
                clean = re.sub(r"[^\w\s\-/()]", "", t).strip()
                news.append(dict(title="جدول امتحانات جديد 📝", body=f"{clean}. افتح التطبيق وشوف مواعيدك.", go="exams", akey=f"ex:{t}"[:80]))
            else:
                y = 5 if pid.endswith("_en") else int(re.sub(r"\D", "", pid) or 0)
                g = re.search(r"مجموعة ([أبج])", t)
                g = g[1] if g and y != 5 else ""
                news.append(dict(title="جدول المحاضرات اتحدّث 📅", body="جدول مجموعتك الجديد نزل. افتح التطبيق وشوف مواعيدك.",
                                 go="tables", year=y, grp=g, akey=f"tb:{pid}:{g}"))
    if seen.get("tables") != now:
        seen["tables"], dirty = now, True
    if books:
        places, groups = _places(appacc.public_lib(data))
        if places:
            if "books" in seen:
                new = {}
                for k in set(places) - set(seen["books"]):
                    new.setdefault(re.sub(r" \(\d+\)$", "", k.split("|", 1)[1]), set()).add(places[k])
                by = {}
                for name, pl in new.items():
                    for y in {y for y, _ in pl}:
                        gs = {g for yy, g in pl if yy == y}
                        for g in ([""] if "" in gs or gs >= groups.get(y, {"?"}) else gs):
                            by.setdefault((y, g), []).append(name)
                for (y, g), names in sorted(by.items()):
                    names = sorted(names)
                    news.append(dict(title="كتاب جديد في المكتبة 📚" if len(names) == 1 else f"{len(names)} كتب جديدة في المكتبة 📚",
                                     body="، ".join(names)[:600], go="library", year=y, grp=g, akey=f"bk:{y}{g}:{appacc.key_of('|'.join(names))}"))
            if set(seen.get("books", [])) != set(places):
                seen["books"], dirty = sorted(places), True
    return news, dirty


async def ask_admins(tg, data, books=False):
    try:
        news, dirty = await asyncio.to_thread(find_news, data, books)
        if dirty:
            core.save(data)
        import extras
        for n in news:
            d = await adb("draft", **n)
            if "e" in d:
                continue
            for rid in extras.admins(data):
                try:
                    await tg.send_message(rid, "🔔 فيه حاجة جديدة في التطبيق. تحب أبعت إشعار للطلاب؟\n\n" + card_text(d), reply_markup=card_kb(d))
                except Exception as e:
                    core.logger.warning(f"ask {rid}: {e}")
    except Exception as e:
        core.logger.exception(f"app news: {e}")


# ==================== لوحة البوت ====================
def card_text(n):
    return (f"📌 {n['title']}\n{n['body']}\n\n👥 لمين: {who(n)}\n👆 لما يضغط: {go_name(n['go'])}"
            + ("\n🖼 معاه صورة" if n.get("img") else ""))


def card_kb(n):
    i = n["id"]
    return KB([[B("✅ ابعت دلوقتي", callback_data=f"anp:s:{i}", api_kwargs={"style": "success"})],
               [B("👥 لمين", callback_data=f"anp:T:{i}"), B("👆 يفتح إيه", callback_data=f"anp:G:{i}")],
               [B("✏️ تعديل الكلام", callback_data=f"anp:e:{i}"), B("🗑 إلغاء", callback_data=f"anp:x:{i}")]])


HOME = [[B("➕ إشعار جديد", callback_data="anp:new")], [B("🗂 آخر الإشعارات", callback_data="anp:list")],
        [B("🔙 لوحة التحكم", callback_data="admin_home")]]


async def admin_cb(update, context):
    q = update.callback_query
    if not core.is_admin(q.from_user.id, core.load()):
        return await q.answer("❌ مش مسموح", show_alert=True)
    p = q.data.split(":")

    async def show(t, kb):
        await core.safe_edit(q, t, reply_markup=kb, parse_mode=None)

    if p[0] == "anr":
        await q.answer()
        context.user_data["waiting"] = f"ap_rep:{p[1]}"
        return await q.message.reply_text(f"✏️ اكتب ردك على الطالب {p[1]}:", reply_markup=KB([[B("❌ إلغاء", callback_data="anp:c")]]))
    op = p[1]
    if op != "s":
        await q.answer()
    if op == "home":
        context.user_data.pop("waiting", None)
        on = await adb("conf", k="fcm_sa")
        return await show("🔔 إشعارات التطبيق\n\nالإشعار بيوصل لموبايلات الطلاب وبيتحفظ في الجرس جوه التطبيق.\n\n"
                          + ("🟢 الإشعارات على الموبايلات شغالة" if on else "🟠 لسه محتاجين نربط Firebase عشان توصل على شاشة الموبايل. دلوقتي بتظهر في الجرس بس.\n"
                             "الربط من: تطبيق البوت ← الإدارة ← إشعارات التطبيق"), KB(HOME))
    if op == "c":
        context.user_data.pop("waiting", None)
        return await show("تم الإلغاء", KB(HOME))
    if op == "new":
        context.user_data["waiting"] = "ap_new"
        return await show("✏️ ابعت الإشعار في رسالة واحدة:\n\nأول سطر = العنوان\nباقي السطور = الكلام\n\nولو عايز صورة، ابعت الصورة والكلام في الكابشن بتاعها.",
                          KB([[B("❌ إلغاء", callback_data="anp:home")]]))
    if op == "list":
        l = await adb("list")
        rows = [[B(f"{'✅' if n['sent'] else '📝'} {n['title']}"[:40], callback_data=f"anp:d:{n['id']}")] for n in l[:12]]
        return await show("🗂 آخر الإشعارات\n✅ اتبعت   📝 لسه مسودة" if l else "لسه مفيش إشعارات", KB(rows + [[B("🔙 رجوع", callback_data="anp:home")]]))
    i = int(p[2])
    if op == "x":
        await adb("del", id=i)
        return await show("🗑 اتلغى", KB(HOME))
    if op == "s":
        n = await asyncio.to_thread(send, i)
        await q.answer()
        if "e" in n:
            return await show("الإشعار ده اتبعت أو اتلغى قبل كده.", KB(HOME))
        return await show(sent_text(n) + "\n\n" + card_text(n), KB(HOME))
    if op in ("t", "g"):
        n = await adb("edit", id=i, **({"year": int(p[3][0]), "grp": p[3][1:]} if op == "t" else {"go": ":".join(p[3:])}))
    else:
        n = await adb("get", id=i)
    if "e" in n:
        return await show("الإشعار ده مش موجود.", KB(HOME))
    if n["sent"]:
        return await show(card_text(n) + f"\n\n✅ اتبعت {n['sent'][:16].replace('T', ' ')}",
                          KB([[B("🗑 امسحه من الجرس", callback_data=f"anp:x:{i}")], [B("🔙 رجوع", callback_data="anp:list")]]))
    if op == "T":
        rows = [[B("🌍 كل الطلاب", callback_data=f"anp:t:{i}:0")]]
        for y, name in appacc.YEARS.items():
            rows.append([B(name, callback_data=f"anp:t:{i}:{y}")] + ([B(g, callback_data=f"anp:t:{i}:{y}{g}") for g in ("أب" if y == 4 else "أبج")] if y < 5 else []))
        return await show("👥 الإشعار يروح لمين؟\nاضغط الفرقة كلها أو مجموعة منها.", KB(rows + [[B("🔙 رجوع", callback_data=f"anp:d:{i}")]]))
    if op == "G":
        rows = [[B(v, callback_data=f"anp:g:{i}:{k}")] for k, v in GO.items()]
        rows.append([B("🔗 لينك", callback_data=f"anp:L:{i}")])
        return await show("👆 لما الطالب يضغط على الإشعار يفتحله إيه؟", KB(rows + [[B("🔙 رجوع", callback_data=f"anp:d:{i}")]]))
    if op in ("e", "L"):
        context.user_data["waiting"] = f"ap_{'edit' if op == 'e' else 'link'}:{i}"
        return await show("✏️ ابعت الكلام الجديد (أول سطر العنوان):" if op == "e" else "🔗 ابعت اللينك:",
                          KB([[B("🔙 رجوع", callback_data=f"anp:d:{i}")]]))
    context.user_data.pop("waiting", None)
    await show(card_text(n), card_kb(n))


async def on_message(update, context):
    m = update.message
    if not m or not core.is_admin(update.effective_user.id, core.load()):
        return
    w, txt = context.user_data.get("waiting") or "", (m.text or m.caption or "").strip()
    r = MARK.search((m.reply_to_message.text or "")) if m.reply_to_message else None
    if r and not w.startswith("ap_"):
        w = f"ap_rep:{r[1]}"
    if not isinstance(w, str) or not w.startswith("ap_"):
        return
    kind, _, arg = w.partition(":")
    if not txt:
        await m.reply_text("⚠️ لازم يكون فيه كلام مكتوب. ابعته تاني.")
        raise ApplicationHandlerStop
    if kind == "ap_link" and not re.match(r"https?://\S+$", txt):
        await m.reply_text("⚠️ ده مش لينك. لازم يبدأ بـ https://")
        raise ApplicationHandlerStop
    context.user_data.pop("waiting", None)
    if kind == "ap_rep":
        await m.reply_text(await asyncio.to_thread(reply, arg, txt))
        raise ApplicationHandlerStop
    if kind == "ap_link":
        n = await adb("edit", id=int(arg), go=txt)
    else:
        title, _, body = txt.partition("\n")
        f = {"title": title.strip(), "body": body.strip()}
        if m.photo:
            ph = next((x for x in reversed(m.photo) if (x.file_size or 0) < 400_000), m.photo[0])
            f["img"] = base64.b64encode(bytes(await (await ph.get_file()).download_as_bytearray())).decode()
        n = await adb("draft", **f) if kind == "ap_new" else await adb("edit", id=int(arg), **f)
    await m.reply_text("⚠️ الإشعار ده اتبعت أو اتلغى." if "e" in n else card_text(n), reply_markup=None if "e" in n else card_kb(n))
    raise ApplicationHandlerStop


# ==================== لوحة تطبيق البوت ====================
async def panel(body, owner):
    op = body.get("op")
    if op == "save":
        f = {k: body[k] for k in ("title", "body", "go", "year", "grp", "img") if k in body}
        f["title"] = str(f.get("title") or "").strip()
        if not f["title"]:
            return {"error": "empty"}
        n = await adb("edit", id=body["id"], **f) if body.get("id") else await adb("draft", **f)
        if "e" in n:
            return {"msg": "الإشعار ده اتبعت أو اتلغى قبل كده"}
        body = {"op": "send", "id": n["id"]} if body.get("send") else body
        op = body["op"]
    msg = None
    if op == "send":
        n = await asyncio.to_thread(send, body["id"])
        msg = "الإشعار ده اتبعت قبل كده" if "e" in n else sent_text(n)
    elif op == "del":
        await adb("del", id=body["id"])
    elif op == "fcm":
        if not owner:
            return {"error": "admin"}
        err = await asyncio.to_thread(setup_firebase, body.get("f1") or "", body.get("f2") or "")
        msg = err or "✅ Firebase اتربط. قول لـ Claude «ربطت Firebase» عشان يطلع نسخة التطبيق اللي بتستقبل الإشعارات."
    elif op == "inbox":
        return {"l": await adb("inbox"), "y": appacc.YEARS}
    elif op == "reply":
        msg = await asyncio.to_thread(reply, body["phone"], str(body.get("text") or "").strip()[:2000])
    if op in ("thread", "reply"):
        return {"l": await adb("thread", phone=body["phone"]), "msg": msg}
    return {"l": await adb("list"), "msg": msg, "go": GO, "y": appacc.YEARS, "fcm": bool(await adb("conf", k="fcm_sa")), "owner": owner}
