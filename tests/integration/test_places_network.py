"""Opt-in checks against the real Nominatim service: uv run pytest -m network

Also a drift check on contracts/geocoder.md (v1): the response fields we read must still exist.
"""

import pytest
from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import Nominatim

from trip_animator import __version__
from trip_animator.places import resolve_places

pytestmark = pytest.mark.network
CONTRACT_FIELDS = {"lat", "lon", "display_name", "class", "type"}


@pytest.fixture(scope="module")
def real_geocode():
    limited = RateLimiter(Nominatim(user_agent=f"trip-animator/{__version__}", timeout=10).geocode,
                          min_delay_seconds=1, max_retries=0, swallow_exceptions=False)
    return lambda q: limited(q, exactly_one=False, limit=5) or []


def test_response_still_carries_contract_fields(real_geocode):
    results = real_geocode("Denver, CO")
    assert results
    assert CONTRACT_FIELDS <= set(results[0].raw)


def test_denver_resolves(real_geocode):
    places, errors = resolve_places(["Denver, CO"], real_geocode, {})
    assert errors == {}
    assert places["Denver, CO"].lat == pytest.approx(39.74, abs=0.2)
    assert places["Denver, CO"].lon == pytest.approx(-104.99, abs=0.2)


def test_springfield_is_ambiguous(real_geocode):
    _, errors = resolve_places(["Springfield"], real_geocode, {})
    assert "is ambiguous" in errors["Springfield"]
