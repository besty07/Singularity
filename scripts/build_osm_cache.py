"""Pre-build the offline caches for real OpenStreetMap data:
  * all hospitals in the Mumbai-Thane-Navi Mumbai box (Overpass)  -> backend/data/osm_hospitals.json
  * place names for the demo start points and demo hospitals (Nominatim, 1 request/second) -> backend/data/geocode_cache.json
Run once while online: python scripts/build_osm_cache.py"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("GR_OSM", "1")

from app import config  # noqa: E402
from app.services import geo, geocode, osm  # noqa: E402


def main() -> None:
    try:
        hs = osm.fetch()  # ~50 s
        osm.save(hs)
        print(f"OSM hospitals: {len(hs)} cached")
    except Exception as exc:  # noqa: BLE001
        print(f"Overpass failed ({type(exc).__name__}); keeping any existing cache")
    pts = [(p["lat"], p["lng"]) for p in geo.load_demo_points()]
    pts += [(h["lat"], h["lng"]) for h in json.loads((config.DATA_DIR / "hospitals.json").read_text(encoding="utf-8"))]
    ok = 0
    for lat, lng in pts:
        r = geocode.reverse(lat, lng)
        ok += r["source"] in ("OpenStreetMap", "cache")
        print(f"  {lat:.4f},{lng:.4f} -> {r['name']} ({r['source']})")
        time.sleep(0.05)
    print(f"place names: {ok}/{len(pts)} resolved from OpenStreetMap")
    rows = osm.check_seed(osm.load()["hospitals"], json.loads((config.DATA_DIR / "hospitals.json").read_text(encoding="utf-8")))
    for r in rows:
        print(f"  {r['id']} {r['name']:<26} {r['status']:<6} {r['distance_m']} m  ~ {r['nearest']['name'] if r['nearest'] else '-'}")


if __name__ == "__main__":
    main()
