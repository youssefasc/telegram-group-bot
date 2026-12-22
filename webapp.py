# -*- coding: utf-8 -*-
"""📱 تطبيق البوت جوه تيليجرام (Mini App): الواجهة في app.html، وده الـ API بتاعها.
كل طلب بيتأكد من توقيع تيليجرام (initData) عشان محدش يقدر يستخدمه من بره."""
import hashlib, hmac, json, time, urllib.parse, asyncio, copy

import bot as core

APP_PATH = "/api?app=1"


# ==================== التحقق من المستخدم ====================
def verify(init_data):
    try:
        vals = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        h = vals.pop("hash", "")
        dcs = "\n".join(f"{k}={v}" for k, v in sorted(vals.items()))
        key = hmac.new(b"WebAppData", core.BOT_TOKEN.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(hmac.new(key, dcs.encode(), hashlib.sha256).hexdigest(), h):
            return None
        if time.time() - int(vals.get("auth_date", "0")) > 7 * 86400:
            return None
        return json.loads(vals.get("user", "{}"))
    except Exception:
        return None


def _pages(data):
    import answers
    a = answers.get(data)
    out = {}
    for pid, p in a["pages"].items():
        rows = []
        for r, row in enumerate(p.get("buttons", [])):
            line = []
            for c, b in enumerate(row):
                if b.get("delete"):
                    continue
                it = {"t": b.get("text", ""), "r": r, "c": c}
                if b.get("url"):
                    u = b["url"]
                    if u == "{bot}?start=books":
                        it["k"] = "lib"
                    else:
                        it.update(k="url", u=answers._url(u))
                elif b.get("page"):
                    it.update(k="page", p=b["page"])
                elif b.get("photo"):
                    it.update(k="photo", ph=[x for x in b["photo"] if x])
                elif b.get("file"):
                    it["k"] = "file"
                else:
                    continue
                if b.get("style"):
                    it["s"] = b["style"]
                line.append(it)
            if line:
                rows.append(line)
        out[pid] = {"text": p.get("text", ""), "rows": rows}
    return out


def public(data):
    """بيانات تطبيق الأندرويد: صفحات الدليل والجداول بس، من غير أي بيانات مستخدمين أو إعدادات."""
    import answers
    pages = {}
    for pid, p in answers.get(data)["pages"].items():
        rows = []
        for row in p.get("buttons", []):
            line = []
            for b in row:
                it = {"t": b.get("text", "")}
                if b.get("url"):
                    if "{bot}" in b["url"]:
                        continue
                    # منشورات اتعملها صفحة جوه التطبيق بدل ما تفتح تيليجرام
                    inside = data.get("app_urls", {}).get(b["url"])
                    if inside in answers.get(data)["pages"]:
                        it["p"] = inside
                    else:
                        it["u"] = b["url"]
                elif b.get("page"):
                    it["p"] = b["page"]
                elif b.get("photo"):
                    it["ph"] = [x for x in b["photo"] if x]
                elif isinstance(b.get("file"), dict) and (b["file"].get("chat") or b["file"].get("file_id")):
                    import appacc
                    pf = appacc.public_file(data, b["file"])
                    if b["file"].get("chat"):
                        it["u"] = f"https://t.me/{str(b['file']['chat']).lstrip('@')}/{b['file']['msg']}"
                    if pf:
                        it["f"] = pf
                    elif "u" not in it:
                        continue
                else:
                    continue
                line.append(it)
            if line:
                rows.append(line)
        pages[pid] = {"text": p.get("text", ""), "rows": rows}
    import appacc
    return {"v": 1, "tr": data.get("translate_on", True), "pages": pages, "lib": appacc.public_lib(data)}


def _lib(data):
    import library
    lib = library.get_lib(data)
    nodes = {}
    for nid, n in lib["nodes"].items():
        nodes[nid] = {"t": n["title"], "ch": n.get("children", []),
                      "f": [f.get("name") or f.get("type", "ملف") for f in n.get("files", [])],
                      "n": library.count_files(lib, nid)}
    return {"on": lib.get("enabled", True), "nodes": nodes}


async def _gate(bot, data, uid):
    import forcesub
    fs = forcesub.get(data)
    if not fs.get("enabled") or core.is_admin(uid, data):
        return []
    try:
        return await forcesub.missing(bot, data, uid)
    except Exception:
        return []


# ==================== الأكشنز ====================
async def handle(app, body):
    user = verify(body.get("init", ""))
    if not user:
        return {"error": "auth"}
    uid = int(user["id"])
    core.refresh_if_stale()
    data = core.load()
    bot = app.bot
    if core.is_banned(uid, data):
        return {"error": "banned"}
    act = body.get("a")
    admin = core.is_admin(uid, data)

    if act == "init":
        core.logger.info(f"webapp init uid={uid} admin={admin}")
        import extras
        if extras.register(type("U", (), {"id": uid, "first_name": user.get("first_name", ""),
                                          "last_name": user.get("last_name"), "username": user.get("username"),
                                          "full_name": (user.get("first_name", "") + " " + user.get("last_name", "")).strip()})(), data):
            core.save(data)
        miss = await _gate(bot, data, uid)
        import forcesub
        fs = forcesub.get(data)
        if miss:
            return {"gate": {"miss": miss, "folder": fs.get("folder", ""), "text": fs.get("text", "")}}
        return {"user": {"id": uid, "name": user.get("first_name", "")}, "admin": admin,
                "pages": _pages(data), "lib": _lib(data), "tr": data.get("translate_on", True),
                "bot": (await bot.get_me()).username}

    # كل اللي جاي محتاج اشتراك
    if await _gate(bot, data, uid):
        return {"error": "gate"}

    if act == "file":  # كتاب من المكتبة → يتبعت في الشات
        import library
        n = library.get_lib(data)["nodes"].get(body["nid"])
        files = n["files"] if n else []
        idx = body.get("i")
        sel = files if idx is None else files[int(idx):int(idx) + 1]
        ok = await library.send_files(bot, uid, sel, library.get_lib(data).get("caption"))
        return {"ok": ok}

    if act == "pfile":  # صور الجداول أو ملف من صفحة
        import answers
        p = answers.get(data)["pages"].get(body["p"])
        b = p["buttons"][int(body["r"])][int(body["c"])]

        class _C:  # context بسيط للدالة القديمة
            pass
        ctx = _C()
        ctx.bot = bot
        if b.get("photo"):
            await answers._send_photos(ctx, uid, b, b.get("text", ""))
        elif b.get("file"):
            f = b["file"]
            import appacc
            got = data.get("app_files", {}).get(appacc.file_key(f)) or {}
            if "file_id" not in f and got.get("fid"):
                f = {"file_id": got["fid"], "type": "document", "name": b.get("text", "")}
            if "file_id" in f:
                import library
                await library.send_file(bot, uid, f, None)
            else:
                await bot.copy_message(uid, f["chat"], f["msg"])
        return {"ok": 1}

    if act == "tr":
        import extras
        out, src, tl = await extras.translate(body.get("text", "")[:4000], body.get("tl") or None)
        return {"out": out, "src": src, "tl": tl}

    if act == "suggest":
        txt = (body.get("text") or "").strip()[:3000]
        if not txt:
            return {"error": "empty"}
        un = f"@{user['username']}" if user.get("username") else "بدون يوزر"
        await bot.send_message(core.ADMIN_ID, f"📝 اقتراح/شكوى من التطبيق\n👤 {user.get('first_name','')} ({un})\n🆔 {uid}\n\n{txt}\n\n↩️ رد على الرسالة دي عشان توصله")
        return {"ok": 1}

    # ==================== الأدمن ====================
    if not admin:
        return {"error": "admin"}

    if act == "adm":
        import forcesub, posts
        chs = data.get("channels", {})
        groups = {gid: {"t": g.get("title") or gid, "w": g.get("welcome_enabled", False)}
                  for gid, g in data.get("groups", {}).items() if gid not in chs and gid.startswith("-")}
        fs = forcesub.get(data)
        return {"stats": {"users": len(data.get("users", {})), "groups": len(groups), "channels": len(chs),
                          "bc": data.get("stats", {}).get("broadcasts", 0)},
                "tg": {"translate_on": data.get("translate_on", True), "notify_new": data.get("notify_new", True),
                       "allow_groups": data.get("allow_groups", True), "fs": fs.get("enabled", False),
                       "lib": data.get("library", {}).get("enabled", True)},
                "groups": groups, "fs": {"list": forcesub.channels(data), "extra": fs.get("extra", []),
                                         "excluded": fs.get("excluded", []), "folder": fs.get("folder", "")},
                "posts": {k: (p.get("text") or p["type"])[:60] for k, p in posts._posts(data).items()}}

    if act == "anote":  # إشعارات التطبيق ورسايل الطلاب
        import appnote
        return await appnote.panel(body, core.is_owner(uid))

    if act == "acc":  # حسابات تطبيق الأندرويد
        import appacc, re
        if body.get("del"):
            await asyncio.to_thread(appacc.db, "adel", phone=body["del"])
        if body.get("act"):
            await asyncio.to_thread(appacc.db, "vact", v=body["act"])
        q = re.sub(r"[^\w ]", "", str(body.get("q") or "").translate(appacc._DIGITS)).strip()
        return {"s": await asyncio.to_thread(appacc.db, "stats"), "l": await asyncio.to_thread(appacc.db, "list", q=q), "w": await asyncio.to_thread(appacc.db, "vlist"), "y": appacc.YEARS}

    if act == "toggle":
        k = body["k"]
        if k == "fs":
            import forcesub
            f = forcesub.get(data)
            f["enabled"] = not f.get("enabled")
        elif k == "lib":
            import library
            l = library.get_lib(data)
            l["enabled"] = not l.get("enabled", True)
        elif k in ("translate_on", "notify_new", "allow_groups"):
            data[k] = not data.get(k, True)
        elif k.startswith("w:"):
            g = data["groups"][k[2:]]
            g["welcome_enabled"] = not g.get("welcome_enabled", False)
        core.save(data)
        return {"ok": 1}

    if act == "bcast":
        target, text = body.get("to", "users"), (body.get("text") or "").strip()
        if not text:
            return {"error": "empty"}
        ids = []
        chs = data.get("channels", {})
        if target in ("users", "all"):
            ids += list(data.get("users", {}).keys())
        if target in ("groups", "all"):
            ids += [g for g in data.get("groups", {}) if g not in chs]
        if target == "channels":
            ids += list(chs.keys())
        ids = list(dict.fromkeys(ids))

        async def one(cid):
            await bot.send_message(int(cid), text, disable_web_page_preview=True)
        sent, failed = await core._parallel_send(ids, one)
        d = core.load()
        d.setdefault("stats", {})["broadcasts"] = d["stats"].get("broadcasts", 0) + 1
        core.save(d)
        return {"sent": sent, "failed": failed}

    if act == "lib":  # إدارة المكتبة
        import library
        lib = library.get_lib(data)
        op, nid = body.get("op"), body.get("nid")
        if op == "add":
            library.new_node(lib, nid, body["title"].strip()[:60])
        elif op == "ren":
            lib["nodes"][nid]["title"] = body["title"].strip()[:60]
        elif op == "del" and nid != "root":
            library.delete_node(lib, nid)
        elif op == "fren":
            lib["nodes"][nid]["files"][int(body["i"])]["name"] = body["title"].strip()[:80]
        elif op == "fdel":
            lib["nodes"][nid]["files"].pop(int(body["i"]))
        core.save(data)
        return {"lib": _lib(data)}

    if act == "page":  # تعديل صفحات دليل الطالب
        import answers
        a = answers.get(data)
        p = a["pages"][body["p"]]
        op = body.get("op")
        if op == "text":
            p["text"] = body["text"]
        elif op == "btn":
            b = p["buttons"][int(body["r"])][int(body["c"])]
            b["text"] = body["text"]
            if body.get("url") and b.get("url") is not None:
                b["url"] = body["url"].strip()
        elif op == "bdel":
            row = p["buttons"][int(body["r"])]
            row.pop(int(body["c"]))
            if not row:
                p["buttons"].pop(int(body["r"]))
        elif op == "badd":
            new = {"text": body["text"], "url": body["url"].strip()}
            dl = [i for i, r in enumerate(p["buttons"]) if any(x.get("delete") for x in r)]
            p["buttons"].insert(dl[0] if dl else len(p["buttons"]), [new])
        core.save(data)
        return {"pages": _pages(data)}

    if act == "fs":
        import forcesub
        fs = forcesub.get(data)
        op, u = body.get("op"), (body.get("u") or "").strip().lstrip("@").replace("https://t.me/", "")
        if op == "add" and u:
            fs.setdefault("extra", []).append(u)
            fs["excluded"] = [x for x in fs.get("excluded", []) if x.lower() != u.lower()]
        elif op == "rm" and u:
            fs["extra"] = [x for x in fs.get("extra", []) if x.lower() != u.lower()]
            if u.lower() in [x.lower() for x in forcesub.bot_channels(data)]:
                fs.setdefault("excluded", []).append(u)
        elif op == "folder":
            fs["folder"] = body.get("u", "").strip()
        core.save(data)
        return {"ok": 1}

    if act == "post":  # نشر منشور محفوظ لكل القنوات أو كل الجروبات
        import posts
        p = posts._posts(data).get(body["id"])
        targets = posts._targets(data, body.get("to") == "channels")
        ok = 0
        for tid, _ in targets:
            try:
                await posts.send_post(bot, int(tid), p)
                ok += 1
            except Exception:
                pass
        return {"sent": ok, "total": len(targets)}

    # ==================== كل الإعدادات (قراءة/تعديل) ====================
    if act == "all":
        import answers, forcesub, posts, libreview
        skip = {"seen_members", "left_members", "violations", "admins_cache", "last_welcome_id"}
        chs = data.get("channels", {})
        groups = {gid: {k: v for k, v in core.get_group(data, gid).items() if k not in skip}
                  for gid in list(data.get("groups", {})) if gid not in chs and gid.startswith("-")}
        channels = {cid: core.get_channel(data, cid) for cid in list(chs)}
        a = answers.get(data)
        R = libreview.q(data)
        review = {k: {kk: i.get(kk) for kk in ("name", "year", "groups", "subject", "src")}
                  for k, i in R["items"].items() if i.get("state") == "new"}
        import groupx
        return {"groups": groups, "channels": channels, "welcome": data.get("welcome", {}),
                "banned": data.get("banned_users", []), "admins": data.get("sub_admins", []),
                "owner": core.is_owner(uid), "triggers": a["triggers"], "pagesRaw": a["pages"],
                "appPages": [p for p in dict.fromkeys(data.get("app_urls", {}).values()) if p in a["pages"]],
                "guide": {"on": a.get("guide_on", True), "text": a.get("guide_text", "🎓 دليل الطالب")},
                "posts": posts._posts(data), "review": review, "years": libreview.YEARS,
                "subjects": {y: libreview.subjects(library_get(data), y) for y in libreview.YEARS},
                "glist": {y: libreview.gl(y) for y in libreview.YEARS},
                "locks": [[k, n] for k, n, _ in groupx.LOCKS],
                "clean": {k: __import__("spam").minutes(data, k) for k in ("svc", "welcome", "admin")},
                "lib_caption": data.get("library", {}).get("caption", ""),
                "blocked": len(data.get("blocked_users", []))}

    if act == "set":  # تعديل أي إعداد: path = ["groups", gid, "welcome_text"] مثلاً
        path, val = body["path"], body.get("val")
        root = path[0]
        allowed = {"groups", "channels", "welcome", "banned_users", "answers", "posts", "library", "clean"}
        if root == "sub_admins":
            if not core.is_owner(uid):
                return {"error": "admin"}
        elif root not in allowed:
            return {"error": "path"}
        cur = data
        for k in path[:-1]:
            cur = cur[int(k)] if isinstance(cur, list) else cur.setdefault(k, {})
        last = path[-1]
        if body.get("del"):
            cur.pop(int(last) if isinstance(cur, list) else last, None)
        elif isinstance(cur, list):
            if last == "+":
                cur.append(val)
            else:
                cur[int(last)] = val
        else:
            cur[last] = val
        core.save(data)
        return {"ok": 1}

    if act == "gact":  # أكشنز الجروبات
        op, gid = body["op"], body["gid"]
        if op == "leave":
            try:
                await bot.leave_chat(int(gid))
            except Exception:
                pass
            data["groups"].pop(gid, None)
        elif op == "copy":
            src = data["groups"][gid]
            keep = {"title", "joined", "seen_members", "left_members", "violations", "last_welcome_id", "admins_cache"}
            for dst in body["to"]:
                if dst in data["groups"] and dst != gid:
                    for k, v in src.items():
                        if k not in keep:
                            data["groups"][dst][k] = copy.deepcopy(v)
        core.save(data)
        return {"ok": 1}

    if act == "page_new":
        import answers
        a = answers.get(data)
        pid = answers.new_id(a, "p")
        a["pages"][pid] = {"text": body.get("text", "صفحة جديدة"), "buttons": []}
        if body.get("from"):
            a["pages"][body["from"]].setdefault("buttons", []).append([{"text": body.get("btn", "📄 صفحة جديدة"), "page": pid}])
        core.save(data)
        return {"pid": pid}

    if act == "trig":
        import answers
        a = answers.get(data)
        op = body["op"]
        if op == "add":
            tid = answers.new_id(a, "t")
            a["triggers"].append({"id": tid, "keywords": body["kw"], "page": body["page"], "where": body.get("where", "all"), "on": True})
        else:
            t = next(x for x in a["triggers"] if x["id"] == body["id"])
            if op == "del":
                a["triggers"].remove(t)
            else:
                t.update({k: body[k] for k in ("keywords", "page", "where", "on") if k in body})
        core.save(data)
        return {"ok": 1}

    if act == "rev":  # مراجعة الكتب
        import libreview, library
        R = libreview.q(data)
        it = R["items"].get(body["id"])
        if not it:
            return {"error": "gone"}
        op = body["op"]
        if op == "show":
            await bot.send_document(uid, it["file_id"], caption=f"📚 للمراجعة: {it['name']}")
            return {"ok": 1}
        if op == "skip":
            it["state"] = "skip"
        elif op == "del":
            R["items"].pop(body["id"], None)
        elif op == "ok":
            it["year"], it["groups"], it["subject"] = body["year"], body["groups"], body["subject"].strip()
            lib = library.get_lib(data)
            ynid = libreview.year_node(lib, it["year"])
            for g in it["groups"]:
                gn = libreview.group_node(lib, ynid, g)
                sn = next((c for c in lib["nodes"][gn]["children"] if libreview.same(lib["nodes"][c]["title"], it["subject"])), None)
                if not sn:
                    sn = library.new_node(lib, gn, it["subject"])
                files = lib["nodes"][sn].setdefault("files", [])
                if not any(f.get("file_id") == it["file_id"] for f in files):
                    files.append({"type": "document", "file_id": it["file_id"], "name": lib["nodes"][sn]["title"], "orig": it["name"]})
            it["state"] = "done"
            core.save(data)
            try:
                import renamer
                await renamer.run(60)
            except Exception:
                pass
            return {"ok": 1, "lib": _lib(core.load())}
        core.save(data)
        return {"ok": 1}

    if act == "post_new":
        import posts, uuid as _u
        pid = _u.uuid4().hex[:8]
        posts._posts(data)[pid] = {"type": "text", "text": body["text"], "btns": body.get("btns", [])}
        core.save(data)
        return {"id": pid}

    if act == "post_to":
        import posts
        p = posts._posts(data)[body["id"]]
        try:
            t = body["to"]
            await posts.send_post(bot, int(t) if str(t).lstrip("-").isdigit() else t, p)
            return {"ok": 1}
        except Exception as e:
            return {"error": "send", "msg": str(e)[:120]}

    if act == "bc2":  # برودكاست كامل من التطبيق
        import broadcast
        key = body.get("to", "users")
        ids = broadcast.audience(data, key)
        rows = body.get("rows", [])
        media = data.get("_app_media", {}).get(str(uid)) if body.get("media") else None
        text = body.get("text", "")

        async def one(cid):
            kb = broadcast.build_kb(rows, data, for_group=cid < 0)
            if media:
                await bot.copy_message(cid, media["chat"], media["mid"], reply_markup=kb)
            else:
                await bot.send_message(cid, text, reply_markup=kb, parse_mode="HTML", disable_web_page_preview=True)
        if body.get("preview"):
            await one(uid)
            return {"ok": 1}
        ok, blk, fail = await broadcast.run(bot, ids, one)
        await bot.send_message(uid, broadcast.report(dict(broadcast.AUD)[key], len(ids), ok, blk, fail), parse_mode="Markdown")
        return {"sent": ok, "blk": blk, "fail": fail, "total": len(ids)}

    if act == "aud":
        import broadcast
        m = data.get("_app_media", {}).get(str(uid))
        return {"aud": {k: len(broadcast.audience(data, k)) for k, _ in broadcast.AUD},
                "ready": {k: v[0] for k, v in broadcast.ready(data).items()}, "media": bool(m), "mtype": (m or {}).get("type")}

    if act == "media_wait":  # الأدمن هيبعت ميديا للبوت تتسجل للتطبيق
        st = data.setdefault("_user_state", {}).setdefault(str(uid), {})
        st["app_media"] = 1
        core.save(data)
        await bot.send_message(uid, "📎 ابعتلي دلوقتي الصورة أو الفيديو أو الملف (بالكابشن) اللي عايز تذيعه، وبعدين ارجع للتطبيق.")
        return {"ok": 1}

    return {"error": "unknown"}


def library_get(data):
    import library
    return library.get_lib(data)


async def image(app, fid):
    """بروكسي لصور الجداول (file_id → صورة) عشان تظهر جوه التطبيق."""
    f = await app.bot.get_file(fid)
    return bytes(await f.download_as_bytearray())


async def setup_menu(app, base):
    from telegram import MenuButtonWebApp, WebAppInfo
    await app.bot.set_chat_menu_button(menu_button=MenuButtonWebApp("📱 التطبيق", WebAppInfo(base + APP_PATH)))
