# Data Model: Offset Repeated Routes

These are changes to the [001 data model](../001-trip-animation/data-model.md). Anything not listed here is unchanged.

## TripLine (changed)

| Field | Change |
|-------|--------|
| `round_trip` | **Removed.** An `rt` option is now a line error (see the trip file format contract). |
| `miles_override` | Unchanged. This is now simply the trip's miles. |

## Trip (changed)

| Field | Change |
|-------|--------|
| `round_trip` | **Removed.** |
| `one_way_miles` | **Removed.** It was the same as `miles` once round trips were gone. |
| `miles` | `miles_override`, if given, otherwise the geodesic distance. Each trip is counted once. |

## Repeat index (new, derived)

This is not stored on `Trip`. `route_repeats(trips) -> list[int]` returns one value per trip, in the same order as `trips`, which is sorted by date and then line number.

| Rule | Detail |
|------|--------|
| Place cluster | Each distinct `Place` (by query) joins the first cluster whose first member is within `ROUTE_MATCH_MILES = 10` of it, or starts a new cluster (research D1). |
| Route key | `frozenset({cluster(origin), cluster(destination)})`. Direction and mode are ignored. |
| Repeat index | The number of earlier trips with the same route key. The first trip on a route has index 0. |

## Offset path (new, derived, in map coordinates)

`offset_xy(xy, steps, step) -> list[(x, y)]` is pure. Its input is one trip's projected path from `to_map_xy`.

| Rule | Detail |
|------|--------|
| Steps used | `min(repeat_index, MAX_OFFSET_STEPS = 7)`. When steps is 0, the path is returned unchanged (SC-002). |
| Magnitude | `min(steps, MAX_OFFSET_STEPS) × step_eff`, where `step_eff = min(step, OFFSET_CAP (0.15) × chord length / MAX_OFFSET_STEPS)` and `step = OFFSET_STEP_FRAC (0.005) × map height`. On short routes the step shrinks, so repeats stay distinct and in order. |
| Direction | Perpendicular to the unwrapped chord: north if the route is mostly east–west, otherwise east (research D2). |
| Shape | A smoothed weight `s(min(1, t/0.2, (1−t)/0.2))`, with `s(u) = u²(3 − 2u)`, along the path, so the endpoints don't move and the bend has no corner (research D3). |
| Antimeridian | Unwrap, offset, then wrap back. The result goes on to `split_antimeridian` as before. |

## MileageSummary

The structure doesn't change. A file that used to have an `rt` line now has two lines, and so counts two trips. For files without `rt`, the totals are identical (SC-003).
