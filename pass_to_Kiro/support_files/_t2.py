import json, sys, types, tempfile, os
from unittest.mock import MagicMock
# Stub test: replaces h3, reportlab and pandas with fakes, so it checks logic only (not PDF rendering).
# Use _real_test.py when the real libraries are installed.
h3 = types.ModuleType("h3")
def _ll(c):
    n = int(c, 16) % 10007
    return (39.2 + n % 100 / 500.0, -76.7 + (n // 100) / 500.0)
h3.latlng_to_cell = lambda lat, lng, res: "%x" % (8000000 + res)
h3.cell_to_latlng = _ll
h3.grid_disk = lambda c, k: ["%x" % (0x88000000 + i * 7 + k) for i in range(3 * k * (k + 1) + 1)]
sys.modules["h3"] = h3
for m in ["pandas", "reportlab", "reportlab.lib", "reportlab.lib.colors", "reportlab.lib.pagesizes",
          "reportlab.lib.styles", "reportlab.lib.units", "reportlab.platypus"]:
    sys.modules[m] = MagicMock()
tmp = tempfile.mkdtemp().replace("\\", "/")
nb = json.load(open("frankenstein_hvi_colab_direct_3d-v4.ipynb", encoding="utf-8"))
exec("".join(nb["cells"][3]["source"]).replace("/content", tmp), globals())
new = open("_kiro_cell.py", encoding="utf-8").read().replace("/content", tmp).replace("import reportlab  # noqa: F401", "pass")
new = new.split("# Example:")[0]
exec(new, globals())
def fake_pdf(b, c, p):
    open(p, "wb").write(b"%PDF-1.4 fake")
render_pdf = fake_pdf
c5 = "".join(nb["cells"][5]["source"]).replace("/content", tmp).split("balanced = ")[0].replace("display(", "print(")
exec(c5, globals())
ref = [r["h3"] for r in score_cells_from_array(cells_array, 0.8, 0.1, 0.1)[:5]]
mine = [r["h3"] for r in score_dataset(load_dataset("baltimore", 8), (80, 10, 10), 8)[:5]]
print("MATCH top5:", ref == mine)
kiro_query("Send heatwave brief for Baltimore res 8, top 10, to fire, water and medical officials")
kiro_query("Notify medical: exposure 20 sensitivity 70 adaptive 10 in Richmond")
kiro_query("Brief everyone, balanced, top 5, baltimore r9")
kiro_query("heat brief 60/30/10")
import email, email.policy
f = [x for x in os.listdir(tmp + "/kiro_outbox") if x.endswith(".eml")][0]
msg = email.message_from_bytes(open(tmp + "/kiro_outbox/" + f, "rb").read(), policy=email.policy.default)
print(msg["To"], msg["Subject"], [a.get_filename() for a in msg.iter_attachments()])
rows = score_dataset(load_dataset("baltimore", 8), (34, 33, 33), 8)
for d in ("climate", "svi", "morph"):
    print(d, [len(x) for x in playbook_for(d, dict(rows[0], rank=1))])
