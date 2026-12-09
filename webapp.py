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

    return {"error": "unknown"}


async def image(app, fid):
    """بروكسي لصور الجداول (file_id → صورة) عشان تظهر جوه التطبيق."""
    f = await app.bot.get_file(fid)
    return bytes(await f.download_as_bytearray())


async def setup_menu(app, base):
    from telegram import MenuButtonWebApp, WebAppInfo
    await app.bot.set_chat_menu_button(menu_button=MenuButtonWebApp("📱 التطبيق", WebAppInfo(base + APP_PATH)))
