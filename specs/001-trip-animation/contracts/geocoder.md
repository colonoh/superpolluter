# Contract: Place Lookup (Geocoder) Boundary

**Version**: 1

**Boundary**: `places.py` (the consumer) and the OpenStreetMap Nominatim search service (the producer), reached through `geopy.geocoders.Nominatim`. We don't own the producer. `places.py` owns the reconciliation: it turns whatever the service returns into our `Place` value or a per-query error ([data-model.md](../data-model.md) `Place`). Nothing outside `places.py` sees geopy or Nominatim types.

## Upstream service pinned by this contract

| Item | Value |
|------|-------|
| Service | Nominatim `/search` endpoint, `https://nominatim.openstreetmap.org/search` |
| Response format | `format=json`, the format geopy requests by default |
| Rate | At most 1 request per second, enforced with geopy `RateLimiter(min_delay_seconds=1)` |
| User-Agent | `trip-animator/<version>`, or the value of `--user-agent` |

## Request: what may be sent (FR-018)

| Parameter | Value |
|-----------|-------|
| `q` | The place text exactly as the user typed it, and nothing else |
| `limit` | `5` |

The request MUST NOT contain dates, transit modes, mileage, other places on the same line, or any other part of the trip file. Coordinates and known IATA codes MUST NOT be sent at all ([trip-file-format.md](./trip-file-format.md), "Place resolution order").

## Response: fields we read

Each result is one element of the JSON array. geopy exposes it as `Location.raw`, with `Location.latitude` and `Location.longitude` already parsed.

| Field | Type in response | Used for |
|-------|------------------|----------|
| `lat` | string (decimal degrees) | `Place.lat` |
| `lon` | string (decimal degrees) | `Place.lon` |
| `display_name` | string | `Place.label` and the candidate list in ambiguity errors |
| `class` | string | The settlement filter: `place` or `boundary` (research.md R3) |
| `type` | string | The settlement filter: `city`, `town`, `village`, `hamlet`, `suburb`, or `administrative` |

All other fields are ignored. A result missing `lat`, `lon` or `display_name` is skipped. A result missing `class` or `type` is treated as a non-settlement.

## Internal callable (the seam that tests fake)

```text
geocode(query: str) -> list[Candidate]          # empty list = no match
Candidate: .latitude: float, .longitude: float, .address: str, .raw: {"class": str, "type": str, ...}
```

`cli.py` builds the real callable as `lambda q: RateLimiter(Nominatim(...).geocode, min_delay_seconds=1)(q, exactly_one=False, limit=5) or []`. Tests inject a fake with the same shape (tasks T003, T008).

## Failure mapping

| Upstream outcome | Result in `places.py` |
|------------------|-----------------------|
| Empty array / `None` | `could not find place "X"` |
| Two or more filtered candidates more than 50 mi apart | `place "X" is ambiguous; it could be: …` |
| Any `geopy.exc.GeopyError` (network, timeout, HTTP error, rate-limit refusal) | `could not look up "X" (no network connection or service error)` |

## Versioning

If Nominatim's response shape changes, or the tool moves to another provider (e.g. Photon), bump this contract to version 2 and update only `places.py` and its tests.
