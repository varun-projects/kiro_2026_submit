# 5. Kiro Query -> Department PDF briefs -> mock city officials (Fire / Water / Medical)
import base64
import gzip
import json
import math
import os
import re
import smtplib
import subprocess
import sys
import threading
import urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import reportlab  # noqa: F401
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "reportlab"])

import h3
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape as xml_escape

# ---------------------------------------------------------------- config
APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("HVI_DATA_DIR") or APP_DIR / "data" / "sample")   # Colab: /content/data/sample
OUTBOX = Path(os.environ.get("HVI_OUTBOX") or APP_DIR / "outbox")
# 'mock_api': deliver to the in-notebook mock mail server (default, simulation).
# 'dry_run' : only save PDF + .eml.  'smtp': real send (needs SMTP_* env vars).
DELIVERY_MODE = "mock_api"
SENDER = "hvi-alerts@mock-city.example"

# Mock officials (".example" is a reserved domain and cannot reach a real mailbox).
OFFICIALS = {
    "fire": {
        "name": "Chief Dana Whitaker",
        "title": "Fire Chief, Fire & Emergency Management",
        "email": "fire.chief@mock-city.example",
        "dept_key": "climate",
        "dept_name": "Fire & Emergency Mgmt",
        "rgb": (0.86, 0.15, 0.15),
    },
    "water": {
        "name": "Marcus Delgado",
        "title": "Director, Water & Public Works",
        "email": "water.director@mock-city.example",
        "dept_key": "morph",
        "dept_name": "Water & Public Works",
        "rgb": (0.09, 0.64, 0.29),
    },
    "medical": {
        "name": "Dr. Priya Raman",
        "title": "Commissioner, Health & Medical Services",
        "email": "health.commissioner@mock-city.example",
        "dept_key": "svi",
        "dept_name": "Health & Medical Services",
        "rgb": (0.85, 0.47, 0.02),
    },
}
DEPT_TO_OFFICIAL = {v["dept_key"]: k for k, v in OFFICIALS.items()}
# Optional callable(brief) -> playbook dict (local_app/rag.build_for_brief). When set, the PDF uses the
# retrieval-based EU SOP playbook with citations instead of the fixed playbook_for() text.
PLAYBOOK_BUILDER = None


def is_eu_city(index_meta, city):
    """The EU SOP playbook (112, EU / WHO Europe guidance) applies only to European cities."""
    return str(index_meta["cities"].get(city, {}).get("timezone", "")).startswith("Europe/")
PILLAR_FOR_DEPT = {"climate": "exposure", "svi": "sensitivity", "morph": "adaptive_deficit"}
WEIGHT_PRESETS = {
    "balanced": (34, 33, 33),
    "heatwave": (80, 10, 10),
    "equity": (10, 80, 10),
    "svi": (10, 80, 10),
}
SCAN_WINDOW = 30  # hexagons (from the top of the ranking) searched for a department's lead hexes


# ---------------------------------------------------------------- data + scoring
def h3_center(cell):
    lat, lng = h3.cell_to_latlng(cell) if hasattr(h3, "cell_to_latlng") else h3.h3_to_geo(cell)
    return round(lat, 5), round(lng, 5)


def load_dataset(city, res):
    path = DATA_DIR / f"{city}-r{res}.json.gz"
    return json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))


def lead_dept(attr):
    """Same rule as getLeadDept() in the map: largest pillar share wins."""
    if attr["exp"] >= attr["sens"] and attr["exp"] >= attr["adap"]:
        return "climate"
    if attr["sens"] >= attr["exp"] and attr["sens"] >= attr["adap"]:
        return "svi"
    return "morph"


