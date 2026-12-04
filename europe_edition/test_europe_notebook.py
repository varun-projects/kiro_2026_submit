# Runs the Europe notebook's code cells locally (needs h3, reportlab; pandas is stubbed for display only).
# Run: python test_europe_notebook.py
import json, sys, types, tempfile, os
from pathlib import Path
tmp = tempfile.mkdtemp().replace("\\", "/")
captured = {}
ipy = types.ModuleType("IPython"); disp = types.ModuleType("IPython.display")
disp.HTML = lambda s: s
disp.display = lambda s: captured.__setitem__("html", s)
sys.modules["IPython"], sys.modules["IPython.display"] = ipy, disp
nb = json.load(open(Path(__file__).parent / "frankenstein_hvi_europe.ipynb", encoding="utf-8"))
code = lambda i: "".join(nb["cells"][i]["source"]).replace("/content", tmp)
exec(code(3), globals())
idx = json.loads(Path(tmp, "data/sample/index.json").read_text())
print("cities:", {k: v["label"] for k, v in idx["cities"].items()})
for slug in idx["cities"]:
    d = json.loads(__import__("gzip").decompress(Path(tmp, f"data/sample/{slug}-r8.json.gz").read_bytes()))
    t = [c["metrics"]["summer_max_c"] for c in d["cells"]]
    print(slug, "cells", len(t), "max temp range", min(t), max(t), "sources", d["provenance"]["sources"][-1])
exec(code(5).split("balanced = ")[0].replace("display(", "print("), globals())
exec(code(7), globals())
Path(__file__).parent.joinpath("hvi_map_europe.html").write_text(captured["html"], encoding="utf-8")
print("map html KB:", len(captured["html"]) // 1024)
exec(code(len(nb["cells"]) - 1), globals())
print("OUTBOX:", tmp + "/kiro_outbox")
kiro_query("Notify medical about equity in Athens, top 5")
kiro_query("heatwave brief for Madrid to fire")
