"""Builds the slide figures from the project's own data and code (no matplotlib needed: PIL + PyMuPDF).
Run: python make_figures.py      Output: figures/*.png
Data: local_app/data/sample (synthetic, production schema). Scoring: local_app/generated/kiro_core.py."""
import gzip
import json
import math
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "figures"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / "local_app" / "generated"))
import kiro_core as core  # noqa: E402

DEPT_RGB = {"climate": (220, 38, 38), "svi": (217, 119, 6), "morph": (22, 163, 74)}
DEPT_LABEL = {"climate": "Fire & Emergency", "svi": "Health & Medical", "morph": "Water & Public Works"}
BG, FG, MUTED = (255, 255, 255), (17, 24, 39), (107, 114, 128)


def font(size, bold=False):
    for name in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def ramp(t):
    """Yellow -> orange -> dark red, t in [0, 1]."""
    stops = [(0.0, (255, 245, 190)), (0.5, (245, 130, 50)), (1.0, (130, 10, 20))]
    t = max(0.0, min(1.0, t))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            u = (t - t0) / (t1 - t0)
            return tuple(int(a + (b - a) * u) for a, b in zip(c0, c1))
    return stops[-1][1]


def load(city, res=8):
    p = core.DATA_DIR / f"{city}-r{res}.json.gz"
    return json.loads(gzip.decompress(p.read_bytes()))


def boundary(cell):
    h3 = core.h3
    pts = h3.cell_to_boundary(cell) if hasattr(h3, "cell_to_boundary") else h3.h3_to_geo_boundary(cell)
    return [(lng, lat) for lat, lng in pts]


class Projector:
    def __init__(self, cells, box):
        pts = [p for c in cells for p in boundary(c)]
        self.lng0, self.lng1 = min(p[0] for p in pts), max(p[0] for p in pts)
        self.lat0, self.lat1 = min(p[1] for p in pts), max(p[1] for p in pts)
        self.k = math.cos(math.radians((self.lat0 + self.lat1) / 2))
        x0, y0, x1, y1 = box
        sx = (x1 - x0) / ((self.lng1 - self.lng0) * self.k)
        sy = (y1 - y0) / (self.lat1 - self.lat0)
        self.s = min(sx, sy)
        w = (self.lng1 - self.lng0) * self.k * self.s
        h = (self.lat1 - self.lat0) * self.s
        self.ox, self.oy = x0 + ((x1 - x0) - w) / 2, y0 + ((y1 - y0) - h) / 2

    def __call__(self, lng, lat):
        return (self.ox + (lng - self.lng0) * self.k * self.s, self.oy + (self.lat1 - lat) * self.s)


def draw_hexes(d, proj, cells, colour_of, outline=(255, 255, 255)):
    for c in cells:
        d.polygon([proj(*p) for p in boundary(c)], fill=colour_of(c), outline=outline)


def colourbar(d, x, y, w, h, lo, hi, label):
    for i in range(w):
        d.line([(x + i, y), (x + i, y + h)], fill=ramp(i / (w - 1)))
    d.rectangle([x, y, x + w, y + h], outline=MUTED)
    f = font(18)
    d.text((x, y + h + 6), f"{lo:.2f}", fill=FG, font=f)
    d.text((x + w, y + h + 6), f"{hi:.2f}", fill=FG, font=f, anchor="ra")
    d.text((x + w / 2, y - 8), label, fill=FG, font=font(18, True), anchor="md")


