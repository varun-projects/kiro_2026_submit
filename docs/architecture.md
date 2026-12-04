# Architecture

How data moves through Frankenstein HVI, from the input data to a PDF brief in a department's mailbox. The diagrams are Mermaid flowcharts; GitHub and the Kiro IDE render them. Every arrow carries a short label saying what that step does.

Section 0 is the one-picture view. Sections 1 to 7 go deeper.

## 0. High-level view

```mermaid
flowchart LR
    IN[("INPUT DATA<br/>---<br/>Climate: ERA5-Land heat, tropical nights<br/>People: SVI deprivation percentile<br/>Built: OSM canopy, impervious surface<br/>Grid: H3 hexagons, res 8 / 9<br/>Guidance: WHO Europe, ERC, EU 112<br/>(demo data is synthetic)")]
    POL["POLICY<br/>---<br/>slider weights<br/>presets, guardrails"]
    SCORE["SCORE &amp; ROUTE<br/>---<br/>HVI per hexagon<br/>lead department"]
    MAP["3D MAP<br/>---<br/>explore, compare,<br/>inspect hexagon"]
    BRIEF["BRIEF BUILDER<br/>---<br/>LangGraph workflow<br/>PDF + SOP playbook"]
    NOTE["LLM NOTE<br/>---<br/>Kiro CLI / Gemini<br/>cover note only"]
    MAIL[("DEPARTMENT MAILBOXES<br/>---<br/>Fire / Water / Medical<br/>mock mail API")]

    IN -->|"load hexagons"| SCORE
    POL -->|"set priorities"| SCORE
    SCORE -->|"render, rank"| MAP
    MAP -->|"Send to Officials"| BRIEF
    IN -->|"cite guidance"| BRIEF
    BRIEF -->|"draft note"| NOTE
    NOTE -->|"checked text"| BRIEF
    BRIEF -->|"deliver PDF"| MAIL
```

| Block | What it does |
|---|---|
| Input data | Three pillars per hexagon plus local numbers, on an H3 grid; paraphrased EU heat-health guidance for the playbook |
| Policy | The planner's weights, governed by the written policy (presets and guardrails) |
| Score & route | Weighted index per hexagon; the largest pillar share picks the responsible department |
| 3D map | Browser view to explore, compare policies and inspect one neighbourhood |
| Brief builder | One PDF per department with only its hexagons and cited actions, built by the LangGraph workflow |
| LLM note | Optional short email cover note; rejected if it invents a number |
| Department mailboxes | One mailbox endpoint per department; nothing leaves the machine |

## 1. System overview

```mermaid
flowchart LR
    subgraph DATA["Input data"]
        SRC[("Data sources (production)<br/>ERA5-Land: peak C, tropical nights<br/>CDC SVI / Eurostat proxy: SVI %<br/>OpenStreetMap: canopy %, impervious %")]
        GEN["data_gen.py<br/>synthetic generator,<br/>same schema"]
        FILES[("data/sample/<br/>paris-r8, paris-r9,<br/>madrid-r8, athens-r8<br/>.json.gz + index.json")]
        CORPUS[("rag/corpus/<br/>23 SOP passages<br/>WHO Europe 2008/2011/2021,<br/>WHO 2026, ERC 2021, EU 112")]
        SRC -.->|"replaces in production"| FILES
        GEN -->|"writes demo data"| FILES
    end

    subgraph BROWSER["Browser: 3D map"]
        MAP["Deck.gl + MapLibre<br/>sliders, presets"]
        JS["In-browser scoring<br/>HVI, lead dept"]
        INSP["Inspector<br/>action playbook"]
        DLG["Send dialog<br/>review, approve"]
        MAP -->|"re-score live"| JS
        JS -->|"show hexagon"| INSP
        MAP -->|"open dialog"| DLG
    end

    subgraph APP["app.py :8000"]
        PAGE["Page builder<br/>embed data"]
        API["JSON API<br/>send, approve,<br/>playbook"]
        MBOX["Mailbox page<br/>PDF links"]
    end

    subgraph CORE["Shared Python core"]
        KC["kiro_core.py<br/>score, route,<br/>budget, PDF"]
        RAG["rag/<br/>retrieve cited<br/>actions"]
    end

    subgraph WF["LangGraph workflow"]
        GRAPH["graph.py<br/>orchestrate<br/>per department"]
        LLM["llm.py<br/>cover note,<br/>number check"]
        CLIENT["mail_client.py<br/>send, verify"]
    end

    subgraph MAIL["Mock mail API :8025"]
        FIRE[("/api/mail/fire")]
        WATER[("/api/mail/water")]
        MED[("/api/mail/medical")]
    end

    subgraph EXT["External, optional"]
        KIRO["Kiro CLI<br/>headless"]
        GEM["Gemini API"]
        CDN["CDNs, CARTO tiles"]
    end

    FILES -->|"embed datasets"| PAGE
    PAGE -->|"serve map"| MAP
    CDN -.->|"libraries, base map"| MAP
    INSP -->|"ask playbook"| API
    DLG -->|"send request"| API
    API -->|"run workflow"| GRAPH
    API -->|"lookup actions"| RAG
    CORPUS -->|"index passages"| RAG
    FILES -->|"load hexagons"| KC
    GRAPH -->|"score, build PDF"| KC
    GRAPH -->|"add playbook"| RAG
    GRAPH -->|"draft note"| LLM
    LLM -.->|"headless prompt"| KIRO
    LLM -.->|"REST prompt"| GEM
    GRAPH -->|"deliver briefs"| CLIENT
    CLIENT -->|"fire brief"| FIRE
    CLIENT -->|"water brief"| WATER
    CLIENT -->|"medical brief"| MED
    MBOX -->|"list mail"| CLIENT
```

