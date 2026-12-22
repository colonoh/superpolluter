# Quickstart: Checking Offset Repeated Routes

**Prerequisites**: `uv sync`, as for [001](../001-trip-animation/quickstart.md). The files below use only airport codes and coordinates, so no network is needed.

## 1. Unit tests

```bash
uv run pytest tests/unit
```

Expected: everything passes, including the new tests for `route_repeats`, `offset_xy` and the `rt` error.

## 2. Stacked repeats (Story 1)

Save as `repeats.txt`:

```text
#! trips v2
2010-01-01 | plane | BOS | SFO
2010-01-08 | plane | SFO | BOS
2011-05-01 | plane | BOS | SFO
2012-02-02 | plane | JFK | ORD
2013-03-03 | car   | 47.45,-122.31 | SAN
2013-03-10 | train | SAN | SEA
```

```bash
uv run trip-animator repeats.txt -o repeats.mp4 --duration 10
```

Expected in the final frame:
- three parallel BOS–SFO lines, each a little north of the previous one, meeting at the endpoint dots;
- JFK–ORD drawn alone, with no offset;
- two Seattle–San Diego lines, car then train. The route runs mostly north–south, so they are side by side, the train line east of the car line. The coordinates `47.45,-122.31` and `SEA` are within 10 miles, so they count as the same place.

## 3. Old `rt` files are rejected (Story 2)

```bash
printf '#! trips v1\n2010-01-01 | plane | BOS | SFO | rt\n' > old.txt
uv run trip-animator old.txt --check; echo "exit $?"
```

Expected: `line 2: round trips are no longer supported; write the return journey as its own line`, a non-zero exit, and no video.

## 4. Totals unchanged (SC-003)

```bash
uv run trip-animator samples/demo.txt --check
```

Expected: one trip per line. The miles match the old output, except for the converted `rt` example, which now appears as two trips with the same total miles.

## 5. Dense bundle (SC-004)

```bash
uv run python scripts/make_synthetic.py 1000 > /tmp/big.txt
uv run trip-animator /tmp/big.txt -o big.mp4
```

Expected: the video renders. Busy routes show at most 8 stacked lines, and no bundle spreads wider than about 3.5% of the frame's height.
