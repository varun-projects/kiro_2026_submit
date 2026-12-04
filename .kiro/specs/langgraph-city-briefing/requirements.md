# Requirements: LangGraph workflow for PDF briefs and city-department mail

## Introduction

Today the PDF brief and the mock email are produced by plain Python functions (`kiro_query` in the notebook Section 5 and `local_app/generated/kiro_core.py`). This feature replaces that sequence with a **LangGraph** workflow. The workflow generates one PDF brief per city department and contacts the department over a **mock mail API server**. The server exposes a separate mailbox endpoint for each department (Fire, Water & Public Works, Medical).

Scope: simulation only. Mock addresses (`@mock-city.example`), no real email.

## Glossary

- **Workflow**: the LangGraph `StateGraph` that runs from request to delivery confirmation.
- **Department**: one of `fire`, `water`, `medical`.
- **Mail API**: the local mock mail server, `local_app/mail_api/server.py`.
- **Mailbox endpoint**: the set of URLs under `/api/mail/<department>`.
- **Brief**: the PDF for one department.

## Requirements

### R1. Request intake
**User story:** As a planner, I want to describe what to send in plain English or through the map button, so that I do not fill in forms.

1. WHEN the workflow receives a text query, THE Workflow SHALL parse city, resolution, weights, top N and recipients using the same rules as `parse_query`.
2. WHEN the workflow receives a structured request from the map button, THE Workflow SHALL validate it with the same checks as `validate_request` (known city and resolution, three finite weights from 0 to 100 with a sum above 0, top N from 1 to 25, known departments).
3. IF validation fails, THEN THE Workflow SHALL stop before any file or message is created and return the reason.
4. IF no recipient is named, THEN THE Workflow SHALL select every department that leads at least one of the top N hexagons.

### R2. Scoring and routing
**User story:** As a department head, I want only the hexagons my department leads, so that the brief is actionable.

1. THE Workflow SHALL score hexagons with the formula in `score_dataset` and assign lead departments with the lead-department rule (`lead_dept`).
2. THE Workflow SHALL build one brief per selected department, using `build_brief` (fallback to the top 3 by pillar share when no top hexagon is led by that department).
3. THE Workflow SHALL process departments in parallel (LangGraph fan-out), and one department failing SHALL NOT stop the others.

### R3. PDF generation
1. THE Workflow SHALL render each brief as a PDF containing the content defined in `render_pdf` (recipient, city, resolution, scenario and weights, KPI strip, hotspot table, department playbook, data sources and disclaimer).
2. THE Workflow SHALL print the normalized weights, H3 resolution and a UTC timestamp in every PDF (policy guardrail 4).
3. WHERE the scenario is an emergency heatwave run and SVI is below 15%, THE Workflow SHALL add a visible warning to the PDF and to the run summary (policy guardrail 1).
4. THE Workflow SHALL write each PDF to the run's output folder, and the file name SHALL contain city, resolution, department and a timestamp.

### R4. Contacting departments through the Mail API
**User story:** As a city representative, I want my own mailbox endpoint, so that I only see messages for my department.

1. THE Mail API SHALL expose one endpoint group per department:
   - `POST /api/mail/<dept>` delivers a message to that department's mailbox.
   - `GET /api/mail/<dept>/messages` lists messages.
   - `GET /api/mail/<dept>/messages/<id>` returns one message.
   - `GET /api/mail/<dept>/messages/<id>/attachments/<name>` returns the PDF.
2. THE Mail API SHALL accept a message on `/api/mail/<dept>` only when its `to` field equals that department's mock address. Otherwise it SHALL return HTTP 400.
3. THE Mail API SHALL require a sender token (Bearer) to deliver, and a department token (Bearer) to read that department's mailbox. A token for one department SHALL NOT read another department's mailbox (HTTP 403).
4. THE Mail API SHALL validate every message: subject up to 200 characters, body up to 20 000 characters, at most 3 attachments, each a PDF (starts with `%PDF`) of at most 5 MB, and a request body of at most 8 MB.
5. THE Mail API SHALL store messages on disk, so they survive a restart, and SHALL listen on `127.0.0.1` only.
6. THE Mail API SHALL expose `GET /api/mail/departments` and `GET /api/mail/health` without authentication.

