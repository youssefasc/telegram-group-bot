# إعادة تسمية ملفات المكتبة: ينزل الملف من تيليجرام ويرفعه تاني باسم المادة (بيشتغل على سيرفر Vercel)
import os, io, time, re
import bot

_CLI = None

async def _client():
    global _CLI
    if _CLI is None:
        from pyrogram import Client
        _CLI = Client("ren", api_id=2040, api_hash="b18441a1ff607e10a989891a5462e627",
                      bot_token=bot.BOT_TOKEN, in_memory=True, no_updates=True)
        await _CLI.start()
    return _CLI

def _safe(n):
    n = re.sub(r'[\\/:*?"<>|]', " ", n).strip()
    return (n or "كتاب") + ".pdf"

async def run(budget=230):
    t0 = time.time()
    bot.refresh_if_stale()
    data = bot.load()
    nodes = data["library"]["nodes"]
    todo = {}
    for n in nodes.values():
        for f in n.get("files", []):
            if f.get("type", "document") == "document" and "file_id" in f and not f.get("renamed"):
                todo.setdefault(f["file_id"], f["name"])
    done, errs = 0, []
    cli = await _client() if todo else None
    for fid, name in todo.items():
        if time.time() - t0 > budget:
            break
        try:
            buf = await cli.download_media(fid, in_memory=True)
            buf = io.BytesIO(buf.getvalue()); buf.name = _safe(name)
            m = await cli.send_document(int(bot.ADMIN_ID), buf, file_name=buf.name, disable_notification=True)
            new = m.document.file_id
            await m.delete()
            data = bot.load()
            for n in data["library"]["nodes"].values():
                for f in n.get("files", []):
                    if f.get("file_id") == fid:
                        f["file_id"] = new; f["renamed"] = True
            bot.save(data); bot.flush()
            done += 1
        except Exception as e:
            errs.append(f"{name}: {e}"[:150])
    left = len(todo) - done
    return f"done={done} left={left} errs={errs}"
