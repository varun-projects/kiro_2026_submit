# Replaces the Section 5 markdown + code cells in the notebook with the current support_files/_kiro_cell.py.
# Run from the pass_to_Kiro folder: python support_files\_update_nb.py
import json
NB = "frankenstein_hvi_colab_direct_3d-v4.ipynb"
raw = open(NB, encoding="utf-8").read()
nb = json.loads(raw)
indent = 1 if raw.startswith('{\n "') else 2
md = """## 5. Kiro Query: Department PDF Briefs to City Officials (Fire / Water / Medical)

Run the cell below to turn the HVI results into one PDF brief per city official and deliver it to a simulated mailbox.

* `kiro_query("...")` reads a plain-English request: city, `res 8`/`res 9`, weights (`heatwave`, `equity`, `balanced`, `exposure 60 sensitivity 30 adaptive 10`, or `60/30/10`), `top N`, and recipients (`fire`, `water`, `medical`, `all`). With no recipient named, each department that leads a top hexagon is notified.
* The 3D map runs in the browser, so Python cannot read its sliders. Copy the slider values into the query. The same formulas give the same ranking.
* **Mock mail API:** the cell starts a small mail server on localhost (`DELIVERY_MODE = "mock_api"`). It only accepts the three mock `@mock-city.example` addresses. Call `show_mailboxes()` to open the inboxes. PDFs are stored in `/content/kiro_outbox/mailboxes/<address>/`.
* Other modes: `"dry_run"` saves the PDF and `.eml` only. `"smtp"` sends real email and needs `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` environment variables.
* Requires the Section 2 cell (data files). Design notes are in `IMPLEMENTATION.md`."""
def src(t):
    lines = t.split("\n")
    return [l + "\n" for l in lines[:-1]] + ([lines[-1]] if lines[-1] else [])
code = open("support_files/_kiro_cell.py", encoding="utf-8").read().rstrip("\n")
assert nb["cells"][-1]["cell_type"] == "code" and "kiro_query" in "".join(nb["cells"][-1]["source"])
assert nb["cells"][-2]["cell_type"] == "markdown" and "Kiro Query" in "".join(nb["cells"][-2]["source"])
nb["cells"][-2]["source"] = src(md)
nb["cells"][-1]["source"] = src(code)
open(NB, "w", encoding="utf-8", newline="\n").write(json.dumps(nb, indent=indent, ensure_ascii=False) + "\n")
print("updated; cells:", len(nb["cells"]))
