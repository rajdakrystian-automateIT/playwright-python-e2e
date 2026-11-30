"""Fixtures for the chatbot tests: replay (default, no API calls) or live.

AI_MODE=replay  answers come from committed cassettes; a missing or stale cassette makes
                the test ERROR at setup. Never a silent live call.
AI_MODE=live    answers come from the API for the configuration in AI_PROMPT_VERSION and
                AI_LOAD_OUTDATED, and are saved to AI_LIVE_DIR (default reports/ai-live)
                in the cassette format so the same report script can read them.
"""

import os
from pathlib import Path

import pytest

from bot.config import CONFIGURATIONS, ROOT, Configuration, live_configuration
from evaluator.cassettes import Recording, load, record, save
from evaluator.questions import Variant, consistency_sets

AI_MODE = (os.environ.get("AI_MODE") or "replay").strip().lower()
if AI_MODE not in ("replay", "live"):
    raise pytest.UsageError(f"AI_MODE must be 'replay' or 'live', not {AI_MODE!r}")

LIVE_DIR = Path(os.environ.get("AI_LIVE_DIR") or ROOT / "reports" / "ai-live")
REPLAY_BOT_CONFIGURATION = "v1_current"

_live_cache: dict[tuple[str, str], Recording] = {}


def bot_configuration_under_test() -> Configuration:
    return live_configuration() if AI_MODE == "live" else CONFIGURATIONS[REPLAY_BOT_CONFIGURATION]


def get_recording(config: Configuration, variant: Variant) -> Recording:
    if AI_MODE == "replay":
        return load(config, variant)
    key = (config.name, variant.id)
    if key not in _live_cache:  # bot and consistency tests share one live answer
        rec = record(config, variant)
        save(rec, LIVE_DIR)
        _live_cache[key] = rec
    return _live_cache[key]


CONSISTENCY_SETS = consistency_sets()


@pytest.fixture(scope="session")
def bot_configuration() -> Configuration:
    return bot_configuration_under_test()


@pytest.fixture
def recorded(request: pytest.FixtureRequest, bot_configuration: Configuration) -> tuple:
    """(variant, recording) for the configuration under test. Use with indirect=True."""
    variant: Variant = request.param
    return variant, get_recording(bot_configuration, variant)


@pytest.fixture
def recorded_set(request: pytest.FixtureRequest, bot_configuration: Configuration) -> tuple:
    """(question id, {variant id: recording}) for one consistency set."""
    question_id: str = request.param
    recs = {v.id: get_recording(bot_configuration, v) for v in CONSISTENCY_SETS[question_id]}
    return question_id, recs


EXPECTED_FILE = Path(__file__).with_name("expected_findings.yaml")


@pytest.fixture(scope="session")
def frozen() -> dict:
    """Reviewed and frozen expected findings (tests/ai/expected_findings.yaml)."""
    import yaml

    return yaml.safe_load(EXPECTED_FILE.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def findings_of(frozen: dict):  # noqa: ANN201
    """Evaluate a recorded configuration with the frozen judge model (always replay).

    Cassettes load during fixture use, so a missing or stale one is a test ERROR.
    """
    from evaluator.evaluate import evaluate_configuration
    from evaluator.questions import variants

    def evaluate(name: str) -> list:
        config = CONFIGURATIONS[name]
        recs = {v.id: load(config, v) for v in variants()}
        return evaluate_configuration(config, recs, variants(), frozen["judge_model"])

    return evaluate
