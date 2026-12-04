"""Property-based tests (Hypothesis) for the core invariants.
Run from local_app/:   python -m unittest test_properties -v      (needs: pip install hypothesis)

Each property maps to a requirement in .kiro/specs/langgraph-city-briefing/requirements.md."""
import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path

from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP / "generated"))
sys.path.insert(0, str(APP))
import kiro_core as core  # noqa: E402
import rag  # noqa: E402
from workflow import llm  # noqa: E402

spec = importlib.util.spec_from_file_location("hvi_mail_server", APP / "mail_api" / "server.py")
mail_server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mail_server)

SETTINGS = settings(max_examples=200, deadline=None, suppress_health_check=[HealthCheck.too_slow])
unit = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)
weight = st.floats(min_value=0.0, max_value=100.0, allow_nan=False)
INDEX_META = {"cities": {"paris": {"label": "Paris, FR", "resolutions": [8, 9], "timezone": "Europe/Paris"},
                         "baltimore": {"label": "Baltimore, MD", "resolutions": [8], "timezone": "America/New_York"}}}


@st.composite
def datasets(draw):
    n = draw(st.integers(min_value=1, max_value=25))
    cells = []
    for i in range(n):
        cells.append({"h3": f"88{i:013x}", "scores": {"exposure": draw(unit), "sensitivity": draw(unit), "adaptive_deficit": draw(unit)},
                      "metrics": {"summer_max_c": draw(st.floats(28, 45)), "tropical_nights": draw(st.integers(0, 60)),
                                  "svi_percentile": draw(st.floats(0, 100)), "tree_canopy_pct": draw(st.floats(0, 60)),
                                  "impervious_pct": draw(st.floats(0, 100))}})
    return {"cells": cells}


@st.composite
def weight_triples(draw):
    w = draw(st.tuples(weight, weight, weight))
    assume(sum(w) > 1e-6)
    return w


class ScoringProperties(unittest.TestCase):
    @SETTINGS
    @given(datasets(), weight_triples(), st.floats(min_value=0.01, max_value=1000))
    def test_ranking_is_invariant_to_weight_scale(self, ds, w, k):
        """R2.1 / policy: raw slider values are normalized, so scaling all weights changes nothing."""
        a = core.score_dataset(ds, w, 8)
        b = core.score_dataset(ds, tuple(x * k for x in w), 8)
        self.assertEqual([r["dept"] for r in a], [r["dept"] for r in b])
        for ra, rb in zip(a, b):
            self.assertAlmostEqual(ra["hvi"], rb["hvi"], places=9)

    @SETTINGS
    @given(datasets(), weight_triples())
    def test_scores_shares_and_ranks(self, ds, w):
        rows = core.score_dataset(ds, w, 8)
        self.assertEqual(sorted(r["rank"] for r in rows), list(range(1, len(rows) + 1)))   # ranks are a permutation
        self.assertEqual([r["hvi"] for r in rows], sorted((r["hvi"] for r in rows), reverse=True))
        for r in rows:
            self.assertGreaterEqual(r["hvi"], 0.0)
            self.assertLessEqual(r["hvi"], 1.0 + 1e-9)                                     # convex combination of [0, 1] scores
            shares = r["attr"]
            if r["hvi"] > 1e-6:
                self.assertAlmostEqual(shares["exp"] + shares["sens"] + shares["adap"], 100.0, delta=0.2)
            best = max(shares.values())                                                     # lead department = largest share
            expected = {"exp": "climate", "sens": "svi", "adap": "morph"}
            self.assertEqual(shares[{v: k for k, v in expected.items()}[r["dept"]]], best)
            self.assertTrue(all(v >= 0 for v in r["budget"].values()))

    @SETTINGS
    @given(datasets(), weight_triples(), st.sampled_from(["fire", "water", "medical"]), st.integers(1, 25))
    def test_brief_rows_belong_to_department_or_fallback(self, ds, w, official, top_n):
        """R2.2: a brief holds only hexagons led by its department, or a labelled fallback of at most 3."""
        rows = core.score_dataset(ds, w, 8)
        brief = core.build_brief(rows, official, top_n)
        dept = core.OFFICIALS[official]["dept_key"]
        self.assertTrue(brief["rows"])
        if brief["fallback"]:
            self.assertLessEqual(len(brief["rows"]), 3)
        else:
            self.assertTrue(all(r["dept"] == dept for r in brief["rows"]))
            self.assertLessEqual(len(brief["rows"]), top_n)


json_values = st.recursive(st.none() | st.booleans() | st.integers(-10**6, 10**6) | st.floats(allow_nan=True) | st.text(max_size=12),
                           lambda c: st.lists(c, max_size=4) | st.dictionaries(st.text(max_size=8), c, max_size=4), max_leaves=12)


