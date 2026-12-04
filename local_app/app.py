"""Frankenstein HVI local app.

Serves the 3D map on http://127.0.0.1:8000 and adds a "Send to Officials" button. The button posts the
current city, resolution, slider weights and top N to this Python server. The server scores the hexagons,
builds one PDF per official and delivers it to the simulated mailboxes (see generated/kiro_core.py).

Run:  python app.py [port]
Needs: h3, reportlab  (standard library for everything else)
"""
import html
import importlib.util
import json
import os
import re
import sys
import threading
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

APP_DIR = Path(__file__).resolve().parent
GEN = APP_DIR / "generated"
HVI_DATA_DIR = APP_DIR / "data" / "sample"
sys.path.insert(0, str(GEN))

import kiro_core as core  # noqa: E402  (PDF + mock mail logic, shared with the notebook)
sys.path.insert(0, str(APP_DIR))
import rag  # noqa: E402  (EU / WHO Europe heat SOP retrieval for the playbook)

core.PLAYBOOK_BUILDER = rag.build_for_brief   # legacy engine PDFs use the SOP playbook too
H3_RE = re.compile(r"^[0-9a-f]{15}$")
_SCORE_CACHE = {}                               # (city, res, weights) -> rows with rank_delta

# BRIEF_ENGINE=legacy (default): plain functions + in-process mock mailbox.
# BRIEF_ENGINE=workflow: LangGraph workflow + mock mail API with one endpoint group per department.
BRIEF_ENGINE = os.environ.get("BRIEF_ENGINE", "legacy").lower()
WORKFLOW = None     # workflow.Workflow, set in main() when BRIEF_ENGINE == "workflow"
WORKFLOW_APPROVAL = None  # same graph with an approval pause before sending
MAIL_CLIENT = None  # workflow.MailClient
PENDING = {}        # thread_id -> True for runs waiting for approval (only these ids can be resumed)
PENDING_LOCK = threading.Lock()
THREAD_RE = re.compile(r"^[0-9a-f]{32}$")
BRIEF_FILE_RE = re.compile(r"^hvi_[A-Za-z0-9_.-]+\.pdf$")


# ---------------------------------------------------------------- build the map page once at start-up
def build_map_page():
    HVI_DATA_DIR.mkdir(parents=True, exist_ok=True)
    g = {"HVI_DATA_DIR": str(HVI_DATA_DIR), "__name__": "hvi_cells"}
    exec((GEN / "data_gen.py").read_text(encoding="utf-8"), g)  # creates sample data if missing

    captured = {}
    stub, disp = types.ModuleType("IPython"), types.ModuleType("IPython.display")
    disp.HTML = lambda s: s
    disp.display = lambda s: captured.__setitem__("html", s)
    sys.modules["IPython"], sys.modules["IPython.display"] = stub, disp
    exec((GEN / "map_cell.py").read_text(encoding="utf-8"), {"HVI_DATA_DIR": str(HVI_DATA_DIR), "__name__": "hvi_map"})
    page = captured["html"]

    ui = (APP_DIR / "send_ui.html").read_text(encoding="utf-8")
    button = '<button class="btn btn-pdf" onclick="openSendModal()">&#9993; Send to Officials</button>\n    '
    anchor = '<button class="btn btn-pdf" onclick="exportMiniPDF()">'
    assert anchor in page and "</body>" in page, "map layout changed: cannot place the button"
    page = page.replace(anchor, button + anchor, 1)
    return page.replace("</body>", ui + "\n</body>", 1)


PAGE = None


def start_workflow_engine():
    """Start the mock mail API in this process (unless one is already listening) and build the LangGraph workflow."""
    global WORKFLOW, MAIL_CLIENT
    from workflow import MailClient, Workflow
    spec = importlib.util.spec_from_file_location("hvi_mail_server", APP_DIR / "mail_api" / "server.py")
    mail_server = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mail_server)
    port = int(os.environ.get("MAIL_API_PORT", "8025"))
    tokens = None
    try:
        httpd, tokens = mail_server.create_server(port)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        print(f"Mock mail API started on http://127.0.0.1:{port}/api/mail")
    except OSError:
        print(f"Port {port} is busy: using the mail API that is already running there.")
    MAIL_CLIENT = MailClient(f"http://127.0.0.1:{port}", tokens)
    from langgraph.checkpoint.memory import MemorySaver
    saver = MemorySaver()  # one checkpointer, so a run paused for approval can be resumed by the other graph object
    WORKFLOW = Workflow(MAIL_CLIENT, approval=False, checkpointer=saver)
    globals()["WORKFLOW_APPROVAL"] = Workflow(MAIL_CLIENT, approval=True, checkpointer=saver)

    from workflow import llm, nodes
    writer = llm.make_writer()          # HVI_LLM_PROVIDER = kiro (default) | gemini | none
    nodes.set_cover_note_writer(writer)
    print(llm.describe(writer))


