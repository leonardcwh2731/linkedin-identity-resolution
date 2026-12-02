"""FindyMail reverse email lookup (``/api/search/reverse-email``): email -> LinkedIn profile.

Stage 1 of the discovery waterfall for every account.
"""

from __future__ import annotations

import json
from typing import List, Optional

from identity_resolution.adapters.http import Transport, env_key, urllib_transport

ENDPOINT = "https://app.findymail.com/api/search/reverse-email"


class FindyMailReverseLookup:
    """Implements ``ReverseEmailLookup``."""

    def __init__(self, api_key: Optional[str] = None, transport: Transport = urllib_transport):
        self._key = api_key or env_key("FINDYMAIL_API_KEY")
        self._send = transport

    def lookup(self, email: str) -> List[str]:
        headers = {"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"}
        reply = self._send("POST", ENDPOINT, headers, json.dumps({"email": email}).encode())
        person = reply.get("contact") or reply
        url = str(person.get("linkedin_url") or "").strip()
        return [url] if url else []
