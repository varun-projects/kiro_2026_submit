# Frankenstein HVI: GUI walkthrough narration

A script for explaining the project while you drive the app on screen. Read the **Say** parts aloud. **Do** tells you what to click. **Note** is background for you and for questions.

The slide-by-slide talk is a separate file: `presentation/narrative.md`. This one follows the GUI.

About 10 minutes. A 3-minute cut for the demo video is at the end.

All numbers below come from the app's shipped sample data (Paris, H3 resolution 8). If you regenerate the data, they will change.

---

## 0. Before you start

```
cd local_app
pip install -r requirements.txt
$env:BRIEF_ENGINE = "workflow"     # LangGraph engine and mail API
python app.py
```

Wait for `Open http://127.0.0.1:8000` in the console. Keep the console visible on a second screen: it shows which LLM provider is active, and every request.

Open http://127.0.0.1:8000 in the browser, and http://127.0.0.1:8000/mailbox in a second tab. The map needs internet access for its libraries and the dark base map.

---

## 1. The problem (30 seconds, map on screen, nothing clicked)

**Say:**
Heat is among the deadliest weather hazards, and it is uneven. Two streets with the same temperature can have very different outcomes, because of who lives there and how the street is built. A city needs to know where to act first, and which department should act. This app answers both questions, and then sends each department its own brief.

---

## 2. The data (1.5 minutes)

**Do:** point at the dropdown under **1. Study Area & H3 Grid**. Open it.

**Say:**
The city is cut into hexagons using H3, an open hexagon grid. At resolution 8 each hexagon is about three quarters of a square kilometre, roughly a neighbourhood. There are four datasets here: Paris at resolution 8 and 9, Madrid and Athens. Paris at resolution 8 has 127 hexagons; at resolution 9 it has 271 smaller ones.

Each hexagon carries three scores from zero to one, one per pillar, and five local numbers.

| Pillar | Meant to come from | Local numbers shown in the app |
|---|---|---|
| Climate Exposure | ECMWF ERA5-Land climate reanalysis | peak summer temperature (°C), tropical nights per year |
| Social Vulnerability | census deprivation data: CDC/ATSDR SVI in the US, a Eurostat EU-SILC based proxy in Europe | SVI percentile |
| Urban Morphology (adaptive deficit) | OpenStreetMap buildings, trees and surfaces | tree canopy %, impervious surface % |

**Say (be clear about this):**
The data in this demo is **synthetic**. It has exactly the structure the real pipeline produces, so every part of the app runs end to end, but the numbers are generated, not measured. Madrid and Athens are generated two and a half and three degrees hotter than Paris, so the cities differ the way you would expect. Peak temperatures run from about 34.5 to 37 °C in Paris, 37 to 39.5 °C in Madrid, and 37.5 to 40 °C in Athens. Real extracts with the same structure can replace these files without code changes.

**Note:**
- Files: `local_app/data/sample/<city>-r<res>.json.gz` and `index.json`. The app creates them on first start (`local_app/generated/data_gen.py`).
- Each file records its provenance: `"mode": "colab-synthetic-sample"` and the intended sources.
- How the synthetic numbers are made: the three scores come from distance to the city centre, smooth waves and a fixed pseudo-random term. The local numbers are derived from the scores: peak temperature = 31.2 °C + city offset + 6.4 × exposure; tropical nights = 8 + 28 × exposure; SVI percentile = 100 × sensitivity; canopy = 48 % × (1 − adaptive deficit); impervious = 24 % + 66 % × adaptive deficit.
- No third-party data is shipped in the repo.

---

## 3. Reading the map (1 minute)

**Do:** select **Paris, FR (Res 8)**. Rotate the map a little (drag with the right mouse button, or Ctrl and drag).

**Say:**
Height and colour show the heat vulnerability index. Tall and red means more vulnerable. The legend at the bottom shows the current range; here it is about 0.39 to 0.83.
The small badges on the tallest hexagons are department icons: a flame for Fire & Emergency, a cross for Health & Medical, a tree for Water & Public Works. More on those in a moment.

**Do:** hover over a hexagon.

**Say:**
Hovering shows the hexagon's rank, how far it moved from the baseline, its H3 id, its score and its lead department. The local numbers are in the panel you get when you click (section 7).

**Note:** the top bar has **3D: ON** (flat or extruded), **Dept Icons: ON**, **Delta Mode**, **Top 15%**, **CSV**, **📄 PDF Plan**, and, in the local app, **✉ Send to Officials**. The number next to the logo is how long the last re-scoring took, in milliseconds. All scoring runs in the browser.

---

## 4. The index and the sliders (1.5 minutes)

**Do:** point at **2. Policy Weight Sliders**: 🔥 Climate Exposure, 🏥 Social Vulnerability (SVI), 🌳 Urban Morphology. They start at 34 / 33 / 33.

**Say:**
The index is a weighted sum of the three pillars. The weights are these three sliders. They are always rescaled to add up to 100 %, so only their proportions matter.
The important point is that the weights are not a technical setting. They are a policy decision: what matters most this week. So they sit in plain sight, and the project comes with a written policy for how to set them.