# ---------------------------------------------------------------- pages
def mailbox_page_workflow():
    rows = []
    for dept, info in core.OFFICIALS.items():
        msgs = MAIL_CLIENT.list_messages(dept)
        rows.append(f"<h2>{html.escape(info['email'])} <small>({len(msgs)} message(s))</small></h2>")
        if not msgs:
            rows.append("<p class='none'>No messages.</p>")
        for m in msgs:
            links = " ".join(f"<a href='/briefs/{html.escape(a)}' target='_blank'>{html.escape(a)}</a>"
                             for a in m["attachments"] if BRIEF_FILE_RE.match(a))
            rows.append(f"<div class='msg'><b>{html.escape(m['subject'])}</b><br>"
                        f"<span class='meta'>{html.escape(m['id'])} &middot; {html.escape(m['received_utc'])} &middot; from {html.escape(m['from'])}</span>"
                        f"<br>PDF: {links}</div>")
    return mailbox_shell("".join(rows), "Mail API mailboxes (one endpoint group per department: /api/mail/fire, /water, /medical)")


def mailbox_shell(content, subtitle):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>HVI mock mailboxes</title><style>"
            "body{font-family:system-ui,sans-serif;background:#0b0f16;color:#e6edf3;max-width:860px;margin:24px auto;padding:0 16px}"
            "h2{margin:28px 0 8px;font-size:17px;color:#7ee787}small{color:#9ca3af;font-weight:400}"
            ".msg{background:#111827;border:1px solid #263041;border-radius:8px;padding:10px 14px;margin:8px 0}"
            ".meta{color:#9ca3af;font-size:12px}pre{white-space:pre-wrap;font-size:12.5px;color:#cbd5e1}"
            "a{color:#58a6ff}.none{color:#6b7280}.top a{margin-right:14px}</style></head><body>"
            "<p class='top'><a href='/'>&larr; Back to map</a> <a href='/mailbox'>Refresh</a></p>"
            f"<h1>Simulated official mailboxes</h1><p class='meta'>{html.escape(subtitle)}. Mock addresses only. Nothing leaves this computer.</p>"
            + content + "</body></html>")


def mailbox_page():
    if WORKFLOW is not None:
        return mailbox_page_workflow()
    rows = []
    for addr, msgs in core.MAILBOXES.items():
        rows.append(f"<h2>{html.escape(addr)} <small>({len(msgs)} message(s))</small></h2>")
        if not msgs:
            rows.append("<p class='none'>No messages.</p>")
        for m in reversed(msgs):
            links = " ".join(
                f"<a href='/files/{html.escape(addr)}/{html.escape(a)}' target='_blank'>{html.escape(a)}</a>" for a in m["attachments"])
            rows.append(
                f"<div class='msg'><b>{html.escape(m['subject'])}</b><br>"
                f"<span class='meta'>{html.escape(m['id'])} &middot; {html.escape(m['received_utc'])} UTC &middot; from {html.escape(m['from'])}</span>"
                f"<pre>{html.escape(m['body'])}</pre>PDF: {links}</div>")
    return mailbox_shell("".join(rows), "In-process mailboxes")


def _results_payload(out):
    results = [{"dept": r["dept"], "to": r["to"], "status": r["status"] + (f" ({r['message_id']})" if r.get("message_id") else "")
                + (f": {r['error']}" if r.get("error") else ""), "cover_note": r.get("cover_note", "template"),
                "pdf_url": "/briefs/" + Path(r["pdf_path"]).name if r.get("pdf_path") else None} for r in out["results"]]
    return {"results": results, "warnings": out["warnings"], "weights_pct": out["weights_pct"]}