def estimate_hex_budget(m, dept, res):
    """Python port of estimateHexBudget() from the map."""
    area = 0.25 if res == 9 else 1.0
    temp = m.get("summer_max_c", 34.0)
    nights = m.get("tropical_nights", 15)
    svi = m.get("svi_percentile", 50)
    canopy = m.get("tree_canopy_pct", 20)
    imperv = m.get("impervious_pct", 55)
    fire = round((12000 + nights * 650 + max(0, temp - 32) * 2800) * (1.25 if dept == "climate" else 0.85))
    health = round((8000 + svi * 380) * area * (1.3 if dept == "svi" else 0.9))
    trees = round(max(0, 30 - canopy) * 12 * area)
    works = round((trees * 650 + max(0, imperv - 40) * 2400 * area) * (1.2 if dept == "morph" else 1.0))
    return {"fire": fire, "health": health, "works": works, "trees": trees,
            "emergency": fire + health, "capital": works, "total": fire + health + works}


def score_dataset(dataset, weights, res):
    w_exp, w_sens, w_adap = weights
    tot = w_exp + w_sens + w_adap
    if tot <= 0:
        raise ValueError("At least one weight must be > 0.")
    w_exp, w_sens, w_adap = w_exp / tot, w_sens / tot, w_adap / tot
    rows = []
    for c in dataset["cells"]:
        s, m = c["scores"], c.get("metrics", {})
        ce, cs, ca = w_exp * s["exposure"], w_sens * s["sensitivity"], w_adap * s["adaptive_deficit"]
        hvi = ce + cs + ca
        den = hvi if hvi > 1e-9 else 1.0
        attr = {"exp": round(ce / den * 100, 1), "sens": round(cs / den * 100, 1), "adap": round(ca / den * 100, 1)}
        dept = lead_dept(attr)
        lat, lng = h3_center(c["h3"])
        rows.append({"h3": c["h3"], "lat": lat, "lng": lng, "hvi": hvi, "attr": attr, "dept": dept,
                     "metrics": m, "scores": s, "budget": estimate_hex_budget(m, dept, res)})
    rows.sort(key=lambda r: r["hvi"], reverse=True)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


# ---------------------------------------------------------------- department playbooks
def playbook_for(dept, row):
    m = row["metrics"]
    temp, nights = m.get("summer_max_c", 34.0), m.get("tropical_nights", 15)
    svi, canopy, imperv = m.get("svi_percentile", 50), m.get("tree_canopy_pct", 20), m.get("impervious_pct", 55)
    emerg, longterm = [], []
    if dept == "climate":
        if row["dept"] == "climate" or temp >= 35.0:
            emerg.append(f"<b>Fire/EMS dispatch:</b> pre-stage mobile cooling buses and EMS heat-stroke units before 1:00 PM (peak {temp} &deg;C, {nights} tropical nights/yr).")
        else:
            emerg.append(f"<b>Emergency management:</b> keep the nearest cooling center open past 9:00 PM ({nights} tropical nights/yr).")
        emerg.append("<b>Cooling centers:</b> extend hours during heat advisories and publish locations by SMS.")
        longterm.append("<b>Permanent resilience hubs:</b> co-locate solar and battery-backed cooling centers with fire stations or libraries.")
    elif dept == "svi":
        emerg.append(f"<b>Wellness checks:</b> door-to-door checks for seniors and medical-baseline households (SVI {svi}%), with free transit to cooling hubs.")
        if svi >= 60:
            emerg.append("<b>Utility aid:</b> run LIHEAP cooling-bill outreach (211) to prevent AC shutoffs.")
        else:
            emerg.append("<b>Public alerts:</b> send multilingual SMS heat advisories and coordinate with local clinics and shelters.")
        if svi >= 65 or row.get("rank", 99) <= 5:
            longterm.append(f"<b>Equity capital priority:</b> flag this hexagon for Justice40 / municipal equity grants (SVI {svi}%).")
        else:
            longterm.append("<b>Preventive resilience:</b> add cool-surface requirements to permits and redevelopment plans.")
    else:
        emerg.append(f"<b>Hydration and shade:</b> deploy pop-up shade canopies, water stations and misting zones at exposed bus stops ({imperv}% impervious).")
        if canopy < 20:
            emerg.append(f"<b>Water supply:</b> check hydrant and public fountain availability; canopy is only {canopy}%.")
        longterm.append(f"<b>Urban forestry:</b> raise street-tree canopy from {canopy}% toward 30% along residential corridors and school walksheds.")
        if imperv >= 55:
            longterm.append(f"<b>Cool surfaces and permeability:</b> retrofit dark roofs and replace {imperv}% impervious lots with permeable paving and bioswales.")
    return emerg, longterm


