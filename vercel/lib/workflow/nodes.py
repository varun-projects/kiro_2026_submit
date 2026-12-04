"""Graph nodes. They orchestrate the existing, tested functions in generated/kiro_core.py. Scoring, routing,
PDF layout and email text are not re-implemented here, so the formulas stay identical to the map."""
import base64
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_DIR / "generated"))
import kiro_core as core  # noqa: E402
sys.path.insert(0, str(APP_DIR))
import rag  # noqa: E402  (EU / WHO Europe heat SOP retrieval)

SVI_FLOOR_PCT = 15.0          # policy guardrail 1
EMERGENCY_EXPOSURE_PCT = 60.0  # a run with at least this exposure weight counts as an emergency run
MAX_QUERY_CHARS = 500
COVER_NOTE_WRITER = None       # optional callable(facts: dict) -> str, see set_cover_note_writer()


def set_cover_note_writer(fn):
    """Optional LLM hook. fn receives only plain facts (names, counts, scores) and returns the cover-note text.
    If it fails or returns nothing, the fixed template is used. Pass None to switch it off."""
    global COVER_NOTE_WRITER
    COVER_NOTE_WRITER = fn


def _index_meta():
    return json.loads((core.DATA_DIR / "index.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- intake
def parse_request(state):
    req = state.get("request") or {}
    try:
        index_meta = _index_meta()
        if isinstance(req.get("text"), str) and req["text"].strip():
            text = req["text"].strip()
            if len(text) > MAX_QUERY_CHARS:
                raise ValueError(f"query is longer than {MAX_QUERY_CHARS} characters")
            p = core.parse_query(text, index_meta)
            p["weights"], query = list(p["weights"]), text
        elif isinstance(req.get("params"), dict):
            p, query = dict(req["params"]), str(req.get("query") or "Structured request")[:MAX_QUERY_CHARS]
        else:
            raise ValueError("request needs 'text' or 'params'")
        params = core.validate_request(p, index_meta)
    except (ValueError, TypeError, KeyError) as exc:
        return {"error": f"invalid request: {exc}"}
    except OSError:
        return {"error": "invalid request: dataset index not found"}
    return {"params": {**params, "weights": list(params["weights"])}, "query": query}


def load_and_score(state):
    p = state["params"]
    try:
        dataset = core.load_dataset(p["city"], p["res"])
        weights = tuple(p["weights"])
        rows = core.score_dataset(dataset, weights, p["res"])
        base = {r["h3"]: r["rank"] for r in core.score_dataset(dataset, core.WEIGHT_PRESETS["balanced"], p["res"])}
    except (OSError, ValueError, KeyError) as exc:
        return {"error": f"could not score {p['city']} r{p['res']}: {type(exc).__name__}"}
    for r in rows:
        r["rank_delta"] = base[r["h3"]] - r["rank"]
    total = sum(weights)
    now = datetime.now(timezone.utc)
    meta = _index_meta()
    ctx = {"city_label": meta["cities"][p["city"]]["label"], "res": p["res"], "eu": core.is_eu_city(meta, p["city"]),
           "weights": [round(w / total * 100, 1) for w in weights], "weights_normalized": True,
           "scenario": p["scenario"], "query": state["query"], "n_cells": len(rows),
           "generated": now.strftime("%Y-%m-%d %H:%M UTC"), "stamp": now.strftime("%Y%m%d-%H%M%S-%f")[:-3],
           "sources": dataset.get("provenance", {}).get("sources", ["ECMWF ERA5-Land", "OpenStreetMap", "SVI proxy"]),
           "warnings": []}
    return {"rows": rows, "ctx": ctx}


def plan_routing(state):
    p, rows, ctx = state["params"], state["rows"], state["ctx"]
    recipients = p["to"] or [core.DEPT_TO_OFFICIAL[d] for d in dict.fromkeys(r["dept"] for r in rows[:p["top_n"]])]
    warnings = []
    exposure_pct, svi_pct = ctx["weights"][0], ctx["weights"][1]
    if (p["scenario"] == "heatwave" or exposure_pct >= EMERGENCY_EXPOSURE_PCT) and svi_pct < SVI_FLOOR_PCT:
        warnings.append(f"Emergency heatwave run with Social Vulnerability at {svi_pct:g}%, below the {SVI_FLOOR_PCT:g}% "
                        "floor in policy HVI-POL-2026-01 (guardrail 1). Use only as a climate-only diagnostic.")
    return {"recipients": recipients, "warnings": warnings, "ctx": {**ctx, "warnings": warnings}}


# ---------------------------------------------------------------- phase 1: one brief per department (parallel)
def _cover_body(official, facts, template_body):
    """Returns (body, source). source is 'template' or 'llm:<provider>'."""
    writer = COVER_NOTE_WRITER
    if writer is None:
        return template_body, "template"
    try:
        text = writer(dict(facts))
    except Exception:  # an LLM failure must never block delivery
        return template_body, "template (llm failed)"
    if not isinstance(text, str) or not text.strip():
        return template_body, "template (llm empty)"
    source = f"llm:{getattr(writer, 'name', 'custom')}"
    return f"Dear {official['name']},\n\n{text.strip()[:2000]}\n\nRegards,\nFrankenstein HVI (sent via Kiro)\n", source


def prepare_department(payload):
    dept, params, ctx = payload["dept"], payload["params"], payload["ctx"]
    try:
        brief = core.build_brief(payload["rows"], dept, params["top_n"])
        if ctx.get("eu"):                                 # EU SOP playbook (retrieval), cited in the PDF
            brief["playbook"] = rag.build_for_brief(brief)
        out_dir = core.OUTBOX / "briefs"
        out_dir.mkdir(parents=True, exist_ok=True)
        pdf = out_dir / f"hvi_{params['city']}_r{params['res']}_{dept}_{ctx['stamp']}.pdf"
        core.render_pdf(brief, ctx, pdf)
        msg = core.build_email(brief, ctx, pdf)
        off, top = core.OFFICIALS[dept], brief["rows"][0]
        facts = {"department": off["dept_name"], "official": off["name"], "city": ctx["city_label"],
                 "scenario": ctx["scenario"], "weights_pct": ctx["weights"], "hexagons": len(brief["rows"]),
                 "top_h3": top["h3"], "top_rank": top["rank"], "top_hvi": round(top["hvi"], 3), "warnings": ctx["warnings"],
                 "sop_actions": rag.key_points(brief["playbook"]) if "playbook" in brief else []}  # grounds the LLM note
        body, note_source = _cover_body(off, facts, msg.get_body(("plain",)).get_content())
        if ctx["warnings"]:
            body += "\nPolicy warning: " + " ".join(ctx["warnings"]) + "\n"
        prepared = {"dept": dept, "pdf_path": str(pdf), "hexagons": len(brief["rows"]), "cover_note": note_source,
                    "top_h3": [r["h3"] for r in brief["rows"]], "fallback": brief["fallback"],
                    "message": {"from": msg["From"], "to": msg["To"], "subject": msg["Subject"], "body": body}}
    except Exception as exc:  # isolate departments: one failure must not stop the others
        return {"results": [{"dept": dept, "status": "failed", "message_id": None, "pdf_path": None, "attempts": 0,
                             "to": core.OFFICIALS[dept]["email"], "error": f"could not build brief: {type(exc).__name__}: {str(exc)[:150]}"}]}
    return {"prepared": [prepared]}


# ---------------------------------------------------------------- approval gate (optional)
def make_approval_gate(enabled):
    from langgraph.types import interrupt

    def approval_gate(state):
        prepared = state.get("prepared", [])
        if not prepared:
            return {"approved": False}
        if not enabled:
            return {"approved": True}
        decision = interrupt({"recipients": [p["dept"] for p in prepared], "weights_pct": state["ctx"]["weights"],
                              "city": state["ctx"]["city_label"], "warnings": state["ctx"]["warnings"],
                              "pdfs": {p["dept"]: p["pdf_path"] for p in prepared}})
        return {"approved": decision is True}

    return approval_gate


def reject_all(state):
    return {"results": [{"dept": p["dept"], "status": "rejected", "message_id": None, "pdf_path": p["pdf_path"],
                         "attempts": 0, "to": p["message"]["to"], "error": "not approved"} for p in state.get("prepared", [])]}


# ---------------------------------------------------------------- phase 2: delivery loop per department
def make_send_nodes(client, sleep, backoff, max_retries):
    def deliver(s):
        attempts = s.get("attempts", 0) + 1
        if attempts > 1:
            sleep(backoff[min(attempts - 2, len(backoff) - 1)])
        try:
            data = Path(s["pdf_path"]).read_bytes()
        except OSError:
            return {"attempts": attempts, "message_id": None, "retryable": False, "error": "PDF file not found"}
        payload = {**s["message"], "attachments": [{"filename": Path(s["pdf_path"]).name,
                                                    "content_b64": base64.b64encode(data).decode("ascii")}]}
        r = client.send_once(s["dept"], payload)
        return {"attempts": attempts, "message_id": r["id"], "retryable": r["retryable"], "error": r["error"]}

    def route_after_deliver(s):
        if s.get("message_id"):
            return "confirm"
        if s.get("retryable") and s["attempts"] <= max_retries:   # first try + up to max_retries retries
            return "deliver"
        return "finish_failed"

    def confirm(s):
        """Read the message back from the department's own mailbox and compare the PDF."""
        local = Path(s["pdf_path"]).read_bytes()
        msg = client.get_message(s["dept"], s["message_id"])
        att = client.get_attachment(s["dept"], s["message_id"], msg["attachments"][0]["name"]) if msg and msg.get("attachments") else None
        if att is not None and att == local:
            return {"status": "delivered", "error": None}
        return {"status": "failed", "error": "message not found in the mailbox after delivery"}

    def finish_failed(s):
        return {"status": "failed", "error": s.get("error") or "delivery failed"}

    return deliver, route_after_deliver, confirm, finish_failed


def summarize(state):
    if state.get("error"):
        return {"summary": f"Nothing sent. {state['error']}"}
    results = sorted(state.get("results", []), key=lambda r: r["dept"])
    if not results:
        return {"summary": "Nothing sent. No department had a brief to deliver."}
    lines = [f"{r['dept']}: {r['status']}" + (f" (message {r['message_id']})" if r.get("message_id") else "")
             + (f" - {r['error']}" if r.get("error") else "") for r in results]
    for w in state.get("warnings", []):
        lines.append(f"warning: {w}")
    return {"summary": "\n".join(lines)}
