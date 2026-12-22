# Implementation Plan: Offset Repeated Routes

**Branch**: `002-offset-repeat-routes` | **Date**: 2026-12-22 | **Spec**: [spec.md](./spec.md)

## Summary

Two changes to the existing `trip-animator` CLI:

1. **Offset repeated routes.** After trips are sorted, each trip gets a *repeat index*: the number of earlier trips between the same two places, in either direction and with any mode. Places count as the same when they are within 10 miles of each other. When drawing, a trip's projected path is pushed sideways by `min(index, 4)` steps. The direction is north for east–west routes and east for north–south routes, so A → B and B → A stack on the same side. The offset eases in and out near the ends, so the endpoint dots stay on the real places. The animated line, the moving head and the trail all use the same offset path.
2. **Single-leg trips only.** The `rt` option is removed. The trip file format becomes v2, which is v1 without `rt`. The parser still accepts a `#! trips v1` header. Any `rt` option is reported as an error on its line with a hint to write the return journey as its own line. `Trip.miles` is now simply the one-way miles.

There are no new dependencies. See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.12 with `uv` (unchanged from 001)

**Primary Dependencies**: unchanged: matplotlib, cartopy (and its pyproj), geopy, airportsdata and imageio-ffmpeg. Nothing is added.

**Storage**: none

**Testing**: pytest. The new offset and repeat-index logic is pure and gets unit tests. The existing render integration test covers the drawing.

**Target Platform**: macOS, Linux and Windows desktops

**Project Type**: single-project CLI

**Performance Goals**: none (spec 001). Working out the repeat indices must not noticeably slow a 1,000-trip file: places are clustered once, then each route is a dictionary lookup.

**Constraints**:
- The 1080p frame is unchanged. Offsets are measured as a share of the map's height, so they look the same at any zoom.
- The bundle for one route is at most about 3.5% of the frame's height (SC-004).

**Scale/Scope**: up to about 1,000 trips. About 120 lines change across 4 source files, 3 test files, the README, the sample files and the synthetic data generator.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | Status | How |
|-----------|--------|-----|
| 1. Spec-driven | ✅ | spec.md is done and clarified. tasks.md will follow. |
| 2. Human reviewability | ✅ | No new libraries. The offset is about 20 lines of arithmetic on the existing projected paths. Removing `rt` deletes more code than it adds. |
| 3. Optimise for deletion | ✅ | No new module. `route_repeats` goes into `trips.py` and `offset_xy` into `timeline.py`, each a single function. There are no configuration options: the step and maximum are module constants. |
| 4. Explicit dependencies | ✅ | Both new functions are pure. Their inputs are in their signatures: the trips, the step and the maximum. |
| 5. Contract at the boundary | ✅ | The trip file is a boundary, so removing `rt` gets a new contract version, [trip-file-format v2](./contracts/trip-file-format.md), and v1 files without `rt` still parse. The frame layout changes, so [video-output](./contracts/video-output.md) goes to v2 under its own rule. The CLI contract doesn't change. |
| 6. Test the transformation | ✅ | Unit tests cover the offset geometry (direction, ease-in/out, the shrinking step on short routes, antimeridian), the repeat indices (reversed direction, mixed modes, nearby places, the maximum) and the `rt` error. Matplotlib isn't mocked. |

Post-design re-check: still passes. Nothing goes in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/002-offset-repeat-routes/
├── plan.md              # this file
├── research.md          # decisions D1–D7
├── data-model.md        # changed and new fields
├── quickstart.md        # how to check it by hand
├── contracts/
│   ├── trip-file-format.md   # v2 (changes from v1)
│   └── video-output.md       # v2 (changes from v1)
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/trip_animator/
├── tripfile.py   # remove round_trip; SUPPORTED_VERSIONS = {"v1","v2"}; rt → migration error
├── trips.py      # Trip loses round_trip/one_way_miles; add route_repeats(trips) -> list[int]
├── timeline.py   # add offset_xy(xy, steps, step) and the unwrap/rewrap helpers
└── render.py     # build offset segments once per trip; current line = prefix of same path

tests/unit/
├── test_tripfile.py   # rt now an error; v1 and v2 headers accepted
├── test_trips.py      # drop round-trip tests; add route_repeats tests
└── test_timeline.py   # add offset_xy tests

scripts/make_synthetic.py   # stop emitting rt; write repeat return legs instead
samples/demo.txt, README.md # rt replaced by explicit return lines; header v2
```

**Structure Decision**: this is the existing single-project layout. No new modules or directories.
