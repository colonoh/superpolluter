---
description: "Task list for Offset Repeated Routes"
---

# Tasks: Offset Repeated Routes

**Input**: Design documents from `specs/002-offset-repeat-routes/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. The spec doesn't ask for them, but Constitution §6 ("Test the transformation, not the plumbing") and plan.md's Constitution Check both do. Within each story, write the tests first and confirm they fail.

**Organization**: Tasks are grouped by user story. US1 (offsets) doesn't depend on US2 (removing `rt`). Either can ship first.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: the user story the task belongs to (US1, US2)
- **Paths**: single project, `src/trip_animator/` and `tests/` at the repository root (plan.md, "Project Structure")

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: confirm the baseline before changing anything.

- [X] T001 Run `uv sync` and `uv run pytest` from the repository root and confirm the existing suite passes. Record any pre-existing failure before starting, so it isn't blamed on this feature.

---

## Phase 2: Foundational (Blocking Prerequisites)

None. There are no new modules, dependencies or shared types. Each story changes its own functions, so after T001 both stories can start.

---

## Phase 3: User Story 1 - See every repeat of a route as its own line (Priority: P1) 🎯 MVP

**Goal**: Trips between the same two places are drawn as a bundle of parallel lines instead of on top of each other (spec FR-001 to FR-008).

**Independent Test**: quickstart.md Scenario 2. The final frame shows three parallel BOS–SFO lines stacked to the north, JFK–ORD unchanged, and the two Seattle–San Diego lines side by side, the second east of the first.

### Tests for User Story 1 ⚠️ (write first, confirm they fail)

- [X] T002 [P] [US1] Add `route_repeats` tests to `tests/unit/test_trips.py`. Build `Trip`s with the module's existing `build()` helper and the places already defined there, adding a `BOS_NEAR = Place("42.36,-71.01", 42.36, -71.01, ...)` coords place. Cover the data-model.md "Repeat index" rules:
  - BOS→SFO, SFO→BOS, BOS→SFO gives `[0, 1, 2]`, because direction is ignored;
  - a plane and a car between the same places share a route, because mode is ignored;
  - `BOS_NEAR`→SFO after BOS→SFO gives index 1, because the places are within `ROUTE_MATCH_MILES`;
  - BOS→SFO and BOS→LAX both give 0, because they share only one endpoint;
  - the result has one value per trip, in the order of the input list.
- [X] T003 [P] [US1] Add `offset_xy` tests to `tests/unit/test_timeline.py`, using the existing `trip()` helper and `to_map_xy`. Cover the data-model.md "Offset path" rules and research.md D2 to D5:
  - `steps=0` returns the input unchanged (SC-002);
  - the first and last points are unchanged for any `steps` (FR-007);
  - BOS→SFO, which runs east–west, moves north. Its midpoint's y increases by `steps × step`, give or take 1e-9;
  - SFO→BOS gives the same offset side as BOS→SFO;
  - a mostly north–south route, Boston (-71.06, 42.36) to Providence (-71.41, 41.82), moves east (x increases) for both directions;
  - `steps` greater than `MAX_OFFSET_STEPS` gives the same path as `MAX_OFFSET_STEPS`;
  - for a short route, where `0.15 × chord / MAX_OFFSET_STEPS < step`, steps 1 to 7 give strictly increasing midpoint offsets, evenly spaced, and the `MAX_OFFSET_STEPS` offset equals `0.15 ×` the chord length (FR-002);
  - LAX→NRT, which crosses the antimeridian, passed through `split_antimeridian` after offsetting, still gives exactly 2 segments, and no step within a segment jumps more than 180 in x.
- [X] T004 [P] [US1] Extend `tests/integration/test_render.py` by adding a second render test. It renders 3 trips on the same route (A→B, B→A, A→B) plus one unrelated trip with `duration_s=3`, and asserts that the MP4 exists and ffprobe reports 1920×1080 at the same frame count rule as the existing test. Reuse `make_trip`, giving all three repeat trips the same coordinates for A and B.

### Implementation for User Story 1

- [X] T005 [P] [US1] Implement `route_repeats(trips: list[Trip]) -> list[int]` in `src/trip_animator/trips.py`, following data-model.md "Repeat index" and research.md D1:
  - add a module constant `ROUTE_MATCH_MILES = 10`;
  - cluster the distinct `Place`s, keyed by `query`, against the first member of each cluster using `_GEOD.inv`;
  - the route key is a `frozenset` of the two cluster ids;
  - count earlier trips per key.

  Add it to `__all__`. Leave `build_trips` unchanged.
- [X] T006 [P] [US1] Implement `offset_xy(xy, steps: int, step: float) -> list[tuple[float, float]]` in `src/trip_animator/timeline.py`, following data-model.md "Offset path" and research.md D2 to D5:
  - add module constants `OFFSET_STEP_FRAC = 0.005`, `MAX_OFFSET_STEPS = 7`, `OFFSET_CAP = 0.15` and `OFFSET_RAMP = 0.2`;
  - unwrap x, then compute the chord and normal and orient it north or east;
  - magnitude is `min(steps, MAX_OFFSET_STEPS) × step_eff`, where `step_eff = min(step, OFFSET_CAP × chord / MAX_OFFSET_STEPS)`, so short routes get a smaller step rather than a clamped total;
  - apply the smoothed ramp weight (research D3), then re-wrap x into [-180, 180);
  - return the input unchanged when `steps == 0`.

  Keep it a pure function with no matplotlib import.
- [X] T007 [US1] Wire the offsets into `src/trip_animator/render.py` (depends on T005 and T006):
  - compute `extent = fit_extent(trips, central)` once and use it for both `ax.set_extent` and `step = OFFSET_STEP_FRAC × (extent[3] − extent[2])`;
  - compute `repeats = route_repeats(trips)`;
  - build `offset = [offset_xy(to_map_xy(t.path, central), r, step) for t, r in zip(trips, repeats)]` and `segments = [split_antimeridian(xy) for xy in offset]`;
  - change `_visible_part` to take the trip's precomputed offset path, `_visible_part(offset[index], share)`, and return `split_antimeridian(xy[:max(2, ceil(share × len(xy)))])`, so the current line and head follow the trail path (FR-006).

  Endpoint dots keep using the segment ends, which `offset_xy` leaves at the true places (FR-007).
- [X] T008 [US1] Update the module docstring in `src/trip_animator/render.py` to cite `specs/002-offset-repeat-routes/contracts/video-output.md` (v2) instead of the 001 contract. Run `uv run pytest` to confirm T002 to T004 now pass and nothing else broke.

**Checkpoint**: quickstart.md Scenario 2 passes by eye. This is the MVP. It works even if `rt` is still accepted, because round trips are then still drawn once.

---

## Phase 4: User Story 2 - One line is one trip (Priority: P2)

**Goal**: The `rt` option is removed. Every line is one single-leg trip, old files that use `rt` get a clear error, and the format is v2 (spec FR-009 to FR-012, contracts/trip-file-format.md).

**Independent Test**: quickstart.md Scenarios 3 and 4. An `rt` line is reported with its line number and no video is made. `samples/demo.txt --check` shows one trip per line.

### Tests for User Story 2 ⚠️ (write first, confirm they fail)

- [X] T009 [P] [US2] Update `tests/unit/test_tripfile.py` to match contracts/trip-file-format.md v2:
  - replace the contract example at the top with the v2 example, two car lines and `#! trips v2`, and fix `test_contract_example_parses_cleanly`'s expected line numbers and assertions. Drop every `round_trip` assertion, since data-model.md `TripLine.round_trip` is removed;
  - change `test_options_in_any_order` to a `miles=` only case, and add a new test that `rt`, `RT` and `miles=5 | rt` each give exactly `line 1: round trips are no longer supported; write the return journey as its own line`;
  - add a test that one file with `rt` on lines 2 and 4 reports both in one run (SC-005);
  - update the expected messages: unknown option `(expected miles=N)`, duplicate option `option "miles" given more than once`, and unsupported version: `v3` gives `(this tool reads v1 and v2)`;
  - add a test that `#! trips v1` and `#! trips v2` headers both parse without errors.
