# Appends the Section 5 markdown + code cells (from _kiro_cell.py) to the notebook.
# Refuses to run twice. Back up the notebook before use.
import json, uuid
NB = "frankenstein_hvi_colab_direct_3d-v4.ipynb"
raw = open(NB, encoding="utf-8").read()
nb = json.loads(raw)
assert not any("Kiro Query" in "".join(c["source"]) for c in nb["cells"]), "already added"
indent = 1 if raw.startswith('{\n "') else 2
code = open("_kiro_cell.py", encoding="utf-8").read()
md = """## 5. Kiro Query: Department PDF Briefs to City Officials (Fire / Water / Medical)

Run the cell below to turn the HVI results into one PDF brief per city official and email it.

* `kiro_query("...")` reads a plain-English request: city, `res 8`/`res 9`, weights (`heatwave`, `equity`, `balanced`, `exposure 60 sensitivity 30 adaptive 10`, or `60/30/10`), `top N`, and recipients (`fire`, `water`, `medical`, `all`). With no recipient named, each department that leads a top hexagon is notified.
* The 3D map runs in the browser, so Python cannot read its sliders. Copy the slider values into the query. The same formulas give the same ranking.
* Officials use mock `@mock-city.example` addresses. `DRY_RUN = True` saves each PDF and `.eml` in `/content/kiro_outbox/` and sends nothing. To send, set `DRY_RUN = False` and the `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` environment variables.
* Requires the Section 2 cell (data files). Design notes are in `IMPLEMENTATION.md`."""
def src(t):
    lines = t.split("\n")
    return [l + "\n" for l in lines[:-1]] + ([lines[-1]] if lines[-1] else [])
cells = [
    {"cell_type": "markdown", "id": uuid.uuid4().hex[:8], "metadata": {}, "source": src(md)},
    {"cell_type": "code", "execution_count": None, "id": uuid.uuid4().hex[:8], "metadata": {}, "outputs": [], "source": src(code.rstrip("\n"))},
]
nb["cells"].extend(cells)
open(NB, "w", encoding="utf-8", newline="\n").write(json.dumps(nb, indent=indent, ensure_ascii=False) + "\n")
print("cells:", len(nb["cells"]), "indent", indent)
