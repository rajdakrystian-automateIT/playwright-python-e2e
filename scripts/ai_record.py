"""Record cassettes for the chatbot tests: LIVE API calls, run only on purpose.

Usage:
    python scripts/ai_record.py --config v1_current
    python scripts/ai_record.py --config v1_current --config v2_regressed_current \
        --config v1_outdated_loaded
    python scripts/ai_record.py --config v1_current --only Q07 Q07_p2

Every prompt costs one bot call plus one judge call per failure type the question checks.
Existing cassettes for the selected prompts are overwritten; review the diff before
committing. Tests never record: in replay mode a missing cassette is an error.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.config import CONFIGURATIONS, bot_model, judge_model
from evaluator.cassettes import ROOT, record, save
from evaluator.questions import variants


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", action="append", required=True, choices=list(CONFIGURATIONS))
    parser.add_argument("--only", nargs="+", help="variant ids, e.g. Q02 Q02_p1")
    parser.add_argument("--no-judge", action="store_true", help="skip the LLM judge")
    args = parser.parse_args()

    selected = [v for v in variants() if not args.only or v.id in args.only]
    judge_calls = 0 if args.no_judge else sum(len(v.question.failure_types) for v in selected)
    print(
        f"Bot model {bot_model()}, judge {'off' if args.no_judge else judge_model()}. "
        f"{len(args.config)} configuration(s) x {len(selected)} prompts: "
        f"{len(args.config) * (len(selected) + judge_calls)} API calls."
    )
    tokens_in = tokens_out = 0
    for name in args.config:
        config = CONFIGURATIONS[name]
        for variant in selected:
            started = time.perf_counter()
            rec = record(config, variant, with_judge=not args.no_judge)
            path = save(rec)
            tokens_in += rec.input_tokens
            tokens_out += rec.output_tokens
            judged = ", ".join(f"{j['failure_type']}={j['score']:.2f}" for j in rec.judge)
            print(
                f"{name} {variant.id}: {time.perf_counter() - started:.1f}s "
                f"stop={rec.stop_reason} {judged} -> {path.relative_to(ROOT)}"
            )
    print(f"Bot tokens: {tokens_in} in, {tokens_out} out (judge tokens not counted).")


if __name__ == "__main__":
    main()
