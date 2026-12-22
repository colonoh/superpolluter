# Research: Offset Repeated Routes

These decisions settle what spec.md left to planning. The background is in [001 research](../001-trip-animation/research.md): R5 covers arcs and the antimeridian, and R8 covers the file format.

## D1. When two trips share a route

- **Decision**: First, group the distinct resolved places into clusters. A place joins the first cluster whose first member is within **10 miles** of it, measured as a geodesic distance. A route is the unordered pair of cluster ids. A trip's repeat index is the number of earlier trips in the sorted trip list that have the same route key.
- **Rationale**: At map scale, an airport and its city centre (`BOS` and `Boston, MA`, about 3 miles apart) draw on top of each other, so they should stack together. Ten miles covers that without merging separate cities. Comparing each place with the cluster's first member, not every member, stops a chain of nearby places drifting into one cluster. The number of places is far smaller than the number of trips, so the clustering is cheap. After that, each trip needs one dictionary lookup.
- **Alternatives**:
  - Exact coordinates, or rounding to a grid: rejected, because the spec's own example (`BOS` and `42.36,-71.01`) would not match, and points near a grid line would split.
  - Comparing every trip with every route: rejected, because it means millions of geodesic calls for 1,000 trips.

## D2. Offset direction

- **Decision**: Take the route's chord on the map, `(dx, dy)`, from the start to the end, with x unwrapped across the antimeridian. The unit normal is `(-dy, dx)/|chord|`. If `|dx| ≥ |dy|`, the route runs mostly east–west, and the normal's sign is flipped if needed so that it points north (`ny > 0`). Otherwise it is flipped so that it points east (`nx > 0`).
- **Rationale**: This is the "upwards" the user asked for on east–west routes, and a consistent side on north–south routes. The result doesn't depend on the trip's direction, so A → B and B → A stack on the same side.

## D3. Offset shape

- **Decision**: Point *i* of *n* moves by `offset × w(t)`, where `t = i/(n−1)` and `w(t) = s(min(1, t/0.2, (1−t)/0.2))` with the smoothstep `s(u) = u²(3 − 2u)`. The line is fully offset over its middle 60% and eases smoothly back to the true endpoints. (A plain linear ramp was tried first and left visible corners where the ramp met the flat middle.)
- **Rationale**: The user expects parallel lines. A constant offset would move the line's ends away from the endpoint dots, against FR-007. A sine bulge would make the lines look like lenses rather than parallel lines.

## D4. Step size and maximum

- **Decision**: `OFFSET_STEP = 0.005 × map height` (about 5 px at 1080p) and `MAX_OFFSET_STEPS = 7`. That gives up to 8 distinct lines in a band of 7 × 5.4 ≈ 38 px, about 3.5% of the frame's height (SC-004). Trips past the 7th repeat are drawn on the outermost line. On short routes the step shrinks: `step_eff = min(step, 0.15 × chord length / MAX_OFFSET_STEPS)`, and the offset is `min(steps, MAX_OFFSET_STEPS) × step_eff`. The outermost line is then at most 15% of the route's length from the first, so very short routes don't sprout a large bump. Every repeat still sits one (smaller) step further out than the previous one, so the lines stay distinct and in order (FR-002, SC-001).
- **Rationale**: Trail lines are 2 pt wide (about 2.8 px). A 5.4 px step leaves a visible gap of about 2.6 px. A smaller step would make the lines blur together at 0.6 alpha. The user chose 8 lines over a 2% band, so that a route travelled 6 times (as in their own trip file) shows every trip, with room to spare. The spec accepts that short routes may show only a faint separation.
- **Alternatives**:
  - 5 lines (4 steps) in a 2% band: rejected by the user, because their own file has 6 trips on one route.
  - A 0.4% step with 5 steps (6 lines in 2%): rejected, because the lines would be only about 1.5 px apart.
  - Clamping the total offset at 15% of the chord: rejected, because once the clamp applies, every further repeat lands on the same line, which breaks FR-002.
  - A step in degrees or miles was rejected, because the map zooms to fit the trips, so a fixed size would look tiny on a world map and huge on a regional one.

## D5. Where the offset is applied

- **Decision**: Apply the offset in map coordinates, after `to_map_xy` and before `split_antimeridian`. First unwrap x, by adding ±360 wherever consecutive points jump by more than 180, then offset, then wrap x back into [−180, 180), then split. The renderer builds each trip's offset path once. The animated "current" line is the first part of that same path, so the line doesn't jump when the trip finishes (FR-006).
- **Rationale**: Offsetting in screen-proportional map units keeps the step constant on screen. Unwrapping first means a trans-Pacific route isn't split before its chord and normal are computed. `fit_extent` still uses the paths without the offset: the bundle is well inside its 10% padding.

## D6. Removing `rt`, and the format version

- **Decision**: The format becomes **v2**, which is v1 without the `rt` option. The parser accepts the `#! trips v1` and `#! trips v2` headers, and a file with no header. In every case, an `rt` option gives the error `line N: round trips are no longer supported; write the return journey as its own line`. The samples, README and synthetic generator write `#! trips v2`.
- **Rationale**: Constitution §5 requires a versioned contract at the file boundary, and dropping an option is a breaking change. Every v1 file that doesn't use `rt` is already a valid v2 file, so rejecting the v1 header outright would break files for no reason. The specific error tells the user exactly how to fix files that do use `rt` (FR-010).
- **Alternatives**:
  - Keep v1 and just stop accepting `rt`: rejected, because it changes a published contract without changing its version.
  - Convert `rt` to two legs automatically: rejected by the user. One line is one trip.

## D7. The video contract version

- **Decision**: [video-output](../001-trip-animation/contracts/video-output.md) goes to **v2**, because its rule bumps the version for any change to the frame layout, and the way trips are drawn is part of that layout. The container, codec, resolution, frame rate and length are unchanged.
