# Contract: `trip-animator` Command Line

**Version**: 1. Any change to arguments, exit codes or the stdout summary layout bumps this version.

## Synopsis

```text
trip-animator TRIP_FILE [-o OUTPUT] [--duration SECONDS] [--by-year] [--check] [--user-agent STRING]
```

| Argument | Default | Meaning |
|----------|---------|---------|
| `TRIP_FILE` | (required) | Path to a trip file. The format is in [trip-file-format.md](./trip-file-format.md). |
| `-o, --output` | `TRIP_FILE` with a `.mp4` suffix | Path of the video to write. An existing file is overwritten. |
| `--duration` | `60` | Seconds of animation, before the 3-second final hold. Must be between 5 and 3600. |
| `--by-year` | off | Add a breakdown by year to the printed summary. |
| `--check` | off | Validate the file, resolve places and print the summary, but don't render. |
| `--user-agent` | `trip-animator/<version>` | User-Agent sent to the place-lookup service. |

## Behaviour

1. Parse and validate the file (no network).
2. Resolve places, sending only place names online (research R3).
3. If any errors were found in steps 1–2, print all of them and stop. No video is written.
4. Print the summary (format below).
5. Unless `--check` is set, render the video, show progress, and print the output path.

## Output streams

- **stderr**: errors, warnings and progress. Errors are one per line, prefixed `error: `, in line order.
- **stdout**: the summary, which is stable and readable by people.

```text
Resolved places
  BOS              Boston Logan International Airport (42.3629, -71.0064)  [airport]
  Portland, OR     Portland, Multnomah County, Oregon, USA (45.5152, -122.6784)  [lookup]

Trips by mode
  plane    112 trips    184,302 mi
  train     21 trips      6,410 mi
  boat       3 trips        142 mi
  car       73 trips     29,880 mi
  total    209 trips    220,734 mi

  4 trips are under 100 mi (counted anyway)

By year            plane     train      boat       car     total      (only with --by-year)
  2006            2,104         0         0       940     3,044
  ...
```

Miles are rounded to whole numbers for display, with thousands separators.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Success: the video was written, or `--check` passed. |
| 1 | The trip file has errors (validation or place lookup). |
| 2 | Usage error: bad arguments, or the file is unreadable. |
| 3 | Rendering or encoding failed. |
