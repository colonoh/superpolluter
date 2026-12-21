# Quickstart & Validation: Personal Trip History Animation

These are run-and-check scenarios that prove the feature works end to end. The formats are in [contracts/](./contracts/), and the entities are in [data-model.md](./data-model.md).

## Prerequisites

- `uv` is installed. It provides Python 3.12 automatically.
- There's an internet connection. It's needed on the first run to download basemap data, and whenever a run looks up place names.
- No system ffmpeg is needed, because it's bundled.

```bash
uv sync
uv run pytest                 # unit + integration (offline)
uv run pytest -m network      # optional: real place lookups
```

## Scenario 1: Happy path video (User Story 1, SC-002, SC-006)

Create `samples/demo.txt`:

```text
#! trips v1
2007-03-02 | plane | BOS | SFO
2009-08-12 | car   | Boston, MA | Portland, ME | rt
2011-06-15 | train | Paris, France | Lyon, France | miles=290
2014-01-10 | plane | LAX | NRT
2016-07-02 | boat  | Dover, UK | Calais, France
2018-05-20 | car   | 44.43,-110.59 | 39.74,-104.99
```

```bash
uv run trip-animator samples/demo.txt -o /tmp/demo.mp4 --duration 10
```

**Expected**:
- Exit code is 0.
- The summary lists 6 trips: plane ×2, car ×2, train ×1, boat ×1.
- The train total is exactly 290 mi.
- The car total includes the Boston–Portland distance twice.
- `/tmp/demo.mp4` lasts about 13 s.
- On playback:
  - Trips appear in date order.
  - The LAX–NRT arc crosses the Pacific without wrapping across the map.
  - The final frame's totals match the printed summary.
- The file opens in the default player on macOS and Windows, and on a phone.

## Scenario 2: All errors reported at once (User Story 2, SC-003)

Create `samples/bad.txt`:

```text
2010-01-01 | bus   | BOS | SFO
2010-13-01 | plane | BOS | SFO
2099-01-01 | plane | BOS | SFO
2010-01-01 | plane | BOS
2010-01-01 | car   | Xyzzyplughville | BOS
2010-01-01 | car   | BOS | BOS
2010-01-01 | train | Springfield | BOS
```

```bash
uv run trip-animator samples/bad.txt --check; echo "exit=$?"
```

**Expected**: seven `error:` lines, one each for lines 1–7. Line 7 says "Springfield" is ambiguous and lists candidates (e.g. Springfield, Illinois; Springfield, Massachusetts; Springfield, Missouri). All messages match those in [trip-file-format.md](./contracts/trip-file-format.md). Exit code is 1, and no video is written.

## Scenario 3: Summary by year (User Story 3)

```bash
uv run trip-animator samples/demo.txt --check --by-year
```

**Expected**:
- A by-year table appears with rows for 2007, 2009, 2011, 2014, 2016 and 2018, and a boat column.
- Each year's columns add up to that year's total.
- No video is written.

## Scenario 4: Privacy and ambiguity checks (FR-018, FR-004a)

Run the integration test suite. It injects a recording fake geocoder and asserts:
- a fake that returns two candidates more than 50 miles apart produces an ambiguity error on every line that uses that name;
- a fake that returns two candidates within 50 miles of each other resolves to the first one;
- the only strings passed to it are place names;
- coordinates and IATA codes are never passed;
- each unique name is passed exactly once.

## Scenario 5: Readability at scale (SC-005)

```bash
uv run python scripts/make_synthetic.py 500 > /tmp/big.txt   # airport codes only, so no lookup delay
uv run trip-animator /tmp/big.txt -o /tmp/big.mp4
```

**Expected**:
- Spot-checked frames have readable counters and date.
