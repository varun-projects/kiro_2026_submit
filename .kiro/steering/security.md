# Security rules

- Secrets: SMTP credentials, `KIRO_API_KEY`, `GEMINI_API_KEY` and the mail API tokens come from environment variables, Colab Secrets or the git-ignored `mail_api/data/tokens.json`. Never write them into code, notebooks, docs, PDFs, logs or workflow state.
- LLM calls: pass keys by environment or HTTP header only, never in command-line arguments or URLs. Run Kiro CLI without `--trust-all-tools` / `--trust-tools`, in an empty temporary folder. Send the LLM only the facts dict, never dataset rows or tokens. Keep the grounding check (no number outside the facts).
- Recipients: the mock mail API accepts only the three `@mock-city.example` addresses and answers HTTP 400 for any other. Do not widen this list.
- The local app listens on `127.0.0.1` only. Do not bind `0.0.0.0`.
- Validate every field at trust boundaries: city and resolution against `index.json`, three finite weights from 0 to 100 with a sum above 0, `top_n` from 1 to 25, officials from a fixed set.
- Request bodies: require `Content-Type: application/json` on POST and cap the size.
- Files: serve a PDF only if a delivered message references it. Never build file paths from raw request input. Reduce attachment names with `Path(name).name`.
- HTML: escape every dynamic value that goes into a page (`html.escape`). In injected JavaScript, do not use `innerHTML` with unescaped server text.
- Do not turn off certificate verification, and do not pass untrusted text to a shell.
- Ask the user before any action that sends real email or changes real recipients.
