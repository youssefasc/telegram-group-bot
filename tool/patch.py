"""بيظبط ملفات أندرويد والويب اللي flutter create بيعملها."""
import re
p = "android/app/src/main/AndroidManifest.xml"; s = open(p, encoding="utf8").read()
s = re.sub(r'android:label="[^"]*"', 'android:label="كلية الحقوق جامعة القاهرة"', s)
if "permission.INTERNET" not in s:
    s = s.replace("<application", '<uses-permission android:name="android.permission.INTERNET"/>\n    <application', 1)
open(p, "w", encoding="utf8").write(s)
import shutil
for f in ("index.html", "flutter_bootstrap.js"):
    shutil.copy("tool/web/" + f, "web/" + f)