**Do:** drag **Social Vulnerability** up slowly. Watch the map and the list on the left.

**Say:**
Nothing about the data changes. What changes is who comes first. Watch the list under **4. Top Hotspots** reorder.

**Note:** the policy document is `supplementary/hvi_weighting_policy_directive_markdown.md`. Its four guardrails: Social Vulnerability at least 15 % in emergency runs; compare every list with the 34/33/33 baseline; do not use emergency weights for multi-year capital money; every export shows the weights, resolution and time.

---

## 5. Presets and departments (1.5 minutes)

**Do:** click the presets under **3. Policy Mode Presets** one by one.

| Click | Weights | What happens in Paris |
|---|---|---|
| ⚖️ **Balanced** | 34/33/33 | Top 10: 7 led by Health & Medical, 3 by Fire. #1 is hexagon `881fb46759fffff` |
| 🚨 **Heatwave** | 80/10/10 | All 10 led by Fire & Emergency. #1 is `881fb46753fffff`, 37.0 °C, 33 tropical nights |
| 🏥 **Equity Plan** | 10/80/10 | All 10 led by Health & Medical. #1 has SVI 89.6 % |
| 🌳 **Canopy Fix** | 10/10/80 | All 10 led by Water & Public Works. #1 has 3.4 % tree canopy and 85.3 % impervious cover |

**Say:**
Each hexagon is handed to the department that owns its biggest problem: the pillar with the largest share of its score. Heat goes to Fire and Emergency, people at risk go to Health, and the built environment goes to Water and Public Works. Change the policy and you change who is in charge. Under the heatwave preset, every single hexagon in Paris leads to Fire.

**Note:** the heatwave preset (80/10/10) puts Social Vulnerability at 10 %, below the policy's 15 % floor. The workflow engine flags this in the PDF, the email and the send dialog. Say so if asked: it is a known gap in the preset, kept visible on purpose.

---

## 6. Delta mode: auditing the shift (45 seconds)

**Do:** click **🏥 Equity Plan**, then **Delta Mode: OFF** so it turns on.

**Say:**
Delta mode colours each hexagon by how far it moved compared with the balanced baseline: red moved up, blue moved down. The badges in the list say the same thing. Under the equity plan, one hexagon jumps 25 places to rank 8. Those are the neighbourhoods a temperature map would underrate.
The policy requires this check before a list is final, and every brief prints this rank change.

**Do:** turn Delta mode off. Try **Top 15%** once: everything outside the top 15 % fades.

---

## 7. A neighbourhood: the inspector (1.5 minutes)

**Do:** click **⚖️ Balanced**, then click the first entry in **4. Top Hotspots**. The map flies there and the panel on the right opens: **Neighborhood Action Playbook**.

