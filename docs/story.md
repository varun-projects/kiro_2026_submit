# Frankenstein HVI

## Inspiration

Heat is among the deadliest weather hazards, and it kills quietly. In the European summer of 2022 an estimated 61,000 people died from heat (Ballester et al., *Nature Medicine*, 2023), with older people hit hardest. Warm nights make it worse, because the body cannot recover. The damage is uneven: two streets at the same temperature can have very different outcomes, because one has trees, air conditioning and young residents, and the other is asphalt, has no air conditioning, and its residents are older and poorer.

Cities have heat maps. What they lack is the step after the map. During a heatwave, a planner has to turn hotspots into instructions for three different departments: the fire chief, the health commissioner and public works. Each needs different neighbourhoods and different actions, quickly. We wanted a tool that goes from "where is it worst" to "who does what, here, now", and puts that on the right desk.

We also wanted the choice of priorities to be visible. Deciding whether this week is about raw heat or about vulnerable people is a policy decision, not a technical setting, so it belongs on a slider with written rules, not hidden inside a model.

## What it does

Frankenstein HVI scores every hexagon of a city on three pillars of heat vulnerability:

- **Climate Exposure:** peak summer temperature and tropical nights (ERA5-Land in production)
- **Social Vulnerability:** a deprivation percentile (CDC/ATSDR SVI in the US, a Eurostat-based proxy in Europe)
- **Urban Morphology:** tree canopy and impervious surface (OpenStreetMap)

The demo ships with synthetic data in exactly that structure, for Paris, Madrid and Athens (and Baltimore and Richmond in the US notebook).

Then it does four things:

1. **Shows the city in 3D.** Hexagon height and colour show the index. Three sliders set the weights, with presets for Balanced, Heatwave, Equity Plan and Canopy Fix. Delta mode shows how far each neighbourhood moved from the baseline, so a policy shift can be audited.
2. **Assigns responsibility.** The pillar with the largest share of a hexagon's score decides who acts: Fire & Emergency for heat, Health & Medical for vulnerable people, Water & Public Works for the built environment. Change the policy and you change who is in charge. Under the heatwave preset, every hexagon in Paris goes to Fire.
3. **Suggests actions from European guidance.** Click a neighbourhood and its playbook has three parts: what officials do now, what residents should do now, and what to build over five years. The actions are drawn from WHO Europe, WHO heat-health action plan and European Resuscitation Council guidance, filled with the neighbourhood's own numbers, and each one cites its source. Heatstroke first aid (call 112, cool the person at once, no paracetamol or aspirin) is always included. Above 35 °C it warns that a fan alone may not prevent heat illness.
4. **Delivers a brief to each department.** One click on **Send to Officials** builds one PDF per department with only its neighbourhoods: normalized weights, a red warning if the weights break the policy, the priority list with rank changes, costs and the cited playbook. The planner can review the PDFs and approve. Each brief is then delivered to that department's own mailbox on a mock mail service, and read back to confirm it arrived intact. A short cover note at the top of each email is written by Kiro CLI (or Gemini), and rejected if it contains any number the code did not compute.

It runs as a local app, in Google Colab notebooks, and as a hosted demo on Vercel.

## How we built it

We started from a Google Colab notebook that already had the 3D map, built with Deck.gl and MapLibre and scored in the browser. Everything after that was built with **Kiro**.

- **Plan first.** The first request was not code but an implementation document. Reviewing it before any code kept the first feature (a plain-English query that emails a PDF per department) small and right.
- **Spec-driven development for the core feature.** The LangGraph workflow and the mail service have a Kiro spec: requirements written as "WHEN ... THE system SHALL ...", a design with the graph, state and API, and a task list ticked only when code and tests existed. Writing the approval requirement down changed the design: the pause has to sit between "PDFs built" and "anything sent", so the graph became two parallel phases with an approval gate in the middle.
- **Steering docs** told Kiro what must never change and why: keep the map's JavaScript formulas and the Python briefs identical, never call synthetic data real, never apply European guidance (112) to US cities, bind every server to 127.0.0.1, keep secrets out of code and logs.
- **Hooks** ask Kiro to run a security review, a code-quality review and a doc sync on every save.
- **Kiro at run time.** Kiro CLI in headless mode writes the email cover notes, with no tools, in an empty folder, and its output is checked number by number.

The stack is deliberately plain:
- Python standard library servers.
- H3 for the hexagon grid.
- reportlab for the PDFs.
- LangGraph for orchestration: parallel `Send` fan-out, an `interrupt` for approval, checkpointing so a paused run can be resumed.
- A LangChain prompt template for the cover note.
- A BM25 retriever over 23 paraphrased guidance passages for the playbook.

The mock mail service gives each department its own endpoint and its own key, accepts only PDFs, and only listens on the local machine.

We tested by running things, not by reading them: 45 automated tests, a stress test of parallel deliveries, HTTP checks against the running server, notebook cells executed outside Colab, an emulation of Vercel's routing, and PDF pages rendered to images and inspected.

## Challenges we ran into

- **A map is not an action.** The hardest design question was not the scoring but the hand-off. A score alone does not tell anyone what to do. The answer was the lead-department rule (the largest share of the score decides who acts), which turned one index into three to-do lists.
- **Keeping two implementations identical.** The map scores in JavaScript in the browser; the briefs are built in Python. Any drift would mean a PDF that disagrees with the screen. We kept one Python core used by every Python path and tested its ranking against the notebook's original scoring.
- **Trusting an LLM with numbers an official might act on.** We decided the LLM writes words and the code owns the numbers. Every number in a cover note must appear in the facts the code computed, or the note is thrown away and a template is used. The playbook itself is retrieved, not generated.
- **Medical guidance has to be right.** The first playbook copied US programmes (LIHEAP, 211, Justice40) and recommended fans at 36 °C, which WHO Europe advises against above 35 °C. We rebuilt it from European sources, pinned the heatstroke first-aid passage so ranking can never drop it, and checked the key medical facts against the source PDFs. It still needs review by a clinician, and the briefs say so.
- **A bug that only appeared under load.** Parallel deliveries on Windows occasionally stalled until they timed out: 3 of 120 requests in a stress test. The cause was the server sending headers and body as two separate network writes. Sending them in one write fixed it: 0 failures in 600 requests, and about twice as fast. The same fix later cured connection resets in the app server.
- **Serverless versus a stateful app.** The local app keeps a paused approval run in memory and stores mailboxes on disk. Vercel functions are short-lived with only temporary storage. The hosted version runs the same workflow inside each function, returns the PDFs inline, and drops the review step, because a paused run cannot be resumed reliably by a request that may land on another instance.
- **Honest data.** Real ERA5-Land, census and OpenStreetMap extracts were out of scope for the time we had, so the demo uses synthetic data with the production structure. We say so on screen, in every PDF and in the docs, rather than let anyone mistake it for measurements.
