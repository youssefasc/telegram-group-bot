# استرجاع البيانات من رسايل شات الأدمن (مرة واحدة بعد حادثة مسح البيانات)
import re, copy
import bot as core

FIX = {"لغة E د عبد المنعم زمزم.pdf": "مصطلحات قانونية E", "مصطلحات_اللغة_الفرنسيه_د_رجب_كريم.pdf": "مصطلحات قانونية بلغة فرنسية",
       "كتاب_مقرر_القانون_الدولي_العام_كامل_.pdf": "القانون الدولي العام", "القانون الاداري د.رجب طاجن.pdf": "الاداري",
       "علاقات أقتصادية_مجموعة_أ .pdf": "نقود وبنوك", "كتاب_القانون_التجاري_د_سامي_عبد_الباقي_.pdf": "القانون التجاري",
       "العقود الاداريه د.جابر نصار ٢٠١٩.pdf": "العقود الادارية", "كتاب_التامينات_الاجتماعية_مجموعه_أ_.pdf": "التشريعات الاجتماعية",
       "قانون_التجارة_البحرية_المصرية_أ_د_سامي_عبد_الباقي_و_أ_د_خليل_فيكتور.pdf": "القانون البحري والجوي",
       "كتاب_اللغة_الإنجليزية_دكتور_عبدالمنعم_زمزم_1.pdf": "مادة بلغة انجليزية",
       "المصطلحات_و_الجمل_اللغة_الفرنسية_مجموعة_أ.pdf": "مادة بلغة فرنسية", "أصول_الفقه_الإسلامي_أ_د_عبد_العزيز_سمك.pdf": "اصول الفقه"}
GROUPS = {"-1002261931044": "حقوق القاهرة الفرقة الثانية", "-1001551694736": "حقوق القاهرة الفرقة الثالثة",
          "-1001812391067": "حقوق القاهرة الفرقة الرابعة"}


