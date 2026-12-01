"""Record cassettes for the chatbot tests: LIVE API calls, run only on purpose.

Usage:
    python scripts/ai_record.py --config v1_current             # bot + judge (JUDGE_MODEL)
    python scripts/ai_record.py --config v1_current --config v2_regressed_current \
        --config v1_outdated_loaded
    python scripts/ai_record.py --config v1_current --only Q07 Q07_p2
    python scripts/ai_record.py --config v1_current --judge-only --judge-model claude-haiku-5-5
    python scripts/ai_record.py --config v1_current --judge-only --stale-only
    python scripts/ai_record.py --config v1_current_holdout --no-judge

--judge-only re-judges the answers already in the cassettes (the bot is not called) and
adds that judge's results next to any others. With --stale-only it skips answers whose
results for that judge are already current (criteria per question unchanged). Existing
cassettes for the selected prompts are overwritten otherwise; review the diff before
committing. Tests never record: in replay mode a missing cassette is an error.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.config import CONFIGURATIONS, bot_model, judge_model
from evaluator.cassettes import (
    ROOT,
    CassetteError,
    add_judge,
    judge_results,
    load,
    record_bot,
    save,
)
from evaluator.costs import cost_usd
from evaluator.questions import variants


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", action="append", required=True, choices=list(CONFIGURATIONS))
    parser.add_argument("--only", nargs="+", help="variant ids, e.g. Q02 Q02_p1")
    parser.add_argument("--judge-model", default=None, help="default: JUDGE_MODEL")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--no-judge", action="store_true", help="bot answers only")
    mode.add_argument("--judge-only", action="store_true", help="re-judge recorded answers")
    parser.add_argument(
        "--stale-only", action="store_true", help="with --judge-only: skip current results"
    )
    args = parser.parse_args()
    if args.stale_only and not args.judge_only:
        parser.error("--stale-only requires --judge-only")

    judge = args.judge_model or judge_model()
    selected = [v for v in variants() if not args.only or v.id in args.only]
    bot_calls = 0 if args.judge_only else len(selected)
    judge_calls = 0 if args.no_judge else sum(len(v.question.failure_types) for v in selected)
    print(
        f"Bot {'(not called)' if args.judge_only else bot_model()}, "
        f"judge {'off' if args.no_judge else judge}. {len(args.config)} configuration(s) x "
        f"{len(selected)} prompts: up to "
        f"{len(args.config) * (bot_calls + judge_calls)} bot answers and judge metrics."
    )
    usage: dict[str, list[int]] = {}
    judge_api_calls = 0
    for name in args.config:
        config = CONFIGURATIONS[name]
        for variant in selected:
            started = time.perf_counter()
            rec = load(config, variant) if args.judge_only else record_bot(config, variant)
            if args.stale_only and _judged(rec, variant, judge):
                continue
            if not args.judge_only:
                u = usage.setdefault(rec.model, [0, 0])
                u[0] += rec.input_tokens
                u[1] += rec.output_tokens
            if not args.no_judge:
                rec, calls = add_judge(rec, variant, judge)
                judge_api_calls += calls
                u = usage.setdefault(judge, [0, 0])
                u[0] += rec.judges[judge]["input_tokens"]
                u[1] += rec.judges[judge]["output_tokens"]
            path = save(rec)
            scores = ", ".join(
                f"{r['failure_type']}={r['score']:.2f}"
                for r in rec.judges.get(judge, {}).get("results", [])
            )
            print(
                f"{name} {variant.id}: {time.perf_counter() - started:.1f}s "
                f"stop={rec.stop_reason} {scores} -> {path.relative_to(ROOT)}"
            )
    total = 0.0
    for model, (tokens_in, tokens_out) in usage.items():
        cost = cost_usd(model, tokens_in, tokens_out)
        total += cost or 0.0
        shown = f"${cost:.4f}" if cost is not None else "price unknown"
        print(f"Tokens {model}: {tokens_in} in, {tokens_out} out, est. {shown}")
    print(f"Judge API calls: {judge_api_calls}")
    print(f"Estimated cost of this run: ${total:.4f}")


def _judged(rec, variant, judge: str) -> bool:  # noqa: ANN001
    try:
        judge_results(rec, variant, judge)
    except CassetteError:
        return False
    return True


if __name__ == "__main__":
    main()
