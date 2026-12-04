"""Tests for the mock mail API. Run: python test_mail_api.py   (standard library only)"""
import base64
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import server

PDF = b"%PDF-1.4\n% test\n"
ADDR = {d: v["address"] for d, v in server.DEPARTMENTS.items()}


def start(data_dir):
    httpd, tokens = server.create_server(0, data_dir)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, tokens, f"http://127.0.0.1:{httpd.server_address[1]}"


def call(base, method, path, token=None, body=None, ctype="application/json", raw=None):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    headers = {"Content-Type": ctype} if data is not None else {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read(), r.headers.get("Content-Type")
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers.get("Content-Type")


def msg(dept, **over):
    m = {"from": "hvi-alerts@mock-city.example", "to": ADDR[dept], "subject": f"[HVI] {dept} brief", "body": "Hello",
         "attachments": [{"filename": "brief.pdf", "content_b64": base64.b64encode(PDF).decode()}]}
    m.update(over)
    return m


class MailApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.httpd, self.tok, self.base = start(self.tmp.name)

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def send(self, dept, **over):
        return call(self.base, "POST", f"/api/mail/{dept}", self.tok["sender"], msg(dept, **over))

    def test_public_endpoints(self):
        self.assertEqual(call(self.base, "GET", "/api/mail/health")[0], 200)
        s, body, _ = call(self.base, "GET", "/api/mail/departments")
        self.assertEqual(s, 200)
        self.assertEqual({d["department"] for d in json.loads(body)}, {"fire", "water", "medical"})

    def test_each_department_has_its_own_mailbox(self):
        ids = {}
        for d in ("fire", "water", "medical"):
            s, body, _ = self.send(d)
            self.assertEqual(s, 201, body)
            ids[d] = json.loads(body)["id"]
        for d in ("fire", "water", "medical"):
            s, body, _ = call(self.base, "GET", f"/api/mail/{d}/messages", self.tok[d])
            self.assertEqual(s, 200)
            listing = json.loads(body)
            self.assertEqual([m["id"] for m in listing], [ids[d]])
            s, body, ctype = call(self.base, "GET", f"/api/mail/{d}/messages/{ids[d]}/attachments/brief.pdf", self.tok[d])
            self.assertEqual((s, ctype, body[:4]), (200, "application/pdf", b"%PDF"))
            s, body, _ = call(self.base, "GET", f"/api/mail/{d}/messages/{ids[d]}", self.tok[d])
            self.assertEqual(json.loads(body)["to"], ADDR[d])

    def test_wrong_address_for_mailbox_is_rejected(self):
        s, body, _ = self.send("fire", to=ADDR["water"])
        self.assertEqual(s, 400)
        s, _, _ = self.send("fire", to="someone@real.com")
        self.assertEqual(s, 400)

    def test_auth_matrix(self):
        self.send("fire")
        path = "/api/mail/fire/messages"
        self.assertEqual(call(self.base, "GET", path)[0], 401)                       # no token
        self.assertEqual(call(self.base, "GET", path, "nonsense")[0], 403)           # bad token
        self.assertEqual(call(self.base, "GET", path, self.tok["water"])[0], 403)    # other department
        self.assertEqual(call(self.base, "GET", path, self.tok["sender"])[0], 403)   # sender cannot read
        self.assertEqual(call(self.base, "GET", path, self.tok["fire"])[0], 200)
        self.assertEqual(call(self.base, "POST", "/api/mail/fire", None, msg("fire"))[0], 401)
        self.assertEqual(call(self.base, "POST", "/api/mail/fire", self.tok["fire"], msg("fire"))[0], 403)  # reader cannot send

    def test_unknown_department_and_message(self):
        self.assertEqual(call(self.base, "POST", "/api/mail/police", self.tok["sender"], msg("fire"))[0], 404)
        self.assertEqual(call(self.base, "GET", "/api/mail/police/messages", self.tok["fire"])[0], 404)
        self.assertEqual(call(self.base, "GET", "/api/mail/fire/messages/abcdefabcdef", self.tok["fire"])[0], 404)
        self.assertEqual(call(self.base, "GET", "/api/mail/fire/messages/..%2F..%2Ftokens/attachments/x.pdf", self.tok["fire"])[0], 404)

    def test_validation(self):
        bad_pdf = [{"filename": "x.pdf", "content_b64": base64.b64encode(b"not a pdf").decode()}]
        too_big = [{"filename": "x.pdf", "content_b64": base64.b64encode(b"%PDF" + b"0" * server.MAX_PDF).decode()}]
        many = [msg("fire")["attachments"][0]] * (server.MAX_ATTACHMENTS + 1)
        cases = {
            "not a pdf": dict(attachments=bad_pdf), "over 5 MB": dict(attachments=too_big), "too many": dict(attachments=many),
            "bad base64": dict(attachments=[{"filename": "x.pdf", "content_b64": "***"}]),
            "long subject": dict(subject="s" * (server.MAX_SUBJECT + 1)), "empty subject": dict(subject=" "),
            "long body": dict(body="b" * (server.MAX_TEXT + 1)), "subject not string": dict(subject=5),
        }
        for label, over in cases.items():
            with self.subTest(label):
                self.assertEqual(self.send("fire", **over)[0], 400)
        self.assertEqual(call(self.base, "POST", "/api/mail/fire", self.tok["sender"], raw=b"{}", ctype="text/plain")[0], 415)
        self.assertEqual(call(self.base, "POST", "/api/mail/fire", self.tok["sender"], raw=b"[1]")[0], 400)

    def test_file_name_is_sanitized(self):
        s, body, _ = self.send("fire", attachments=[{"filename": "../../evil name?.pdf", "content_b64": base64.b64encode(PDF).decode()}])
        self.assertEqual(s, 201)
        mid = json.loads(body)["id"]
        s, body, _ = call(self.base, "GET", f"/api/mail/fire/messages/{mid}", self.tok["fire"])
        name = json.loads(body)["attachments"][0]["name"]
        self.assertNotIn("/", name)
        self.assertNotIn("..", name)
        stored = [p.name for p in (Path(self.tmp.name) / "fire").iterdir()]
        self.assertTrue(all(".." not in n and "/" not in n for n in stored))
        self.assertFalse((Path(self.tmp.name).parent / "evil name_.pdf").exists())

    def test_messages_survive_restart(self):
        mid = json.loads(self.send("medical")[1])["id"]
        self.httpd.shutdown()
        self.httpd.server_close()
        self.httpd, tok2, self.base = start(self.tmp.name)
        self.assertEqual(tok2, self.tok)  # tokens are reloaded from tokens.json
        s, body, _ = call(self.base, "GET", "/api/mail/medical/messages", tok2["medical"])
        self.assertEqual([m["id"] for m in json.loads(body)], [mid])

    def test_localhost_only(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