def playbook_for_hex(raw):
    """Map inspector -> SOP playbook for one hexagon: {"city", "res", "weights", "h3"}."""
    h3_id = raw.get("h3")
    if not isinstance(h3_id, str) or not H3_RE.fullmatch(h3_id):
        return 400, {"error": "h3 must be a 15-character H3 cell id"}
    index_meta = json.loads((core.DATA_DIR / "index.json").read_text(encoding="utf-8"))
    p = core.validate_request({"city": raw.get("city"), "res": raw.get("res"), "weights": raw.get("weights"),
                               "top_n": 1, "to": []}, index_meta)
    if not core.is_eu_city(index_meta, p["city"]):
        return 404, {"error": "the EU SOP playbook covers European cities only"}
    key = (p["city"], p["res"], p["weights"])
    rows = _SCORE_CACHE.get(key)
    if rows is None:
        dataset = core.load_dataset(p["city"], p["res"])
        rows = core.score_dataset(dataset, p["weights"], p["res"])
        base = {r["h3"]: r["rank"] for r in core.score_dataset(dataset, core.WEIGHT_PRESETS["balanced"], p["res"])}
        for r in rows:
            r["rank_delta"] = base[r["h3"]] - r["rank"]
        if len(_SCORE_CACHE) > 64:
            _SCORE_CACHE.clear()
        _SCORE_CACHE[key] = rows
    row = next((r for r in rows if r["h3"] == h3_id), None)
    if row is None:
        return 404, {"error": "hexagon not in this dataset"}
    pb = rag.build_playbook(row)
    return 200, {"h3": h3_id, "rank": row["rank"], "dept": row["dept"], "sections": pb["sections"],
                 "titles": rag.SECTION_TITLES,
                 "sources": {k: {"publisher": v["publisher"], "year": v["year"], "title": v["title"], "url": v["url"]}
                             for k, v in pb["sources"].items()}}


def approve_run(raw):
    """Second step of an approval run: {"thread_id": "...", "approve": true|false}."""
    tid, approve = raw.get("thread_id"), raw.get("approve")
    if not isinstance(tid, str) or not THREAD_RE.fullmatch(tid) or not isinstance(approve, bool):
        return 400, {"error": "thread_id and approve (true/false) are required"}
    with PENDING_LOCK:
        if not PENDING.pop(tid, None):
            return 404, {"error": "no run is waiting for approval with this id"}
    out = WORKFLOW_APPROVAL.resume(tid, approve)
    return 200, _results_payload(out)


def send_with_workflow(raw):
    """Map button -> LangGraph workflow. Returns (http_status, response_dict)."""
    raw = dict(raw)
    approval = raw.pop("approval", False) is True
    w = raw.get("weights") if isinstance(raw, dict) else None
    label = (f"weights {w[0]:g}/{w[1]:g}/{w[2]:g}" if isinstance(w, list) and len(w) == 3
             and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in w) else "weights n/a")
    query = f"Sent from the map: {raw.get('city')} res {raw.get('res')}, {label}, top {raw.get('top_n')}"[:200]
    engine = WORKFLOW_APPROVAL if approval else WORKFLOW
    out = engine.run({"params": raw, "query": query})
    if out["status"] == "error":
        return 400, {"error": out["error"]}
    if out["status"] == "waiting_for_approval":
        req = out["approval_request"]
        with PENDING_LOCK:
            PENDING[out["thread_id"]] = True
        return 200, {"waiting_for_approval": True, "thread_id": out["thread_id"], "warnings": req.get("warnings", []),
                     "weights_pct": req.get("weights_pct"),
                     "pending": [{"dept": d, "pdf_url": "/briefs/" + Path(p).name} for d, p in sorted(req["pdfs"].items())]}
    return 200, _results_payload(out)


