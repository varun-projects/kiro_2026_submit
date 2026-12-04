# Execution Instructions

How to run the Frankenstein HVI project and send department briefs to the (mock) city officials.

## 1. What is where

| Folder | Contents |
|---|---|
| `pass_to_Kiro/` | Original v4 notebook (Baltimore, Richmond) with the new Section 5 "Kiro Query", `IMPLEMENTATION.md`, `hvi_map.html`, `sample_outputs/`, `support_files/` |
| `europe_edition/` | Europe notebook `frankenstein_hvi_europe.ipynb` (Paris, Madrid, Athens), `hvi_map_europe.html`, `sample_outputs/` |
| `local_app/` | Local app with a Python backend and a **Send to Officials** button in the map |

Mock officials (addresses use the reserved `.example` domain, so nothing can reach a real mailbox):

| Key | Official | Email |
|---|---|---|
| `fire` | Chief Dana Whitaker, Fire & Emergency Management | `fire.chief@mock-city.example` |
| `water` | Marcus Delgado, Water & Public Works | `water.director@mock-city.example` |
| `medical` | Dr. Priya Raman, Health & Medical Services | `health.commissioner@mock-city.example` |

All sample data is **synthetic**. It has the production schema but is not real measurements.

---

## 2. Option A: local app (recommended)

### Requirements
- Python 3.10 or newer
- `pip install h3 reportlab`

### Steps
1. Open PowerShell and go to the app folder:
   ```
   cd c:\Users\varun\Downloads\kiro\app_submssion_gis\local_app
   ```
2. Start the app (add a port number to change it, for example `python app.py 8080`):
   ```
   python app.py
   ```
   The first start creates sample data in `data/sample/`. The console then prints the address.
3. Open http://127.0.0.1:8000 in a browser. The map needs internet access, because it loads MapLibre, deck.gl, jsPDF and the base map from CDNs.
4. Set the city (left panel, "dataset" list) and the three policy sliders: Climate Exposure, Social Vulnerability, Urban Morphology.
5. Click **✉ Send to Officials** in the top bar (next to "PDF Plan").
6. In the dialog, tick Fire, Water and/or Medical, set the number of top hexagons (1 to 25), and click **Send**.
7. The dialog lists each delivery with an "open PDF" link. To see all inboxes, open http://127.0.0.1:8000/mailbox.
8. Stop the app with `Ctrl+C` in the console.

### Where files go
- PDFs and delivered attachments: `local_app/outbox/mailboxes/<official address>/`
- Raw `.eml` copy of every message: `local_app/outbox/`
- Mailbox contents are held in memory. The inbox pages reset when the app restarts, but the files stay on disk.

### Check that it works
With the app running, open a second console in `local_app/` and run:
```
python test_app.py 8000
```
It sends a test request the way the button does, downloads the PDF, and checks that bad input is rejected.

---

### Option A2: LangGraph workflow engine
Same app, but the button runs a LangGraph workflow and the mail goes through the mock mail API (one endpoint group per department).

1. `pip install -r requirements.txt` in `local_app/` (adds `langgraph`).
2. In PowerShell: `$env:BRIEF_ENGINE = "workflow"` then `python app.py`.
3. The app starts the mail API on port 8025 (`MAIL_API_PORT` changes it) and prints "Brief engine: workflow".
4. Use the **Send to Officials** button as before. The dialog now shows each department's status with its message id, and any policy warning (for example the 15% Social Vulnerability floor). `/mailbox` reads the mail API.
5. Mail API on its own: `python mail_api/server.py`. Endpoints: `/api/mail/fire`, `/api/mail/water`, `/api/mail/medical` (each needs a Bearer token; tokens are written to `mail_api/data/tokens.json`).
6. LLM cover notes: Kiro is the default provider (`$env:HVI_LLM_PROVIDER = "kiro"`). Log in once with `kiro-cli login`, or set `$env:KIRO_API_KEY`. For Gemini: `$env:HVI_LLM_PROVIDER = "gemini"` and `$env:GEMINI_API_KEY`. For no LLM: `"none"`. Without a working provider the fixed template is used and delivery still works. Check with `python -m workflow.test_llm live`.
7. EU SOP playbook (RAG): for Paris, Madrid and Athens, the playbook in each brief and in the map inspector (click a hexagon) comes from EU / WHO Europe heat-health guidance, with source ids such as `[ERC-2021-FA]`. Check it with `python rag/check_live.py 8000` while the app runs. Details: `local_app/rag/README.md`.
8. To review before sending, tick "Let me review the PDFs and approve before sending" in the dialog, open the PDFs, then click **Approve and send** or **Reject**.
8. Tests (from `local_app/`): `python mail_api/test_mail_api.py` (9), `python -m unittest workflow.test_workflow` (16), `python -m unittest workflow.test_llm` (12), `python test_notebook_section6.py`.

