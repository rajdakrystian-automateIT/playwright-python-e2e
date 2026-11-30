"""Render a JUnit XML report as a Markdown table for the GitHub Actions job summary.

Usage:
    python scripts/junit_summary.py <junit.xml> <label> [--flaky flaky.json] \
        >> "$GITHUB_STEP_SUMMARY"

With ``--flaky``, tests that passed only after a rerun (pytest-rerunfailures) are listed
as FLAKY with their name and browser. A rerun is a signal, not a fix.
"""

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

_BROWSER = re.compile(r"\[(?:[^\]]*-)?(chromium|firefox|webkit)(?:-[^\]]*)?\]")


def _browser(nodeid: str) -> str:
    match = _BROWSER.search(nodeid)
    return match.group(1) if match else "n/a"


def _test_name(nodeid: str) -> str:
    return nodeid.split("[", 1)[0]


def flaky_section(flaky_path: Path | None) -> list[str]:
    if flaky_path is None:
        return []
    if not flaky_path.is_file():
        return ["_Flaky report not found; rerun data unavailable._", ""]
    entries = json.loads(flaky_path.read_text()).get("tests_with_reruns", [])
    flaky = [e for e in entries if e.get("final_outcome") == "passed"]
    still_failing = [e for e in entries if e.get("final_outcome") != "passed"]
    lines: list[str] = []
    if flaky:
        lines += [
            f"**⚠️ FLAKY: {len(flaky)} test(s) passed only after a rerun.** "
            "Investigate; a rerun is a signal, not a fix.",
            "",
            "| Status | Test | Browser | Reruns |",
            "| --- | --- | --- | ---: |",
        ]
        lines += [
            f"| FLAKY | `{_test_name(e['nodeid'])}` | {_browser(e['nodeid'])} | {e['reruns']} |"
            for e in flaky
        ]
        lines.append("")
    else:
        lines += ["No test needed a rerun to pass.", ""]
    if still_failing:
        lines += ["**Failed even after reruns:**", ""]
        lines += [
            f"- `{_test_name(e['nodeid'])}` ({_browser(e['nodeid'])}), {e['reruns']} rerun(s)"
            for e in still_failing
        ]
        lines.append("")
    return lines


def summarize(junit_path: Path, label: str, flaky_path: Path | None = None) -> str:
    lines = [f"### E2E results: {label}", ""]
    if not junit_path.is_file():
        lines += ["No JUnit report was produced; the run failed before tests started.", ""]
        return "\n".join(lines) + "\n"

    root = ET.parse(junit_path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    total = sum(int(s.get("tests", 0)) for s in suites)
    failed = sum(int(s.get("failures", 0)) for s in suites)
    errors = sum(int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    duration = sum(float(s.get("time", 0)) for s in suites)
    passed = total - failed - errors - skipped

    status = "✅ passed" if failed + errors == 0 else "❌ failed"
    lines += [
        "| Status | Passed | Failed | Errors | Skipped / xfail | Duration |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        f"| {status} | {passed} | {failed} | {errors} | {skipped} | {duration:.1f}s |",
        "",
    ]

    cases = list(root.iter("testcase"))
    failing = [
        f"{c.get('classname')}::{c.get('name')}"
        for c in cases
        if c.find("failure") is not None or c.find("error") is not None
    ]
    if failing:
        lines += ["**Failing tests**", "", *(f"- `{name}`" for name in failing), ""]

    xfailed = [
        f"{c.get('classname')}::{c.get('name')}"
        for c in cases
        if (s := c.find("skipped")) is not None and s.get("type") == "pytest.xfail"
    ]
    if xfailed:
        lines += ["**Known bugs (strict xfail, failing as expected)**", ""]
        lines += [f"- `{name}`" for name in xfailed]
        lines.append("")

    lines += flaky_section(flaky_path)
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("junit", type=Path)
    parser.add_argument("label")
    parser.add_argument("--flaky", type=Path, default=None)
    args = parser.parse_args()
    print(summarize(args.junit, args.label, args.flaky))


if __name__ == "__main__":
    main()
