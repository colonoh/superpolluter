# Data Model: Personal Trip History Animation

**Feature**: [spec.md](./spec.md) | **Research**: [research.md](./research.md)

The data is in-memory only and nothing persists between runs. Every record is an immutable value, a frozen dataclass. The pipeline runs in one direction:

```text
trip file ──parse──▶ TripLine[] + LineError[]
                        │
          unique place strings ──resolve──▶ Place map + LineError[]
                        │
                    build trips ──▶ Trip[] (sorted)
                        │
          ┌─────────────┼──────────────┐
     MileageSummary   Timeline      render ──▶ MP4
```

## TransitMode (enum)

| Value | Accepted spellings (case-insensitive) | Colour |
|-------|----------------------------------------|--------|
| `PLANE` | `plane`, `flight`, `fly` | `#1f77b4` |
| `TRAIN` | `train`, `rail` | `#2ca02c` |
| `BOAT` | `boat`, `ferry`, `ship` | `#9467bd` |
| `CAR` | `car`, `drive` | `#d62728` |

The order is fixed (plane, train, boat, car). It's used for counters, the legend and the summary.

## TripLine (parsed, not yet resolved)

| Field | Type | Rules |
|-------|------|-------|
| `line_no` | int | 1-based line in the source file. |
| `date` | date | `YYYY-MM-DD` only. Partial dates (`YYYY-MM`, `YYYY`) are rejected. Must not be after today. |
| `mode` | TransitMode | Must be one of the accepted spellings. |
| `origin` | str | Non-empty, whitespace-trimmed. |
| `destination` | str | Non-empty. After normalisation it must differ from `origin`. |
| `round_trip` | bool | True if the `rt` flag is present. |
| `miles_override` | float \| None | `miles=N`, where N > 0. It's one-way miles. |

## LineError

| Field | Type | Notes |
|-------|------|-------|
| `line_no` | int \| None | None for file-level errors (empty file, bad version). |
| `message` | str | Plain language, e.g. `unknown transit type "bus" (expected plane, train, boat or car)`. |

Errors are collected, never raised one at a time, so all of them are reported together (FR-006, SC-003).

## Place

| Field | Type | Notes |
|-------|------|-------|
| `query` | str | The text exactly as typed, used as the lookup key. |
| `lat`, `lon` | float | WGS84 degrees, with lat in [-90, 90] and lon in [-180, 180]. |
| `label` | str | The display name: airport name, geocoder display name, or the coordinates as typed. |
| `source` | `"coords"` \| `"airport"` \| `"geocoder"` | Which resolution rule matched (research R3). |

**Rules**:
- Places are resolved once per unique `query` per run.
- If a lookup fails, or the name is ambiguous, every line that references that query gets a `LineError`.
- A name is ambiguous when its filtered candidates include two that are more than 50 miles apart (research R3).
- Two queries that resolve to identical coordinates on one line count as same origin and destination, which is an error.

## Trip (resolved)

| Field | Type | Derivation |
|-------|------|------------|
| `line_no`, `date`, `mode`, `round_trip` | — | Copied from TripLine. |
| `origin`, `destination` | Place | Resolved. |
| `one_way_miles` | float | `miles_override`, if given, otherwise the geodesic distance in statute miles. |
| `miles` | float | `one_way_miles × (2 if round_trip else 1)`. This is what gets counted. |
| `path` | list[(lon, lat)] | Exactly 64 points along the geodesic, including both endpoints, precomputed for drawing. |

**Rules**:
- Trips are ordered by `(date, line_no)`.
- A trip with `miles < 100` is valid and is counted in `MileageSummary.under_100_count`.

## MileageSummary

| Field | Type | Notes |
|-------|------|-------|
| `by_mode` | dict[TransitMode, (trips: int, miles: float)] | All four modes are always present (zero if unused). |
| `total` | (trips: int, miles: float) | The sum of `by_mode`. |
| `by_year` | dict[int, dict[TransitMode, float]] | Only filled when `--by-year` is set. |
| `under_100_count` | int | Informational only (spec edge case). |
| `places` | list[Place] | For the "Resolved places" report (ambiguity check). |

The same summary feeds both the printed report and the final frame of the video, so the two always agree (SC-002).

## Timeline (frame schedule)

A pure function of `(trip_count, duration_s, fps, hold_s)`.

| Field | Type | Notes |
|-------|------|-------|
| `total_frames` | int | `round(duration_s × fps) + round(hold_s × fps)`. |
| `frame(i)` | → (trip_index, progress ∈ [0,1]) | The trip being drawn and how much of its arc is visible. During the hold, it's `(last, 1.0)`. |

**Per-frame state** is derived from this, with no hidden state:
- Completed trips: indices less than `trip_index`.
- Counters: the sum over completed trips, plus `progress × current.miles`.
- Date label: `current.date` formatted as `YYYY-MM-DD`.
