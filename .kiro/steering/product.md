# Product: Frankenstein HVI

A heat vulnerability index (HVI) decision-support tool. It scores H3 hexagons across a city and routes the result to the right city department.

## What it does
- Scores each hexagon with HVI = w_E x Exposure + w_S x Sensitivity + w_M x Adaptive deficit. Raw slider values (0-100) are normalized to sum to 1.
- Assigns each hexagon a lead department by its largest pillar share: Exposure -> Fire & Emergency Mgmt, Sensitivity -> Health & Medical, Adaptive deficit (Urban Morphology) -> Water & Public Works.
- Shows the result in a 3D map (Deck.gl + MapLibre) with sliders, rank-change mode and a budget estimate.
- Builds one PDF brief per official and delivers it to a simulated mailbox ("Kiro query", notebook Section 5; "Send to Officials" button in `local_app`).

## Users and terms
- Users: city planners and department heads (Fire, Water & Public Works, Health & Medical).
- Use these terms consistently: "Climate Exposure", "Social Vulnerability (SVI)", "Urban Morphology". In code the pillars are `exposure`, `sensitivity`, `adaptive_deficit`.
- Official keys: `fire`, `water`, `medical`. Department keys in code: `climate`, `morph`, `svi`.

## Data
- Sample data is synthetic with the production schema. Never describe it as real measurements.
- Real sources are ECMWF ERA5-Land (heat), OpenStreetMap (built environment) and a social-vulnerability index (CDC/ATSDR SVI for US cities, a Eurostat EU-SILC based proxy for the Europe edition).

## Playbook guidance (RAG)
- For European cities the action playbook comes from `local_app/rag/`: paraphrased EU / WHO Europe heat-health SOP passages, retrieved per hexagon and cited by source id.
- Never present corpus passages as quotations or as clinical instructions that replace the originals. Keep the "check the originals" note in the PDF.
- Medical first-aid content (heatstroke, 112) must stay pinned and must not be removed by ranking changes.
- Do not apply the EU corpus to non-European cities.

## Email
- Delivery is simulated. Only the three mock addresses `@mock-city.example` are valid recipients.
- Real sending (`DELIVERY_MODE = "smtp"`) is optional and needs the user's explicit setup.
