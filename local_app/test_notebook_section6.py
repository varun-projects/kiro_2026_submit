"""Runs notebook Section 2 (data) and Section 6 (LangGraph workflow) locally, with /content mapped to a temp folder.
Run: python test_notebook_section6.py"""
import io
import json
import contextlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOKS = [ROOT / "pass_to_Kiro" / "frankenstein_hvi_colab_direct_3d-v4.ipynb",
             ROOT / "europe_edition" / "frankenstein_hvi_europe.ipynb"]
ok = True
for nb_path in NOTEBOOKS:
    tmp = tempfile.mkdtemp().replace("\\", "/")
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    cells = nb["cells"]
    s6 = next(i for i, c in enumerate(cells) if "".join(c["source"]).startswith("## 6. LangGraph workflow"))
    g = {"__name__": "__main__"}
    with contextlib.redirect_stdout(io.StringIO()):
        exec("".join(cells[3]["source"]).replace("/content", tmp), g)              # Section 2: data
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        exec("".join(cells[s6 + 1]["source"]).replace("/content", tmp), g)         # Section 6
    out = g["result"]
    statuses = [(r["dept"], r["status"], r["cover_note"]) for r in out["results"]]
    counts = {d: len(g["mail_client"].list_messages(d)) for d in ("fire", "water", "medical")}
    good = out["status"] == "done" and all(s == "delivered" for _, s, _ in statuses) and counts == {"fire": 1, "water": 1, "medical": 1}
    import fitz
    pdf_text = " ".join(" ".join(pg.get_text() for pg in fitz.open(r["pdf_path"])) for r in out["results"]).replace("\n", " ")
    europe = "europe" in nb_path.name
    has_sop = "A. Emergency heatwave response: for city officials" in pdf_text and "[ERC-2021-FA" in pdf_text
    good &= has_sop == europe and (("call 112" in pdf_text) == europe)
    print(f"  EU SOP playbook in PDFs: {has_sop} (expected {europe})")
    ok &= good
    print(f"{nb_path.name}: {'OK' if good else 'PROBLEM'}")
    print("  first line:", buf.getvalue().splitlines()[0])
    print("  results:", statuses, "| warnings:", len(out["warnings"]), "| mailboxes:", counts)
    g["MAIL_HTTPD"].shutdown()
    g["MAIL_HTTPD"].server_close()
    for name in [m for m in sys.modules if m in ("workflow", "kiro_core", "rag") or m.startswith(("workflow.", "rag."))]:
        del sys.modules[name]
    sys.path.remove(str(Path(tmp) / "hvi_app"))
print("ALL OK" if ok else "PROBLEM")
