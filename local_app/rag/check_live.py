"""Checks the running app's SOP playbook endpoint and one delivered brief.
Run from local_app/ with the app running:  python rag/check_live.py [port]"""
import json
import sys
import urllib.error
import urllib.request

PORT = sys.argv[1] if len(sys.argv) > 1 else "8000"
BASE = f"http://127.0.0.1:{PORT}"


def post(path, body):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


sys.path.insert(0, ".")
sys.path.insert(0, "generated")
import kiro_core as core  # noqa: E402

rows = core.score_dataset(core.load_dataset("paris", 8), (34, 33, 33), 8)
top = rows[0]
s, pb = post("/api/playbook", {"city": "paris", "res": 8, "weights": [34, 33, 33], "h3": top["h3"]})
print("playbook ->", s, "| hexagon", pb.get("h3"), "rank", pb.get("rank"), "lead", pb.get("dept"))
for sec in ("officials", "residents", "longterm"):
    print(f"  {pb['titles'][sec]}")
    for a in pb["sections"][sec]:
        print(f"    - {a['label']}: {a['text'][:95]}... [{', '.join(a['sources'])}]")
print("  sources:", list(pb["sources"]))
print("bad h3 ->", post("/api/playbook", {"city": "paris", "res": 8, "weights": [34, 33, 33], "h3": "../etc"})[0],
      "| unknown hex ->", post("/api/playbook", {"city": "paris", "res": 8, "weights": [34, 33, 33], "h3": "8" * 15})[0],
      "| bad weights ->", post("/api/playbook", {"city": "paris", "res": 8, "weights": [0, 0, 0], "h3": top["h3"]})[0])

s, out = post("/api/send-brief", {"city": "paris", "res": 8, "weights": [34, 33, 33], "top_n": 5, "to": ["medical"]})
r = out["results"][0]
print("send medical ->", s, r["status"], r["pdf_url"])
with urllib.request.urlopen(BASE + r["pdf_url"], timeout=30) as resp:
    pdf = resp.read()
import fitz  # noqa: E402
text = " ".join(p.get_text() for p in fitz.open(stream=pdf, filetype="pdf")).replace("\n", " ")
for needle in ("A. Emergency heatwave response: for city officials", "B. Emergency heatwave response: for residents",
               "C. Long-term equity", "call 112", "[ERC-2021-FA", "SOP sources"):
    print(f"  PDF has {needle!r}: {needle in text}")
print("  US terms present:", any(t in text for t in ("LIHEAP", "Justice40", "call 211")))
open(sys.argv[2] if len(sys.argv) > 2 else "live_brief.pdf", "wb").write(pdf)