Solid lines run on this computer. Dotted lines are optional, need the internet, or apply only in production. Every server listens on 127.0.0.1 only.

| Block | Files | Role |
|---|---|---|
| Input data | `local_app/generated/data_gen.py`, `local_app/data/sample/`, `local_app/rag/corpus/`, `local_app/rag/sources.json` | H3 hexagon datasets (3 scores and 5 local numbers per hexagon, synthetic, production schema) and the cited SOP passages |
| 3D map | `local_app/generated/map_cell.py` (same page as notebook Section 4, `europe_edition/hvi_map_europe.html`) | All interactive scoring in the browser |
| Local app | `local_app/app.py`, `local_app/send_ui.html` | Serves the map, adds the button, exposes the JSON API, mailbox page |
| Shared core | `local_app/generated/kiro_core.py` | Scoring, lead department, budget, brief selection, PDF (reportlab). Same formulas as the map |
| SOP retrieval | `local_app/rag/` | Picks cited EU / WHO Europe actions for the playbook |
| Workflow | `local_app/workflow/` | LangGraph orchestration, LLM cover note, mail client |
| Mock mail API | `local_app/mail_api/server.py` | One mailbox endpoint group per department, per-department tokens, disk storage |

## 2. Data flow: from a hexagon to a PDF

```mermaid
flowchart TD
    A[("Hexagon record (input data)<br/>h3 id, e.g. 881fb46759fffff<br/>scores 0-1: exposure, sensitivity, adaptive_deficit<br/>metrics: peak 36.3 C, 30 tropical nights,<br/>SVI 85.5 %, canopy 7.2 %, impervious 80.1 %")]
    W["Slider weights<br/>e.g. 34 / 33 / 33"]
    N["Normalize<br/>to 100 %"]
    S["HVI = wE x E + wS x S + wM x M"]
    SH["Pillar shares<br/>exp %, sens %, adap %"]
    D{"Largest share?"}
    F["Fire & Emergency"]
    H["Health & Medical"]
    P["Water & Public Works"]
    R["Rank hexagons<br/>+ change vs baseline"]
    B["Budget estimate"]
    BR["Department brief<br/>own hexagons only<br/>(fallback max 3)"]
    EU{"European city?"}
    SOP[("SOP passages (input data)<br/>WHO Europe, ERC, EU 112")]
    RAG["SOP retrieval<br/>triggers + BM25"]
    OLD["Built-in playbook"]
    PDF["PDF brief<br/>weights, warnings, table,<br/>playbook, sources"]

    W -->|"rescale"| N
    N -->|"weight pillars"| S
    A -->|"three scores"| S
    S -->|"split score"| SH
    SH -->|"compare shares"| D
    D -->|"exposure wins"| F
    D -->|"sensitivity wins"| H
    D -->|"morphology wins"| P
    S -->|"sort by HVI"| R
    A -->|"local metrics"| B
    F -->|"assign"| BR
    H -->|"assign"| BR
    P -->|"assign"| BR
    R -->|"priority order"| BR
    B -->|"costs"| BR
    BR -->|"check region"| EU
    SOP -->|"candidate actions"| RAG
    EU -->|"yes: retrieve"| RAG
    EU -->|"no: fallback"| OLD
    RAG -->|"cited actions"| PDF
    OLD -->|"fixed actions"| PDF
```

