# HVI weighting policy (summary)

Source: `supplementary/hvi_weighting_policy_directive_markdown.md` (policy HVI-POL-2026-01). Follow it when adding presets, defaults, warnings or export text.

## Regimes (Climate / SVI / Morphology)
| Regime | Split | Horizon |
|---|---|---|
| Balanced baseline | 34 / 33 / 33 | annual, rank-change reference |
| Acute heatwave response | 60-80 / 10-35 / 5-15 | 0-72 hours |
| Long-term equity planning | 10-20 / 60-80 / 10-20 | 30 days to 5 years |
| Capital cooling and canopy | 10-20 / 10-25 / 60-80 | 1-5 years |

## Guardrails
1. Emergency heatwave runs keep SVI at 15% or more, unless the run is a labelled climate-only diagnostic.
2. Compare against the 34/33/33 baseline (rank change) before finalizing a list.
3. Do not use an emergency weight set to allocate multi-year capital funds.
4. Every export shows the normalized weights, the H3 resolution and a timestamp.

## Known gaps in the code (do not silently "fix" without the user)
- The `heatwave` preset (80/10/10) is below the 15% SVI floor. The LangGraph workflow warns about this in the PDF, email and dialog; the legacy engine and the notebook do not.
- Normalized weights are printed only by the workflow engine. The legacy engine and the notebook print the raw weights.
- Guardrail 3 (emergency weights must not allocate capital funds) is not checked anywhere.
- The map has a "Canopy Fix" preset (10/10/80), but the query parser's `WEIGHT_PRESETS` (`kiro_query`, workflow text requests) has no canopy entry.