class ValidationProperties(unittest.TestCase):
    @SETTINGS
    @given(st.fixed_dictionaries({}, optional={"city": st.sampled_from(["paris", "baltimore", "gotham"]) | json_values,
                                               "res": st.sampled_from([8, 9, 10]) | json_values,
                                               "weights": st.lists(st.floats(allow_nan=True, allow_infinity=True) | json_values, max_size=4),
                                               "top_n": st.integers(-5, 40) | json_values,
                                               "to": st.lists(st.sampled_from(["fire", "water", "medical", "mayor"]), max_size=4) | json_values}))
    def test_validation_accepts_only_safe_requests(self, raw):
        """R1.2 / R9: arbitrary JSON either raises a clean ValueError/TypeError/KeyError or yields a safe request."""
        try:
            p = core.validate_request(raw, INDEX_META)
        except (ValueError, TypeError, KeyError):
            return
        self.assertIn(p["city"], INDEX_META["cities"])
        self.assertIn(p["res"], INDEX_META["cities"][p["city"]]["resolutions"])
        self.assertEqual(len(p["weights"]), 3)
        self.assertTrue(all(math.isfinite(x) and 0 <= x <= 100 for x in p["weights"]) and sum(p["weights"]) > 0)
        self.assertTrue(1 <= p["top_n"] <= 25)
        self.assertTrue(set(p["to"]) <= set(core.OFFICIALS))


fact_numbers = st.lists(st.integers(0, 999), min_size=1, max_size=6)


class GroundingProperties(unittest.TestCase):
    @SETTINGS
    @given(fact_numbers, st.lists(st.sampled_from(["The", "brief", "covers", "hexagons", "in", "Paris", "with", "rank"]), min_size=1, max_size=10))
    def test_notes_using_only_fact_numbers_pass(self, nums, words):
        """R7.4: a note whose numbers all come from the facts is accepted."""
        facts = {"values": nums}
        note = " ".join(words) + " " + " and ".join(str(n) for n in nums) + "."
        self.assertTrue(llm.check_grounded(note, facts))

    @SETTINGS
    @given(fact_numbers, st.integers(0, 10**6))
    def test_any_invented_number_is_rejected(self, nums, extra):
        """R7.4: a single number that is not in the facts rejects the note."""
        assume(str(extra) not in {str(n) for n in nums})
        with self.assertRaises(llm.ProviderError):
            llm.check_grounded(f"It covers {extra} hexagons.", {"values": nums})


class RagProperties(unittest.TestCase):
    profile = st.fixed_dictionaries({"temp": st.floats(25, 48), "nights": st.floats(0, 80), "svi": st.floats(0, 100),
                                     "canopy": st.floats(0, 60), "imperv": st.floats(0, 100), "rank": st.floats(1, 300),
                                     "delta": st.floats(-100, 100), "dept": st.sampled_from(["climate", "svi", "morph"])})

    @SETTINGS
    @given(profile, st.sampled_from(["temp", "nights", "svi", "canopy", "imperv"]), st.sampled_from([">=", "<=", ">", "<"]),
           st.integers(0, 100))
    def test_trigger_matches_python_comparison(self, v, var, op, n):
        """R7b.2: the trigger parser (no eval) agrees with Python's own comparison."""
        expected = {">=": v[var] >= n, "<=": v[var] <= n, ">": v[var] > n, "<": v[var] < n}[op]
        self.assertEqual(rag.triggered(f"{var}{op}{n}", v), expected)
        self.assertEqual(rag.triggered(f"{var}{op}{n} | always", v), True)

    @SETTINGS
    @given(st.text(max_size=40))
    def test_trigger_grammar_rejects_code(self, s):
        """R9: anything that is not a known variable comparison is not a valid trigger term."""
        if rag.TRIGGER_RE.match(s.strip()):
            self.assertRegex(s.strip(), r"^(temp|nights|svi|canopy|imperv|rank|delta|dept|always)")

    @SETTINGS
    @given(profile)
    def test_playbook_always_has_heatstroke_first_aid_and_citations(self, v):
        """R7b.3 / R7b.4: every hexagon gets the pinned 112 heatstroke passage, and every action is cited."""
        row = {"rank": v["rank"], "rank_delta": v["delta"], "dept": v["dept"],
               "metrics": {"summer_max_c": v["temp"], "tropical_nights": v["nights"], "svi_percentile": v["svi"],
                           "tree_canopy_pct": v["canopy"], "impervious_pct": v["imperv"]}}
        pb = rag.build_playbook(row)
        self.assertEqual(pb["sections"]["residents"][0]["id"], "RES-HEATSTROKE")
        self.assertIn("112", pb["sections"]["residents"][0]["text"])
        acts = [a for s in pb["sections"].values() for a in s]
        self.assertTrue(all(a["sources"] for a in acts))
        self.assertTrue(all("{" not in a["text"] for a in acts))                              # every template slot filled
        if v["temp"] >= 35:
            self.assertNotIn("RES-NIGHT-COOLING", [a["id"] for a in pb["sections"]["residents"]])  # no fan advice above 35 °C


class MailApiProperties(unittest.TestCase):
    @SETTINGS
    @given(st.text(max_size=200))
    def test_attachment_names_are_always_safe(self, name):
        """R9.3: stored file names never escape the mailbox folder."""
        safe = mail_server.MailStore.safe_name(name)
        self.assertTrue(safe.lower().endswith(".pdf"))
        self.assertNotIn("/", safe)
        self.assertNotIn("\\", safe)
        self.assertFalse(safe.startswith("."))
        self.assertRegex(safe, r"^[A-Za-z0-9._-]+$")
        self.assertLessEqual(len(safe), 124)


if __name__ == "__main__":
    unittest.main(verbosity=2)
