# Kiroween 2026 submission: Frankenstein HVI

Draft text for the Devpost submission form. Items marked `[FILL IN: ...]` need the author.

## Category

**Frankenstein.** The app stitches together parts that were never meant to meet: ECMWF ERA5-Land climate reanalysis, census social-vulnerability data and OpenStreetMap built-environment data on one H3 hexagon grid; a Deck.gl 3D map in the browser; a Python PDF generator; a LangGraph workflow; a mock mail service with one mailbox per city department; a LangChain prompt run by Kiro CLI; and a retrieval playbook from EU / WHO Europe heat-health guidance.

Bonus categories: `[FILL IN: none / Social Blitz / Blog / ...]`

## One line

A heat-vulnerability map that turns the current policy sliders into a PDF brief on each city department's desk: fire, health and public works each get only the neighbourhoods they are responsible for, with actions taken from European heat-health guidance.

## Text description

Heat is among the deadliest weather hazards, and its harm is uneven: two streets with the same temperature can have very different outcomes because of who lives there and how the street is built. Frankenstein HVI scores each hexagon of a city on three pillars (climate exposure, social vulnerability, urban morphology). The weights come from sliders governed by a written municipal policy.

Features:
- **3D map** (single HTML page, Deck.gl + MapLibre): sliders and policy presets, rank-change mode, department icons, a per-hexagon inspector with budget estimate and action playbook.
- **Lead department routing:** the largest pillar share decides who acts: Fire & Emergency, Health & Medical, or Water & Public Works.
- **Send to Officials:** one button builds one PDF brief per department and delivers it to that department's mailbox.
- **PDF briefs:** recipient, normalized weights, policy warnings (e.g. Social Vulnerability below the 15 % floor in an emergency run), priority hexagons with rank change, costs, and a three-part playbook.
- **EU SOP playbook (RAG):** for European cities, the playbook (A. officials, B. residents, C. long-term) is retrieved from paraphrased EU / WHO Europe guidance and filled with the hexagon's numbers; each action carries its source ids. Heatstroke first aid (call 112, cool at once, no paracetamol or aspirin) is always included.
- **LangGraph workflow:** parallel per-department preparation and delivery, retries on server errors, read-back confirmation, and an optional approval pause so a person can review the PDFs first.
- **Mock mail API:** `/api/mail/fire`, `/water`, `/medical`; sender and per-department tokens; PDF-only attachments; localhost only; reserved `.example` addresses so nothing leaves the machine.
- **LLM cover notes:** Kiro CLI by default, Gemini optional; any note with a number not in the facts is rejected.
- **Notebooks:** the same features in Google Colab (US edition: Baltimore, Richmond; Europe edition: Paris, Madrid, Athens).

## Links

- Code: https://github.com/varun-projects/kiro_2026_submit (branch `main`)
- Running app: https://kirohack-initialwork-gis-hvi-city-b.vercel.app/. Built from the `vercel/` folder (Root Directory `vercel`); see `EXECUTION_INSTRUCTIONS.md`, "Option A3". The full feature set (including review before sending and Kiro CLI cover notes) runs locally with `python app.py`.
- Demo video (under 3 minutes, public on YouTube): `[FILL IN: URL]`. A shot-by-shot script is in `presentation/narrative.md` ("Live demo").

## How to run

```
cd local_app
pip install -r requirements.txt
python app.py                         # http://127.0.0.1:8000
# LangGraph engine and mail API:  $env:BRIEF_ENGINE = "workflow"; python app.py
```

Full instructions: `EXECUTION_INSTRUCTIONS.md`.

## How Kiro was used

See `docs/how-kiro-was-used.md`.

## Pre-existing work (disclosure)

- The original Colab notebooks (`supplementary/frankenstein_hvi_colab*.ipynb`, `supplementary/*_direct_3d*.ipynb`, the `.py` exports) and the weighting policy document (`supplementary/hvi_weighting_policy_directive_*`) were written by the author between 26 and 28 November 2026, before the Kiro work in this repo. The notebook in `pass_to_Kiro/` is that starting point. `[FILL IN: confirm these dates fall inside the Submission Period, or state that this part is pre-existing.]`
- Everything else was built with Kiro on 2–4 December 2026: notebook Sections 5 and 6, `europe_edition/`, `local_app/` (app, workflow, mail API, LLM, RAG, tests), `presentation/`, `.kiro/`, and the docs.

## Third-party components and data

| Component | Use | Terms |
|---|---|---|
| MapLibre GL JS 4.7.1, deck.gl 9.0.16, jsPDF 2.5.1 | map and in-browser PDF, from unpkg / jsDelivr | BSD-3 / MIT / MIT |
| CARTO Dark Matter basemap | map tiles | CARTO basemap terms; attribution to CARTO and OpenStreetMap contributors. `[FILL IN: check that the CARTO basemap terms cover this use]` |
| h3, reportlab, langgraph, langchain-core, PyMuPDF | Python libraries | Apache-2.0 / BSD / MIT / MIT / AGPL-3.0 (PyMuPDF is used only by tests and figure scripts) |
| Kiro CLI, Gemini API | optional LLM cover notes | the user's own Kiro or Google account terms |
| WHO Europe, WHO, ERC, European Commission guidance | paraphrased SOP passages with citations | not redistributed; see `local_app/rag/sources.json` |
| Sample data | synthetic, generated with the production schema | no third-party data shipped |

## Honest limits

- The shipped data is synthetic.
- Budgets are planning estimates in US dollars.
- A live cover note from a real LLM has not been produced in this repo.
- The SOP passages have been checked against the source PDFs for key facts, but not reviewed by a clinician or public-health officer.
- Policy guardrail 3 (no emergency weights for capital funds) is not enforced.
