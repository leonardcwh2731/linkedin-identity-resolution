"""The discovery waterfall: try sources in order, keep the first candidate that VERIFIES.

A stage that returns an unverified candidate does not end the search; the next
stage still runs. This is the whole difference from "first hit wins".
"""

from __future__ import annotations

from typing import Callable, List, Optional, Tuple

from identity_resolution.models import Attempt, Resolution, Verdict
from identity_resolution.name_gate import is_role_mailbox
from identity_resolution.normalize import (
    author_slug_from_post,
    canonical_slug,
    canonical_url,
    email_domain,
    name_tokens,
)
from identity_resolution.verify import verify_candidate

Stage = Tuple[str, Callable[[str, Optional[str]], List[str]]]


def _name_for(email: str, display_name: Optional[str]) -> str:
    return " ".join(name_tokens(display_name)).title() or " ".join(
        name_tokens(email.split("@")[0])).title()


def search_query(email: str, display_name: Optional[str] = None) -> str:
    """Serper query for the email search stage: ``"<name>" <email> LinkedIn``."""
    name = " ".join(name_tokens(display_name)).title()
    return f'"{name}" {email} LinkedIn' if name else f"{email} LinkedIn"


def name_company_query(name: str, company: str) -> str:
    """Serper query for the name + resolved-company stage."""
    return f'"{name}" "{company}" LinkedIn'


def post_query(email: str, display_name: Optional[str] = None) -> str:
    """Serper query for a LinkedIn post whose author is the person."""
    return f'"{_name_for(email, display_name)}" site:linkedin.com/posts'


def build_stages(reverse, search, resolver=None) -> List[Stage]:
    """The production stage order, wired to the given adapters.

    1. Prospeo reverse email lookup (optionally enabled per account);
    2. Serper search ``"<name>" <email> LinkedIn``;
    3. Serper name + resolved-company search (only reached when stage 2 did not verify);
    4. Serper search for a LinkedIn post authored by the person.
    """

    def reverse_stage(email: str, display: Optional[str]) -> List[str]:
        return reverse.lookup(email) if reverse is not None else []

    def email_search_stage(email: str, display: Optional[str]) -> List[str]:
        return [u for u in search.search(search_query(email, display)) if canonical_slug(u)]

    def name_company_stage(email: str, display: Optional[str]) -> List[str]:
        company = resolver.company_for_domain(email_domain(email)) if resolver else None
        name = " ".join(name_tokens(display))
        if not company or len(name.split()) < 2:
            return []  # a bare first name plus a company is too weak to search on
        urls = search.search(name_company_query(name.title(), company))
        return [u for u in urls if canonical_slug(u)]

    def post_author_stage(email: str, display: Optional[str]) -> List[str]:
        slugs = [author_slug_from_post(u) for u in search.search(post_query(email, display))]
        return [f"https://www.linkedin.com/in/{s}" for s in slugs if s]

    return [
        ("prospeo_reverse", reverse_stage),
        ("serper_email", email_search_stage),
        ("serper_name_company", name_company_stage),
        ("serper_post_author", post_author_stage),
    ]


def resolve(
    email: str,
    stages: List[Stage],
    fetcher,
    resolver,
    mailbox=None,
    display_name: Optional[str] = None,
) -> Resolution:
    """Walk the stages and return the first verified profile, with a full audit trail."""
    result = Resolution(email=email, status="unresolved")
    if is_role_mailbox(email):
        result.status = "needs_review"
        result.attempts.append(Attempt("pre-check", "", Verdict("needs_review", "role mailbox")))
        return result

    window = mailbox.usage_window(email) if mailbox else None
    seen: set = set()
    for stage_name, find in stages:
        for raw_url in find(email, display_name):
            slug = canonical_slug(raw_url)
            if not slug or slug in seen:
                continue
            seen.add(slug)
            profile = fetcher.fetch(canonical_url(raw_url))
            if profile is None:
                missing = Verdict("rejected", "no profile")
                result.attempts.append(Attempt(stage_name, raw_url, missing))
                continue
            verdict = verify_candidate(
                profile, email, resolver, display_name=display_name, window=window
            )
            result.attempts.append(Attempt(stage_name, canonical_url(raw_url), verdict))
            if verdict.ok:
                result.status, result.profile = "verified", profile
                result.stage, result.method = stage_name, verdict.method
                return result
            if verdict.status == "needs_review":
                result.status = "needs_review"
    return result
