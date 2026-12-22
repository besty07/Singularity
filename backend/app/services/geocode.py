"""Place names for GPS positions via Nominatim (OpenStreetMap), with a shipped cache and offline fallback."""
from __future__ import annotations

import json
import threading
import time
from typing import Any, Optional

import httpx

from .. import config
from . import geo

CACHE_FILE = config.DATA_DIR / "geocode_cache.json"
_LOCK = threading.Lock()
_NET_LOCK = threading.Lock()
_cache: Optional[dict[str, str]] = None
_last_call = 0.0
_down_until = 0.0


def key(lat: float, lng: float) -> str:
    d = config.GEOCODE_DECIMALS
    return f"{round(lat, d):.{d}f},{round(lng, d):.{d}f}"


def _load() -> dict[str, str]:
    global _cache
    with _LOCK:
        if _cache is None:
            try:
                _cache = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}
            except (OSError, ValueError):
                _cache = {}
        return _cache


def _store(k: str, name: str) -> None:
    c = _load()
    with _LOCK:
        c[k] = name
        try:
            CACHE_FILE.write_text(json.dumps(c, indent=0, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass


def pick_name(body: dict[str, Any]) -> Optional[str]:
    """Most local readable name: suburb/neighbourhood first, then road, then city."""
    a = body.get("address") or {}
    for k in ("suburb", "neighbourhood", "city_district", "quarter", "residential", "road", "village", "town", "city"):
        if a.get(k):
            return a[k]
    return None


def fetch(lat: float, lng: float, client: Optional[httpx.Client] = None) -> Optional[str]:
    c = client or httpx.Client(timeout=config.OSRM_TIMEOUT_S)
    try:
        r = c.get(config.NOMINATIM_URL, params={"format": "jsonv2", "lat": lat, "lon": lng, "zoom": 16, "addressdetails": 1},
                  headers={"User-Agent": config.OSM_USER_AGENT, "Accept-Language": "en"}, timeout=config.OSRM_TIMEOUT_S)
        r.raise_for_status()
        return pick_name(r.json())
    finally:
        if client is None:
            c.close()


def nearest_known(lat: float, lng: float) -> str:
    """Offline fallback: nearest demo start point or hospital area within 4 km, else just 'Mumbai'."""
    best: tuple[float, str] = (4.0, "Mumbai")
    for p in geo.load_demo_points():
        d = geo.haversine_km((lat, lng), (p["lat"], p["lng"]))
        if d < best[0]:
            best = (d, f'Near {p["name"]}')
    return best[1]


def reverse(lat: float, lng: float, allow_network: bool = True) -> dict[str, Any]:
    """Never raises. Returns {name, source}: source is 'OpenStreetMap', 'cache' or 'estimate'."""
    global _last_call, _down_until
    for p in geo.load_demo_points():                       # curated names for the demo start points
        if geo.haversine_km((lat, lng), (p["lat"], p["lng"])) <= 0.4:
            return {"name": p["name"], "source": "demo point"}
    k = key(lat, lng)
    cached = _load().get(k)
    if cached:
        return {"name": cached, "source": "cache"}
    if allow_network and config.OSM_ENABLED and time.monotonic() >= _down_until:
        with _NET_LOCK:                      # polite: one request at a time, >= 1.1 s apart
            wait = config.GEOCODE_MIN_GAP_S - (time.monotonic() - _last_call)
            if wait > 0:
                time.sleep(wait)
            try:
                name = fetch(lat, lng)
                _last_call = time.monotonic()
                if name:
                    _store(k, name)
                    return {"name": name, "source": "OpenStreetMap"}
            except Exception:  # noqa: BLE001
                _last_call = time.monotonic()
                _down_until = time.monotonic() + config.OSRM_FAIL_COOLDOWN_S
    return {"name": nearest_known(lat, lng), "source": "estimate"}


def reset() -> None:
    global _cache, _last_call, _down_until
    with _LOCK:
        _cache = None
    _last_call, _down_until = 0.0, 0.0
