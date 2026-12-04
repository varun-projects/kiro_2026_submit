# ONE-TIME helper: copies code out of the Europe notebook into this app's generated/ folder.
# After running it, generated/kiro_core.py is edited by hand (it is the source of truth for the app).
# Re-running overwrites generated/ files, so do not re-run unless you want to start over.
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NB = HERE.parent / "europe_edition" / "frankenstein_hvi_europe.ipynb"
OUT = HERE / "generated"
OUT.mkdir(exist_ok=True)
nb = json.loads(NB.read_text(encoding="utf-8"))
src = lambda i: "".join(nb["cells"][i]["source"])

# data generator (notebook cell 3): write to HVI_DATA_DIR instead of /content
(OUT / "data_gen.py").write_text(src(3).replace('Path("/content/data/sample")', "Path(HVI_DATA_DIR)"), encoding="utf-8")
# map cell (notebook cell 7): same
(OUT / "map_cell.py").write_text(src(7).replace('Path("/content/data/sample")', "Path(HVI_DATA_DIR)"), encoding="utf-8")
# Section 5 cell (last): becomes kiro_core.py (then hand-edited)
(OUT / "kiro_core.py").write_text(src(len(nb["cells"]) - 1) + "\n", encoding="utf-8")
print("extracted to", OUT)
