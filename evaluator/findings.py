"""A detected problem in a bot answer, reported per question and configuration."""

from dataclasses import asdict, dataclass

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@dataclass(frozen=True, slots=True, order=True)
class Finding:
    configuration: str
    variant_id: str  # Q02, Q02_p1 ... or a consistency set such as "Q07 (set)"
    failure_type: str
    severity: str
    layer: str  # "deterministic" or "judge"
    reason: str

    @property
    def key(self) -> tuple[str, str, str]:
        """Identity used for frozen expectations: what was detected, where, by which layer."""
        return (self.variant_id, self.failure_type, self.layer)

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


def sort_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(
        findings,
        key=lambda f: (f.configuration, SEVERITY_ORDER[f.severity], f.variant_id, f.layer),
    )