def fmt_usd(v):
    if v >= 1_000_000:
        return f"${v / 1_000_000:.2f}M"
    if v >= 1_000:
        return f"${round(v / 1_000):,}k"
    return f"${round(v):,}"


def dept_cost(dept, b):
    return {"climate": b["fire"], "svi": b["health"], "morph": b["works"]}[dept]


# ---------------------------------------------------------------- build a department brief
def build_brief(rows, official_key, top_n):
    dept = OFFICIALS[official_key]["dept_key"]
    lead = [r for r in rows[:SCAN_WINDOW] if r["dept"] == dept][:top_n]
    fallback = False
    if not lead:
        pillar = {"climate": "exp", "svi": "sens", "morph": "adap"}[dept]
        lead = sorted(rows[:SCAN_WINDOW], key=lambda r: r["attr"][pillar], reverse=True)[:3]
        fallback = True
    return {"official": official_key, "dept": dept, "rows": lead, "fallback": fallback}


# ---------------------------------------------------------------- PDF
def render_pdf(brief, ctx, path):
    off = OFFICIALS[brief["official"]]
    accent = colors.Color(*off["rgb"])
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=17, textColor=accent, alignment=0, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, textColor=colors.HexColor("#1f2937"), spaceBefore=8, spaceAfter=4)
    body = ParagraphStyle("body", parent=ss["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("small", parent=body, fontSize=7.5, leading=9.5, textColor=colors.HexColor("#4b5563"))
    cell = ParagraphStyle("cell", parent=body, fontSize=7.5, leading=9)

    rows = brief["rows"]
    dept = brief["dept"]
    dept_total = sum(dept_cost(dept, r["budget"]) for r in rows)
    w = ctx["weights"]
    story = [
        Paragraph(f"HVI Department Brief: {off['dept_name']}", h1),
        Paragraph(
            f"<b>To:</b> {off['name']}, {off['title']} &lt;{off['email']}&gt;<br/>"
            f"<b>Area:</b> {ctx['city_label']} (H3 resolution {ctx['res']}) &nbsp; "
            f"<b>Scenario:</b> {xml_escape(str(ctx['scenario']))} "
            f"({'normalized weights, %: ' if ctx.get('weights_normalized') else ''}"
            f"exposure {w[0]:g} / sensitivity {w[1]:g} / adaptive {w[2]:g})<br/>"
            f"<b>Generated:</b> {ctx['generated']} &nbsp; <b>Requested via Kiro:</b> &ldquo;{xml_escape(str(ctx['query']))}&rdquo;", body),
        Spacer(1, 6),
    ]
    for warning in ctx.get("warnings", []):  # policy warnings, for example the SVI floor
        story.append(Paragraph(f"<font color='#b91c1c'><b>Policy warning:</b> {xml_escape(str(warning))}</font>", body))
    if ctx.get("warnings"):
        story.append(Spacer(1, 6))
    kpi = [["Hexagons assigned", "Highest HVI", "Est. cost for this department", "Citywide rank of #1 hex"],
           [str(len(rows)), f"{rows[0]['hvi']:.3f}", fmt_usd(dept_total), f"#{rows[0]['rank']} of {ctx['n_cells']}"]]
    t = Table(kpi, colWidths=[1.9 * inch] * 4)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, 0), 8), ("FONTSIZE", (0, 1), (-1, 1), 13),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.grey), ("TOPPADDING", (0, 1), (-1, 1), 6), ("BOTTOMPADDING", (0, 1), (-1, 1), 6)]))
    story += [t]
    if brief["fallback"]:
        story += [Spacer(1, 4), Paragraph(
            f"<i>No top-ranked hexagon is led by {off['dept_name']} under these weights. "
            f"Showing the 3 hexagons in the top {SCAN_WINDOW} with the highest share of this department's pillar.</i>", small)]

    story += [Paragraph("1. Priority hexagons", h2)]
    hdr = ["Rank", "&Delta; vs balanced", "H3 cell", "Lat, Lng", "HVI", "Exp/Sens/Adap %", "Peak &deg;C",
           "Trop. nights", "SVI pctl", "Canopy %", "Imperv. %", "Dept. est. cost"]
    data = [[Paragraph(f"<b>{h}</b>", cell) for h in hdr]]
    for r in rows:
        m, a = r["metrics"], r["attr"]
        d = r["rank_delta"]
        data.append([str(r["rank"]), (f"+{d}" if d > 0 else str(d)) if d else "-", r["h3"], f"{r['lat']}, {r['lng']}",
                     f"{r['hvi']:.3f}", f"{a['exp']:.0f}/{a['sens']:.0f}/{a['adap']:.0f}", m.get("summer_max_c", "-"),
                     m.get("tropical_nights", "-"), m.get("svi_percentile", "-"), m.get("tree_canopy_pct", "-"),
                     m.get("impervious_pct", "-"), fmt_usd(dept_cost(dept, r["budget"]))])
    t = Table(data, repeatRows=1, colWidths=[x * inch for x in (0.5, 0.7, 1.15, 1.2, 0.5, 1.0, 0.5, 0.55, 0.5, 0.6, 0.6, 0.8)])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")), ("FONTSIZE", (0, 1), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story += [t]

    top = rows[0]
    emerg, longterm = playbook_for(dept, top)
    extra = f" Estimated trees to plant across these hexagons: {sum(r['budget']['trees'] for r in rows):,}." if dept == "morph" else ""
    story += [Paragraph(f"2. Action playbook for rank #{top['rank']} ({top['h3']})", h2),
              Paragraph(f"Department cost estimate across assigned hexagons: <b>{fmt_usd(dept_total)}</b>.{extra}", body),
              ]
    sop = brief.get("playbook")
    if sop:  # retrieval-based playbook from EU / WHO Europe SOP passages (local_app/rag), with citations
        titles = (("officials", "A. Emergency heatwave response: for city officials"),
                  ("residents", "B. Emergency heatwave response: for residents"),
                  ("longterm", "C. Long-term equity and capital planning (1-5 years)"))
        for key, title in titles:
            acts = sop["sections"].get(key, [])
            if not acts:
                continue
            story.append(Paragraph(f"<b>{title}</b>", body))
            story += [Paragraph(f"&bull; <b>{xml_escape(a['label'])}:</b> {xml_escape(a['text'])} "
                                f"<font color='#6b7280'>[{xml_escape(', '.join(a['sources']))}]</font>", body) for a in acts]
            story.append(Spacer(1, 3))
        refs = "; ".join(f"[{xml_escape(sid)}] {xml_escape(m['publisher'])} ({m['year']}). {xml_escape(m['title'])}"
                         for sid, m in sop["sources"].items())
        story.append(Paragraph(f"<b>SOP sources</b> (actions are paraphrased from these; check the originals before operational use): {refs}", small))
    else:
        story.append(Paragraph("<b>Emergency actions (this heat event)</b>", body))
        story += [Paragraph(f"&bull; {x}", body) for x in emerg]
        story += [Spacer(1, 3), Paragraph("<b>Long-term actions (1-5 years)</b>", body)]
        story += [Paragraph(f"&bull; {x}", body) for x in longterm]
    story += [Spacer(1, 8), Paragraph(
        f"Data: {', '.join(ctx['sources'])}. Planning-level estimates scaled by H3 area (Res 8 ~0.74 km&sup2;, Res 9 ~0.105 km&sup2;); "
        "$650 per street tree installed toward 30% canopy. Figures are for prioritization, not procurement. "
        "Sample data in this notebook is synthetic.", small)]

    SimpleDocTemplate(str(path), pagesize=landscape(letter), leftMargin=36, rightMargin=36, topMargin=30, bottomMargin=30,
                      title=f"HVI brief - {off['dept_name']}", author="Frankenstein HVI / Kiro").build(story)


