from datetime import date

import pytest
from pyproj import Geod

from trip_animator.places import Place
from trip_animator.timeline import (
    Timeline,
    central_longitude,
    counter_values,
    fit_extent,
    split_antimeridian,
    to_map_xy,
)
from trip_animator.trips import TransitMode, Trip


def trip(mode, miles, a, b):
    """a, b = (lon, lat); path = 64 geodesic points."""
    mid = Geod(ellps="WGS84").npts(a[0], a[1], b[0], b[1], 62)
    pa, pb = Place("a", a[1], a[0], "a", "coords"), Place("b", b[1], b[0], "b", "coords")
    return Trip(1, date(2010, 1, 1), mode, False, pa, pb, miles, miles, (a, *mid, b))


LAX, NRT = (-118.4081, 33.9425), (140.3864, 35.7647)
BOS, SFO = (-71.0052, 42.3643), (-122.3750, 37.6190)


# --- Timeline ----------------------------------------------------------------


def test_total_frames():
    assert Timeline(trip_count=5, duration_s=10, fps=30, hold_s=3).total_frames == 390


def test_frame_schedule_70_30_and_hold():
    tl = Timeline(trip_count=2, duration_s=10, fps=30, hold_s=3)  # 150 frames per trip
    assert tl.frame(0) == (0, 0.0)
    idx, p = tl.frame(52)
    assert idx == 0 and p == pytest.approx(52 / 150 / 0.7)
    assert tl.frame(105) == (0, 1.0)  # draw finished at 70% of the slot
    assert tl.frame(149) == (0, 1.0)  # pause
    assert tl.frame(150) == (1, 0.0)
    assert tl.frame(300) == (1, 1.0)  # hold
    assert tl.frame(389) == (1, 1.0)


def test_more_trips_than_frames_still_reaches_every_trip():
    tl = Timeline(trip_count=1000, duration_s=5, fps=30, hold_s=3)
    seen = {tl.frame(i)[0] for i in range(tl.total_frames)}
    assert max(seen) == 999


def test_counter_values():
    trips = [trip(TransitMode.PLANE, 1000, BOS, SFO), trip(TransitMode.CAR, 200, SFO, LAX),
             trip(TransitMode.PLANE, 500, SFO, BOS)]
    v = counter_values(trips, 2, 0.5)
    assert v[TransitMode.PLANE] == 1250
    assert v[TransitMode.CAR] == 200
    assert v[TransitMode.TRAIN] == 0 and v[TransitMode.BOAT] == 0


# --- geometry ----------------------------------------------------------------


def test_central_longitude_circular_mean():
    across_dateline = central_longitude([trip(TransitMode.PLANE, 1, (170, 0), (-170, 0))])
    assert abs(across_dateline) == pytest.approx(180, abs=1e-6)  # +180 and -180 are the same meridian
    assert central_longitude([trip(TransitMode.PLANE, 1, BOS, SFO)]) == pytest.approx(-96.69, abs=0.1)


def test_fit_extent_padding_aspect_and_minimum():
    x0, x1, y0, y1 = fit_extent([trip(TransitMode.CAR, 1, (0, 0), (10, 2))], central_lon=0)
    assert x0 < 0 and x1 > 10  # padded
    assert (x1 - x0) / (y1 - y0) == pytest.approx(16 / 9)
    x0, x1, y0, y1 = fit_extent([trip(TransitMode.CAR, 1, (0, 0), (0.5, 0.5))], central_lon=0)
    assert min(x1 - x0, y1 - y0) >= 5


def test_fit_extent_clamps_to_globe():
    x0, x1, y0, y1 = fit_extent(
        [trip(TransitMode.PLANE, 1, (-170, -80), (170, 80)), trip(TransitMode.PLANE, 1, (0, 85), (0, -85))],
        central_lon=0,
    )
    assert x0 >= -180 and x1 <= 180 and y0 >= -90 and y1 <= 90


def test_split_antimeridian_lax_nrt():
    t = trip(TransitMode.PLANE, 1, LAX, NRT)
    assert len(split_antimeridian(to_map_xy(t.path, 0))) == 2
    pacific = split_antimeridian(to_map_xy(t.path, 180))
    assert len(pacific) == 1 and len(pacific[0]) == 64


def test_split_keeps_continental_route_whole():
    t = trip(TransitMode.PLANE, 1, BOS, SFO)
    assert len(split_antimeridian(to_map_xy(t.path, 0))) == 1
