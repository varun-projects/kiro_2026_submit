# Builds frankenstein_hvi_europe.ipynb from the v4 notebook (read-only) with European cities.
# Run from anywhere: python build_europe_notebook.py
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "pass_to_Kiro" / "frankenstein_hvi_colab_direct_3d-v4.ipynb"
DST = HERE / "frankenstein_hvi_europe.ipynb"

nb = json.loads(SRC.read_text(encoding="utf-8"))


def get(i):
    return "".join(nb["cells"][i]["source"])


def put(i, text):
    lines = text.split("\n")
    nb["cells"][i]["source"] = [l + "\n" for l in lines[:-1]] + ([lines[-1]] if lines[-1] else [])


def sub(text, old, new, count=1):
    assert text.count(old) >= 1, f"pattern not found: {old[:60]!r}"
    return text.replace(old, new) if count == 0 else text.replace(old, new, count)


# ---- cell 0: title + description
t = get(0)
t = sub(t, "# ⚡ Frankenstein HVI — Direct-Array 3D Colab Notebook v4", "# ⚡ Frankenstein HVI — Europe Edition (Direct-Array 3D Colab Notebook v4)")
t = sub(t, "`baltimore-r8`, `baltimore-r9`, `richmond-r8`", "`paris-r8`, `paris-r9`, `madrid-r8`, `athens-r8`")
put(0, t)

# ---- cell 2: setup text
t = get(2)
t = sub(t, "`baltimore-r8.json.gz`, `baltimore-r9.json.gz`, `richmond-r8.json.gz`", "`paris-r8.json.gz`, `paris-r9.json.gz`, `madrid-r8.json.gz`, `athens-r8.json.gz`")
t += "\n\n> **Europe edition:** the generated data is **synthetic** (same schema as production, European city centres and bounding boxes, hotter baselines for Madrid and Athens). Upload real ERA5-Land, OpenStreetMap and Eurostat-derived files with the same schema to replace it."
put(2, t)

# ---- cell 3: cities, temperature offset, sources
t = get(3)
t = sub(t, "baltimore-r8.json.gz, richmond-r8.json.gz, index.json", "paris-r8.json.gz, madrid-r8.json.gz, athens-r8.json.gz, index.json")
a = t.index('CITIES_META = {')
b = t.index('def generate_sample_datasets_if_missing')
cities = '''CITIES_META = {
    "paris": {
        "label": "Paris, FR",
        "centre": (2.3522, 48.8566),
        "bbox": [2.224, 48.815, 2.470, 48.902],
        "timezone": "Europe/Paris",
        "resolutions": [8, 9],
        "temp_offset": 0.0,
    },
    "madrid": {
        "label": "Madrid, ES",
        "centre": (-3.7038, 40.4168),
        "bbox": [-3.834, 40.312, -3.556, 40.512],
        "timezone": "Europe/Madrid",
        "resolutions": [8],
        "temp_offset": 2.5,
    },
    "athens": {
        "label": "Athens, GR",
        "centre": (23.7275, 37.9838),
        "bbox": [23.640, 37.900, 23.830, 38.060],
        "timezone": "Europe/Athens",
        "resolutions": [8],
        "temp_offset": 3.0,
    },
}
'''
t = t[:a] + cities + t[b:]
t = sub(t, '"summer_max_c": round(31.2 + exp * 6.4, 1),', '"summer_max_c": round(31.2 + cfg["temp_offset"] + exp * 6.4, 1),')
t = sub(t, '"CDC/ATSDR SVI"', '"Eurostat EU-SILC deprivation (synthetic proxy)"', 0)
put(3, t)

# ---- cell 5: default dataset
t = get(5)
t = sub(t, 'baltimore-r8.json.gz', 'paris-r8.json.gz')
put(5, t)

# ---- Section 5 cell (last): example query + provenance fallback
t = get(len(nb["cells"]) - 1)
t = sub(t, "for Baltimore res 8", "for Paris res 8")
t = sub(t, '"CDC/ATSDR SVI"', '"Eurostat EU-SILC deprivation (synthetic proxy)"', 0)
put(len(nb["cells"]) - 1, t)

DST.write_text(json.dumps(nb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
print("wrote", DST)
