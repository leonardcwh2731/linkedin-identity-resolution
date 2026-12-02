"""String normalisation: profile URLs, company names and person names."""

from __future__ import annotations

import re
import unicodedata
from typing import List, Optional
from urllib.parse import urlparse

_SLUG_RE = re.compile(r"/in/([^/?#]+)", re.IGNORECASE)
_POST_RE = re.compile(r"/posts/([a-z0-9-]+?)_[^/?#]+", re.IGNORECASE)

# Credentials and generational suffixes people append to their display name.
NAME_SUFFIXES = frozenset(
    {"mba", "cpa", "phd", "md", "jd", "esq", "pmp", "cfa", "jr", "sr", "ii", "iii", "iv"}
)

# Words that say nothing about which company it is. example values
GENERIC_COMPANY_WORDS = frozenset(
    {"the", "inc", "llc", "ltd", "co", "corp", "company", "group", "holdings", "agency",
     "studio", "studios", "media", "partners", "global", "international", "and"}
)


def fold(text: Optional[str]) -> str:
    """Lowercase and strip accents."""
    s = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def canonical_slug(url: Optional[str]) -> str:
    """Return the ``/in/<slug>`` part of a profile URL, lowercased.

    ``www.``, locale suffixes, query strings and trailing slashes are ignored, so
    every spelling of the same URL yields the same key.
    """
    m = _SLUG_RE.search(url or "")
    return m.group(1).lower() if m else ""


def canonical_url(url: Optional[str]) -> str:
    """Return ``https://www.linkedin.com/in/<slug>`` or ``""`` if there is no slug."""
    slug = canonical_slug(url)
    return f"https://www.linkedin.com/in/{slug}" if slug else ""


def author_slug_from_post(url: Optional[str]) -> str:
    """Extract the author slug from a ``/posts/<author>_<activity>`` URL.

    A post URL carries its author's profile slug before the first underscore.
    """
    path = urlparse(url or "").path
    m = _POST_RE.search(path)
    return m.group(1).lower() if m else ""


def company_key(name: Optional[str]) -> str:
    """Lowercase alphanumerics only: ``"Harbor & Vine, Inc."`` -> ``"harborvineinc"``."""
    return re.sub(r"[^a-z0-9]", "", fold(name))


def company_core(name: Optional[str]) -> str:
    """Company key with generic words removed: ``"The Larkspur Group"`` -> ``"larkspur"``."""
    words = [w for w in re.split(r"[^a-z0-9]+", fold(name)) if w]
    return "".join(w for w in words if w not in GENERIC_COMPANY_WORDS)


def name_tokens(name: Optional[str]) -> List[str]:
    """Alphabetic name tokens in order, credentials and suffixes removed.

    Order matters: the surname is the LAST token by position.
    ``"Dana R. Whitfield, MBA"`` -> ``["dana", "whitfield"]``.
    """
    tokens = [t for t in re.split(r"[^a-z]+", fold(name)) if t]
    tokens = [t for t in tokens if t not in NAME_SUFFIXES]
    return [t for t in tokens if len(t) >= 2]


def email_domain(email: str) -> str:
    """Return the lowercased domain of an address, or ``""``."""
    return email.rsplit("@", 1)[-1].strip().lower() if "@" in email else ""


def email_local(email: str) -> str:
    """Return the lowercased local part of an address."""
    return email.split("@", 1)[0].strip().lower()


def domain_root(domain: str) -> str:
    """First label of a domain, alphanumerics only.

    ``"northwind.example.com"`` -> ``"northwind"``.
    """
    return re.sub(r"[^a-z0-9]", "", (domain or "").split(".")[0].lower())
