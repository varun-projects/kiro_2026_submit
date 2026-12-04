# Design: LangGraph workflow for PDF briefs and city-department mail

## 1. Overview

```
 request (text or map JSON)
        |
        v
 [parse_request] --invalid--> [summarize] -> END   (nothing written, nothing sent)
        |
 [load_and_score] -> [plan_routing] --no recipients--> [summarize]
        |  fan-out phase 1: one Send("prepare_department") per department
        v
 [prepare_department] x N (parallel): build brief -> render PDF -> compose email
        |  fan-in (reducers merge `prepared` and `results`)
        v
 [approval_gate]  (optional interrupt, off by default)
        |--rejected--> [reject_all] -> [summarize]
        |  fan-out phase 2: one Send("send_department") per prepared brief
        v
 [send_department] x N (parallel): delivery subgraph
        deliver --retryable error, retries left--> deliver
        deliver --201--> confirm (read back from the department's own mailbox)
        deliver --4xx or retries used up--> finish_failed
        |
        v
 [summarize] -> END
```

There are two parallel phases (prepare, then send) so the optional approval pause sits between them: the PDFs already exist and can be shown to the approver, and nothing has been sent yet. The delivery loop is a small compiled **subgraph** that each `send_department` branch invokes.

## 2. Components

| Component | Location | Role |
|---|---|---|
| Mail API server | `local_app/mail_api/server.py` | Mock mail service with one mailbox endpoint group per department |
| Mail API client | `local_app/workflow/mail_client.py` | One attempt per call (`send_once`, `get_message`, `get_attachment`, `list_messages`). Marks errors `retryable` (network, HTTP 5xx) or not (HTTP 4xx) |
| Workflow graph | `local_app/workflow/graph.py` | `StateGraph`, nodes, edges, subgraph |
| Nodes | `local_app/workflow/nodes.py` | Thin wrappers around existing functions in `generated/kiro_core.py` (`parse_query`, `validate_request`, `score_dataset`, `build_brief`, `render_pdf`, `build_email`) |
| Entry points | `local_app/app.py` with `BRIEF_ENGINE=workflow` (map button) | `Workflow.run(request, thread_id)` and `Workflow.resume(thread_id, approve)`. A notebook Section 6 cell is not built yet |

Existing pure functions are reused as they are. The graph only orchestrates them, so the scoring, routing and PDF code is not duplicated.

## 3. State

```python
class BriefState(TypedDict, total=False):          # workflow/state.py
    request: dict               # {"text": "..."} or {"params": {...}}
    query: str                  # text shown in the PDF header
    params: dict                # validated: city, res, weights, top_n, to, scenario
    rows: list[dict]            # scored hexagons (never sent to an LLM)
    ctx: dict                   # PDF context: normalized weights, timestamp, sources, warnings
    recipients: list[str]       # ["fire", "water", ...]
    warnings: Annotated[list[str], operator.add]
    prepared: Annotated[list[dict], operator.add]   # one per department with a ready PDF and email
    approved: bool
    results: Annotated[list[dict], operator.add]    # one per department: delivered | failed | rejected
    error: str
    summary: str

class SendState(TypedDict, total=False):           # delivery subgraph
    dept: str; pdf_path: str; message: dict         # message = from, to, subject, body (PDF is added at send time)
    attempts: int; message_id: str; retryable: bool; error: str; status: str
```

The `add` reducers let parallel branches write without overwriting each other. PDF bytes are never kept in state; they are read from disk at send time. Tokens live only inside the mail client.

## 4. Nodes and edges

