"""Contact mining: the fallback when no profile verifies.

Some real relationships have no findable profile. Instead of dropping them, read
the actual correspondence and pull out the person's identity. Two hard rules:

* every field must quote the exact text it came from, and the quote is checked
  against the messages in code (a model's word is not evidence);
* a contact is importable only with full name AND job title AND company.
  A card with a blank where identity should be reads as broken.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Protocol

FIELDS = ("full_name", "job_title", "company")

# example prompt, simplified
MINING_PROMPT = """You read emails exchanged with {email}.
Return JSON with keys full_name, job_title, company. Each value is an object
{{"value": "...", "quote": "..."}} where quote is copied word for word from the
emails. If a field is not stated, return {{"value": "", "quote": ""}}. Never guess.

EMAILS:
{messages}
"""


@dataclass
class MinedField:
    value: str
    quote: str


@dataclass
class MinedContact:
    email: str
    fields: Dict[str, MinedField] = field(default_factory=dict)
    dropped: Dict[str, str] = field(default_factory=dict)

    @property
    def importable(self) -> bool:
        return all(self.fields.get(f) and self.fields[f].value for f in FIELDS)


class Miner(Protocol):
    def mine(self, email: str, messages: List[str]) -> Dict[str, Dict[str, str]]:
        """Return ``{field: {"value": ..., "quote": ...}}`` for the three fields."""


class FixtureMiner:
    """Mock miner returning canned answers, including deliberately bad ones."""

    def __init__(self, answers: Dict[str, Dict[str, Dict[str, str]]]) -> None:
        self._answers = answers

    def mine(self, email: str, messages: List[str]) -> Dict[str, Dict[str, str]]:
        return self._answers.get(email, {})


class AnthropicMiner:
    """Optional real miner. Used only when ``ANTHROPIC_API_KEY`` is set."""

    def __init__(self, model: str = "claude-haiku-4-5") -> None:
        import anthropic  # optional dependency

        self._client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        self._model = model

    def mine(self, email: str, messages: List[str]) -> Dict[str, Dict[str, str]]:
        prompt = MINING_PROMPT.format(email=email, messages="\n---\n".join(messages))
        reply = self._client.messages.create(
            model=self._model, max_tokens=400, messages=[{"role": "user", "content": prompt}]
        )
        text = "".join(getattr(b, "text", "") for b in reply.content)
        return parse_last_json_object(text) or {}


def parse_last_json_object(text: str) -> Optional[dict]:
    """Decode the LAST complete JSON object in a reply.

    A model may answer, reconsider in prose, then answer again. A greedy
    ``{.*}`` regex would span both answers and fail to parse.
    """
    decoder = json.JSONDecoder()
    found, i = None, 0
    while True:
        i = text.find("{", i)
        if i < 0:
            return found
        try:
            obj, end = decoder.raw_decode(text, i)
        except ValueError:
            i += 1
            continue
        if isinstance(obj, dict):
            found = obj
        i = end


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def validate(email: str, raw: Dict[str, Dict[str, str]], messages: List[str]) -> MinedContact:
    """Keep a field only if its quote appears verbatim in a message and contains the value."""
    corpus = [_squash(m) for m in messages]
    out = MinedContact(email=email)
    for name in FIELDS:
        item = raw.get(name) or {}
        value, quote = (item.get("value") or "").strip(), (item.get("quote") or "").strip()
        if not value:
            out.dropped[name] = "not stated"
            continue
        if not quote or not any(_squash(quote) in body for body in corpus):
            out.dropped[name] = "quote not found in correspondence"
            continue
        if _squash(value) not in _squash(quote):
            out.dropped[name] = "value not inside its quote"
            continue
        if name == "full_name" and len(value.split()) < 2:
            out.dropped[name] = "first name only, not a full name"
            continue
        out.fields[name] = MinedField(value, quote)
    return out


def mine_contact(email: str, messages: List[str], miner: Miner) -> MinedContact:
    """Ask the miner, then check every answer against the messages."""
    return validate(email, miner.mine(email, messages), messages)
