"""Place resolution against a fake geocoder (we don't own Nominatim, so it is faked)."""

from trip_animator.places import resolve_places
from tests.conftest import SPRINGFIELDS, FakeGeocoder, cand


def test_coordinates_resolve_locally(airports):
    geo = FakeGeocoder()
    places, errors = resolve_places(["44.43,-110.59", "-33.9, 151.2"], geo, airports)
    assert errors == {}
    assert places["44.43,-110.59"].source == "coords"
    assert (places["-33.9, 151.2"].lat, places["-33.9, 151.2"].lon) == (-33.9, 151.2)
    assert geo.calls == []


def test_out_of_range_coordinates(airports):
    geo = FakeGeocoder()
    places, errors = resolve_places(["95.0,10.0", "10.0,-181"], geo, airports)
    assert places == {}
    assert errors == {
        "95.0,10.0": 'coordinates "95.0,10.0" out of range',
        "10.0,-181": 'coordinates "10.0,-181" out of range',
    }
    assert geo.calls == []


def test_iata_codes_resolve_locally_but_mixed_case_is_sent(airports):
    geo = FakeGeocoder(results={"Rye": [cand(50.95, 0.73, "Rye, East Sussex, England", typ="town")]})
    places, errors = resolve_places(["BOS", "Rye"], geo, airports)
    assert errors == {}
    assert places["BOS"].source == "airport"
    assert "Logan" in places["BOS"].label
    assert places["Rye"].source == "geocoder"
    assert geo.calls == ["Rye"]


def test_each_unique_name_sent_once_and_only_the_name(airports, geocoder):
    queries = ["Boston, MA", "BOS", "Boston, MA", "Denver, CO", "40.0,-105.0", "Denver, CO"]
    places, errors = resolve_places(queries, geocoder, airports)
    assert errors == {}
    assert sorted(geocoder.calls) == ["Boston, MA", "Denver, CO"]


def test_close_candidates_resolve_to_first(airports):
    geo = FakeGeocoder(results={"Denver, CO": [
        cand(39.7392, -104.9903, "Denver, Colorado, United States"),
        cand(39.76, -104.87, "Denver, City and County of Denver, Colorado", cls="boundary", typ="administrative"),
    ]})
    places, errors = resolve_places(["Denver, CO"], geo, airports)
    assert errors == {}
    assert places["Denver, CO"].lat == 39.7392
    assert places["Denver, CO"].label == "Denver, Colorado, United States"


def test_far_apart_candidates_are_ambiguous(airports):
    geo = FakeGeocoder(results={"Springfield": SPRINGFIELDS})
    places, errors = resolve_places(["Springfield"], geo, airports)
    assert places == {}
    msg = errors["Springfield"]
    assert msg.startswith('place "Springfield" is ambiguous; it could be: ')
    assert msg.endswith(" (add a state/country or use coordinates)")
    assert "Illinois" in msg and "Massachusetts" in msg and "Missouri" in msg
    assert "Oregon" not in msg  # at most 3 candidates listed


def test_non_settlement_candidates_are_filtered_out(airports):
    geo = FakeGeocoder(results={"Lyon, France": [
        cand(40.0, -80.0, "Lyon Hotel, Somewhere, USA", cls="amenity", typ="hotel"),
        cand(45.7640, 4.8357, "Lyon, Auvergne-Rhône-Alpes, France"),
    ]})
    places, errors = resolve_places(["Lyon, France"], geo, airports)
    assert errors == {}
    assert places["Lyon, France"].lat == 45.7640


def test_raw_fallback_accepted_when_all_results_close(airports):
    geo = FakeGeocoder(results={"Yellowstone National Park": [
        cand(44.43, -110.59, "Yellowstone National Park, Wyoming", cls="boundary", typ="national_park"),
        cand(44.60, -110.50, "Yellowstone National Park visitor area", cls="tourism", typ="attraction"),
    ]})
    places, errors = resolve_places(["Yellowstone National Park"], geo, airports)
    assert errors == {}
    assert places["Yellowstone National Park"].lat == 44.43


def test_raw_fallback_ambiguous_when_results_far_apart(airports):
    geo = FakeGeocoder(results={"Main Street Station": [
        cand(37.53, -77.43, "Main Street Station, Richmond", cls="railway", typ="station"),
        cand(47.60, -122.33, "Main Street Station, Seattle", cls="railway", typ="station"),
    ]})
    _, errors = resolve_places(["Main Street Station"], geo, airports)
    assert "is ambiguous" in errors["Main Street Station"]


def test_results_missing_required_fields_are_skipped(airports):
    broken = cand(1.0, 1.0, "x")
    broken.raw.pop("lat")
    geo = FakeGeocoder(results={"Nowhere": [broken]})
    _, errors = resolve_places(["Nowhere"], geo, airports)
    assert errors == {"Nowhere": 'could not find place "Nowhere"'}


def test_no_results_and_service_errors(airports):
    geo = FakeGeocoder(results={}, failing={"Paris, France"})
    places, errors = resolve_places(["Xyzzyplughville", "Paris, France"], geo, airports)
    assert places == {}
    assert errors == {
        "Xyzzyplughville": 'could not find place "Xyzzyplughville"',
        "Paris, France": 'could not look up "Paris, France" (no network connection or service error)',
    }


def test_enclosing_region_is_not_a_rival_place(airports):
    """Real Nominatim result for "Calais, France": the town plus the département that contains it."""
    admin = {"cls": "boundary", "typ": "administrative"}
    geo = FakeGeocoder(results={"Calais, France": [
        cand(50.9524769, 1.8538446, "Calais, Pas-de-Calais, Hauts-de-France, France métropolitaine, 62100, France", **admin),
        cand(50.8730026, 1.9751479, "Calais, Pas-de-Calais, Hauts-de-France, France métropolitaine, France", **admin),
        cand(50.5144061, 2.2580078, "Pas-de-Calais, Hauts-de-France, France métropolitaine, France", **admin),
        cand(50.1024606, 2.7247515, "Hauts-de-France, France métropolitaine, France", **admin),
    ]})
    places, errors = resolve_places(["Calais, France"], geo, airports)
    assert errors == {}
    assert places["Calais, France"].lat == 50.9524769
