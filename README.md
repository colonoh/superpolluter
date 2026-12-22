# trip-animator

Turn a plain text list of your plane, train, boat and car trips into a video. Your trips appear on a map in date order, with running mile totals for each type of transport.

## Install and run

You need [uv](https://docs.astral.sh/uv/). It installs the right Python and everything else, including the video encoder.

```bash
uv sync
uv run trip-animator samples/demo.txt                 # writes samples/demo.mp4
uv run trip-animator my-trips.txt -o trips.mp4 --duration 90
uv run trip-animator my-trips.txt --check --by-year   # check the file and print the summary; no video
```

| Option | Meaning |
|--------|---------|
| `-o FILE` | Where to write the video (default: the trip file's name with `.mp4`) |
| `--duration S` | Seconds of animation, 5–3600 (default 60), followed by a 3 s final hold |
| `--by-year` | Add a by-year breakdown to the printed summary |
| `--check` | Validate the file, look up places and print the summary, but don't render |

The output is a 1920×1080 H.264 MP4 that plays in ordinary video players and on phones.

## The trip file

There's one trip per line, with fields separated by `|`. Lines starting with `#` are comments.

```text
#! trips v2
# date     | mode  | from           | to             | options
2007-03-02 | plane | BOS            | SFO
2009-08-12 | car   | Boston, MA     | Portland, ME
2009-08-14 | car   | Portland, ME   | Boston, MA
2011-06-15 | train | Paris, France  | Lyon, France   | miles=290
2016-07-02 | boat  | Dover, UK      | Calais, France
2018-05-20 | car   | 44.43,-110.59  | Denver, CO
```

- **Date**: always `YYYY-MM-DD`.
- **Mode**: `plane` (or `flight`), `train` (or `rail`), `boat` (or `ferry`, `ship`), `car` (or `drive`).
- **Places**: a 3-letter airport code in capitals (`BOS`), a place name (`Lyon, France`), or coordinates as `lat,lon`.
- **Options**: `miles=N` sets the trip's mileage yourself.

Each line is one trip in one direction. To show a trip there and back, write the return journey as its own line, as in the Portland example above. The old `rt` (round trip) option is no longer supported: a file that still uses it gets an error on each such line, telling you to add the return line.

When you travel the same route more than once, in either direction and by any mode, each repeat is drawn as its own line just above the last, so you can see how often you made the trip.

Distances are straight lines over the globe for every mode. Car, train and boat trips therefore come out shorter than the real route; use `miles=N` when you want exact numbers. Trips under 100 miles are accepted and counted.

If anything in the file is wrong, every problem is listed with its line number and no video is made. The full format is in [specs/002-offset-repeat-routes/contracts/trip-file-format.md](specs/002-offset-repeat-routes/contracts/trip-file-format.md).

### Ambiguous places

When a name could mean several places, such as `Springfield` or `Portland`, the tool won't guess. It reports an error listing the candidates. Add a state or country (`Portland, OR`, `Paris, France`) or use coordinates. The summary shows where every name was placed, so you can check them.

## Privacy

- **Airport codes and coordinates** are resolved on your computer.
- **Other place names** are looked up on [OpenStreetMap Nominatim](https://nominatim.openstreetmap.org/), one request per second. Only the place name is sent: never dates, modes, mileage or which places make up a trip. Nothing is cached between runs.
- **Map data** (coastlines and borders, about 1 MB) is downloaded on the first run and then cached.

## Development

```bash
uv run pytest               # offline test suite
uv run pytest -m network    # optional: checks against the real Nominatim service
uv run python scripts/make_synthetic.py 500 > /tmp/big.txt   # large test file, airport codes only
```

The design documents (spec, plan, data model, contracts and tasks) are in [specs/001-trip-animation/](specs/001-trip-animation/).