| Input data | Shape | Production source | In this repo |
|---|---|---|---|
| Climate Exposure | score 0 to 1, peak summer °C, tropical nights | ECMWF ERA5-Land reanalysis | synthetic |
| Social Vulnerability | score 0 to 1, SVI percentile | CDC/ATSDR SVI (US), Eurostat EU-SILC based proxy (EU) | synthetic |
| Urban Morphology | score 0 to 1, tree canopy %, impervious % | OpenStreetMap buildings, trees, surfaces | synthetic |
| Hexagon grid | H3 resolution 8 (~0.74 km²) or 9 (~0.105 km²) | H3 library | generated around each city centre: 127 cells (res 8), 271 (res 9) |
| Cities | Paris (r8, r9), Madrid (r8), Athens (r8); US notebook: Baltimore, Richmond | `index.json` | Madrid +2.5 °C, Athens +3.0 °C offset |
| SOP passages | 23 paraphrased passages with triggers, action templates and source ids | WHO Europe 2008, 2011, 2021; WHO 2026; ERC 2021; EU 112 | `local_app/rag/corpus/` |
| Policy weights | three sliders 0 to 100, normalized | the planner, guided by `supplementary/hvi_weighting_policy_directive_markdown.md` | presets 34/33/33, 80/10/10, 10/80/10, 10/10/80 |

## 3. The LangGraph workflow

```mermaid
flowchart TD
    START(["Request<br/>text query or map JSON<br/>city, res, weights, top N, officials"]) -->|"validate input"| PARSE["parse_request<br/>parse_query / validate_request"]
    PARSE -->|"invalid: stop"| SUM
    PARSE -->|"valid params"| SCORE["load_and_score<br/>reads data/sample hexagons<br/>scores, rank change,<br/>normalized weights, timestamp"]
    SCORE -->|"data error: stop"| SUM
    SCORE -->|"ranked hexagons"| ROUTE["plan_routing<br/>recipients + SVI floor warning"]
    ROUTE -->|"nobody: stop"| SUM

    ROUTE -->|"fan out"| P1["prepare_department: fire"]
    ROUTE -->|"fan out"| P2["prepare_department: medical"]
    ROUTE -->|"fan out"| P3["prepare_department: water"]

    subgraph PREP["Phase 1, parallel: build brief, SOP playbook, PDF, email"]
        P1
        P2
        P3
    end

    P1 -->|"PDF + email ready"| GATE
    P2 -->|"PDF + email ready"| GATE
    P3 -->|"PDF + email ready"| GATE
    GATE{"approval_gate<br/>interrupt if approval is on"}
    GATE -->|"rejected"| REJ["reject_all"]
    REJ -->|"mark rejected"| SUM
    GATE -->|"approved: fan out"| S1
    GATE -->|"approved: fan out"| S2
    GATE -->|"approved: fan out"| S3

    subgraph SEND["Phase 2, parallel: delivery subgraph per department"]
        S1["send_department: fire"]
        S2["send_department: medical"]
        S3["send_department: water"]
    end

    S1 -->|"report status"| SUM
    S2 -->|"report status"| SUM
    S3 -->|"report status"| SUM
    SUM(["summarize<br/>status per department + warnings"])
```

Each `send_department` branch runs this delivery subgraph:

```mermaid
flowchart LR
    D["deliver<br/>POST /api/mail/dept<br/>PDF as base64"] -->|"check reply"| Q{"result?"}
    Q -->|"201: verify"| C["confirm<br/>read message + PDF back<br/>with the department token,<br/>compare bytes"]
    Q -->|"5xx / network: back off<br/>(max 3 retries)"| WAIT["wait 0.5 s, 1 s, 2 s"]
    WAIT -->|"try again"| D
    Q -->|"4xx or exhausted: give up"| X["finish_failed"]
    C -->|"bytes match"| OK(["delivered"])
    C -->|"mismatch"| X2(["failed"])
    X -->|"record error"| X3(["failed"])
```

| LangGraph feature | Where |
|---|---|
| `StateGraph`, conditional edges | main graph and delivery subgraph (`workflow/graph.py`) |
| `Send` fan-out | prepare phase and send phase |
| Reducers (`operator.add`) | `prepared`, `results`, `warnings` merge parallel branches (`workflow/state.py`) |
| `interrupt` / `Command(resume=...)` | `approval_gate`, resumed by `POST /api/approve` |
| `MemorySaver` checkpointer | lets a paused run resume by its `thread_id` |

