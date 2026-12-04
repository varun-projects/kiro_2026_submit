# Frankenstein HVI: narration

A spoken script for `slides.tex`, one section per slide, plus the background you need to answer questions. Read the **Say** parts aloud; the **Background** parts are for you.

Total talk: about 14 minutes, plus a 3 minute live demo (section "Live demo") if you have time.

| Part | Slides | Time |
|---|---|---|
| The problem and the idea | 1–4 | 3 min |
| The index and the policy | 5–10 | 4 min |
| The map and the cities | 11–12 | 1.5 min |
| From map to action: briefs, workflow, mail, LLM | 13–19 | 4.5 min |
| How it was built and how well it works | 20–22 | 2 min |

---

## Slide 1. Title

**Say:**
This is Frankenstein HVI. It starts as a heat-vulnerability map of a city, and it ends with a short PDF brief on the desk of the fire chief, the health commissioner and the head of public works. Each brief covers only the neighbourhoods that department is responsible for. The three maps on this slide are the same city, scored three ways. By the end you will see why they differ and why that matters.

---

## Slide 2. Why heat?

**Say:**
Heat is among the deadliest weather hazards, and it kills quietly. There is no wreckage, so it gets less attention than floods or storms. In the European summer of 2003, about seventy thousand more people died than in a normal summer. In 2022, researchers estimated about sixty-one thousand seven hundred heat-related deaths in Europe.
The harm is not spread evenly. Picture two streets in the same heatwave. One has trees, air conditioning and young residents. The other is asphalt, has no air conditioning, and its residents are older and poorer. The thermometer reads the same on both. The risk does not.

**Background:**
- 2003: Robine et al., *Comptes Rendus Biologies* 331 (2008), estimated more than 70,000 excess deaths across 16 countries.
- 2022: Ballester et al., *Nature Medicine* 29 (2023), estimated 61,672 heat-related deaths in 35 European countries between 30 May and 4 September 2022.
- The night matters: when nights stay above about 20 °C ("tropical nights"), bodies do not recover. That is why the data has a `tropical_nights` metric.
- Keep the numbers rounded when you speak. They are estimates with ranges.

---

## Slide 3. The idea: a Heat Vulnerability Index

**Say:**
So we need a score that captures more than temperature. A heat vulnerability index combines three things.
Exposure: how hot it gets and how many hot nights there are.
Sensitivity: who lives there. Age, income, disability, no car, no air conditioning.
Adaptive deficit: how badly the place itself cools down. Little tree canopy, lots of asphalt and concrete.
Each hexagon of the city gets a score from zero to one on each pillar. The index is a weighted sum. The weights come from three sliders, and they are always normalized so they add up to one.

