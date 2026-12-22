"""بينقل كتب المكتبة الجديدة من البوت لـ GitHub Releases عشان التطبيق ينزلها."""
import json, os, subprocess, time, urllib.request as U
API = "https://telegram-group-bot-omega.vercel.app/api"
_t = [0, ""]


def tok():
    if time.time() - _t[0] > 120:
        r = U.Request(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=folcu-books",
                      headers={"Authorization": "bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
        _t[:] = [time.time(), json.load(U.urlopen(r))["value"]]
    return _t[1]


def call(q, body=b""):
    for a in range(5):
        try:
            return U.urlopen(U.Request(f"{API}?{q}", data=body, headers={"Authorization": "Bearer " + tok()}), timeout=130).read()
        except Exception as e:
            print("retry", q, e, flush=True)
            if a == 4:
                raise
            time.sleep(4 * (a + 1))


todo = call("bk=todo").decode().split()
print(len(todo), "books to copy", flush=True)
if todo and subprocess.run(["gh", "release", "view", "books"], capture_output=True).returncode:
    subprocess.run(["gh", "release", "create", "books", "--title", "books", "--notes", "ملفات المكتبة", "--latest=false"], check=True)
bad = 0
for f_ in todo:
    k, ext = f_.split(".")
    try:
        i, size = 0, 0
        with open(f_, "wb") as f:
            while True:
                b = call(f"bk={k}&i={i}")
                f.write(b); size += len(b); i += 4
                if len(b) < 4 << 20:
                    break
        if ext == "pdf" and open(f_, "rb").read(4) != b"%PDF":
            raise ValueError("not a pdf")
        subprocess.run(["gh", "release", "upload", "books", f_, "--clobber"], check=True)
        call("bk=done", json.dumps([[k, size]]).encode())
        print(k, size, flush=True)
    except Exception as e:
        bad += 1
        print("FAILED", k, e, flush=True)
    finally:
        if os.path.exists(f_):
            os.remove(f_)
call("bk=end")
raise SystemExit(1 if bad else 0)
