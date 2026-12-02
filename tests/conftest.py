from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from identity_resolution.models import Position, Profile

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"


class Resolver:
    """Minimal in-test company resolver."""

    def __init__(self, domains=None, parents=None):
        self.domains = domains or {}
        self.parents = parents or {}

    def company_for_domain(self, domain):
        return self.domains.get(domain)

    def parent_domain(self, domain):
        return self.parents.get(domain)


@pytest.fixture
def resolver():
    return Resolver(
        {"acme.example.com": "Acme Studio", "globex.example.com": "Globex Media",
         "oldbrand.example.com": "Old Brand Films", "parentco.example.com": "Parent & Co"},
        {"oldbrand.example.com": "parentco.example.com"},
    )


def d(s):
    return date.fromisoformat(s) if s else None


def make_profile(name, *positions, member_id="m1", username="u1", url=None):
    return Profile(
        url=url or f"https://www.linkedin.com/in/demo-{username}",
        full_name=name, member_id=member_id, username=username,
        positions=[Position(c, t, d(s), d(e)) for c, t, s, e in positions],
    )


@pytest.fixture
def sample_dir():
    return SAMPLE
