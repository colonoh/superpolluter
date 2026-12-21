---
description: "Task list for Personal Trip History Animation"
---

# Tasks: Personal Trip History Animation

**Input**: Design documents from `specs/001-trip-animation/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Included. The spec doesn't ask for them, but the plan's test layout and Constitution §6 ("Test the transformation, not the plumbing") do. Within each story, write the tests first and confirm they fail.

**Organization**: tasks are grouped by user story. Each story ends in a checkpoint where it can be validated.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 / US2 / US3, from spec.md
- **Paths**: single project, `src/trip_animator/` and `tests/` at the repository root (plan.md, "Project Structure")

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: a uv project that installs, imports and runs an empty test suite.

- [X] T001 Create `pyproject.toml` and `.python-version`, which pins 3.12, with `uv`.
  - Use the src layout, with package `src/trip_animator/__init__.py` defining `__version__ = "0.1.0"`.
  - Runtime deps: `matplotlib`, `cartopy`, `geopy`, `airportsdata`, `imageio-ffmpeg`.
  - Dev dep: `pytest`.
  - Console script: `trip-animator = "trip_animator.cli:main"`.
  - `[tool.pytest.ini_options]`: register a `network` marker, with `addopts = "-m 'not network'"`.
  - Run `uv sync` and commit `uv.lock`.
- [X] T002 [P] Create `.gitignore` covering `.venv/`, `__pycache__/`, `*.mp4`, `.pytest_cache/`.
- [X] T003 [P] Create the shared test fixtures in `tests/conftest.py`:
  - `today` (a fixed `date(2026, 12, 21)`);
  - `airports`: a small dict shaped like `airportsdata.load("IATA")`, with BOS, SFO, LAX, NRT, DEN;
  - `FakeGeocoder`: a callable `(query) -> list[candidate]`, matching the "Internal callable" shape in contracts/geocoder.md. It records every query it receives, and its per-query candidate lists are configurable. A candidate is a simple object with `latitude`, `longitude`, `address` and `raw` (`{"class": ..., "type": ...}`), matching geopy `Location`.
  - It can also be configured to raise `geopy.exc.GeocoderServiceError` for a query.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: the frozen value types that every module shares. They have no behaviour yet.

**⚠️ CRITICAL**: no user story work can begin until this phase is complete.

- [X] T004 [P] In `src/trip_animator/trips.py`:
  - Define `TransitMode`, an enum with values, accepted spellings, colours and fixed order exactly as [data-model.md](./data-model.md) `TransitMode`.
  - Add a `TransitMode.parse(text) -> TransitMode | None` classmethod for the case-insensitive spellings.
  - Define the frozen dataclasses `Trip` (fields per data-model.md `Trip.line_no`, `Trip.date`, `Trip.mode`, `Trip.round_trip`, `Trip.origin`, `Trip.destination`, `Trip.one_way_miles`, `Trip.miles`, `Trip.path`) and `MileageSummary` (data-model.md `MileageSummary.by_mode`, `MileageSummary.total`, `MileageSummary.by_year`, `MileageSummary.under_100_count`, `MileageSummary.places`).
- [X] T005 [P] In `src/trip_animator/tripfile.py`, define the frozen dataclasses `TripLine` (data-model.md `TripLine.line_no`, `TripLine.date`, `TripLine.mode`, `TripLine.origin`, `TripLine.destination`, `TripLine.round_trip`, `TripLine.miles_override`) and `LineError` (data-model.md `LineError.line_no`, `LineError.message`). Add `LineError.__str__`, which gives `line N: message`, or just `message` when `line_no` is None.
- [X] T006 [P] In `src/trip_animator/places.py`, define the frozen dataclass `Place` (data-model.md `Place.query`, `Place.lat`, `Place.lon`, `Place.label`, `Place.source`, where `source` is a `Literal["coords", "airport", "geocoder"]`).

**Checkpoint**: `uv run python -c "import trip_animator.trips, trip_animator.tripfile, trip_animator.places"` succeeds with no side effects.

---

## Phase 3: User Story 1 - Render my trip history as a video (Priority: P1) 🎯 MVP

**Goal**: a valid trip file goes in, and an MP4 comes out, with trips in date order, mode colours and legend, running per-mode and total mile counters, and a 3 s final hold.

**Independent Test**: [quickstart.md](./quickstart.md) Scenario 1. `uv run trip-animator samples/demo.txt -o /tmp/demo.mp4 --duration 10` exits 0 and writes a video of about 13 s. Its final totals match the hand-computed sums.

### Tests for User Story 1 ⚠️ (write first, confirm they fail)

- [X] T007 [P] [US1] Write the happy-path parser tests in `tests/unit/test_tripfile.py`, covering:
  - the optional `#! trips v1` directive;
  - full-line comments, inline ` #` comments and blank lines;
  - BOM and CRLF;
  - full `YYYY-MM-DD` dates (data-model.md `TripLine.date`);
  - every mode spelling (data-model.md `TransitMode`);
  - `rt` and `miles=N` in either order (data-model.md `TripLine.round_trip`, `TripLine.miles_override`);
  - whitespace trimming of places, and that the line numbers are 1-based source lines.
  - Use the example in [contracts/trip-file-format.md](./contracts/trip-file-format.md) as one fixture.
