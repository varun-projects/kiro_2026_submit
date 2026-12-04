"""Tests for the LLM cover-note providers (Kiro CLI, Gemini) with fake subprocess / HTTP layers. No key needed.
Run from local_app/:   python -m unittest workflow.test_llm -v
Live checks (real provider, needs a login or key):   python -m workflow.test_llm live"""
import io
import json
import os
import subprocess
import sys
import unittest
import urllib.error

from workflow import llm
from workflow.test_workflow import Base

FACTS = {"department": "Fire & Emergency Mgmt", "official": "Chief Dana Whitaker", "city": "Paris, FR",
         "scenario": "heatwave", "weights_pct": [80.0, 10.0, 10.0], "hexagons": 10, "top_h3": "881fb46753fffff",
         "top_rank": 1, "top_hvi": 0.861, "warnings": ["Social Vulnerability at 10%, below the 15% floor"]}
GOOD_NOTE = ("Attached is the heat brief for Fire & Emergency Mgmt in Paris, FR. It covers 10 hexagons, "
             "led by 881fb46753fffff at rank 1 with HVI 0.861. Social Vulnerability is at 10%, below the 15% floor.")


class FakeRunner:
    def __init__(self, stdout="", returncode=0, stderr="", exc=None):
        self.stdout, self.returncode, self.stderr, self.exc, self.calls = stdout, returncode, stderr, exc, []

    def __call__(self, args, **kw):
        self.calls.append((args, kw))
        if self.exc:
            raise self.exc
        return subprocess.CompletedProcess(args, self.returncode, self.stdout, self.stderr)


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class FakeOpener:
    def __init__(self, payload=None, error=None):
        self.payload, self.error, self.requests = payload, error, []

    def __call__(self, req, timeout=None):
        self.requests.append(req)
        if self.error:
            raise self.error
        return FakeResponse(json.dumps(self.payload).encode())


class GroundingTests(unittest.TestCase):
    def test_accepts_note_with_only_known_numbers(self):
        self.assertEqual(llm.check_grounded(f'  "{GOOD_NOTE}"  ', FACTS), GOOD_NOTE)

    def test_rejects_invented_numbers_empty_and_long(self):
        for bad in ("It covers 12 hexagons.", "Costs reach $560k.", "Deploy by 2027.", "", "x " * 700):
            with self.subTest(bad=bad[:30]):
                with self.assertRaises(llm.ProviderError):
                    llm.check_grounded(bad, FACTS)

    def test_number_formats_match(self):
        self.assertTrue(llm.check_grounded("Weights are 80%, 10% and 10%.", FACTS))     # 80.0 in facts
        self.assertTrue(llm.check_grounded("HVI 0.8610 at rank 01.", FACTS))

    def test_cli_output_cleaning(self):
        raw = "\x1b[32m> \x1b[0mAttached is the brief.\r\n\n▸ Credits: 0.10\nIt covers 10 hexagons.\n"
        self.assertEqual(llm.clean_cli_output(raw), "Attached is the brief. It covers 10 hexagons.")


class KiroProviderTests(unittest.TestCase):
    def test_call_shape_and_no_key_in_args(self):
        os.environ["KIRO_API_KEY"] = "secret-kiro-key-123"
        try:
            run = FakeRunner(stdout="> " + GOOD_NOTE)
            w = llm.CoverNoteWriter(llm.KiroCLIProvider(executable="kiro-cli", runner=run))
            self.assertEqual(w(FACTS), GOOD_NOTE)
        finally:
            del os.environ["KIRO_API_KEY"]
        args, kw = run.calls[0]
        self.assertEqual(args[:4], ["kiro-cli", "chat", "--v2", "--no-interactive"])
        self.assertNotIn("--trust-all-tools", args)
        self.assertFalse(kw["shell"])
        self.assertNotIn("secret-kiro-key-123", " ".join(args) + kw["input"])
        self.assertEqual(kw["env"]["KIRO_API_KEY"], "secret-kiro-key-123")    # passed via env only
        self.assertIn("Paris, FR", kw["input"])                               # facts are in the prompt (stdin)
        self.assertNotEqual(os.path.abspath(kw["cwd"]), os.getcwd())          # runs in an empty temp folder

    def test_failures_raise_and_writer_disables_itself(self):
        cases = [FakeRunner(returncode=1, stderr="Not logged in"), FakeRunner(exc=subprocess.TimeoutExpired("kiro-cli", 90)),
                 FakeRunner(exc=FileNotFoundError()), FakeRunner(stdout="It covers 99 hexagons.")]
        for run in cases:
            with self.subTest(run=run):
                with self.assertRaises(Exception):
                    llm.CoverNoteWriter(llm.KiroCLIProvider(executable="kiro-cli", runner=run))(FACTS)
        run = FakeRunner(returncode=1, stderr="Not logged in")
        w = llm.CoverNoteWriter(llm.KiroCLIProvider(executable="kiro-cli", runner=run), max_failures=2)
        for _ in range(5):
            with self.assertRaises(Exception):
                w(FACTS)
        self.assertEqual(len(run.calls), 2)                                   # stops calling after 2 failures
        self.assertIn("Not logged in", w.last_error)

    def test_availability(self):
        p = llm.KiroCLIProvider(executable="")
        p.executable = None
        self.assertFalse(p.available())
        saved = os.environ.pop("KIRO_API_KEY", None)
        try:
            self.assertFalse(llm.KiroCLIProvider(executable="kiro-cli", runner=FakeRunner(stdout="Not logged in")).available())
            self.assertFalse(llm.KiroCLIProvider(executable="kiro-cli", runner=FakeRunner(returncode=1)).available())
            self.assertTrue(llm.KiroCLIProvider(executable="kiro-cli", runner=FakeRunner(stdout="Logged in as builder")).available())
            os.environ["KIRO_API_KEY"] = "k"
            self.assertTrue(llm.KiroCLIProvider(executable="kiro-cli", runner=FakeRunner(stdout="Not logged in")).available())
        finally:
            os.environ.pop("KIRO_API_KEY", None)
            if saved:
                os.environ["KIRO_API_KEY"] = saved


