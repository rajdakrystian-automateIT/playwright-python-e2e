"""Aggregate repeated runs (pytest-repeat) into a per-test pass rate.

Usage:
    python scripts/pass_rate.py --label chromium --csv pass-rate.csv junit.xml >> summary.md

A run counts as passed unless it has a <failure> or <error>. Expected failures (strict
xfail) are reported as skipped by pytest and count as passing; an unexpected pass of a
strict xfail is reported as a failure and therefore lowers the pass rate.
"""

import argparse
import csv
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

# pytest-repeat adds "<step>-<count>" to the parametrize id, e.g. "chromium-3-10".
_REPEAT_ID = re.compile(r"(?:^|-)\d+-\d+(?=-|$)")


@dataclass
class Tally:
    runs: int = 0
    failed: int = 0
    skipped: int = 0

    @property
    def pass_rate(self) -> float:
        return 100.0 * (self.runs - self.failed) / self.runs if self.runs else 0.0


def test_key(classname: str, name: str) -> str:
    base, sep, params = name.partition("[")
    if sep:
        params = _REPEAT_ID.sub("", params.rstrip("]")).strip("-")
        base = f"{base}[{params}]" if params else base
    return f"{classname.rsplit('.', 1)[-1]}::{base}"


def tally(junit_files: list[Path]) -> dict[str, Tally]:
    results: dict[str, Tally] = defaultdict(Tally)
    for path in junit_files:
        for case in ET.parse(path).getroot().iter("testcase"):
            entry = results[test_key(case.get("classname", ""), case.get("name", ""))]
            entry.runs += 1
            if case.find("failure") is not None or case.find("error") is not None:
                entry.failed += 1
            elif case.find("skipped") is not None:
                entry.skipped += 1
    return dict(sorted(results.items()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("junit", type=Path, nargs="+")
    args = parser.parse_args()

    results = tally([p for p in args.junit if p.is_file()])
    with args.csv.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["test", "runs", "passed", "failed", "xfail_or_skipped", "pass_rate_pct"])
        for key, t in results.items():
            passed = t.runs - t.failed - t.skipped
            writer.writerow([key, t.runs, passed, t.failed, t.skipped, f"{t.pass_rate:.1f}"])

    total_runs = sum(t.runs for t in results.values())
    total_failed = sum(t.failed for t in results.values())
    below = {k: t for k, t in results.items() if t.failed}
    print(f"### Stability: {args.label}\n")
    if not results:
        print("No JUnit results were produced.\n")
        return
    overall = 100.0 * (total_runs - total_failed) / total_runs
    print(f"{len(results)} tests, {total_runs} executions, overall pass rate **{overall:.1f}%**.\n")
    print("| Test | Runs | Failed | Pass rate |")
    print("| --- | ---: | ---: | ---: |")
    for key, t in results.items():
        print(f"| `{key}` | {t.runs} | {t.failed} | {t.pass_rate:.1f}% |")
    print()
    if below:
        print("**Below 100%:**\n")
        for key, t in below.items():
            print(f"- `{key}`: {t.pass_rate:.1f}% ({t.failed}/{t.runs} failed)")
    else:
        print("All tests passed every run.")
    print()


if __name__ == "__main__":
    main()