# ---------------------------------------------------------------- email
def build_email(brief, ctx, pdf_path):
    off = OFFICIALS[brief["official"]]
    msg = EmailMessage()
    msg["From"], msg["To"] = SENDER, off["email"]
    msg["Subject"] = f"[HVI] {off['dept_name']} brief: {ctx['city_label']} ({ctx['scenario']})"
    top = brief["rows"][0]
    msg.set_content(
        f"Dear {off['name']},\n\n"
        f"Attached is the Heat Vulnerability brief for {ctx['city_label']} covering {len(brief['rows'])} hexagon(s) "
        f"assigned to {off['dept_name']}. Highest priority: {top['h3']} (citywide rank #{top['rank']}, HVI {top['hvi']:.3f}).\n"
        f"Scenario: {ctx['scenario']} (exposure {ctx['weights'][0]:g} / sensitivity {ctx['weights'][1]:g} / adaptive {ctx['weights'][2]:g}).\n\n"
        "Regards,\nFrankenstein HVI (sent via Kiro)\n")
    msg.add_attachment(Path(pdf_path).read_bytes(), maintype="application", subtype="pdf", filename=Path(pdf_path).name)
    return msg


# ---------------------------------------------------------------- mock mail API server (simulation)
# A tiny HTTP service inside the notebook. It accepts messages for the mock official addresses only,
# keeps them in memory and writes each attachment to /content/kiro_outbox/mailboxes/<address>/.
#   POST /api/send               JSON {from, to, subject, body, attachments:[{filename, content_b64}]}
#   GET  /api/mailboxes          message count per address
#   GET  /api/mailbox/<address>  messages in one mailbox
MAILBOXES = {o["email"]: [] for o in OFFICIALS.values()}
_MOCK_SERVER = {"httpd": None, "url": None}
_MAX_BODY = 10 * 1024 * 1024


class MockMailHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep notebook output quiet
        pass

    def _json(self, code, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/api/send":
            return self._json(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length", 0))
        if n <= 0 or n > _MAX_BODY:
            return self._json(413, {"error": "body missing or too large"})
        try:
            body = json.loads(self.rfile.read(n))
            to = body["to"]
            atts = body.get("attachments", [])
            files = [(Path(a["filename"]).name, base64.b64decode(a["content_b64"])) for a in atts]
        except (ValueError, KeyError, TypeError):
            return self._json(400, {"error": "invalid message"})
        if to not in MAILBOXES:
            return self._json(400, {"error": f"unknown mailbox {to}"})
        box_dir = OUTBOX / "mailboxes" / to
        box_dir.mkdir(parents=True, exist_ok=True)
        saved = []
        for name, data in files:
            (box_dir / name).write_bytes(data)
            saved.append(name)
        msg_id = f"msg-{sum(len(v) for v in MAILBOXES.values()) + 1:04d}"
        MAILBOXES[to].append({"id": msg_id, "from": body.get("from", ""), "subject": body.get("subject", ""),
                              "body": body.get("body", ""), "attachments": saved,
                              "received_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")})
        self._json(202, {"id": msg_id, "mailbox": to, "attachments": saved})

    def do_GET(self):
        if self.path == "/api/mailboxes":
            return self._json(200, {k: len(v) for k, v in MAILBOXES.items()})
        if self.path.startswith("/api/mailbox/"):
            addr = self.path[len("/api/mailbox/"):]
            if addr in MAILBOXES:
                return self._json(200, MAILBOXES[addr])
        self._json(404, {"error": "not found"})


def start_mock_mail_server():
    """Start the mock mail API on localhost (once). Returns its base URL."""
    if _MOCK_SERVER["httpd"] is None:
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), MockMailHandler)  # port 0 = any free port
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        _MOCK_SERVER.update(httpd=httpd, url=f"http://127.0.0.1:{httpd.server_address[1]}")
    return _MOCK_SERVER["url"]