- [X] T010 [P] [US2] Update `tests/unit/test_trips.py`:
  - change the `line()` helper to `line(n, d, mode, o, dest, miles=None)` and build `TripLine(n, date, mode, o, dest, miles)`;
  - in `test_bos_sfo_geodesic_within_one_percent`, assert on `trip.miles` only;
  - replace `test_override_and_round_trip_doubling` with `test_override_counts_once`: the override gives exactly that many miles, and no override gives the geodesic distance (data-model.md `Trip.miles`);
  - add a test that `summarize` of N trips gives `total[0] == N` (SC-006).
- [X] T011 [P] [US2] Update the `Trip(...)` constructors in the `trip()` helper in `tests/unit/test_timeline.py` and `make_trip()` in `tests/integration/test_render.py`. Drop the `round_trip` (`False`) and `one_way_miles` arguments, giving `Trip(n, date, mode, pa, pb, miles, path)` (data-model.md `Trip.round_trip` and `Trip.one_way_miles` removed).

### Implementation for User Story 2

- [X] T012 [US2] In `src/trip_animator/tripfile.py`:
  - remove `TripLine.round_trip` (data-model.md `TripLine.round_trip`);
  - replace `SUPPORTED_VERSION` with `SUPPORTED_VERSIONS = ("v1", "v2")` and update the unsupported-version message;
  - in `_parse_options`, accept only `miles=N`. Any option equal to `rt` (case-insensitive) adds the round-trip error from contracts/trip-file-format.md, and anything else gives `unknown option "X" (expected miles=N)`. `_parse_options` now returns only `miles`;
  - update the module docstring to cite `specs/002-offset-repeat-routes/contracts/trip-file-format.md`.
