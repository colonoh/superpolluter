"""Command line entry point (contracts/cli.md, v1). The only place real dependencies are built."""

import argparse
import sys
from datetime import date
from pathlib import Path

from trip_animator import __version__
from trip_animator.places import resolve_places
from trip_animator.tripfile import parse_trip_file
from trip_animator.trips import build_trips, format_summary, summarize

EXIT_OK, EXIT_INVALID, EXIT_USAGE, EXIT_RENDER = 0, 1, 2, 3


def main(argv=None, *, geocode=None, airports=None, today=None) -> int:
    args = _parser().parse_args(argv)
    path = Path(args.trip_file)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read {path}: {exc}", file=sys.stderr)
        return EXIT_USAGE

    lines, errors = parse_trip_file(text, today or date.today(), source=str(path))
    queries = [q for line in lines for q in (line.origin, line.destination)]
    if airports is None:
        import airportsdata

        airports = airportsdata.load("IATA")
    places, place_errors = resolve_places(queries, geocode or _LazyNominatim(args.user_agent), airports)
    trips, trip_errors = build_trips(lines, places, place_errors)
    errors += trip_errors
    if errors:
        for error in sorted(errors, key=lambda e: e.line_no or 0):
            print(f"error: {error}", file=sys.stderr)
        return EXIT_INVALID

    summary = summarize(trips, by_year=args.by_year)
    print(format_summary(summary, by_year=args.by_year), end="")
    if args.check:
        return EXIT_OK

    output = Path(args.output) if args.output else path.with_suffix(".mp4")
    from trip_animator.render import render_video  # heavy import, only needed when rendering

    try:
        render_video(trips, summary, output, duration_s=args.duration, progress=_progress)
    except Exception as exc:  # any failure while drawing or encoding
        print(f"\nerror: rendering failed: {exc}", file=sys.stderr)
        return EXIT_RENDER
    print(file=sys.stderr)  # end the progress line
    print(output)
    return EXIT_OK


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="trip-animator", description="Animate your trip history as a video.")
    p.add_argument("trip_file", metavar="TRIP_FILE", help="trip file (see contracts/trip-file-format.md)")
    p.add_argument("-o", "--output", help="video to write (default: TRIP_FILE with a .mp4 suffix)")
    p.add_argument("--duration", type=_duration, default=60, help="seconds of animation, 5-3600 (default 60)")
    p.add_argument("--by-year", action="store_true", help="add a by-year breakdown to the summary")
    p.add_argument("--check", action="store_true", help="validate and summarise only; don't render")
    p.add_argument("--user-agent", default=f"trip-animator/{__version__}",
                   help="User-Agent sent to the place-lookup service")
    return p


def _duration(text: str) -> float:
    value = float(text)
    if not 5 <= value <= 3600:
        raise argparse.ArgumentTypeError("must be between 5 and 3600 seconds")
    return value


class _LazyNominatim:
    """The real geocoder (contracts/geocoder.md), built on first use so offline runs never touch it."""

    def __init__(self, user_agent: str):
        self.user_agent = user_agent
        self._call = None

    def __call__(self, query: str):
        if self._call is None:
            from geopy.extra.rate_limiter import RateLimiter
            from geopy.geocoders import Nominatim

            nominatim = Nominatim(user_agent=self.user_agent, timeout=10)
            self._call = RateLimiter(nominatim.geocode, min_delay_seconds=1, max_retries=0,
                                     swallow_exceptions=False)
        return self._call(query, exactly_one=False, limit=5) or []


def _progress(done: int, total: int) -> None:
    if done == total or done % 30 == 0:
        print(f"\rrendering frame {done}/{total}", end="", file=sys.stderr, flush=True)


if __name__ == "__main__":
    sys.exit(main())