| Node | Input to output | Notes |
|---|---|---|
| `parse_request` | `request` to `params`, `query` | Text (at most 500 characters): `parse_query`. Both forms are checked with `validate_request`. On error sets `error` and goes to `summarize` |
| `load_and_score` | `params` to `rows`, `ctx` | `load_dataset`, `score_dataset`, rank change vs the balanced baseline. `ctx` holds the weights normalized to 100%, resolution and a UTC timestamp |
| `plan_routing` | to `recipients`, `warnings` | Named recipients, or the departments leading the top N hexagons. Adds the SVI-floor warning (R3.3). No recipients goes to `summarize`, else one `Send` per department |
| `prepare_department` | to `prepared` (or a failed `results` entry) | `build_brief`, `render_pdf`, `build_email`, optional LLM cover note that falls back to the template (R7). Exceptions are caught per department |
| `approval_gate` | to `approved` | When enabled, calls `interrupt({...})` and resumes with `Command(resume=True/False)`. When disabled, approves automatically |
| `reject_all` | to `results` | Marks every prepared department `rejected` |
| `send_department` | to `results` | Runs the delivery subgraph (next three rows) |
| `deliver` | to `message_id` or error | `POST /api/mail/<dept>`. Conditional edge: success to `confirm`; network/5xx with at most 3 retries used goes back to `deliver` (first try plus 3 retries, waits 0.5 s, 1 s, 2 s); otherwise `finish_failed` |
| `confirm` | to `status` | Reads the message and PDF back with the department's own token and compares the bytes. Marks `delivered` or `failed` |
| `finish_failed` | to `status` | Records the last error |
| `summarize` | `results` to `summary` | One line per department plus warnings |

Routers (`route_after_parse`, `route_after_score`, `route_after_plan`, `route_after_approval`, `route_after_deliver`) return the next node name, or a list of `Send` objects.

## 5. LangGraph features used

| Feature | Use |
|---|---|
| `StateGraph`, `START`, `END` | Main graph |
| `Send` (`langgraph.types`) | Parallel fan-out, one branch per department |
| Subgraph | The per-department delivery loop (deliver, confirm, inish_failed) |
| Reducers (`Annotated[..., operator.add]`) | Merge parallel results |
| Conditional edges | Validation failure, no recipients, retry loop |
| Checkpointer (`MemorySaver`; `SqliteSaver` for the app) | Resume by `thread_id`, and required by `interrupt` |
| `interrupt` / `Command(resume=...)` | Optional human approval |
| `RetryPolicy` on a node | Not used for delivery, because retry rules depend on the HTTP status. The loop is explicit |

## 6. Mail API (mock mail server)

One process, `127.0.0.1:8025` (port from `MAIL_API_PORT`). Standard library only.

### Departments

| Dept | Address | Name |
|---|---|---|
| `fire` | `fire.chief@mock-city.example` | Fire & Emergency Management |
| `water` | `water.director@mock-city.example` | Water & Public Works |
| `medical` | `health.commissioner@mock-city.example` | Health & Medical Services |

### Endpoints

| Method and path | Auth | Result |
|---|---|---|
| `GET /api/mail/health` | none | `{"status":"ok"}` |
| `GET /api/mail/departments` | none | List of departments with address and endpoint path |
| `POST /api/mail/<dept>` | sender token | 201 `{"id","department"}` |
| `GET /api/mail/<dept>/messages` | that department's token | Message summaries, newest first |
| `GET /api/mail/<dept>/messages/<id>` | that department's token | Full message without attachment bytes |
| `GET /api/mail/<dept>/messages/<id>/attachments/<name>` | that department's token | `application/pdf` |

### Message JSON (POST body)
```json
{ "from": "hvi-alerts@mock-city.example",
  "to": "fire.chief@mock-city.example",
  "subject": "[HVI] Fire & Emergency Mgmt brief: Paris, FR (heatwave)",
  "body": "Dear Chief ...",
  "attachments": [{ "filename": "hvi_paris_r8_fire_....pdf", "content_b64": "..." }] }
```

### Rules
- `to` must equal the address of `<dept>` (400 otherwise). Unknown `<dept>` gives 404.
- Limits: body 8 MB, subject 200 characters, text 20 000 characters, 3 attachments, 5 MB each, magic bytes `%PDF`.
- Auth: `Authorization: Bearer <token>`. Tokens come from `MAIL_API_SENDER_TOKEN` and `MAIL_API_TOKEN_FIRE|WATER|MEDICAL`. If unset, the server generates random tokens at start and writes them to `mail_api/data/tokens.json` for the local client. Compared with `hmac.compare_digest`. Wrong token for a department gives 403, missing token 401.
- Storage: `mail_api/data/<dept>/<id>.json` and `<id>__<safe name>.pdf`. File names are reduced with `Path(name).name` and a safe-character filter.
- Responses are JSON with no stack traces.

## 7. Error handling