def _post_json(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())


def show_mailboxes():
    """Print every mock mailbox with its messages and attachment paths."""
    base = start_mock_mail_server()
    with urllib.request.urlopen(f"{base}/api/mailboxes", timeout=15) as r:
        counts = json.loads(r.read())
    for addr, n in counts.items():
        print(f"\n[{addr}]  {n} message(s)")
        with urllib.request.urlopen(f"{base}/api/mailbox/{addr}", timeout=15) as r:
            for m in json.loads(r.read()):
                print(f"  {m['id']}  {m['received_utc']} UTC  {m['subject']}")
                for a in m["attachments"]:
                    print(f"      attachment: {OUTBOX / 'mailboxes' / addr / a}")


def deliver(msg, stem):
    (OUTBOX / f"{stem}.eml").write_bytes(bytes(msg))  # always keep a copy of the raw message
    if DELIVERY_MODE == "dry_run":
        return "dry-run (saved .eml)"
    if DELIVERY_MODE == "mock_api":
        att = next(msg.iter_attachments())
        payload = {"from": msg["From"], "to": msg["To"], "subject": msg["Subject"],
                   "body": msg.get_body(("plain",)).get_content(),
                   "attachments": [{"filename": att.get_filename(),
                                    "content_b64": base64.b64encode(att.get_content()).decode("ascii")}]}
        try:
            res = _post_json(start_mock_mail_server() + "/api/send", payload)
        except Exception as exc:  # report, do not crash the whole run
            return f"mock API error: {exc}"
        return f"delivered to mock mailbox ({res['id']})"
    host = os.environ.get("SMTP_HOST")
    if DELIVERY_MODE != "smtp" or not host:
        return "not sent: set DELIVERY_MODE='smtp' and SMTP_HOST"
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=30) as s:
        s.starttls()
        if os.environ.get("SMTP_USER"):
            s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASS", ""))
        s.send_message(msg)
    return "sent via SMTP"


