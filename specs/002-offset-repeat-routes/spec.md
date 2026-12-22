# Feature Specification: Offset Repeated Routes

**Feature Branch**: `002-offset-repeat-routes`

**Created**: 2026-12-21

**Status**: Draft

**Input**: User description: "I'd like to change the behavior so that when there is a duplicate trip (either the return of a round trip) or another trip, the line is offset upwards slightly so that it doesn't overlap."

## Clarifications

### Session 2026-12-22

- Q: How should the return leg of a round trip be shown? → A: Each leg should be its own trip.
- Q: Should round trips stay as a special case? → A: No. Remove the round-trip option. Every line in the trip file is one single-leg trip, and a return journey is written as its own line.
- Q: How many stacked lines should one route show? → A: Up to 8 (the first trip plus 7 repeats), keeping the readable step and allowing the bundle to grow to about 3.5% of the frame's height (SC-004).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See every repeat of a route as its own line (Priority: P1)

Over 20 years I travel some routes many times: the same commute flight, a drive home for the holidays, the trip back from somewhere I went. Today every repeat is drawn exactly on top of the earlier ones, so a route I took ten times looks the same as a route I took once. I want each repeat of a route to be drawn a little above the previous one, so the map shows a visible bundle of lines and I can see how often I travelled it.

**Why this priority**: This is the whole request. Without it, repeated travel is invisible in the video.

**Independent Test**: Write a file with the same route three times (for example BOS → SFO, SFO → BOS, BOS → SFO) and one unrelated trip. Render the video. Check that the final frame shows three separate, parallel lines between Boston and San Francisco, and that the unrelated trip is drawn where it always was.

**Acceptance Scenarios**:

1. **Given** a file with two trips between the same two places in the same direction, **When** the video is rendered, **Then** the second trip's line is drawn slightly above the first and both stay visible in the trail.
2. **Given** a file with a trip A → B and a later return trip B → A on its own line, **When** the video is rendered, **Then** the B → A line is drawn slightly above the A → B line rather than on top of it.
3. **Given** a route travelled five times, **When** the final frame is shown, **Then** five distinct lines are visible, each one step further from the first, in the order the trips were taken.
4. **Given** a trip whose route is not shared with any other trip, **When** the video is rendered, **Then** it is drawn exactly as it is today.
5. **Given** two trips on the same route but with different transit types (for example a train and a car between the same cities), **When** the video is rendered, **Then** the later trip is offset just like a repeat of the same type, and each keeps its own colour.

---

### User Story 2 - One line is one trip (Priority: P2)

I want the trip file to have one simple rule: each line is one journey from one place to another. There is no round-trip shorthand. When I went somewhere and came back, I write two lines, and I see two trips in the video, the counters and the summary.

**Why this priority**: It removes a special case that hides repeated travel and makes the file, the video and the summary agree line for line. It supports Story 1, which delivers the visible change.

**Independent Test**: Run the tool on a file that still uses the old round-trip marker. Check that each such line is reported as an error with its line number and a hint to add a return line, and that no video is produced. Then replace each marker with a return line and check that the video and summary show one trip per line.

**Acceptance Scenarios**:

1. **Given** a trip file where line 3 still carries the round-trip marker, **When** the user runs the tool, **Then** it reports line 3, says round trips are no longer supported and that the return should be written as its own line, and produces no video.
2. **Given** a file with 10 trip lines, **When** the summary is printed, **Then** it shows 10 trips in total.
3. **Given** a trip line with a mileage override, **When** the video is rendered, **Then** that trip counts exactly the override's miles, once.
4. **Given** the usage guide and the sample files, **When** a user reads them, **Then** none of them mention or use a round-trip marker; the examples show a return journey written as its own line.

---

### Edge Cases

- **Many repeats of one route** (for example a weekly commute over years, 100+ times): the lines stack up but the offset stops growing at a maximum so the bundle doesn't spread across the map or cover unrelated places. Beyond that limit, further repeats are drawn on the outermost position.
- **Routes that only share one endpoint**, or that cross or run alongside each other without sharing both endpoints: they are not repeats and are not offset.
- **Places that are written differently but resolve to the same point** (for example `BOS` and `42.36,-71.01`): two trips count as the same route when their endpoints resolve to the same locations, not when the text matches.
- **Routes that run mostly north–south**: "upwards" has no clear meaning for a vertical line, so the offset is applied sideways to the line, on a consistent side, so repeats still separate.
- **Routes that cross the antimeridian**: the offset line still crosses the map edge correctly and does not jump across the whole map.
- **Very short routes** (a few miles, shown as little more than a dot at world scale): an offset may be barely visible; this is accepted.
- **An old file using the round-trip marker on many lines**: every such line is reported in the same run, together with any other errors in the file.
- **Mileage and counters**: offsetting is purely visual. Miles, counters, the summary and the order of trips are not affected by it.

