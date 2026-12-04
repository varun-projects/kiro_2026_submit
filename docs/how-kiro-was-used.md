# How Kiro was used

This file is the "How Kiro was used" write-up for the Kiroween 2026 submission. Everything listed as an artifact is in this repository and can be inspected. Lines marked `[FILL IN: ...]` need first-hand answers from the author; they are left open so nothing here is invented.

## Summary

| Kiro feature | Used? | Where to look |
|---|---|---|
| Kiro IDE (agent chat, autopilot) | Yes: most of the code, docs and tests in `local_app/`, `europe_edition/`, `presentation/` | this repo's history |
| Kiro CLI | Yes, at **run time**: headless `kiro-cli chat --no-interactive` writes the email cover notes | `local_app/workflow/llm.py` |
| Spec-driven development | Yes: one spec, requirements to design to tasks | `.kiro/specs/langgraph-city-briefing/` |
| Steering docs | Yes: 5 files | `.kiro/steering/` |
| Agent hooks | Yes: 3 hooks | `.kiro/hooks/` |
| Property-based testing | Written, not yet run | `local_app/test_properties.py` |
| Custom agents | No | |
| MCP servers | No | |
| Kiro powers | No | |
| Kiro Web / Kiro Crew | `[FILL IN: used or not]` | |

## 1. Kiro IDE

The project started as a Google Colab notebook (a 3D heat-vulnerability map, written before this work; see "Pre-existing work" in `SUBMISSION.md`). Everything after that was built in the Kiro IDE agent chat, in one long session, in this order:

1. Read the notebook and write `pass_to_Kiro/IMPLEMENTATION.md` (the plan) before any code.
2. Add notebook Section 5: a plain-English query that scores the hexagons, builds one PDF brief per city department, and emails it to mock addresses.
3. A Europe edition (`europe_edition/`), generated from the original notebook by a script, not by hand.
4. A local app (`local_app/app.py`) so the map can call Python: the **Send to Officials** button.
5. The LangGraph workflow and the per-department mock mail API, driven by the spec (section 3).
6. LLM cover notes (Kiro CLI default, Gemini optional), approval before sending, notebook Section 6.
7. A retrieval playbook from EU / WHO Europe heat-health guidance (`local_app/rag/`).
8. Slides and a narration script (`presentation/`).

What worked well:
- **Plan first, then code.** Asking for an implementation document before the notebook cell kept the first feature small and reviewable.
- **Verification in the loop.** The agent ran the code after each step: unit tests, a stress test, the HTTP API against a running server, and PDF pages rendered to images and looked at. That is how two real bugs were found (section 6).
- **Honest status.** The agent separated "built and tested" from "built, not tested" (for example, the map dialog was tested through its HTTP calls but never clicked in a browser) and said so in `tasks.md`.

`[FILL IN: Did you try Kiro CLI, Web or Crew for development, not only at run time? How did they differ from the IDE for this project?]`

## 2. Kiro CLI, as part of the product

Kiro is not only the development tool here; it is also a component. The email that carries each brief opens with a short cover note. `local_app/workflow/llm.py` builds the prompt with a LangChain `ChatPromptTemplate` and, by default, sends it to **Kiro CLI in headless mode**:

```
kiro-cli chat --v2 --no-interactive        (prompt on stdin)
```

Design choices, each for a stated reason:
- The key reaches Kiro only through `KIRO_API_KEY` in the environment, never on the command line.
- No `--trust-all-tools` / `--trust-tools`: the cover note needs no tools, so none are allowed.
- Runs in an empty temporary folder, so it cannot read the project.
- `kiro-cli whoami` is checked once at start-up; if not logged in, the fixed template is used and delivery still works.
- **Grounding check:** every number in the note must appear in the facts the code computed, or the note is rejected. The LLM writes words; the code owns the numbers.
- Gemini is the alternative (`HVI_LLM_PROVIDER=gemini`).

Status: the provider is tested with fake subprocess and HTTP layers (12 tests), and the real `kiro-cli` 3.6.2 was run on its not-logged-in path. `[FILL IN: Paste one real cover note written by Kiro CLI after `kiro-cli login`, and what you thought of it.]`

## 3. Spec-driven development

`.kiro/specs/langgraph-city-briefing/` holds one spec for the biggest feature: the LangGraph workflow that builds the PDFs and delivers them through a mock mail API with one mailbox per department.

- **`requirements.md`**: 11 requirement groups (R1 to R10, plus R7b for the SOP playbook), written as user stories with EARS-style criteria ("WHEN ... THE Workflow SHALL ..."). Examples: R4.3, a token for one department SHALL NOT read another department's mailbox; R5.2, retry network errors and HTTP 5xx up to 3 times, never retry 4xx; R7.4, reject any LLM note that contains a number not in the facts.
- **`design.md`**: the graph (two parallel `Send` fan-outs with an approval pause between them), the state schemas with reducers, the API endpoint table, the error-handling table and the test plan.
- **`tasks.md`**: ordered tasks, each tied to requirement ids. A box is ticked only when the code exists **and** a test or a run shows it works. Unticked boxes are listed openly, for example 8b.8b (expert review of the medical passages) and 10.3 (browser click-through).

