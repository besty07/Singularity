"""Optional live traffic from TomTom (needs a free API key in GR_TOMTOM_KEY). Without a key the simulated
rush-hour table stays in charge. The result is ONE citywide congestion factor comparable to the table (1.0 = free flow)."""
from __future__ import annotations

import threading
import time
from typing import Any, Optional

import httpx

from .. import config

_LOCK = threading.Lock()
_cache: dict[str, Any] = {"at": 0.0, "data": None}
_down_until = 0.0


def probe_url(a: tuple[float, float], b: tuple[float, float]) -> str:
    return (f"https://api.tomtom.com/routing/1/calculateRoute/{a[0]},{a[1]}:{b[0]},{b[1]}/json"
            f"?key={config.TOMTOM_KEY}&traffic=true&routeType=fastest&travelMode=car")


def factor_from_summary(summary: dict[str, Any]) -> Optional[float]:
    """Ratio of travel time with live traffic to travel time with none. TomTom reports either the no-traffic time
    or the traffic delay; free-flow time is travel time minus delay."""
    t = summary.get("travelTimeInSeconds")
    free = summary.get("noTrafficTravelTimeInSeconds")
    if free is None and t is not None and summary.get("trafficDelayInSeconds") is not None:
        free = t - summary["trafficDelayInSeconds"]
    if not t or not free or free <= 0:
        return None
    return max(config.TRAFFIC_FACTOR_MIN, min(config.TRAFFIC_FACTOR_MAX, float(t) / float(free)))


def status() -> dict[str, Any]:
    return {"has_key": bool(config.TOMTOM_KEY)}


def current(client: Optional[httpx.Client] = None) -> dict[str, Any]:
    """Cached 5 minutes. Never raises; {available: False} when there is no key or the call fails."""
    global _down_until
    base = {"available": False, "has_key": bool(config.TOMTOM_KEY), "factor": None, "probes": [], "source": "TomTom (REAL)"}
    if not config.TOMTOM_KEY:
        return base
    now = time.monotonic()
    with _LOCK:
        if _cache["data"] is not None and now - _cache["at"] < config.TRAFFIC_CACHE_S:
            return _cache["data"]
        if now < _down_until:
            return _cache["data"] or base
    c = client or httpx.Client(timeout=config.OSRM_TIMEOUT_S)
    try:
        probes, factors = [], []
        for name, a, b in config.TRAFFIC_PROBES:
            r = c.get(probe_url(a, b), timeout=config.OSRM_TIMEOUT_S)
            r.raise_for_status()
            f = factor_from_summary(r.json()["routes"][0]["summary"])
            if f is not None:
                factors.append(f)
                probes.append({"name": name, "factor": round(f, 2)})
        if not factors:
            raise ValueError("no usable probe")
        data = {**base, "available": True, "factor": round(sum(factors) / len(factors), 2), "probes": probes, "fetched_at": time.time()}
        with _LOCK:
            _cache["data"], _cache["at"] = data, now
        return data
    except Exception:  # noqa: BLE001 - keep the simulator in charge
        _down_until = time.monotonic() + config.OSRM_FAIL_COOLDOWN_S
        return _cache["data"] or base
    finally:
        if client is None:
            c.close()


def label(factor: float) -> str:
    return "Free-flowing" if factor < 1.15 else "Busy" if factor < 1.6 else "Heavy traffic" if factor < 2.0 else "Gridlock"


def reset() -> None:
    global _down_until
    _cache["data"], _cache["at"], _down_until = None, 0.0, 0.0
