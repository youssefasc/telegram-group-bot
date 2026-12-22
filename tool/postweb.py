"""بعد بناء الويب: أحجام الملفات لشريط التحميل + كاش."""
import json, os
b = "build/web/"; z = lambda p: str(os.path.getsize(b + p))
s = open(b + "index.html", encoding="utf8").read()
s = s.replace("__MAIN__", z("main.dart.js")).replace("__CK_CHROMIUM__", z("canvaskit/chromium/canvaskit.wasm")).replace("__CK__", z("canvaskit/canvaskit.wasm"))
open(b + "index.html", "w", encoding="utf8").write(s)
h = lambda src, v: {"source": src, "headers": [{"key": "Cache-Control", "value": v}]}
json.dump({"headers": [h("/canvaskit/(.*)", "public, max-age=604800"), h("/assets/(.*)", "public, max-age=3600"),
                       h("/main.dart.js", "public, max-age=60, stale-while-revalidate=600")]}, open(b + "vercel.json", "w"))
