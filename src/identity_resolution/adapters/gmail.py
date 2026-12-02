"""Gmail REST: an address's usage window, and thread text for contact mining.

Uses an OAuth access token from ``GMAIL_ACCESS_TOKEN`` (read-only scope is enough).
Drafts are excluded: a composed-but-unsent message is not evidence of anything.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import List, Optional
from urllib.parse import urlencode

from identity_resolution.adapters.http import Transport, env_key, urllib_transport
from identity_resolution.models import UsageWindow

BASE = "https://gmail.googleapis.com/gmail/v1/users/me"


class GmailMailbox:
    """Implements ``MailboxHistory``."""

    def __init__(self, token: Optional[str] = None, transport: Transport = urllib_transport):
        self._token = token or env_key("GMAIL_ACCESS_TOKEN")
        self._send = transport

    def _get(self, path: str, **params) -> dict:
        headers = {"Authorization": f"Bearer {self._token}"}
        return self._send("GET", f"{BASE}/{path}?{urlencode(params)}", headers, None)

    def _message_ids(self, email: str, limit: int = 100) -> List[str]:
        q = f"(from:{email} OR to:{email}) -in:drafts"
        return [m["id"] for m in self._get("messages", q=q, maxResults=limit).get("messages") or []]

    def usage_window(self, email: str) -> Optional[UsageWindow]:
        days: List[date] = []
        for mid in self._message_ids(email):
            msg = self._get(f"messages/{mid}", format="minimal")
            ms = int(msg.get("internalDate") or 0)
            if ms:
                days.append(datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date())
        return UsageWindow(min(days), max(days)) if days else None

    def snippets(self, email: str, limit: int = 8) -> List[str]:
        """Message snippets for contact mining (full bodies need a MIME walk)."""
        return [
            self._get(f"messages/{mid}", format="full").get("snippet", "")
            for mid in self._message_ids(email, limit)
        ]
