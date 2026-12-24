"""Data models for linkguard."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class LinkStatus(StrEnum):
    """Outcome status for a checked link."""

    OK = "ok"
    REDIRECT = "redirect"
    BROKEN = "broken"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class LinkRef:
    """A link reference discovered in a Markdown file."""

    source_file: Path
    line_number: int
    target: str
    is_external: bool
    raw_target: str | None = None


@dataclass(frozen=True)
class CheckResult:
    """Result of checking a single LinkRef."""

    link: LinkRef
    status: LinkStatus
    status_code: int | None = None
    final_url: str | None = None
    message: str = ""