# ---------------------------------------------------------------- Kiro query parser
def parse_query(text, index_meta):
    q = text.lower()
    cities = index_meta["cities"]
    city = next((s for s, c in cities.items() if s in q or c["label"].split(",")[0].lower() in q), next(iter(cities)))
    avail = cities[city]["resolutions"]
    m = re.search(r"\b(?:res(?:olution)?\s*|r)(\d{1,2})\b", q)
    res = int(m.group(1)) if m and int(m.group(1)) in avail else avail[0]

    weights, scenario = WEIGHT_PRESETS["balanced"], "balanced"
    named = {k: re.search(rf"{k}\w*\s*[:=]?\s*(\d+(?:\.\d+)?)", q) for k in ("exposure", "sensitivity", "adaptive")}
    slash = re.search(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", q)
    if all(named.values()):
        weights, scenario = tuple(float(named[k].group(1)) for k in ("exposure", "sensitivity", "adaptive")), "custom"
    elif slash:
        weights, scenario = tuple(float(g) for g in slash.groups()), "custom"
    else:
        for name, w in WEIGHT_PRESETS.items():
            if name in q or (name == "heatwave" and "heat wave" in q):
                weights, scenario = w, name
                break

    m = re.search(r"top\s*(\d+)", q)
    top_n = max(1, min(int(m.group(1)), 25)) if m else 10

    to = []
    if re.search(r"\bfire\b|\bems\b", q):
        to.append("fire")
    if re.search(r"water|public works|forestry", q):
        to.append("water")
    if re.search(r"medical|health|hospital", q):
        to.append("medical")
    if re.search(r"\ball\b|everyone|every official", q):
        to = list(OFFICIALS)
    return {"city": city, "res": res, "weights": weights, "scenario": scenario, "top_n": top_n, "to": to}


def kiro_query(text):
    """Plain-English request -> scored data -> one PDF brief per city official -> email (or dry-run)."""
    index_meta = json.loads((DATA_DIR / "index.json").read_text(encoding="utf-8"))
    return run_briefs(parse_query(text, index_meta), text)


def validate_request(p, index_meta):
    """Check a structured request (for example from the map button). Raises ValueError on bad input."""
    cities = index_meta["cities"]
    if p.get("city") not in cities:
        raise ValueError("unknown city")
    if p.get("res") not in cities[p["city"]]["resolutions"]:
        raise ValueError("unknown resolution")
    w = p.get("weights")
    if not (isinstance(w, (list, tuple)) and len(w) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                                                                   and math.isfinite(x) and 0 <= x <= 100 for x in w)):
        raise ValueError("weights must be three numbers between 0 and 100")
    if sum(w) <= 0:
        raise ValueError("at least one weight must be above 0")
    n = p.get("top_n")
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 25:
        raise ValueError("top_n must be an integer from 1 to 25")
    to = p.get("to", [])
    if not isinstance(to, list) or any(t not in OFFICIALS for t in to):
        raise ValueError("unknown official")
    return {"city": p["city"], "res": p["res"], "weights": tuple(float(x) for x in w),
            "scenario": p.get("scenario", "custom"), "top_n": n, "to": list(dict.fromkeys(to))}


def run_briefs(p, text):
    """Score, build one PDF per official and deliver. p is a parsed/validated request dict."""
    index_meta = json.loads((DATA_DIR / "index.json").read_text(encoding="utf-8"))
    dataset = load_dataset(p["city"], p["res"])
    rows = score_dataset(dataset, p["weights"], p["res"])
    base = {r["h3"]: r["rank"] for r in score_dataset(dataset, WEIGHT_PRESETS["balanced"], p["res"])}
    for r in rows:
        r["rank_delta"] = base[r["h3"]] - r["rank"]

    recipients = p["to"] or [DEPT_TO_OFFICIAL[d] for d in dict.fromkeys(r["dept"] for r in rows[:p["top_n"]])]
    ctx = {"city_label": index_meta["cities"][p["city"]]["label"], "res": p["res"], "weights": p["weights"],
           "scenario": p["scenario"], "query": text.strip(), "n_cells": len(rows),
           "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "sources": dataset.get("provenance", {}).get("sources", ["ECMWF ERA5-Land", "OpenStreetMap", "Eurostat EU-SILC deprivation (synthetic proxy)"])}
    OUTBOX.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")[:-3]
    print(f"Kiro parsed: city={p['city']} res={p['res']} scenario={p['scenario']} weights={p['weights']} top_n={p['top_n']} to={recipients}")

    results = []
    for key in recipients:
        brief = build_brief(rows, key, p["top_n"])
        if PLAYBOOK_BUILDER is not None and is_eu_city(index_meta, p["city"]):
            brief["playbook"] = PLAYBOOK_BUILDER(brief)
        stem = f"hvi_{p['city']}_r{p['res']}_{key}_{stamp}"
        pdf_path = OUTBOX / f"{stem}.pdf"
        render_pdf(brief, ctx, pdf_path)
        status = deliver(build_email(brief, ctx, pdf_path), stem)
        results.append({"dept": key, "to": OFFICIALS[key]["email"], "hexagons": len(brief["rows"]),
                        "pdf_path": str(pdf_path), "status": status})
    for r in results:
        print(f"  {r['dept']:8s} -> {r['to']:38s} {r['hexagons']:2d} hex  {r['status']}  {r['pdf_path']}")
    return results
