"""Route provider: cache -> OSRM (2.5 s timeout) -> estimated polyline (agent 3.5). Never raises."""
from __future__ import annotations

import json
import math
import re
import threading
import time
from typing import Optional

import httpx

from .. import config
from . import geo
from .types import RouteOption

LatLng = tuple[float, float]
_MEM: dict[str, list[RouteOption]] = {}
_LOCK = threading.Lock()
_osrm_down_until = 0.0


def _round(p: LatLng) -> tuple[float, float]:
    return (round(p[0], config.ROUTE_KEY_DECIMALS), round(p[1], config.ROUTE_KEY_DECIMALS))


def snap_origin(origin: LatLng) -> LatLng:
    """Origins within ROUTE_SNAP_M of a demo start point reuse that point's pre-built cache."""
    for dp in geo.load_demo_points():
        if geo.haversine_km(origin, (dp["lat"], dp["lng"])) * 1000 <= config.ROUTE_SNAP_M:
            return (dp["lat"], dp["lng"])
    return origin


def cache_key(origin: LatLng, dest: LatLng) -> str:
    o, d = _round(origin), _round(dest)
    return f"{o[0]:.4f}_{o[1]:.4f}__{d[0]:.4f}_{d[1]:.4f}"


def _cache_path(key: str):
    return config.ROUTES_CACHE_DIR / (re.sub(r"[^0-9_.-]", "", key) + ".json")


def estimated_routes(origin: LatLng, dest: LatLng) -> list[RouteOption]:
    """Great-circle (linear in degrees; fine at city scale) polyline with a slight lateral offset,
    two alternatives. Flagged estimated=True. ETA basis: haversine x 1.4 at 28 km/h (PRD 7)."""
    straight = geo.haversine_km(origin, dest)
    n = max(8, int(straight / 0.5))
    dlat, dlng = dest[0] - origin[0], dest[1] - origin[1]
    norm = math.hypot(dlat, dlng) or 1e-9
    perp = (-dlng / norm, dlat / norm)
    out: list[RouteOption] = []
    for off, dist_mult in ((0.03, 1.0), (-0.10, 1.12)):
        pts = []
        for i in range(n + 1):
            t = i / n
            bend = off * norm * math.sin(math.pi * t)
            pts.append((origin[0] + dlat * t + perp[0] * bend, origin[1] + dlng * t + perp[1] * bend))
        dist = straight * config.ROAD_FACTOR * dist_mult
        out.append(RouteOption(tuple(pts), dist, dist / config.BASE_SPEED_KMH * 60.0, True))
    return out


def _parse_cached(data: dict) -> list[RouteOption]:
    est = bool(data.get("estimated", False))
    return [RouteOption(tuple((float(a), float(b)) for a, b in r["coords"]),
                        r["distance_m"] / 1000.0, r["duration_s"] / 60.0, est) for r in data["routes"]]


def fetch_osrm(origin: LatLng, dest: LatLng, client: Optional[httpx.Client] = None) -> list[RouteOption]:
    """Raises on any failure (callers decide). alternatives=3, geojson, full overview."""
    url = (f"{config.OSRM_URL}/route/v1/driving/{origin[1]},{origin[0]};{dest[1]},{dest[0]}"
           "?overview=full&geometries=geojson&alternatives=3")
    c = client or httpx.Client(timeout=config.OSRM_TIMEOUT_S)
    try:
        r = c.get(url, timeout=config.OSRM_TIMEOUT_S)
        r.raise_for_status()
        body = r.json()
    finally:
        if client is None:
            c.close()
    if body.get("code") != "Ok" or not body.get("routes"):
        raise ValueError("OSRM returned no route")
    out = []
    for rt in body["routes"]:
        coords = geo.simplify([(lat, lng) for lng, lat in rt["geometry"]["coordinates"]])
        out.append(RouteOption(tuple(coords), rt["distance"] / 1000.0, rt["duration"] / 60.0, False))
    return out


def to_cache_json(origin: LatLng, dest: LatLng, routes: list[RouteOption]) -> dict:
    return {"origin": list(_round(origin)), "dest": list(_round(dest)),
            "estimated": all(r.estimated for r in routes),
            "routes": [{"coords": [[round(a, 6), round(b, 6)] for a, b in r.coords],
                        "distance_m": r.distance_km * 1000.0, "duration_s": r.duration_min * 60.0} for r in routes]}


def get_routes(origin: LatLng, dest: LatLng, allow_network: bool = False) -> list[RouteOption]:
    """Always returns at least one route."""
    global _osrm_down_until
    origin = snap_origin(origin)
    key = cache_key(origin, dest)
    with _LOCK:
        hit = _MEM.get(key)
    if hit is not None and not (allow_network and hit[0].estimated and _osrm_ready()):
        return hit
    path = _cache_path(key)
    if path.exists():
        try:
            routes = _parse_cached(json.loads(path.read_text(encoding="utf-8")))
            if routes and not (allow_network and routes[0].estimated and _osrm_ready()):
                with _LOCK:
                    _MEM[key] = routes
                return routes
        except (OSError, ValueError, KeyError):
            pass
    if allow_network and _osrm_ready():
        try:
            routes = fetch_osrm(origin, dest)
            with _LOCK:
                _MEM[key] = routes
            try:
                config.ROUTES_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                _cache_path(key).write_text(json.dumps(to_cache_json(origin, dest, routes)), encoding="utf-8")
            except OSError:
                pass
            return routes
        except Exception:  # noqa: BLE001 - any network/parse failure degrades gracefully
            _osrm_down_until = time.monotonic() + config.OSRM_FAIL_COOLDOWN_S
    routes = estimated_routes(origin, dest)
    with _LOCK:
        _MEM[key] = routes
    return routes


def _osrm_ready() -> bool:
    return config.OSRM_ENABLED and time.monotonic() >= _osrm_down_until


def reset_memory() -> None:
    global _osrm_down_until
    with _LOCK:
        _MEM.clear()
    _osrm_down_until = 0.0
