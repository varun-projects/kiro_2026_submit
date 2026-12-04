"""Mock mail API server: one mailbox endpoint group per city department.

Run:  python server.py [port]        (default 8025, or MAIL_API_PORT)

  GET  /api/mail/health                                   no auth
  GET  /api/mail/departments                              no auth
  POST /api/mail/<dept>                                   Bearer sender token
  GET  /api/mail/<dept>/messages                          Bearer token of <dept>
  GET  /api/mail/<dept>/messages/<id>                     Bearer token of <dept>
  GET  /api/mail/<dept>/messages/<id>/attachments/<name>  Bearer token of <dept>

<dept> is fire, water or medical. Standard library only. Listens on 127.0.0.1.
Tokens come from MAIL_API_SENDER_TOKEN and MAIL_API_TOKEN_FIRE / _WATER / _MEDICAL. If unset, random tokens are
generated at start and saved to data/tokens.json (for the local client). Mock service: no real email is sent.
"""
import base64
import binascii
import hmac
import json
import os
import re
import secrets
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent

DEPARTMENTS = {
    "fire": {"address": "fire.chief@mock-city.example", "name": "Fire & Emergency Management"},
    "water": {"address": "water.director@mock-city.example", "name": "Water & Public Works"},
    "medical": {"address": "health.commissioner@mock-city.example", "name": "Health & Medical Services"},
}

MAX_BODY = 8 * 1024 * 1024
MAX_SUBJECT = 200
MAX_TEXT = 20_000
MAX_ATTACHMENTS = 3
MAX_PDF = 5 * 1024 * 1024
ID_RE = re.compile(r"^[0-9a-f]{12}$")
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]")