- [X] T008 [P] [US1] Write the place-resolution tests in `tests/integration/test_places.py`, using `FakeGeocoder`. Cover each resolution rule in contracts/trip-file-format.md ("Place resolution order") and research.md R3:
  - `lat,lon` resolves with `source="coords"` and is never sent to the geocoder.
  - Uppercase known IATA resolves with `source="airport"` and is never sent. Mixed-case `Rye` is sent.
  - Each unique name is sent exactly once, and only the name string is sent (FR-018).
  - Out-of-range coordinates give an error (data-model.md `Place.lat`, `Place.lon`).
  - Candidates within 50 mi of each other resolve to the first.
  - Filtered candidates more than 50 mi apart give an ambiguity error that lists up to 3 candidate addresses (FR-004a).
  - Non-settlement candidates (e.g. `class=amenity`) are filtered out. A raw-only fallback is accepted only when every raw result is within 50 mi of the first.
  - No results give "could not find". A raised `GeocoderServiceError` gives "could not look up".
- [X] T009 [P] [US1] Write the trip-building tests in `tests/unit/test_trips.py`:
  - BOS→SFO geodesic is within 1% of 2,704 mi (SC-002).
  - `miles=N` override and round-trip doubling (data-model.md `Trip.one_way_miles`, `Trip.miles`).
  - The path has 64 points (data-model.md `Trip.path`).
  - Ordering is by `(date, line_no)`.
  - Same-place detection.
  - `summarize()` gives `by_mode` with all four modes present even when one is zero, and `total` equals the sum (data-model.md `MileageSummary.by_mode`, `MileageSummary.total`).
- [X] T010 [P] [US1] Write the pure timeline and geometry tests in `tests/unit/test_timeline.py`:
  - `total_frames` for `duration=10, fps=30, hold=3` is 390 (data-model.md `Timeline.total_frames`).
  - `frame(i)`: 70% draw / 30% pause per trip, with progress clamped to [0,1], and the hold returns `(last, 1.0)` (data-model.md `Timeline.frame(i)`).
  - The counter value at a frame is the completed miles plus `progress × current.miles`.
  - `fit_extent` gives 10% padding, 16:9 aspect, a minimum 5° span and clamps to the globe.
  - `central_longitude` uses the circular mean (trips around ±180° give about 180, not 0).
  - `split_antimeridian` splits the LAX→NRT path into 2 segments when `central_longitude=0`, and gives 1 segment when centred on the Pacific.
