"""Comparing evaluated findings with the frozen expectations."""


def as_keys(findings: list) -> set[tuple[str, str, str, str]]:
    return {(f.variant_id, f.failure_type, f.severity, f.layer) for f in findings}


def frozen_keys(frozen: dict, name: str) -> set[tuple[str, str, str, str]]:
    return {
        (e["question"], e["failure_type"], e["severity"], e["layer"])
        for e in frozen["findings"][name]
    }
