"""Build the pre-shipped route cache for every (demo start point, hospital) pair.

Tries the public OSRM server (2.5 s timeout). If offline, writes an ESTIMATED polyline
(great-circle with a slight lateral offset, flagged estimated=true) so the demo works with zero internet.
Usage: python scripts/build_route_cache.py [--force] [--offline]
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("GR_OSRM", "1")

from app import config  # noqa: E402
from app.services import geo, routing  # noqa: E402


def main() -> None:
    force = "--force" in sys.argv
    offline = "--offline" in sys.argv
    config.ROUTES_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    hospitals = json.loads((config.DATA_DIR / "hospitals.json").read_text(encoding="utf-8"))
    ok = est = skipped = 0
    for p in geo.load_demo_points():
        o = (p["lat"], p["lng"])
        for h in hospitals:
            d = (h["lat"], h["lng"])
            path = routing._cache_path(routing.cache_key(o, d))  # noqa: SLF001
            if path.exists() and not force:
                skipped += 1
                continue
            routes = None
            if not offline:
                try:
                    routes = routing.fetch_osrm(o, d)
                    time.sleep(0.25)  # be polite to the public server
                except Exception as exc:  # noqa: BLE001
                    print(f"  OSRM failed for {p['id']} -> {h['id']}: {type(exc).__name__}")
            if routes is None:
                routes = routing.estimated_routes(o, d)
                est += 1
            else:
                ok += 1
            path.write_text(json.dumps(routing.to_cache_json(o, d, routes)), encoding="utf-8")
    print(f"route cache: {ok} real OSRM, {est} estimated, {skipped} already cached")


if __name__ == "__main__":
    main()
