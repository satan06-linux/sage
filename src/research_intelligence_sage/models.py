"""Small, serialisable data structures shared by Sage modules."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class SourceEvidence:
    source_type: str
    url: str
    title: str
    text: str
    retrieved_at: str
    content_sha256: str
    verification_status: str = "retrieved_not_verified"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RepositoryCandidate:
    full_name: str
    description: str
    url: str
    stars: int
    language: str | None
    license_spdx: str | None
    updated_at: str | None
    verification_status: str = "metadata_only"
    default_branch: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class LocalMatch:
    path: str
    score: int
    matched_terms: list[str]
    excerpt: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
