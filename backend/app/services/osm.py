"""Real hospitals from OpenStreetMap (Overpass). REAL data; cached on disk; fails gracefully offline."""
from __future__ import annotations

import json
import re
import threading
import time
from typing import Any, Optional

import httpx

from .. import config
from . import geo

CACHE_FILE = config.DATA_DIR / "osm_hospitals.json"
_LOCK = threading.Lock()
_mem: Optional[dict[str, Any]] = None
_down_until = 0.0
_refreshing = threading.Event()


def _query() -> str:
    s, w, n, e = config.OSM_BBOX
    box = f"({s},{w},{n},{e})"
    return f'[out:json][timeout:60];(nwr["amenity"="hospital"]["name"]{box};);out center tags;'


def parse(body: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for el in body.get("elements", []):
        lat = el.get("lat", (el.get("center") or {}).get("lat"))
        lon = el.get("lon", (el.get("center") or {}).get("lon"))
        if lat is None or lon is None:
            continue
        tags = el.get("tags", {})
        name = tags.get("name") or tags.get("name:en")
        if not name:
            continue                                   # unnamed clutter is not useful on a map
        out.append({"id": f'{el.get("type", "n")[0]}{el["id"]}', "name": name,
                    "lat": round(float(lat), 5), "lng": round(float(lon), 5), "emergency": tags.get("emergency") == "yes"})
    return out


def fetch(client: Optional[httpx.Client] = None) -> list[dict[str, Any]]:
    c = client or httpx.Client(timeout=config.OVERPASS_TIMEOUT_S)
    try:
        r = c.post(config.OVERPASS_URL, data={"data": _query()}, headers={"User-Agent": config.OSM_USER_AGENT}, timeout=config.OVERPASS_TIMEOUT_S)
        r.raise_for_status()
        return parse(r.json())
    finally:
        if client is None:
            c.close()


def save(hospitals: list[dict[str, Any]]) -> dict[str, Any]:
    data = {"fetched_at": time.time(), "source": "OpenStreetMap (REAL)", "hospitals": hospitals}
    CACHE_FILE.write_text(json.dumps(data), encoding="utf-8")
    return data


def _refresh() -> None:
    global _mem, _down_until
    try:
        data = save(fetch())
        with _LOCK:
            _mem = data
    except Exception:  # noqa: BLE001 - offline is fine, keep whatever we have
        _down_until = time.monotonic() + config.OSRM_FAIL_COOLDOWN_S


def load() -> dict[str, Any]:
    """Cached data (memory > file). Never blocks: when stale it refreshes from Overpass in a background thread."""
    global _mem
    with _LOCK:
        if _mem is None and CACHE_FILE.exists():
            try:
                _mem = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                _mem = None
        stale = _mem is None or time.time() - _mem.get("fetched_at", 0) > config.OSM_CACHE_TTL_S
        can_try = config.OSM_ENABLED and time.monotonic() >= _down_until and not _refreshing.is_set()
        if stale and can_try:
            _refreshing.set()
            threading.Thread(target=lambda: (_refresh(), _refreshing.clear()), daemon=True).start()
        return _mem or {"fetched_at": 0, "source": "OpenStreetMap (REAL)", "hospitals": []}


ALIASES = {  # letters-only fragments an OSM name for the same hospital is likely to contain
    "H01": ("kingedward", "kem"), "H02": ("lokmanya", "sion"), "H03": ("nair",), "H04": ("jjhospital", "sirjj", "jamshedjee"),
    "H05": ("lilavati",), "H06": ("hinduja",), "H07": ("kokilaben",), "H08": ("nanavati",), "H09": ("fortis",),
    "H10": ("rajawadi",), "H11": ("cooper",), "H12": ("bhabha",), "H13": ("jupiter",), "H14": ("apollo",), "H15": ("breachcandy",),
}
SEARCH_M = 1500.0


def _norm(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def check_seed(osm: list[dict[str, Any]], seed_hospitals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """For each demo hospital find the real OSM hospital with the same name nearby (match <= 500 m, near <= 1.5 km).
    If no name agrees, report the nearest hospital of any name as 'check'."""
    out = []
    for h in seed_hospitals:
        pos = (h["lat"], h["lng"])
        aliases = ALIASES.get(h["id"], (_norm(h["name"]),))
        scored = [(geo.haversine_km(pos, (o["lat"], o["lng"])) * 1000.0, o) for o in osm]
        named = [(d, o) for d, o in scored if d <= SEARCH_M and any(a in _norm(o["name"]) for a in aliases)]
        pool, same = (named, True) if named else (scored, False)
        if not pool:
            out.append({"id": h["id"], "name": h["name"], "status": "unknown", "nearest": None, "distance_m": None})
            continue
        d, o = min(pool, key=lambda t: t[0])
        status = ("match" if d <= config.OSM_MATCH_M else "near") if same else "check"
        out.append({"id": h["id"], "name": h["name"], "status": status,
                    "nearest": {"name": o["name"], "lat": o["lat"], "lng": o["lng"]}, "distance_m": round(d)})
    return out


def reset() -> None:
    global _mem, _down_until
    with _LOCK:
        _mem = None
    _down_until = 0.0
