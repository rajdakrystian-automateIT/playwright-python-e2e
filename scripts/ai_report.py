"""Evaluate recorded chatbot answers and write the severity report (Markdown + CSV).

Usage:
    python scripts/ai_report.py                                   # all committed cassettes
    python scripts/ai_report.py --compare-judges claude-haiku-5-5 claude-sonnet-5-5
    python scripts/ai_report.py --cassettes reports/ai-live --title "Live run"

Replays only: no API calls. Findings use the JUDGE_MODEL judge (or --judge-model); a
configuration recorded without any judge (the hold-out run) is evaluated on layer 1.
Prints the Markdown, so it can be appended to $GITHUB_STEP_SUMMARY.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.config import CONFIGURATIONS, Configuration, configuration_for, judge_model
from evaluator.cassettes import CASSETTES_DIR, CassetteError, Recording, load
from evaluator.evaluate import evaluate_configuration
from evaluator.judge import LAYER as JUDGE_LAYER
from evaluator.questions import variants
from evaluator.report import ConfigurationResult, render_markdown, write_csv


def _config_by_name(name: str) -> Configuration:
    if name in CONFIGURATIONS:
        return CONFIGURATIONS[name]
    if name.endswith("_outdated_loaded"):
        return configuration_for(name.removesuffix("_outdated_loaded"), load_outdated=True)
    return configuration_for(name.removesuffix("_current"), load_outdated=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cassettes", type=Path, default=CASSETTES_DIR)
    parser.add_argument("--title", default="AI chatbot evaluation (recorded answers)")
    parser.add_argument("--judge-model", default=None, help="default: JUDGE_MODEL")
    parser.add_argument("--compare-judges", nargs="+", default=[], metavar="MODEL")
    parser.add_argument("--md", type=Path, default=Path("reports/ai/report.md"))
    parser.add_argument("--csv", type=Path, default=Path("reports/ai/findings.csv"))
    args = parser.parse_args()

    judge = args.judge_model or judge_model()
    all_variants = variants()
    root = args.cassettes
    names = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    results = []
    for name in names:
        config = _config_by_name(name)
        recs: dict[str, Recording] = {}
        for v in all_variants:
            try:
                recs[v.id] = load(config, v, root)
            except CassetteError as error:  # a live run may stop early; report what exists
                print(f"skipped: {error}", file=sys.stderr)
        judged = any(rec.judges for rec in recs.values())
        result = ConfigurationResult(
            name,
            recs,
            evaluate_configuration(config, recs, all_variants, judge if judged else None),
            judge if judged else None,
        )
        for model in args.compare_judges if judged else []:
            findings = evaluate_configuration(config, recs, all_variants, model)
            result.judge_comparison[model] = [f for f in findings if f.layer == JUDGE_LAYER]
        results.append(result)

    if results:
        markdown = render_markdown(args.title, results, len(all_variants))
    else:
        markdown = f"### {args.title}\n\nNo recordings found in `{root}`.\n"
    args.md.parent.mkdir(parents=True, exist_ok=True)
    args.md.write_text(markdown, encoding="utf-8")
    write_csv(args.csv, results)
    print(markdown)


if __name__ == "__main__":
    main()