class MailStore:
    """Disk-backed mailboxes: <data_dir>/<dept>/<id>.json plus <id>__<name>.pdf."""

    def __init__(self, data_dir):
        self.dir = Path(data_dir)
        self.lock = threading.Lock()
        for d in DEPARTMENTS:
            (self.dir / d).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def safe_name(name):
        base = SAFE_NAME_RE.sub("_", Path(str(name)).name)[:120].strip("._") or "attachment"
        return base if base.lower().endswith(".pdf") else base + ".pdf"

    def add(self, dept, msg, files):
        msg_id = secrets.token_hex(6)
        saved = []
        with self.lock:
            for name, data in files:
                stored = f"{msg_id}__{self.safe_name(name)}"
                (self.dir / dept / stored).write_bytes(data)
                saved.append({"name": self.safe_name(name), "stored": stored, "size": len(data)})
            record = {"id": msg_id, "department": dept, "from": msg["from"], "to": msg["to"],
                      "subject": msg["subject"], "body": msg["body"], "attachments": saved,
                      "received_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            (self.dir / dept / f"{msg_id}.json").write_text(json.dumps(record), encoding="utf-8")
        return record

    def list(self, dept):
        out = []
        for p in (self.dir / dept).glob("*.json"):
            m = json.loads(p.read_text(encoding="utf-8"))
            out.append({k: m[k] for k in ("id", "from", "subject", "received_utc")} | {"attachments": [a["name"] for a in m["attachments"]]})
        return sorted(out, key=lambda m: m["received_utc"], reverse=True)

    def get(self, dept, msg_id):
        if not ID_RE.match(msg_id):
            return None
        p = self.dir / dept / f"{msg_id}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    def attachment(self, dept, msg_id, name):
        m = self.get(dept, msg_id)
        if not m:
            return None
        for a in m["attachments"]:
            if a["name"] == name:
                return (self.dir / dept / a["stored"]).read_bytes()
        return None


def load_tokens(data_dir):
    """Env vars win. Missing tokens are generated and saved so a local client can read them."""
    names = {"sender": "MAIL_API_SENDER_TOKEN", **{d: f"MAIL_API_TOKEN_{d.upper()}" for d in DEPARTMENTS}}
    path = Path(data_dir) / "tokens.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    tokens, changed = {}, False
    for key, env in names.items():
        tokens[key] = os.environ.get(env) or saved.get(key)
        if not tokens[key]:
            tokens[key], changed = secrets.token_urlsafe(24), True
    if changed:
        path.write_text(json.dumps({k: v for k, v in tokens.items() if not os.environ.get(names[k])}), encoding="utf-8")
    return tokens


def make_handler(store, tokens):
    class Handler(BaseHTTPRequestHandler):
        server_version = "MockMailAPI/1.0"
        disable_nagle_algorithm = True   # TCP_NODELAY
        wbufsize = 1 << 16               # headers and body leave in one write (flushed when the request ends)

        def log_message(self, fmt, *args):
            sys.stderr.write("[mail-api] " + fmt % args + "\n")

        # ---- helpers
        def _send(self, code, body, ctype="application/json", extra=None):
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _err(self, code, msg):
            self._send(code, {"error": msg})

        def _bearer(self):
            h = self.headers.get("Authorization", "")
            return h[7:].strip() if h.startswith("Bearer ") else ""

        def _auth(self, role):
            """role is 'sender' or a department key. Returns True, or sends 401/403 and returns False."""
            tok = self._bearer()
            if not tok:
                self._err(401, "missing bearer token")
                return False
            if hmac.compare_digest(tok, tokens[role]):
                return True
            self._err(403, "token not valid for this endpoint")
            return False

        # ---- routes
        def do_GET(self):
            parts = [unquote(p) for p in self.path.split("?", 1)[0].strip("/").split("/")]
            if parts[:2] != ["api", "mail"]:
                return self._err(404, "not found")
            rest = parts[2:]
            if rest == ["health"]:
                return self._send(200, {"status": "ok"})
            if rest == ["departments"]:
                return self._send(200, [{"department": d, "name": v["name"], "address": v["address"],
                                         "endpoint": f"/api/mail/{d}"} for d, v in DEPARTMENTS.items()])
            if not rest or rest[0] not in DEPARTMENTS:
                return self._err(404, "unknown department")
            dept = rest[0]
            if not self._auth(dept):
                return
            if rest[1:] == ["messages"]:
                return self._send(200, store.list(dept))
            if len(rest) == 3 and rest[1] == "messages":
                m = store.get(dept, rest[2])
                if not m:
                    return self._err(404, "message not found")
                return self._send(200, {**m, "attachments": [{"name": a["name"], "size": a["size"]} for a in m["attachments"]]})
            if len(rest) == 5 and rest[1] == "messages" and rest[3] == "attachments":
                data = store.attachment(dept, rest[2], rest[4])
                if data is None:
                    return self._err(404, "attachment not found")
                return self._send(200, data, "application/pdf", {"Content-Disposition": f'inline; filename="{store.safe_name(rest[4])}"'})
            self._err(404, "not found")

        def do_POST(self):
            # Read the declared body first (at most 8 MB). Answering before the body is read makes some
            # clients see a connection reset instead of the 401/403/404 response.
            try:
                n = int(self.headers.get("Content-Length", 0))
            except ValueError:
                self.close_connection = True
                return self._err(400, "bad Content-Length")
            if not 0 < n <= MAX_BODY:
                self.close_connection = True
                return self._err(413, "body missing or larger than 8 MB")
            raw = self.rfile.read(n)
            parts = self.path.split("?", 1)[0].strip("/").split("/")
            if len(parts) != 3 or parts[:2] != ["api", "mail"] or parts[2] not in DEPARTMENTS:
                return self._err(404, "unknown department endpoint")
            dept = parts[2]
            if not self._auth("sender"):
                return
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                return self._err(415, "JSON required")
            try:
                body = json.loads(raw)
                msg = self._validate(dept, body)
                files = self._decode_attachments(body.get("attachments", []))
            except ValueError as exc:
                return self._err(400, str(exc))
            rec = store.add(dept, msg, files)
            self._send(201, {"id": rec["id"], "department": dept})

        @staticmethod
        def _validate(dept, body):
            if not isinstance(body, dict):
                raise ValueError("body must be a JSON object")
            msg = {}
            for key, limit in (("from", 200), ("to", 200), ("subject", MAX_SUBJECT), ("body", MAX_TEXT)):
                v = body.get(key)
                if not isinstance(v, str) or (key != "body" and not v.strip()):
                    raise ValueError(f"'{key}' must be a non-empty string" if key != "body" else "'body' must be a string")
                if len(v) > limit:
                    raise ValueError(f"'{key}' is longer than {limit} characters")
                msg[key] = v
            if msg["to"] != DEPARTMENTS[dept]["address"]:
                raise ValueError(f"'to' must be {DEPARTMENTS[dept]['address']} for the {dept} mailbox")
            return msg

        @staticmethod
        def _decode_attachments(atts):
            if not isinstance(atts, list) or len(atts) > MAX_ATTACHMENTS:
                raise ValueError(f"attachments must be a list of at most {MAX_ATTACHMENTS}")
            files = []
            for a in atts:
                if not isinstance(a, dict) or not isinstance(a.get("filename"), str) or not isinstance(a.get("content_b64"), str):
                    raise ValueError("each attachment needs 'filename' and 'content_b64'")
                try:
                    data = base64.b64decode(a["content_b64"], validate=True)
                except (binascii.Error, ValueError):
                    raise ValueError("attachment is not valid base64")
                if len(data) > MAX_PDF:
                    raise ValueError("attachment is larger than 5 MB")
                if not data.startswith(b"%PDF"):
                    raise ValueError("only PDF attachments are accepted")
                files.append((a["filename"], data))
            return files

    return Handler


class MailServer(ThreadingHTTPServer):
    request_queue_size = 128   # default backlog is 5: parallel clients could get dropped connections on Windows
    daemon_threads = True


def create_server(port=8025, data_dir=None):
    data_dir = Path(data_dir) if data_dir else HERE / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    store, tokens = MailStore(data_dir), load_tokens(data_dir)
    return MailServer(("127.0.0.1", port), make_handler(store, tokens)), tokens


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("MAIL_API_PORT", "8025"))
    httpd, _ = create_server(port)
    print(f"Mock mail API on http://127.0.0.1:{httpd.server_address[1]}/api/mail  (tokens: {HERE / 'data' / 'tokens.json'} or MAIL_API_* env vars)")
    print("Departments: " + ", ".join(f"/api/mail/{d}" for d in DEPARTMENTS) + "   Ctrl+C to stop")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
