"""Tests for the LangGraph workflow and the mail client.
Run from local_app/:   python -m unittest workflow.test_workflow -v
Uses the real mail API server (in a thread, temp folder) and the real PDF code. Needs h3, reportlab, langgraph."""
import base64
import importlib.util
import json
import tempfile
import threading
import unittest
from pathlib import Path

from workflow import nodes
from workflow.graph import Workflow
from workflow.mail_client import MailClient

core = nodes.core
APP = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("hvi_mail_server", APP / "mail_api" / "server.py")
mail_server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mail_server)


def ensure_sample_data():
    if not (core.DATA_DIR / "index.json").is_file():
        core.DATA_DIR.mkdir(parents=True, exist_ok=True)
        exec((APP / "generated" / "data_gen.py").read_text(encoding="utf-8"), {"HVI_DATA_DIR": str(core.DATA_DIR)})


class FlakyClient:
    """Real client, but send_once fails first with the given outcomes (list of (error, retryable))."""

    def __init__(self, real, failures):
        self.real, self.failures, self.calls = real, list(failures), 0

    def send_once(self, dept, message):
        self.calls += 1
        if self.failures:
            err, retryable = self.failures.pop(0)
            return {"id": None, "error": err, "retryable": retryable}
        return self.real.send_once(dept, message)

    def __getattr__(self, name):
        return getattr(self.real, name)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_sample_data()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_outbox = core.OUTBOX
        core.OUTBOX = Path(self.tmp.name) / "outbox"
        self.httpd, self.tokens = mail_server.create_server(0, Path(self.tmp.name) / "mail")
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.client = MailClient(f"http://127.0.0.1:{self.httpd.server_address[1]}", self.tokens)
        self.sleeps = []

    def tearDown(self):
        core.OUTBOX = self.old_outbox
        nodes.set_cover_note_writer(None)
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def wf(self, client=None, **kw):
        return Workflow(client or self.client, sleep=self.sleeps.append, **kw)

    def mailbox_counts(self):
        return {d: len(self.client.list_messages(d)) for d in ("fire", "water", "medical")}

    def briefs(self):
        d = core.OUTBOX / "briefs"
        return sorted(d.glob("*.pdf")) if d.is_dir() else []


class MailClientTests(Base):
    def test_status_classification(self):
        ok = self.client.send_once("fire", {"from": "a@mock-city.example", "to": "fire.chief@mock-city.example", "subject": "s", "body": "b", "attachments": []})
        self.assertTrue(ok["id"])
        bad = self.client.send_once("fire", {"from": "a", "to": "someone@real.com", "subject": "s", "body": "b"})
        self.assertEqual((bad["id"], bad["retryable"]), (None, False))          # HTTP 400 is not retried
        down = MailClient("http://127.0.0.1:9", self.tokens, timeout=2).send_once("fire", {})
        self.assertTrue(down["retryable"])                                      # network error is retried
        self.assertNotIn(self.tokens["sender"], json.dumps(bad) + json.dumps(down))

    def test_missing_token_and_remote_host(self):
        c = MailClient(f"http://127.0.0.1:{self.httpd.server_address[1]}", tokens={})
        self.assertFalse(c.send_once("fire", {})["retryable"])
        with self.assertRaises(ValueError):
            MailClient("http://example.com:8025", self.tokens)


