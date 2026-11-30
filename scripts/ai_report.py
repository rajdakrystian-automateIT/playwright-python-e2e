"""Evaluate recorded chatbot answers and write the severity report (Markdown + CSV).

Usage:
    python scripts/ai_report.py                                   # all committed cassettes
    python scripts/ai_report.py --cassettes reports/ai-live --title "Live run"
    python scripts/ai_report.py --md reports/ai/report.md --csv reports/ai/findings.csv

Replays only: no API calls. Prints the Markdown, so it can be appended to
$GITHUB_STEP_SUMMARY.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.config import CONFIGURATIONS, Configuration, configuration_for
from evaluator.cassettes import CASSETTES_DIR, CassetteError, Recording, load
from evaluator.evaluate import evaluate_configuration
from evaluator.findings import Finding
from evaluator.questions import variants
from evaluator.report import render_markdown, write_csv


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
    parser.add_argument("--md", type=Path, default=Path("reports/ai/report.md"))
    parser.add_argument("--csv", type=Path, default=Path("reports/ai/findings.csv"))
    args = parser.parse_args()

    all_variants = variants()
    results: dict[str, list[Finding]] = {}
    recordings: dict[str, dict[str, Recording]] = {}
    root = args.cassettes
    names = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    for name in names:
        config = _config_by_name(name)
        recs = {}
        for v in all_variants:
            try:
                recs[v.id] = load(config, v, args.cassettes)
            except CassetteError as error:  # a live run may stop early; report what exists
                print(f"skipped: {error}", file=sys.stderr)
        recordings[name] = recs
        results[name] = evaluate_configuration(config, recs, all_variants)

    if names:
        markdown = render_markdown(args.title, results, recordings, len(all_variants))
    else:
        markdown = f"### {args.title}\n\nNo recordings found in `{root}`.\n"
    args.md.parent.mkdir(parents=True, exist_ok=True)
    args.md.write_text(markdown, encoding="utf-8")
    write_csv(args.csv, results)
    print(markdown)


if __name__ == "__main__":
    main()
