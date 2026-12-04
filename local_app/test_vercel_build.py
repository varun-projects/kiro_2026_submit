"""Emulates Vercel routing for ../vercel/ (static public/, rewrites, one handler per api/*.py) and checks the demo.
Run from local_app/ after build_vercel.py:   python test_vercel_build.py"""
import base64
import importlib.util
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERCEL = Path(__file__).resolve().parent.parent / "vercel"
os.environ["HVI_TMP"] = tempfile.mkdtemp(prefix="hvi_vercel_")     # stands in for /tmp
CFG = json.loads((VERCEL / "vercel.json").read_text())
REWRITES = {r["source"]: r["destination"] for r in CFG["rewrites"]}
_MODS = {}


def api_handler(name):
    if name not in _MODS:
        path = VERCEL / "api" / f"{name}.py"
        if not path.is_file():
            return None
        spec = importlib.util.spec_from_file_location(f"vercel_api_{name}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MODS[name] = mod.handler
    return _MODS[name]


class Router(BaseHTTPRequestHandler):
    disable_nagle_algorithm = True   # same Windows fix as app.py / mail_api: one buffered write per response
    wbufsize = 1 << 16

    def log_message(self, *a):
        pass

    def _route(self, method):
        path = REWRITES.get(self.path.split("?")[0], self.path.split("?")[0])
        if path.startswith("/api/"):
            h = api_handler(path[len("/api/"):])
            if h is None:
                return self._static(None)
            self.__class__ = h                     # hand this request to the function's handler class
            return getattr(self, method)()
        return self._static(path)

    def _static(self, path):
        f = VERCEL / "public" / ("index.html" if path in ("/", None) else path.lstrip("/"))
        if path is None or not f.is_file() or VERCEL / "public" not in f.resolve().parents:
            self.send_response(404); self.end_headers(); return
        data = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._route("do_GET")

    def do_POST(self):
        self._route("do_POST")


srv = ThreadingHTTPServer(("127.0.0.1", 0), Router)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{srv.server_address[1]}"


def call(path, body=None, ctype="application/json"):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    req = urllib.request.Request(B + path, data=data, headers={"Content-Type": ctype} if data is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


ok = True


def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"[{'ok' if cond else 'FAIL'}] {label} {detail}")


s, page = call("/")
check("index.html served", s == 200 and b"Send to Officials" in page and b"window.HVI_HOSTED = true" in page)
s, body = call("/api/health")
check("health", s == 200, body.decode()[:80])

sys.path.insert(0, str(VERCEL / "lib" / "generated"))
import kiro_core as core  # noqa: E402
top = core.score_dataset(core.load_dataset("paris", 8), (34, 33, 33), 8)[0]["h3"]
s, body = call("/api/playbook", {"city": "paris", "res": 8, "weights": [34, 33, 33], "h3": top})
pb = json.loads(body)
check("playbook", s == 200 and pb["sections"]["residents"][0]["id"] == "RES-HEATSTROKE", f"h3 {top}, sources {list(pb.get('sources', {}))}")

s, body = call("/api/send-brief", {"city": "athens", "res": 8, "weights": [62, 33, 5], "top_n": 5,
                                   "to": ["fire", "water", "medical"], "approval": True})
out = json.loads(body)
check("send-brief (rewrite + workflow)", s == 200 and out.get("hosted"), f"llm: {out.get('llm')}")
for r in out.get("results", []):
    pdf = base64.b64decode(r.get("pdf_b64", ""))
    check(f"  {r['dept']} delivered with inline PDF", r["status"].startswith("delivered") and pdf.startswith(b"%PDF"),
          f"{len(pdf)} bytes, note {r['cover_note']}")
s, body = call("/mailbox")
check("mailbox page (rewrite)", s == 200 and b"/api/mail/fire" in body and body.count(b"class='msg'") >= 3)
s, body = call("/api/mailbox_json")
counts = {k: len(v) for k, v in json.loads(body)["mailboxes"].items()}
check("mailbox json", s == 200 and all(v >= 1 for v in counts.values()), str(counts))

for label, payload, expect in [("unknown city", {"city": "gotham", "res": 8, "weights": [1, 1, 1], "top_n": 5, "to": []}, 400),
                               ("zero weights", {"city": "paris", "res": 8, "weights": [0, 0, 0], "top_n": 5, "to": []}, 400),
                               ("bad h3", None, 400)]:
    if payload is None:
        s, _ = call("/api/playbook", {"city": "paris", "res": 8, "weights": [34, 33, 33], "h3": "../x"})
    else:
        s, _ = call("/api/send-brief", payload)
    check(f"reject {label}", s == expect, f"HTTP {s}")
s, _ = call("/api/send-brief", b"{}", "text/plain")
check("reject non-JSON", s == 415)
s, _ = call("/api/send-brief", b"[1]")
check("reject non-object", s == 400)
s, _ = call("/api/playbook")
check("GET on POST-only function", s == 405)
s, _ = call("/../lib/hosted.py")
check("no access to lib/ via static", s == 404)
size = sum(p.stat().st_size for p in VERCEL.rglob("*") if p.is_file()) // 1024
print(f"vercel/ size: {size} KB")
print("ALL OK" if ok else "PROBLEMS FOUND")
srv.shutdown()
