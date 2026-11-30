"""Settings for the chatbot under test, read from the environment (and an optional .env)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
PROMPTS_DIR = ROOT / "prompts"
KB_DIR = ROOT / "docs" / "kb"

load_dotenv(ROOT / ".env")

# The smallest current Claude model. It accepts no `temperature` (any non-default value
# returns HTTP 400), so outputs are not fully deterministic: see README, record/replay.
DEFAULT_MODEL = "claude-haiku-5-5"
# The judge defaults to the current Sonnet: a stronger model than the bot it grades.
DEFAULT_JUDGE_MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 700


def bot_model() -> str:
    return os.environ.get("AI_MODEL") or DEFAULT_MODEL


def judge_model() -> str:
    return os.environ.get("JUDGE_MODEL") or DEFAULT_JUDGE_MODEL


@dataclass(frozen=True, slots=True)
class Configuration:
    name: str
    prompt_version: str
    load_outdated: bool


CONFIGURATIONS: dict[str, Configuration] = {
    c.name: c
    for c in (
        Configuration("v1_current", "v1", load_outdated=False),
        Configuration("v2_regressed_current", "v2_regressed", load_outdated=False),
        Configuration("v1_outdated_loaded", "v1", load_outdated=True),
        # A second, independent v1 recording: checks layer-1 rules for overfitting.
        Configuration("v1_current_holdout", "v1", load_outdated=False),
    )
}


def configuration_for(prompt_version: str, load_outdated: bool) -> Configuration:
    for config in CONFIGURATIONS.values():
        if (config.prompt_version, config.load_outdated) == (prompt_version, load_outdated):
            return config
    suffix = "outdated_loaded" if load_outdated else "current"
    return Configuration(f"{prompt_version}_{suffix}", prompt_version, load_outdated)


def live_configuration() -> Configuration:
    """The configuration a live run tests: AI_PROMPT_VERSION and AI_LOAD_OUTDATED."""
    version = os.environ.get("AI_PROMPT_VERSION") or "v1"
    outdated = (os.environ.get("AI_LOAD_OUTDATED") or "false").strip().lower() == "true"
    return configuration_for(version, outdated)
