"""Tiny JSON-over-HTTP helper built on urllib, with an injectable transport for tests."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Callable, Dict, Optional

Transport = Callable[[str, str, Dict[str, str], Optional[bytes]], dict]


def urllib_transport(method: str, url: str, headers: Dict[str, str], body: Optional[bytes]) -> dict:
    """Send one request and decode the JSON reply."""
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - fixed https hosts
        return json.loads(resp.read().decode("utf-8") or "{}")


def env_key(name: str) -> str:
    """Read a required key from the environment; never from code or files."""
    value = os.environ.get(name, "")
    if not value:
        raise RuntimeError(f"{name} is not set")
    return value
