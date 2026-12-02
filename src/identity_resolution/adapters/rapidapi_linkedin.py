"""RapidAPI Professional Network Data API: profile fetch and company-by-domain."""

from __future__ import annotations

from typing import Optional
from urllib.parse import urlencode

from identity_resolution.adapters.http import Transport, env_key, urllib_transport
from identity_resolution.models import Profile
from identity_resolution.providers import profile_from_dict

HOST = "professional-network-data.p.rapidapi.com"


def _ym(d: Optional[dict]) -> Optional[str]:
    """``{"year": 2021, "month": 3}`` -> ``"2021-03-01"``; a missing month widens to January."""
    if not d or not d.get("year"):
        return None
    return f"{int(d['year']):04d}-{int(d.get('month') or 1):02d}-01"


class RapidApiLinkedIn:
    """Implements ``ProfileFetcher`` and the domain half of ``CompanyResolver``."""

    def __init__(self, api_key: Optional[str] = None, transport: Transport = urllib_transport):
        self._key = api_key or env_key("RAPIDAPI_KEY")
        self._send = transport

    def _get(self, path: str, **params: str) -> dict:
        headers = {"x-rapidapi-key": self._key, "x-rapidapi-host": HOST}
        return self._send("GET", f"https://{HOST}/{path}?{urlencode(params)}", headers, None)

    def fetch(self, url: str) -> Optional[Profile]:
        raw = self._get("get-profile-data-by-url", url=url)
        if not raw or not raw.get("username"):
            return None
        return profile_from_dict({
            "url": url,
            "full_name": f"{raw.get('firstName', '')} {raw.get('lastName', '')}".strip(),
            "member_id": str(raw.get("urn") or raw.get("id") or ""),
            "username": raw.get("username", ""),
            "headline": raw.get("headline", ""),
            "positions": [
                {"company": p.get("companyName", ""), "title": p.get("title", ""),
                 "start": _ym(p.get("start")), "end": _ym(p.get("end"))}
                for p in raw.get("position") or []
            ],
        })

    def company_for_domain(self, domain: str) -> Optional[str]:
        data = self._get("get-company-by-domain", domain=domain).get("data") or {}
        return data.get("name") or None