How it changed the work, compared with the vibe-coded parts:
- The spec made the design change visible. The first design had one pipeline per department. Writing R6 (approval before sending) showed that the pause has to sit *between* "PDFs built" and "anything sent", so the design moved to two parallel phases. The design doc was updated to match the code, not left behind.
- The requirement ids became test names. `test_retry_gives_up_after_three_retries`, `test_client_error_is_not_retried` and `test_auth_matrix` map one-to-one to R5.2, R5.3 and R4.3.
- The vibe-coded parts (Section 5, the Europe notebook) were faster to start, but their gaps (raw weights printed instead of normalized ones, a heatwave preset below the policy's 15 % SVI floor) were only found later, when the spec's policy requirements were written down.

The spec was written as files by the agent in a chat session, not through Kiro's guided Spec session flow. `[FILL IN: If you also ran a Spec session, describe how it compared.]`

## 4. Steering docs

`.kiro/steering/` has five files. Each holds rules that the agent would otherwise get wrong:

| File | What it prevents |
|---|---|
| `product.md` | Calling synthetic data real; applying EU heat guidance (112) to US cities; dropping the pinned heatstroke first-aid passage |
| `tech.md` | Formula drift between the map's JavaScript and the Python briefs; adding dependencies; editing the generated notebook cell by hand |
| `structure.md` | Deleting support files, sample outputs or earlier notebooks (this rule was added after the agent deleted helper scripts and the author asked for them back) |
| `security.md` | Secrets in code or logs, servers bound to anything but 127.0.0.1, mail to non-mock addresses, keys on command lines or in URLs |
| `hvi-policy.md` | Silently "fixing" policy gaps the author has not decided on; it lists the known gaps instead |

The strategy that made the biggest difference: **writing down what must not be changed, and why**, not only what to do. For example, `hvi-policy.md` lists the known policy gaps with "do not silently fix without the user", which kept the agent from changing the heatwave preset on its own.

`[FILL IN: Did you notice the agent's answers change after steering was added? An example helps.]`

## 5. Agent hooks

`.kiro/hooks/` has three hooks, all triggered when a `.py`, `.ipynb` or `.html` file is saved:

| Hook | What it asks the agent to do |
|---|---|
| `security-review.json` | Review the saved file for hard-coded secrets, unvalidated input, path traversal, HTML injection, servers not bound to 127.0.0.1, mail to non-mock addresses, disabled TLS checks. Report only real findings. |
| `code-quality-review.json` | Look for logic errors, duplicated logic, drift between the notebook cell and `kiro_core.py`, formulas that differ from the map's JavaScript, broad `except` clauses. At most five findings. |
| `doc-sync-on-change.json` | If the change alters documented behaviour, update `IMPLEMENTATION.md`, `local_app/README.md`, `EXECUTION_INSTRUCTIONS.md` and the notebook's Section 5 markdown. Never edit generated outputs. |

The hooks report only; they do not change code. The doc-sync hook edits docs only.

`[FILL IN: The hooks were created mid-session and take effect from the next session. Which hooks fired in your later sessions, and did any of them catch something? Do not claim findings you did not see.]`

## 6. Testing, including property-based tests

| Suite | Tests | What it covers |
|---|---|---|
| `local_app/mail_api/test_mail_api.py` | 9 | per-department mailboxes, auth matrix (401/403), validation, file-name cleaning, persistence after restart |
| `local_app/workflow/test_workflow.py` | 16 | happy path, parity with the original code, retries, a failing department, approval and resume, no secrets in state |
| `local_app/workflow/test_llm.py` | 12 | Kiro and Gemini providers with fakes, grounding check, circuit breaker |
| `local_app/rag/test_rag.py` | 8 | corpus validation, trigger logic, pinned first aid, PDF content, no US programme names |
| `local_app/test_properties.py` | 10 properties | see below |

All 45 example-based tests pass. Two real bugs were found by running code, not by reading it:
1. **Stalls under parallel delivery on Windows.** A stress test showed 3 of 120 requests timing out. The cause was the server sending headers and body as two TCP writes. Fix: `TCP_NODELAY` and one buffered write. Result: 0 of 600, about twice as fast.
2. **Connection resets in the app server.** The same class of bug, found by the HTTP test, fixed the same way.

**Property-based tests** (`test_properties.py`, Hypothesis) state the invariants the requirements imply:
- scaling all three weights by any factor never changes the ranking (sliders are normalized);
- every score is between 0 and 1, ranks are a permutation, pillar shares sum to 100 %, and the lead department is the largest share;
- a department brief only ever holds that department's hexagons, or a labelled fallback of at most 3;
- arbitrary JSON sent to the request validator either fails cleanly or produces a safe request;
- the LLM grounding check accepts any note that uses only fact numbers and rejects any note with one invented number;
- the trigger parser agrees with Python's own comparison, and never accepts code;
- every hexagon's playbook contains the 112 heatstroke passage, every action is cited, and no fan advice appears above 35 °C;
- stored attachment names can never escape the mailbox folder.

Status: written but **not yet run**, because `pip install hypothesis` failed on this machine with an SSL certificate error. `[FILL IN: After `pip install hypothesis` and `python -m unittest test_properties` (from `local_app/`), record whether any property found a counter-example.]`

## 7. What was not used

- **Custom agents:** none were created.
- **MCP servers:** none. Data and APIs were reached with the standard library and the agent's own web search and fetch.
- **Kiro powers:** none.

`[FILL IN: If you add any of these before submitting, describe them here.]`

## 8. Lessons

- Ask for the plan document first; review it; then let the agent build.
- Make the agent run things, and render outputs (PDF pages) to images so it can look at them.
- Put "do not do this" rules in steering, with the reason.
- Keep `tasks.md` honest: unticked boxes are information, not failure.