class WorkflowTests(Base):
    def test_happy_path_three_departments(self):
        wf = self.wf()
        out = wf.run({"text": "Send heatwave brief for Paris res 8, top 10, to fire, water and medical"})
        self.assertEqual(out["status"], "done", out)
        self.assertEqual([(r["dept"], r["status"]) for r in out["results"]],
                         [("fire", "delivered"), ("medical", "delivered"), ("water", "delivered")])
        self.assertEqual(self.mailbox_counts(), {"fire": 1, "water": 1, "medical": 1})
        self.assertEqual(len(self.briefs()), 3)
        for r in out["results"]:
            self.assertEqual(r["attempts"], 1)
            msg = self.client.get_message(r["dept"], r["message_id"])
            self.assertEqual(msg["to"], core.OFFICIALS[r["dept"]]["email"])

    def test_parity_with_legacy_selection(self):
        """Same params -> same hexagons per department as the existing kiro_core functions."""
        wf = self.wf()
        out = wf.run({"params": {"city": "athens", "res": 8, "weights": [62, 33, 5], "top_n": 6, "to": ["fire", "water", "medical"]}})
        prepared = {p["dept"]: p for p in wf.graph.get_state({"configurable": {"thread_id": out["thread_id"]}}).values["prepared"]}
        rows = core.score_dataset(core.load_dataset("athens", 8), (62, 33, 5), 8)
        for dept in ("fire", "water", "medical"):
            expected = [r["h3"] for r in core.build_brief(rows, dept, 6)["rows"]]
            self.assertEqual(prepared[dept]["top_h3"], expected, dept)

    def test_auto_route_uses_departments_of_top_hexagons(self):
        wf = self.wf()
        out = wf.run({"text": "balanced brief for Madrid top 8"})
        rows = core.score_dataset(core.load_dataset("madrid", 8), (34, 33, 33), 8)
        expected = sorted({core.DEPT_TO_OFFICIAL[r["dept"]] for r in rows[:8]})
        self.assertEqual([r["dept"] for r in out["results"]], expected)

    def test_invalid_requests_create_nothing(self):
        wf = self.wf()
        bad = [{"text": "exposure 500 sensitivity 1 adaptive 1 in Paris"}, {"text": "   "}, {"text": "x" * 600},
               {"params": {"city": "gotham", "res": 8, "weights": [1, 1, 1], "top_n": 5, "to": []}},
               {"params": {"city": "paris", "res": 8, "weights": [0, 0, 0], "top_n": 5, "to": []}},
               {"params": {"city": "paris", "res": 8, "weights": [1, 1, 1], "top_n": 5, "to": ["mayor"]}}, {}]
        for req in bad:
            with self.subTest(req=str(req)[:50]):
                out = wf.run(req)
                self.assertEqual(out["status"], "error")
                self.assertTrue(out["error"].startswith("invalid request"))
        self.assertEqual(self.briefs(), [])
        self.assertEqual(self.mailbox_counts(), {"fire": 0, "water": 0, "medical": 0})

    def test_one_department_failing_does_not_stop_others(self):
        real = core.render_pdf

        def flaky(brief, ctx, path):
            if brief["official"] == "water":
                raise RuntimeError("boom")
            return real(brief, ctx, path)

        core.render_pdf = flaky
        try:
            out = self.wf().run({"text": "heatwave brief for Paris to fire, water and medical"})
        finally:
            core.render_pdf = real
        status = {r["dept"]: r["status"] for r in out["results"]}
        self.assertEqual(status, {"fire": "delivered", "medical": "delivered", "water": "failed"})
        self.assertEqual(self.mailbox_counts(), {"fire": 1, "water": 0, "medical": 1})

    def test_retry_then_success(self):
        flaky = FlakyClient(self.client, [("HTTP 503: busy", True), ("network error: URLError", True)])
        out = self.wf(flaky).run({"text": "heatwave brief for Paris to fire"})
        r = out["results"][0]
        self.assertEqual((r["status"], r["attempts"]), ("delivered", 3))
        self.assertEqual(self.sleeps, [0.5, 1.0])
        self.assertEqual(self.mailbox_counts()["fire"], 1)

    def test_retry_gives_up_after_three_retries(self):
        flaky = FlakyClient(self.client, [("HTTP 503: busy", True)] * 10)
        out = self.wf(flaky).run({"text": "heatwave brief for Paris to fire"})
        r = out["results"][0]
        self.assertEqual((r["status"], r["attempts"], flaky.calls), ("failed", 4, 4))
        self.assertEqual(self.sleeps, [0.5, 1.0, 2.0])
        self.assertEqual(self.mailbox_counts()["fire"], 0)

    def test_client_error_is_not_retried(self):
        flaky = FlakyClient(self.client, [("HTTP 400: bad", False)] * 5)
        out = self.wf(flaky).run({"text": "heatwave brief for Paris to fire"})
        r = out["results"][0]
        self.assertEqual((r["status"], r["attempts"], flaky.calls), ("failed", 1, 1))
        self.assertEqual(self.sleeps, [])

    def test_mail_api_down_is_reported(self):
        dead = MailClient("http://127.0.0.1:9", self.tokens, timeout=1)
        out = self.wf(dead).run({"text": "heatwave brief for Paris to fire"})
        r = out["results"][0]
        self.assertEqual((r["status"], r["attempts"]), ("failed", 4))
        self.assertIn("network error", r["error"])

    def test_approval_pause_approve_and_reject(self):
        wf = self.wf(approval=True)
        paused = wf.run({"text": "balanced brief for Paris top 5 to fire and medical"}, thread_id="t-approve")
        self.assertEqual(paused["status"], "waiting_for_approval")
        self.assertEqual(sorted(paused["approval_request"]["recipients"]), ["fire", "medical"])
        self.assertEqual(self.mailbox_counts(), {"fire": 0, "water": 0, "medical": 0})   # nothing sent yet
        self.assertTrue(all(Path(p).is_file() for p in paused["approval_request"]["pdfs"].values()))
        done = wf.resume("t-approve", True)
        self.assertEqual([(r["dept"], r["status"]) for r in done["results"]], [("fire", "delivered"), ("medical", "delivered")])
        self.assertEqual(self.mailbox_counts(), {"fire": 1, "water": 0, "medical": 1})
        wf.run({"text": "balanced brief for Paris top 5 to water"}, thread_id="t-reject")
        rejected = wf.resume("t-reject", False)
        self.assertEqual([(r["dept"], r["status"]) for r in rejected["results"]], [("water", "rejected")])
        self.assertEqual(self.mailbox_counts()["water"], 0)

    def test_svi_floor_warning_and_normalized_weights(self):
        wf = self.wf()
        out = wf.run({"text": "heatwave brief for Paris to fire"})      # preset 80/10/10: SVI 10% < 15%
        self.assertEqual(len(out["warnings"]), 1)
        self.assertIn("guardrail 1", out["warnings"][0])
        self.assertEqual(out["weights_pct"], [80.0, 10.0, 10.0])
        ok = wf.run({"text": "brief for Paris 60/30/10 to fire"})
        self.assertEqual(ok["warnings"], [])
        raw = wf.run({"text": "brief for Paris 62/33/33 to fire"})
        self.assertEqual(raw["weights_pct"], [48.4, 25.8, 25.8])        # normalized to 100%
        msg = self.client.get_message("fire", out["results"][0]["message_id"])
        self.assertIn("Policy warning", msg["body"])

    def test_no_secrets_in_state_or_results(self):
        wf = self.wf()
        out = wf.run({"text": "balanced brief for Paris to fire and water"})
        values = wf.graph.get_state({"configurable": {"thread_id": out["thread_id"]}}).values
        blob = json.dumps(values, default=str) + json.dumps(out, default=str)
        for token in self.tokens.values():
            self.assertNotIn(token, blob)
        self.assertNotIn(self.tokens["sender"], Path(out["results"][0]["pdf_path"]).read_bytes().decode("latin-1"))

    def test_optional_cover_note_writer(self):
        seen = {}

        def writer(facts):
            seen.update(facts)
            return "Custom note for " + facts["department"]

        nodes.set_cover_note_writer(writer)
        out = self.wf().run({"text": "balanced brief for Paris to fire"})
        body = self.client.get_message("fire", out["results"][0]["message_id"])["body"]
        self.assertIn("Custom note for Fire & Emergency Mgmt", body)
        self.assertEqual(set(seen), {"department", "official", "city", "scenario", "weights_pct", "hexagons", "top_h3", "top_rank",
                                     "top_hvi", "warnings", "sop_actions"})
        self.assertTrue(all("[" in a for a in seen["sop_actions"]))   # retrieved SOP actions carry source ids
        nodes.set_cover_note_writer(lambda facts: 1 / 0)               # failing writer falls back to the template
        out = self.wf().run({"text": "balanced brief for Paris to fire"})
        self.assertIn("Attached is the Heat Vulnerability brief", self.client.get_message("fire", out["results"][0]["message_id"])["body"])
        nodes.set_cover_note_writer(None)                               # no writer: default template
        out = self.wf().run({"text": "balanced brief for Paris to fire"})
        self.assertEqual(out["results"][0]["status"], "delivered")

    def test_pdf_stored_in_mailbox_matches_local_file(self):
        out = self.wf().run({"text": "balanced brief for Paris to medical"})
        r = out["results"][0]
        msg = self.client.get_message("medical", r["message_id"])
        stored = self.client.get_attachment("medical", r["message_id"], msg["attachments"][0]["name"])
        self.assertEqual(stored, Path(r["pdf_path"]).read_bytes())
        self.assertTrue(stored.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
