"""Measure wall-clock duration of full test-suite runs.

Each run is a separate ``pytest`` process timed from start to exit, so the figure
includes interpreter start-up, browser launch and the one-time login: what a developer
or CI job actually waits for. Runs are sequential; browsers are measured separately.

Usage:
    python scripts/benchmark.py --label baseline --runs 5 --out docs/metrics/baseline.csv
    python scripts/benchmark.py --label parallel --out docs/metrics/parallel.csv -- -n auto
Anything after ``--`` is passed to pytest unchanged.
"""

import argparse
import csv
import statistics
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

FIELDS = ["label", "browser", "run", "started_at_utc", "wall_clock_s", "tests", "failed", "exit"]


def _count(junit: Path) -> tuple[int, int]:
    if not junit.is_file():
        return 0, 0
    root = ET.parse(junit).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    failed = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    return tests, failed


def run_once(browser: str, extra: list[str], workdir: Path) -> tuple[float, int, int, int]:
    junit = workdir / f"junit-{browser}.xml"
    cmd = [
        sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
        "--browser", browser,
        f"--junitxml={junit}", f"--html={workdir / 'report.html'}",
        *extra,
    ]  # fmt: skip
    start = time.perf_counter()
    result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    elapsed = time.perf_counter() - start
    tests, failed = _count(junit)
    return elapsed, tests, failed, result.returncode


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", required=True)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--browsers", nargs="+", default=["chromium", "firefox"])
    parser.add_argument("--out", type=Path, required=True)
    args, extra = parser.parse_known_args()
    extra = [a for a in extra if a != "--"]

    rows: list[dict[str, object]] = []
    with tempfile.TemporaryDirectory() as tmp:
        for browser in args.browsers:
            for run in range(1, args.runs + 1):
                started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                elapsed, tests, failed, code = run_once(browser, extra, Path(tmp))
                row = {
                    "label": args.label, "browser": browser, "run": run,
                    "started_at_utc": started, "wall_clock_s": f"{elapsed:.2f}",
                    "tests": tests, "failed": failed, "exit": code,
                }  # fmt: skip
                rows.append(row)
                print(f"{browser} run {run}: {elapsed:.2f}s tests={tests} failed={failed}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    for browser in args.browsers:
        times = [float(str(r["wall_clock_s"])) for r in rows if r["browser"] == browser]
        print(
            f"{args.label} {browser}: median {statistics.median(times):.2f}s "
            f"min {min(times):.2f}s max {max(times):.2f}s (n={len(times)})"
        )


if __name__ == "__main__":
    main()
