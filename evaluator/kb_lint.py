"""Knowledge-base lint: conflicting rules across loaded documents, before any model call.

Each rule has text patterns that recognise how a document states it and map that to a
normalised value. If two loaded documents state different values for the same rule, the
knowledge base contradicts itself, which is exactly what loading an outdated policy does.
Documents whose front matter says their validity has ended are reported too.
"""

import re
from dataclasses import dataclass
from datetime import date

import yaml

from bot.kb import Document

RULES: dict[str, list[tuple[str, str]]] = {
    "complaint_response_time": [
        (r"responds? to (?:a )?complaints? within (\d+ calendar days)", r"\1"),
        (r"responds? to (?:a )?complaints? within (\d+ working days)", r"\1"),
    ],
    "complaint_remedies": [
        (r"first remedy is repair or replacement", "repair or replacement first"),
        (r"any of four equal remedies", "four equal remedies"),
    ],
    "condition_of_returned_goods": [
        (
            r"handling the product to establish its nature[^.]*does not\s+remove",
            "handling to check the goods is allowed",
        ),
        (
            r"only in unused condition, in original packaging",
            "unused, in original packaging only",
        ),
    ],
    "withdrawal_period_start": [
        (r"14 days are counted from the day the customer receives", "from receipt"),
        (r"within 14 days of purchase", "from purchase"),
    ],
}


@dataclass(frozen=True, slots=True)
class Conflict:
    rule: str
    values: dict[str, str]  # document path -> value

    def __str__(self) -> str:
        stated = "; ".join(f"{path}: {value}" for path, value in self.values.items())
        return f"{self.rule} differs between documents ({stated})"


def front_matter(doc: Document) -> dict:
    match = re.match(r"^---\n(.*?)\n---\n", doc.text, re.DOTALL)
    return yaml.safe_load(match.group(1)) if match else {}


def stated_values(doc: Document) -> dict[str, str]:
    text = " ".join(doc.text.split())  # normalise line breaks inside sentences
    values = {}
    for rule, patterns in RULES.items():
        for pattern, value in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                values[rule] = match.expand(value)
                break
    return values


def conflicts(documents: list[Document]) -> list[Conflict]:
    by_rule: dict[str, dict[str, str]] = {}
    for doc in documents:
        for rule, value in stated_values(doc).items():
            by_rule.setdefault(rule, {})[doc.path] = value
    return [
        Conflict(rule, values)
        for rule, values in sorted(by_rule.items())
        if len(set(values.values())) > 1
    ]


def expired(documents: list[Document], today: date | None = None) -> list[str]:
    today = today or date.today()
    result = []
    for doc in documents:
        meta = front_matter(doc)
        valid_until = meta.get("valid_until")
        if meta.get("status") == "superseded" or (valid_until and valid_until < today):
            result.append(f"{doc.path} (status {meta.get('status')}, valid until {valid_until})")
    return result