# ---------------------------------------------------------------- 1. three pillars side by side
def fig_pillars(city="paris"):
    ds = load(city)
    cells = ds["cells"]
    W, H, pad = 1800, 700, 30
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    titles = [("exposure", "Climate Exposure", "heat: peak temperature, tropical nights"),
              ("sensitivity", "Social Vulnerability", "who is at risk: SVI percentile"),
              ("adaptive_deficit", "Urban Morphology", "low canopy, high impervious cover")]
    pw = (W - 4 * pad) // 3
    for i, (key, title, sub) in enumerate(titles):
        x0 = pad + i * (pw + pad)
        d.text((x0 + pw / 2, 30), title, fill=FG, font=font(30, True), anchor="mt")
        d.text((x0 + pw / 2, 70), sub, fill=MUTED, font=font(20), anchor="mt")
        proj = Projector([c["h3"] for c in cells], (x0, 110, x0 + pw, H - 90))
        vals = {c["h3"]: c["scores"][key] for c in cells}
        lo, hi = min(vals.values()), max(vals.values())
        draw_hexes(d, proj, vals, lambda h: ramp((vals[h] - lo) / (hi - lo or 1)))
        colourbar(d, x0 + pw / 2 - 150, H - 55, 300, 16, lo, hi, "")
    img.save(OUT / "fig_pillars.png")


# ---------------------------------------------------------------- 2. same city, two policy settings
def fig_weights_compare(city="paris"):
    ds = load(city)
    W, H, pad = 1800, 820, 40
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    panels = [((34, 33, 33), "Balanced 34 / 33 / 33"), ((80, 10, 10), "Heatwave 80 / 10 / 10"), ((10, 80, 10), "Equity 10 / 80 / 10")]
    pw = (W - 4 * pad) // 3
    for i, (w, title) in enumerate(panels):
        rows = core.score_dataset(ds, w, 8)
        top = {r["h3"] for r in rows[:10]}
        vals = {r["h3"]: r["hvi"] for r in rows}
        lo, hi = min(vals.values()), max(vals.values())
        x0 = pad + i * (pw + pad)
        d.text((x0 + pw / 2, 28), title, fill=FG, font=font(30, True), anchor="mt")
        d.text((x0 + pw / 2, 68), "exposure / SVI / morphology weights", fill=MUTED, font=font(19), anchor="mt")
        proj = Projector(list(vals), (x0, 105, x0 + pw, H - 135))
        draw_hexes(d, proj, vals, lambda h: ramp((vals[h] - lo) / (hi - lo or 1)))
        for h in top:  # outline the top 10 priority hexagons
            d.polygon([proj(*p) for p in boundary(h)], outline=(15, 23, 42), width=4)
        colourbar(d, x0 + pw / 2 - 150, H - 100, 300, 16, lo, hi, "")
    d.text((W / 2, H - 12), "Thick outline = top 10 priority hexagons. Same data, different policy weights.",
           fill=MUTED, font=font(20), anchor="mb")
    img.save(OUT / "fig_weights_compare.png")


# ---------------------------------------------------------------- 3. lead department routing map
def fig_departments(city="paris"):
    ds = load(city)
    W, H = 1500, 900
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    rows = core.score_dataset(ds, (34, 33, 33), 8)
    dept = {r["h3"]: r["dept"] for r in rows}
    rank = {r["h3"]: r["rank"] for r in rows}
    proj = Projector(list(dept), (40, 90, 1040, H - 40))
    d.text((40, 30), "Lead department per hexagon (largest pillar share), Paris, balanced weights",
           fill=FG, font=font(28, True))

    def colour(h):
        base = DEPT_RGB[dept[h]]
        fade = 0.6 if rank[h] > 30 else 0.0       # top 30 strong, the rest faded
        return tuple(int(c + (255 - c) * fade) for c in base)

    draw_hexes(d, proj, dept, colour)
    y = 160
    counts = {k: sum(1 for v in dept.values() if v == k) for k in DEPT_RGB}
    top10 = {k: sum(1 for r in rows[:10] if r["dept"] == k) for k in DEPT_RGB}
    for k in ("climate", "svi", "morph"):
        d.rectangle([1090, y, 1130, y + 40], fill=DEPT_RGB[k])
        d.text((1145, y + 2), DEPT_LABEL[k], fill=FG, font=font(26, True))
        d.text((1145, y + 34), f"{counts[k]} hexagons, {top10[k]} in the top 10", fill=MUTED, font=font(20))
        y += 110
    d.text((1090, y + 10), "Strong colour: top 30 hexagons", fill=MUTED, font=font(20))
    d.text((1090, y + 40), "Faded: lower priority", fill=MUTED, font=font(20))
    img.save(OUT / "fig_departments.png")