**Say, walking down the panel:**
- At the top: the hexagon id, its rank (#1) and its rank change.
- The lead department banner. Here it is Health & Social Services, because vulnerability is the biggest share.
- The bar shows the three shares of the score: about 32 % heat, 34 % vulnerability, 34 % built environment.
- The local numbers: **36.3 °C peak, 30 tropical nights, SVI 85.5 %, 7.2 % tree canopy, 80.1 % impervious cover.**
- A rough budget: emergency operations for year one, and capital works over five years.

**Do:** scroll to the playbook. Click the tabs **📋 Full Playbook**, **🚨 Emergency**, **🏗️ Long-Term**.

**Say:**
The playbook has three parts: what officials do now, what residents should do now, and what to build over the next five years.
For European cities, these actions come from European heat-health guidance: WHO Europe advice, WHO heat-health action plans, and the European Resuscitation Council first-aid guidelines. Each action carries the source it came from, in square brackets.
Look at the residents part. It starts with heatstroke first aid: call 112, cool the person at once, do not give paracetamol or aspirin. That line is always there. And because this neighbourhood peaks at 36.3 °C, it warns that a fan alone may not prevent heat illness. WHO Europe gives that warning above 35 °C.

**Note:**
- The playbook is chosen by retrieval: the app ranks 23 short paraphrased guidance passages against the hexagon's profile, keeps the ones whose conditions apply, and fills in the hexagon's numbers. No language model writes it. If asked "is this RAG?", the honest answer is that it is the retrieval half; the generation step is only used for the email cover note (section 9).
- In the local app, the inspector asks the server for this playbook (`POST /api/playbook`). In the standalone HTML file or in Colab it shows the built-in text, which uses US terms.
- The passages were checked against the source PDFs for the key medical and threshold facts, but have not been reviewed by a clinician.

---

## 8. Exports from the map (30 seconds, optional)

**Do:** click **📄 PDF Plan**.

**Say:** the map can also export a two-page plan on its own, in the browser, with the current weights, the department budget split, the top ten hexagons and the playbook. **CSV** exports the ranking as a table.

---

## 9. Send to Officials (2 minutes)

**Do:** click **✉ Send to Officials**. In the dialog, tick all three officials, keep **Top hexagons per brief** at 10, and tick **Let me review the PDFs and approve before sending**. Click **Send**.

**Say:**
This is the step most dashboards miss. A map is not an action. The fire chief does not need all 127 hexagons; they need theirs.
The app takes the current settings (city, resolution, the three weights) and builds one PDF per department, with only the hexagons that department leads. Because I asked to review first, nothing has been sent yet.

**Do:** open one of the PDF links in the dialog.

**Say, pointing at the PDF:**
Who it is for, the area, and the weights, normalized to 100 %. If the weights break the policy, there is a red warning here. Then the headline numbers, the priority hexagons with their rank change, and the playbook in three parts, each action with its source. The sources are listed at the end, with a note that the actions are paraphrased and the originals should be checked.

**Do:** back in the dialog, click **Approve and send**.

**Say:**
Now each brief goes to that department's own mailbox. Each line shows a message id and where the cover note came from.

**Note:**
- Behind the button is a LangGraph workflow: it prepares all departments in parallel, pauses for approval, delivers in parallel, retries if the mail service has a server error, and reads each PDF back to confirm it arrived intact.
- The cover note at the top of each email is written by Kiro CLI when it is logged in (`note: llm:kiro`), or Gemini if configured. Otherwise the fixed template is used (`note: template`). Any note with a number that is not in the facts is rejected. Check the console line `LLM cover notes: ...` before the demo so you know which one you will get.
- **Reject** instead of approve: nothing is sent.

---

## 10. The mailboxes (45 seconds)

**Do:** switch to the http://127.0.0.1:8000/mailbox tab and refresh.

**Say:**
There is one mailbox per department: fire, water, medical. Each has its own address on a reserved example domain, so nothing can leave this computer. Each mailbox is a separate endpoint of a small mail service, and each department has its own key: the fire chief cannot read the water director's mail. The PDF in each mailbox is the one we just reviewed.

**Note:** endpoints are `/api/mail/fire`, `/api/mail/water`, `/api/mail/medical` on port 8025. `python mail_api/check_live.py` (from `local_app/`) shows the counts and proves the cross-department block (HTTP 403).

---

## 11. Close (30 seconds)

**Say:**
So: three kinds of data on one hexagon grid, a policy dial that decides who comes first and who is in charge, and a brief on each department's desk with actions taken from European guidance. Map, then responsibility, then action.
It was built with Kiro: a spec for the workflow, steering rules for the policy and security, hooks that review every save, and Kiro CLI writing the cover notes at run time.

---

## 3-minute cut for the demo video

| Time | Show | Say (short) |
|---|---|---|
| 0:00 | map, Paris | "Heat harms unevenly. This shows where to act first, and who should act." |
| 0:15 | dataset dropdown | "H3 hexagons. Heat, vulnerability and built environment per hexagon. Demo data is synthetic, real structure." |
| 0:35 | drag SVI slider | "The weights are a policy choice. Same data, different priorities." |
| 0:55 | Heatwave, Equity, Canopy presets | "Each hexagon goes to the department that owns its biggest problem. Change the policy, change who is in charge." |
| 1:20 | Delta mode on Equity | "Red moved up. These are the places a temperature map underrates." |
| 1:35 | click #1 hotspot | "36.3 °C, 30 hot nights, SVI 85.5 %, 7 % canopy. Actions from European guidance, each with its source. Heatstroke first aid is always there." |
| 2:05 | Send to Officials, review, open PDF | "One brief per department, only its own neighbourhoods, with a policy warning when the weights break the rules." |
| 2:35 | Approve, mailbox tab | "Delivered to each department's own mailbox. Nothing leaves the machine." |
| 2:50 | map | "Map, responsibility, action. Built with Kiro." |

---

## Questions you may get

**Is the data real?** No. It is synthetic, generated with the production structure so the whole pipeline runs. Real ERA5-Land, OpenStreetMap and vulnerability extracts in the same format drop into `local_app/data/sample/`.

**Why hexagons?** Equal-sized cells with equal neighbours on every side, unlike census areas that vary hugely in size. H3 also nests, so the same code runs at resolution 8 or 9.

**Why a weighted sum and not machine learning?** People must defend the ranking in public. A weighted sum splits every score exactly into three shares, and the weights are a visible policy choice.

**Where do the actions come from?** Paraphrased passages from WHO Europe (2008, 2011, 2021), WHO (2026) and European Resuscitation Council (2021) guidance, chosen per hexagon and cited by id. Key facts were checked against the source PDFs. They have not had clinical review.

**Does an AI write the brief?** No. Numbers, tables and the playbook come from code and the guidance passages. An LLM only writes the short email cover note, and it is rejected if it invents a number.

**Why do US cities show different actions?** The European guidance uses 112 and EU programmes, so it is only applied to European cities. The US notebook keeps its original playbook.

**Is anything sent for real?** No. All addresses are on `mock-city.example`, the mail service only listens on this computer, and it refuses any other address.
