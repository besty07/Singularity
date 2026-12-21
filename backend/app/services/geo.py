"""Geometry helpers. Equirectangular projection near Mumbai (PRD 7 / agent 3.5):
x = (lng - lng0) * cos(lat0) * 111320 m, y = (lat - lat0) * 110540 m. Error is < 0.3% across the
Mumbai-Thane-Navi Mumbai region, far below the 400 m flood-zone radius uncertainty."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Sequence

from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from .. import config

_COS_LAT0 = math.cos(math.radians(config.PROJ_LAT0))


def project(lat: float, lng: float) -> tuple[float, float]:
    return ((lng - config.PROJ_LNG0) * _COS_LAT0 * config.M_PER_DEG_LNG_EQ,
            (lat - config.PROJ_LAT0) * config.M_PER_DEG_LAT)


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * config.EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def polyline_km(coords: Sequence[tuple[float, float]]) -> float:
    return sum(haversine_km(coords[i], coords[i + 1]) for i in range(len(coords) - 1))


def simplify(coords: Sequence[tuple[float, float]], max_points: int = config.ROUTE_MAX_POINTS) -> list[tuple[float, float]]:
    """Douglas-Peucker in degrees, tolerance grown until the point budget is met."""
    pts = [tuple(c) for c in coords]
    if len(pts) <= max_points:
        return pts  # type: ignore[return-value]
    line = LineString([(c[1], c[0]) for c in pts])
    tol = 0.00002
    while True:
        s = line.simplify(tol, preserve_topology=False)
        if len(s.coords) <= max_points or tol > 0.01:
            return [(y, x) for x, y in s.coords]
        tol *= 1.6


@dataclass(frozen=True)
class Zone:
    id: str
    name: str
    lat: float
    lng: float
    radius_m: float
    geom: BaseGeometry


@lru_cache(maxsize=1)
def load_zones() -> tuple[Zone, ...]:
    raw = json.loads((config.DATA_DIR / "flood_zones.json").read_text(encoding="utf-8"))
    out = []
    for z in raw["zones"]:
        x, y = project(z["lat"], z["lng"])
        out.append(Zone(z["id"], z["name"], z["lat"], z["lng"], z["radius_m"], Point(x, y).buffer(z["radius_m"])))
    return tuple(out)


@lru_cache(maxsize=1)
def load_congestion() -> dict:
    return json.loads((config.DATA_DIR / "congestion.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def corridor_union() -> BaseGeometry:
    lines = []
    for c in load_congestion()["corridors"]:
        lines.append(LineString([project(p[0], p[1]) for p in c["pts"]]).buffer(config.CORRIDOR_BUFFER_M))
    return unary_union(lines)


@lru_cache(maxsize=1)
def load_demo_points() -> list[dict]:
    return json.loads((config.DATA_DIR / "demo_points.json").read_text(encoding="utf-8"))


def projected_line(coords: Sequence[tuple[float, float]]) -> LineString:
    pts = [project(c[0], c[1]) for c in coords]
    if len(pts) == 1:
        pts = pts * 2
    return LineString(pts)


def zones_hit(coords: Sequence[tuple[float, float]]) -> tuple[str, ...]:
    line = projected_line(coords)
    return tuple(z.id for z in load_zones() if line.intersects(z.geom))


def corridor_fraction(coords: Sequence[tuple[float, float]]) -> float:
    line = projected_line(coords)
    if line.length == 0:
        return 0.0
    return float(line.intersection(corridor_union()).length / line.length)


def point_in_polygon(lat: float, lng: float, polygon: Sequence[tuple[float, float]]) -> bool:
    from shapely.geometry import Polygon
    return Polygon([(p[1], p[0]) for p in polygon]).contains(Point(lng, lat))


def fraction_along(coords: Sequence[tuple[float, float]], lat: float, lng: float) -> tuple[float, float]:
    """(fraction of route length already travelled, distance in metres from the route) for a GPS ping."""
    line = projected_line(coords)
    pt = Point(*project(lat, lng))
    if line.length == 0:
        return 0.0, float(pt.distance(line))
    return float(line.project(pt) / line.length), float(line.distance(pt))
