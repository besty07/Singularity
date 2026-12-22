"""Live Mumbai weather from Open-Meteo (free, no API key). REAL data; fails gracefully offline.
Mapping rain intensity -> monsoon level is a documented assumption (loosely based on IMD hourly rain classes)."""
from __future__ import annotations

import threading
import time
from typing import Any, Optional

import httpx

from .. import config

URL = ("https://api.open-meteo.com/v1/forecast?latitude=19.076&longitude=72.8777"
       "&current=temperature_2m,precipitation,weather_code,wind_speed_10m&timezone=Asia%2FKolkata")
CACHE_S = 600.0
RAIN_THRESHOLDS_MM_H = (0.2, 2.5, 10.0)   # level 1 starts at 0.2, level 2 at 2.5, level 3 (flood risk) at 10 mm/h
_LOCK = threading.Lock()
_cache: dict[str, Any] = {"at": 0.0, "data": None}
_down_until = 0.0

CODES = {0: "Clear sky", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog", 51: "Light drizzle",
         53: "Drizzle", 55: "Heavy drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain", 80: "Rain showers",
         81: "Heavy showers", 82: "Violent showers", 95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Severe thunderstorm"}


def level_from_precip(mm_per_h: float) -> int:
    return sum(1 for t in RAIN_THRESHOLDS_MM_H if mm_per_h >= t)


def parse(body: dict[str, Any]) -> dict[str, Any]:
    cur = body["current"]
    precip = float(cur.get("precipitation") or 0.0)
    return {"available": True, "temp_c": cur.get("temperature_2m"), "precip_mm": precip,
            "wind_kmh": cur.get("wind_speed_10m"), "description": CODES.get(int(cur.get("weather_code") or 0), "Unsettled"),
            "suggested_level": level_from_precip(precip), "fetched_at": time.time(), "source": "Open-Meteo (REAL)"}


def current(client: Optional[httpx.Client] = None) -> dict[str, Any]:
    """Cached for 10 minutes; a failed call is not retried for 60 s. Never raises."""
    global _down_until
    now = time.monotonic()
    with _LOCK:
        if _cache["data"] is not None and now - _cache["at"] < CACHE_S:
            return _cache["data"]
        if not config.WEATHER_ENABLED or now < _down_until:
            return _cache["data"] or {"available": False, "suggested_level": 0, "source": "Open-Meteo (REAL)"}
    try:
        c = client or httpx.Client(timeout=config.OSRM_TIMEOUT_S)
        try:
            r = c.get(URL, timeout=config.OSRM_TIMEOUT_S)
            r.raise_for_status()
            data = parse(r.json())
        finally:
            if client is None:
                c.close()
        with _LOCK:
            _cache["data"], _cache["at"] = data, now
        return data
    except Exception:  # noqa: BLE001 - offline demo must keep working
        _down_until = time.monotonic() + config.OSRM_FAIL_COOLDOWN_S
        return _cache["data"] or {"available": False, "suggested_level": 0, "source": "Open-Meteo (REAL)"}


def reset() -> None:
    global _down_until
    _cache["data"], _cache["at"], _down_until = None, 0.0, 0.0
