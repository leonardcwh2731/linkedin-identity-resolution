"""Verify one candidate profile against one email address."""

from __future__ import annotations

from typing import Optional

from identity_resolution.company_match import match_company, positions_at_email_company
from identity_resolution.models import Profile, UsageWindow, Verdict
from identity_resolution.name_gate import check_name
from identity_resolution.normalize import email_domain
from identity_resolution.tenure_gate import check_tenure


def verify_candidate(
    profile: Profile,
    email: str,
    resolver,
    *,
    display_name: Optional[str] = None,
    window: Optional[UsageWindow] = None,
) -> Verdict:
    """Run the gates in order: name, company, tenure.

    The name gate runs first because it is free and it catches the namesake who
    would otherwise pass the company check.
    """
    status, why = check_name(email, profile.full_name, display_name)
    if status == "review":
        return Verdict("needs_review", why)
    if status == "fail":
        return Verdict("rejected", f"name gate: {why}")

    domain = email_domain(email)
    hit, method = match_company(domain, profile.positions, resolver)
    if hit is None:
        return Verdict("rejected", f"company gate: {domain} not on any position")

    matched = positions_at_email_company(domain, profile.positions, resolver) or [hit]
    ok, tenure_why = check_tenure(matched, profile.positions, window)
    if ok is False:
        return Verdict("rejected", f"tenure gate: {tenure_why}")

    note = f"{why}; {hit.company} via {method}"
    if ok is None and window is not None:
        note += f"; tenure unknown, kept ({tenure_why})"
    return Verdict("verified", note, method=method)
