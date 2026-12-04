# Project structure

```
app_submssion_gis/
  EXECUTION_INSTRUCTIONS.md      how to run everything
  supplementary/                 earlier notebook versions, .py exports, the weighting policy
                                 (hvi_weighting_policy_directive_*), hackathon rules and examples
  pass_to_Kiro/                  original v4 notebook (Baltimore, Richmond) + Section 5 Kiro Query
    IMPLEMENTATION.md            design of the Kiro query / PDF / mail feature
    support_files/               helper and test scripts (do not delete)
    sample_outputs/              example PDFs and .eml files
  europe_edition/                Europe notebook (Paris, Madrid, Athens) + build and test scripts
  local_app/                     local app with a Python backend
    app.py                       HTTP server, map page, routes
    send_ui.html                 "Send to Officials" dialog injected into the map
    generated/                   kiro_core.py (hand-edited), data_gen.py, map_cell.py
    mail_api/                    mock mail API: one mailbox endpoint group per department (server.py, test_mail_api.py)
    workflow/                    LangGraph workflow (graph.py, nodes.py, state.py, mail_client.py, test_workflow.py)
    data/ outbox/                runtime output (do not commit, do not hand-edit)
  .kiro/                         hooks, steering and specs
    specs/langgraph-city-briefing/   requirements.md, design.md, tasks.md for the LangGraph workflow
```

## Rules
- Other notebooks and `.py` files in the root are earlier versions. Do not edit them unless asked.
- Never delete support files, sample outputs or earlier notebooks. Move or copy, and ask first.
- `local_app/generated/kiro_core.py` is a hand-edited copy of the notebook Section 5 cell. When one changes, say whether the other needs the same change.
- `local_app/extract_from_notebook.py` overwrites `generated/`. Do not run it without asking.
- Notebooks are JSON. Edit them with a script that loads and dumps the JSON, keep cell order, keep unique cell ids, and verify the result still parses.