## Requirements *(mandatory)*

### Functional Requirements

**Repeated routes**

- **FR-001**: Two trips MUST be treated as the same route when their origins and destinations resolve to the same pair of locations, in either direction, regardless of transit type.
- **FR-002**: The first trip on a route MUST be drawn as it is today. Each later trip on the same route, in the video's chronological order, MUST be drawn offset one step further from the first line than the trip before it.
- **FR-003**: The offset MUST be perpendicular to the route, toward the top of the map (north) for routes that run mostly east–west. For routes that run mostly north–south, it MUST go to a consistent side so all repeats of that route stack the same way.
- **FR-004**: The offset step MUST be small enough that a bundle of repeats still reads as one route, and large enough that two adjacent lines can be told apart in the 1080p video at the map's zoom level.
- **FR-005**: The offset MUST stop growing after a maximum number of steps. Repeats beyond the maximum MUST be drawn at the outermost position.
- **FR-006**: The animated "current trip" line and its moving head MUST follow the same offset path that the trip will keep in the trail, so the line does not jump when the trip finishes.
- **FR-007**: Endpoint markers MUST stay on the true locations of the places; only the line between them is offset.
- **FR-008**: Offsetting MUST NOT change any mileage, counter, summary, trip order or the video's length.

**Single-leg trips only**

- **FR-009**: Every trip line MUST describe exactly one leg, from its origin to its destination. The round-trip option MUST be removed from the trip file format. This replaces the round-trip rules in spec 001 (FR-003 and the Round trips edge case).
- **FR-010**: A trip line that uses the round-trip marker MUST be reported as an error on that line. The message says round trips are no longer supported and that the return journey should be written as a separate line. As with other errors, all such lines are reported in one run and no video is produced.
- **FR-011**: Each trip MUST count its miles once: the mileage override when one is given, otherwise the computed distance. Each line counts as one trip in the counters and the summary.
- **FR-012**: The usage guide, the trip file format description and the sample files MUST be updated to remove the round-trip marker. Any example that used it is rewritten with the return journey as its own line.

### Key Entities

- **Trip**: One single-leg journey from an origin to a destination. It has a date, a transit type, an optional mileage override and its source line number. It no longer has a round-trip marker.
- **Route**: An unordered pair of resolved locations. Every trip belongs to exactly one route; a route has one or more trips.
- **Repeat index**: For each trip, how many earlier trips (in chronological order) share its route. It sets how far the trip's line is offset.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a route travelled N times (N up to the maximum offset), a viewer of the final frame can count N distinct lines along that route.
- **SC-002**: 100% of trips whose route is not shared with another trip are drawn in exactly the same place as before this change.
- **SC-003**: For a file with no round-trip markers, every mile total and trip count (per mode, per year and overall) is identical before and after this change.
- **SC-004**: In a file with 1,000 trips where one route is repeated 200 times, the repeated route's bundle stays within a band no wider than about 3.5% of the video's height and does not cover unrelated trips.
- **SC-005**: 100% of lines using the old round-trip marker in a test file are reported with the correct line number in a single run.
- **SC-006**: After this change, the summary's total trip count always equals the number of trip lines in the file.

## Assumptions

- "Upwards" means toward the top of the map for east–west routes. For north–south routes the user's intent (keep repeats from overlapping) is best met by a sideways offset, so that is used.
- Direction does not matter: a return journey counts as a repeat of the outbound route.
- Transit type does not matter: a train and a car between the same cities share a route and stack. Each keeps its own colour.
- "The same location" means the same resolved coordinates, not a text comparison. How close counts as the same is decided in planning.
- Order of stacking follows the video's chronological order (date, then line order in the file).
- The exact step size and maximum number of steps are chosen in planning, within the limits of FR-004, FR-005 and SC-004.
- Removing the round-trip option is a breaking change to the trip file format. Existing files that use it must be edited by hand; the error message (FR-010) tells the user how. No automatic conversion is provided. Whether the format's version number changes is decided in planning, in line with the constitution's rule that every boundary has a versioned contract.
- No new option is needed to turn on the offsetting; it is always on.