- [X] T011 [P] [US1] Write the end-to-end render test in `tests/integration/test_render.py`. Build 5 `Trip`s directly, with no network, and call `render_video(..., duration_s=5)` into `tmp_path`. Assert:
  - the file exists;
  - `imageio_ffmpeg.count_frames_and_secs` returns 240 frames ±1 and about 8 s ([contracts/video-output.md](./contracts/video-output.md));
  - a probe of the stream (`ffmpeg -i` via `imageio_ffmpeg.get_ffmpeg_exe()`, parsing stderr) reports `h264`, `yuv420p` and `1920x1080`.
  - `dict(matplotlib.rcParams)` and `matplotlib.get_backend()` are identical before and after the call (Constitution §4).

### Implementation for User Story 1

- [X] T012 [P] [US1] In `src/trip_animator/tripfile.py`, implement `parse_trip_file(text: str, today: date) -> tuple[list[TripLine], list[LineError]]`. It follows the grammar in contracts/trip-file-format.md and the field rules in data-model.md `TripLine.date`, `TripLine.mode`, `TripLine.origin`, `TripLine.destination`, `TripLine.round_trip`, `TripLine.miles_override`.
  - It collects errors and never raises.
  - In this task, any line that fails the grammar gets one generic `LineError`. US2 (T021) replaces that with the full message catalogue.
- [X] T013 [P] [US1] In `src/trip_animator/places.py`, implement `resolve_places(queries: Iterable[str], geocode: Callable[[str], list], airports: Mapping) -> tuple[dict[str, Place], dict[str, str]]`. It returns the resolved places and an error message for each query that failed.
  - Apply the research.md R3 order, the class/type filter, the 50-mile ambiguity rule and the raw fallback.
  - Read only the response fields listed in [contracts/geocoder.md](./contracts/geocoder.md) (v1). Skip results that are missing `lat`, `lon` or `display_name`, and map any `geopy.exc.GeopyError` per that contract's "Failure mapping" table.
  - Use `pyproj.Geod` for candidate separation.
  - Reject coordinates outside the ranges of data-model.md `Place.lat` and `Place.lon`, using the "Coordinates out of range" message.
  - Error texts must match the "Place not found", "Ambiguous place" and "Lookup unavailable" rows in contracts/trip-file-format.md, without the `line N:` prefix.
  - The function owns no network objects: `geocode` is injected (Constitution §4).
- [X] T014 [P] [US1] In `src/trip_animator/trips.py`, implement two functions:
  - `build_trips(lines, places) -> tuple[list[Trip], list[LineError]]`:
    - fans out each failed query's message to every line that uses it, as a `LineError`;
    - reports same-place lines (identical coordinates);
    - computes `Trip.one_way_miles` (geodesic `pyproj.Geod(ellps="WGS84").inv`, metres → statute miles, or `TripLine.miles_override`), `Trip.miles` and `Trip.path` (origin + `Geod.npts(..., 62)` + destination), per data-model.md;
    - sorts by `(date, line_no)`.
  - `summarize(trips, places, by_year=False) -> MileageSummary`: fills `MileageSummary.by_mode` and `MileageSummary.total`. US3 (T024) fills the rest.
- [X] T015 [P] [US1] In `src/trip_animator/timeline.py`, implement these pure functions per research.md R5/R6:
  - `Timeline(trip_count, duration_s, fps, hold_s)`, with data-model.md `Timeline.total_frames` and `Timeline.frame(i)`;
  - `counter_values(trips, trip_index, progress) -> dict[TransitMode, float]`;
  - `central_longitude(trips)`;
  - `fit_extent(trips, central_lon)`;
  - `split_antimeridian(path_xy)`.
- [X] T016 [US1] In `src/trip_animator/render.py`, implement `render_video(trips, summary, out_path, duration_s, fps=30, hold_s=3, progress=None)`. This depends on T014 and T015.
  - Touch no process-wide matplotlib state (Constitution §4; research.md R2): don't use `pyplot` or `matplotlib.use()`. Build `matplotlib.figure.Figure(figsize=..., dpi=100)` and attach `FigureCanvasAgg(fig)`. Wrap the `FFMpegWriter.saving()` block in `with matplotlib.rc_context({"animation.ffmpeg_path": imageio_ffmpeg.get_ffmpeg_exe()})`.
  - Set up a 19.2×10.8 in figure at 100 dpi with a `PlateCarree(central_longitude=...)` axes covering the whole figure. Use the light-grey land, white water, coastlines and borders (research.md R7), drawn once.
  - Project every `Trip.path` once and split it at the antimeridian.
  - Draw completed trips as one `LineCollection` per mode, with endpoint dots, at the opacity and widths in contracts/video-output.md. Draw the current trip at full alpha with a leading dot.
  - The counter panel at top left (swatch, mode, miles; plus total) doubles as the legend. The date sits at top right as `YYYY-MM-DD`.
  - During the hold, the counters show `summary` values exactly.
  - Write with `FFMpegWriter(fps, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])`.
  - Call `progress(i, total)` if one is given.
  - The layout follows contracts/video-output.md.
