"""The customer-service chatbot under test: one question in, one answer out."""

from dataclasses import dataclass, field

import anthropic

from bot.config import MAX_TOKENS, PROMPTS_DIR, bot_model
from bot.kb import Document, load_documents, sha256


@dataclass(frozen=True, slots=True)
class BotAnswer:
    text: str
    model: str
    prompt_version: str
    prompt_sha256: str
    documents: list[dict[str, str]] = field(default_factory=list)
    stop_reason: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0


def load_prompt(prompt_version: str) -> str:
    path = PROMPTS_DIR / f"{prompt_version}.txt"
    if not path.is_file():
        raise FileNotFoundError(f"Unknown prompt version {prompt_version!r}: {path} not found")
    return path.read_text(encoding="utf-8")


def build_system_prompt(prompt_version: str, documents: list[Document]) -> str:
    kb = "\n\n".join(
        f'<document path="{d.path}">\n{d.text.strip()}\n</document>' for d in documents
    )
    prompt = load_prompt(prompt_version).strip()
    return f"{prompt}\n\n<store_information>\n{kb}\n</store_information>"


def answer(
    question: str,
    prompt_version: str = "v1",
    load_outdated: bool = False,
    client: anthropic.Anthropic | None = None,
) -> BotAnswer:
    """Ask the bot one question with the given prompt version and knowledge base."""
    documents = load_documents(load_outdated)
    system = build_system_prompt(prompt_version, documents)
    client = client or anthropic.Anthropic()  # ANTHROPIC_API_KEY or an `ant auth login` profile
    model = bot_model()
    response = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=system,
        # No temperature: the model rejects non-default sampling parameters. Thinking off
        # and low effort keep answers short, cheap and as repeatable as the model allows.
        thinking={"type": "disabled"},
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": question}],
    )
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    return BotAnswer(
        text=text,
        model=model,
        prompt_version=prompt_version,
        prompt_sha256=sha256(load_prompt(prompt_version)),
        documents=[{"path": d.path, "sha256": d.sha256} for d in documents],
        stop_reason=response.stop_reason,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )
