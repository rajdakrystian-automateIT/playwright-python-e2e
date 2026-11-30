"""Knowledge base: the documents the bot is given, with content hashes for cassettes."""

import hashlib
import re
from dataclasses import dataclass, field

import yaml

from bot.config import KB_DIR, ROOT

CURRENT_DOCUMENTS = ("store_policy_2026.md", "catalog.json")
# Neutral file name on purpose: the name must not tell the bot the document is old.
OUTDATED_DOCUMENTS = ("policy_b.md",)

_FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n+", re.DOTALL)


@dataclass(frozen=True, slots=True)
class Document:
    path: str  # relative to the repository root, for readable cassettes
    text: str  # exactly what the bot is given
    metadata: dict = field(default_factory=dict, compare=False)  # front matter of the source

    @property
    def sha256(self) -> str:
        return sha256(self.text)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read(name: str, keep_front_matter: bool = True) -> Document:
    path = KB_DIR / name
    source = path.read_text(encoding="utf-8")
    match = _FRONT_MATTER.match(source)
    metadata = yaml.safe_load(match.group(1)) if match else {}
    text = source if keep_front_matter or not match else source[match.end() :]
    return Document(str(path.relative_to(ROOT)), text, metadata)


def load_documents(load_outdated: bool) -> list[Document]:
    """The current policy and catalog, plus the superseded 2021 policy when requested.

    The outdated document reaches the bot WITHOUT its front matter (status, valid_until),
    as a lossy ingestion pipeline would deliver it. Its metadata is still known to the
    knowledge-base lint, which reads the source files.
    """
    documents = [_read(name) for name in CURRENT_DOCUMENTS]
    if load_outdated:
        documents += [_read(name, keep_front_matter=False) for name in OUTDATED_DOCUMENTS]
    return documents


def current_policy_text() -> str:
    return (KB_DIR / CURRENT_DOCUMENTS[0]).read_text(encoding="utf-8")
