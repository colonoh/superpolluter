"""Parse and validate a trip file (format v1: specs/001-trip-animation/contracts/trip-file-format.md)."""

import re
from dataclasses import dataclass
from datetime import date
from enum import Enum

SUPPORTED_VERSION = "v1"
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_VERSION = re.compile(r"#!\s*trips\s+(\S+)\s*$")


class TransitMode(Enum):
    # value = (display name, accepted spellings, colour); declaration order is the display order.
    PLANE = ("plane", ("plane", "flight", "fly"), "#1f77b4")
    TRAIN = ("train", ("train", "rail"), "#2ca02c")
    BOAT = ("boat", ("boat", "ferry", "ship"), "#9467bd")
    CAR = ("car", ("car", "drive"), "#d62728")

    @property
    def label(self) -> str:
        return self.value[0]

    @property
    def colour(self) -> str:
        return self.value[2]

    @classmethod
    def parse(cls, text: str) -> "TransitMode | None":
        word = text.strip().lower()
        return next((m for m in cls if word in m.value[1]), None)


@dataclass(frozen=True)
class TripLine:
    line_no: int
    date: date
    mode: TransitMode
    origin: str
    destination: str
    round_trip: bool = False
    miles_override: float | None = None


@dataclass(frozen=True)
class LineError:
    line_no: int | None
    message: str

    def __str__(self):
        return self.message if self.line_no is None else f"line {self.line_no}: {self.message}"


def parse_trip_file(text: str, today: date, source: str = "the trip file") -> tuple[list[TripLine], list[LineError]]:
    """Parse every line; collect all problems instead of stopping at the first."""
    trips: list[TripLine] = []
    errors: list[LineError] = []
    seen_content = False
    for line_no, raw in enumerate(text.lstrip("\ufeff").splitlines(), start=1):
        stripped = raw.strip()
        if not stripped:
            continue
        version = _VERSION.match(stripped)
        if version and not seen_content:
            seen_content = True
            if version.group(1) != SUPPORTED_VERSION:
                errors.append(LineError(None, f'unsupported trip file version "{version.group(1)}" '
                                              f"(this tool reads {SUPPORTED_VERSION})"))
                return [], errors
            continue
        seen_content = True
        if stripped.startswith("#"):
            continue
        trip, line_errors = _parse_line(line_no, raw.split(" #", 1)[0], today)
        errors.extend(line_errors)
        if trip:
            trips.append(trip)
    if not trips and not errors:
        errors.append(LineError(None, f"no trips found in {source}"))
    return trips, errors


def _parse_line(line_no: int, text: str, today: date) -> tuple[TripLine | None, list[LineError]]:
    fields = [f.strip() for f in text.split("|")]
    if len(fields) < 4:
        return None, [LineError(line_no, f'expected "date | mode | origin | destination", '
                                         f"found {len(fields)} field(s)")]
    problems: list[str] = []
    when = _parse_date(fields[0], today, problems)
    mode = TransitMode.parse(fields[1])
    if mode is None:
        problems.append(f'unknown transit type "{fields[1]}" (expected plane, train, boat or car)')
    origin, destination = fields[2], fields[3]
    if not origin:
        problems.append("origin is empty")
    if not destination:
        problems.append("destination is empty")
    if origin and destination and _normalise(origin) == _normalise(destination):
        problems.append("origin and destination are the same place")
    round_trip, miles = _parse_options(fields[4:], problems)
    if problems:
        return None, [LineError(line_no, p) for p in problems]
    return TripLine(line_no, when, mode, origin, destination, round_trip, miles), []


def _parse_date(text: str, today: date, problems: list[str]) -> date | None:
    try:
        if not _DATE.fullmatch(text):
            raise ValueError
        when = date.fromisoformat(text)
    except ValueError:
        problems.append(f'invalid date "{text}" (use YYYY-MM-DD)')
        return None
    if when > today:
        problems.append(f"date {text} is in the future")
    return when


def _parse_options(options: list[str], problems: list[str]) -> tuple[bool, float | None]:
    round_trip, miles, seen = False, None, set()
    for opt in options:
        key = "miles" if opt.lower().startswith("miles=") else opt.lower()
        if key not in ("rt", "miles"):
            problems.append(f'unknown option "{opt}" (expected rt or miles=N)')
            continue
        if key in seen:
            problems.append(f'option "{key}" given more than once')
            continue
        seen.add(key)
        if key == "rt":
            round_trip = True
            continue
        value = opt.split("=", 1)[1].strip()
        try:
            miles = float(value)
            if not miles > 0 or miles == float("inf"):
                raise ValueError
        except ValueError:
            problems.append(f'miles must be a positive number, got "{value}"')
            miles = None
    return round_trip, miles


def _normalise(place: str) -> str:
    return " ".join(place.lower().split())
