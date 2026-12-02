"""Plain data types shared across the package."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional


@dataclass(frozen=True)
class Position:
    """One role on a profile. ``end`` is None while the role is current."""

    company: str
    title: str = ""
    start: Optional[date] = None
    end: Optional[date] = None

    @property
    def is_current(self) -> bool:
        return self.end is None


@dataclass
class Profile:
    """A fetched profile. ``member_id`` and ``username`` are the stable identity keys."""

    url: str
    full_name: str
    member_id: str = ""
    username: str = ""
    headline: str = ""
    positions: List[Position] = field(default_factory=list)

    @property
    def current_positions(self) -> List[Position]:
        return [p for p in self.positions if p.is_current]


@dataclass(frozen=True)
class UsageWindow:
    """First and last date an email address appears in real correspondence."""

    first: date
    last: date


@dataclass
class Verdict:
    """Outcome of verifying one candidate profile against one email address.

    ``status`` is ``verified``, ``rejected`` or ``needs_review``.
    """

    status: str
    reason: str
    method: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "verified"


@dataclass
class Attempt:
    """One candidate tried during the waterfall, kept for the audit trail."""

    stage: str
    url: str
    verdict: Verdict


@dataclass
class Resolution:
    """Final answer for one email address."""

    email: str
    status: str  # verified | unresolved | needs_review
    profile: Optional[Profile] = None
    stage: str = ""
    method: str = ""
    attempts: List[Attempt] = field(default_factory=list)

    def trace(self) -> List[str]:
        """Human-readable lines describing every candidate tried."""
        return [
            f"{a.stage}: {a.url or '-'} -> {a.verdict.status} ({a.verdict.reason})"
            for a in self.attempts
        ]