| Case | Behaviour |
|---|---|
| Invalid request | `error` set, graph ends, nothing written |
| One department's PDF fails | That department gets `failed`, others continue |
| Mail API down | Retried 3 times with back-off (0.5 s, 1 s, 2 s), then `failed` |
| 400/401/403 from Mail API | `failed` with reason, no retry |
| Confirm mismatch | `failed` with "not found after delivery" |
| Approval rejected | `rejected`, nothing sent |

## 7a. LLM cover notes (LangChain chain, `workflow/llm.py`)

```
facts (dict from code) --> ChatPromptTemplate --> RunnableLambda(provider) --> check_grounded --> note
                                                     |                              | rejected
                                         kiro: kiro-cli chat --v2 --no-interactive  +--> template
                                         gemini: POST .../models/<model>:generateContent
```

| Provider | Selected by | Auth | Call |
|---|---|---|---|
| `kiro` (default) | `HVI_LLM_PROVIDER=kiro` | stored `kiro-cli login` or `KIRO_API_KEY` (env only) | `subprocess.run([...], input=prompt, shell=False, timeout=90)` in an empty temp folder, no `--trust-*` flags. `available()` runs `kiro-cli whoami` once, so an unauthenticated CLI is skipped at start-up |
| `gemini` | `HVI_LLM_PROVIDER=gemini` | `GEMINI_API_KEY` or `GOOGLE_API_KEY` in the `x-goog-api-key` header | `urllib` POST, model from `GEMINI_MODEL` (default `gemini-2.5-flash`), thought parts dropped |
| `none` | `HVI_LLM_PROVIDER=none` | none | template only |

- **Facts** passed to the LLM: department, official, city, scenario, normalized weights, hexagon count, top hexagon id, rank and HVI, warnings. No dataset rows, no tokens.
- **Grounding check:** every number in the note must appear in the facts (after normalizing `80.0` to `80`), and the note must be 1 to 1 200 characters. Otherwise the template is used.
- **Circuit breaker:** `CoverNoteWriter` stops calling the provider after 2 failures in a process.
- **Audit:** each result carries `cover_note` = `llm:kiro`, `llm:gemini`, `template`, or `template (llm failed)`.

## 7b. Approval from the map dialog

`POST /api/send-brief` with `"approval": true` runs the approval graph and returns `{waiting_for_approval, thread_id, pending: [{dept, pdf_url}], warnings}`. The dialog shows the PDF links and Approve / Reject buttons, which call `POST /api/approve {thread_id, approve}`. The app keeps the ids of paused runs; any other id gets 404, and an id can be decided once. Both graphs share one `MemorySaver`.

## 7c. Notebook Section 6

`local_app/build_notebook_workflow_cell.py` writes Section 6 into both notebooks. The cell embeds the source of `kiro_core`, the mail API and the workflow as plain text, writes it to `/content/hvi_app/`, starts the mail API in a thread, reads `KIRO_API_KEY` / `GEMINI_API_KEY` from Colab Secrets into the environment, and offers `wf_send(text)`, `wf_resume(thread_id, approve)` and `wf_mailboxes()`. `local_app/` stays the single source; re-run the script after changing it.

## 8. Dependencies

- `langgraph`, `langchain-core`, `reportlab`, `h3`. No LLM SDK: Kiro is called through its CLI, Gemini through its REST API with the standard library.
- On this machine `pip` may fail with an SSL certificate error. Do not bypass certificate checks. Use a certificate file with `--cert`, or install from Colab.

## 9. Testing

| Level | What |
|---|---|
| Mail API unit | Auth matrix (none, sender, wrong department, right department), `to` mismatch, size and PDF checks, persistence after restart |
| Node | Covered through the graph tests below (no separate node unit tests) |
| Graph | Happy path for 3 departments, auto-route, no recipients, one department failing, retry on 503 (fake client), rejected approval, resume by `thread_id` |
| End to end | Start the Mail API, run the workflow, read the three PDFs back with department tokens |
| Parity | Same params through `kiro_query` and the workflow produce the same ranking and the same PDF table rows |

## 10. Decisions

- **LangGraph over a plain function chain:** gives parallel fan-out, checkpointing, human approval and an explicit retry loop with little code.
- **Reuse over rewrite:** nodes call the existing functions, so the formulas stay identical to the map.
- **LLM optional:** the briefs contain numbers a city official may act on. The numbers always come from code. An LLM only phrases the cover note.
- **Separate Mail API process:** it can be replaced later by a real mail service with the same client interface.
