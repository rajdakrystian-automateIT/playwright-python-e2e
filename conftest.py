"""Root conftest: suite-wide reporting hooks (fixtures live in tests/conftest.py).

``--flaky-report PATH`` writes every test that needed a rerun (pytest-rerunfailures) to a
JSON file consumed by ``scripts/junit_summary.py --flaky``:

    {"tests_with_reruns": [{"nodeid": "...", "reruns": 1, "final_outcome": "passed"}]}

Under pytest-xdist the reports are forwarded to the controller, which alone writes the file.
"""

import json
from collections import Counter
from pathlib import Path

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--flaky-report",
        type=Path,
        default=None,
        help="Write tests that needed a rerun to this JSON file.",
    )


class FlakyReport:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.reruns: Counter[str] = Counter()
        self.final: dict[str, str] = {}

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.outcome == "rerun":
            self.reruns[report.nodeid] += 1
        elif report.when == "call" or report.outcome == "failed":
            self.final[report.nodeid] = report.outcome

    def pytest_sessionfinish(self) -> None:
        entries = [
            {"nodeid": nodeid, "reruns": n, "final_outcome": self.final.get(nodeid, "unknown")}
            for nodeid, n in sorted(self.reruns.items())
        ]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"tests_with_reruns": entries}, indent=2) + "\n")


def pytest_configure(config: pytest.Config) -> None:
    path: Path | None = config.getoption("--flaky-report")
    # xdist workers forward their reports to the controller; only the controller writes.
    if path is not None and not hasattr(config, "workerinput"):
        config.pluginmanager.register(FlakyReport(path), "flaky-report")
