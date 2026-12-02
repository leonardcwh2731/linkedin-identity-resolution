"""Company check: does the email's company appear anywhere on the profile?

Any position counts, current or past: an old address legitimately points at a
past employer. Three passes, stopping at the first match:

1. resolve the domain to a company name and match it against every position;
2. resolve the parent/acquirer domain and match that instead;
3. match the raw domain root (for dead domains that no longer resolve).
"""

from __future__ import annotations

from typing import Iterable, Optional, Tuple

from identity_resolution.models import Position
from identity_resolution.normalize import company_core, company_key, domain_root

MIN_KEY = 3  # production value: shorter keys match too much


def names_overlap(a: str, b: str) -> bool:
    """Normalised exact-or-containment match, with a generic-word-stripped fallback."""
    ka, kb = company_key(a), company_key(b)
    if len(ka) >= MIN_KEY and len(kb) >= MIN_KEY and (ka in kb or kb in ka):
        return True
    ca, cb = company_core(a), company_core(b)
    return len(ca) >= 4 and len(cb) >= 4 and (ca in cb or cb in ca)  # production value: 4


def find_position(company: str, positions: Iterable[Position]) -> Optional[Position]:
    """First position whose company name overlaps ``company``."""
    for p in positions:
        if names_overlap(company, p.company):
            return p
    return None


def match_company(domain: str, positions: list, resolver) -> Tuple[Optional[Position], str]:
    """Return ``(matched_position, method)``; method is ``""`` when nothing matched."""
    company = resolver.company_for_domain(domain)
    if company:
        hit = find_position(company, positions)
        if hit:
            return hit, "domain_company"

    parent = resolver.parent_domain(domain)
    if parent:
        parent_company = resolver.company_for_domain(parent)
        if parent_company:
            hit = find_position(parent_company, positions)
            if hit:
                return hit, "parent_company"

    root = domain_root(domain)
    if len(root) >= MIN_KEY:
        for p in positions:
            if root in company_key(p.company):
                return p, "domain_root"
    return None, ""


def positions_at_email_company(domain: str, positions: list, resolver) -> list:
    """Every position that matches the email's company by any of the three passes."""
    names = [n for n in (resolver.company_for_domain(domain),) if n]
    parent = resolver.parent_domain(domain)
    if parent:
        pc = resolver.company_for_domain(parent)
        if pc:
            names.append(pc)
    root = domain_root(domain)
    out = []
    for p in positions:
        if any(names_overlap(n, p.company) for n in names) or (
            len(root) >= MIN_KEY and root in company_key(p.company)
        ):
            out.append(p)
    return out
