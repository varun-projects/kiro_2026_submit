"""Quick check of a running mail API (default http://127.0.0.1:8025). Run from local_app/: python mail_api/check_live.py
Reads tokens from mail_api/data/tokens.json (or MAIL_API_* env vars) and never prints them."""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from workflow.mail_client import MailClient, load_tokens  # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8025"


def get(path, token=None):
    req = urllib.request.Request(BASE + path, headers={"Authorization": f"Bearer {token}"} if token else {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


tokens = load_tokens()
print("health        ", get("/api/mail/health"))
print("departments   ", [(d["department"], d["address"]) for d in get("/api/mail/departments")[1]])
print("no token      ", get("/api/mail/fire/messages")[0], "(expect 401)")
print("wrong dept    ", get("/api/mail/fire/messages", tokens.get("water"))[0], "(expect 403)")
client = MailClient(BASE, tokens)
for dept in ("fire", "water", "medical"):
    msgs = client.list_messages(dept)
    latest = msgs[0] if msgs else None
    print(f"/api/mail/{dept:<8} {len(msgs)} message(s)", f"| latest: {latest['subject']} {latest['attachments']}" if latest else "")