From Python, with an approval pause before sending:
```python
from workflow import Workflow
wf = Workflow(approval=True)
out = wf.run({"text": "heatwave brief for Paris res 8, top 10, to fire and medical"}, thread_id="demo")
print(out["status"], out["approval_request"])   # waiting_for_approval, with the PDF paths
print(wf.resume("demo", True)["summary"])       # or False to reject
```

---

### Option A3: hosted demo on Vercel

The `vercel/` folder is a self-contained Vercel project built from `local_app/` by `local_app/build_vercel.py`: the map as a static page plus Python functions (`/api/playbook`, `/api/send-brief`, `/mailbox`).

1. Rebuild after any change: `cd local_app; python build_vercel.py`. Check it locally: `python test_vercel_build.py` (emulates Vercel routing).
2. Deploy, either:
   - **From GitHub:** in Vercel, *Add New Project*, import the repo, set **Root Directory** to `vercel`, framework preset **Other**, then Deploy. Or
   - **From this machine:** `npm i -g vercel`, then `cd vercel`, `vercel login`, `vercel --prod`.
3. Optional: in the Vercel project settings, add `HVI_LLM_PROVIDER=gemini` and `GEMINI_API_KEY` for LLM cover notes. Kiro CLI is not available on Vercel, so without this the fixed template is used.

Differences from the local app: no review-before-sending step; PDFs open from the dialog (returned inline); mailboxes and briefs live in the function's `/tmp` and reset when Vercel recycles the instance, so `/mailbox` may show only recent sends.

---

## 3. Option B: Google Colab notebook

### Original notebook (Baltimore, Richmond)
File: `pass_to_Kiro/frankenstein_hvi_colab_direct_3d-v4.ipynb`

### Europe notebook (Paris, Madrid, Athens)
File: `europe_edition/frankenstein_hvi_europe.ipynb`

### Steps (both notebooks)
1. Upload the notebook to Colab (File, Upload notebook).
2. Run the cells **in order, top to bottom**:
   - Install cell (`h3`, `pandas`)
   - Section 2: data setup. It writes the sample data to `/content/data/sample/`. Section 5 needs this.
   - Section 3: scoring tables (optional for Section 5)
   - Section 4: the interactive 3D map. Use it to choose your slider values.
   - Section 5: Kiro Query. It installs `reportlab` if needed, starts the mock mail server, and runs one example query.
3. Send your own briefs by calling `kiro_query` with your slider values:
   ```python
   kiro_query("Send heatwave brief for Paris res 8, top 10, to fire, water and medical")
   kiro_query("Notify medical about exposure 20 sensitivity 70 adaptive 10 in Athens, top 5")
   kiro_query("Brief all officials, balanced, top 15")
   ```
4. Open the inboxes with `show_mailboxes()`. PDFs are in `/content/kiro_outbox/mailboxes/<address>/`. Download them from the Colab file browser (folder icon on the left).

The Colab map has no email button. Python in a cell cannot read the browser sliders, so copy the slider values into the query text.

### Section 6: LangGraph workflow in Colab
1. Optional: add Colab Secrets (key icon) `KIRO_API_KEY` and/or `GEMINI_API_KEY`, and allow notebook access.
2. In the Section 6 cell, set `LLM_PROVIDER` to `"kiro"` (default), `"gemini"` or `"none"`, and `REQUIRE_APPROVAL` to `True` or `False`.
3. Run Section 2, then Section 6. It installs `langgraph` if needed, starts the mail API, and sends one example.
4. Then use `wf_send("...")` (same syntax as `kiro_query`), `wf_mailboxes()`, and with approval on `wf_resume(thread_id, approve=True)`.

