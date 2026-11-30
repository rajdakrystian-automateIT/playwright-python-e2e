"""Render a JUnit XML report as a Markdown table for the GitHub Actions job summary.

Usage: python scripts/junit_summary.py <junit.xml> <label>  >> "$GITHUB_STEP_SUMMARY"
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def summarize(junit_path: Path, label: str) -> str:
    header = f"### E2E results: {label}\n"
    if not junit_path.is_file():
        return header + "No JUnit report was produced; the run failed before tests started.\n"

    root = ET.parse(junit_path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    total = sum(int(s.get("tests", 0)) for s in suites)
    failed = sum(int(s.get("failures", 0)) for s in suites)
    errors = sum(int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    duration = sum(float(s.get("time", 0)) for s in suites)
    passed = total - failed - errors - skipped

    status = "✅ passed" if failed + errors == 0 else "❌ failed"
    lines = [
        header.rstrip("\n"),
        "",
        "| Status | Passed | Failed | Errors | Skipped | Duration |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        f"| {status} | {passed} | {failed} | {errors} | {skipped} | {duration:.1f}s |",
        "",
    ]

    failing = [
        f"{case.get('classname')}::{case.get('name')}"
        for case in root.iter("testcase")
        if case.find("failure") is not None or case.find("error") is not None
    ]
    if failing:
        lines += ["**Failing tests**", "", *(f"- `{name}`" for name in failing), ""]
    return "\n".join(lines) + "\n"


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(summarize(Path(sys.argv[1]), sys.argv[2]))


if __name__ == "__main__":
    main()
