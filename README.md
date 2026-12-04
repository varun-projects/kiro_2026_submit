# Frankenstein HVI

A heat-vulnerability map that turns policy sliders into a PDF brief on each city department's desk, with actions taken from European heat-health guidance.

**Kiroween 2026, Frankenstein category.** Climate reanalysis, census vulnerability and OpenStreetMap data stitched onto one H3 hexagon grid, a Deck.gl 3D map, a LangGraph workflow, a per-department mock mail service, LangChain prompts run by Kiro CLI, and a retrieval playbook from EU / WHO Europe guidance.

![Same city, three policy settings](presentation/figures/fig_weights_compare.png)

## The problem

Heat is among the deadliest weather hazards, and its harm is uneven. Two streets with the same temperature can have very different outcomes because of who lives there and how the street is built. A heat map shows hotspots, but the fire chief, the health commissioner and public works each need different neighbourhoods and different actions, quickly, during a heatwave.

## Quickstart

```
cd local_app
pip install -r requirements.txt
python app.py                       # open http://127.0.0.1:8000
```

LangGraph engine with the per-department mail API:

```
$env:BRIEF_ENGINE = "workflow"      # PowerShell (bash: export BRIEF_ENGINE=workflow)
python app.py                       # mail API on http://127.0.0.1:8025/api/mail
```

Hosted demo: the `vercel/` folder deploys to Vercel as-is (Root Directory `vercel`); see [`EXECUTION_INSTRUCTIONS.md`](EXECUTION_INSTRUCTIONS.md#option-a3-hosted-demo-on-vercel).

Move the sliders, click a hexagon to see its playbook, then click **Send to Officials**. Delivered briefs are at http://127.0.0.1:8000/mailbox. The map loads its libraries and tiles from CDNs, so it needs internet access. Full instructions, including Colab: [`EXECUTION_INSTRUCTIONS.md`](EXECUTION_INSTRUCTIONS.md).

## Features

| Feature | Where |
|---|---|
| 3D map: sliders, presets, rank-change mode, inspector with budget and playbook | `europe_edition/hvi_map_europe.html`, notebooks Section 4 |
| Lead department per hexagon (largest pillar share) | `local_app/generated/kiro_core.py` |
| One PDF brief per department, with normalized weights, policy warnings, rank change | `kiro_core.render_pdf` |
| **Send to Officials** button, optional review and approval before sending | `local_app/app.py`, `local_app/send_ui.html` |
| LangGraph workflow: parallel prepare and deliver, retries, read-back confirmation | `local_app/workflow/` |
| Mock mail API: `/api/mail/fire`, `/water`, `/medical`, per-department tokens | `local_app/mail_api/` |
| LLM cover notes: Kiro CLI (default) or Gemini, grounding check on numbers | `local_app/workflow/llm.py` |
| EU SOP playbook by retrieval, with citations; heatstroke first aid always included | `local_app/rag/` |
| Colab notebooks: US edition and Europe edition, Sections 5 and 6 | `pass_to_Kiro/`, `europe_edition/` |

## Architecture

```
 browser map --JSON--> app.py --> LangGraph workflow --> kiro_core (score, PDF) + rag (EU SOP playbook)
                                        |                        \--> LLM cover note (Kiro CLI / Gemini)
                                        \--Bearer--> mock mail API: /api/mail/fire | /water | /medical
```

All servers use the Python standard library and listen on 127.0.0.1 only. Flowcharts of the blocks, the data flow, the LangGraph workflow and one send request: [`docs/architecture.md`](docs/architecture.md).

## Tests

From `local_app/`:

```
python mail_api/test_mail_api.py          # 9
python -m unittest workflow.test_workflow # 16
python -m unittest workflow.test_llm      # 12
python -m unittest rag.test_rag           # 8
python test_notebook_section6.py          # notebook Section 6, both notebooks
python -m unittest test_properties        # 10 Hypothesis properties (pip install hypothesis)
```

With the app running: `python test_app.py 8000`, `python mail_api/check_live.py`, `python rag/check_live.py 8000`.

## Data and sources

- The sample data is **synthetic**, generated with the production schema (ERA5-Land, OpenStreetMap, social-vulnerability fields). No third-party data is shipped.
- The SOP playbook paraphrases WHO Europe (2008, 2011, 2021), WHO (2026) and European Resuscitation Council (2021) guidance and cites it by source id; see `local_app/rag/sources.json`. The source PDFs are downloaded locally by `local_app/rag/fetch_sources.ps1` and are not redistributed.
- Third-party libraries and terms: see [`SUBMISSION.md`](SUBMISSION.md).

## Layout

| Path | Contents |
|---|---|
| `.kiro/` | specs, steering, hooks |
| `local_app/` | local app, workflow, mail API, LLM, RAG, tests |
| `pass_to_Kiro/` | original notebook (US: Baltimore, Richmond) with Sections 5 and 6, `IMPLEMENTATION.md` |
| `europe_edition/` | Europe notebook (Paris, Madrid, Athens), standalone map |
| `presentation/` | Beamer slides, narration, figures |
| `docs/how-kiro-was-used.md` | how Kiro was used |
| `SUBMISSION.md` | Devpost text, disclosures, third-party terms |
| `supplementary/` | earlier notebook versions and `.py` exports (pre-existing work), the weighting policy document, hackathon rules |

## How Kiro was used

Spec-driven development for the workflow (`.kiro/specs/langgraph-city-briefing/`), five steering docs, three on-save hooks (security review, code quality, doc sync), Kiro CLI headless as the run-time LLM, and the Kiro IDE agent for the build. Details: [`docs/how-kiro-was-used.md`](docs/how-kiro-was-used.md).

## Limits

Synthetic data; budgets in US dollars; no live LLM note produced yet; SOP passages checked against the sources for key facts but not reviewed by a clinician; policy guardrail 3 not enforced.

## Licence

MIT, see [`LICENSE`](LICENSE).
