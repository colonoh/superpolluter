# Research: Personal Trip History Animation

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Date**: 2026-12-21

Every choice below was checked by installing the libraries in a scratch project (Python 3.12, aarch64 Linux) and running a render benchmark.

## R1. Language and packaging

- **Decision**: Python 3.12, managed with `uv`, packaged as a single installable command, `trip-animator`.
- **Rationale**: The mapping, geodesy and video libraries this tool needs are mature in Python. `uv` gives a reproducible lockfile and lets the user run the tool with `uv run`, without setting up an environment by hand. Python is pinned to 3.12 rather than the system's 3.14, because geospatial wheels (cartopy, pyproj, shapely) are reliably published for 3.12.
- **Alternatives considered**:
  - Node with a browser canvas recorder: extra moving parts to produce a video file.
  - Rust: far more code for the same output.

## R2. Map rendering and video encoding

- **Decision**: matplotlib with cartopy draws the map. Frames go to matplotlib's `FFMpegWriter`, which uses the ffmpeg binary bundled in `imageio-ffmpeg`. Output is H.264 MP4 with `yuv420p` pixel format and `+faststart`, at 1920×1080 and 30 fps.
- **No global state (Constitution §4)**: the figure is a `matplotlib.figure.Figure` with an explicit `FigureCanvasAgg`, built without `pyplot` and without `matplotlib.use()`. The bundled ffmpeg path is applied only inside `with matplotlib.rc_context({"animation.ffmpeg_path": imageio_ffmpeg.get_ffmpeg_exe()})`, around the writer's `saving()` block. After rendering, matplotlib's process-wide settings are unchanged.
- **Rationale**:
  - cartopy supplies coastlines and borders (Natural Earth, 110m), projections and correct antimeridian handling.
  - `imageio-ffmpeg` bundles ffmpeg as a pip wheel, so users don't need a system ffmpeg. None is installed on the dev machine.
  - H.264 with yuv420p plus faststart is the most widely playable combination: Windows, macOS, phones and upload sites (SC-006).
  - **Benchmark** (for reference only; the spec sets no performance target): a naive full redraw at 1080p took 12.9 s for 300 frames, about 43 ms per frame.
- **Drawing rule**: trip arcs are projected once, ahead of time. Each frame only updates the line data, the counter text and the date text. Completed trips are drawn in one `LineCollection` per mode, not one artist per trip, so frame cost doesn't grow linearly with 1,000+ trips.
- **Alternatives considered**:
  - plotly or kaleido frame export: slow per frame, and needs a headless browser.
  - Pillow-only drawing: would mean writing our own projection and coastline code.
  - Writing ffmpeg pipes by hand: matplotlib's writer already does this.
- **Network note**: cartopy downloads Natural Earth shapefiles on first use (about 1 MB) and caches them. This sends no user data.

## R3. Place resolution

- **Decision**: place text is resolved in this order. The first rule that matches wins.
  1. **Explicit coordinates** `lat,lon`, for example `42.36,-71.01`: parsed locally and never sent anywhere (FR-018).
  2. **3-letter uppercase code** that exists in the `airportsdata` IATA table (about 8,000 airports, offline).
  3. **Anything else**: looked up through `geopy`'s Nominatim (OpenStreetMap) geocoder.
- **Rationale**:
  - Nominatim is free and needs no key. geopy wraps it in a few lines, and its `RateLimiter` enforces the 1 request/second usage policy.
  - Airport codes resolve badly through Nominatim, while `airportsdata` is exact and offline.
  - Each unique place name is looked up only once per run, and nothing is cached between runs, as clarified. About 100 unique cities therefore takes about 100 s.
- **Privacy (FR-018)**: the geocoder is called with the place string alone. Dates, modes and origin–destination pairs never cross that boundary. The User-Agent is a generic `trip-animator/<version>`, and `--user-agent` lets the user supply their own if Nominatim asks for contact details.
- **Ambiguity (FR-004a)**: each name is looked up with `exactly_one=False, limit=5`. The candidates are filtered to populated places and administrative areas: Nominatim class `place` with type `city`, `town`, `village`, `hamlet` or `suburb`, or class `boundary` with type `administrative`. This drops hotels, streets, shops and similar matches.
  - Candidates whose comma-separated name parts are a strict subset of another candidate's are dropped: they are regions that contain that place (e.g. "Pas-de-Calais, Hauts-de-France, France" when looking up "Calais, France"), not rivals.
  - Candidates all within **50 miles** of each other are treated as the same place, and the first is used, because Nominatim often returns both a city's point and its municipal boundary.
  - If any two remaining candidates are more than 50 miles apart, the name is **ambiguous**, as data-model.md says. It's reported as an error listing up to 3 candidate display names, and nothing is guessed.
  - If no candidate survives the filter but the raw results are non-empty, the first raw result is used only when all raw results are within 50 miles of each other. Otherwise the name is ambiguous. This covers named non-settlement places such as "Yellowstone National Park".
  - The summary still prints a "Resolved places" table for the names that were accepted.
  - **Trade-off**: bare names that are common worldwide ("Paris", "Boston", "Springfield") will usually error and need a qualifier ("Paris, France"). That's the intended strictness.
  - **Alternatives considered**: using Nominatim's `importance` score to auto-pick a dominant match. Rejected, because the user asked for an error instead of a guess.
