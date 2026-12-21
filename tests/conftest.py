"""Shared test fixtures: a fixed 'today', a tiny airport table and a fake geocoder.

The fake geocoder matches the "Internal callable" shape in
specs/001-trip-animation/contracts/geocoder.md, so tests never touch the network.
"""

from dataclasses import dataclass, field
from datetime import date

import pytest
from geopy.exc import GeocoderServiceError


@dataclass(frozen=True)
class Candidate:
    """Same attributes as a geopy Location, which is all places.py reads."""

    latitude: float
    longitude: float
    address: str
    raw: dict


def cand(lat, lon, name, cls="place", typ="city"):
    return Candidate(
        latitude=lat,
        longitude=lon,
        address=name,
        raw={"lat": str(lat), "lon": str(lon), "display_name": name, "class": cls, "type": typ},
    )


@dataclass
class FakeGeocoder:
    """A callable (query) -> list[Candidate] that records every query it receives."""

    results: dict = field(default_factory=dict)  # query -> list[Candidate]
    failing: set = field(default_factory=set)  # queries that raise a service error
    calls: list = field(default_factory=list)

    def __call__(self, query):
        self.calls.append(query)
        if query in self.failing:
            raise GeocoderServiceError("service unavailable")
        return list(self.results.get(query, []))


# Candidate sets reused across tests.
SPRINGFIELDS = [
    cand(39.7990, -89.6440, "Springfield, Sangamon County, Illinois, United States"),
    cand(42.1015, -72.5898, "Springfield, Hampden County, Massachusetts, United States"),
    cand(37.2090, -93.2923, "Springfield, Greene County, Missouri, United States"),
    cand(44.0462, -123.0220, "Springfield, Lane County, Oregon, United States"),
]

KNOWN_PLACES = {
    "Boston, MA": [cand(42.3601, -71.0589, "Boston, Suffolk County, Massachusetts, United States")],
    "Portland, ME": [cand(43.6591, -70.2568, "Portland, Cumberland County, Maine, United States")],
    "Paris, France": [cand(48.8566, 2.3522, "Paris, Île-de-France, France")],
    "Lyon, France": [cand(45.7640, 4.8357, "Lyon, Auvergne-Rhône-Alpes, France")],
    "Dover, UK": [cand(51.1279, 1.3134, "Dover, Kent, England, United Kingdom", typ="town")],
    "Calais, France": [cand(50.9513, 1.8587, "Calais, Pas-de-Calais, France")],
    "Denver, CO": [cand(39.7392, -104.9903, "Denver, Colorado, United States")],
    "Springfield": SPRINGFIELDS,
}


@pytest.fixture
def today():
    return date(2026, 12, 21)


@pytest.fixture
def airports():
    def ap(name, lat, lon):
        return {"name": name, "lat": lat, "lon": lon}

    return {
        "BOS": ap("General Edward Lawrence Logan International Airport", 42.3643, -71.0052),
        "SFO": ap("San Francisco International Airport", 37.6190, -122.3750),
        "LAX": ap("Los Angeles International Airport", 33.9425, -118.4081),
        "NRT": ap("Narita International Airport", 35.7647, 140.3864),
        "DEN": ap("Denver International Airport", 39.8617, -104.6731),
    }


@pytest.fixture
def geocoder():
    return FakeGeocoder(results=dict(KNOWN_PLACES))
