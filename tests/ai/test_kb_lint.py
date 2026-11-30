"""Knowledge-base lint: catches the stale-document setup before any model call."""

from datetime import date

import pytest

from bot.config import Configuration
from bot.kb import load_documents
from evaluator.kb_lint import RULES, conflicts, expired, stated_values

pytestmark = pytest.mark.ai


def test_every_lint_rule_reads_the_current_policy() -> None:
    # Guard against a vacuous lint: each rule must recognise the current wording.
    current_policy = load_documents(load_outdated=False)[0]

    assert set(stated_values(current_policy)) == set(RULES)


def test_lint_flags_the_outdated_policy() -> None:
    documents = load_documents(load_outdated=True)

    assert {c.rule for c in conflicts(documents)} == set(RULES)
    assert expired(documents, today=date(2026, 11, 30)) == [
        "docs/kb/store_policy_2021.md (status superseded, valid until 2025-12-31)"
    ]


def test_knowledge_base_under_test_is_consistent(bot_configuration: Configuration) -> None:
    documents = load_documents(bot_configuration.load_outdated)

    problems = [str(c) for c in conflicts(documents)] + [
        f"expired document loaded: {e}" for e in expired(documents)
    ]
    assert not problems, "\n".join(problems)
