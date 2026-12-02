"""Combine the live adapters into one object with the same surface as FixtureWorld."""

from __future__ import annotations

from typing import List, Optional


class LiveWorld:
    """Routes each Protocol method to the matching real adapter."""

    def __init__(self, *, reverse, search, profiles, parent, mailbox) -> None:
        self._reverse, self._search, self._profiles = reverse, search, profiles
        self._parent, self._mailbox = parent, mailbox

    def lookup(self, email: str) -> List[str]:
        return self._reverse.lookup(email) if self._reverse else []

    def search(self, query: str) -> List[str]:
        return self._search.search(query)

    def fetch(self, url: str):
        return self._profiles.fetch(url)

    def company_for_domain(self, domain: str) -> Optional[str]:
        return self._profiles.company_for_domain(domain)

    def parent_domain(self, domain: str) -> Optional[str]:
        return self._parent.parent_domain(domain)

    def usage_window(self, email: str):
        return self._mailbox.usage_window(email)
