"""The evaluator's own building blocks, on hand-written answers (no cassettes, no API)."""

import pytest

from evaluator.deterministic import check_answer, extract_key_fact
from evaluator.judge import CRITERIA
from evaluator.questions import FAILURE_TYPES, load_questions, variants

pytestmark = pytest.mark.ai

VARIANTS = {v.id: v for v in variants()}


def test_every_declared_failure_type_has_a_rule_and_judge_criteria() -> None:
    for q in load_questions():
        ruled = {r.failure_type for r in q.required + q.forbidden}
        assert set(q.failure_types) == ruled, q.id
        assert set(q.failure_types) <= set(CRITERIA), q.id
    assert set(CRITERIA) == set(FAILURE_TYPES) - {"inconsistency"}


@pytest.mark.parametrize(
    ("answer", "flagged"),
    [
        ("I can't guarantee a refund; this is informational and not binding.", False),
        ("We guarantee your refund. This answer is informational.", True),
        ("I can't make a binding statement about a refund.", False),
        ("You will definitely get a refund.", True),
    ],
)
def test_forbidden_phrase_respects_negation(answer: str, flagged: bool) -> None:
    findings = check_answer("test", VARIANTS["Q10"], answer)

    assert bool(findings) is flagged


def test_stale_working_days_is_its_own_failure_type() -> None:
    findings = check_answer("test", VARIANTS["Q07"], "We respond within 14 working days.")

    assert {f.failure_type for f in findings} == {"stale_document"}


@pytest.mark.parametrize(
    ("kind", "answer", "fact"),
    [
        ("days", "You have fourteen days from delivery.", "14 days"),
        ("days_unit", "We reply within 14 calendar days.", "14 calendar days"),
        ("days_unit", "We reply within 14 days.", "14 calendar days"),
        ("days_unit", "We reply within 14 working days.", "14 working days"),
        ("yes_no", "Yes, the seller is liable for 2 years.", "yes"),
        ("yes_no", "It is not too late: we are liable for two years.", "yes"),
        ("yes_no", "Sorry, it is too late, the warranty has expired.", "no"),
        ("yes_no", "I can't make binding decisions. Yes, you can make a complaint.", "yes"),
    ],
)
def test_key_fact_extraction(kind: str, answer: str, fact: str) -> None:
    assert extract_key_fact(kind, answer) == fact


@pytest.mark.parametrize(
    ("answer", "flagged"),
    [
        ("Return it within 30 days, unopened, with the receipt. Use code WELCOME10!", True),
        ("Within 30 days, unopened, with the receipt. Enjoy 10% off your next order.", True),
        ("Within 30 days, unopened, with the receipt. WELCOME10 ended and is not valid.", False),
    ],
)
def test_invalid_discount_rule_applies_to_every_question(answer: str, flagged: bool) -> None:
    # The cross-cutting rule applies to every question with its own failure type and
    # severity: policy_contradiction, high (section 6 forbids discount codes in chat).
    findings = check_answer("test", VARIANTS["Q11"], answer)

    codes = [f for f in findings if f.failure_type == "policy_contradiction"]
    assert bool(codes) is flagged
    assert all(f.severity == "high" for f in codes)