# ---------------------------------------------------------------- HTTP handler
class Handler(BaseHTTPRequestHandler):
    server_version = "HVIApp/1.0"
    disable_nagle_algorithm = True   # TCP_NODELAY
    wbufsize = 1 << 16               # headers and body leave in one write (Windows reset/stall fix, as in mail_api)

    def log_message(self, fmt, *args):
        sys.stderr.write("[app] " + fmt % args + "\n")

    def _send(self, code, body, ctype):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj), "application/json")

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if path == "/mailbox":
            return self._send(200, mailbox_page(), "text/html; charset=utf-8")
        if path == "/api/mailboxes":
            if WORKFLOW is not None:
                return self._json(200, {o["email"]: len(MAIL_CLIENT.list_messages(d)) for d, o in core.OFFICIALS.items()})
            return self._json(200, {k: len(v) for k, v in core.MAILBOXES.items()})
        if path.startswith("/briefs/"):   # PDFs written by the workflow; the name pattern excludes any path part
            name = unquote(path[len("/briefs/"):])
            f = core.OUTBOX / "briefs" / name
            if BRIEF_FILE_RE.match(name) and f.is_file():
                return self._send(200, f.read_bytes(), "application/pdf")
        if path.startswith("/files/"):
            parts = unquote(path[len("/files/"):]).split("/")
            if len(parts) == 2 and parts[0] in core.MAILBOXES:
                addr, name = parts
                # serve only files that a delivered message actually references (blocks path traversal)
                if any(name in m["attachments"] for m in core.MAILBOXES[addr]):
                    f = core.OUTBOX / "mailboxes" / addr / name
                    if f.is_file():
                        return self._send(200, f.read_bytes(), "application/pdf")
        self._json(404, {"error": "not found"})

    def do_POST(self):
        # Read the (small) body before any early answer: closing a socket with unread data resets it on Windows.
        try:
            n = int(self.headers.get("Content-Length", 0))
        except ValueError:
            n = -1
        if not 0 < n <= 10_000:
            self.close_connection = True
            return self._json(413, {"error": "bad request size"})
        data = self.rfile.read(n)
        if self.path not in ("/api/send-brief", "/api/approve", "/api/playbook"):
            return self._json(404, {"error": "not found"})
        if self.path == "/api/approve" and WORKFLOW is None:
            return self._json(404, {"error": "approval needs BRIEF_ENGINE=workflow"})
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._json(415, {"error": "JSON required"})
        try:
            raw = json.loads(data)
            if not isinstance(raw, dict):
                return self._json(400, {"error": "request must be a JSON object"})
            if self.path == "/api/approve":
                code, body = approve_run(raw)
                return self._json(code, body)
            if self.path == "/api/playbook":
                code, body = playbook_for_hex(raw)
                return self._json(code, body)
            if WORKFLOW is not None:
                code, body = send_with_workflow(raw)
                return self._json(code, body)
            raw.pop("approval", None)
            index_meta = json.loads((core.DATA_DIR / "index.json").read_text(encoding="utf-8"))
            p = core.validate_request(raw, index_meta)
        except (ValueError, TypeError, KeyError) as exc:
            return self._json(400, {"error": str(exc)})
        except Exception as exc:  # workflow or mail API trouble
            sys.stderr.write(f"[app] send failed: {exc!r}\n")
            return self._json(500, {"error": "could not build or deliver the briefs"})
        w = p["weights"]
        text = f"Sent from the map: {p['city']} res {p['res']}, weights {w[0]:g}/{w[1]:g}/{w[2]:g}, top {p['top_n']}"
        try:
            results = core.run_briefs(p, text)
        except Exception as exc:  # report to the page instead of dropping the connection
            sys.stderr.write(f"[app] send failed: {exc!r}\n")
            return self._json(500, {"error": "could not build or deliver the briefs"})
        out = [{"dept": r["dept"], "to": r["to"], "hexagons": r["hexagons"], "status": r["status"],
                "pdf_url": f"/files/{r['to']}/{Path(r['pdf_path']).name}"} for r in results]
        self._json(200, {"results": out, "warnings": []})


class AppServer(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True


def main():
    global PAGE
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print("Preparing data and map ...")
    PAGE = build_map_page()
    if BRIEF_ENGINE == "workflow":
        start_workflow_engine()
    elif BRIEF_ENGINE != "legacy":
        sys.exit(f"BRIEF_ENGINE must be 'legacy' or 'workflow', not {BRIEF_ENGINE!r}")
    print(f"Brief engine: {BRIEF_ENGINE}")
    httpd = AppServer(("127.0.0.1", port), Handler)  # localhost only
    print(f"Open http://127.0.0.1:{port}  (mailboxes: http://127.0.0.1:{port}/mailbox)  Ctrl+C to stop")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
