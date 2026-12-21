# Implementation Plan: Personal Trip History Animation

**Branch**: `001-trip-animation` | **Date**: 2026-12-21 | **Spec**: [spec.md](./spec.md)

## Summary

This is a command-line tool, `trip-animator`.

1. It reads a hand-written, pipe-separated trip file and validates every line up front.
2. It resolves places. Coordinates and airport codes are resolved offline; any other place name is looked up online, and only the name is sent.
3. It computes geodesic miles. Round trips count double, and a mileage given in the file replaces the computed distance.
4. It renders a 1080p H.264 MP4 of the trips in date order on an auto-fitted map, with running mile counters for plane, train, boat and car, and prints a matching summary.

The stack is Python, matplotlib, cartopy, geopy (Nominatim) and imageio-ffmpeg. See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.12, managed with `uv`, with a lockfile

**Primary Dependencies**:
- `matplotlib` for drawing and the FFMpegWriter
- `cartopy` for the basemap and projections; it also brings `pyproj` for geodesics and `shapely`
- `geopy` for the Nominatim client and rate limiting
- `airportsdata` for the offline IATA table
- `imageio-ffmpeg` for the bundled ffmpeg binary

**Storage**: none. The input is a text file and the output is an MP4. Nothing is cached between runs.

**Testing**: pytest. A `network` marker covers the opt-in real-geocoder test.

**Target Platform**: macOS, Linux and Windows desktops, wherever `uv` runs.

**Project Type**: single-project CLI.

**Performance Goals**: none. The spec sets no performance targets.

**Constraints**:
- Only place names leave the machine (FR-018).
- Nominatim allows at most 1 request per second.
- The output must play in default OS and phone players (SC-006).

**Scale/Scope**:
- One user.
- Up to about 1,000 trips.
- About 600–800 lines of source across 6 modules.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | How the plan complies |
|-----------|--------|-----------------------|
| 1. Spec-driven development | ✅ | The spec and clarifications are done. The plan comes before tasks and implementation. |
| 2. Human reviewability / prefer libraries | ✅ | Existing libraries handle maps (cartopy), geocoding and rate limiting (geopy), airports (airportsdata), geodesics (pyproj) and encoding (matplotlib + imageio-ffmpeg). Our own code is only parsing, pacing and drawing glue. |
| 3. Optimise for deletion | ✅ | There are six flat modules, each with one job and each under about 200 lines. There are no plugin or abstraction layers; transit modes are a plain enum. |
| 4. Explicit dependencies | ✅ | The geocoder, the airport table and "today" are passed into functions as parameters, with no module-level singletons. `cli.py` is the only place that builds real instances. There are no side effects at import time. Rendering touches no process-wide matplotlib state: it builds a `matplotlib.figure.Figure` directly with an explicit Agg canvas (no `pyplot`, no `matplotlib.use`), and sets the ffmpeg path only inside a `matplotlib.rc_context`, which restores the settings afterwards. |
| 5. Contract at the boundary | ✅ | Every boundary has a versioned contract: the trip file (`#! trips v1`, [trip-file-format.md](./contracts/trip-file-format.md)), the CLI ([cli.md](./contracts/cli.md), v1), the video file ([video-output.md](./contracts/video-output.md), v1) and the Nominatim HTTP service ([geocoder.md](./contracts/geocoder.md), v1, which pins the request parameters and the response fields we read). `places.py` owns the geocoder reconciliation, so nothing beyond it depends on geopy types. |
| 6. Test the transformation | ✅ | Unit tests cover parse, miles, timeline and extent. Integration tests cover the geocoder boundary with a fake (we don't own Nominatim), plus one real short render. |

**Post-design re-check**: ✅ No violations, and nothing to record under Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/001-trip-animation/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── trip-file-format.md
│   ├── cli.md
│   ├── video-output.md
│   └── geocoder.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
pyproject.toml           # uv project; console script trip-animator = trip_animator.cli:main
src/trip_animator/
├── tripfile.py          # TransitMode, parse + validate text → TripLine[], LineError[]   (pure)
├── places.py            # resolve(queries, geocode_fn, airports) → Place map, errors (incl. ambiguity)
├── trips.py             # Trip, build_trips, miles, MileageSummary, format_summary (pure; re-exports TransitMode)
├── timeline.py          # frame schedule + extent fit + antimeridian split (pure)
├── render.py            # matplotlib/cartopy drawing + FFMpegWriter
└── cli.py               # argparse, wiring real geocoder/airports/today, exit codes
scripts/
└── make_synthetic.py    # synthetic N-trip file for the scale check
samples/
└── demo.txt
tests/
├── unit/
│   ├── test_tripfile.py
│   ├── test_trips.py
│   └── test_timeline.py
└── integration/
    ├── test_places.py   # fake geocoder: privacy + dedupe + failure mapping
    ├── test_cli.py      # --check end to end, exit codes, error output
    └── test_render.py   # short real render; frame count / duration
```

**Structure Decision**: a single project in the `src/` layout. There are no `models/` or `services/` layers, because the domain is small enough that each module holds both its types and its functions (Constitution §3).

## Complexity Tracking

No constitution violations to record.
