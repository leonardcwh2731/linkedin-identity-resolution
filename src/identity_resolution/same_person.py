"""Decide what to do when a re-run finds a different profile URL for a stored contact.

A different URL is not a different person: one profile can be served under several
slugs (a vanity alias and an auto-generated one). Identity is the stable member id
or username, never the slug.
"""

from __future__ import annotations

from typing import Tuple

from identity_resolution.models import Profile
from identity_resolution.name_gate import names_agree
from identity_resolution.normalize import canonical_slug

ALIAS = "alias"                      # same person, new URL -> refresh in place
SUBSTITUTE = "substitute"            # different person, verified, same human name -> re-key
NAMESAKE = "namesake_not_a_correction"
INCONCLUSIVE = "inconclusive"
UNCHANGED = "unchanged"


def classify_change(stored: dict, candidate: Profile, candidate_verified: bool) -> Tuple[str, str]:
    """Return ``(action, reason)`` for a stored contact row and a freshly found profile.

    ``stored`` needs ``linkedin_url``, ``member_id``, ``username`` and ``full_name``.
    """
    if canonical_slug(stored.get("linkedin_url")) == canonical_slug(candidate.url):
        return UNCHANGED, "same URL"
    sid, suser = stored.get("member_id") or "", stored.get("username") or ""
    if not sid and not suser:
        return INCONCLUSIVE, "stored row has no member id or username to compare"
    if (sid and sid == candidate.member_id) or (suser and suser == candidate.username):
        return ALIAS, "same member id/username under a different URL"
    if not candidate_verified:
        return INCONCLUSIVE, "different person, but the candidate did not verify"
    agree, why = names_agree(stored.get("full_name", ""), candidate.full_name)
    if not agree:
        return NAMESAKE, f"verified at the same company but a different person: {why}"
    return SUBSTITUTE, f"different member, verified, {why}"
