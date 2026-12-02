"""Prospeo reverse email lookup (``/enrich-person`` keyed on the email).

Optionally enabled per account. Billing model: charged on a match, free on a miss.
"""

from __future__ import annotations

import json
from typing import List, Optional

from identity_resolution.adapters.http import Transport, env_key, urllib_transport

BASE = "https://api.prospeo.io"


class ProspeoReverseLookup:
    """Implements ``ReverseEmailLookup``."""

    def __init__(self, api_key: Optional[str] = None, transport: Transport = urllib_transport):
        self._key = api_key or env_key("PROSPEO_API_KEY")
        self._send = transport

    def lookup(self, email: str) -> List[str]:
        body = json.dumps({"data": {"email": email}, "only_verified_email": True}).encode()
        headers = {"X-KEY": self._key, "Content-Type": "application/json"}
        reply = self._send("POST", f"{BASE}/enrich-person", headers, body)
        url = ((reply.get("person") or {}).get("linkedin_url") or "").strip()
        return [url] if url else []
