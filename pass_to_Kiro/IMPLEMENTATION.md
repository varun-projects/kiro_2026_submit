# Implementation: Kiro Query → Department PDF Briefs → City Officials

Target notebook: `frankenstein_hvi_colab_direct_3d-v4.ipynb`
Change: one markdown cell and one code cell appended after the last cell (Section 4, the 3D map).

## 1. What the notebook does today

| Cell | Purpose |
|---|---|
| 3 | Creates `/content/data/sample/` with `baltimore-r8/r9`, `richmond-r8` `.json.gz` files and `index.json`. |
| 5 | `score_cells_from_array()` computes HVI = weighted sum of `exposure`, `sensitivity`, `adaptive_deficit`, plus each pillar's share of the score. |
| 7 | Builds the Deck.gl 3D map. The browser runs the same scoring on the slider weights. It assigns each hexagon a lead department, estimates budgets (`estimateHexBudget`), builds playbooks (`buildPlaybooks`) and exports a client-side PDF with jsPDF. |

Lead department rule used by the GUI (`getLeadDept`): the pillar with the largest share of a hexagon's HVI decides the department.

| Largest pillar | GUI department | Official in this feature |
|---|---|---|
| Exposure (heat) | Fire & Emergency Mgmt | **Fire** |
| Sensitivity (SVI) | Health & Social Services | **Medical** |
| Adaptive deficit (canopy, impervious) | Public Works & Forestry | **Water** (Water & Public Works) |

## 2. Constraint that shapes the design

The map runs in the browser iframe (JavaScript). Python in the next cell cannot read the slider state or the browser's PDF. So the new cell does not scrape the GUI. It recomputes the same result in Python from the same data files, using the same formulas, and takes the GUI settings (city, resolution, weights, top N) as parameters. A user copies the slider values into the query. Results match the GUI for the same settings.

## 3. Feature

A function `kiro_query(text)` that accepts a plain-English request, for example:

```python
kiro_query("Send the heatwave brief for Baltimore res 8, top 10, to fire, water and medical")
kiro_query("Notify medical about exposure 20 sensitivity 70 adaptive 10 in Richmond")
kiro_query("Brief all officials, balanced, top 15")
```

Steps:

1. **Parse the query** (rule-based, no external LLM call, so it works offline in Colab):
   - City: slug or label match from `index.json` (default `baltimore`).
   - Resolution: `res 8` / `r9` (default first available).
   - Weights: presets `balanced` (34/33/33), `heatwave` (80/10/10), `equity` or `svi` (10/80/10), or explicit `exposure 60 sensitivity 30 adaptive 10`, or `60/30/10`.
   - Top N hexagons: `top 15` (default 10).
   - Recipients: `fire`, `water` / `public works`, `medical` / `health`, or `all`. If none is named, every department that leads at least one top hexagon is notified (auto-route).
2. **Score** every cell with the GUI formula and rank them. Also rank with balanced weights to get rank change vs baseline.
3. **Assign** each hexagon to a department with `getLeadDept`.
4. **Estimate budget** per hexagon with a Python port of `estimateHexBudget`.
5. **Build a department brief** for each recipient:
   - Hexagons from the top 30 whose lead department matches. If none match, the three hexagons with the highest share of that department's pillar are used and the brief says so.
   - Capped at top N rows.
6. **Render a PDF** with `reportlab` per official:
   - Header: city, resolution, weights, generation time (UTC), scenario name.
   - Recipient block: name, title, mock email.
   - KPI strip: hexagons assigned, department budget (Year 1 and capital), highest HVI.
   - Hotspot table: rank, rank change, H3 id, lat/lng, HVI, pillar shares, peak °C, tropical nights, SVI percentile, canopy %, impervious %, estimated cost.
   - Action playbook for the #1 assigned hexagon: emergency actions and long-term actions, tailored to the department.
   - Footer: data sources, budget assumptions, "planning-level estimate" disclaimer.
7. **Deliver** each PDF as an email, controlled by `DELIVERY_MODE`:
   - `"mock_api"` (default): the cell starts a small mail API server on localhost (stdlib `http.server`, background thread, free port). `POST /api/send` takes JSON with from, to, subject, body and a base64 PDF attachment. It accepts only the three mock official addresses and answers HTTP 400 for any other address. `GET /api/mailboxes` and `GET /api/mailbox/<address>` read the inboxes. Attachments are stored under `/content/kiro_outbox/mailboxes/<address>/`. `show_mailboxes()` prints every inbox.
   - `"dry_run"`: only the PDF and `.eml` files are saved.
   - `"smtp"`: real send with `smtplib`. Needs `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` as environment variables (in Colab, read them from Secrets). Credentials are never written in the notebook.
   - A raw `.eml` copy is saved in every mode.
8. **Return** a list of result dicts (`dept`, `to`, `pdf_path`, `status`) and print a summary table.

## 4. Mock officials

Addresses use the reserved `.example` domain, so they cannot reach a real mailbox.

| Key | Name | Title | Email |
|---|---|---|---|
| `fire` | Chief Dana Whitaker | Fire Chief, Fire & Emergency Management | `fire.chief@mock-city.example` |
| `water` | Marcus Delgado | Director, Water & Public Works | `water.director@mock-city.example` |
| `medical` | Dr. Priya Raman | Commissioner, Health & Medical Services | `health.commissioner@mock-city.example` |

## 5. Department content

| Dept | Budget line in PDF | Emergency actions | Long-term actions |
|---|---|---|---|
| Fire | `fireEms` (cooling buses, EMS standby, cooling center hours) | Pre-stage cooling buses and EMS heat-stroke units; extend cooling center hours when tropical nights are high | Permanent resilience hubs with backup power |
| Medical | `healthSocial` (LIHEAP, wellness checks, transit passes) | Door-to-door wellness checks; LIHEAP outreach when SVI is high | Equity grant priority (Justice40) for high-SVI hexagons |
| Water | `publicWorks` (trees to 30% canopy, cool roofs, permeable paving) and tree count | Hydration stations, misting zones, pop-up shade | Tree canopy target, cool surfaces, permeable paving and bioswales |

Thresholds match the GUI (for example temperature ≥ 35 °C, SVI ≥ 65, canopy < 22 %, impervious ≥ 55 %).

## 6. Cell layout added to the notebook

1. Markdown cell: "5. Kiro Query: Department PDF Briefs to City Officials" with usage notes.
2. Code cell, in this order: dependency check for `reportlab`, config (`DELIVERY_MODE`, paths, `OFFICIALS`), data loader, scoring and department logic, budget and playbook ports, PDF builder, email builder, mock mail API server, `kiro_query()`, `show_mailboxes()`, and one example call.

No existing cell is modified. The cell depends only on the data files that cell 3 writes, so it also runs without running cells 5 and 7 first (cell 3 must have run).

## 7. Verification

- Run the new cell against generated sample data. Check that three PDFs (or the auto-routed subset) are written, open without error, and show the expected recipient and weights.
- Check that scoring in Python matches `score_cells_from_array()` for the same weights (same top-5 H3 ids).
- Check `DELIVERY_MODE = "mock_api"` puts one message with the PDF in each official's mock mailbox, rejects an unknown address with HTTP 400, and sends nothing outside the notebook.

## 8. Out of scope

- Reading live slider state from the iframe. A later step could add a "Send to officials" button in the map that posts the settings to Python through `google.colab.output.register_callback`.
- A real LLM call for query parsing. The parser is rule-based so the feature works without credentials.
- Real recipient addresses and delivery tracking.
