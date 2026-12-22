"""بيظبط ملفات أندرويد والويب اللي flutter create بيعملها."""
import re
p = "android/app/src/main/AndroidManifest.xml"; s = open(p, encoding="utf8").read()
s = re.sub(r'android:label="[^"]*"', 'android:label="كلية الحقوق جامعة القاهرة"', s)
if "permission.INTERNET" not in s:
    s = s.replace("<application", '<uses-permission android:name="android.permission.INTERNET"/>\n    <application', 1)
open(p, "w", encoding="utf8").write(s)
p = "web/index.html"; s = open(p, encoding="utf8").read()
s = re.sub(r"<title>.*?</title>", "<title>كلية الحقوق جامعة القاهرة</title>", s).replace("<html>", '<html lang="ar" dir="rtl">')
if 'name="viewport"' not in s:
    s = s.replace("<head>", '<head>\n  <meta name="viewport" content="width=device-width, initial-scale=1">\n  <meta name="robots" content="noindex">', 1)
open(p, "w", encoding="utf8").write(s)
