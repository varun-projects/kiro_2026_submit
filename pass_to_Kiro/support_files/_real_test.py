import json, tempfile, os
tmp = tempfile.mkdtemp().replace("\\", "/")
nb = json.load(open("frankenstein_hvi_colab_direct_3d-v4.ipynb", encoding="utf-8"))
exec("".join(nb["cells"][3]["source"]).replace("/content", tmp), globals())
exec("".join(nb["cells"][-1]["source"]).replace("/content", tmp), globals())
kiro_query("Notify medical: exposure 20 sensitivity 70 adaptive 10 in Richmond, top 5")
print("OUT:", tmp + "/kiro_outbox")