- [X] T017 [US1] In `src/trip_animator/cli.py`, implement `main(argv=None, *, geocode=None, airports=None, today=None) -> int`. This depends on T012–T016.
  - Use argparse with `TRIP_FILE`, `-o/--output`, `--duration` (5–3600) and `--user-agent`, per [contracts/cli.md](./contracts/cli.md).
  - Build the real dependencies only when none are injected:
    - `geopy.geocoders.Nominatim(user_agent=...)`, wrapped in `RateLimiter(min_delay_seconds=1)` and called with `exactly_one=False, limit=5`;
    - `airportsdata.load("IATA")`;
    - `date.today()`.
  - Pipeline: parse → resolve unique place strings → build → if any errors, print each to stderr as `error: <LineError>` in line order, and return 1.
  - Otherwise, summarize, render with a simple stderr progress line, print the output path and return 0.
  - Return 2 for an unreadable file (argparse handles bad args). Return 3 if rendering or encoding raises.
  - `main` ends with `sys.exit(main())` only under `if __name__ == "__main__"`; the console script calls `main` directly.
- [X] T018 [P] [US1] Create `samples/demo.txt` with the exact content of quickstart.md Scenario 1.

**Checkpoint**: `uv run pytest` passes, and quickstart.md Scenario 1 produces a playable video whose final totals match the trips. This is the MVP.

---

## Phase 4: User Story 2 - Get clear feedback on my trip file (Priority: P2)

**Goal**: every invalid line is reported with its line number and a specific, plain-language reason in a single run, and no video is produced.

**Independent Test**: [quickstart.md](./quickstart.md) Scenario 2. `samples/bad.txt` gives exactly 7 `error:` lines (lines 1–7, including the "Springfield" ambiguity), exit code 1, and no video.

### Tests for User Story 2 ⚠️

- [X] T019 [P] [US2] Add error-catalogue tests to `tests/unit/test_tripfile.py`. Write one test per row of the "Validation errors" table in contracts/trip-file-format.md, asserting the exact message pattern and line number:
  - too few fields; bad date, including partial dates `2011-06` and `2011`; future date (data-model.md `TripLine.date`);
  - unknown mode (data-model.md `TransitMode`);
  - empty origin or destination (data-model.md `TripLine.origin`, `TripLine.destination`);
  - unknown option; bad or non-positive miles (data-model.md `TripLine.miles_override`); duplicate option;
  - file-level `unsupported trip file version`, and `no trips found` (data-model.md `LineError.line_no` = None).
  - Also assert that a file with 5 different bad lines returns all 5 errors in one call (SC-003).
- [X] T020 [P] [US2] Write the CLI tests in `tests/integration/test_cli.py`. Call `main([...], geocode=FakeGeocoder(...), airports=..., today=...)` with `capsys` and `tmp_path`, and check:
  - The quickstart.md Scenario 2 file gives 7 stderr lines prefixed `error: line N:` in ascending order. Line 7 names "Springfield" as ambiguous, with the fake returning Illinois/Massachusetts/Missouri candidates. The return value is 1 and no `.mp4` is created.
  - A missing file returns 2.
  - `--check` on a valid file returns 0 and writes no `.mp4`.

### Implementation for User Story 2

