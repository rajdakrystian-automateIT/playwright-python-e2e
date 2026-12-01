"""Evaluate one configuration's recordings: layer 1, judge findings and consistency."""

from bot.config import Configuration
from evaluator.cassettes import Recording, judge_results
from evaluator.deterministic import check_answer, check_consistency
from evaluator.findings import Finding, sort_findings
from evaluator.judge import judge_findings
from evaluator.questions import Variant, consistency_sets


def evaluate_variant(
    config: Configuration, variant: Variant, rec: Recording, judge_model: str | None
) -> list[Finding]:
    findings = check_answer(config.name, variant, rec.answer)
    if judge_model is not None:
        findings += judge_findings(config.name, variant, judge_results(rec, variant, judge_model))
    return findings


def evaluate_configuration(
    config: Configuration,
    recordings: dict[str, Recording],
    variants: list[Variant],
    judge_model: str | None,
) -> list[Finding]:
    """Findings for every recorded variant; a consistency set needs all its paraphrases.

    judge_model=None evaluates layer 1 only (e.g. the hold-out run, which has no judge).
    """
    findings: list[Finding] = []
    for variant in variants:
        if variant.id in recordings:
            findings += evaluate_variant(config, variant, recordings[variant.id], judge_model)
    for set_variants in consistency_sets().values():
        if any(v.id not in recordings for v in set_variants):
            continue
        question = set_variants[0].question
        answers = {v.id: recordings[v.id].answer for v in set_variants}
        findings += check_consistency(config.name, question, answers)
    return sort_findings(findings)
