# أداة مؤقتة لاسترجاع البيانات من رسايل شات الأدمن مع البوت
import asyncio
import bot as core
from telegram.error import RetryAfter

async def scan(app, start, end, target):
    out = []
    b = app.bot
    if start < 0:
        m = await b.send_message(core.ADMIN_ID, "🔧 جاري استرجاع بيانات البوت...", disable_notification=True)
        return [{"last": m.message_id}]
    for mid in range(start, end):
        for _ in range(3):
            try:
                m = await b.forward_message(target, core.ADMIN_ID, mid, disable_notification=True)
                r = {"id": mid, "t": m.text or m.caption or "", "fwd": bool(m.forward_origin and getattr(m.forward_origin, "type", "") != "user") }
                if m.forward_origin:
                    o = m.forward_origin
                    r["from"] = getattr(getattr(o, "sender_user", None), "id", None) or getattr(getattr(o, "chat", None), "username", None) or getattr(o, "sender_user_name", None)
                if m.document:
                    r["doc"] = [m.document.file_id, m.document.file_name, m.document.file_size]
                if m.photo:
                    r["photo"] = m.photo[-1].file_id
                if m.reply_markup:
                    r["kb"] = m.reply_markup.to_dict()
                if m.entities or m.caption_entities:
                    r["html"] = m.text_html if m.text else m.caption_html
                ents = m.entities or m.caption_entities or []
                urls = [e.url for e in ents if e.url]
                if urls:
                    r["urls"] = urls
                out.append(r)
                try:
                    await b.delete_message(target, m.message_id)
                except Exception:
                    pass
                break
            except RetryAfter as e:
                await asyncio.sleep(e.retry_after + 1)
            except Exception as e:
                if "message to forward not found" not in str(e).lower():
                    out.append({"id": mid, "err": str(e)[:80]})
                break
    core._rpc("tgbot_scan_put", {"p_secret": core.STORE_SECRET, "p_rows": out})
    return [len(out)]
