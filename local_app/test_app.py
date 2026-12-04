# Calls a running app (python app.py 8765) the way the map button does.  Run: python test_app.py [port]
import json, sys, time, urllib.request, urllib.error
port = sys.argv[1] if len(sys.argv) > 1 else "8765"
B = f"http://127.0.0.1:{port}"

def req(path, data=None, ctype="application/json"):
    r = urllib.request.Request(B + path, data=None if data is None else (data if isinstance(data, bytes) else json.dumps(data).encode()),
                               headers={"Content-Type": ctype} if data is not None else {})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()

for _ in range(30):
    try:
        urllib.request.urlopen(B + "/api/mailboxes", timeout=2); break
    except Exception:
        time.sleep(1)
s, body = req("/")
page = body.decode()
print("GET / ->", s, "| button present:", "Send to Officials" in page, "| dialog present:", 'id="send-modal"' in page)
good = {"city": "athens", "res": 8, "weights": [62, 33, 5], "top_n": 5, "to": ["fire", "medical"], "scenario": "map sliders"}
s, body = req("/api/send-brief", good)
print("send ->", s, json.loads(body))
res = json.loads(body)["results"]
s, pdf = req(res[0]["pdf_url"])
print("pdf download ->", s, pdf[:5])
print("mailboxes ->", req("/api/mailboxes")[1].decode())
print("mailbox page ->", req("/mailbox")[0])
print("--- rejections")
for label, payload in [("unknown city", dict(good, city="gotham")), ("bad weight", dict(good, weights=[1, 2, "x"])),
                       ("zero weights", dict(good, weights=[0, 0, 0])), ("top_n 99", dict(good, top_n=99)),
                       ("unknown official", dict(good, to=["mayor"])), ("negative", dict(good, weights=[-5, 50, 50]))]:
    print(f"{label:17s}", req("/api/send-brief", payload)[0])
print("wrong content-type", req("/api/send-brief", json.dumps(good).encode(), "text/plain")[0])
print("traversal         ", req("/files/fire.chief@mock-city.example/..%2F..%2Fapp.py")[0], req("/files/..%2Fapp.py")[0])
print("unlisted file     ", req("/files/fire.chief@mock-city.example/nothing.pdf")[0])
print("--- approval (workflow engine only)")
WATER = "water.director@mock-city.example"
count_before = json.loads(req("/api/mailboxes")[1])[WATER]
s, body = req("/api/send-brief", dict(good, approval=True, to=["water"]))
data = json.loads(body)
if data.get("waiting_for_approval"):
    paused_count = json.loads(req("/api/mailboxes")[1])[WATER]
    print("paused ->", s, "| pending:", [p["dept"] for p in data["pending"]], "| nothing sent while paused:", paused_count == count_before)
    print("review pdf ->", req(data["pending"][0]["pdf_url"])[0])
    print("bad thread id ->", req("/api/approve", {"thread_id": "../x", "approve": True})[0],
          "| unknown id ->", req("/api/approve", {"thread_id": "0" * 32, "approve": True})[0],
          "| approve not bool ->", req("/api/approve", {"thread_id": data["thread_id"], "approve": "yes"})[0])
    s, body = req("/api/approve", {"thread_id": data["thread_id"], "approve": True})
    print("approve ->", s, [(r["dept"], r["status"].split(" ")[0], r["cover_note"]) for r in json.loads(body)["results"]],
          "| water +1:", json.loads(req("/api/mailboxes")[1])[WATER] == count_before + 1)
    print("approve twice ->", req("/api/approve", {"thread_id": data["thread_id"], "approve": True})[0])
    s, body = req("/api/send-brief", dict(good, approval=True, to=["fire"]))
    s, body = req("/api/approve", {"thread_id": json.loads(body)["thread_id"], "approve": False})
    print("reject ->", s, [(r["dept"], r["status"].split(":")[0]) for r in json.loads(body)["results"]])
    print("mailboxes ->", req("/api/mailboxes")[1].decode())
else:
    print("legacy engine: approval flag ignored ->", s, "| /api/approve ->", req("/api/approve", {"thread_id": "0" * 32, "approve": True})[0])
