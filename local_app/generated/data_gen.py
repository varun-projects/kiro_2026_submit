import gzip
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import h3

DATA_DIR = Path(HVI_DATA_DIR)
DATA_DIR.mkdir(parents=True, exist_ok=True)

# --- OPTIONAL: Upload your own paris-r8.json.gz, madrid-r8.json.gz, athens-r8.json.gz, index.json ---
# from google.colab import files
# uploaded = files.upload()
# for fname, content in uploaded.items():
#     (DATA_DIR / fname).write_bytes(content)

# H3 v3 / v4 compatibility helpers
def latlng_to_cell(lat: float, lng: float, res: int) -> str:
    return h3.latlng_to_cell(lat, lng, res) if hasattr(h3, "latlng_to_cell") else h3.geo_to_h3(lat, lng, res)

def grid_disk(cell: str, k: int) -> list[str]:
    return list(h3.grid_disk(cell, k) if hasattr(h3, "grid_disk") else h3.k_ring(cell, k))

def cell_to_latlng(cell: str) -> tuple[float, float]:
    return h3.cell_to_latlng(cell) if hasattr(h3, "cell_to_latlng") else h3.h3_to_geo(cell)

CITIES_META = {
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
def generate_sample_datasets_if_missing():
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    index_cities = {}

    for slug, cfg in CITIES_META.items():
        lon0, lat0 = cfg["centre"]
        cell_counts = {}
        for res in cfg["resolutions"]:
            gz_path = DATA_DIR / f"{slug}-r{res}.json.gz"
            if not gz_path.exists():
                center_hex = latlng_to_cell(lat0, lon0, res)
                rings = 6 if res == 8 else 9
                hexes = grid_disk(center_hex, rings)
                cells = []
                for i, hx in enumerate(hexes):
                    lat, lng = cell_to_latlng(hx)
                    dist = math.hypot(lat - lat0, lng - lon0) * 18.0
                    hval = abs(math.sin(i * 12.9898) * 43758.5453) % 1.0
                    exp = max(0.08, min(0.98, 0.86 - dist * 0.24 + (hval - 0.5) * 0.22))
                    sens = max(0.06, min(0.98, 0.52 + math.sin(lng * 90.0) * 0.30 + (hval - 0.5) * 0.20))
                    adap = max(0.08, min(0.98, 0.82 - dist * 0.28 + math.cos(lat * 90.0) * 0.18))
                    cells.append({
                        "h3": hx,
                        "scores": {
                            "exposure": round(exp, 4),
                            "sensitivity": round(sens, 4),
                            "adaptive_deficit": round(adap, 4),
                        },
                        "metrics": {
                            "summer_max_c": round(31.2 + cfg["temp_offset"] + exp * 6.4, 1),
                            "tropical_nights": int(8 + exp * 28),
                            "svi_percentile": round(sens * 100, 1),
                            "tree_canopy_pct": round((1.0 - adap) * 48.0, 1),
                            "impervious_pct": round(24.0 + adap * 66.0, 1),
                        },
                    })
                payload = {
                    "city": slug,
                    "city_label": cfg["label"],
                    "res": res,
                    "bbox": cfg["bbox"],
                    "provenance": {
                        "mode": "colab-synthetic-sample",
                        "generated_utc": now_utc,
                        "sources": ["ECMWF ERA5-Land", "OpenStreetMap Overpass", "Eurostat EU-SILC deprivation (synthetic proxy)"],
                    },
                    "cells": cells,
                }
                gz_path.write_bytes(gzip.compress(json.dumps(payload).encode("utf-8")))
                cell_counts[str(res)] = len(cells)
                print(f"Generated {gz_path.name} ({gz_path.stat().st_size / 1024:.1f} kB, {len(cells)} cells)")
            else:
                existing = json.loads(gzip.decompress(gz_path.read_bytes()).decode("utf-8"))
                cell_counts[str(res)] = len(existing.get("cells", []))
                print(f"Loaded existing {gz_path.name} ({cell_counts[str(res)]} cells)")

        index_cities[slug] = {
            "slug": slug,
            "label": cfg["label"],
            "bbox": cfg["bbox"],
            "timezone": cfg["timezone"],
            "resolutions": cfg["resolutions"],
            "cells": cell_counts,
            "generated_utc": now_utc,
        }

    idx_path = DATA_DIR / "index.json"
    if not idx_path.exists():
        idx_path.write_text(json.dumps({"cities": index_cities, "generated_utc": now_utc}, indent=2))
        print("Generated index.json")

generate_sample_datasets_if_missing()