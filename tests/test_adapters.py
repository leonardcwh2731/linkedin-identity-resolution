"""Real adapters are checked against canned replies through an injected transport.

No test opens a network connection.
"""

import json

import pytest

from identity_resolution.adapters import build_world
from identity_resolution.adapters.prospeo import ProspeoReverseLookup
from identity_resolution.adapters.rapidapi_linkedin import HOST, RapidApiLinkedIn
from identity_resolution.adapters.serper import ENDPOINT, SerperSearch


class Recorder:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, json.loads(body) if body else None))
        return self.reply


def test_serper_request_shape_and_links():
    rec = Recorder({"organic": [{"link": "https://www.linkedin.com/in/demo-a"}, {"title": "x"}]})
    out = SerperSearch(api_key="k", transport=rec).search('"Jo Park" jo@acme.example.com LinkedIn')
    method, url, headers, body = rec.calls[0]
    assert (method, url, headers["X-API-KEY"]) == ("POST", ENDPOINT, "k")
    assert body["q"].endswith("LinkedIn") and out == ["https://www.linkedin.com/in/demo-a"]


def test_prospeo_reads_person_linkedin_url():
    rec = Recorder({"person": {"linkedin_url": "https://www.linkedin.com/in/demo-a"}})
    out = ProspeoReverseLookup(api_key="k", transport=rec).lookup("jo@acme.example.com")
    assert rec.calls[0][3]["data"] == {"email": "jo@acme.example.com"}
    assert out == ["https://www.linkedin.com/in/demo-a"]
    assert ProspeoReverseLookup(api_key="k", transport=Recorder({})).lookup("x@y.example.com") == []


def test_rapidapi_profile_maps_positions():
    reply = {"username": "demo-a", "urn": "m9", "firstName": "Jo", "lastName": "Park",
             "position": [{"companyName": "Acme Studio", "title": "Lead",
                           "start": {"year": 2020, "month": 4}, "end": {"year": 0}}]}
    rec = Recorder(reply)
    prof = RapidApiLinkedIn(api_key="k", transport=rec).fetch("https://www.linkedin.com/in/demo-a")
    assert HOST in rec.calls[0][1] and rec.calls[0][2]["x-rapidapi-key"] == "k"
    assert prof.member_id == "m9" and prof.positions[0].start.isoformat() == "2020-04-01"
    assert prof.positions[0].end is None


def test_live_mode_needs_keys_and_mock_is_default(monkeypatch, sample_dir):
    for k in ("SERPER_API_KEY", "RAPIDAPI_KEY", "PROSPEO_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert build_world("mock", sample_dir).lookup("nobody@example.com") == []
    with pytest.raises((RuntimeError, KeyError, ImportError)):
        build_world("live")
