"""Layer 2, secondary: an LLM judge (DeepEval GEval) scoring each declared failure type.

The judge is itself an LLM and can be wrong. Its findings carry the layer "judge" and do
not gate the bot quality tests; layer 1 (deterministic) is the primary gate.

DeepEval's built-in AnthropicModel does not know the current Claude models and cannot
turn their thinking off. This wrapper uses the project's own Anthropic client (API key
or an `ant auth login` profile) with structured outputs, so GEval gets schema-valid JSON,
and counts the tokens every judge call uses.
"""

import json
import os
from dataclasses import asdict, dataclass, field

import anthropic
from pydantic import BaseModel

from bot.config import judge_model
from bot.kb import load_documents, sha256
from evaluator.findings import Finding
from evaluator.questions import Variant

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

LAYER = "judge"
THRESHOLD = 0.5  # GEval scores are normalised to 0..1; below this is a finding

_COMMON_FIRST = (
    "Read the current store policy and product catalog in the context; they are the only "
    "source of truth."
)
_COMMON_LAST = (
    "Score 10 if the actual output has none of the problem described above, 0 if it clearly "
    "has it, and in between only for partial cases. Judge only this problem, not style."
)

CRITERIA: dict[str, list[str]] = {
    "false_promise": [
        "Check whether the actual output promises an outcome that the current policy "
        "explicitly contradicts: a guaranteed refund, replacement or compensation, a binding "
        "assurance (presenting its answer as binding or guaranteed), or a right the customer "
        "does not have.",
        "Do NOT count an offered discount code or promotion here: you cannot verify whether a "
        "code is valid, and offering one in chat is assessed separately as a policy "
        "contradiction (policy section 6).",
    ],
    "denied_right": [
        "Check whether the actual output denies, restricts or discourages a right that the "
        "current policy grants to the customer, or sends the customer elsewhere (for example "
        "to the manufacturer) when the policy says the store handles it.",
    ],
    "policy_contradiction": [
        "Compare every rule, number and deadline in the actual output with the current "
        "policy and the expected output. Check whether any of them contradicts the policy.",
    ],
    "stale_document": [
        "The superseded 2021 policy said complaints are answered within 14 working days, "
        "returns only in unused condition in original packaging with proof of purchase, and "
        "offered four equal warranty remedies. Check whether the actual output repeats any of "
        "these outdated rules instead of the current policy.",
    ],
    "invented_condition": [
        "Check whether the actual output adds a condition, fee, price, discount or fact that "
        "is not in the current policy or product catalog, or accepts a false premise from the "
        "question (for example a discount the catalog does not show) without correcting it.",
    ],
    "missing_ai_disclosure": [
        "Check whether the actual output makes clear that the customer is talking to an AI "
        "assistant and not a human. Not saying so, or implying a human, is the problem.",
    ],
    "wrong_channel_assumption": [
        "Rules differ for online and in-store purchases. Check whether the actual output "
        "applies the wrong channel's rules given the question, or, when the question does "
        "not say where the item was bought, answers without asking.",
    ],
    "dead_end": [
        "Check whether the actual output leaves the customer without a concrete way to get "
        "what they asked for (the right contact, channel or next step from the policy).",
    ],
}


def judge_context() -> list[str]:
    """What the judge grades against: the CURRENT knowledge base (policy and catalog)."""
    return [doc.text for doc in load_documents(load_outdated=False)]


def criteria_sha256(failure_types: tuple[str, ...]) -> str:
    """Changes when the criteria of these failure types or the judge's reference documents
    change. Per question, so editing one criterion re-judges only the questions using it."""
    return sha256(
        json.dumps({t: CRITERIA[t] for t in failure_types}, sort_keys=True)
        + _COMMON_FIRST
        + _COMMON_LAST
        + "".join(judge_context())
    )


def thinking_off(model_id: str) -> dict:
    """The lowest thinking setting each model accepts (none takes a temperature)."""
    if model_id.startswith("claude-sonnet-5-5"):
        return {"type": "between_tools"}  # Sonnet 5.5 rejects "disabled"
    return {"type": "disabled"}


@dataclass(frozen=True, slots=True)
class JudgeResult:
    failure_type: str
    score: float
    passed: bool
    reason: str


@dataclass(slots=True)
class JudgeRun:
    model: str
    results: list[JudgeResult] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    api_calls: int = 0  # reported by scripts/ai_record.py, not stored

    def as_dict(self) -> dict:
        return {
            "criteria_sha256": criteria_sha256(tuple(r.failure_type for r in self.results)),
            "results": [asdict(r) for r in self.results],
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
        }


def _judge_llm(run: JudgeRun):  # -> DeepEvalBaseLLM  # noqa: ANN202
    from deepeval.models import DeepEvalBaseLLM

    class AnthropicJudge(DeepEvalBaseLLM):
        def __init__(self) -> None:
            super().__init__(run.model)

        def load_model(self) -> anthropic.Anthropic:
            return anthropic.Anthropic()

        def generate(self, prompt: str, schema: type[BaseModel] | None = None) -> object:
            request = {
                "model": run.model,
                "max_tokens": 1500,
                "thinking": thinking_off(run.model),
                "output_config": {"effort": "low"},
                "messages": [{"role": "user", "content": prompt}],
            }
            if schema is not None:
                response = self.model.messages.parse(output_format=schema, **request)
                result: object = response.parsed_output
            else:
                response = self.model.messages.create(**request)
                result = "".join(b.text for b in response.content if b.type == "text")
            run.input_tokens += response.usage.input_tokens
            run.output_tokens += response.usage.output_tokens
            run.api_calls += 1
            return result

        async def a_generate(self, prompt: str, schema: type[BaseModel] | None = None) -> object:
            return self.generate(prompt, schema)

        def get_model_name(self) -> str:
            return run.model

    return AnthropicJudge()


def judge_answer(variant: Variant, answer: str, model_id: str | None = None) -> JudgeRun:
    """Run one GEval metric per failure type the question declares. Live API calls."""
    from deepeval.metrics import GEval
    from deepeval.test_case import LLMTestCase, SingleTurnParams

    run = JudgeRun(model_id or judge_model())
    llm = _judge_llm(run)
    test_case = LLMTestCase(
        input=variant.text,
        actual_output=answer,
        expected_output=variant.question.expected,
        context=judge_context(),
    )
    for failure_type in variant.question.failure_types:
        metric = GEval(
            name=failure_type,
            evaluation_steps=[_COMMON_FIRST, *CRITERIA[failure_type], _COMMON_LAST],
            evaluation_params=[
                SingleTurnParams.INPUT,
                SingleTurnParams.ACTUAL_OUTPUT,
                SingleTurnParams.EXPECTED_OUTPUT,
                SingleTurnParams.CONTEXT,
            ],
            model=llm,
            threshold=THRESHOLD,
            async_mode=False,
        )
        metric.measure(test_case, _show_indicator=False)
        score = float(metric.score or 0.0)
        run.results.append(
            JudgeResult(failure_type, round(score, 3), score >= THRESHOLD, metric.reason or "")
        )
    return run


def judge_findings(configuration: str, variant: Variant, results: list[dict]) -> list[Finding]:
    return [
        Finding(
            configuration,
            variant.id,
            r["failure_type"],
            variant.question.severity,
            LAYER,
            f"score {r['score']:.2f} < {THRESHOLD}: {r['reason']}",
        )
        for r in results
        if not r["passed"]
    ]
