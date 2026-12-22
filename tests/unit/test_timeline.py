import math
from datetime import date

import pytest
from pyproj import Geod

from trip_animator.places import Place
from trip_animator.timeline import (
    MAX_OFFSET_STEPS,
    OFFSET_CAP,
    Timeline,
    central_longitude,
    counter_values,
    fit_extent,
    offset_xy,
    split_antimeridian,
    to_map_xy,
)
from trip_animator.trips import TransitMode, Trip


def trip(mode, miles, a, b):
    """a, b = (lon, lat); path = 64 geodesic points."""
    mid = Geod(ellps="WGS84").npts(a[0], a[1], b[0], b[1], 62)
    pa, pb = Place("a", a[1], a[0], "a", "coords"), Place("b", b[1], b[0], "b", "coords")
    return Trip(1, date(2010, 1, 1), mode, pa, pb, miles, (a, *mid, b))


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


# --- offset repeated routes (002 T003) ----------------------------------------

STEP = 0.2
PROVIDENCE, BOSTON = (-71.41, 41.82), (-71.06, 42.36)


def xy(a, b, central=0):
    return to_map_xy(trip(TransitMode.PLANE, 1, a, b).path, central)


def mid_shift(a, b, steps, step=STEP):
    path = xy(a, b)
    moved = offset_xy(path, steps, step)
    i = len(path) // 2
    return moved[i][0] - path[i][0], moved[i][1] - path[i][1]


def test_offset_zero_steps_is_unchanged():
    path = xy(BOS, SFO)
    assert offset_xy(path, 0, STEP) == path


@pytest.mark.parametrize("steps", [1, 3, 7, 20])
def test_offset_keeps_endpoints(steps):
    path = xy(BOS, SFO)
    moved = offset_xy(path, steps, STEP)
    assert len(moved) == len(path)
    assert moved[0] == pytest.approx(path[0]) and moved[-1] == pytest.approx(path[-1])


def test_east_west_route_moves_north_by_steps():
    dx, dy = mid_shift(BOS, SFO, 2)
    chord = math.hypot(SFO[0] - BOS[0], SFO[1] - BOS[1])
    # the shift is perpendicular to the chord, with length steps * step
    assert math.hypot(dx, dy) == pytest.approx(2 * STEP, abs=1e-9)
    assert dy > 0
    assert dx * (SFO[0] - BOS[0]) + dy * (SFO[1] - BOS[1]) == pytest.approx(0, abs=1e-9 * chord)


def test_offset_side_does_not_depend_on_direction():
    assert mid_shift(BOS, SFO, 1) == pytest.approx(mid_shift(SFO, BOS, 1))


def test_north_south_route_moves_east_both_ways():
    assert mid_shift(BOSTON, PROVIDENCE, 1, step=0.001)[0] > 0
    assert mid_shift(PROVIDENCE, BOSTON, 1, step=0.001)[0] > 0


def test_offset_eases_in_without_corners():
    path = xy(BOS, SFO)
    moved = offset_xy(path, 3, STEP)
    shift = [math.hypot(m[0] - p[0], m[1] - p[1]) for p, m in zip(path, moved)]
    ramp = [b - a for a, b in zip(shift, shift[1:])][: round(0.2 * (len(path) - 1))]
    # the shift grows slowly at both ends of the ramp and fastest in its middle (smoothstep)
    assert ramp[0] < max(ramp) / 2 and ramp[-1] < max(ramp) / 2
    assert shift[len(path) // 2] == pytest.approx(3 * STEP)


def test_steps_beyond_maximum_use_outermost_line():
    path = xy(BOS, SFO)
    assert offset_xy(path, MAX_OFFSET_STEPS + 5, STEP) == offset_xy(path, MAX_OFFSET_STEPS, STEP)


def test_short_route_shrinks_the_step_but_keeps_lines_apart():
    chord = math.hypot(PROVIDENCE[0] - BOSTON[0], PROVIDENCE[1] - BOSTON[1])
    step = 1.0  # far larger than OFFSET_CAP * chord / MAX_OFFSET_STEPS
    shifts = [math.hypot(*mid_shift(BOSTON, PROVIDENCE, k, step)) for k in range(1, MAX_OFFSET_STEPS + 1)]
    assert all(b > a for a, b in zip(shifts, shifts[1:]))
    gaps = [b - a for a, b in zip([0, *shifts], shifts)]
    assert gaps == pytest.approx([gaps[0]] * len(gaps), rel=1e-6)
    assert shifts[-1] == pytest.approx(OFFSET_CAP * chord, rel=1e-6)


def test_offset_across_antimeridian_stays_split_cleanly():
    path = xy(LAX, NRT)
    segments = split_antimeridian(offset_xy(path, 3, STEP))
    assert len(segments) == 2
    assert all(abs(q[0] - p[0]) <= 180 for s in segments for p, q in zip(s, s[1:]))
