import json, sys, types, tempfile
tmp = tempfile.mkdtemp().replace("\\", "/")
captured = {}
ipy = types.ModuleType("IPython"); disp = types.ModuleType("IPython.display")
disp.HTML = lambda s: s
disp.display = lambda s: captured.__setitem__("html", s)
sys.modules["IPython"], sys.modules["IPython.display"] = ipy, disp
nb = json.load(open("frankenstein_hvi_colab_direct_3d-v4.ipynb", encoding="utf-8"))
exec("".join(nb["cells"][3]["source"]).replace("/content", tmp), globals())
exec("".join(nb["cells"][7]["source"]).replace("/content", tmp), globals())
open("hvi_map.html", "w", encoding="utf-8").write(captured["html"])
print("wrote hvi_map.html", len(captured["html"]) // 1024, "KB")
