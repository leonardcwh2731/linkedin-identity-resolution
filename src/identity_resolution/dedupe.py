"""Collapse rows that point at the same profile.

Rows are grouped by canonical slug (so ``www.``, trailing slashes and locale
suffixes do not split a group). The richest row survives; every email address the
losers carried is merged into it, so no address is lost.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from identity_resolution.normalize import canonical_slug

EMAIL_FIELDS = ("work_email", "previous_work_email", "alternate_email")


def richness(row: dict) -> int:
    """Count of non-empty fields: a crude but predictable measure of how much we know."""
    return sum(1 for v in row.values() if v not in (None, "", [], {}))


def _emails(row: dict) -> List[str]:
    out: List[str] = []
    for f in EMAIL_FIELDS:
        for part in str(row.get(f) or "").split(","):
            part = part.strip().lower()
            if part and part not in out:
                out.append(part)
    return out


def dedupe_rows(rows: List[dict]) -> Tuple[List[dict], List[dict]]:
    """Return ``(kept_rows, removed_rows)``.

    Ties on richness keep the earlier row, so the result is deterministic.
    """
    groups: Dict[str, List[dict]] = {}
    order: List[str] = []
    for row in rows:
        key = canonical_slug(row.get("linkedin_url")) or f"__no_slug_{id(row)}"
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(row)

    kept, removed = [], []
    for key in order:
        group = groups[key]
        winner = max(group, key=richness)  # max() keeps the first on ties
        losers = [r for r in group if r is not winner]
        if losers:
            merged = dict(winner)
            taken = {str(merged.get(f) or "").lower() for f in ("work_email", "previous_work_email")}
            pool = [e for r in [winner, *losers] for e in _emails(r)]
            extra = [e for e in dict.fromkeys(pool) if e not in taken]
            merged["alternate_email"] = ", ".join(extra) or None
            kept.append(merged)
            removed.extend(losers)
        else:
            kept.append(winner)
    return kept, removed
