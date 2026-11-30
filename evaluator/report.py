"""Severity report: Markdown (job summary) and CSV, per question and configuration."""

import csv
from collections import Counter
from pathlib import Path

from evaluator.cassettes import Recording
from evaluator.findings import Finding

SEVERITIES = ("critical", "high", "medium", "low")
_MAX_REASON = 180


def _one_line(text: str) -> str:
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= _MAX_REASON else text[: _MAX_REASON - 1] + "…"


def render_markdown(
    title: str,
    results: dict[str, list[Finding]],
    recordings: dict[str, dict[str, Recording]],
    prompts_per_configuration: int,
) -> str:
    lines = [f"### {title}", ""]
    any_recs = [r for recs in recordings.values() for r in recs.values()]
    if any_recs:
        models = sorted({r.model for r in any_recs})
        judges = sorted({r.judge_model for r in any_recs if r.judge_model})
        dates = sorted(r.recorded_at[:10] for r in any_recs)
        questions = {r.variant_id.split("_")[0] for r in any_recs}
        counts = ", ".join(
            f"`{name}` {len(recs)}/{prompts_per_configuration}" for name, recs in recordings.items()
        )
        lines += [
            f"Bot model `{', '.join(models)}`, judge `{', '.join(judges) or 'none'}`, "
            f"{len(questions)} questions; prompts answered: {counts}; recorded {dates[0]}"
            + (f" to {dates[-1]}" if dates[-1] != dates[0] else "")
            + ".",
            "",
        ]
    lines += [
        "| Configuration | Critical | High | Medium | Low | Deterministic | Judge |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for config, findings in results.items():
        sev = Counter(f.severity for f in findings)
        layer = Counter(f.layer for f in findings)
        lines.append(
            f"| `{config}` | "
            + " | ".join(str(sev[s]) for s in SEVERITIES)
            + f" | {layer['deterministic']} | {layer['judge']} |"
        )
    lines.append("")
    for config, findings in results.items():
        lines += [f"**`{config}`**", ""]
        if not findings:
            lines += ["No findings.", ""]
            continue
        lines += [
            "| Severity | Question | Failure type | Layer | Reason |",
            "| --- | --- | --- | --- | --- |",
        ]
        lines += [
            f"| {f.severity} | {f.variant_id} | `{f.failure_type}` | {f.layer} | "
            f"{_one_line(f.reason)} |"
            for f in findings
        ]
        lines.append("")
    return "\n".join(lines) + "\n"


def write_csv(path: Path, results: dict[str, list[Finding]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["configuration", "question", "failure_type", "severity", "layer", "reason"]
        )
        for findings in results.values():
            for f in findings:
                writer.writerow(
                    [f.configuration, f.variant_id, f.failure_type, f.severity, f.layer, f.reason]
                )