def run():
    import libreview, library, answers
    rows = core._rpc("tgbot_scan_get", {"p_secret": core.STORE_SECRET}) or []
    R = {r["id"]: r for r in rows}
    core._CACHE = None
    data = core.load()
    rep = []

    # ---------- المكتبة ----------
    tmp = {}
    lib = {"enabled": True, "text": "📚 *مكتبة الكتب*", "caption": "",
           "nodes": {"root": {"title": "📚 مكتبة الكتب", "children": [], "files": []}}, "next": 1}
    tmp["library"] = lib
    n = 0
    for r in rows:
        t = r.get("t", "")
        if "doc" not in r or "كتاب للمراجعة" not in t or "اتخطى" in t:
            continue
        name = re.search(r"📄 (.*)", t).group(1).strip()
        year = re.search(r"🎓 (.*)", t).group(1).strip()
        groups = [g.strip() for g in re.search(r"المجموعات: (.*)", t).group(1).split("،") if g.strip() not in ("—", "")]
        subj = re.search(r"المادة: (.*)", t).group(1).strip()
        if subj == "—":
            subj = FIX.get(name)
        if not subj or not groups:
            continue
        ynid = libreview.year_node(lib, year)
        for g in groups:
            gn = libreview.group_node(lib, ynid, g)
            sn = next((x for x in lib["nodes"][gn]["children"] if libreview.same(lib["nodes"][x]["title"], subj)), None) \
                or library.new_node(lib, gn, subj)
            fl = lib["nodes"][sn]["files"]
            if not any(f["file_id"] == r["doc"][0] for f in fl):
                fl.append({"type": "document", "file_id": r["doc"][0], "name": lib["nodes"][sn]["title"], "orig": name})
                n += 1
    data["library"] = lib
    rep.append(f"library placements={n}")

    # ---------- مفتاح Gemini ----------
    for r in rows:
        m = re.match(r"/set\w+\s+(\S{20,})", r.get("t", ""))
        if m:
            data["gemini_key"] = m.group(1)
    rep.append("gemini=" + ("yes" if data.get("gemini_key") else "no"))

    # ---------- المستخدمين ----------
    users = data.setdefault("users", {})
    for r in rows:
        t = r.get("t", "")
        if "مستخدم جديد" in t or "اقتراح/شكوى" in t:
            uid = re.search(r"🆔 (\d+)", t)
            if uid and uid.group(1) not in users:
                nm = re.search(r"👤 (.*)", t)
                un = re.search(r"📛 @(\S+)", t)
                users[uid.group(1)] = {"name": nm.group(1).strip() if nm else "", "username": un.group(1) if un else "",
                                       "joined": "2026-12-01T00:00:00"}
    users.setdefault(str(core.ADMIN_ID), {"name": "Youssef", "username": "", "joined": "2026-12-01T00:00:00"})
    rep.append(f"users={len(users)}")

    # ---------- دليل الطالب ----------
    a = answers.get(data)
    P = a["pages"]
    ph = lambda i: R[i]["photo"]
    tables = {"p_table1": [344, 346, 349], "p_table2": [351, 353, 355], "p_table3": [357, 359, 361], "p_table4": [363, 365]}
    for pid, ids in tables.items():
        names = ["مجموعة أ", "مجموعة ب", "مجموعة ج"][:len(ids)]
        btns = [{"text": nm, "photo": [ph(i)]} for nm, i in zip(names, ids)]
        P[pid]["buttons"] = [list(reversed(btns)), [{"text": "حذف هذه الرسالة ❌", "delete": True}]]
    P["p_table_en"]["buttons"][0][0]["photo"] = [ph(367), ph(369), ph(370), ph(371)]
    P["p_exams"] = {"text": "📝 جداول الامتحانات\nاختار الجدول 👇", "buttons": [
        [{"text": "📝 امتحانات الترم الأول 2026-2027", "photo": [ph(549), ph(550)]}],
        [{"text": "🔁 امتحانات الدور التاني (التخلفات)", "photo": [ph(551), ph(552), ph(553)]}],
        [{"text": "حذف هذه الرسالة ❌", "delete": True}]]}
    w = P["p_words"]["buttons"]
    for i, row in enumerate(w):
        if any(b.get("page") == "p_table" for b in row):
            w[i] = [{"text": "📝 جداول الامتحانات", "page": "p_exams"}, {"text": "🗓️ جدول المحاضرات", "page": "p_table"}]
    if not any(t["id"] == "t10" for t in a["triggers"]):
        a["triggers"].append({"id": "t10", "keywords": ["امتحانات", "امتحان", "الامتحانات"], "page": "p_exams", "where": "all", "on": True})

    def links(mid):
        out = []
        for line in R[mid]["t"].splitlines():
            if "=" in line:
                t, u = line.split("=", 1)
                out.append({"text": t.strip(), "url": u.strip()})
        return out

    def ch_page(text, lst):
        d = {b["text"]: b for b in lst}
        g = [d[k] for k in d if k.startswith("مجموعة")]
        sec = [b for k, b in d.items() if "سكاشن" in k]
        qz = [b for k, b in d.items() if "كويز" in k]
        chat = [b for k, b in d.items() if "شات" in k]
        main = [b for k, b in d.items() if "كلية" in k]
        return {"text": text, "buttons": [list(reversed(g)), qz + sec, chat, main,
                                          [{"page": "p_ch", "text": "🔙 رجوع"}], [{"text": "حذف هذه الرسالة ❌", "delete": True}]]}
    P["p101"] = ch_page(R[458]["t"], links(460) + links(462))
    P["p100"] = ch_page(R[446]["t"], links(448) + links(450))
    c1 = P["p_ch1"]
    c1["text"] = R[443]["t"]
    for row in c1["buttons"]:
        for b in row:
            b["text"] = b["text"].replace("الفرقة الاولي", "الفرقة الرابعة")
            if b["text"] == "مجموعة ج":
                b["text"] = "مجموعة أ - ب"
    P["p_ch"]["buttons"] = [[{"page": "p101", "text": "الفرقة الثانية"}], [{"page": "p100", "text": "الفرقة الثالثة"}],
                            [{"page": "p_ch1", "text": "الفرقة الرابعة"}], [{"text": "حذف هذه الرسالة ❌", "delete": True}]]
    a["next"] = max(a.get("next", 100), 102)

    # ---------- الاشتراك الإجباري ----------
    import forcesub
    fs = forcesub.get(data)
    fs["folder"] = "https://t.me/addlist/S-_xcD5uYI81Mjdk"
    fs["text"] = R[485]["t"]
    for u in ("FOlCUMI", "LawSections"):
        if u not in fs.setdefault("extra", []):
            fs["extra"].append(u)

    # ---------- الجروبات ----------
    for gid, title in GROUPS.items():
        g = core.get_group(data, gid)
        g["title"] = g.get("title") or title
        g.update(welcome_enabled=True, welcome_once=True, anti_links=True, anti_username=True, anti_forward=True,
                 anti_links_action="delete", anti_username_action="delete", anti_forward_action="delete")
    rep.append(f"groups={len(data['groups'])}")

    core.save(data)
    core.flush()
    return rep
