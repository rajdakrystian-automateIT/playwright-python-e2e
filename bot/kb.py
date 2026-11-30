"""Knowledge base: the documents the bot is given, with content hashes for cassettes."""

import hashlib
from dataclasses import dataclass

from bot.config import KB_DIR, ROOT

CURRENT_DOCUMENTS = ("store_policy_2026.md", "catalog.json")
OUTDATED_DOCUMENTS = ("store_policy_2021.md",)


@dataclass(frozen=True, slots=True)
class Document:
    path: str  # relative to the repository root, for readable cassettes
    text: str

    @property
    def sha256(self) -> str:
        return sha256(self.text)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read(name: str) -> Document:
    path = KB_DIR / name
    return Document(str(path.relative_to(ROOT)), path.read_text(encoding="utf-8"))


def load_documents(load_outdated: bool) -> list[Document]:
    """The current policy and catalog, plus the superseded 2021 policy when requested."""
    names = CURRENT_DOCUMENTS + (OUTDATED_DOCUMENTS if load_outdated else ())
    return [_read(name) for name in names]


def current_policy_text() -> str:
    return (KB_DIR / CURRENT_DOCUMENTS[0]).read_text(encoding="utf-8")
