"""Print a synthetic v1 trip file of N trips (airport codes only, so no online lookups).

Usage: uv run python scripts/make_synthetic.py 500 [--seed 1] > /tmp/big.txt
"""

import argparse
import random
from datetime import date, timedelta

import airportsdata

MODES = ["plane", "plane", "plane", "train", "car", "car", "boat"]
START, END = date(2006, 1, 1), date(2026, 12, 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("n", type=int, help="number of trips")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    codes = sorted(code for code, a in airportsdata.load("IATA").items() if a["iata"] == code)
    hubs = rng.sample(codes, 60)  # a realistic traveller keeps returning to a few dozen places
    span = (END - START).days
    days = sorted(rng.randrange(span) for _ in range(args.n))

    print("#! trips v1")
    for day in days:
        origin, destination = rng.sample(hubs, 2)
        options = " | rt" if rng.random() < 0.3 else ""
        print(f"{START + timedelta(days=day)} | {rng.choice(MODES)} | {origin} | {destination}{options}")


if __name__ == "__main__":
    main()
