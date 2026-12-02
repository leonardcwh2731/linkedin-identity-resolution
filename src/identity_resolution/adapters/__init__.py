"""Real adapters for the production tools, plus the factory that picks mock or live.

Mock (fixtures) is the default. Live adapters read keys from environment variables
only and are never used by the tests or the demo.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from identity_resolution.providers import FixtureWorld


def build_world(mode: str = "mock", sample_dir: Optional[Path] = None):
    """Return an object implementing every provider Protocol.

    ``mode="mock"`` loads fixtures. ``mode="live"`` wires FindyMail, Serper.dev,
    RapidAPI, Claude and Gmail from environment variables.
    """
    if mode == "mock":
        if sample_dir is None:
            raise ValueError("mock mode needs sample_dir")
        return FixtureWorld(sample_dir)
    if mode != "live":
        raise ValueError(f"unknown mode {mode!r}")
    from identity_resolution.adapters.claude import ClaudeParentResolver
    from identity_resolution.adapters.findymail import FindyMailReverseLookup
    from identity_resolution.adapters.gmail import GmailMailbox
    from identity_resolution.adapters.live_world import LiveWorld
    from identity_resolution.adapters.rapidapi_linkedin import RapidApiLinkedIn
    from identity_resolution.adapters.serper import SerperSearch

    serper = SerperSearch()
    return LiveWorld(
        reverse=FindyMailReverseLookup(),
        search=serper,
        profiles=RapidApiLinkedIn(),
        parent=ClaudeParentResolver(serper),
        mailbox=GmailMailbox(),
    )
