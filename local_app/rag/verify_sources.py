"""Checks key facts in corpus/eu_heat_sops.md against the downloaded source PDFs (sources_raw/, see fetch_sources.ps1).
Prints a short context snippet for each fact so a person can confirm it. Run from local_app/: python rag/verify_sources.py"""
import re
from pathlib import Path

import fitz

RAW = Path(__file__).resolve().parent / "sources_raw"
CHECKS = [
    ("who_euro_2011_public_health_advice.pdf", "indoor below 32 °C day / 24 °C night", r"32\s*°?\s*C[^.]{0,80}24\s*°?\s*C|below 32"),
    ("who_euro_2011_public_health_advice.pdf", "fans may not prevent heat illness above 35 °C", r"fans?[^.]{0,160}35\s*°?\s*C|35\s*°?\s*C[^.]{0,160}fans?"),
    ("who_euro_2011_public_health_advice.pdf", "do not give aspirin (acetylsalicylic acid) or paracetamol", r"acetylsalicylic|paracetamol"),
    ("who_euro_2011_public_health_advice.pdf", "medicines stored below 25 °C", r"25\s*°?\s*C"),
    ("who_euro_2011_public_health_advice.pdf", "cool packs neck, armpits, groin; water spray", r"axilla|armpit|groin"),
    ("erc_2021_first_aid.pdf", "whole-body cold-water immersion for heatstroke", r"immersion"),
    ("erc_2021_first_aid.pdf", "cool until core temperature below 39 °C", r"below\s*39"),
    ("erc_2021_first_aid.pdf", "water temperature 1-26 °C", r"\(1\W{0,3}26\W{0,3}C\)"),   # the PDF drops the dash and degree sign
    ("who_2026_hhap_exec_summary.pdf", "heat-health action plan core elements", r"core element|warning system|lead"),
]


def text_of(name):
    p = RAW / name
    if not p.is_file():
        return None
    return re.sub(r"\s+", " ", " ".join(page.get_text() for page in fitz.open(str(p))))


cache = {}
for name, fact, pattern in CHECKS:
    if name not in cache:
        cache[name] = text_of(name)
    t = cache[name]
    if t is None:
        print(f"[missing ] {name}: {fact}")
        continue
    m = re.search(pattern, t, re.I)
    snippet = t[max(0, m.start() - 110): m.end() + 110] if m else ""
    print(f"[{'found' if m else 'NOT FOUND':<9}] {name}: {fact}")
    if m:
        print(f"            ...{snippet}...")
