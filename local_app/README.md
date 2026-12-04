# Frankenstein HVI: local app (Python backend)

The 3D map is served by a Python program on your computer. The map has a **Send to Officials** button
that calls the Python backend, which builds one PDF brief per official and delivers it to simulated mailboxes.

## Run

```
pip install h3 reportlab
python app.py            # or: python app.py 8080
```

Open http://127.0.0.1:8000 (mailboxes: http://127.0.0.1:8000/mailbox). Stop with Ctrl+C.

On first start the app creates sample data for Paris, Madrid and Athens in `data/sample/` (synthetic, same
schema as production). To use real data, put your `*.json.gz` files and `index.json` there.

## Engines

| `BRIEF_ENGINE` | What runs |
|---|---|
| `legacy` (default) | Plain functions, in-process mock mailboxes |
| `workflow` | LangGraph workflow (`workflow/`) and the mock mail API (`mail_api/`) with one endpoint group per department |

```
pip install -r requirements.txt
set BRIEF_ENGINE=workflow          (PowerShell: $env:BRIEF_ENGINE = "workflow")
python app.py
```

In workflow mode the app starts the mail API on port 8025 (`MAIL_API_PORT` to change). Mailboxes: `/api/mail/fire`, `/api/mail/water`, `/api/mail/medical`. To run the mail API alone: `python mail_api/server.py`. Tokens are generated into `mail_api/data/tokens.json` (git-ignored) unless you set `MAIL_API_SENDER_TOKEN` and `MAIL_API_TOKEN_FIRE|WATER|MEDICAL`.

Use the workflow from Python:

```python
from workflow import Workflow
wf = Workflow()                                         # approval=True adds a pause before sending
out = wf.run({"text": "heatwave brief for Paris res 8, top 10, to fire, water and medical"})
print(out["summary"])
```

### LLM cover notes (LangChain chain: Kiro by default, Gemini optional)

| `HVI_LLM_PROVIDER` | Setup |
|---|---|
| `kiro` (default) | Kiro CLI installed, then `kiro-cli login` or `$env:KIRO_API_KEY = "<your key>"` |
| `gemini` | `$env:GEMINI_API_KEY = "<your key>"` (optional `$env:GEMINI_MODEL`, default `gemini-2.5-flash`) |
| `none` | nothing; the fixed template is used |

At start-up the app prints which one is active, for example `LLM cover notes: kiro not available (...); using the template`. The LLM writes only the cover note. A note containing any number that is not in the facts is rejected and the template is used. Keys are read from the environment only. Check a provider with `python -m workflow.test_llm live`.

### Approval before sending

Tick "Let me review the PDFs and approve before sending" in the dialog (workflow engine). The briefs are built, shown as links, and sent only after **Approve and send**.

Tests (from `local_app/`): `python mail_api/test_mail_api.py` (9), `python -m unittest workflow.test_workflow` (16), `python -m unittest workflow.test_llm` (12), `python test_notebook_section6.py` (notebook Section 6, both notebooks), and with the app running `python test_app.py <port>`.

## Use

1. Move the sliders, pick a city, and click **Send to Officials** (top bar, next to PDF Plan).
2. Tick Fire, Water, Medical, choose how many top hexagons, click **Send**.
3. Open the PDFs from the dialog or from `/mailbox`. Files are stored in `outbox/mailboxes/<address>/`.

## Files

| File | Purpose |
|---|---|
| `app.py` | HTTP server, routes, builds the map page and injects the button |
| `send_ui.html` | Button dialog and its JavaScript (injected into the map) |
| `generated/kiro_core.py` | Scoring, PDF (reportlab), in-process mock mail. Same logic as notebook Section 5 (plus policy warnings and normalized weights in the PDF header) |
| `workflow/` | LangGraph workflow: `graph.py`, `nodes.py`, `state.py`, `mail_client.py`, `llm.py` (LangChain chain, Kiro and Gemini providers), tests |
| `rag/` | EU SOP playbook: corpus of paraphrased EU / WHO Europe heat-health passages, BM25 retrieval, `POST /api/playbook`, tests (see `rag/README.md`) |
| `build_notebook_workflow_cell.py` | Writes notebook Section 6 (workflow for Colab) into both notebooks |
| `test_notebook_section6.py` | Runs notebook Sections 2 and 6 locally for both notebooks |
| `mail_api/` | Mock mail API server with a mailbox endpoint group per department, and its tests |
| `generated/data_gen.py`, `generated/map_cell.py` | Sample data generator and the map page, taken from the Europe notebook |
| `extract_from_notebook.py` | One-time helper that produced `generated/` (re-running overwrites hand edits to `kiro_core.py`) |
| `test_app.py` | Calls a running app like the button does and checks input rejection |

## Safety

- Listens on `127.0.0.1` only.
- `POST /api/send-brief` accepts JSON only, checks every field (city, resolution, three weights 0-100, top N 1-25, known officials) and returns HTTP 400 otherwise.
- Mail goes only to the three mock `@mock-city.example` addresses. PDFs are served only if a delivered message references them.
- Real email: set `DELIVERY_MODE = "smtp"` in `generated/kiro_core.py` and the `SMTP_*` environment variables.