class GeminiProviderTests(unittest.TestCase):
    def payload(self, text):
        return {"candidates": [{"content": {"parts": [{"text": "thinking...", "thought": True}, {"text": text}]}}]}

    def test_request_shape_and_parsing(self):
        op = FakeOpener(self.payload(GOOD_NOTE))
        w = llm.CoverNoteWriter(llm.GeminiProvider(api_key="g-key-456", opener=op))
        self.assertEqual(w(FACTS), GOOD_NOTE)
        req = op.requests[0]
        self.assertTrue(req.full_url.startswith("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"))
        self.assertNotIn("g-key-456", req.full_url)                           # key in header, not in the URL
        self.assertEqual(req.get_header("X-goog-api-key"), "g-key-456")
        body = json.loads(req.data)
        self.assertIn("Use only the facts", body["systemInstruction"]["parts"][0]["text"])
        self.assertIn("881fb46753fffff", body["contents"][0]["parts"][0]["text"])

    def test_errors(self):
        for op in (FakeOpener(error=urllib.error.HTTPError("u", 403, "forbidden", {}, None)),
                   FakeOpener(error=urllib.error.URLError("down")), FakeOpener({"candidates": []}),
                   FakeOpener(self.payload("It covers 42 hexagons."))):
            with self.subTest(op=op):
                with self.assertRaises(Exception) as ctx:
                    llm.CoverNoteWriter(llm.GeminiProvider(api_key="g-key-456", opener=op))(FACTS)
                self.assertNotIn("g-key-456", str(ctx.exception))
        self.assertFalse(llm.GeminiProvider(api_key="").available() if not os.environ.get("GEMINI_API_KEY") else False)
        with self.assertRaises(ValueError):
            llm.GeminiProvider(api_key="k", model="../evil")


class SelectionTests(unittest.TestCase):
    def test_make_writer(self):
        self.assertIsNone(llm.make_writer("none"))
        with self.assertRaises(ValueError):
            llm.make_writer("openai")
        self.assertIsInstance(llm.make_provider("kiro"), llm.KiroCLIProvider)
        self.assertIsInstance(llm.make_provider("gemini"), llm.GeminiProvider)
        self.assertIn("template", llm.describe(None, "none"))
        self.assertIn("GEMINI_API_KEY", llm.describe(None, "gemini"))


class WorkflowWithLLMTests(Base):
    def test_kiro_note_used_in_delivered_email(self):
        def runner(args, **kw):
            facts = json.loads(kw["input"].split("Facts (JSON):\n", 1)[1])
            note = f"Attached is the brief for {facts['department']} in {facts['city']}, covering {facts['hexagons']} hexagons."
            return subprocess.CompletedProcess(args, 0, note, "")

        from workflow import nodes
        nodes.set_cover_note_writer(llm.CoverNoteWriter(llm.KiroCLIProvider(executable="kiro-cli", runner=runner)))
        out = self.wf().run({"text": "balanced brief for Paris top 5 to fire and medical"})
        for r in out["results"]:
            self.assertEqual((r["status"], r["cover_note"]), ("delivered", "llm:kiro"))
            body = self.client.get_message(r["dept"], r["message_id"])["body"]
            self.assertIn("Attached is the brief for", body)
            self.assertIn("covering 5 hexagons", body)

    def test_ungrounded_llm_note_falls_back_to_template(self):
        from workflow import nodes
        bad = FakeOpener({"candidates": [{"content": {"parts": [{"text": "Budget is 999 million."}]}}]})
        nodes.set_cover_note_writer(llm.CoverNoteWriter(llm.GeminiProvider(api_key="k", opener=bad)))
        out = self.wf().run({"text": "balanced brief for Paris to fire"})
        r = out["results"][0]
        self.assertEqual((r["status"], r["cover_note"]), ("delivered", "template (llm failed)"))
        self.assertNotIn("999", self.client.get_message("fire", r["message_id"])["body"])


def live():
    """Calls the configured real providers once. Prints the outcome, never the key."""
    for name in ("kiro", "gemini"):
        w = llm.make_writer(name)
        if w is None:
            print(f"{name}: not configured ({llm.describe(None, name)})")
            continue
        try:
            print(f"{name}: OK -> {w(FACTS)}")
        except Exception as exc:
            print(f"{name}: FAILED -> {exc}")


if __name__ == "__main__":
    if sys.argv[1:] == ["live"]:
        live()
    else:
        unittest.main(verbosity=2)