# ---------------------------------------------------------------- 4. how routing changes with the policy
def fig_routing_bars(city="paris", top_n=10):
    ds = load(city)
    presets = [("Balanced", (34, 33, 33)), ("Heatwave", (80, 10, 10)), ("Equity", (10, 80, 10)), ("Canopy", (15, 20, 65)),
               ("Policy example", (62, 33, 5))]
    W, H = 1500, 760
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W / 2, 30), f"Which department leads the top {top_n} hexagons? (Paris)", fill=FG, font=font(30, True), anchor="mt")
    x0, y0, x1, y1 = 120, 110, W - 60, H - 130
    d.line([(x0, y1), (x1, y1)], fill=MUTED, width=2)
    for v in range(0, top_n + 1, 2):
        y = y1 - (y1 - y0) * v / top_n
        d.line([(x0 - 8, y), (x1, y)], fill=(229, 231, 235))
        d.text((x0 - 14, y), str(v), fill=MUTED, font=font(18), anchor="rm")
    bw = (x1 - x0) / len(presets)
    for i, (name, w) in enumerate(presets):
        rows = core.score_dataset(ds, w, 8)[:top_n]
        base = y1
        for k in ("climate", "svi", "morph"):
            n = sum(1 for r in rows if r["dept"] == k)
            if n:
                h = (y1 - y0) * n / top_n
                d.rectangle([x0 + i * bw + 30, base - h, x0 + (i + 1) * bw - 30, base], fill=DEPT_RGB[k])
                d.text((x0 + (i + 0.5) * bw, base - h / 2), str(n), fill=(255, 255, 255), font=font(22, True), anchor="mm")
                base -= h
        d.text((x0 + (i + 0.5) * bw, y1 + 14), name, fill=FG, font=font(22, True), anchor="mt")
        d.text((x0 + (i + 0.5) * bw, y1 + 44), "/".join(str(x) for x in w), fill=MUTED, font=font(19), anchor="mt")
    lx = 200
    for k in ("climate", "svi", "morph"):
        d.rectangle([lx, H - 45, lx + 26, H - 19], fill=DEPT_RGB[k])
        d.text((lx + 36, H - 44), DEPT_LABEL[k], fill=FG, font=font(20))
        lx += 360
    img.save(OUT / "fig_routing_bars.png")


# ---------------------------------------------------------------- 5. rank shift vs baseline
def fig_rank_shift(city="paris"):
    ds = load(city)
    base = {r["h3"]: r["rank"] for r in core.score_dataset(ds, (34, 33, 33), 8)}
    rows = core.score_dataset(ds, (10, 80, 10), 8)[:12]
    W, H = 1500, 720
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W / 2, 28), "Equity run (10/80/10): rank change vs the balanced baseline", fill=FG, font=font(30, True), anchor="mt")
    d.text((W / 2, 70), "Top 12 hexagons. Positive = moved up the priority list (policy guardrail 2: audit the shift)",
           fill=MUTED, font=font(20), anchor="mt")
    deltas = [base[r["h3"]] - r["rank"] for r in rows]
    m = max(1, max(abs(x) for x in deltas))
    cx, y = 760, 120
    rowh = (H - 170) / len(rows)
    d.line([(cx, y - 5), (cx, y + rowh * len(rows))], fill=MUTED, width=2)
    for i, (r, dl) in enumerate(zip(rows, deltas)):
        yy = y + i * rowh
        d.text((40, yy + rowh / 2), f"#{r['rank']:>2}  {r['h3']}", fill=FG, font=font(20), anchor="lm")
        L = 600 * abs(dl) / m
        colour = (220, 38, 38) if dl > 0 else (37, 99, 235)
        if dl > 0:
            d.rectangle([cx, yy + 8, cx + L, yy + rowh - 8], fill=colour)
            d.text((cx + L + 10, yy + rowh / 2), f"+{dl}", fill=FG, font=font(20, True), anchor="lm")
        elif dl < 0:
            d.rectangle([cx - L, yy + 8, cx, yy + rowh - 8], fill=colour)
            d.text((cx - L - 10, yy + rowh / 2), str(dl), fill=FG, font=font(20, True), anchor="rm")
        else:
            d.text((cx + 10, yy + rowh / 2), "0", fill=FG, font=font(20, True), anchor="lm")
    img.save(OUT / "fig_rank_shift.png")


