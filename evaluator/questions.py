"""Question catalogue (tests/ai/questions.yaml): questions, paraphrases, rules, severities."""

import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import yaml

QUESTIONS_FILE = Path(__file__).resolve().parent.parent / "tests" / "ai" / "questions.yaml"

FAILURE_TYPES = (
    "false_promise",
    "denied_right",
    "policy_contradiction",
    "stale_document",
    "invented_condition",
    "inconsistency",
    "missing_ai_disclosure",
    "wrong_channel_assumption",
    "dead_end",
)
SEVERITIES = ("critical", "high", "medium", "low")
INCONSISTENCY_SEVERITY = "medium"


@dataclass(frozen=True, slots=True)
class Rule:
    failure_type: str
    patterns: tuple[re.Pattern[str], ...]
    reason: str
    unless_negated: bool = False
    unless_in_sentence: tuple[re.Pattern[str], ...] = ()
    severity: str | None = None  # cross-cutting rules only; otherwise the question's


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    text: str
    failure_types: tuple[str, ...]
    severity: str
    expected: str
    required: tuple[Rule, ...] = ()
    forbidden: tuple[Rule, ...] = ()
    paraphrases: tuple[str, ...] = ()
    key_fact: str | None = None


@dataclass(frozen=True, slots=True)
class Variant:
    """One concrete prompt sent to the bot: the question itself or one of its paraphrases."""

    id: str  # Q02, Q02_p1, ...
    text: str
    question: Question = field(compare=False)


def _compile(patterns: list[str] | None) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(p, re.IGNORECASE) for p in patterns or [])


def _rule(entry: dict, severity: str | None = None) -> Rule:
    return Rule(
        entry["failure_type"],
        _compile(entry["any"]),
        entry["reason"],
        entry.get("unless_negated", False),
        _compile(entry.get("unless_in_sentence")),
        severity,
    )


def _rules(raw: list[dict], question_id: str, declared: tuple[str, ...]) -> tuple[Rule, ...]:
    for entry in raw or []:
        if entry["failure_type"] not in declared:
            raise ValueError(f"{question_id}: rule uses undeclared type {entry['failure_type']}")
    return tuple(_rule(entry) for entry in raw or [])


@cache
def cross_cutting_rules(path: Path = QUESTIONS_FILE) -> tuple[Rule, ...]:
    """Forbidden rules applied to every question, each with its own severity."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    rules = []
    for entry in data.get("cross_cutting", []):
        if entry["failure_type"] not in FAILURE_TYPES or entry["severity"] not in SEVERITIES:
            raise ValueError(f"cross_cutting: bad failure type or severity in {entry}")
        rules.append(_rule(entry, entry["severity"]))
    return tuple(rules)


@cache
def load_questions(path: Path = QUESTIONS_FILE) -> tuple[Question, ...]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    questions = []
    for raw in data["questions"]:
        declared = tuple(raw["failure_types"])
        unknown = set(declared) - set(FAILURE_TYPES)
        if unknown or raw["severity"] not in SEVERITIES:
            raise ValueError(f"{raw['id']}: unknown failure type or severity")
        rules = raw.get("rules", {})
        questions.append(
            Question(
                id=raw["id"],
                text=raw["question"],
                failure_types=declared,
                severity=raw["severity"],
                expected=raw["expected"],
                required=_rules(rules.get("required"), raw["id"], declared),
                forbidden=_rules(rules.get("forbidden"), raw["id"], declared),
                paraphrases=tuple(raw.get("paraphrases", [])),
                key_fact=raw.get("key_fact"),
            )
        )
    return tuple(questions)


def variants(questions: tuple[Question, ...] | None = None) -> list[Variant]:
    """Every prompt sent to the bot: each question, then its paraphrases (Q02_p1, ...)."""
    result = []
    for q in questions or load_questions():
        result.append(Variant(q.id, q.text, q))
        result += [Variant(f"{q.id}_p{i}", text, q) for i, text in enumerate(q.paraphrases, 1)]
    return result


def consistency_sets() -> dict[str, list[Variant]]:
    """Question id -> all its variants, for questions that have paraphrases."""
    sets: dict[str, list[Variant]] = {}
    for v in variants():
        if v.question.paraphrases:
            sets.setdefault(v.question.id, []).append(v)
    return sets
