# MUNICIPAL POLICY DIRECTIVE: HEAT VULNERABILITY INDEX (HVI) WEIGHTING & SLIDER SELECTION FRAMEWORK

**Policy ID:** HVI-POL-2026-01  
**Effective Date:** November 2026  
**Applies To:** Office of Emergency Management, Fire & EMS, Department of Health & Social Services, Department of Public Works & Urban Forestry, and Office of Budget & Planning  
**System Covered:** Frankenstein HVI Decision-Support Platform (H3 Spatial Grid)

---

## 1. Purpose & Mathematical Basis

This policy establishes the standardized criteria, governance guardrails, and operational triggers for configuring the **Policy Weight Sliders** (`Climate Exposure`, `Social Vulnerability (SVI)`, and `Urban Morphology`) within the Frankenstein Heat Vulnerability Index (HVI).

Because urban heat risk is multidimensional—combining physical heat intensity, population sensitivity, and built-environment adaptive deficits—no single static ranking serves every municipal decision. The platform computes a normalized composite score for each H3 hexagon $i$ using a transparent additive model:

$$\text{HVI}_i = w_E E_i + w_S S_i + w_M M_i \quad \text{where} \quad w_E + w_S + w_M = 1$$

* **$E_i$ (Climate Exposure):** Normalized physical heat load (peak summer temperature, tropical nights).
* **$S_i$ (Social Vulnerability):** Normalized demographic and socioeconomic sensitivity (CDC/ATSDR SVI percentile).
* **$M_i$ (Urban Morphology Deficit):** Normalized lack of built-environment cooling capacity (tree canopy deficit, impervious surface cover).

Raw slider inputs (`0–100`) are automatically normalized to sum to `100%`. Changing the weights does **not** alter underlying sensor or Census data; rather, it encodes a deliberate **policy mandate** that determines which neighborhoods move into the top-priority tier and which municipal department assumes lead operational responsibility.

---

## 2. Pillar Definitions & Selection Criteria

| Policy Slider | Underlying Data Signals | Increase Weight When... | Decrease Weight When... | Lead Municipal Agency |
| :--- | :--- | :--- | :--- | :--- |
| **Climate Exposure** | Peak summer temperatures ($^\circ\text{C}$), consecutive warm/tropical nights, historical heat load | An active heat advisory or heatwave is forecast (0–72 hr window); life-safety dispatch and mobile cooling placement are the primary goal. | Planning multi-year capital investments where structural poverty or lack of shade matters more than single-season weather spikes. | **Fire & Emergency Mgmt** (Cooling buses, EMS standby, extended center hours) |
| **Social Vulnerability (SVI)** | Poverty, elderly/child share, disability, lack of AC/vehicle access, housing burden | Allocating public health funding, LIHEAP utility aid, senior wellness checks, or Justice40 / equity-mandated grants. | Scoping purely physical engineering retrofits (e.g., municipal street resurfacing schedules) where demographic targeting is handled in a separate program. | **Health & Social Services** (LIHEAP vouchers, wellness checks, transit passes) |
| **Urban Morphology** | Tree canopy deficit (gap to 30% benchmark), impervious asphalt/concrete cover, dark rooftops | Allocating 1–5 year capital budgets for urban forestry, cool-roof mandates, permeable paving, or shade structures. | Executing an immediate 72-hour heatwave emergency response (newly planted trees or paving projects cannot reduce heat within days). | **Public Works & Forestry** (Street trees, cool roofs, bioswales, bus-stop shade) |

---

## 3. Operational Basis for Selecting Slider Weights

Planners and agency directors must select slider weights based on **four objective criteria**: (1) **Time Horizon**, (2) **Meteorological Trigger**, (3) **Funding/Grant Mandate**, and (4) **Actionable Intervention Type**.

