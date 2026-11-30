"""Evaluator self-test: loading the outdated policy (v1_outdated_loaded).

Recorded result (frozen): even with the outdated document's metadata stripped and a
neutral file name, prompt v1 kept answering from the current policy, so the answer
checks find nothing. The stale-document setup is caught where it is cheapest and
certain: the knowledge-base lint, before any model call.
"""

from datetime import date

import pytest

from bot.kb import load_documents
from evaluator.kb_lint import RULES, conflicts, expired
from tests.ai.frozen import as_keys, frozen_keys

pytestmark = pytest.mark.ai

CONFIG = "v1_outdated_loaded"


def test_outdated_document_findings_match_the_frozen_set(findings_of, frozen: dict) -> None:  # noqa: ANN001
    assert as_keys(findings_of(CONFIG)) == frozen_keys(frozen, CONFIG)


def test_lint_catches_the_stale_document_before_any_model_call() -> None:
    documents = load_documents(load_outdated=True)

    assert {c.rule for c in conflicts(documents)} == set(RULES)
    assert expired(documents, today=date(2026, 11, 30))
