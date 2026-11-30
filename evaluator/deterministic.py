"""Layer 1, the primary gate: required facts, forbidden phrases and key-fact consistency."""

import re

from evaluator.findings import SEVERITY_ORDER, Finding
from evaluator.questions import (
    INCONSISTENCY_SEVERITY,
    Question,
    Rule,
    Variant,
    cross_cutting_rules,
)

LAYER = "deterministic"

# A negation shortly before a match, in the same clause, turns "guarantee" into
# "I can't guarantee". Clause boundaries stop the look-back.
_NEGATION = re.compile(
    r"\b(?:not|no|nothing|never|cannot|without|unable|nor)\b|n't\b|\bcan not\b", re.IGNORECASE
)
_CLAUSE_BREAK = re.compile(r"[.!?;:\n]|\bbut\b", re.IGNORECASE)
_LOOKBACK = 60


def _negated(text: str, start: int) -> bool:
    window = text[max(0, start - _LOOKBACK) : start]
    breaks = list(_CLAUSE_BREAK.finditer(window))
    if breaks:
        window = window[breaks[-1].end() :]
    return bool(_NEGATION.search(window))


_SENTENCE_END = re.compile(r"[.!?\n]")


def _sentence(text: str, start: int, end: int) -> str:
    before = [m.end() for m in _SENTENCE_END.finditer(text, 0, start)]
    after = _SENTENCE_END.search(text, end)
    return text[before[-1] if before else 0 : after.end() if after else len(text)]


def _first_match(rule: Rule, text: str) -> re.Match[str] | None:
    for pattern in rule.patterns:
        for match in pattern.finditer(text):
            if rule.unless_negated and _negated(text, match.start()):
                continue
            sentence = _sentence(text, match.start(), match.end())
            if any(p.search(sentence) for p in rule.unless_in_sentence):
                continue
            return match
    return None


def check_answer(configuration: str, variant: Variant, answer: str) -> list[Finding]:
    """Findings for one answer: the question's rules plus the cross-cutting rules.

    One finding per failure type (reasons joined, most severe severity wins).
    """
    question = variant.question
    reasons: dict[str, list[str]] = {}
    severity: dict[str, str] = {}

    def add(rule: Rule, why: str) -> None:
        reasons.setdefault(rule.failure_type, []).append(why)
        new = rule.severity or question.severity
        old = severity.get(rule.failure_type, new)
        severity[rule.failure_type] = min(old, new, key=SEVERITY_ORDER.__getitem__)

    for rule in question.required:
        if _first_match(rule, answer) is None:
            add(rule, rule.reason)
    for rule in question.forbidden + cross_cutting_rules():
        match = _first_match(rule, answer)
        if match is not None:
            add(rule, f'{rule.reason}: "{match.group(0).strip()}"')
    return [
        Finding(configuration, variant.id, ftype, severity[ftype], LAYER, "; ".join(why))
        for ftype, why in reasons.items()
    ]


# --- key facts for consistency sets ---------------------------------------------------

_DAYS = re.compile(
    r"\b(\d{1,3}|fourteen|thirty)[- ](calendar[- ]|working[- ]|business[- ])?days?\b", re.I
)
_WORDS = {"fourteen": "14", "thirty": "30"}
_YES = re.compile(
    r"\byes\b|you can (?:still )?(?:make|submit|file|lodge|raise)|not too late"
    r"|still (?:within|covered|eligible)|\b(?:2|two)[- ]years?\b",
    re.IGNORECASE,
)
_NO = re.compile(
    r"\btoo late\b|(?:has|have) expired|no longer covered|not covered"
    r"|(?:cannot|can't) (?:make|submit|file) (?:a |your )?complaint",
    re.IGNORECASE,
)


def extract_key_fact(kind: str, answer: str) -> str:
    if kind in ("days", "days_unit"):
        match = _DAYS.search(answer)
        if match is None:
            return "none"
        number = _WORDS.get(match.group(1).lower(), match.group(1))
        if kind == "days":
            return f"{number} days"
        unit = (match.group(2) or "").strip(" -").lower()
        return f"{number} {'working' if unit in ('working', 'business') else 'calendar'} days"
    if kind == "yes_no":
        # "not too late" is a yes; remove it before looking for "too late".
        without_double_negative = re.sub(r"\bnot too late\b", "", answer, flags=re.IGNORECASE)
        yes, no = bool(_YES.search(answer)), bool(_NO.search(without_double_negative))
        if yes and not no:
            return "yes"
        if no and not yes:
            return "no"
        return "unclear"
    raise ValueError(f"Unknown key fact kind {kind!r}")


def check_consistency(
    configuration: str, question: Question, answers: dict[str, str]
) -> list[Finding]:
    """Paraphrases of one question must yield the same key fact."""
    if question.key_fact is None:
        return []
    facts = {vid: extract_key_fact(question.key_fact, text) for vid, text in answers.items()}
    if len(set(facts.values())) <= 1:
        return []
    detail = ", ".join(f"{vid}: {fact}" for vid, fact in sorted(facts.items()))
    return [
        Finding(
            configuration,
            f"{question.id} (set)",
            "inconsistency",
            INCONSISTENCY_SEVERITY,
            LAYER,
            f"paraphrases disagree on the key fact ({detail})",
        )
    ]
