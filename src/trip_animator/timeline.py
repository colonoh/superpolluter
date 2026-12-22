"""Frame schedule and map geometry (pure). See research.md R5/R6."""

import math
from dataclasses import dataclass

from trip_animator.trips import TransitMode, Trip

DRAW_SHARE = 0.7  # share of each trip's slot spent drawing the arc; the rest is a pause
ASPECT = 16 / 9
MIN_SPAN_DEG = 5.0
PADDING = 0.10
OFFSET_STEP_FRAC = 0.005  # one repeat step, as a share of the map's height (research D4)
MAX_OFFSET_STEPS = 7  # up to 8 lines per route
OFFSET_CAP = 0.15  # outermost line at most this share of the route's on-map length from the first
OFFSET_RAMP = 0.2  # share of the path at each end where the offset eases back to the endpoint


@dataclass(frozen=True)
class Timeline:
    trip_count: int
    duration_s: float
    fps: int
    hold_s: float

    @property
    def anim_frames(self) -> int:
        return round(self.duration_s * self.fps)

    @property
    def total_frames(self) -> int:
        return self.anim_frames + round(self.hold_s * self.fps)

    def frame(self, i: int) -> tuple[int, float]:
        """(index of the trip being drawn, share of its arc visible, 0..1)."""
        last = self.trip_count - 1
        if i >= self.anim_frames:
            return last, 1.0
        per_trip = self.anim_frames / self.trip_count
        index = min(int(i / per_trip), last)
        within = (i - index * per_trip) / per_trip
        return index, min(1.0, within / DRAW_SHARE)


def counter_values(trips: list[Trip], trip_index: int, progress: float) -> dict[TransitMode, float]:
    values = {m: 0.0 for m in TransitMode}
    for t in trips[:trip_index]:
        values[t.mode] += t.miles
    current = trips[trip_index]
    values[current.mode] += progress * current.miles
    return values


def central_longitude(trips: list[Trip]) -> float:
    """Circular mean of all trip endpoint longitudes, in degrees."""
    lons = [math.radians(p.lon) for t in trips for p in (t.origin, t.destination)]
    return math.degrees(math.atan2(sum(map(math.sin, lons)), sum(map(math.cos, lons))))


def to_map_xy(path, central_lon: float) -> list[tuple[float, float]]:
    """(lon, lat) points to map x/y for a PlateCarree projection centred on central_lon."""
    return [(((lon - central_lon + 180) % 360) - 180, lat) for lon, lat in path]


def offset_xy(xy: list[tuple[float, float]], steps: int, step: float) -> list[tuple[float, float]]:
    """Push a projected path sideways for the steps-th repeat of its route (research D2-D5).

    North for mostly east-west routes, east otherwise, so both directions stack the same way.
    The endpoints stay put; x is unwrapped first and wrapped back after.
    """
    if steps <= 0:
        return xy
    xs = [xy[0][0]]
    for prev, (x, _) in zip(xy, xy[1:]):
        jump = x - prev[0]
        xs.append(xs[-1] + jump - 360 * round(jump / 360))
    dx, dy = xs[-1] - xs[0], xy[-1][1] - xy[0][1]
    chord = math.hypot(dx, dy)
    nx, ny = -dy / chord, dx / chord
    if (ny if abs(dx) >= abs(dy) else nx) < 0:
        nx, ny = -nx, -ny
    size = min(steps, MAX_OFFSET_STEPS) * min(step, OFFSET_CAP * chord / MAX_OFFSET_STEPS)
    last = len(xy) - 1
    out = []
    for i, (x, (_, y)) in enumerate(zip(xs, xy)):
        t = i / last
        u = min(1.0, t / OFFSET_RAMP, (1 - t) / OFFSET_RAMP)
        w = size * u * u * (3 - 2 * u)  # smoothstep: no corner where the ramp meets the flat middle
        out.append((((x + w * nx + 180) % 360) - 180, y + w * ny))
    return out


def split_antimeridian(xy: list[tuple[float, float]]) -> list[list[tuple[float, float]]]:
    """Split a projected path wherever it jumps across the map's edge."""
    segments = [[xy[0]]]
    for prev, point in zip(xy, xy[1:]):
        if abs(point[0] - prev[0]) > 180:
            segments.append([])
        segments[-1].append(point)
    return [s for s in segments if len(s) > 1] or [xy]


def fit_extent(trips: list[Trip], central_lon: float) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1) in map coordinates: all trips, padded, 16:9, at least 5 degrees, inside the globe."""
    points = [p for t in trips for p in to_map_xy(t.path, central_lon)]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w = max((max(xs) - min(xs)) * (1 + 2 * PADDING), MIN_SPAN_DEG)
    h = max((max(ys) - min(ys)) * (1 + 2 * PADDING), MIN_SPAN_DEG)
    w, h = max(w, h * ASPECT), max(h, w / ASPECT)
    w, h = min(w, 360.0), min(h, 180.0)
    cx = min(max(cx, -180 + w / 2), 180 - w / 2)
    cy = min(max(cy, -90 + h / 2), 90 - h / 2)
    return cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
