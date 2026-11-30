"""Token usage and estimated cost of recordings, from list prices (USD per million tokens).

Prices: Anthropic list prices as of 2026-11 for the models this project uses. Haiku 5.5
is $0.10/$0.50 for prompts up to 100K tokens (all prompts here are far below that). The
figures are estimates from counted tokens, not an invoice.
"""

from evaluator.cassettes import Recording

PRICES_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float | None:
    if model not in PRICES_PER_MTOK:
        return None
    price_in, price_out = PRICES_PER_MTOK[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def usage(recordings: list[Recording]) -> dict[str, tuple[int, int]]:
    """Role -> (input tokens, output tokens): 'bot <model>' and 'judge <model>'."""
    totals: dict[str, list[int]] = {}
    for rec in recordings:
        bot = totals.setdefault(f"bot {rec.model}", [0, 0])
        bot[0] += rec.input_tokens
        bot[1] += rec.output_tokens
        for model, judged in rec.judges.items():
            judge = totals.setdefault(f"judge {model}", [0, 0])
            judge[0] += judged["input_tokens"]
            judge[1] += judged["output_tokens"]
    return {role: (t[0], t[1]) for role, t in totals.items()}