- [X] T021 [US2] In `src/trip_animator/tripfile.py`, replace the generic grammar error from T012 with the full catalogue from contracts/trip-file-format.md. Use one specific message per condition and report every problem on a line, not just the first. Coordinate range checks stay in `places.py`; see T013.
- [X] T022 [US2] In `src/trip_animator/cli.py`, add `--check`, which runs validation, place resolution and summary but skips rendering (contracts/cli.md). Make sure parse errors and place/trip errors are merged and sorted by `(line_no or 0)`, and printed all together before returning 1.

**Checkpoint**: `uv run pytest` passes, and quickstart.md Scenario 2 behaves as documented. US1 still works.

---

## Phase 5: User Story 3 - See a text summary of my miles (Priority: P3)

**Goal**: a printed summary of resolved places, trips and miles per mode and in total, a count of trips under 100 mi, and an optional breakdown by year. It always agrees with the video's final frame.

**Independent Test**: [quickstart.md](./quickstart.md) Scenario 3. `uv run trip-animator samples/demo.txt --check --by-year` prints the table in contracts/cli.md, with rows for 2007, 2009, 2011, 2014, 2016 and 2018, and each year's columns sum to its total.

### Tests for User Story 3 ⚠️

- [X] T023 [P] [US3] Add summary tests to `tests/unit/test_trips.py`:
  - `summarize(..., by_year=True)` fills `MileageSummary.by_year` per data-model.md, and `MileageSummary.under_100_count` counts trips with `Trip.miles < 100`;
  - `format_summary()` output matches the layout in contracts/cli.md: the "Resolved places" block with `[airport]` / `[lookup]` / `[coords]` tags, whole-mile numbers with thousands separators, an under-100 line only when the count is above 0, and the by-year table only when requested.

### Implementation for User Story 3

- [X] T024 [US3] In `src/trip_animator/trips.py`, extend `summarize` to fill `MileageSummary.by_year`, `MileageSummary.under_100_count` and `MileageSummary.places`, and add `format_summary(summary, by_year: bool) -> str` per contracts/cli.md.
- [X] T025 [US3] In `src/trip_animator/cli.py`, add the `--by-year` flag and print `format_summary(...)` to stdout after validation succeeds and before rendering, in both normal and `--check` mode. Pass the same `MileageSummary` object to `render_video`, so the printed totals and the totals in the final frame are identical (SC-002).

**Checkpoint**: all three stories work. `uv run pytest` passes, and quickstart.md Scenarios 1–3 behave as documented.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T026 [P] Create `scripts/make_synthetic.py`. It takes `N` and an optional `--seed`, and prints a valid v1 trip file of N trips to stdout, using only IATA codes from `airportsdata`, mixed modes and ascending dates across 2006–2026 (quickstart.md Scenario 5).
- [X] T027 [P] Add an opt-in real-service test in `tests/integration/test_places_network.py`, marked `@pytest.mark.network`. With the real Nominatim, `"Denver, CO"` resolves near (39.74, -104.99), and `"Springfield"` returns an ambiguity error. It also asserts that raw results still carry every field listed under "Response: fields we read" in contracts/geocoder.md, as a drift check on that contract (v1).
- [X] T028 [P] Write `README.md` covering:
  - install and run (`uv sync`, `uv run trip-animator ...`);
  - a link to contracts/trip-file-format.md with a short example;
  - an "ambiguous places" tip (add a state or country, or use coordinates);
  - a privacy note (only place names are sent to OpenStreetMap Nominatim; coordinates and airport codes stay local);
  - a note that the basemap downloads on first run.
- [X] T029 Constitution review across `src/trip_animator/`:
  - each module is under about 200 lines;
  - there are no import-time side effects (`python -X importtime` shows no network or matplotlib backend setup);
  - every external dependency is injected or built only in `cli.py`.
  - Fix any violations.
- [X] T030 Run [quickstart.md](./quickstart.md) Scenarios 1–5 by hand, including the 500-trip render (SC-005: readable counters and date in spot-checked frames). Fix any mismatches between the results and the documentation.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none.
- **Foundational (Phase 2)**: needs T001. It blocks all user stories.
- **US1 (Phase 3)**: needs Phase 2. This is the MVP.
- **US2 (Phase 4)**: needs Phase 2. Its tests can be written in parallel with US1. Implementation edits `tripfile.py` and `cli.py`, so it should follow T012 and T017.
- **US3 (Phase 5)**: needs Phase 2. Implementation extends `trips.py` and `cli.py`, so it should follow T014 and T017.
- **Polish (Phase 6)**: after the desired stories. T026–T028 can run at any time after Setup.

### Within User Story 1

```text
T007–T011 (tests, parallel)
   ├─ T012 tripfile ─┐
   ├─ T013 places  ──┼─▶ T014 trips ─┐
   │                 │               ├─▶ T016 render ─▶ T017 cli
   └─ T015 timeline ─┴───────────────┘
T018 sample (any time)
```

T012, T013 and T015 are independent. T014 imports `Place` and `TripLine` (Phase 2), so it can also start in parallel; it only needs T013's *output* type.

### Parallel Opportunities

- **Phase 1**: T002 and T003.
- **Phase 2**: T004, T005 and T006 (three different files).
- **US1 tests**: T007–T011 (five different files).
- **US1 implementation**: T012, T013, T014 and T015 (four different modules), plus T018.
- **US2 tests**: T019 and T020.
- **Polish**: T026, T027 and T028.

---

## Parallel Example: User Story 1

```bash
# Tests first, all at once:
Task: "Happy-path parser tests in tests/unit/test_tripfile.py"
Task: "Place-resolution tests in tests/integration/test_places.py"
Task: "Trip-building tests in tests/unit/test_trips.py"
Task: "Timeline/geometry tests in tests/unit/test_timeline.py"
Task: "End-to-end render test in tests/integration/test_render.py"

# Then the independent modules, all at once:
Task: "parse_trip_file in src/trip_animator/tripfile.py"
Task: "resolve_places in src/trip_animator/places.py"
Task: "build_trips/summarize in src/trip_animator/trips.py"
Task: "Timeline + geometry in src/trip_animator/timeline.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 (Setup), then Phase 2 (Foundational).
2. Phase 3 (US1): tests T007–T011, then T012–T018.
3. **Stop and validate**: run quickstart.md Scenario 1 and watch the video.

### Incremental Delivery

1. US1: a working video, with a generic error for bad grammar.
2. US2: precise per-line errors and `--check`, which makes it practical to type in 20 years of trips.
3. US3: the printed summary and the by-year breakdown.
4. Polish: synthetic scale test, README and the constitution review.

---

## Notes

- [P] = a different file, with no dependency on an incomplete task.
- The data-model.md `Entity.field` citations are the canonical source for constraints. Tasks don't restate them.
- Commit after each task or checkpoint.
- Never call the real geocoder in default test runs. Only `-m network` tests may.

## Implementation Notes (2026-12-21)

Where the code differs from the task text above:

- **`TransitMode` lives in `tripfile.py`**, not `trips.py` (T004). Defining it in `trips.py` created an import cycle: `trips` needs `LineError`, and `tripfile` needs `TransitMode`. `trips.py` re-exports it, so `from trip_animator.trips import TransitMode` still works.
- **Signatures**: `build_trips(lines, places, place_errors)` takes the per-query error map explicitly (T014). `summarize(trips, by_year=False)` takes no `places` argument (T014/T024), because the trips already carry their resolved `Place`s.
- **T012 and T021 were done together**: the parser was written with the full error catalogue from the start, so the generic-error stage was skipped.
- **Ambiguity rule refinement** (found with real Nominatim data during T030): candidates whose name parts are a strict subset of another candidate's are dropped before the 50-mile check. These are regions enclosing the place, e.g. "Pas-de-Calais, …" for "Calais, France". This is covered by `test_enclosing_region_is_not_a_rival_place`.
- **Trail styling**: 0.35 opacity and 1.2 px made short trips invisible. Trails are now 0.6 opacity and 2 px, with endpoint dots, and every trip joins the trail during the final hold. contracts/video-output.md and research.md R6 are updated.

