"""Time in-process analytics snapshots against deterministic workloads."""

import argparse
import platform
import statistics
import tempfile
from pathlib import Path
from time import perf_counter

from app.db import Database
from app.intelligence import build
from app.workflow import Workflow


def measure(function, runs):
    samples = []
    for _ in range(runs):
        started = perf_counter()
        function()
        samples.append((perf_counter() - started) * 1_000)
    return f"median {statistics.median(samples):.6f} ms · max {max(samples):.6f} ms"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicas", type=int, default=50)
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.replicas <= 200 or not 1 <= args.runs <= 50:
        parser.error("Use 1–200 replicas and 1–50 runs")
    with tempfile.TemporaryDirectory() as directory:
        db = Database(Path(directory) / "benchmark.sqlite3")
        db.initialize()
        rows, records = db.records()
        workload = [
            {**row, "id": f"{row['id']}-{index}"}
            for index in range(args.replicas)
            for row in rows
        ]
        workflow = Workflow(db)
        workflow.analytics()
        print(
            f"{platform.platform()} · Python {platform.python_version()} · {args.runs} runs"
        )
        print(
            f"Cold analytic snapshot, {len(rows)} reports: {measure(lambda: build(
                    rows, records
                ), args.runs)}"
        )
        print(
            f"Cold analytic snapshot, {len(workload)} reports: {measure(lambda: build(
                    workload, records
                ), args.runs)}"
        )
        print(
            f"Warm cached snapshot access: {measure(workflow.analytics, args.runs * 10)}"
        )


if __name__ == "__main__":
    main()