- [X] T013 [US2] In `src/trip_animator/trips.py` (depends on T012):
  - remove `Trip.round_trip` and `Trip.one_way_miles`, per data-model.md "Trip (changed)";
  - in `build_trips`, set `miles = line.miles_override if line.miles_override is not None else geodesic` (data-model.md `Trip.miles`), and construct `Trip(line.line_no, line.date, line.mode, origin, dest, miles, path)`.

  If T005 is already done, check that `route_repeats` doesn't refer to the removed fields.
- [X] T014 [P] [US2] In `scripts/make_synthetic.py`:
  - print `#! trips v2`, and update the docstring to say v2;
  - replace the `" | rt"` option with an explicit return line. With probability 0.3, after printing a trip, also print `destination → origin` with the same mode, 1–14 days later and capped at `END`, counting it towards `n` so the file still has exactly `n` trip lines.
- [X] T015 [P] [US2] In `samples/demo.txt`, change the header to `#! trips v2` and replace the `rt` line with two lines: `2009-08-12 | car | Boston, MA | Portland, ME` and `2009-08-14 | car | Portland, ME | Boston, MA`. Make the same two changes to the untracked `demo.txt` in the repository root (its `rt` is on line 8), leaving its other lines alone.
- [X] T016 [P] [US2] In `README.md`:
  - change the format example's header to `#! trips v2` and replace its `rt` line with an outbound line and a return line;
  - delete the "`rt` marks a round trip, which counts double" bullet, and add a sentence saying that a return journey is its own line and that old files using `rt` get an error explaining this;
  - link the format to `specs/002-offset-repeat-routes/contracts/trip-file-format.md`;
  - add one sentence saying that repeated trips on the same route are drawn as stacked parallel lines.
- [X] T017 [US2] Run `uv run pytest`, then quickstart.md Scenarios 3 and 4. Confirm the `rt` error, the non-zero exit and that `samples/demo.txt --check` lists one trip per line.

**Checkpoint**: both stories are complete. `rt` is gone from the code, tests, samples, README and generator (`grep -rnw rt src tests samples scripts README.md` finds only the error message and its tests).

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T018 [P] Add a one-line "Superseded by specs/002-offset-repeat-routes/contracts/…" note at the top of `specs/001-trip-animation/contracts/trip-file-format.md` and `specs/001-trip-animation/contracts/video-output.md`. Leave the rest of those files unchanged as history (Constitution §5).
- [X] T019 Run quickstart.md Scenario 5, the 1,000-trip synthetic render. Confirm that it renders and that, by eye, busy routes show at most 8 stacked lines in a band no wider than about 3.5% of the frame's height (SC-004).
- [X] T020 Run the full `uv run pytest` and `uv run trip-animator samples/demo.txt` one last time. Regenerate `demo.mp4` only if the project keeps it in sync with the sample.

---

## Dependencies & Execution Order

- **Setup (T001)**: comes first.
- **US1 (T002–T008)**: starts after T001. T002, T003 and T004 run in parallel, then T005 and T006 run in parallel, then T007 and T008.
- **US2 (T009–T017)**: starts after T001 and doesn't depend on US1. T009, T010 and T011 run in parallel, then T012, then T013. T014, T015 and T016 can run any time after T009, then T017.
- **Shared files**: both stories edit `tests/unit/test_trips.py`, `tests/unit/test_timeline.py`, `tests/integration/test_render.py` and `src/trip_animator/trips.py`. If they run at the same time, merge with care. Run in order (US1, then US2) to avoid conflicts.
- **Polish (T018–T020)**: comes after both stories.

## Parallel Example: User Story 1

```text
T002 tests/unit/test_trips.py      (route_repeats tests)
T003 tests/unit/test_timeline.py   (offset_xy tests)
T004 tests/integration/test_render.py
# then
T005 src/trip_animator/trips.py    (route_repeats)
T006 src/trip_animator/timeline.py (offset_xy)
```

## Parallel Example: User Story 2

```text
T009 tests/unit/test_tripfile.py
T010 tests/unit/test_trips.py
T011 tests/unit/test_timeline.py + tests/integration/test_render.py
# after T012/T013, alongside them:
T014 scripts/make_synthetic.py
T015 samples/demo.txt
T016 README.md
```

## Implementation Strategy

1. **MVP**: T001, then US1 (T002–T008). Repeated routes become visible, and that is the user's original request. Stop and check quickstart.md Scenario 2.
2. **Increment**: US2 (T009–T017) removes `rt` and moves the format to v2.
3. **Finish**: Polish (T018–T020).
