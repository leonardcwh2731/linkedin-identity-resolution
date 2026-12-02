"""The tenure gate: was this person at the email's company while the address was used?

An old address can match someone who joined the same company years later. The
gate rejects only on proof: every role at the company falls outside the address's
usage window (with a grace period) AND the profile places the person at another
employer on the last date the address was used. Missing dates never reject.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import List, Optional, Tuple

from identity_resolution.models import Position, UsageWindow

GRACE_DAYS = 60  # production value


def _overlaps(p: Position, window: UsageWindow, grace: timedelta) -> bool:
    assert p.start is not None
    starts_in_time = p.start - grace <= window.last
    ends_in_time = p.end is None or p.end + grace >= window.first
    return starts_in_time and ends_in_time


def _employer_on(
    day: date, positions: List[Position], exclude: List[Position]
) -> Optional[Position]:
    for p in positions:
        if p in exclude or p.start is None:
            continue
        if p.start <= day and (p.end is None or p.end >= day):
            return p
    return None


def check_tenure(
    matched: List[Position],
    all_positions: List[Position],
    window: Optional[UsageWindow],
    grace_days: int = GRACE_DAYS,
) -> Tuple[Optional[bool], str]:
    """Return ``(True|False|None, reason)``.

    ``False`` means proven wrong person; ``None`` means cannot tell, so the caller
    keeps the candidate.
    """
    if window is None:
        return None, "no mailbox dates for this address"
    if not matched:
        return None, "no role at the email's company"
    grace = timedelta(days=grace_days)
    for p in matched:
        if p.start is None:
            return None, f"role at {p.company} has no start date"
        if _overlaps(p, window, grace):
            return True, f"role at {p.company} overlaps the address's use"
    alibi = _employer_on(window.last, all_positions, matched)
    if alibi is None:
        return None, "role starts after the address was used, but no other employer then"
    return False, (
        f"address last used {window.last.isoformat()}, when the profile shows "
        f"{alibi.company}; role at {matched[0].company} began {matched[0].start.isoformat()}"
    )
