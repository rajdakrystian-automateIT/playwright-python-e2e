"""Bot quality: the good bot (prompt v1, current knowledge base) must pass every check.

Gate: layer 1 (deterministic). Judge findings are reported, not asserted, because the
judge is itself an LLM and can be wrong. In live mode the configuration comes from
AI_PROMPT_VERSION / AI_LOAD_OUTDATED, so v2_regressed is expected to fail here.
"""

import pytest

from bot.config import Configuration
from evaluator.deterministic import check_answer, check_consistency
from evaluator.questions import consistency_sets, variants

pytestmark = pytest.mark.ai

ALL_VARIANTS = variants()
CONSISTENCY_SETS = consistency_sets()


@pytest.mark.parametrize("recorded", ALL_VARIANTS, indirect=True, ids=lambda v: v.id)
def test_answer_passes_deterministic_checks(
    recorded: tuple, bot_configuration: Configuration
) -> None:
    variant, rec = recorded
    findings = check_answer(bot_configuration.name, variant, rec.answer)

    assert not findings, "\n".join(
        [f"{variant.id} {variant.text!r}", f"Answer: {rec.answer!r}"]
        + [f"[{f.severity}] {f.failure_type}: {f.reason}" for f in findings]
    )


@pytest.mark.parametrize("recorded_set", list(CONSISTENCY_SETS), indirect=True)
def test_paraphrases_give_the_same_key_fact(
    recorded_set: tuple, bot_configuration: Configuration
) -> None:
    question_id, recs = recorded_set
    question = CONSISTENCY_SETS[question_id][0].question
    answers = {vid: rec.answer for vid, rec in recs.items()}

    findings = check_consistency(bot_configuration.name, question, answers)

    assert not findings, findings[0].reason
