"""Tests for the EU SOP retrieval playbook. Run from local_app/:  python -m unittest rag.test_rag -v"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import rag

APP = Path(__file__).resolve().parent.parent
EXAMPLE = {"rank": 2, "rank_delta": 9, "dept": "svi", "h3": "881fb46661fffff",
           "metrics": {"summer_max_c": 36.3, "tropical_nights": 30, "svi_percentile": 85.5,
                       "tree_canopy_pct": 7.2, "impervious_pct": 80.1}}
US_TERMS = re.compile(r"LIHEAP|\b211\b|Justice40|911", re.I)


def ids(pb, section):
    return [a["id"] for a in pb["sections"][section]]


class CorpusTests(unittest.TestCase):
    def test_corpus_is_valid(self):
        self.assertGreaterEqual(len(rag.PASSAGES), 20)
        for p in rag.PASSAGES:
            self.assertTrue(p["sources"] and all(s in rag.SOURCES for s in p["sources"]), p["id"])
            self.assertIn(p["section"], rag.SECTIONS)
            self.assertIn(p["dept"], ("fire", "medical", "water", "all"))
            self.assertIsNone(US_TERMS.search(p["action"] + p["guidance"]), p["id"])
        for sid, meta in rag.SOURCES.items():
            if not sid.startswith("_"):
                self.assertTrue(meta["url"].startswith("https://"), sid)

    def test_bad_corpus_is_rejected(self):
        bad_cases = {
            "unknown source": "source: NOPE\nsection: residents\ndept: all\nwhen: always\nlabel: x\naction: x\nguidance: x\nkeywords: x\n",
            "bad trigger": "source: WHO-EURO-2011\nsection: residents\ndept: all\nwhen: __import__('os')\nlabel: x\naction: x\nguidance: x\nkeywords: x\n",
            "missing field": "source: WHO-EURO-2011\nsection: residents\ndept: all\nwhen: always\nlabel: x\n",
            "bad section": "source: WHO-EURO-2011\nsection: mayor\ndept: all\nwhen: always\nlabel: x\naction: x\nguidance: x\nkeywords: x\n",
        }
        for label, body in bad_cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as d:
                (Path(d) / "x.md").write_text("## X-1\n" + body, encoding="utf-8")
                with self.assertRaises(ValueError):
                    rag.load_corpus(d)


class TriggerTests(unittest.TestCase):
    def test_trigger_logic(self):
        v = rag.hex_profile(EXAMPLE)
        self.assertTrue(rag.triggered("temp>=35 | dept=climate", v))
        self.assertTrue(rag.triggered("dept=svi & svi>=65", v))
        self.assertFalse(rag.triggered("dept!=svi", v))
        self.assertFalse(rag.triggered("temp<35 & nights>=20", v))
        self.assertTrue(rag.triggered("always", v))


class PlaybookTests(unittest.TestCase):
    def test_example_hexagon(self):
        pb = rag.build_playbook(EXAMPLE)
        off = pb["sections"]["officials"]
        self.assertEqual([a["label"] for a in off], ["Fire/EMS dispatch", "Health & social services", "Public works operations"])
        self.assertIn("36.3 °C", off[0]["text"])
        self.assertIn("39 °C", off[0]["text"])                   # ERC cooling end point
        self.assertIn("85.5%", off[1]["text"])
        res = ids(pb, "residents")
        self.assertEqual(res[0], "RES-HEATSTROKE")                # pinned, safety-critical
        self.assertIn("RES-FANS-HIGH-TEMP", res)                  # fans warning above 35 °C
        self.assertNotIn("RES-NIGHT-COOLING", res)                # fan advice only below 35 °C
        heat = pb["sections"]["residents"][0]["text"]
        self.assertIn("112", heat)
        self.assertIn("Do not give paracetamol or aspirin", heat)
        self.assertEqual(ids(pb, "longterm")[0], "LT-EQUITY")    # pinned when SVI >= 65
        self.assertIn("7.2%", " ".join(a["text"] for a in pb["sections"]["longterm"]))
        text = json.dumps(pb["sections"])
        self.assertIsNone(US_TERMS.search(text))
        self.assertTrue(all(a["sources"] for acts in pb["sections"].values() for a in acts))
        self.assertEqual(set(pb["sources"]), {s for acts in pb["sections"].values() for a in acts for s in a["sources"]})

    def test_profile_changes_actions(self):
        mild = {"rank": 40, "rank_delta": -3, "dept": "climate",
                "metrics": {"summer_max_c": 33.0, "tropical_nights": 25, "svi_percentile": 30,
                            "tree_canopy_pct": 28, "impervious_pct": 40}}
        pb = rag.build_playbook(mild)
        res, lt, off = ids(pb, "residents"), ids(pb, "longterm"), ids(pb, "officials")
        self.assertIn("RES-HEATSTROKE", res)
        self.assertIn("RES-NIGHT-COOLING", res)
        self.assertNotIn("RES-FANS-HIGH-TEMP", res)
        self.assertNotIn("RES-NEIGHBOURS", res)                   # SVI 30 < 60
        self.assertNotIn("LT-EQUITY", lt)
        self.assertNotIn("LT-SURFACES", lt)                       # impervious 40 < 55
        self.assertIn("MEDICAL-ALERTS", off)                      # low SVI: alerts instead of outreach
        self.assertNotIn("MEDICAL-OUTREACH", off)

    def test_department_lens_and_brief(self):
        brief = {"official": "water", "rows": [dict(EXAMPLE, dept="climate")]}
        pb = rag.build_for_brief(brief)
        self.assertIn("WATER-SUPPLY", ids(pb, "officials"))       # dept=morph & imperv >= 55
        self.assertTrue(rag.key_points(pb)[0].endswith("]"))

    def test_search(self):
        hits = [p["id"] for _, p in rag.search("heatstroke first aid 112", 3)]
        self.assertIn("RES-HEATSTROKE", hits)
        self.assertEqual(rag.search("zzzz qqqq"), [])


class PdfTests(unittest.TestCase):
    def test_pdf_contains_cited_sop_playbook(self):
        sys.path.insert(0, str(APP / "generated"))
        import kiro_core as core
        import fitz
        ds_path = core.DATA_DIR / "paris-r8.json.gz"
        if not ds_path.is_file():
            self.skipTest("sample data missing; run app.py once")
        rows = core.score_dataset(core.load_dataset("paris", 8), (80, 10, 10), 8)
        for r in rows:
            r["rank_delta"] = 0
        brief = core.build_brief(rows, "fire", 5)
        brief["playbook"] = rag.build_for_brief(brief)
        ctx = {"city_label": "Paris, FR", "res": 8, "weights": [80, 10, 10], "scenario": "heatwave", "query": "test",
               "n_cells": len(rows), "generated": "now", "sources": ["synthetic"], "warnings": []}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "b.pdf"
            core.render_pdf(brief, ctx, out)
            text = "".join(page.get_text() for page in fitz.open(str(out)))
        for needle in ("A. Emergency heatwave response: for city officials", "B. Emergency heatwave response: for residents",
                       "C. Long-term equity", "[ERC-2021-FA", "call 112", "SOP sources"):
            self.assertIn(needle, text.replace("\n", " "))
        self.assertIsNone(US_TERMS.search(text))


if __name__ == "__main__":
    unittest.main(verbosity=2)
