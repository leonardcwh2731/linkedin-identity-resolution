"""Claude (Sonnet) reading Serper results to find a parent or acquirer domain."""

from __future__ import annotations

import os
from typing import Optional

from identity_resolution.mining import parse_last_json_object

# example prompt, simplified
PARENT_PROMPT = """Search results about the domain {domain}:
{results}

If this company was acquired or belongs to a parent company, return JSON
{{"parent_domain": "..."}}. If not, or if the results do not say, return
{{"parent_domain": ""}}. Never guess."""


class ClaudeParentResolver:
    """Implements ``parent_domain``. Uses ``ANTHROPIC_API_KEY``."""

    def __init__(self, search, model: str = "claude-sonnet-4-6") -> None:
        import anthropic  # optional dependency

        self._client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        self._search = search
        self._model = model

    def parent_domain(self, domain: str) -> Optional[str]:
        hits = self._search.results(f"{domain} acquired by OR parent company")
        lines = "\n".join(f"- {h.get('title', '')}: {h.get('snippet', '')}" for h in hits[:8])
        prompt = PARENT_PROMPT.format(domain=domain, results=lines)
        reply = self._client.messages.create(
            model=self._model, max_tokens=200, messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(getattr(b, "text", "") for b in reply.content)
        parent = ((parse_last_json_object(text) or {}).get("parent_domain") or "").strip().lower()
        return parent if parent and parent != domain else None
