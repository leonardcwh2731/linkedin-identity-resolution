"""Interfaces for the outside services, plus mock adapters backed by fixture JSON.

Real adapters (a reverse email lookup vendor, a web search API, a profile API)
would implement the same Protocols and read keys from environment variables.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Protocol

from identity_resolution.models import Position, Profile, UsageWindow
from identity_resolution.normalize import canonical_slug


class ReverseEmailLookup(Protocol):
    def lookup(self, email: str) -> List[str]:
        """Return candidate profile URLs for an email address."""


class WebSearch(Protocol):
    def search(self, query: str) -> List[str]:
        """Return result URLs (profile URLs, post URLs, anything else) for a query."""


class ProfileFetcher(Protocol):
    def fetch(self, url: str) -> Optional[Profile]:
        """Return the profile behind a URL, or None if it does not exist."""


class CompanyResolver(Protocol):
    def company_for_domain(self, domain: str) -> Optional[str]:
        """Return the company that owns a domain, or None."""

    def parent_domain(self, domain: str) -> Optional[str]:
        """Return the acquirer's / parent's domain, or None."""


class MailboxHistory(Protocol):
    def usage_window(self, email: str) -> Optional[UsageWindow]:
        """First and last date the address appears in the client's mailbox."""


def _d(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None


def profile_from_dict(raw: dict) -> Profile:
    """Build a Profile from the fixture shape."""
    return Profile(
        url=raw["url"],
        full_name=raw["full_name"],
        member_id=raw.get("member_id", ""),
        username=raw.get("username", ""),
        headline=raw.get("headline", ""),
        positions=[
            Position(p["company"], p.get("title", ""), _d(p.get("start")), _d(p.get("end")))
            for p in raw.get("positions", [])
        ],
    )


class FixtureWorld:
    """All mock adapters in one object, loaded from ``data/sample``."""

    def __init__(self, sample_dir: Path) -> None:
        def load(name: str) -> dict:
            return json.loads((sample_dir / name).read_text())

        self._reverse: Dict[str, List[str]] = load("reverse_lookup.json")
        self._search: Dict[str, List[str]] = load("search_results.json")
        profiles = load("profiles.json")
        self._profiles = {canonical_slug(p["url"]): p for p in profiles}
        for p in profiles:  # one person may be reachable under several slugs
            for alias in p.get("aliases", []):
                self._profiles[canonical_slug(alias)] = p
        companies = load("companies.json")
        self._domains: Dict[str, str] = companies["domains"]
        self._parents: Dict[str, str] = companies["parents"]
        windows = load("mailbox.json")
        self._windows = {k: UsageWindow(_d(v[0]), _d(v[1])) for k, v in windows.items()}
        self.calls: Dict[str, int] = {"reverse": 0, "search": 0, "profile": 0, "company": 0}

    def lookup(self, email: str) -> List[str]:
        self.calls["reverse"] += 1
        return list(self._reverse.get(email.lower(), []))

    def search(self, query: str) -> List[str]:
        self.calls["search"] += 1
        return list(self._search.get(query, []))

    def fetch(self, url: str) -> Optional[Profile]:
        self.calls["profile"] += 1
        raw = self._profiles.get(canonical_slug(url))
        return profile_from_dict(raw) if raw else None

    def company_for_domain(self, domain: str) -> Optional[str]:
        self.calls["company"] += 1
        return self._domains.get(domain)

    def parent_domain(self, domain: str) -> Optional[str]:
        return self._parents.get(domain)

    def usage_window(self, email: str) -> Optional[UsageWindow]:
        return self._windows.get(email.lower())
