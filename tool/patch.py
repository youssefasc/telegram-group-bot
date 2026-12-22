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

# الإشعارات والمايك
import json, os
s = open(p, encoding="utf8").read()
s = s.replace("<application", '<uses-permission android:name="android.permission.RECORD_AUDIO"/>\n    <application', 1)
meta = "".join(f'<meta-data android:name="com.google.firebase.messaging.{k}" android:{a}="{v}"/>\n        ' for k, a, v in (
    ("default_notification_icon", "resource", "@drawable/ic_note"), ("default_notification_color", "resource", "@color/note"),
    ("default_notification_channel_id", "value", "news")))
s = s.replace("<activity", meta + "<activity", 1)
open(p, "w", encoding="utf8").write(s)
R = "android/app/src/main/res/"
os.makedirs(R + "raw", exist_ok=True)
open(R + "drawable/ic_note.xml", "w").write("""<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
  <path android:fillColor="#FFFFFFFF" android:pathData="M12,22c1.1,0 2,-0.9 2,-2h-4c0,1.1 0.9,2 2,2zM18,16v-5c0,-3.07 -1.64,-5.64 -4.5,-6.32V4c0,-0.83 -0.67,-1.5 -1.5,-1.5s-1.5,0.67 -1.5,1.5v0.68C7.63,5.36 6,7.92 6,11v5l-2,2v1h16v-1l-2,-2z"/>
</vector>""")
x = '<color name="note">#17402F</color>'
# القيم العامة بتاعة Firebase: السيرفر بيديها للبناء بعد ما الأدمن يربط المشروع
f = json.load(open("tool/fcm.json")) if os.path.exists("tool/fcm.json") else {}
print("FIREBASE:", "on" if f else "off")
if f:
    x += "".join(f'<string name="{k}" translatable="false">{f[v]}</string>' for k, v in (
        ("google_app_id", "app_id"), ("google_api_key", "api_key"), ("gcm_defaultSenderId", "sender_id"), ("project_id", "project_id")))
    open(R + "raw/keep.xml", "w").write('<resources xmlns:tools="http://schemas.android.com/tools" tools:keep="@string/google_app_id,@string/google_api_key,@string/gcm_defaultSenderId,@string/project_id"/>')
open(R + "values/folcu.xml", "w").write(f"<resources>{x}</resources>")

# فحص lint بيقع لوحده في نسخة أدوات أندرويد الحالية، ومش بيأثر على التطبيق
g = glob.glob("android/app/build.gradle*")[0]
s = open(g).read()
s = s.replace("android {", "android {\n    lint {\n        checkReleaseBuilds = false\n    }", 1)
open(g, "w").write(s)
