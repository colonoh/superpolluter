# Contract: Trip File Format v2

**Supersedes**: [v1](../../001-trip-animation/contracts/trip-file-format.md). v2 is v1 with the `rt` option removed. Everything not listed here is as in v1.

## Version directive

```text
#! trips v2
```

- `v1`, `v2` or no directive are all accepted. Every v1 file that doesn't use `rt` is a valid v2 file.
- Any other version is a file-level error: `unsupported trip file version "vX" (this tool reads v1 and v2)`.

## Options

| Field | Format | Examples |
|-------|--------|----------|
| OPTION | `miles=N` (the trip's miles, N > 0) | `miles=212` |

Each line is one single-leg trip. A return journey is written as its own line.

## Changed validation errors

| Condition | Message pattern |
|-----------|-----------------|
| `rt` option (in any file version) | `line N: round trips are no longer supported; write the return journey as its own line` |
| Bad option | `line N: unknown option "X" (expected miles=N)` |
| Duplicate option | `line N: option "miles" given more than once` |

All errors are still collected and reported together, and no video is produced while any remain.

## Example

```text
#! trips v2
2006-08-12 | car   | Boston, MA    | Portland, ME
2006-08-14 | car   | Portland, ME  | Boston, MA
2007-03-02 | plane | BOS           | SFO
2007-03-09 | plane | SFO           | BOS
2011-06-15 | train | Paris, France | Lyon, France | miles=290   # TGV
```
