"""Resolved trips, mileage and the printed summary (pure)."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from pyproj import Geod

from trip_animator.places import Place
from trip_animator.tripfile import LineError, TransitMode, TripLine

__all__ = ["TransitMode", "Trip", "MileageSummary", "build_trips", "route_repeats", "summarize", "format_summary"]

PATH_POINTS = 64  # including both endpoints
ROUTE_MATCH_MILES = 10  # places this close count as the same end of a route
_GEOD = Geod(ellps="WGS84")
_METRES_PER_MILE = 1609.344
_SOURCE_TAGS = {"coords": "coords", "airport": "airport", "geocoder": "lookup"}


@dataclass(frozen=True)
class Trip:
    line_no: int
    date: date
    mode: TransitMode
    origin: Place
    destination: Place
    miles: float
    path: tuple[tuple[float, float], ...]  # (lon, lat) points, endpoints included


@dataclass(frozen=True)
class MileageSummary:
    by_mode: dict  # TransitMode -> (trips, miles), every mode present
    total: tuple[int, float]
    by_year: dict = field(default_factory=dict)  # year -> {TransitMode: miles}
    under_100_count: int = 0
    places: tuple[Place, ...] = ()


def build_trips(
    lines: list[TripLine], places: Mapping[str, Place], place_errors: Mapping[str, str]
) -> tuple[list[Trip], list[LineError]]:
    """Combine parsed lines with resolved places. Place failures are reported on every line using them."""
    trips, errors = [], []
    for line in lines:
        failed = [place_errors[q] for q in dict.fromkeys((line.origin, line.destination)) if q in place_errors]
        if failed:
            errors.extend(LineError(line.line_no, msg) for msg in failed)
            continue
        origin, dest = places[line.origin], places[line.destination]
        if (origin.lat, origin.lon) == (dest.lat, dest.lon):
            errors.append(LineError(line.line_no, "origin and destination are the same place"))
            continue
        geodesic = _GEOD.inv(origin.lon, origin.lat, dest.lon, dest.lat)[2] / _METRES_PER_MILE
        miles = line.miles_override if line.miles_override is not None else geodesic  # data-model.md Trip.miles
        middle = _GEOD.npts(origin.lon, origin.lat, dest.lon, dest.lat, PATH_POINTS - 2)
        path = ((origin.lon, origin.lat), *middle, (dest.lon, dest.lat))
        trips.append(Trip(line.line_no, line.date, line.mode, origin, dest, miles, path))
    trips.sort(key=lambda t: (t.date, t.line_no))
    return trips, errors


def route_repeats(trips: list[Trip]) -> list[int]:
    """For each trip, how many earlier trips join the same two places (either way, any mode)."""
    anchors: list[Place] = []  # first member of each place cluster
    cluster: dict[str, int] = {}
    for place in {p.query: p for t in trips for p in (t.origin, t.destination)}.values():
        cluster[place.query] = next(
            (i for i, a in enumerate(anchors)
             if _GEOD.inv(a.lon, a.lat, place.lon, place.lat)[2] / _METRES_PER_MILE <= ROUTE_MATCH_MILES),
            len(anchors))
        if cluster[place.query] == len(anchors):
            anchors.append(place)
    seen: dict[frozenset, int] = {}
    result = []
    for t in trips:
        key = frozenset((cluster[t.origin.query], cluster[t.destination.query]))
        result.append(seen.get(key, 0))
        seen[key] = result[-1] + 1
    return result


def summarize(trips: list[Trip], by_year: bool = False) -> MileageSummary:
    by_mode = {m: (0, 0.0) for m in TransitMode}
    years: dict[int, dict] = {}
    for t in trips:
        n, miles = by_mode[t.mode]
        by_mode[t.mode] = (n + 1, miles + t.miles)
        if by_year:
            row = years.setdefault(t.date.year, {m: 0.0 for m in TransitMode})
            row[t.mode] += t.miles
    used = {p.query: p for t in trips for p in (t.origin, t.destination)}
    return MileageSummary(
        by_mode=by_mode,
        total=(len(trips), sum(m for _, m in by_mode.values())),
        by_year=dict(sorted(years.items())),
        under_100_count=sum(1 for t in trips if t.miles < 100),
        places=tuple(used.values()),
    )


def format_summary(summary: MileageSummary, by_year: bool) -> str:
    out = []
    if summary.places:
        width = max(len(p.query) for p in summary.places) + 2
        out.append("Resolved places")
        out += [f"  {p.query:<{width}} {p.label} ({p.lat:.4f}, {p.lon:.4f})  [{_SOURCE_TAGS[p.source]}]"
                for p in summary.places]
        out.append("")
    out.append("Trips by mode")
    rows = [(m.label, *summary.by_mode[m]) for m in TransitMode] + [("total", *summary.total)]
    out += [f"  {name:<6} {n:>5} trips {miles:>12,.0f} mi" for name, n, miles in rows]
    if summary.under_100_count:
        n = summary.under_100_count
        out += ["", f"  {n} trip{' is' if n == 1 else 's are'} under 100 mi (counted anyway)"]
    if by_year and summary.by_year:
        out += ["", "By year  " + "".join(f"{m.label:>10}" for m in TransitMode) + f"{'total':>10}"]
        for year, row in summary.by_year.items():
            values = [row[m] for m in TransitMode] + [sum(row.values())]
            out.append(f"  {year:<6} " + "".join(f"{v:>10,.0f}" for v in values))
    return "\n".join(out) + "\n"
