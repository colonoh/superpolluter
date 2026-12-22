from datetime import date

import pytest

from trip_animator.places import Place
from trip_animator.tripfile import TripLine
from trip_animator.trips import MileageSummary, TransitMode, build_trips, format_summary, route_repeats, summarize

BOS = Place("BOS", 42.3643, -71.0052, "General Edward Lawrence Logan International Airport", "airport")
SFO = Place("SFO", 37.6190, -122.3750, "San Francisco International Airport", "airport")
LAX = Place("LAX", 33.9425, -118.4081, "Los Angeles International Airport", "airport")
PDX = Place("Portland, OR", 45.5152, -122.6784, "Portland, Multnomah County, Oregon, USA", "geocoder")
NEAR = Place("44.43,-110.59", 44.43, -110.59, "44.43,-110.59", "coords")

PLACES = {p.query: p for p in (BOS, SFO, LAX, PDX, NEAR)}


def line(n, d, mode, o, dest, miles=None):
    return TripLine(n, date.fromisoformat(d), mode, o, dest, miles)


def build(lines, errors=None):
    return build_trips(lines, PLACES, errors or {})


# --- building trips (T009) ---------------------------------------------------


def test_bos_sfo_geodesic_within_one_percent():
    (trip,), errors = build([line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO")])
    assert errors == []
    assert trip.miles == pytest.approx(2704, rel=0.01)


def test_override_counts_once():
    trips, _ = build([
        line(1, "2010-01-01", TransitMode.TRAIN, "BOS", "SFO", miles=290),
        line(2, "2010-01-02", TransitMode.PLANE, "BOS", "SFO"),
    ])
    assert trips[0].miles == 290
    assert trips[1].miles == pytest.approx(2704, rel=0.01)


def test_summary_counts_one_trip_per_line():
    lines = [line(n, f"2010-01-{n:02d}", TransitMode.PLANE, "BOS" if n % 2 else "SFO", "SFO" if n % 2 else "BOS")
             for n in range(1, 8)]
    trips, _ = build(lines)
    assert summarize(trips).total[0] == len(lines)


def test_path_has_64_points_including_endpoints():
    (trip,), _ = build([line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO")])
    assert len(trip.path) == 64
    assert trip.path[0] == (BOS.lon, BOS.lat)
    assert trip.path[-1] == (SFO.lon, SFO.lat)


def test_trips_sorted_by_date_then_line():
    trips, _ = build([
        line(5, "2012-01-01", TransitMode.PLANE, "BOS", "SFO"),
        line(9, "2010-01-01", TransitMode.PLANE, "SFO", "BOS"),
        line(2, "2010-01-01", TransitMode.PLANE, "BOS", "LAX"),
    ])
    assert [t.line_no for t in trips] == [2, 9, 5]


def test_same_place_by_coordinates_is_an_error():
    # Different query text, identical coordinates once resolved:
    trips2, errors2 = build_trips(
        [line(4, "2010-01-01", TransitMode.CAR, "44.43,-110.59", "alias")],
        {**PLACES, "alias": Place("alias", 44.43, -110.59, "alias", "geocoder")},
        {},
    )
    assert trips2 == []
    assert [str(e) for e in errors2] == ["line 4: origin and destination are the same place"]


def test_place_errors_fan_out_to_every_line():
    lines = [
        line(1, "2010-01-01", TransitMode.CAR, "Springfield", "BOS"),
        line(2, "2010-01-01", TransitMode.CAR, "BOS", "SFO"),
        line(3, "2010-01-01", TransitMode.CAR, "SFO", "Springfield"),
    ]
    trips, errors = build(lines, {"Springfield": 'place "Springfield" is ambiguous; ...'})
    assert [t.line_no for t in trips] == [2]
    assert [e.line_no for e in errors] == [1, 3]
    assert errors[0].message.startswith('place "Springfield" is ambiguous')


def test_summary_has_all_four_modes_and_total():
    trips, _ = build([
        line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO", miles=1000),
        line(2, "2011-01-01", TransitMode.PLANE, "SFO", "BOS", miles=1000),
        line(3, "2011-02-01", TransitMode.CAR, "BOS", "LAX", miles=50),
    ])
    s = summarize(trips)
    assert list(s.by_mode) == list(TransitMode)
    assert s.by_mode[TransitMode.PLANE] == (2, 2000)
    assert s.by_mode[TransitMode.CAR] == (1, 50)
    assert s.by_mode[TransitMode.TRAIN] == (0, 0)
    assert s.by_mode[TransitMode.BOAT] == (0, 0)
    assert s.total == (3, 2050)


# --- summary report (T023) ---------------------------------------------------


def sample_summary(by_year):
    trips, _ = build([
        line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO", miles=2704),
        line(2, "2010-06-01", TransitMode.CAR, "SFO", "LAX", miles=40),
        line(3, "2011-03-01", TransitMode.BOAT, "Portland, OR", "44.43,-110.59", miles=1234.6),
    ])
    return summarize(trips, by_year=by_year)


def test_summarize_by_year_and_under_100():
    s = sample_summary(by_year=True)
    assert s.under_100_count == 1
    assert s.by_year == {
        2010: {TransitMode.PLANE: 2704, TransitMode.TRAIN: 0, TransitMode.BOAT: 0, TransitMode.CAR: 40},
        2011: {TransitMode.PLANE: 0, TransitMode.TRAIN: 0, TransitMode.BOAT: 1234.6, TransitMode.CAR: 0},
    }
    assert {p.query for p in s.places} == {"BOS", "SFO", "LAX", "Portland, OR", "44.43,-110.59"}
    assert sample_summary(by_year=False).by_year == {}


def test_format_summary_layout():
    out = format_summary(sample_summary(by_year=True), by_year=True)
    assert out.startswith("Resolved places\n")
    assert "[airport]" in out and "[lookup]" in out and "[coords]" in out
    assert "Portland, Multnomah County, Oregon, USA (45.5152, -122.6784)  [lookup]" in out
    assert "Trips by mode" in out
    rows = {r.split()[0]: r for r in out.splitlines() if r.startswith("  ") and "trips" in r}
    assert rows["plane"].split()[-2] == "2,704"
    assert rows["boat"].split()[-2] == "1,235"
    assert rows["train"].split()[1] == "0"
    assert rows["total"].split()[-2] == "3,979"
    assert "1 trip is under 100 mi (counted anyway)" in out
    assert "By year" in out
    year_2010 = next(r for r in out.splitlines() if r.strip().startswith("2010"))
    assert year_2010.split() == ["2010", "2,704", "0", "0", "40", "2,744"]


def test_format_summary_omits_optional_parts():
    trips, _ = build([line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO", miles=500)])
    out = format_summary(summarize(trips), by_year=False)
    assert "under 100" not in out
    assert "By year" not in out


def test_summary_is_a_mileage_summary():
    assert isinstance(sample_summary(False), MileageSummary)


# --- repeated routes (002 T002) ----------------------------------------------

BOS_NEAR = Place("42.36,-71.01", 42.36, -71.01, "42.36,-71.01", "coords")


def repeats(lines):
    trips, errors = build_trips(lines, {**PLACES, BOS_NEAR.query: BOS_NEAR}, {})
    assert errors == []
    return route_repeats(trips)


def test_route_repeats_ignore_direction():
    assert repeats([
        line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO"),
        line(2, "2010-01-02", TransitMode.PLANE, "SFO", "BOS"),
        line(3, "2010-01-03", TransitMode.PLANE, "BOS", "SFO"),
    ]) == [0, 1, 2]


def test_route_repeats_ignore_mode():
    assert repeats([
        line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO"),
        line(2, "2010-01-02", TransitMode.CAR, "BOS", "SFO"),
    ]) == [0, 1]


def test_route_repeats_match_nearby_places():
    assert repeats([
        line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO"),
        line(2, "2010-01-02", TransitMode.CAR, "42.36,-71.01", "SFO"),
    ]) == [0, 1]


def test_route_repeats_need_both_endpoints():
    assert repeats([
        line(1, "2010-01-01", TransitMode.PLANE, "BOS", "SFO"),
        line(2, "2010-01-02", TransitMode.PLANE, "BOS", "LAX"),
        line(3, "2010-01-03", TransitMode.PLANE, "SFO", "BOS"),
    ]) == [0, 0, 1]


def test_route_repeats_follow_input_order():
    assert repeats([]) == []
    assert repeats([
        line(1, "2010-01-01", TransitMode.PLANE, "BOS", "LAX"),
        line(2, "2010-01-02", TransitMode.PLANE, "BOS", "SFO"),
        line(3, "2010-01-03", TransitMode.PLANE, "LAX", "BOS"),
        line(4, "2010-01-04", TransitMode.PLANE, "SFO", "BOS"),
    ]) == [0, 0, 1, 1]
