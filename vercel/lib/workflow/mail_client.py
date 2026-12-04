"""Client for the mock mail API (local_app/mail_api/server.py).

One attempt per call. The caller (the LangGraph delivery loop) decides about retries from the `retryable` flag:
network errors and HTTP 5xx are retryable, HTTP 4xx are not. Tokens are kept inside this object and never
returned, logged or put into workflow state.
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlparse

DEPARTMENTS = ("fire", "water", "medical")
TOKENS_FILE = Path(__file__).resolve().parent.parent / "mail_api" / "data" / "tokens.json"


def load_tokens(path=TOKENS_FILE):
    """Env vars (MAIL_API_SENDER_TOKEN, MAIL_API_TOKEN_<DEPT>) win over the tokens file written by the server."""
    saved = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else {}
    names = {"sender": "MAIL_API_SENDER_TOKEN", **{d: f"MAIL_API_TOKEN_{d.upper()}" for d in DEPARTMENTS}}
    tokens = {k: os.environ.get(env) or saved.get(k) for k, env in names.items()}
    return {k: v for k, v in tokens.items() if v}


class MailClient:
    def __init__(self, base_url=None, tokens=None, timeout=15):
        base = (base_url or os.environ.get("MAIL_API_URL") or "http://127.0.0.1:8025").rstrip("/")
        host = urlparse(base).hostname
        if host not in ("127.0.0.1", "localhost") and os.environ.get("MAIL_API_ALLOW_REMOTE") != "1":
            raise ValueError("mail API must be on localhost (set MAIL_API_ALLOW_REMOTE=1 to override)")
        self.base, self.timeout = base, timeout
        self._tokens = tokens if tokens is not None else load_tokens()

    # ---- low level
    def _request(self, method, path, role, body=None):
        token = self._tokens.get(role)
        if not token:
            return {"status": 0, "data": None, "error": f"no {role} token configured", "retryable": False}
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {token}"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return {"status": resp.status, "data": resp.read(), "error": None, "retryable": False}
        except urllib.error.HTTPError as exc:
            try:
                reason = json.loads(exc.read()).get("error", "")
            except (ValueError, AttributeError):
                reason = ""
            return {"status": exc.code, "data": None, "error": f"HTTP {exc.code}: {reason}".strip(": "),
                    "retryable": exc.code >= 500}
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
            return {"status": 0, "data": None, "error": f"network error: {type(exc).__name__}", "retryable": True}

    # ---- operations
    def send_once(self, dept, message):
        """POST /api/mail/<dept>. Returns {"id", "error", "retryable"}."""
        r = self._request("POST", f"/api/mail/{quote(dept)}", "sender", message)
        if r["status"] == 201:
            try:
                return {"id": json.loads(r["data"])["id"], "error": None, "retryable": False}
            except (ValueError, KeyError):
                return {"id": None, "error": "mail API returned an unreadable answer", "retryable": False}
        return {"id": None, "error": r["error"], "retryable": r["retryable"]}

    def get_message(self, dept, msg_id):
        r = self._request("GET", f"/api/mail/{quote(dept)}/messages/{quote(msg_id)}", dept)
        return json.loads(r["data"]) if r["status"] == 200 else None

    def get_attachment(self, dept, msg_id, name):
        r = self._request("GET", f"/api/mail/{quote(dept)}/messages/{quote(msg_id)}/attachments/{quote(name)}", dept)
        return r["data"] if r["status"] == 200 else None

    def list_messages(self, dept):
        r = self._request("GET", f"/api/mail/{quote(dept)}/messages", dept)
        return json.loads(r["data"]) if r["status"] == 200 else []

    def health(self):
        try:
            with urllib.request.urlopen(self.base + "/api/mail/health", timeout=self.timeout) as resp:
                return resp.status == 200
        except (urllib.error.URLError, OSError):
            return False
