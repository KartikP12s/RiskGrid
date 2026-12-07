#!/usr/bin/env python3
"""Measure sequential localhost API requests and compare serial and parallel results."""

import argparse
import json
import statistics
from math import ceil
from time import perf_counter
from urllib.request import Request, urlopen


def simulate(base, scenarios, workers):
    body = {"scenarios": scenarios, "workers": workers, "seed": 42, "confidence": 99}
    request = Request(
        base + "/api/v1/analysis",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    start = perf_counter()
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    return result, (perf_counter() - start) * 1000


def benchmark(base, scenarios, repeats):
    results = []
    reference = None
    for workers in (1, 4):
        simulate(base, scenarios, workers)
        valuation = []
        api = []
        for _ in range(repeats):
            report, elapsed_ms = simulate(base, scenarios, workers)
            check = {
                key: report[key]
                for key in ("risk", "distribution", "asset_classes", "stress_tests")
            }
            if reference is None:
                reference = check
            assert reference == check, (
                "A repeated or parallel valuation produced different results."
            )
            valuation.append(report["timings"]["valuation_ms"])
            api.append(elapsed_ms)
        results.append(
            {
                "scenarios": scenarios,
                "workers": workers,
                "runs": repeats,
                "median_valuation_ms": round(statistics.median(valuation), 3),
                "median_api_ms": round(statistics.median(api), 3),
                "p95_api_ms": round(sorted(api)[ceil(0.95 * repeats) - 1], 3),
                **{key: round(value, 2) for key, value in report["risk"].items()},
            }
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--repeats", type=int, default=25)
    parser.add_argument("--scenarios", type=int, nargs="+", default=[10_000, 100_000])
    args = parser.parse_args()
    if args.repeats < 1 or any(not 1000 <= size <= 100000 for size in args.scenarios):
        parser.error("Use at least one repeat and between 1,000 and 100,000 scenarios.")
    print(
        json.dumps(
            [
                row
                for size in args.scenarios
                for row in benchmark(args.base.rstrip("/"), size, args.repeats)
            ],
            indent=2,
        )
    )
