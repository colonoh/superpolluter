# Feature Specification: Personal Trip History Animation

**Feature Branch**: `001-trip-animation`

**Created**: 2026-12-21

**Status**: Draft

**Input**: User description: "Create a script/app where I can enter in all my plane/train/car trips in the last 20 years (via a text file is fine) and it will create an animation/video of my trips (and count up the miles by transit type)?"

## Clarifications

### Session 2026-12-21

- Q: Should car and train miles follow actual road/rail routes or use straight-line distance? → A: Straight-line distance for all modes, with an optional mileage override for each trip.
- Q: Is online lookup of place names acceptable, or must lookups be offline? → A: Online lookup is acceptable, sending place names only. Caching isn't required.
- Q: What should happen when a place name could mean more than one location? → A: Treat it as an error on that line instead of picking the first match. The user makes the name more specific or gives coordinates.
- Q: Is boat a supported transit type, and how is its distance measured? → A: Yes. Boat uses straight-line distance like the other modes; use `miles=N` for coastal routes.
- Q: What date formats are accepted? → A: Only full dates, YYYY-MM-DD.
- Q: Are there performance targets? → A: No. All performance goals are removed.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Render my trip history as a video (Priority: P1)

I keep a plain text file listing my long trips: when each one happened, how I travelled (plane, train, boat, or car), and where I started and ended. I run the tool on that file. It produces a video file that plays my trips in date order on a map. Each trip is drawn as a line from origin to destination, and a running total of miles for each transit type counts up as the trips appear.

**Why this priority**: This is the whole point of the request. Without the video, nothing else matters.

**Independent Test**: Write a file with 5–10 trips that use all four transit types. Run the tool. Check that a playable video comes out, that it shows every trip in date order on a map, and that the final mile totals on screen match the sums worked out by hand.

**Acceptance Scenarios**:

1. **Given** a valid trip file with 10 trips across plane, train, boat, and car, **When** the user runs the tool on it, **Then** a video file is produced that shows all 10 trips in chronological order.
2. **Given** the video is playing, **When** each trip is drawn, **Then** the counter for that trip's transit type goes up by that trip's miles, and a combined total is also shown.
3. **Given** trips of different transit types, **When** they appear in the video, **Then** each type is visually distinct (for example by colour) and a legend says which is which.
4. **Given** the video reaches its end, **When** the last trip has been drawn, **Then** the final frame holds for a few seconds with every trip visible and the final totals by type.

---

### User Story 2 - Get clear feedback on my trip file (Priority: P2)

Typing in 20 years of trips by hand will involve mistakes. When an entry has a bad date, an unknown transit type or a place the tool can't find, I want to be told exactly which line is wrong and why, so I can fix it and run the tool again.

**Why this priority**: The input is entered by hand and may run to hundreds of lines. Without precise error reporting, the P1 flow is frustrating to use.

**Independent Test**: Give the tool a file containing known bad lines. Check that every bad line is reported with its line number and a reason, and that no video is made until the errors are fixed.

**Acceptance Scenarios**:

1. **Given** a trip file where line 37 has an unrecognised place name, **When** the user runs the tool, **Then** it reports "line 37" and the place it could not find.
2. **Given** a trip file where line 12 says "Springfield" with no state or country, **When** the user runs the tool, **Then** it reports line 12 as ambiguous, lists some of the possible matches, and produces no video.
3. **Given** a file with several errors, **When** the user runs the tool, **Then** all errors are reported in one pass, not one at a time.
4. **Given** a file with errors, **When** the tool finishes checking it, **Then** no video is produced.

---

### User Story 3 - See a text summary of my miles (Priority: P3)

Alongside the video, I want a short text summary: total miles and number of trips for each transit type, and the overall total, optionally broken down by year.

**Why this priority**: Useful and cheap, since the totals are already computed for the video, but not essential.

**Independent Test**: Run the tool on a known file and compare the printed summary with totals worked out by hand.

**Acceptance Scenarios**:

1. **Given** a valid trip file, **When** the tool runs, **Then** it prints the trip count and total miles for each transit type and overall.
2. **Given** the user asks for a yearly breakdown, **When** the tool runs, **Then** the summary also shows miles by type for each year.

---

### Edge Cases

- **Same origin and destination**, for example a day trip written as one line: reject the line with an error, because a trip of zero distance can't be drawn.
- **Round trips**: the user can mark an entry as a round trip. It is drawn once and counted at twice the one-way miles.
- **Dates outside the 20-year window**, or in the future: future dates are rejected with an error. Older dates are accepted.
- **Several trips on the same day**: they are shown in the order they appear in the file.
- **An empty file, or a file with only comments or blank lines**: the tool reports that there are no trips and produces no video.
- **Ambiguous place names** such as "Portland", or "Springfield" with no state: the name is reported as an error on every line that uses it, and the error lists the candidate locations. The tool never guesses. The user fixes it by giving a more specific name (e.g. "Portland, OR") or explicit coordinates. The summary still lists where each accepted name was placed.
- **Very long periods with no trips**, such as a gap of several years: the video's timeline doesn't spend dead air on the gap (see FR-009).
- **Routes crossing the antimeridian**, for example a flight across the Pacific: the route is drawn the short way round, not across the whole map.
- **Large inputs** of 1,000 or more trips: the video still renders and stays readable. Every completed trip stays visible as part of a dense, faint trail (FR-015).

## Requirements *(mandatory)*

### Functional Requirements