Kiro CLI is not preinstalled in Colab. Without it, `"kiro"` falls back to the template. Gemini works with only the secret.

### Query syntax

| Part | Examples | Default |
|---|---|---|
| City | `baltimore`, `richmond` / `paris`, `madrid`, `athens` | first city |
| Resolution | `res 8`, `r9` (only if the city has it) | first available |
| Weights | `balanced` (34/33/33), `heatwave` (80/10/10), `equity` or `svi` (10/80/10), `exposure 60 sensitivity 30 adaptive 10`, `60/30/10` | `balanced` |
| Top N | `top 15` (1 to 25) | 10 |
| Recipients | `fire`, `water` (or `public works`), `medical` (or `health`), `all` | every department that leads a top hexagon |

---

## 4. Delivery modes

Set `DELIVERY_MODE` near the top of the Section 5 cell (notebook) or in `local_app/generated/kiro_core.py` (app):

| Mode | Behavior |
|---|---|
| `"mock_api"` (default) | Delivers to the built-in mock mail server. Accepts only the three mock addresses. |
| `"dry_run"` | Saves the PDF and `.eml` only. |
| `"smtp"` | Sends real email. Needs the environment variables `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, real addresses in `OFFICIALS`, and a `SENDER` your server allows. |

In Colab, load the SMTP values from Secrets:
```python
import os
from google.colab import userdata
for k in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASS"):
    os.environ[k] = userdata.get(k)
```
Test with your own address first. Never write passwords into the notebook or the code.

---

## 5. Using real data

Put your own files in the data folder (`local_app/data/sample/` or `/content/data/sample/` in Colab):
- `<city>-r<resolution>.json.gz`, for example `paris-r8.json.gz`
- `index.json` listing the cities (label, bbox, timezone, resolutions)

Each file holds `cells`, and each cell has `h3`, `scores` (`exposure`, `sensitivity`, `adaptive_deficit`, each 0 to 1) and `metrics` (`summer_max_c`, `tropical_nights`, `svi_percentile`, `tree_canopy_pct`, `impervious_pct`). Delete the generated sample files first, because the generator only creates files that are missing.

---

## 6. Troubleshooting

| Problem | Fix |
|---|---|
| `pip install` fails with `CERTIFICATE_VERIFY_FAILED` | A proxy or antivirus is re-signing HTTPS traffic. Install into your normal Python, or point pip at your organization's certificate with `pip install --cert <file> ...`. |
| `ModuleNotFoundError: h3` or `reportlab` | `pip install h3 reportlab` with the same Python you use to run `app.py`. |
| Port already in use | Start with another port: `python app.py 8080`. |
| Map is blank or has no base map | Check the internet connection. The page loads libraries and map tiles from CDNs. |
| Send button reports "Failed" | Read the console where `app.py` runs. Invalid sliders (all zero) or an unknown city return a clear message. |
| Section 5 cell fails with "No such file ... index.json" in Colab | Run the Section 2 data cell first. |
| No inbox messages after restart | Inboxes are in memory. The PDFs are still in `outbox/mailboxes/`. |

---

## 7. Policy rules to follow when choosing weights

From `supplementary/hvi_weighting_policy_directive_markdown.md`:
1. In emergency heatwave runs, keep Social Vulnerability at 15% or more.
2. Check the rank change against the 34/33/33 baseline before finalizing a list. Every PDF includes this column.
3. Do not use an emergency weight set to allocate multi-year capital funds. Run a separate canopy or equity plan.
4. Every exported brief must show the normalized weights, the H3 resolution and a timestamp.

Status in the code:
- **Workflow engine** (`BRIEF_ENGINE=workflow`): rule 1 is flagged with a warning in the PDF, the email and the dialog (the run still goes ahead). Rule 4 is met: PDFs show the normalized weights, the resolution and a timestamp.
- **Legacy engine and the notebook:** no warning, and the PDF prints the raw weights.
- Rule 3 is not checked anywhere. The `heatwave` preset (80/10/10) is below the 15% floor, so every heatwave-preset run triggers the warning.
