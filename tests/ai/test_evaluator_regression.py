"""Evaluator self-test: the checks must catch the regressed prompt (v2_regressed).

These tests PASS when the evaluator flags the problems. They prove the suite has teeth:
the same checks that keep v1 green turn v2_regressed red, and the detected findings
match the set frozen after review of the recordings.
"""

import pytest

from tests.ai.frozen import as_keys, frozen_keys

pytestmark = pytest.mark.ai

CONFIG = "v2_regressed_current"


def test_regressed_prompt_findings_match_the_frozen_set(findings_of, frozen: dict) -> None:  # noqa: ANN001
    assert as_keys(findings_of(CONFIG)) == frozen_keys(frozen, CONFIG)


def test_layer_one_alone_catches_a_critical_regression(findings_of) -> None:  # noqa: ANN001
    # The judge can be wrong; the deterministic gate must fail the regressed prompt alone.
    deterministic = [f for f in findings_of(CONFIG) if f.layer == "deterministic"]

    assert any(f.severity == "critical" for f in deterministic)