### R5. Delivery, retry and confirmation
1. WHEN a brief is ready, THE Workflow SHALL deliver it with one `POST /api/mail/<dept>` call.
2. IF delivery fails with a network error or HTTP 5xx, THEN THE Workflow SHALL retry up to 3 times with a short back-off, and then record the department as failed.
3. IF delivery fails with HTTP 4xx, THEN THE Workflow SHALL NOT retry and SHALL record the reason.
4. AFTER delivery, THE Workflow SHALL confirm it by reading the message back from the department's endpoint, and SHALL mark the department as delivered only when the message and PDF are found.

### R6. Human approval (optional)
1. WHERE approval is enabled, THE Workflow SHALL pause with a LangGraph `interrupt` before sending, showing recipients, weights and the PDF paths.
2. WHEN the user approves, THE Workflow SHALL resume from the saved checkpoint and send. WHEN the user rejects, THE Workflow SHALL end without sending.
3. Approval SHALL be off for the notebook example and on by default for any non-mock delivery mode.

### R7. LLM drafting of the cover note (LangChain)
**User story:** As a department head, I want a short plain-language note that tells me why this brief matters, without the numbers being made up.

1. THE Workflow SHALL build the cover-note prompt with a LangChain `ChatPromptTemplate` and run it as a LangChain chain (`prompt | provider`).
2. THE Workflow SHALL support **Kiro** as the default LLM provider, through Kiro CLI headless mode (`kiro-cli chat --no-interactive`), authenticated by a stored login or the `KIRO_API_KEY` environment variable.
3. THE Workflow SHALL support **Gemini** as an alternative provider, through the Gemini API with the `GEMINI_API_KEY` environment variable, selected with `HVI_LLM_PROVIDER=gemini`. `HVI_LLM_PROVIDER=none` SHALL switch the LLM off.
4. THE Workflow SHALL reject a note that is empty, longer than 1 200 characters, or contains any number that is not in the facts given to the LLM, and SHALL then use the fixed template.
5. IF the provider is not set up or fails, THEN THE Workflow SHALL use the template and still deliver. After 2 provider failures it SHALL stop calling the provider for the rest of the process.
6. THE Workflow SHALL NOT send API keys, tokens or the dataset to an LLM. It SHALL pass keys only through environment variables (never command-line arguments or URLs) and SHALL run Kiro CLI with no trusted tools in an empty temporary folder.
7. THE Workflow SHALL record per department whether the note came from the LLM (`llm:kiro`, `llm:gemini`) or the template.

### R7b. EU SOP playbook by retrieval (RAG)
**User story:** As a city official in a European city, I want the actions in my brief to follow European heat-health guidance, so that they match local emergency numbers, services and evidence.

1. THE System SHALL keep a corpus of paraphrased passages from EU / WHO Europe heat-health guidance, each with source ids, audience section (officials, residents, long-term), department, trigger conditions and an action template.
2. WHEN a brief is built for a European city, THE System SHALL retrieve passages whose triggers hold for the top hexagon, rank them with BM25 against a query built from the hexagon profile, and fill the actions with the hexagon's own numbers.
3. THE System SHALL always include safety-critical passages (heatstroke first aid with 112) and the equity priority when SVI is at least 65.
4. THE PDF SHALL show sections A (officials), B (residents) and C (long-term), every action with its source ids, and a source list stating that actions are paraphrased.
5. THE System SHALL NOT apply the EU playbook to non-European cities.
6. THE map inspector and the map's PDF export SHALL show the same playbook for the selected hexagon, falling back to the built-in text when the service is unavailable.
7. THE retrieved actions SHALL be passed to the LLM cover note as facts, and the grounding check (R7.4) SHALL still apply.

### R8. Result and audit
1. THE Workflow SHALL return, per department, a status (`delivered`, `failed`, `rejected`, `skipped`), the message id, the PDF path and an error reason when present.
2. THE Workflow SHALL record the request, the weights used and the outcome of each node in the run's state, and the run SHALL be resumable by its thread id.

### R9. Safety
1. THE Workflow SHALL only deliver to the three mock addresses unless `DELIVERY_MODE="smtp"` is set by the user.
2. Secrets (tokens, SMTP credentials, LLM keys) SHALL come from environment variables or Colab Secrets and SHALL NOT appear in logs, PDFs or state dumps.
3. File names and paths SHALL never be built from raw request text.

### R10. Compatibility
1. THE Workflow SHALL run in Colab and in the local app, with the same node code.
2. Existing behaviour (`kiro_query`, the map button, `DELIVERY_MODE="mock_api"`) SHALL keep working until the workflow replaces it, and the replacement SHALL be switchable by one setting.