- **Failure**: a name with no result, an ambiguous name, or a network error, becomes a validation error on every line that uses that name (FR-006). No video is produced.
- **Alternatives considered**:
  - Bundled GeoNames cities: offline, but a large data file. The user chose online lookup.
  - Photon or Google: Photon is equivalent; Google needs a key.

## R4. Distance

- **Decision**: geodesic distance on the WGS84 ellipsoid (`pyproj.Geod.inv`, which comes with cartopy), converted to statute miles. It's used for all modes, including boat, unless the line gives `miles=N`. Round trips count 2× the one-way miles (2× the override when one is given; the override is one-way).
- **Rationale**: this matches the clarified Q1 answer (straight line for all modes). Geodesic distance agrees with published airport-to-airport distances to well under 1% (SC-002). Using pyproj avoids an extra dependency.
- **Alternatives considered**:
  - Haversine on a sphere: up to 0.5% error. Fine, but pyproj is already installed.
  - Road or rail routing: rejected in clarification.

## R5. Drawing arcs and the antimeridian

- **Decision**: 64 points per trip along the geodesic: the two endpoints plus 62 intermediate points from `Geod.npts(..., 62)`. The map uses `PlateCarree` with `central_longitude` set to the trips' circular mean longitude, so typical trip sets aren't split at the edge of the map. Arc segments are split wherever consecutive projected longitudes jump by more than 180°.
- **Rationale**: arcs are precomputed once and drawn as plain 2D lines. That's cheap per frame (R2), and the arcs show the familiar curved flight paths (FR-011). Ground and boat trips use the same geodesic: over short distances it's visually straight. Boat lines may cross land, which is accepted (clarified: straight line for all modes).
- **Auto-fit (FR-010)**: the extent is the bounding box of all points plus 10% padding, widened to a 16:9 aspect, clamped to the globe, with a minimum span of 5°.

## R6. Timeline pacing

- **Decision**: trips are ordered by `(date, file line number)`. Animation time is divided evenly across trips, so pacing follows trip count, not calendar time (FR-009). Each trip's slot is split into 70% drawing the arc and 30% pause. The counter goes up linearly while the arc draws. Then the final frame holds for 3 s (FR-016). The date label shows the current trip's date (YYYY-MM-DD).
- **Constraint**: with 1,000 trips in 60 s, each trip gets 1.8 frames. Trips then draw at least one per frame, and the video plays as a fast sweep. That's acceptable, since the spec asks only for readability (SC-005), and the user can lengthen the video with `--duration`.
- **Trail (FR-015)**: completed trips are drawn at alpha 0.6, 2 px, with endpoint dots so short trips stay visible at world scale (0.35 was tried and found too faint). The trip being drawn is at full alpha and a thicker line.

## R7. Colours and legibility

- **Decision**: plane `#1f77b4` (blue), train `#2ca02c` (green), boat `#9467bd` (purple), car `#d62728` (red), on a light-grey land, white-water basemap. The counters sit in a fixed panel at the top left with a semi-opaque white box: one row per mode, a colour swatch that doubles as the legend (FR-012), and a total row. The date is in large type at the top right.
- **Rationale**: these are the standard tab10 hues, and they are distinguishable for the common forms of colour-vision deficiency when paired with the text labels. Fixed text boxes stay readable whatever is drawn underneath (SC-005).

## R8. Input file format and version

- **Decision**: one trip per line, with fields separated by `|`. Place names may contain commas ("Portland, OR"), which rules out CSV without quoting. An optional first directive `#! trips v1` declares the format version; when it's absent, v1 is assumed. Any other version is a hard error. The full grammar is in [contracts/trip-file-format.md](./contracts/trip-file-format.md).
- **Rationale**: it's easy to type by hand. The version satisfies Constitution §5 (a versioned schema at the file boundary) without burdening the user.
- **Alternatives considered**:
  - CSV: commas inside place names need quoting.
  - YAML or JSON: too verbose for 300 hand-typed lines.

## R9. Testing

- **Decision**: pytest.
  - **Unit tests** cover the pure transformations: parsing and validation, distance and totals, timeline frame schedule, extent fitting and the antimeridian split.
  - **Integration tests** cover the boundaries:
    - the geocoder, with a fake injected in place of Nominatim (we don't own it, so it's mocked);
    - one real end-to-end render of a 5-trip file at a short duration, checking that the MP4 exists and that its frame count and duration (via `imageio_ffmpeg.count_frames_and_secs`) match.
  - There's one opt-in test (`-m network`) that hits real Nominatim.
- **Rationale**: follows Constitution §6.
