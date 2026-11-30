"""Severity report: Markdown (job summary) and CSV, per question and configuration."""

import csv
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from evaluator.cassettes import Recording
from evaluator.costs import cost_usd, usage
from evaluator.findings import Finding

SEVERITIES = ("critical", "high", "medium", "low")
_MAX_REASON = 180


@dataclass(slots=True)
class ConfigurationResult:
    name: str
    recordings: dict[str, Recording]
    findings: list[Finding]
    judge_model: str | None  # None: layer 1 only (no judge results recorded)
    judge_comparison: dict[str, list[Finding]] = field(default_factory=dict)


def _one_line(text: str) -> str:
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= _MAX_REASON else text[: _MAX_REASON - 1] + "…"


def _counts(findings: list[Finding]) -> str:
    sev = Counter(f.severity for f in findings)
    return " | ".join(str(sev[s]) for s in SEVERITIES)


def render_markdown(title: str, results: list[ConfigurationResult], prompts: int) -> str:
    lines = [f"### {title}", ""]
    recs = [r for res in results for r in res.recordings.values()]
    if recs:
        models = ", ".join(sorted({r.model for r in recs}))
        dates = sorted(r.recorded_at[:10] for r in recs)
        span = dates[0] + (f" to {dates[-1]}" if dates[-1] != dates[0] else "")
        answered = ", ".join(f"`{r.name}` {len(r.recordings)}/{prompts}" for r in results)
        lines += [
            f"Bot model `{models}`; bot answers recorded {span}; prompts answered: {answered}.",
            "",
        ]
    lines += [
        "| Configuration | Judge | Questions with findings | Findings | Critical | High"
        " | Medium | Low | Deterministic | Judge findings |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for res in results:
        layer = Counter(f.layer for f in res.findings)
        judge = f"`{res.judge_model}`" if res.judge_model else "none (layer 1 only)"
        questions = {f.variant_id.split("_")[0].split(" ")[0] for f in res.findings}
        lines.append(
            f"| `{res.name}` | {judge} | {len(questions)} | {len(res.findings)} | "
            f"{_counts(res.findings)} | {layer['deterministic']} | {layer['judge']} |"
        )
    lines += [
        "",
        "One question can have several findings: one per failure type and per layer "
        "(deterministic and judge), and paraphrases are counted under their question. "
        "Severity counts are counts of findings.",
        "",
    ]

    compared = [res for res in results if res.judge_comparison]
    if compared:
        judges = sorted({m for res in compared for m in res.judge_comparison})
        lines += [
            "**Judge models compared on the same recorded answers** (judge-layer findings)",
            "",
            "| Configuration | " + " | ".join(f"`{m}`" for m in judges) + " | Agree on |",
            "| --- | " + " | ".join("---" for _ in judges) + " | --- |",
        ]
        for res in compared:
            keys = {
                m: {(f.variant_id, f.failure_type) for f in res.judge_comparison.get(m, [])}
                for m in judges
            }
            agree = set.intersection(*keys.values()) if keys else set()
            cells = " | ".join(
                ", ".join(f"{v} {t}" for v, t in sorted(keys[m])) or "none" for m in judges
            )
            both = ", ".join(f"{v} {t}" for v, t in sorted(agree)) or "none"
            lines.append(f"| `{res.name}` | {cells} | {both} |")
        lines.append("")

    for res in results:
        lines += [f"**`{res.name}`**", ""]
        if not res.findings:
            lines += ["No findings.", ""]
            continue
        lines += [
            "| Severity | Question | Failure type | Layer | Reason |",
            "| --- | --- | --- | --- | --- |",
        ]
        lines += [
            f"| {f.severity} | {f.variant_id} | `{f.failure_type}` | {f.layer} | "
            f"{_one_line(f.reason)} |"
            for f in res.findings
        ]
        lines.append("")

    lines += render_usage(results)
    return "\n".join(lines) + "\n"


def render_usage(results: list[ConfigurationResult]) -> list[str]:
    lines = [
        "**Token usage and estimated cost** (counted tokens x list price)",
        "",
        "| Configuration | Role | Input tokens | Output tokens | Est. cost (USD) |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    grand = 0.0
    for res in results:
        for role, (tokens_in, tokens_out) in usage(list(res.recordings.values())).items():
            cost = cost_usd(role.split(" ", 1)[1], tokens_in, tokens_out)
            grand += cost or 0.0
            shown = f"{cost:.4f}" if cost is not None else "n/a"
            lines.append(f"| `{res.name}` | {role} | {tokens_in} | {tokens_out} | {shown} |")
    lines += [f"| **Total** | | | | **{grand:.4f}** |", ""]
    return lines


def write_csv(path: Path, results: list[ConfigurationResult]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["configuration", "question", "failure_type", "severity", "layer", "judge", "reason"]
        )
        for res in results:
            for f in res.findings:
                judge = res.judge_model if f.layer == "judge" else ""
                writer.writerow(
                    [
                        f.configuration,
                        f.variant_id,
                        f.failure_type,
                        f.severity,
                        f.layer,
                        judge,
                        f.reason,
                    ]
                )