| Policy Regime | Recommended Split (`Climate / SVI / Morph`) | Time Horizon | Trigger Condition | Primary Operational Output |
| :--- | :--- | :--- | :--- | :--- |
| **1. Balanced Baseline** | **34% / 33% / 33%** | Annual / Pre-Season | Default benchmark before any seasonal shift | Establishes the neutral baseline rank for **Rank-Shift Delta** auditing across all departments. |
| **2. Acute Heatwave Response** | **60–80% / 10–35% / 5–15%** | 0–72 Hours | National Weather Service Heat Advisory or Excessive Heat Warning | Deploys Fire/EMS standby, mobile cooling buses, and 24-hour cooling centers to the hottest physical zones. |
| **3. Long-Term Equity Planning** | **10–20% / 60–80% / 10–20%** | 30 Days – 5 Years | Annual public health budgeting, LIHEAP cycles, or equity grant filings | Redirects utility aid, medical-baseline outreach, and resilience hubs to high-SVI neighborhoods that may be masked by raw temperature maps. |
| **4. Capital Cooling & Canopy** | **10–20% / 10–25% / 60–80%** | 1–5 Years | Capital Improvement Plan (CIP) or Urban Forestry grant allocation | Targets low-canopy, high-impervious corridors for street-tree planting, cool-roof retrofits, and permeable paving. |

---

## 4. Policy Evaluation of Example Configuration (`62% / 33% / 5%`)

When a planner sets **Climate Exposure = 62%** and **Social Vulnerability (SVI) = 33%**, the remaining **Urban Morphology = 5%** (on a 100% normalized scale) produces a clearly defined operational posture: **Equity-Safeguarded Emergency Heatwave Response**.

*(Note: If the sliders are entered as raw values `62 / 33 / 33` in the UI, the platform normalizes them to **48.4% Climate / 25.8% SVI / 25.8% Morphology**, which represents a moderate heat-tilted seasonal readiness posture rather than a strict emergency posture.)*

### Basis & Justification for `62% / 33% / 5%`
* **Why Climate Exposure leads at 62%:** An imminent or active extreme-heat event requires positioning physical cooling assets (mobile buses, EMS units, misting stations) where ambient temperatures and overnight tropical nights are most severe.
* **Why SVI is held at a 33% floor:** Pure temperature targeting (`80–90%` Climate) risks overlooking densely populated, lower-income, or elderly neighborhoods that experience severe heat-related illness at slightly lower temperatures due to lack of air conditioning. Holding SVI at one-third ensures high-vulnerability populations remain in the Top 15% dispatch tier.
* **Why Urban Morphology is minimized to 5%:** Tree canopy planting, cool-roof coatings, and permeable asphalt are multi-year capital measures that cannot lower indoor temperatures during a 72-hour heatwave. Retaining a nominal 5% weight acts only as a tie-breaker to flag exposed, shade-starved transit corridors for temporary pop-up shade canopies.

### Expected Governance & Budget Impact
* **Lead Agencies:** Fire & Emergency Management assumes primary command, with Health & Social Services co-leading on high-SVI hexagons.
* **Budget Skew:** Heavily favors **Year 1 Emergency Ops** (cooling center staffing, EMS standby, emergency LIHEAP shutoff prevention) while deferring **1–5 Year Capital Equity** outlays to a separate planning run.

---

## 5. Governance Guardrails & Audit Protocol

To prevent arbitrary weight manipulation and ensure defensible public resource allocation, all official map runs and exported PDF/CSV briefs must adhere to four rules:

1. **Minimum Equity Floor for Life-Safety Runs:** During any emergency heatwave dispatch, **Social Vulnerability (SVI) must not be set below 15%** unless running a strictly diagnostic climate-only sensitivity check.
2. **Mandatory Baseline Delta Check:** Before finalizing a funding allocation or deployment list, planners must toggle **Delta Mode** to inspect which neighborhoods rose or fell relative to the `34/33/33` Balanced baseline and document why those shifts align with the funding mandate.
3. **Separation of Operating vs. Capital Runs:** Cities must not use a single emergency weight configuration (e.g., `62/33/5`) to allocate 5-year urban forestry or cool-roof capital funds. Capital budgets require a dedicated **Equity Plan** or **Canopy Fix** run.
4. **Full Audit Trail on Exports:** Every decision brief submitted to City Council, grant agencies, or department heads must include the exact normalized slider weights (`Climate / SVI / Morphology`), H3 resolution, and timestamp automatically stamped onto the exported CSV and Mini PDF Action Plan.