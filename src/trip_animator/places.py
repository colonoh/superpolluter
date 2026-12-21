"""Place resolution: coordinates and airport codes offline, other names via an injected geocoder.

Boundary contract: specs/001-trip-animation/contracts/geocoder.md (v1). This module owns the
reconciliation, so nothing outside it sees geopy or Nominatim types.
"""

import re
from itertools import combinations
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from geopy.exc import GeopyError
from pyproj import Geod

AMBIGUITY_MILES = 50
_COORDS = re.compile(r"^(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)$")
_IATA = re.compile(r"^[A-Z]{3}$")
_SETTLEMENT_TYPES = {"city", "town", "village", "hamlet", "suburb"}
_GEOD = Geod(ellps="WGS84")
_METRES_PER_MILE = 1609.344


@dataclass(frozen=True)
class Place:
    query: str
    lat: float
    lon: float
    label: str
    source: Literal["coords", "airport", "geocoder"]


def resolve_places(
    queries: Iterable[str], geocode: Callable[[str], list], airports: Mapping
) -> tuple[dict[str, Place], dict[str, str]]:
    """Resolve each unique query once. Returns (places, error message per failed query)."""
    places: dict[str, Place] = {}
    errors: dict[str, str] = {}
    for query in dict.fromkeys(queries):
        place, error = _resolve_one(query, geocode, airports)
        if place:
            places[query] = place
        else:
            errors[query] = error
    return places, errors


def _resolve_one(query: str, geocode, airports) -> tuple[Place | None, str | None]:
    coords = _COORDS.match(query)
    if coords:
        lat, lon = float(coords.group(1)), float(coords.group(2))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None, f'coordinates "{query}" out of range'
        return Place(query, lat, lon, query, "coords"), None
    if _IATA.match(query) and query in airports:
        a = airports[query]
        return Place(query, float(a["lat"]), float(a["lon"]), a["name"], "airport"), None
    try:
        results = geocode(query) or []
    except GeopyError:
        return None, f'could not look up "{query}" (no network connection or service error)'
    candidates = [c for c in map(_candidate, results) if c]
    if not candidates:
        return None, f'could not find place "{query}"'
    settlements = [c for c in candidates if c[3]]
    pool = _drop_enclosing_regions(settlements or candidates)
    first = pool[0]
    if any(_miles_between(a, b) > AMBIGUITY_MILES for a, b in combinations(pool, 2)):
        names = "; ".join(c[2] for c in pool[:3])
        return None, f'place "{query}" is ambiguous; it could be: {names} (add a state/country or use coordinates)'
    return Place(query, first[0], first[1], first[2], "geocoder"), None


def _candidate(result) -> tuple[float, float, str, bool] | None:
    """(lat, lon, display_name, is_settlement) from the contract's response fields, or None if unusable."""
    raw = getattr(result, "raw", None) or {}
    try:
        lat, lon, name = float(raw["lat"]), float(raw["lon"]), str(raw["display_name"])
    except (KeyError, TypeError, ValueError):
        return None
    cls, typ = raw.get("class"), raw.get("type")
    settlement = (cls == "place" and typ in _SETTLEMENT_TYPES) or (cls == "boundary" and typ == "administrative")
    return lat, lon, name, settlement


def _drop_enclosing_regions(pool: list) -> list:
    """Drop a candidate whose name parts are a strict subset of another's: it is a region that
    contains that place (e.g. "Pas-de-Calais, France" vs "Calais, Pas-de-Calais, France"), not a rival."""
    parts = [frozenset(p.strip() for p in c[2].split(",")) for c in pool]
    return [c for c, mine in zip(pool, parts) if not any(mine < other for other in parts)]


def _miles_between(a, b) -> float:
    return _GEOD.inv(a[1], a[0], b[1], b[0])[2] / _METRES_PER_MILE