**Background:**
- The exposure / sensitivity / adaptive-capacity triad comes from the climate-vulnerability literature (the IPCC framing used in AR4 and later work). Many city heat indices, for example ones built by US cities and public-health agencies, use the same idea.
- In the code the pillars are `exposure`, `sensitivity`, `adaptive_deficit`. Formula: `HVI = wE*E + wS*S + wM*M` after the raw slider values are divided by their sum (`score_dataset` in `local_app/generated/kiro_core.py`, and the same formula in the map's JavaScript).
- The additive model is deliberately simple: every point of the score can be explained by its three shares. That makes the "pillar attribution" possible (slide 9).

---

## Slide 4. Why "Frankenstein"

**Say:**
The project is in the Frankenstein category because it stitches together three data sources that were never designed to meet.
Climate comes from ECMWF ERA5-Land, a global weather reanalysis. People come from the census: the CDC/ATSDR Social Vulnerability Index in the US, and a Eurostat-based proxy in Europe. The built environment comes from OpenStreetMap.
They have different resolutions, formats and boundaries. The trick is to put all three onto one grid of hexagons, using H3. At resolution 8, a hexagon is about three quarters of a square kilometre, roughly a neighbourhood.

**Background:**
- ERA5-Land: hourly land reanalysis at about 9 km, from the Copernicus Climate Change Service.
- CDC/ATSDR SVI: US census-tract index built from 16 census variables, given as a percentile.
- OpenStreetMap: buildings, land use and trees; canopy and impervious share are derived from it.
- H3: Uber's open-source hierarchical hexagonal index. Hexagons have equal neighbours in all directions, which suits spatial smoothing and ranking. Resolution 8 ≈ 0.74 km², resolution 9 ≈ 0.105 km² (used in the budget model).
- Be clear if asked: **the data shipped in this project is synthetic**, generated with the production schema so the code is exercised end to end. Real extracts drop into `data/sample/` with the same format.

---

## Slide 5. Three layers of one city

**Say:**
Here is Paris, on the three pillars. On the left, heat. In the middle, social vulnerability. On the right, the built environment.
Look at how differently they light up. The hottest cells are not the most vulnerable cells, and neither is where the canopy is worst. If you only look at a temperature map, you miss two thirds of the story.

**Background:**
- Each panel has its own colour scale (shown under it), so compare patterns, not exact shades across panels.
- The figure is produced by `presentation/make_figures.py` from `local_app/data/sample/paris-r8.json.gz`.

---

## Slide 6. Weights are a policy decision

**Say:**
Now the same data, three settings of the sliders. Balanced, thirty-four, thirty-three, thirty-three. Heatwave, eighty percent heat. Equity, eighty percent social vulnerability.
The thick outlines are the top ten priority hexagons. They move. Under the equity setting, the priority list moves to the east and west edges, where vulnerability is high.
Nothing about the data changed. What changed is a choice about what matters most this week. That choice should not be hidden inside a model. It should be a visible slider, with rules.

---

## Slide 7. The weighting policy

**Say:**
So the project comes with a policy, written as a municipal directive. It defines four regimes. A balanced baseline. An acute heatwave mode for the next seventy-two hours. An equity planning mode for budgets and aid. And a capital mode for trees and cool roofs over one to five years.
And it sets four guardrails. During an emergency, social vulnerability must stay at fifteen percent or more, so vulnerable people are not dropped just because their street is a degree cooler. Every list must be compared to the baseline. Emergency weights must not be used to hand out five-year capital money. And every exported brief must show the exact weights, resolution and time.

**Background:**
- Source: `supplementary/hvi_weighting_policy_directive_markdown.md` (policy HVI-POL-2026-01), summarized in `.kiro/steering/hvi-policy.md`.
- What the code enforces today: guardrail 2 (rank-change column in every brief), guardrail 4 (normalized weights, resolution and UTC time in workflow briefs), guardrail 1 as a **warning** in the workflow engine (PDF, email and dialog). Guardrail 3 is not enforced yet. Say so if asked.
- Known gap you can mention yourself: the built-in `heatwave` preset is 80/10/10, which is below the 15 % floor, so it always triggers the warning.

---

## Slide 8. Auditing a policy shift

**Say:**
This is what guardrail two looks like. For the equity run, each bar shows how far a hexagon moved compared with the balanced baseline. Rank eight jumped twenty-five places. Rank twelve jumped twenty-three.
Those are exactly the neighbourhoods a temperature map would underrate. A planner can now say: these places moved up because we chose equity, and here is by how much. That rank-change column is printed in every brief.

---

## Slide 9. From score to responsibility

**Say:**
A score alone does not tell anyone what to do. So for each hexagon we look at which pillar contributes the largest share of its score, and we give it to the department that owns that lever.
Heat-driven cells go to Fire and Emergency Management: cooling buses, ambulances on standby, longer cooling-centre hours.
Vulnerability-driven cells go to Health and Medical: door-to-door wellness checks, help with electricity bills so the air conditioning stays on.
Cells driven by the built environment go to Water and Public Works: shade, drinking water points, trees and cool surfaces.
On this balanced map of Paris, sixty-five cells lead to fire, thirty-six to health, twenty-six to public works.

**Background:**
- Rule: `getLeadDept` in the map JavaScript and `lead_dept` in Python. Ties go to exposure, then sensitivity.
- Department names in the code: `climate`, `svi`, `morph`. Official keys: `fire`, `medical`, `water`.

---

## Slide 10. The policy changes who is in charge

**Say:**
And because the weights change the shares, they change who is in charge. Under balanced weights, the top ten in Paris split between fire and health. Under heatwave weights, all ten go to fire. Under equity, all ten to health. Under a canopy plan, all ten to public works.
That is the point of the whole design: one dial, set by policy, decides which department picks up the phone.

**Background:**
- "Canopy 15/20/65" and "Policy example 62/33/5" are illustrative settings used for this chart. 62/33/5 is the worked example in the policy directive. The map's own **🌳 Canopy Fix** preset is 10/10/80; the plain-English query parser (`kiro_query`) has no canopy keyword.

---

## Slide 11. The 3D map

**Say:**
The map is a single HTML page. It needs no server and no build step. All the data is embedded and all the scoring runs in the browser, so moving a slider re-ranks the city instantly.
Height and colour show the score. Department icons sit on the hottest cells. Delta mode colours each hexagon by how far it moved from the baseline. Click a hexagon and you get its pillar shares, its local numbers, a rough budget and a two-part playbook: what to do this week, and what to build over five years.
It runs inside Google Colab, as a file you double-click, or from the local app.

**Background:**
- Libraries from CDNs: MapLibre GL 4.7.1, deck.gl 9.0.16, jsPDF 2.5.1. The page needs internet access for these and for the base map tiles.
- The schematic on the slide is not a screenshot. For a real one, open `europe_edition/hvi_map_europe.html` and capture it, then replace the TikZ drawing with `\includegraphics`.

---

## Slide 12. Three cities, one schema

**Say:**
Because everything sits on the same hexagon schema, adding a city is adding a data file. The Europe edition runs Paris, Madrid and Athens. The original runs Baltimore and Richmond. Here all three European cities share one colour scale, and you can see Athens and Madrid running two to three degrees hotter than Paris.

**Background:**
- The Europe notebook is generated from the original by `europe_edition/build_europe_notebook.py`. It changes city centres, bounding boxes, time zones and a temperature offset (Madrid +2.5 °C, Athens +3.0 °C in the synthetic generator).
- The playbooks still use some US terms (dollars, LIHEAP). That is a known gap.

---

## Slide 13. The gap: a map is not an action

**Say:**
Here is where most dashboards stop. A planner sees the hotspots and then has to turn them into instructions for three different departments, by hand, during a heatwave.
The fire chief does not need all one hundred and twenty-seven hexagons. They need their twelve, with temperatures and nights. The health commissioner needs the vulnerability numbers and the wellness actions. Public works needs canopy gaps and costs.
So the new feature takes the current map settings and produces one brief per department, and delivers it to that department's mailbox.

---

## Slide 14. What a department receives

**Say:**
This is a real brief produced by the system. Fire and Emergency Management, Paris, heatwave settings.
At the top: who it is for, the area, and the normalized weights. Then a red policy warning, because these weights put social vulnerability at ten percent, below the fifteen percent floor. Then four headline numbers, a table of the priority hexagons with their rank change and local metrics, and the playbook for the top hexagon. The sources and the disclaimer are at the bottom.
Every number in this PDF comes from code, from the same functions that draw the map.

---

## Slide 15. Each department gets a different brief

**Say:**
Same run, three readers. The fire brief talks about cooling buses and ambulance standby. The medical brief talks about wellness checks and utility aid. The public works brief talks about shade, water points, trees and surface replacement, and it counts how many trees it would take to reach thirty percent canopy.

**Background:**
- When a department leads no top hexagon, its brief falls back to the three hexagons with the highest share of its pillar and says so in italics.
- Costs are planning estimates (`estimateHexBudget`): for example $650 per street tree towards a 30 % canopy target. They are for ranking, not procurement.

---

## Slide 16. Architecture

**Say:**
Under the hood it is deliberately plain. The browser map posts the current settings to a small Python server on the same machine. The server hands them to a LangGraph workflow. The workflow uses the same scoring and PDF code as the notebook, and it delivers through a mock mail API. A language model writes only the short cover note.
Everything uses the Python standard library for its servers, listens only on the local machine, and needs no framework or build tools.

**Background:**
- Files: `local_app/app.py` (server, map page, button), `local_app/workflow/` (graph), `local_app/mail_api/server.py` (mail API), `local_app/generated/kiro_core.py` (scoring, PDF with reportlab).
- Two engines: `BRIEF_ENGINE=legacy` (plain functions, in-process mailbox, default) and `BRIEF_ENGINE=workflow` (LangGraph + mail API).
- Colab: notebook Section 5 is the plain version; Section 6 runs the same LangGraph workflow and mail API inside Colab.

---

## Slide 17. The LangGraph workflow

**Say:**
The workflow is a graph. It parses the request, scores the city and decides which departments get a brief. Then it splits into parallel branches, one per department, that build the brief, render the PDF and write the email.
Then there is an optional gate. If you ask for review, the graph pauses here. The PDFs exist, nothing has been sent, and a person can open them and approve or reject.
Then it splits again and delivers each brief. If the mail service is down or returns a server error, it waits and retries, up to three times. If the service says the request itself is wrong, it does not retry. After delivery it reads the PDF back from the department's mailbox and checks it is byte-for-byte the one it sent.
If one department fails, the others still go through.

**Background:**
- LangGraph features used: `StateGraph`, `Send` for fan-out, reducers (`operator.add`) to merge parallel results, conditional edges, a compiled subgraph for the delivery loop, `interrupt` and `Command(resume=...)` for approval, `MemorySaver` checkpointing so a paused run resumes by its thread id.
- Why two phases: the approval pause has to sit between "PDFs built" and "anything sent".
- Back-off: 0.5 s, 1 s, 2 s.

---

## Slide 18. Mock mail API

**Say:**
Instead of real email, the departments have a mock mail service with one mailbox per department, each at its own address: fire, water, medical.
Sending needs a sender token. Reading needs that department's own token, so the fire chief cannot read the water director's mail. A message for the water director posted to the fire mailbox is refused. Only PDFs are accepted, with size limits. Messages are stored on disk.
All addresses are on a reserved example domain, so nothing can leave the machine.

**Background:**
- Endpoints: `POST /api/mail/<dept>`, `GET /api/mail/<dept>/messages`, `GET /api/mail/<dept>/messages/<id>`, `GET /api/mail/<dept>/messages/<id>/attachments/<name>`, plus `/api/mail/health` and `/api/mail/departments`.
- Status codes: 401 no token, 403 wrong token, 400 wrong address or invalid body, 404 unknown department, 413 too large, 415 not JSON.
- Tokens come from `MAIL_API_*` environment variables or are generated into the git-ignored `mail_api/data/tokens.json`.
- The client in `workflow/mail_client.py` refuses non-localhost URLs unless explicitly allowed.

---

## Slide 19. LLM cover notes

**Say:**
A language model writes the short note at the top of each email. Two or three sentences in plain language: which neighbourhoods, why, and any warning.
But a brief that an official might act on cannot contain made-up numbers. So the model gets only a small set of facts that the code computed. Its answer passes through a check: every number in the note must appear in those facts. If the model invents a number, or fails, or is not set up, we use a fixed template and still deliver.
The prompt is built with LangChain. The default provider is Kiro itself, through the Kiro command-line tool in headless mode. Gemini is the alternative. You choose with one setting.

**Background:**
- Code: `local_app/workflow/llm.py`. Chain: `ChatPromptTemplate | RunnableLambda(provider)`, then `check_grounded`.
- Kiro: `kiro-cli chat --v2 --no-interactive`, prompt on stdin, key only through `KIRO_API_KEY` in the environment (never in arguments), no `--trust-*` flags so it cannot use tools, run in an empty temporary folder. Before use it runs `kiro-cli whoami`; if not logged in, the template is used.
- Gemini: REST `generateContent`, key in the `x-goog-api-key` header, model `gemini-2.5-flash` by default (`GEMINI_MODEL`).
- After two provider failures the writer stops calling the provider for the rest of the run.
- Each result records `cover_note`: `llm:kiro`, `llm:gemini`, `template` or `template (llm failed)`.
- Be honest: a live note from a real provider has not been produced in this repo yet. The provider code is tested with fake subprocess and HTTP layers, and the real Kiro CLI was checked on its not-logged-in path.

---

## Slide 20. Built with Kiro

**Say:**
The project was built with Kiro's structured workflow. The workflow feature started as a spec: requirements written as "when this happens, the system shall", a design with the graph and the API, and a task list that is only ticked when something is built and tested.
Steering files hold the rules every change must follow: the product scope, the stack, the folder layout, the security rules and the weighting policy.
And three hooks run on every save: a security review, a code quality review, and a doc sync that updates the documentation when behaviour changes.
At run time, Kiro is also the language model for the cover notes.

**Background:**
- Spec: `.kiro/specs/langgraph-city-briefing/requirements.md`, `design.md`, `tasks.md`.
- Steering: `.kiro/steering/product.md`, `tech.md`, `structure.md`, `security.md`, `hvi-policy.md`.
- Hooks: `.kiro/hooks/security-review.json`, `code-quality-review.json`, `doc-sync-on-change.json` (trigger: file save on `.py`, `.ipynb`, `.html`).
- Do not claim the hooks caught specific issues unless you have seen them do so in your own session.

---

## Slide 21. Evidence

**Say:**
Thirty-seven automated tests pass: nine for the mail service, sixteen for the workflow, twelve for the language-model providers. On top of that, an end-to-end test of the app on both engines, the notebook section run for both notebooks, and nine PDFs read back across three cities.
The tests also found a real bug. Under parallel deliveries on Windows, three requests out of a hundred and twenty stalled until they timed out. The cause was the server sending the headers and the body as two separate network writes. Sending them in one write fixed it: zero failures in six hundred requests, and about twice as fast.

**Background:**
- Commands (from `local_app/`): `python mail_api/test_mail_api.py`, `python -m unittest workflow.test_workflow`, `python -m unittest workflow.test_llm`, `python test_notebook_section6.py`, and `python test_app.py <port>` with the app running.
- The stress test ran 3 parallel clients × 40 round trips, five times after the fix.

---

## Slide 22. Honest limits and next steps

**Say:**
Some limits, plainly. The data in the repository is synthetic: it has the real structure, but it is not real measurements. The budgets are rough planning numbers in US terms. A cover note from a live model has not been produced yet. And one policy guardrail, keeping emergency weights away from capital money, is not enforced.
Next: load real ERA5, OpenStreetMap and vulnerability extracts, switch the costs and aid schemes to European terms, fix the heatwave preset so it meets the fifteen percent floor, and put a real mail service behind the same client.
The idea in one line: map, then responsibility, then action.

---

## Live demo (optional, about 3 minutes)

Prepare before the talk:

```
cd local_app
pip install -r requirements.txt
$env:BRIEF_ENGINE = "workflow"
# optional LLM: kiro-cli login   (or $env:KIRO_API_KEY)   or   $env:HVI_LLM_PROVIDER = "gemini"; $env:GEMINI_API_KEY = "..."
python app.py
```

1. Open http://127.0.0.1:8000. **Say:** "This is Paris. Height and colour are the index."
2. Click the **Heatwave** preset. **Say:** "Watch the priority list on the left reorder, and the red fire icons take over."
3. Turn on **Delta mode**. **Say:** "Colour now shows how far each neighbourhood moved from the baseline."
4. Click the top hexagon. **Say:** "Pillar shares, local numbers, rough budget, and the two-part playbook."
5. Click **Send to Officials**, tick all three, tick **review before sending**, click **Send**. **Say:** "The briefs are built. Nothing has been sent yet." Open one PDF and point at the red policy warning.
6. Click **Approve and send**. **Say:** "Delivered, each with a message id. The note column says whether the model or the template wrote the cover note."
7. Open http://127.0.0.1:8000/mailbox. **Say:** "Three mailboxes, each read through its own endpoint."

If the network is down, the map tiles and libraries will not load. Use the slides, and show the PDFs from `presentation/figures/`.

---

## Questions you may get

**Is the data real?**
No. The shipped sample is synthetic, generated to the production schema so every part of the pipeline runs. Real extracts with the same structure can replace it without code changes.

**Why an additive index and not a machine-learning model?**
Because people have to defend the ranking in public. With a weighted sum, every score splits exactly into three shares, and the weights are a visible policy choice. A learned model would hide the trade-off the policy is supposed to make explicit.

**Why hexagons?**
They tile the city with equal-sized cells that have equal neighbours on every side, unlike census tracts or postcodes that vary hugely in size. H3 also nests, so the same code runs at resolution 8 or 9.

**Can the language model change the numbers?**
No. It writes only the cover note, from facts the code computed. Any number in its text that is not in those facts gets the note rejected, and the template is used.

**What happens if the mail service is down?**
Each delivery is retried up to three times with back-off. If it still fails, that department is marked failed with the reason, and the other departments are not affected.

**Why not send real email?**
Safety. A demo must not be able to email anyone. Real SMTP delivery exists as an option (`DELIVERY_MODE = "smtp"`) and needs explicit setup, real addresses and credentials from the environment.

**Who decides the weights?**
The policy does. The directive fixes ranges per regime and guardrails, and every brief prints the weights it was produced with, so the decision can be audited.

---

## Sources

- Robine J.-M. et al. (2008). Death toll exceeded 70,000 in Europe during the summer of 2003. *Comptes Rendus Biologies* 331(2), 171–178.
- Ballester J. et al. (2023). Heat-related mortality in Europe during the summer of 2022. *Nature Medicine* 29, 1857–1866.
- Muñoz Sabater J. et al. (2021). ERA5-Land: a state-of-the-art global reanalysis dataset for land applications. *Earth System Science Data* 13, 4349–4383.
- CDC/ATSDR Social Vulnerability Index (published on atsdr.cdc.gov).
- H3 hexagonal hierarchical geospatial indexing system: https://h3geo.org
- OpenStreetMap: https://www.openstreetmap.org
- Project policy: `supplementary/hvi_weighting_policy_directive_markdown.md` (HVI-POL-2026-01).
