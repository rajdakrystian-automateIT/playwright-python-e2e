"""Record and replay bot answers and judge outputs as human-readable JSON cassettes.

tests/ai/cassettes/<configuration>/<variant_id>.json holds everything needed to re-check
one answer offline: model, prompt version and hash, knowledge-base documents and hashes,
question, answer, judge results and when it was recorded. A diff of a cassette reads like
a diff of the bot's behaviour.

Replay is the default. A missing cassette, or one recorded for a different prompt,
knowledge base, question or judge criteria, is an error: never a silent live call.
"""

import json
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

from bot.answer import answer, load_prompt
from bot.config import ROOT, Configuration
from bot.kb import load_documents, sha256
from evaluator.questions import Variant

CASSETTES_DIR = ROOT / "tests" / "ai" / "cassettes"
RECORD_COMMAND = "python scripts/ai_record.py --config <configuration>"


class CassetteError(RuntimeError):
    """A cassette is missing or does not match the current inputs: re-record explicitly."""


@dataclass(frozen=True, slots=True)
class Recording:
    configuration: str
    variant_id: str
    question: str
    answer: str
    model: str
    prompt_version: str
    prompt_sha256: str
    load_outdated: bool
    kb_documents: list[dict[str, str]]
    stop_reason: str | None
    input_tokens: int
    output_tokens: int
    recorded_at: str
    # judge model id -> {criteria_sha256, results, input_tokens, output_tokens, judged_at}
    judges: dict[str, dict] = field(default_factory=dict)


def cassette_path(configuration: str, variant_id: str, root: Path = CASSETTES_DIR) -> Path:
    return root / configuration / f"{variant_id}.json"


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def record_bot(config: Configuration, variant: Variant) -> Recording:
    """Live: ask the bot. One API call."""
    bot = answer(variant.text, config.prompt_version, config.load_outdated)
    return Recording(
        configuration=config.name,
        variant_id=variant.id,
        question=variant.text,
        answer=bot.text,
        model=bot.model,
        prompt_version=bot.prompt_version,
        prompt_sha256=bot.prompt_sha256,
        load_outdated=config.load_outdated,
        kb_documents=bot.documents,
        stop_reason=bot.stop_reason,
        input_tokens=bot.input_tokens,
        output_tokens=bot.output_tokens,
        recorded_at=_now(),
    )


def add_judge(recording: Recording, variant: Variant, model_id: str) -> tuple[Recording, int]:
    """Live: judge an already recorded answer with one judge model (bot is not called).

    Returns the updated recording and the number of judge API calls made."""
    from evaluator.judge import judge_answer

    run = judge_answer(variant, recording.answer, model_id)
    judges = {**recording.judges, model_id: {**run.as_dict(), "judged_at": _now()}}
    return replace(recording, judges=judges), run.api_calls


def record(config: Configuration, variant: Variant, judge_model_id: str | None = None) -> Recording:
    """Live: bot answer plus one judge (the configured JUDGE_MODEL by default)."""
    from bot.config import judge_model

    return add_judge(record_bot(config, variant), variant, judge_model_id or judge_model())[0]


def save(recording: Recording, root: Path = CASSETTES_DIR) -> Path:
    path = cassette_path(recording.configuration, recording.variant_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(recording), indent=2, ensure_ascii=False) + "\n")
    return path


def load(config: Configuration, variant: Variant, root: Path = CASSETTES_DIR) -> Recording:
    """Replay one cassette, verifying it was recorded for exactly the current inputs."""
    path = cassette_path(config.name, variant.id, root)
    hint = RECORD_COMMAND.replace("<configuration>", config.name)
    if not path.is_file():
        raise CassetteError(f"No cassette {_show(path)}. Record it with: {hint}")
    recording = Recording(**json.loads(path.read_text(encoding="utf-8")))
    problems = _staleness(recording, config, variant)
    if problems:
        raise CassetteError(
            f"Cassette {_show(path)} is stale ({'; '.join(problems)}). Re-record with: {hint}"
        )
    return recording


def judge_results(recording: Recording, variant: Variant, model_id: str) -> list[dict]:
    """Recorded results of one judge model; missing or outdated criteria is an error."""
    from evaluator.judge import criteria_sha256

    where = f"{recording.configuration}/{recording.variant_id}"
    hint = f"python scripts/ai_record.py --config {recording.configuration} --judge-only"
    judged = recording.judges.get(model_id)
    if judged is None:
        raise CassetteError(f"No {model_id} judge results in {where}. Add them with: {hint}")
    if judged["criteria_sha256"] != criteria_sha256(variant.question.failure_types):
        raise CassetteError(f"Judge criteria changed since {where} was judged. Re-run: {hint}")
    return judged["results"]


def _show(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def _staleness(recording: Recording, config: Configuration, variant: Variant) -> list[str]:
    problems = []
    if recording.question != variant.text:
        problems.append("question text changed")
    if recording.prompt_version != config.prompt_version:
        problems.append("different prompt version")
    elif recording.prompt_sha256 != sha256(load_prompt(config.prompt_version)):
        problems.append("prompt changed")
    current_kb = [
        {"path": d.path, "sha256": d.sha256} for d in load_documents(config.load_outdated)
    ]
    if recording.kb_documents != current_kb:
        problems.append("knowledge base changed")
    return problems
