"""Serper.dev Google search. Used for the email search, the name + company search,
the post-author search, and as evidence for the parent-company fallback."""

from __future__ import annotations

import json
from typing import List, Optional

from identity_resolution.adapters.http import Transport, env_key, urllib_transport

ENDPOINT = "https://google.serper.dev/search"


class SerperSearch:
    """Implements ``WebSearch``. ``results`` also exposes titles and snippets."""

    def __init__(self, api_key: Optional[str] = None, transport: Transport = urllib_transport):
        self._key = api_key or env_key("SERPER_API_KEY")
        self._send = transport

    def results(self, query: str, num: int = 10) -> List[dict]:
        headers = {"X-API-KEY": self._key, "Content-Type": "application/json"}
        body = json.dumps({"q": query, "num": num}).encode()
        return list(self._send("POST", ENDPOINT, headers, body).get("organic") or [])

    def search(self, query: str) -> List[str]:
        return [r["link"] for r in self.results(query) if r.get("link")]
