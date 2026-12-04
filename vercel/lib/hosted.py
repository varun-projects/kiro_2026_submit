"""Serverless backend for the hosted demo (Vercel). Same code paths as app.py, adapted to short-lived functions:

- Writable storage is /tmp only, so briefs and the mock mailboxes live under /tmp and reset when the instance is
  recycled.
- The mock mail API runs inside the function process on a loopback port, started once per warm instance. Each
  delivery is still POSTed to /api/mail/<dept> and read back with that department's token.
- The review-before-sending pause is not offered: a paused LangGraph run cannot be resumed reliably by a later
  request that may land on another instance.
- PDFs are returned base64-encoded in the response, so the browser can open them without a second request.
- LLM cover notes: Kiro CLI is not installed on Vercel, so the template is used unless HVI_LLM_PROVIDER=gemini and
  GEMINI_API_KEY are set as Vercel environment variables.
"""
import base64
import importlib.util
import json
import os
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(os.environ.get("HVI_TMP", "/tmp"))
os.environ.setdefault("HVI_OUTBOX", str(TMP / "hvi_outbox"))
os.environ.setdefault("HVI_DATA_DIR", str(HERE / "data" / "sample"))
sys.path.insert(0, str(HERE / "generated"))
sys.path.insert(0, str(HERE))

import kiro_core as core  # noqa: E402
import rag  # noqa: E402

MAX_BODY = 10_000
_ENGINE = {"wf": None, "client": None, "lock": threading.Lock(), "llm": None}


def _engine():
    """Start the in-process mail API and build the workflow once per warm instance."""
    with _ENGINE["lock"]:
        if _ENGINE["wf"] is None:
            from workflow import MailClient, Workflow, llm, nodes
            spec = importlib.util.spec_from_file_location("hvi_mail_server", HERE / "mail_api" / "server.py")
            mail_server = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mail_server)
            httpd, tokens = mail_server.create_server(0, TMP / "hvi_mail")   # port 0: any free loopback port
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            client = MailClient(f"http://127.0.0.1:{httpd.server_address[1]}", tokens)
            writer = llm.make_writer()
            nodes.set_cover_note_writer(writer)
            _ENGINE.update(wf=Workflow(client, approval=False), client=client, llm=llm.describe(writer))
    return _ENGINE["wf"], _ENGINE["client"]


def _index_meta():
    return json.loads((core.DATA_DIR / "index.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- handlers' logic (status, body)
def playbook(raw):
    """Same contract as app.py POST /api/playbook."""
    import app as local_app            # reuse the tested implementation
    return local_app.playbook_for_hex(raw)


def send_brief(raw):
    """Map dialog -> LangGraph workflow -> mock mailboxes. Returns PDFs inline (base64)."""
    raw = dict(raw)
    raw.pop("approval", None)          # no review pause on the hosted demo
    wf, _ = _engine()
    w = raw.get("weights")
    label = (f"weights {w[0]:g}/{w[1]:g}/{w[2]:g}" if isinstance(w, list) and len(w) == 3
             and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in w) else "weights n/a")
    query = f"Sent from the hosted map: {raw.get('city')} res {raw.get('res')}, {label}, top {raw.get('top_n')}"[:200]
    out = wf.run({"params": raw, "query": query})
    if out["status"] == "error":
        return 400, {"error": out["error"]}
    results = []
    for r in out["results"]:
        item = {"dept": r["dept"], "to": r["to"], "cover_note": r.get("cover_note", "template"),
                "status": r["status"] + (f" ({r['message_id']})" if r.get("message_id") else "") + (f": {r['error']}" if r.get("error") else "")}
        if r.get("pdf_path") and Path(r["pdf_path"]).is_file():
            item["pdf_name"] = Path(r["pdf_path"]).name
            item["pdf_b64"] = base64.b64encode(Path(r["pdf_path"]).read_bytes()).decode("ascii")
        results.append(item)
    return 200, {"results": results, "warnings": out["warnings"], "weights_pct": out["weights_pct"],
                 "hosted": True, "llm": _ENGINE["llm"]}


def mailboxes():
    """Messages held by this warm instance (they reset when Vercel recycles it)."""
    _, client = _engine()
    return 200, {"note": "Hosted demo: mailboxes live in this serverless instance's /tmp and reset when it is recycled.",
                 "mailboxes": {d: client.list_messages(d) for d in ("fire", "water", "medical")},
                 "llm": _ENGINE["llm"]}


def mailbox_html():
    import html
    _, data = mailboxes()
    rows = []
    for dept, msgs in data["mailboxes"].items():
        addr = core.OFFICIALS[dept]["email"]
        rows.append(f"<h2>/api/mail/{html.escape(dept)} &middot; {html.escape(addr)} <small>({len(msgs)})</small></h2>")
        rows += [f"<div class='msg'><b>{html.escape(m['subject'])}</b><br><span>{html.escape(m['id'])} &middot; "
                 f"{html.escape(m['received_utc'])} &middot; {html.escape(', '.join(m['attachments']))}</span></div>" for m in msgs]
        if not msgs:
            rows.append("<p class='none'>No messages in this instance.</p>")
    page = ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>HVI mock mailboxes (hosted)</title><style>"
            "body{font-family:system-ui,sans-serif;background:#0b0f16;color:#e6edf3;max-width:860px;margin:24px auto;padding:0 16px}"
            "h2{font-size:16px;color:#7ee787;margin:24px 0 6px}small,span,.none{color:#9ca3af}"
            ".msg{background:#111827;border:1px solid #263041;border-radius:8px;padding:8px 12px;margin:6px 0}a{color:#58a6ff}"
            "</style></head><body><p><a href='/'>&larr; Back to map</a></p><h1>Simulated official mailboxes</h1>"
            f"<p class='none'>{html.escape(data['note'])} {html.escape(data['llm'] or '')}</p>" + "".join(rows) + "</body></html>")
    return page


def health():
    return 200, {"status": "ok", "cities": list(_index_meta()["cities"])}


# ---------------------------------------------------------------- BaseHTTPRequestHandler mixin for api/*.py
def make_handler(get=None, post=None):
    from http.server import BaseHTTPRequestHandler

    class Handler(BaseHTTPRequestHandler):
        disable_nagle_algorithm = True
        wbufsize = 1 << 16

        def _send(self, code, obj):
            data = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if get is None:
                return self._send(405, {"error": "method not allowed"})
            try:
                return self._send(*get())
            except Exception as exc:  # keep details out of the response
                sys.stderr.write(f"[hosted] GET failed: {exc!r}\n")
                return self._send(500, {"error": "server error"})

        def do_POST(self):
            if post is None:
                return self._send(405, {"error": "method not allowed"})
            try:
                n = int(self.headers.get("Content-Length", 0))
            except ValueError:
                n = -1
            if not 0 < n <= MAX_BODY:
                return self._send(413, {"error": "bad request size"})
            data = self.rfile.read(n)
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                return self._send(415, {"error": "JSON required"})
            try:
                raw = json.loads(data)
                if not isinstance(raw, dict):
                    return self._send(400, {"error": "request must be a JSON object"})
                return self._send(*post(raw))
            except (ValueError, TypeError, KeyError) as exc:
                return self._send(400, {"error": str(exc)[:200]})
            except Exception as exc:
                sys.stderr.write(f"[hosted] POST failed: {exc!r}\n")
                return self._send(500, {"error": "could not build or deliver the briefs"})

        def log_message(self, fmt, *args):
            sys.stderr.write("[hosted] " + fmt % args + "\n")

    return Handler