**Input**

- **FR-001**: The system MUST read trips from a plain text file the user can create and edit in any text editor. Each trip is one line.
- **FR-002**: Each trip MUST include a date in `YYYY-MM-DD` form, a transit type (plane, train, boat or car), an origin and a destination. Partial dates (year only, or year and month) MUST be rejected with an error.
- **FR-003**: Each trip MAY include a round-trip marker and a mileage the user supplies, which replaces the computed distance.
- **FR-004**: Origins and destinations MUST be accepted as city names (with an optional state or country) or 3-letter airport codes. Explicit latitude/longitude MUST also be accepted for places that can't be resolved by name.
- **FR-004a**: If a place name matches more than one distinct location, the system MUST report it as an error on each line that uses it, naming up to 3 of the candidate locations. It MUST NOT pick one automatically.
- **FR-005**: The file MUST allow blank lines and comment lines, so the user can annotate and organise it.
- **FR-006**: The system MUST check the whole file before rendering. It MUST report every invalid line with its line number and a plain-language reason, and MUST NOT produce a video while any errors remain.

**Distance**

- **FR-007**: The system MUST work out each trip's miles. It uses the user-supplied mileage when one is given. Otherwise it computes the straight-line distance over the earth's surface between origin and destination, for every transit type. Ground trips are not routed along roads or rail lines. Boat trips also use straight-line distance, even where the real route follows a coastline. A user who wants exact ground or sea miles gives a mileage override for that trip.
- **FR-008**: The system MUST keep running and final mile totals separately for plane, train, boat and car, plus a combined total.

**Animation**

- **FR-009**: The system MUST produce a video file that plays in common video players and can be uploaded to common sharing sites. Trips play in chronological order. The default total length is 60 seconds, and the user can change it. Pacing follows trip order rather than calendar time, so long gaps don't create long stretches of nothing.
- **FR-010**: The video MUST show a map covering every trip location, zoomed automatically to fit the trips.
- **FR-011**: Each trip MUST be animated as a line travelling from origin to destination. Flights follow the shortest path over the globe, drawn as a curved arc.
- **FR-012**: Transit types MUST be told apart by colour, with a legend on screen.
- **FR-013**: The video MUST show the current trip's date, in `YYYY-MM-DD` form, as the timeline moves forward.
- **FR-014**: The video MUST show a counter for each transit type and a combined total, each going up as trips are drawn.
- **FR-015**: Trips that have been drawn MUST stay visible as a fainter trail, so the final frame shows the whole travel history.
- **FR-016**: The final frame MUST hold for at least 3 seconds, showing every trip and the final totals.

**Summary and privacy**

- **FR-017**: The system MUST print a text summary of trip counts and miles by transit type and overall, with an optional breakdown by year.
- **FR-018**: The system MAY send place names to an online place-lookup service to get their coordinates. Only the place name may be sent: no dates, transit types, mileage or any link between places that would reveal a trip. Places given as explicit coordinates MUST NOT be looked up. Results do not have to be cached between runs.

### Key Entities

- **Trip**: One journey of at least one leg. It has a date, a transit type, an origin, a destination, an optional round-trip marker, an optional mileage override and its source line number (for error messages).
- **Place**: A named location with resolved coordinates. It comes from a city name, an airport code or explicit coordinates.
- **Transit Type**: One of plane, train, boat or car. Each has a display colour and its own running mileage total.
- **Mileage Summary**: Totals of trip count and miles for each transit type and overall, optionally for each year.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-002**: The final totals shown in the video and printed in the summary match hand-calculated totals exactly when mileage overrides are used. When distances are computed, they are within 1% of the reference distances.
- **SC-003**: 100% of invalid lines in a test file are reported with the correct line number in a single run.
- **SC-004**: A first-time user can write a 10-trip file from the documented format and produce a video within 15 minutes, without reading anything beyond a one-page usage guide.
- **SC-005**: In a video with 500 trips, the counters and the current date stay readable in every frame.
- **SC-006**: The video plays without conversion in the default video player on Windows, macOS and a phone, and uploads successfully to common sharing sites.

## Assumptions

- There is a single user, running the tool on their own computer. No accounts, multi-user support or hosting are needed.
- The tool is run from the command line or a simple script. A graphical editor for entering trips is out of scope; the text file is the input.
- Each line is one leg. Multi-stop journeys, for example a connecting flight, are entered as separate lines, or as one line with a mileage override.
- Computed car and train miles are straight-line distances, so they will be lower than the actual distance travelled. This is accepted; mileage overrides are there for anyone who wants exact numbers.
- Several matches that are close together, such as a city and the municipality around it, count as one place, not an ambiguity. "Close together" is defined in planning.
- Bare city names that are common worldwide (e.g. "Paris", which has a namesake in Texas) may be reported as ambiguous. Adding a state or country is the expected fix.
- Resolving place names needs an internet connection. With no connection, any name that has to be looked up is reported as an error in the normal way, and places given as explicit coordinates still work.
- Miles are the unit throughout. Other units are out of scope for v1.
- Only plane, train, boat, and car are supported. Bus and other modes are out of scope for v1, but adding one should only need a new type and colour.
- The output is a single video file. Interactive maps or web viewers are out of scope for v1.
- The default video is 1080p landscape at a standard frame rate. A vertical or social-media format is out of scope for v1.
- The map uses a plain basemap with clear coastlines and borders. Detailed street-level imagery is not needed.
