# EU SOP playbook (retrieval)

Writes the neighbourhood action playbook from EU / WHO Europe heat-health guidance instead of fixed US-style text
(LIHEAP, 211, Justice40). Used in every brief PDF for European cities, in the map inspector and the map's own PDF
export (local app), and in notebook Section 6.

| Section | Audience |
|---|---|
| A. Emergency heatwave response | city officials (fire, medical, water and public works) |
| B. Emergency heatwave response | residents |
| C. Long-term equity and capital planning (1-5 years) | planners |

## How it works

1. `corpus/eu_heat_sops.md` holds 23 short passages, each a paraphrase of a cited source with an audience, a department,
   a trigger (`temp>=35 | dept=climate`) and an action template (`peak {temp} °C`).
2. A query is built from the hexagon (lead department, heat, nights, vulnerability, canopy, surfaces).
3. BM25 ranks the passages whose triggers hold. Pinned passages (`pin: yes`: heatstroke first aid with 112, equity
   priority when SVI >= 65) are always kept.
4. Officials get the best action per department (two for the brief's own department); residents up to 5; long-term up to 4.
5. Actions are filled with the hexagon's numbers and carry their source ids; the PDF lists the sources.
6. The top actions are also passed to the LLM cover note as facts, so it can cite them.

No model writes the playbook. The text comes from the corpus, the numbers from the data.

## Sources (`sources.json`)

WHO Regional Office for Europe 2011 (public health advice on heat), WHO Europe 2008 heat-health action plans guidance,
WHO Europe 2021 updated evidence, WHO 2026 heat-health action plans (second edition), European Resuscitation Council
Guidelines 2021: First aid, European Commission 112 page.

Passages are paraphrased summaries written for this project, not quotations. **Check the originals before operational or
clinical use.** `fetch_sources.ps1` downloads the source PDFs into `sources_raw/` for reading; they are git-ignored and
not redistributed.

`verify_sources.py` checks the key medical and threshold facts in the corpus against those PDFs and prints the surrounding
source text (last run: 9 of 9 found). The passages have not been reviewed by a clinician or public-health officer.

## Scope

European cities only (city `timezone` in `index.json` starts with `Europe/`). US cities keep the original playbook, because
the corpus uses 112 and EU programmes.

## Add a passage

Append a `## ID` block to `corpus/eu_heat_sops.md` with `source`, `section`, `dept`, `when`, `label`, `action`, `guidance`,
`keywords` (optional `pin: yes`). Source ids must exist in `sources.json`. The loader rejects unknown sources, sections and
triggers. Then run `python -m unittest rag.test_rag` and, for Colab, `python build_notebook_workflow_cell.py`.

## Endpoints and checks

- `POST /api/playbook {"city", "res", "weights", "h3"}`: playbook for one hexagon (local app, used by the map inspector).
- `python -m unittest rag.test_rag` (8 tests), `python rag/check_live.py 8000` with the app running.