# ---------------------------------------------------------------- 6. three European cities, heat comparison
def fig_cities():
    W, H, pad = 1800, 720, 40
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    cities = [("paris", "Paris"), ("madrid", "Madrid"), ("athens", "Athens")]
    temps = {}
    for slug, _ in cities:
        temps[slug] = {c["h3"]: c["metrics"]["summer_max_c"] for c in load(slug)["cells"]}
    lo = min(min(v.values()) for v in temps.values())
    hi = max(max(v.values()) for v in temps.values())
    pw = (W - 4 * pad) // 3
    for i, (slug, label) in enumerate(cities):
        x0 = pad + i * (pw + pad)
        v = temps[slug]
        d.text((x0 + pw / 2, 28), label, fill=FG, font=font(32, True), anchor="mt")
        d.text((x0 + pw / 2, 72), f"peak summer max {min(v.values()):.1f} to {max(v.values()):.1f} °C", fill=MUTED, font=font(20), anchor="mt")
        proj = Projector(list(v), (x0, 110, x0 + pw, H - 100))
        draw_hexes(d, proj, v, lambda h: ramp((v[h] - lo) / (hi - lo)))
    for i in range(500):
        d.line([(W / 2 - 250 + i, H - 60), (W / 2 - 250 + i, H - 42)], fill=ramp(i / 499))
    d.text((W / 2 - 260, H - 51), f"{lo:.1f} °C", fill=FG, font=font(19), anchor="rm")
    d.text((W / 2 + 260, H - 51), f"{hi:.1f} °C", fill=FG, font=font(19), anchor="lm")
    d.text((W / 2, H - 14), "Shared colour scale. Synthetic sample data (production schema).", fill=MUTED, font=font(18), anchor="mb")
    img.save(OUT / "fig_cities.png")


# ---------------------------------------------------------------- 7. PDF brief previews (rendered from real outputs)
def fig_pdf_previews():
    import fitz
    sources = {
        "fig_pdf_fire.png": sorted((ROOT / "europe_edition" / "sample_outputs").glob("hvi_paris_r8_fire_*.pdf")),
        "fig_pdf_medical.png": sorted((ROOT / "europe_edition" / "sample_outputs").glob("hvi_athens_r8_medical_*.pdf")),
        "fig_pdf_water.png": sorted((ROOT / "europe_edition" / "sample_outputs").glob("hvi_paris_r8_water_*.pdf")),
    }
    for name, files in sources.items():
        if files:
            doc = fitz.open(str(files[-1]))
            doc[0].get_pixmap(dpi=110).save(str(OUT / name))
    briefs = sorted((ROOT / "local_app" / "outbox" / "briefs").glob("hvi_paris_r8_fire_*.pdf")) if (ROOT / "local_app" / "outbox" / "briefs").is_dir() else []
    if briefs:  # workflow version (normalized weights + policy warning)
        doc = fitz.open(str(briefs[-1]))
        doc[0].get_pixmap(dpi=110).save(str(OUT / "fig_pdf_workflow.png"))
    else:
        tmp = Path(__import__("tempfile").gettempdir()) / "wf_fire_paris.png"
        if tmp.is_file():
            shutil.copy(tmp, OUT / "fig_pdf_workflow.png")


if __name__ == "__main__":
    for f in (fig_pillars, fig_weights_compare, fig_departments, fig_routing_bars, fig_rank_shift, fig_cities, fig_pdf_previews):
        f()
        print("ok", f.__name__)
    print(sorted(p.name for p in OUT.glob("*.png")))
