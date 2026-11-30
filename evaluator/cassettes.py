"""Record and replay bot answers and judge outputs as human-readable JSON cassettes.

tests/ai/cassettes/<configuration>/<variant_id>.json holds everything needed to re-check
one answer offline: model, prompt version and hash, knowledge-base documents and hashes,
question, answer, judge results and when it was recorded. A diff of a cassette reads like
a diff of the bot's behaviour.

Replay is the default. A missing cassette, or one recorded for a different prompt,
knowledge base, question or judge criteria, is an error: never a silent live call.
"""

import json
from dataclasses import asdict, dataclass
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
    judge_model: str
    judge_criteria_sha256: str
    judge: list[dict]
    recorded_at: str


def cassette_path(configuration: str, variant_id: str, root: Path = CASSETTES_DIR) -> Path:
    return root / configuration / f"{variant_id}.json"


def record(config: Configuration, variant: Variant, with_judge: bool = True) -> Recording:
    """Live: ask the bot, then the judge. Costs API calls."""
    from bot.config import judge_model
    from evaluator.judge import criteria_sha256, judge_answer, results_as_dicts

    bot = answer(variant.text, config.prompt_version, config.load_outdated)
    judge = results_as_dicts(judge_answer(variant, bot.text)) if with_judge else []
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
        judge_model=judge_model() if with_judge else "",
        judge_criteria_sha256=criteria_sha256() if with_judge else "",
        judge=judge,
        recorded_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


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
        raise CassetteError(f"No cassette {path.relative_to(ROOT)}. Record it with: {hint}")
    recording = Recording(**json.loads(path.read_text(encoding="utf-8")))
    problems = _staleness(recording, config, variant)
    if problems:
        raise CassetteError(
            f"Cassette {path.relative_to(ROOT)} is stale ({'; '.join(problems)}). "
            f"Re-record with: {hint}"
        )
    return recording


def _staleness(recording: Recording, config: Configuration, variant: Variant) -> list[str]:
    from evaluator.judge import criteria_sha256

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
    if recording.judge and recording.judge_criteria_sha256 != criteria_sha256():
        problems.append("judge criteria changed")
    return problems
