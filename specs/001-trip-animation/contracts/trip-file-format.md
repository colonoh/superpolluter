# Contract: Trip File Format v1

> **Superseded** by [specs/002-offset-repeat-routes/contracts/trip-file-format.md](../../002-offset-repeat-routes/contracts/trip-file-format.md). Kept unchanged below as history.

**Boundary**: a user-authored text file goes into the `trip-animator` parser. This file is owned by the parser, which reconciles hand-typed variations at the boundary.

## Encoding and lines

- UTF-8. A BOM is tolerated. Both LF and CRLF line endings are accepted.
- **Blank lines** are ignored.
- **Comment lines** are ignored. A comment line is one whose first non-space character is `#`, except for the version directive below.
- **Inline comments**: a ` #` (space then hash) and everything after it on a trip line is ignored.

## Version directive (optional)

```text
#! trips v1
```

- It may appear only as the first non-blank line.
- When absent, the file is treated as v1.
- Any other version, e.g. `#! trips v2`, is a file-level error: `unsupported trip file version "v2" (this tool reads v1)`.

## Trip line grammar

```text
DATE | MODE | ORIGIN | DESTINATION [| OPTION]...
```

Fields are separated by `|`, and the whitespace around each field is trimmed.

| Field | Format | Examples |
|-------|--------|----------|
| DATE | `YYYY-MM-DD` (full dates only) | `2009-07-04` |
| MODE | `plane`/`flight`/`fly`, `train`/`rail`, `boat`/`ferry`/`ship`, `car`/`drive` (case-insensitive) | `Plane`, `ferry` |
| ORIGIN, DESTINATION | Coordinates `lat,lon` (decimal degrees); a 3-letter uppercase IATA code; or any place name | `BOS`, `Portland, OR`, `Lyon, France`, `44.43,-110.59` |
| OPTION | `rt` (round trip); `miles=N` (one-way miles, N > 0) | `rt`, `miles=212` |

Options can appear in any order. Each may appear at most once.

## Place resolution order

1. If the text matches `^-?\d+(\.\d+)?\s*,\s*-?\d+(\.\d+)?$`, it's treated as coordinates (latitude first). It's never sent online.
2. If it matches `^[A-Z]{3}$` and is a known IATA code, the airport's coordinates are used. It's not sent online.
3. Otherwise the place name alone is sent to the online geocoder. If the name matches more than one distinct location (candidates more than 50 miles apart), it's an error, not a guess. Qualify it, e.g. `Portland, OR` or `Paris, France`, or use coordinates.

To force a three-letter city name to be treated as a name rather than an airport code, write it in mixed case (e.g. `Rye`) or add a qualifier (e.g. `Rye, NY`).

## Validation errors (all collected, reported together)

| Condition | Message pattern |
|-----------|-----------------|
| Fewer than 4 fields | `line N: expected "date | mode | origin | destination", found K field(s)` |
| Bad date | `line N: invalid date "X" (use YYYY-MM-DD)` |
| Future date | `line N: date X is in the future` |
| Unknown mode | `line N: unknown transit type "X" (expected plane, train, boat or car)` |
| Empty place | `line N: origin is empty` / `destination is empty` |
| Bad option | `line N: unknown option "X" (expected rt or miles=N)` |
| Bad miles | `line N: miles must be a positive number, got "X"` |
| Duplicate option | `line N: option "rt" given more than once` |
| Coordinates out of range | `line N: coordinates "X" out of range` |
| Place not found | `line N: could not find place "X"` |
| Ambiguous place | `line N: place "X" is ambiguous; it could be: A; B; C (add a state/country or use coordinates)` |
| Lookup unavailable | `line N: could not look up "X" (no network connection or service error)` |
| Same origin and destination | `line N: origin and destination are the same place` |
| No trips in file | `no trips found in FILE` (file-level) |

## Example

```text
#! trips v1
# Family trips
2006-08-12 | car   | Boston, MA   | Portland, ME  | rt
2007-03-02 | plane | BOS          | SFO
2007-03-09 | plane | SFO          | BOS
2011-06-15 | train | Paris, France | Lyon, France | miles=290   # TGV
2013-07-04 | boat  | Dover, UK    | Calais, France
2015-09-01 | car   | 44.43,-110.59 | Denver, CO
```
