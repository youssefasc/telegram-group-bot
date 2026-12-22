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

# حفظ الملفات في «التنزيلات» وفتحها بالبرنامج المناسب
import glob
k = glob.glob("android/app/src/main/kotlin/**/MainActivity.kt", recursive=True)[0]
pkg = re.search(r"package (\S+)", open(k).read())[1]
open(k, "w", encoding="utf8").write("package " + pkg + open("tool/MainActivity.kt", encoding="utf8").read())