## 4. Cover note: retrieval plus generation

```mermaid
flowchart LR
    FACTS["Facts from code<br/>department, city, weights,<br/>hexagon count, top hexagon,<br/>warnings"]
    SOP["Top retrieved SOP actions<br/>with source ids"]
    PROMPT["LangChain<br/>ChatPromptTemplate"]
    PROV{"HVI_LLM_PROVIDER"}
    K["Kiro CLI headless<br/>kiro-cli chat --no-interactive<br/>no tools, empty temp folder"]
    G["Gemini generateContent"]
    CHECK{"Grounding check<br/>every number in the facts?<br/>1 to 1200 characters?"}
    NOTE(["LLM cover note<br/>cover_note = llm:kiro / llm:gemini"])
    TPL(["Fixed template<br/>cover_note = template"])

    FACTS -->|"ground truth"| PROMPT
    SOP -->|"cite actions"| PROMPT
    PROMPT -->|"pick provider"| PROV
    PROV -->|"kiro"| K
    PROV -->|"gemini"| G
    K -->|"draft note"| CHECK
    G -->|"draft note"| CHECK
    PROV -->|"none / not logged in"| TPL
    CHECK -->|"pass: use"| NOTE
    CHECK -->|"fail: fall back"| TPL
```

The LLM writes only the short cover note at the top of the email. The PDF's numbers, tables and playbook never come from the LLM.

## 5. One click: Send to Officials (with review)

```mermaid
sequenceDiagram
    autonumber
    actor U as Planner
    participant B as Browser map
    participant A as app.py
    participant W as LangGraph workflow
    participant R as rag + kiro_core
    participant L as LLM (Kiro CLI / Gemini)
    participant M as Mock mail API

    U->>B: Set sliders, click Send to Officials, tick review
    B->>A: POST /api/send-brief {city, res, weights, top_n, to, approval: true}
    A->>W: run(params)
    W->>R: score, route, build briefs, SOP playbook, render PDFs
    W->>L: cover note from facts (optional)
    L-->>W: note, or fallback to template
    W-->>A: paused at approval_gate (thread_id, PDF paths)
    A-->>B: waiting_for_approval + PDF links
    U->>B: Open PDFs, click Approve and send
    B->>A: POST /api/approve {thread_id, approve: true}
    A->>W: resume(thread_id)
    par per department
        W->>M: POST /api/mail/fire (sender token)
        W->>M: POST /api/mail/medical
        W->>M: POST /api/mail/water
    end
    W->>M: GET message + PDF back (department token)
    W-->>A: delivered, message ids, cover_note source
    A-->>B: results
    U->>B: Open /mailbox
```

## 6. Where each part runs

```mermaid
flowchart LR
    subgraph LOCAL["Local app (python app.py)"]
        L1["Map + Send to Officials button"]
        L2["Legacy engine (default)<br/>in-process mailboxes"]
        L3["Workflow engine<br/>BRIEF_ENGINE=workflow<br/>+ mail API on :8025"]
    end
    subgraph COLAB["Google Colab notebooks"]
        C4["Section 4: 3D map"]
        C5["Section 5: kiro_query<br/>plain functions"]
        C6["Section 6: same workflow,<br/>mail API and SOP playbook,<br/>keys from Colab Secrets"]
    end
    subgraph FILE["Standalone file"]
        F1["hvi_map_europe.html<br/>map only, built-in playbook"]
    end
    SRC["local_app/ source<br/>single source of truth"] -->|"serve locally"| L1
    L1 -->|"default engine"| L2
    L1 -->|"opt-in engine"| L3
    SRC -->|"embed via build script"| C6
    C4 -->|"same map page"| F1
```

## 7. Security boundaries

| Boundary | Rule | Enforced in |
|---|---|---|
| Network | all servers bind 127.0.0.1 | `app.py`, `mail_api/server.py`, `mail_client.py` (refuses remote URLs) |
| Requests | JSON only, size caps, every field validated | `app.py`, `kiro_core.validate_request`, `server.py` |
| Mailboxes | `to` must match the endpoint's department; sender token to send, department token to read | `server.py` |
| Files | PDFs served only by known names; attachment names cleaned | `app.py`, `server.py` |
| Secrets | tokens and keys from environment or git-ignored files; never in args, URLs, logs, state or PDFs | `mail_client.py`, `llm.py`, tests |
| LLM | no tools, empty folder, numbers checked against facts | `llm.py` |
